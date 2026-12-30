"""One independently configured frequency-angle view and its level legend."""

from collections.abc import Callable
from dataclasses import replace
from functools import lru_cache, partial
from textwrap import fill
from typing import TYPE_CHECKING

import numpy as np
import pyqtgraph as pg  # type: ignore[import-untyped]
from numpy.typing import NDArray
from PySide6.QtCore import QEvent, QRectF, Qt, Signal
from PySide6.QtGui import (
    QActionGroup,
    QColor,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPixmap,
    QTransform,
)
from PySide6.QtWidgets import (
    QGraphicsPathItem,
    QGraphicsPixmapItem,
    QWidget,
)

from loudspeakerstudio.models import MeasurementPlane

from .appearance import Theme
from .diagram_controls import AxisDialog
from .diagram_layout import Presentation
from .diagram_view import Limits
from .inspection_overlay import number
from .result_plots import SolvedDiagram
from .sonogram_raster import CLASSIC, Options, Raster, Size, resolution
from .sonogram_settings import SonogramSettings, read_options, save_options
from .update_indicator import UPDATING, UpdateIndicator

if TYPE_CHECKING:
    from loudspeakerstudio.simulation.sonogram import Sonogram


@lru_cache(maxsize=4)
def palette(classic: bool, difference: bool = False) -> NDArray[np.uint8]:
    """Turbo uses PyQtGraph's bundled Apache-2.0 table by Anton Mikhailov."""
    if classic or difference:
        colors = (
            ("2047A0", "65B8DB", "F6F6F2", "EF9D64", "A71C39")
            if difference
            else CLASSIC
        )
        rgb = np.array([list(bytes.fromhex(value)) for value in colors])
        x = np.linspace(0, 1, len(rgb))
        channels = [np.interp(np.linspace(0, 1, 256), x, col) for col in rgb.T]
        table = np.column_stack([*channels, np.full(256, 255)]).round().astype(np.uint8)
    else:
        table = np.array(pg.colormap.get("turbo").getStops("byte")[1], dtype=np.uint8)
    table.flags.writeable = False
    return table


class Legend(QWidget):
    def __init__(self, panel: "SonogramDiagram") -> None:
        super().__init__(panel)
        self.panel = panel
        self.setFixedWidth(self.fontMetrics().horizontalAdvance("−210") + 21)
        panel.view.sigResized.connect(self.update)

    def paintEvent(self, event: QPaintEvent) -> None:
        panel = self.panel
        options = panel.render_options
        rect = panel.view.sceneBoundingRect()
        top = rect.top()
        height = rect.height()
        if height < 1:
            return
        gradient = QLinearGradient(0, top + height, 0, top)
        for i, (r, g, b, _) in enumerate(
            palette(options.classic, panel.mode == "Difference")
        ):
            gradient.setColorAt(i / 255, QColor(int(r), int(g), int(b)))
        with QPainter(self) as painter:
            painter.fillRect(self.rect(), QColor(panel.theme.canvas))
            painter.fillRect(QRectF(1, top, 10, height), gradient)
            painter.setPen(QColor(panel.theme.muted))
            fm = painter.fontMetrics()
            count = max(1, int(height / (fm.height() + 4)))
            step = next(
                i
                for i in (3, 5, 10, 15, 20, 25, 30, 40, 50, 60)
                if options.span % i == 0 and options.span // i <= count
            )
            for delta in range(0, options.span + 1, step):
                y = round(top + height * delta / options.span)
                painter.drawLine(11, y, 14, y)
                value = options.top - delta
                painter.drawText(
                    16,
                    y + (fm.ascent() - fm.descent()) // 2,
                    str(value).replace("-", "−"),
                )


class SonogramDiagram(SolvedDiagram):
    """Own only current graphics. Inspection samples the field directly."""

    geometry_changed = Signal()
    resolution: Size | None = None
    plane: MeasurementPlane
    changed: Callable[[], None] | None = None

    def __init__(self, title: str, unit: str, scale: tuple[int, int, int]) -> None:
        super().__init__(title, unit, scale)
        self.defaults = self.state = replace(self.state, angular=True)
        self.primary_phase = False
        self.pending = UpdateIndicator(self, self.inspection.overlay)
        self.options = Options()
        self.field: Sonogram | None = None
        self.current_field: Sonogram | None = None
        self.mode = "Current"
        self.switch: Callable[[], None] | None = None
        self.image = QGraphicsPixmapItem()
        self.image.setShapeMode(QGraphicsPixmapItem.ShapeMode.BoundingRectShape)
        self.image.setZValue(-20)
        self.lines = QGraphicsPathItem()
        self.lines.setZValue(-5)
        self.lines.setPen(pg.mkPen((255, 255, 255, 165), width=1))
        for item in (self.image, self.lines):
            item.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
            self.view.addItem(item, ignoreBounds=True)
        self.legend = Legend(self)
        # Keep splitter minima stable while waiting for the first publication.
        self.setMinimumWidth(self.plot.minimumWidth() + self.legend.width())
        self.view.sigResized.connect(self._resized)
        self.view.sigRangeChanged.connect(self._resized)
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.plot_box.addWidget(self.legend, 0, 1)
        self.selector.fixed_axis()
        self.controls.minus.hide()
        self.controls.plus.hide()
        self.inspection.field_tip = self._tip
        menu = self.controls.menu
        menu.addSeparator()
        self.options_action = menu.addAction("Sonogram Settings…")
        self.options_action.triggered.connect(self._settings)
        self.modes = menu.addMenu("Temporary Reference")
        self.modes.menuAction().setVisible(False)
        self.mode_group = QActionGroup(self.modes)
        for name in ("Current", "Reference", "Difference"):
            action = self.modes.addAction(name)
            action.setCheckable(True)
            action.setChecked(name == self.mode)
            self.mode_group.addAction(action)
            action.triggered.connect(partial(self.set_mode, name))
        self.spatial_action = menu.addAction("Spatial Calculation Settings…")
        self._axes()

    @property
    def render_options(self) -> Options:
        if self.mode == "Difference":
            return replace(
                self.options, span=20, relative_top=10, raw_top=10, contours=False
            )
        return self.options

    def set_mode(self, name: str) -> None:
        if self.mode != name:
            self.pending.finish()
            self.inspection.paused = False
        self.mode = name
        for action in self.mode_group.actions():
            action.setChecked(action.text() == name)
        if self.switch:
            self.switch()

    def _resized(self) -> None:
        self.geometry_changed.emit()

    def event(self, event: QEvent) -> bool:
        if event.type() == QEvent.Type.DevicePixelRatioChange:
            self.geometry_changed.emit()
        return super().event(event)

    def target_size(self) -> Size:
        assert self.field is not None
        return resolution(
            self.field,
            self.view.width(),
            self.view.height(),
            self.devicePixelRatioF(),
            self.state.log_frequency,
            self.state.ordinate,
        )

    def restore(self, prefs: Presentation, plane: MeasurementPlane) -> None:
        self.plane = plane
        self.options = read_options(prefs)
        self.update_display()

    def configure(self, options: Options, limits: Limits | None = None) -> None:
        if limits is not None:
            self.apply_view(replace(self.state, magnitude=limits))
        if self.options == options:
            return
        self.options = options
        waiting = self.pending.waiting
        self.pending.finish()
        self.resolution = None
        save_options(self.preferences, options)
        if self.field:
            # Keep the legend column in place during a palette or scale change.
            self.image.setPixmap(QPixmap())
            self.lines.setPath(QPainterPath())
            self.message = ""
            self.update_display()
        else:
            self.clear_image(UPDATING if waiting else self.message)
        if self.changed:
            self.changed()

    def _settings(self) -> None:
        SonogramSettings(
            self, self.options, self.state.magnitude, self.configure
        ).open()

    def settings(self) -> None:
        AxisDialog(self, self.state, self.apply_view, "°").open()

    def adjust(self, steps: int, upper_only: bool) -> None:
        """The acoustic level wheel has no meaning on an angular axis."""

    def _tip(self, hz: float, angle: float) -> str:
        freq = f"{hz / 1000:.2f} kHz" if hz >= 1000 else f"{hz:.1f} Hz"
        label = f"{freq}\n{angle:+.1f}°"
        o = self.options
        value = (
            self.field.read(
                hz, angle, normalized=o.normalized, interpolate=o.interpolate
            )
            if self.field
            else None
        )
        if not value:
            return label + "\nUnavailable"
        level, pair = value
        if pair.lower != pair.upper:
            origin = "Interpolated"
        elif angle != pair.lower:
            origin = f"Band {pair.lower:+g}°"
        else:
            origin = "Measured · sum"
        if pair.mirrored:
            origin = (
                "Mirrored" if origin == "Measured · sum" else origin + " · mirrored"
            )
        if self.view.width() < 165 and pair.mirrored and pair.lower != pair.upper:
            origin = "Interp. · mirrored"
        if self.mode == "Difference":
            return f"{label}\nΔ Reference {number(level)} dB\n{origin}"
        if self.mode == "Reference":
            label += "\nReference"
        return f"{label}\n{number(level)} {self.unit.text()}\n{origin}"

    def refresh_curves(self) -> None:
        self.empty.setText(fill(self.message, width=19))
        self.empty.setVisible(bool(self.message))
        self.unit.setText(
            ("Δ dB re 0°" if self.options.normalized else "Δ dB")
            if self.mode == "Difference"
            else ("Ref · " if self.mode == "Reference" else "")
            + (
                "dB re 0°"
                if self.options.normalized
                else "dB SPL"
                if self.field and self.field.absolute
                else "dB rel."
                if self.field
                else "dB"
            )
        )
        self.plot.setAccessibleName(
            f"{self.accessibleName()} · {self.unit.text()} · {self.message}"
        )
        self.legend.update()

    def clear_image(self, message: str) -> None:
        if message == UPDATING:
            self.pending.wait()
            message = ""
        else:
            self.pending.finish()
        self.resolution = None
        self.image.setPixmap(QPixmap())
        self.lines.setPath(QPainterPath())
        self.message = message
        self.inspection.paused = False
        self.update_display()
        self.legend.hide()

    def release_results(self) -> None:
        self.current_field = None
        self.mode = "Current"
        self.mode_group.actions()[0].setChecked(True)
        self.modes.menuAction().setVisible(False)
        self.field = None
        self.clear_image("No data")

    def suspend(self, compatible: bool, message: str) -> None:
        self.field = None
        self.resolution = None
        if compatible and not self.image.pixmap().isNull():
            self.pending.wait()
            self.inspection.pause()
        else:
            self.clear_image(message)

    def share_image(self, source: "SonogramDiagram") -> None:
        """Share Qt's implicit pixel and path storage for the same live result."""
        self.resolution = source.resolution
        self.image.setPixmap(source.image.pixmap())
        self.image.setTransform(source.image.transform())
        self.lines.setPath(source.lines.path())
        self.lines.setTransform(source.lines.transform())
        self._show_image()

    def display_raster(self, r: Raster) -> None:
        h, w, _ = r.rgba.shape
        dx = (r.right - r.left) / (w - 1)
        self.resolution = w, h
        dy = 360.0 / (h - 1)
        origin = -180.0
        # Keep the contiguous array alive through the synchronous conversion.
        # The pixmap owns the converted pixels after this call.
        pixels = np.ascontiguousarray(r.rgba)
        image = QImage(pixels.data, w, h, 4 * w, QImage.Format.Format_RGBA8888)
        self.image.setPixmap(QPixmap.fromImage(image))
        self.image.setTransform(
            QTransform(dx, 0, 0, dy, r.left - dx / 2, origin - dy / 2)
        )
        path = QPainterPath()
        if r.segments.size:
            path = pg.arrayToQPath(r.segments[:, 0], r.segments[:, 1], connect="pairs")
        self.lines.setPath(path)
        self.lines.setTransform(QTransform(dx, 0, 0, dy, r.left, origin))
        self._show_image()

    def _show_image(self) -> None:
        if not self.pending.intermediate:
            self.pending.finish()
            self.inspection.paused = False
        self.legend.show()
        self.message = ""
        self.update_display()

    def apply_theme(self, theme: Theme) -> None:
        super().apply_theme(theme)
        self.minor_grid.hide()
        self.major_grid.setPen(pg.mkPen((148, 159, 172, 78), width=1))
        self.legend.update()
