"""Rendering adapters for immutable solved curves, with gaps at undefined values."""

from collections.abc import Iterator
from dataclasses import dataclass, replace
from math import ceil, floor

import numpy as np
import pyqtgraph as pg  # type: ignore[import-untyped]
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor

from .appearance import DARK, Theme
from .curve_highlight import Layer
from .diagram_view import DiagramView, Samples
from .interactive_diagram import InteractiveDiagram


@dataclass(frozen=True, eq=False)
class Curve:
    name: str
    hz: Samples
    magnitude: Samples
    phase: Samples
    rank: int = 0
    total: bool = False
    angle: float | None = None

    def color(self, theme: Theme) -> QColor:
        if self.total:
            return QColor("#F0F2F4" if theme == DARK else "#20252B")
        # Keep a signed angle's hue stable even if another sweep is incomplete.
        if self.angle is not None:
            # Advance by the golden angle per 5° of measured direction.
            period = 5 * 360 / 137.508
            hue = (187 + 360 * ((self.angle % period) / period)) % 360
            return QColor.fromHslF(hue / 360, 0.7, 0.66 if theme == DARK else 0.35)
        return QColor.fromHsl(
            (187 + 137 * self.rank) % 360, 175, 170 if theme == DARK else 90
        )


class _SolvedDiagram(InteractiveDiagram):
    """The data arrays always remain in original Hz and physical units."""

    def __init__(self, title: str, unit: str, scale: tuple[int, int, int]) -> None:
        super().__init__(title, unit, scale, phase_overlay=unit == "Ω")
        self.setToolTip("")
        self.inspection.simulated = True
        self.message = "No data"
        self.curves: list[Curve] = []
        self.layers: list[tuple[pg.PlotDataItem, pg.PlotDataItem | None]] = []
        self.theme = DARK

    def inspection_layers(self) -> Iterator[Layer]:
        yield from self.layers

    def inspection_keys(self) -> Iterator[tuple[str, QColor, bool]]:
        for c in self.curves:
            yield c.name, c.color(self.theme), c.total

    def samples(self) -> Iterator[tuple[Samples, Samples, Samples | None]]:
        for c in self.curves:
            yield (
                c.hz,
                c.phase if self.primary_phase else c.magnitude,
                c.phase if self.phase_overlay else None,
            )

    def _render(self, curves: list[Curve], unit: str, message: str) -> None:
        self.unit.setText(unit)
        self.message = message
        while len(self.layers) > len(curves):
            left, right = self.layers.pop()
            self.plot.removeItem(left)
            if right is not None:
                self.phase_view.removeItem(right)
        self.curves = curves
        for index, (hz, values, phase) in enumerate(self.samples()):
            if index == len(self.layers):
                left = pg.PlotDataItem(antialias=True, dynamicRangeLimit=None)
                self.plot.getPlotItem().addItem(left, ignoreBounds=True)
                right = None
                if self.phase_overlay:
                    right = pg.PlotDataItem(antialias=True, dynamicRangeLimit=None)
                    right.setLogMode(True, False)
                    self.phase_view.addItem(right, ignoreBounds=True)
                self.layers.append((left, right))
            left, right = self.layers[index]
            left.opts["name"] = curves[index].name
            _samples(left, hz, values, phase=self.primary_phase)
            if right is not None and phase is not None:
                _samples(right, hz, phase, phase=True)
        self.update_display()
        self._style()

    def refresh_curves(self) -> None:
        visible = False
        finite = False
        for c, (left, right) in zip(self.curves, self.layers, strict=True):
            for item, values, bounds, enabled in (
                (
                    left,
                    c.phase if self.primary_phase else c.magnitude,
                    self.state.magnitude,
                    True,
                ),
                (right, c.phase, self.state.phase, self.state.show_phase),
            ):
                if item is None:
                    continue
                lo, hi = self.state.frequency
                inside = (
                    (c.hz >= lo)
                    & (c.hz <= hi)
                    & (values >= bounds[0])
                    & (values <= bounds[1])
                )
                show = enabled and bool(inside.any())
                item.setVisible(show)
                visible |= show
                finite |= bool(np.isfinite(values).any()) and enabled
        message = (
            self.message
            if not self.curves
            else ""
            if visible
            else "Outside view"
            if finite
            else "Undefined phase"
            if self.primary_phase
            else "∞ Ω"
            if self.state.impedance
            else "−∞ dB"
        )
        self.empty.setText(message)
        self.empty.setVisible(bool(message))
        self.plot.setAccessibleName(
            " · ".join(
                [
                    self.title.text(),
                    self.unit.text(),
                    message,
                    *(c.name for c in self.curves),
                ]
            )
        )

    def _style(self) -> None:
        for c, (left, right) in zip(self.curves, self.layers, strict=True):
            color = c.color(self.theme)
            _style_curve(left, c, self.theme)
            if right is not None:
                right.setPen(pg.mkPen(color, width=1.3, style=Qt.PenStyle.DashLine))
                right.setSymbolBrush(color)

    def apply_theme(self, theme: Theme) -> None:
        self.theme = theme
        super().apply_theme(theme)
        self._style()


def _samples(
    item: pg.PlotDataItem, hz: Samples, values: Samples, *, phase: bool
) -> None:
    """Break lines at unavailable samples and principal phase wraps."""
    finite = np.isfinite(values) & (np.abs(values) <= np.finfo(np.float32).max)
    # Keep both samples at a principal-angle wrap but break the line.
    edges = np.zeros(values.size, dtype=bool)
    edges[:-1] = finite[:-1] & finite[1:]
    if phase:
        edges[:-1] &= np.abs(np.diff(values)) <= 180
    isolated = finite & ~edges & ~np.roll(edges, 1)
    item.setData(
        hz,
        np.where(finite, values, np.nan),
        connect=edges,
        symbol="o" if isolated.any() else None,
        symbolSize=np.where(isolated, 5, 0) if isolated.any() else 5,
        symbolPen=None,
    )


def _style_curve(item: pg.PlotDataItem, curve: Curve, theme: Theme) -> None:
    color = curve.color(theme)
    item.setPen(pg.mkPen(color, width=2.6 if curve.total else 1.4))
    item.setZValue(3 if curve.total else 1)
    item.setSymbolBrush(color)


class ResultDiagram(_SolvedDiagram):
    """SPL and impedance with an optional secondary impedance phase axis."""

    def display(self, curves: list[Curve], unit: str, message: str = "No data") -> None:
        self._render(curves, unit, message)


class TraceDiagram(_SolvedDiagram):
    """Wrapped reference phase or measured system levels for each direction."""

    def __init__(
        self, title: str, unit: str, scale: tuple[int, int, int] | None
    ) -> None:
        assert scale is not None
        super().__init__(title, unit, scale)
        self.automatic = True
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)

    @property
    def traces(self) -> list[pg.PlotDataItem]:
        return [left for left, _ in self.layers]

    def apply_view(self, state: DiagramView) -> None:
        previous = self.state.magnitude
        super().apply_view(state)
        if self.state.magnitude != previous:
            self.automatic = False

    def reset(self) -> None:
        super().reset()
        self.automatic = True

    def fit_levels(self, curves: list[Curve]) -> None:
        """Fit available directions together, independent of individual visibility."""
        if self.primary_phase:
            return
        limits: list[float] = []
        for curve in curves:
            finite = curve.magnitude[np.isfinite(curve.magnitude)]
            if finite.size:
                limits.extend((float(finite.min()), float(finite.max())))
        if not limits:
            return
        # Intersect the proposed view before computing padding. Keep the
        # current view when the entire sweep lies outside the display range.
        bottom, top = self.defaults.vertical_limits
        minimum, maximum = max(bottom, min(limits)), min(top, max(limits))
        if minimum > maximum:
            return
        step = max(5, 5 * ceil((maximum - minimum) / 50))
        low = max(bottom, step * floor((minimum - 1) / step))
        high = min(top, step * ceil((maximum + 1) / step))
        self.defaults = replace(self.defaults, magnitude=(low, high))
        if self.automatic:
            self.state = replace(self.state, magnitude=self.defaults.magnitude)

    def display(self, curves: list[Curve], message: str, unit: str) -> None:
        self._render(curves, unit, message)
