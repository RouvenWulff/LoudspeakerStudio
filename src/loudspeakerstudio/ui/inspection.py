"""Workspace-local frequency inspection over independent original grids."""

from collections.abc import Callable
from dataclasses import dataclass
from math import isfinite, isnan, log10
from sys import float_info
from typing import TYPE_CHECKING

import numpy as np
import pyqtgraph as pg  # type: ignore[import-untyped]
from PySide6.QtCore import (
    QEvent,
    QObject,
    QPointF,
    QSettings,
    QSignalBlocker,
    Qt,
    QTimer,
)
from PySide6.QtGui import QColor, QMouseEvent
from PySide6.QtWidgets import QApplication, QWidget

from .appearance import APP_NAME, Theme
from .diagram_view import Samples
from .inspection_overlay import Overlay, extrema_indices, frequency, number
from .plot_cache import PlotCache

if TYPE_CHECKING:
    from .interactive_diagram import InteractiveDiagram


@dataclass(frozen=True)
class Reading:
    name: str
    color: QColor
    preferred: bool
    magnitude: float
    phase: float | None
    exact: bool
    index: int


@dataclass(eq=False)
class Series:
    name: str
    color: QColor
    preferred: bool
    hz: Samples
    values: Samples
    phase: Samples | None
    primary_phase: bool = False
    index: int = 0

    def read(self, f: float, phase_enabled: bool) -> Reading | None:
        """Follow the log-axis magnitude segment. Never bridge a gap or wrap."""
        i = int(np.searchsorted(self.hz, f))
        if i == len(self.hz):
            return None
        exact = bool(self.hz[i] == f)
        value = float(self.values[i])
        if isnan(value) or (self.primary_phase and not isfinite(value)):
            return None
        angle = None
        if phase_enabled and self.phase is not None and isfinite(self.phase[i]):
            angle = float(self.phase[i])
        if not exact:
            if not i or not isfinite(value) or not isfinite(self.values[i - 1]):
                return None
            a, b = float(self.hz[i - 1]), float(self.hz[i])
            width = log10(b) - log10(a)
            if not width:
                return None
            t = (log10(f) - log10(a)) / width
            previous = float(self.values[i - 1])
            if self.primary_phase:
                if abs(value - previous) >= 180:
                    return None
                t = (f - a) / (b - a)
            value = (1 - t) * previous + t * value
            if angle is not None and self.phase is not None:
                start = float(self.phase[i - 1])
                angle = (
                    start + (angle - start) * ((f - a) / (b - a))
                    if abs(angle - start) < 180
                    else None
                )
        if not isfinite(value):
            angle = None
        return Reading(
            self.name, self.color, self.preferred, value, angle, exact, self.index
        )


class Inspection(QObject):
    """Workspace panels share one frequency, retaining their own axes and data."""

    def __init__(self, diagram: "InteractiveDiagram") -> None:
        super().__init__(diagram)
        self.diagram = diagram
        self.group: tuple[Inspection, ...] = (self,)
        self.anchor: tuple[float, float] | None = None
        self.selection: str | None = None
        self.simulated = False
        self.field_tip: Callable[[float, float], str] | None = None
        self.paused = False
        self.series: list[Series] = []
        self.overlay = Overlay(diagram)
        self.cache = PlotCache()
        # A graphics effect would redirect the GL viewport into a raster pixmap.
        if not diagram.gpu_viewport:
            diagram.plot.setGraphicsEffect(self.cache)
        # Solved plots own all data, style and view mutations. Their explicit
        # refresh already invalidates the cache before Qt delivers scene.changed.
        if not diagram.managed_plot:
            diagram.plot.scene().changed.connect(self.cache.invalidate)
        self._pixel: QPointF | None = None
        self._pending: QPointF | None = None
        self._previewing = False
        self._turn = QTimer(self)
        self._turn.setSingleShot(True)
        self._turn.timeout.connect(self._flush)
        self._dwell = QTimer(self)
        self._dwell.setSingleShot(True)
        self._dwell.setTimerType(Qt.TimerType.PreciseTimer)
        self._dwell.setInterval(550)
        self._dwell.timeout.connect(self._identify)
        diagram.view.sigResized.connect(self._geometry_changed)
        menu = diagram.controls.menu
        menu.aboutToShow.connect(self.clear)
        self.cursor = menu.addAction("Measurement Cursor")
        self.cursor.setCheckable(True)
        self.cursor.toggled.connect(self.enable)
        self.extrema = menu.addAction("Show Min/Max")
        self.extrema.setCheckable(True)
        self.extrema.setVisible(diagram.state.impedance)
        self.extrema.setChecked(diagram.state.impedance)
        self.extrema.toggled.connect(self.update_extrema)
        self._viewport = diagram.plot.viewport()
        self._viewport.setMouseTracking(True)
        self._viewport.installEventFilter(self)
        diagram.plot.installEventFilter(self)

    def link(self, impedance: "Inspection", *others: "Inspection") -> None:
        """Share the frequency across plots, keeping each readout local."""
        group = (self, impedance, *others)
        for panel in group:
            panel.group = group

    def apply_theme(self, theme: Theme) -> None:
        self.overlay.theme = theme
        self.refresh()

    def enable(self, enabled: bool) -> None:
        # Carry a stationary pointer across mode changes. Discard a pending
        # burst rather than replaying a position from the previous mode.
        stationary = [(p, p._pixel) for p in self.group if p._pending is None]
        self.clear()
        for panel in self.group:
            with QSignalBlocker(panel.cursor):
                panel.cursor.setChecked(enabled)
            panel.selection = None
            if enabled and panel.cache.image.isNull():
                panel.overlay.update()
        for panel, point in stationary:
            if point is not None:
                panel._move(point)
                return
        if not enabled:
            for panel in self.group:
                panel.cache.release()
                panel.overlay.highlight.invalidate()

    def _cancel_moves(self) -> None:
        for panel in self.group:
            panel._turn.stop()
            panel._pending = panel._pixel = None

    def clear(self) -> None:
        self._cancel_moves()
        for panel in self.group:
            panel.anchor = None
            panel._dwell.stop()
            panel._end_preview()
            panel.overlay.clear_cursor()

    def pointer(self) -> tuple["Inspection", QPointF] | None:
        """Remember the active pointer across a synchronous group view change."""
        for member in self.group:
            if member.cursor.isChecked() and member._pixel is not None:
                return member, member._pixel
        return None

    def repick(self, point: QPointF) -> None:
        if not self.paused:
            self._move(point)

    def pause(self) -> None:
        """Withdraw numeric readings while leaving the underlying plot intact."""
        self.paused = True
        self._dwell.stop()
        self._end_preview()
        self._turn.stop()
        self._pending = self._pixel = None
        self.selection = self.anchor = None
        self.series.clear()
        self.overlay.clear_cursor()
        self.overlay.highlight.invalidate()
        self.overlay.highlight.layers = ()

    def _invalidate_hover(self) -> None:
        self._dwell.stop()
        self._end_preview()
        if not self.cursor.isChecked():
            self.overlay.clear_cursor()

    def refresh(self) -> None:
        self._invalidate_hover()
        self._cancel_moves()
        self.cache.invalidate()
        if self.paused:
            return
        d = self.diagram
        self.overlay.highlight.invalidate()
        self.overlay.highlight.layers = tuple(d.inspection_layers())
        old = self.series
        self.series = [
            Series(*key, *row, d.primary_phase, index)
            for index, (key, row) in enumerate(
                zip(d.inspection_keys(), d.samples(), strict=True)
            )
        ]
        if not any(
            s.name == self.selection
            and any(s.values is previous.values for previous in old)
            for s in self.series
        ):
            self.selection = None
        self.update_extrema()
        for panel in self.group:
            if panel.anchor is not None:
                f, fraction = panel.anchor
                low, high = panel.diagram.state.ordinate
                panel._show(f, low + fraction * (high - low))
                break

    def update_extrema(self) -> None:
        overlay = self.overlay
        overlay.extrema.clear()
        if self.diagram.state.impedance and self.extrema.isChecked() and self.series:
            s = self.series[0]
            valid = np.flatnonzero(~np.isnan(s.values))
            if valid.size:
                lo, hi = extrema_indices(s.values, valid)
                for label, index in (("Min", lo), ("Max", hi)):
                    overlay.extrema.append(
                        (label, float(s.hz[index]), float(s.values[index]), s.color)
                    )
        if self.diagram.state.impedance:
            text = "\n".join(
                f"{label}: {number(value)} Ω · {frequency(hz)}"
                + ("" if overlay.in_view(hz, value) else " · Outside view")
                for label, hz, value, _ in overlay.extrema
            )
            self.diagram.unit.setToolTip(text)
            self.diagram.unit.setAccessibleDescription(text)
            overlay.setAccessibleDescription(text)
        overlay.invalidate_labels()

    def _geometry_changed(self) -> None:
        self._invalidate_hover()
        self._cancel_moves()
        self.cache.invalidate()
        self.overlay.highlight.invalidate()
        self.overlay.invalidate_labels()
        if self.anchor is not None:
            f, fraction = self.anchor
            low, high = self.diagram.state.ordinate
            self._show(f, low + fraction * (high - low))

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self.diagram.plot and isinstance(watched, QWidget):
            # Centering the chart can move the plot without moving its viewport.
            if (
                event.type() == QEvent.Type.Move
                and watched.geometry() != self.overlay.geometry()
            ):
                self.overlay.setGeometry(watched.geometry())
                self._geometry_changed()
            return False
        if watched is not self._viewport:
            # A window paint can already be in the queue ahead of our timer.
            if event.type() == QEvent.Type.UpdateRequest and self._pending is not None:
                self._flush()
            elif event.type() == QEvent.Type.WindowDeactivate and (
                self._pixel is not None or self.overlay.highlight.current is not None
            ):
                self.clear()
            return False
        if event.type() == QEvent.Type.ToolTip and self.series:
            # Keep panel status available to accessibility and header controls.
            event.accept()
            return True
        if event.type() in (QEvent.Type.Resize, QEvent.Type.Show, QEvent.Type.Move):
            if event.type() == QEvent.Type.Show:
                self.diagram.window().installEventFilter(self)
                self.cache.setEnabled(not self.diagram.gpu_viewport)
            self._geometry_changed()
            self.overlay.setGeometry(self.diagram.plot.geometry())
            self.overlay.raise_()
        elif event.type() in (
            QEvent.Type.DevicePixelRatioChange,
            QEvent.Type.ScreenChangeInternal,
            QEvent.Type.FontChange,
            QEvent.Type.StyleChange,
        ):
            if event.type() == QEvent.Type.DevicePixelRatioChange:
                self.diagram.style_curves()
            self._geometry_changed()
        elif event.type() in (QEvent.Type.Leave, QEvent.Type.Hide):
            if event.type() == QEvent.Type.Hide:
                self.diagram.window().removeEventFilter(self)
                self.cache.setEnabled(False)
                self.cache.release()
                self.overlay.highlight.invalidate()
            if (
                self.anchor is not None
                or self._pixel is not None
                or self.overlay.highlight.current is not None
            ):
                self.clear()
        elif event.type() in (QEvent.Type.MouseButtonPress, QEvent.Type.ContextMenu):
            self.clear()
        elif event.type() == QEvent.Type.MouseMove and isinstance(event, QMouseEvent):
            # Deliver the leading position immediately. Within a burst keep
            # only the latest replacement, without restarting a delay.
            point = event.position()
            if self.cursor.isChecked():
                point = QPointF(point.toPoint())
            if self._turn.isActive():
                self._pending = point if point != self._pixel else None
            elif point != self._pixel:
                self._move(point)
                if self._pixel is not None:
                    self._turn.start(0)
        return False

    def _flush(self) -> None:
        if self._pending is not None:
            self._move(self._pending)

    def _identify(self) -> None:
        """Resolve the existing hover hit once, without re-sampling or picking."""
        self._flush()
        current = self.overlay.highlight.current
        point = self._pixel
        if (
            current is None
            or point is None
            or not current.isVisible()
            or self._dwell.isActive()
            or self.cursor.isChecked()
            or not self._viewport.isVisible()
            or QApplication.activePopupWidget() is not None
        ):
            return
        for series, (left, right) in zip(
            self.series, self.overlay.highlight.layers, strict=True
        ):
            if current is left or current is right:
                if self.diagram.state.sensitivity:
                    from .result_plots import SensitivityDiagram

                    assert isinstance(self.diagram, SensitivityDiagram)
                    self._previewing = True
                    self.diagram.preview_component(
                        self.diagram.curves[series.index].path
                    )
                label = self.diagram.identification(series.index, series.name)
                if right is not None and right.isVisible():
                    label += " · Phase" if current is right else " · Magnitude"
                self.overlay.set_cursor(
                    None, None, (point.x(), point.y()), label, series.color, current
                )
                return

    def _end_preview(self) -> None:
        if self._previewing:
            from .result_plots import SensitivityDiagram

            self._previewing = False
            assert isinstance(self.diagram, SensitivityDiagram)
            self.diagram.preview_component(None)

    def _hover(self, point: QPointF) -> None:
        overlay = self.overlay
        item = overlay.highlight.pick(point)
        if item is overlay.highlight.current:
            if (
                overlay.text
                and (point - QPointF(*overlay.pointer)).manhattanLength() > 6
            ):
                overlay.set_cursor(
                    None,
                    None,
                    (point.x(), point.y()),
                    overlay.text,
                    overlay.tip_color,
                    item,
                )
            return
        self._dwell.stop()
        self._end_preview()
        overlay.set_cursor(None, None, item=item)
        if item is not None and (
            self.diagram.state.sensitivity
            or any(
                other is not None and other is not item and other.isVisible()
                for pair in overlay.highlight.layers
                for other in pair
            )
        ):
            self._dwell.start()

    def _move(self, point: QPointF) -> None:
        if not self.cursor.isChecked():
            self._cancel_moves()
            for panel in self.group:
                if panel is not self and panel.overlay.highlight.current is not None:
                    panel._invalidate_hover()
            self._hover(point)
            self._pixel = point
            return
        d = self.diagram
        pos = d.view.mapSceneToView(d.plot.mapToScene(point.toPoint()))
        self.inspect(pos.x(), pos.y(), snap=True)
        if self.anchor is not None:
            self._pixel = point

    def _frequency(self, x: float, snap: bool) -> float:
        # Capture actual points within half a logical pixel on the hovered plot.
        d = self.diagram
        low, high = d.state.log_frequency
        radius = (high - low) * 0.51 / max(1, d.view.width()) if snap else 0
        f = float_info.max if x >= log10(float_info.max) else 10.0**x
        best = float("inf")
        result = max(d.state.frequency[0], min(f, d.state.frequency[1]))
        for s in self.series:
            i = int(np.searchsorted(s.hz, f))
            for sample in s.hz[max(0, i - 1) : i + 1]:
                delta = abs(log10(sample) - x)
                if (
                    delta <= radius
                    and delta < best
                    and d.state.frequency[0] <= sample <= d.state.frequency[1]
                ):
                    best, result = delta, float(sample)
        return result

    def _select(self, f: float, y: float | None) -> Reading | None:
        state = self.diagram.state
        # The hovered curve can supply phase independently of trace visibility.
        # Magnitude-only simulation panels already exclude it from samples().
        options = [r for s in self.series if (r := s.read(f, y is not None))]
        if not options:
            return None
        lo, hi = state.ordinate
        if y is None:
            return min(
                options,
                key=lambda r: (
                    not lo <= r.magnitude <= hi,
                    r.name != self.selection,
                    not r.preferred,
                ),
            )
        chosen = min(
            options,
            key=lambda r: (
                not lo <= r.magnitude <= hi,
                abs(r.magnitude - y),
                not r.preferred,
            ),
        )
        self.selection = chosen.name
        return chosen

    def inspect(self, x: float, y: float, *, snap: bool = False) -> None:
        self._cancel_moves()
        state = self.diagram.state
        low, high = state.log_frequency
        if not (
            self.cursor.isChecked()
            and low <= x <= high
            and state.ordinate[0] <= y <= state.ordinate[1]
        ):
            self.clear()
            return
        f = self._frequency(x, snap)
        self._show(f, y)

    def _show(self, f: float, y: float) -> None:
        state = self.diagram.state
        if not state.frequency[0] <= f <= state.frequency[1]:
            self.clear()
            return
        for panel in self.group:
            panel.anchor = None
            overlay = panel.overlay
            left, right = panel.diagram.state.frequency
            if panel.paused or not left <= f <= right:
                overlay.clear_cursor()
                continue
            reading = panel._select(f, y if panel is self else None)
            dot = None
            if reading and overlay.in_view(f, reading.magnitude):
                dot = (reading.magnitude, reading.color)
            if panel is self:
                low, high = state.ordinate
                self.anchor = (f, (y - low) / (high - low))
                overlay.set_cursor(
                    f,
                    dot,
                    (log10(f), y),
                    self.field_tip(f, y) if self.field_tip else self._tip(f, reading),
                    reading.color if reading else None,
                    self._trace(reading, y) if reading else None,
                )
            else:
                overlay.set_cursor(f, dot)

    def _trace(self, reading: Reading, y: float) -> pg.PlotDataItem | None:
        """Only resolve the axis within the already selected Data Tip series."""
        primary, phase = self.overlay.highlight.layers[reading.index]
        if phase is not None and phase.isVisible() and reading.phase is not None:
            state = self.diagram.state
            bottom, top = state.phase
            low, high = state.ordinate
            position = low + (reading.phase - bottom) / (top - bottom) * (high - low)
            if bottom <= reading.phase <= top and (
                not primary.isVisible()
                or abs(position - y) < abs(reading.magnitude - y)
            ):
                return phase
        return primary if primary.isVisible() else None

    def _tip(self, f: float, reading: Reading | None) -> str:
        """Describe only the inspected quantity, using the original precision."""
        lines = [frequency(f)]
        if reading is None:
            return lines[0]
        d = self.diagram
        value = reading.magnitude
        if d.state.impedance:
            lines.append(reading.name if self.simulated else "Driver")
            magnitude = (
                number(value, significant=4) if 0 < value < 0.01 else number(value)
            )
            lines.append(f"{magnitude} Ω")
        else:
            label = " ".join(reading.name.split())
            reference, _, name = label.partition(" · ")
            if label and label != "Unknown angle":
                lines.append(reference if name == reference else label)
            if d.primary_phase:
                lines.append(number(value) + "°")
            else:
                value, unit = d.tip_value(reading.index, value, f)
                shown = (
                    number(value, significant=5)
                    if d.state.delay or d.state.sensitivity
                    else number(value)
                )
                lines.append(f"{shown} {unit}")
        if reading.phase is not None:
            lines.append(number(reading.phase) + "°")
        lines.extend(self._difference(f, reading))
        return "\n".join(lines)

    def _difference(self, f: float, reading: Reading) -> list[str]:
        from .result_plots import SolvedDiagram

        d = self.diagram
        if not isinstance(d, SolvedDiagram) or not d.extra:
            return []
        selected = d.curves[reading.index]
        if selected.slot not in (0, 3):
            return []
        pair = {}
        for i, c in enumerate(d.curves):
            if c.slot in (0, 3) and c.role == selected.role and c.comparable:
                item = self.series[i].read(f, True)
                if item and isfinite(item.magnitude):
                    pair[c.slot] = item
        if 0 not in pair or 3 not in pair:
            return []
        active, ref = pair[0], pair[3]
        if d.primary_phase:
            diff = (active.magnitude - ref.magnitude + 180) % 360 - 180
            return ["Δ Reference " + number(diff) + "°"]
        a, unit = d.tip_value(active.index, active.magnitude, f)
        b, other = d.tip_value(ref.index, ref.magnitude, f)
        if unit != other or not isfinite(a - b):
            return []
        lines = [f"Δ Reference {number(a - b)} {unit}"]
        if (
            active.phase is not None
            and ref.phase is not None
            and reading.phase is not None
        ):
            lines.append(
                "Δ Reference "
                + number((active.phase - ref.phase + 180) % 360 - 180)
                + "°"
            )
        return lines


def link_extrema(
    first: Inspection, second: Inspection, settings: QSettings | None = None
) -> None:
    """One user preference, independent of projects and their dirty state."""
    store = settings if settings is not None else QSettings(APP_NAME, APP_NAME)
    key = "diagrams/impedanceExtrema"

    def change(enabled: bool) -> None:
        store.setValue(key, enabled)
        store.sync()
        for panel in (first, second):
            panel.extrema.setChecked(enabled)

    for panel in (first, second):
        panel.extrema.setChecked(bool(store.value(key, True, type=bool)))
        panel.extrema.triggered.connect(change)
