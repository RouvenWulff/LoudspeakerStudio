"""Magnitude and optional phase layers with one shared display configuration."""

from collections.abc import Iterable
from dataclasses import replace

import pyqtgraph as pg  # type: ignore[import-untyped]
from PySide6.QtCore import QEvent, QLocale, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QHBoxLayout, QLabel

from .appearance import Theme
from .chart_renderer import install_viewport
from .curve_highlight import Layer
from .diagram_axes import (
    frequency_grid,
    frequency_labels,
    grid_path,
    linear_grid,
    tick_font,
    ticks,
)
from .diagram_controls import AxisDialog, DiagramControls
from .diagram_view import DiagramView, Samples, phase_limits
from .diagrams import Diagram
from .inspection import Inspection


class InteractiveDiagram(Diagram):
    """Reuse the engineering plot without enabling automatic zoom or resampling."""

    managed_plot = False
    coordinated_ticks = False

    def __init__(
        self,
        title: str,
        unit: str,
        scale: tuple[int, int, int],
        *,
        phase_overlay: bool = True,
        selectable: bool = False,
    ) -> None:
        super().__init__(title, unit, scale, selectable=selectable)
        self.gpu_viewport = self.managed_plot and install_viewport(
            self.plot, (self.frequency, self.ordinate, self.plot.getAxis("right"))
        )
        self.primary_phase = unit == "°"
        self.defaults = DiagramView(
            (scale[0], scale[1]),
            impedance=unit == "Ω",
            delay=unit == "ms",
            step=scale[2],
            wrapped_phase=self.primary_phase,
        )
        self.state = self.defaults
        # ViewBox alone clamps logarithmic coordinates to [-307.6, 308.2].
        # Both views receive already transformed coordinates. Keep log mode
        # on the frequency axis and each PlotDataItem, without that clamp.
        self.view.setLogMode("x", False)
        self.phase_overlay = phase_overlay
        if phase_overlay:
            self.phase_view = pg.ViewBox(enableMenu=False)
            self.phase_view.setMouseEnabled(x=False, y=False)
            self.phase_view.disableAutoRange()
            self.plot.scene().addItem(self.phase_view)
            self.right = self.plot.getAxis("right")
            self.phase_text_width = self._reserve_ordinate("right", "°")
            self.right.linkToView(self.phase_view)
            self.right.enableAutoSIPrefix(False)
            self.right.setStyle(tickLength=-3, tickFont=self.font())
            self.view.sigResized.connect(self._sync_geometry)
        self.controls = DiagramControls(
            self.plot,
            self.plot.viewport(),
            self.adjust,
            self.settings,
            self.reset,
            self.toggle_phase if phase_overlay else None,
            unit,
            self.defaults.step,
        )
        self.controls.wheel.shift_range = unit == "dB SPL"
        self.header.install_scale(self.controls.minus, self.controls.plus)
        if not selectable:
            header = self.header.layout()
            assert isinstance(header, QHBoxLayout)
            header.setContentsMargins(6, 0, 6, 0)
            header.setSpacing(3)
            pair = QHBoxLayout()
            pair.setSpacing(0)
            for button in self.header.scale:
                pair.addWidget(button)
            header.addSpacing(3)
            header.addLayout(pair)
        self.feedback = QLabel()
        self.feedback.setWordWrap(True)
        self.feedback.setTextFormat(Qt.TextFormat.PlainText)
        self.feedback.hide()
        layout = self.layout()
        assert layout is not None
        layout.addWidget(self.feedback)
        self.controls.sync(self.state)
        self._axes()
        self.inspection = Inspection(self)

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.FontChange and hasattr(self, "inspection"):
            self.update_axis_metrics()

    def update_axis_metrics(self) -> None:
        """Fit both measurement and crossover plots to the current display font."""
        self.metrics = self.fontMetrics()
        self.overhang = self.metrics.horizontalAdvance("20k") // 2 + 5
        self.axis_text_width = self._reserve_ordinate("left")
        if self.phase_overlay:
            self.phase_text_width = self._reserve_ordinate("right", "°")
        self._plot_margins(secondary=self.state.show_phase)
        self.frequency.configure(self.font(), self.overhang)
        self._label_ticks()
        self.inspection.cache.invalidate()

    def _sync_geometry(self) -> None:
        # sceneBoundingRect includes half a pixel of pen padding. The two
        # transforms must span exactly the same data rectangle.
        self.phase_view.setGeometry(self.view.mapRectToScene(self.view.rect()))

    def tip_value(
        self, index: int, value: float, frequency: float | None = None
    ) -> tuple[float, str]:
        return value, self.unit.text()

    def identification(self, index: int, name: str) -> str:
        """Return the identity of a highlighted series without reading samples."""
        return name

    def style_curves(self) -> None:
        """Refresh cosmetic pen widths for the current display density."""

    def inspection_keys(self) -> Iterable[tuple[str, QColor, bool]]:
        """Yield public labels, colors and preferred status in sample order."""
        raise NotImplementedError

    def inspection_layers(self) -> Iterable[Layer]:
        """Yield primary and optional secondary items in the same order as samples."""
        raise NotImplementedError

    def samples(self) -> Iterable[tuple[Samples, Samples, Samples | None]]:
        """Yield displayed source series, including out-of-view samples."""
        raise NotImplementedError

    def refresh_curves(self) -> None:
        """Reconcile the current selection with the active viewport."""
        raise NotImplementedError

    def settings(self) -> None:
        AxisDialog(self, self.state, self.apply_view, self.unit.text()).open()

    def adjust(self, steps: int, upper_only: bool) -> None:
        proposed = self.state.adjusted(steps, upper_only)
        if proposed is None and abs(steps) > 1:
            # Apply the valid prefix of a multi-notch gesture at a boundary.
            sign = 1 if steps > 0 else -1
            first, last = 0, abs(steps)
            while last - first > 1:
                count = (first + last) // 2
                if self.state.adjusted(sign * count, upper_only) is None:
                    last = count
                else:
                    first = count
            proposed = self.state.adjusted(sign * first, upper_only)
        if proposed is not None:
            self.apply_view(proposed)

    def toggle_phase(self, visible: bool) -> None:
        self.apply_view(replace(self.state, show_phase=visible))

    def reset(self) -> None:
        if self.state.impedance:
            self.inspection.extrema.setChecked(True)
        self.apply_view(replace(self.defaults, show_phase=self.state.show_phase))

    def apply_view(self, state: DiagramView) -> None:
        # A replacement view can change the range, never the plot quantity.
        self.state = replace(
            state,
            angular=self.defaults.angular,
            delay=self.defaults.delay,
            sensitivity=self.defaults.sensitivity,
            impedance=self.defaults.impedance,
            wrapped_phase=self.defaults.wrapped_phase,
            step=self.defaults.step,
            show_phase=self.phase_overlay and state.show_phase,
        )
        self.update_display()

    def update_display(self) -> None:
        self.feedback.hide()
        if self.state.show_phase and self.state.auto_phase:
            try:
                phases = [p for _, _, p in self.samples() if p is not None]
                if phases or not self.inspection.simulated:
                    self.state = replace(self.state, phase=phase_limits(phases))
            except ValueError as exc:
                self.feedback.setText(str(exc))
                self.feedback.show()
        # Resize signals handle geometry independently of data publications.
        if self.state != self._axis_state:
            self._axes()
            self.controls.sync(self.state)
        self.refresh_curves()
        self.inspection.refresh()

    def _axes(self) -> None:
        self._axis_state = state = self.state
        self.view.setRange(xRange=state.log_frequency, yRange=state.ordinate, padding=0)
        if self.phase_overlay:
            if self.right.isVisible() != state.show_phase:
                self._plot_margins(secondary=state.show_phase)
            self.right.setVisible(state.show_phase)
            self.phase_view.setVisible(state.show_phase)
            self.phase_view.setRange(
                xRange=state.log_frequency, yRange=state.phase, padding=0
            )
            self._sync_geometry()
        self.x_grid, x_minor = frequency_grid(state.log_frequency)
        self.y_grid, y_minor = linear_grid(state.ordinate, state.step)
        if state.angular and state.ordinate == (-180, 180):
            self.y_grid = list(range(-180, 181, 15))
        for item, xs, ys in (
            (self.major_grid, self.x_grid, self.y_grid),
            (self.minor_grid, x_minor, y_minor),
        ):
            item.setPath(grid_path(xs, ys, state.log_frequency, state.ordinate))
        self._label_ticks()

    def _label_ticks(self) -> None:
        if not hasattr(self, "x_grid"):
            return
        state = self.state
        vertical = max(1, int(self.view.height() / (self.metrics.height() + 3)))
        if not self.coordinated_ticks:
            self.frequency.set_labels(
                frequency_labels(
                    state.frequency, self.x_grid, self.view.width(), [self.font()]
                )
            )
        axes = [(self.ordinate, state.ordinate, self.y_grid, self.axis_text_width)]
        if self.phase_overlay:
            axes.append((self.right, state.phase, [0.0], self.phase_text_width))
        locale = QLocale.system()
        for axis, bounds, grid, width in axes:
            if state.angular and bounds[0] == -bounds[1]:
                # Keep the reference axis visible even on short plots.
                half = next(
                    (
                        n
                        for n in (6, 4, 3, 2)
                        if 2 * n <= vertical and bounds[1] % (15 * n) == 0
                    ),
                    1,
                )
                grid = [bounds[1] * i / half for i in range(-half + 1, half)]
                vertical = 2 * half
            labels = ticks(bounds, grid, vertical)
            suffix = "" if axis is self.ordinate and not state.angular else "°"
            labels = [
                (pos, text.replace(".", locale.decimalPoint()) + suffix)
                for pos, text in labels
            ]
            axis.setStyle(tickFont=tick_font(self.font(), labels, width))
            axis.setTicks([labels])

    def apply_theme(self, theme: Theme) -> None:
        super().apply_theme(theme)
        self.inspection.apply_theme(theme)
        if self.phase_overlay:
            self.right.setPen(theme.muted)
            self.right.setTextPen(theme.muted)
        self.feedback.setStyleSheet(f"color: {theme.text};background:{theme.header};")
        self.controls.menu.setStyleSheet(
            f"QMenu {{background:{theme.header};color:{theme.text};"
            f"border:1px solid {theme.border};}}"
            "QMenu::item {padding: 5px 20px;}"
            f"QMenu::item:selected {{background:{theme.hover};}}"
            f"QMenu::item:disabled {{color:{theme.disabled};}}"
        )
