"""Rendering adapters for immutable solved curves, with gaps at undefined values."""

from collections.abc import Iterator
from dataclasses import dataclass

import numpy as np
import pyqtgraph as pg  # type: ignore[import-untyped]
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor

from .appearance import DARK, Theme
from .diagram_view import Samples
from .interactive_diagram import InteractiveDiagram


@dataclass(frozen=True, eq=False)
class Curve:
    name: str
    hz: Samples
    magnitude: Samples
    phase: Samples
    rank: int = 0
    total: bool = False

    def color(self, theme: Theme) -> QColor:
        if self.total:
            return QColor("#ffc260" if theme == DARK else "#a94e00")
        return QColor.fromHsl(
            (187 + 137 * self.rank) % 360, 175, 170 if theme == DARK else 90
        )


class ResultDiagram(InteractiveDiagram):
    """The data arrays always remain in original Hz and physical units."""

    def __init__(self, title: str, unit: str, scale: tuple[int, int, int]) -> None:
        super().__init__(title, unit, scale)
        self.setToolTip("")
        self.inspection.simulated = True
        self.curves: list[Curve] = []
        self.layers: list[tuple[pg.PlotDataItem, pg.PlotDataItem]] = []
        self.theme = DARK

    def inspection_keys(self) -> Iterator[tuple[str, QColor, bool]]:
        for c in self.curves:
            yield c.name, c.color(self.theme), c.total

    def samples(self) -> Iterator[tuple[Samples, Samples, Samples]]:
        for c in self.curves:
            yield c.hz, c.magnitude, c.phase

    def display(self, curves: list[Curve], unit: str) -> None:
        self.unit.setText(unit)
        for left, right in self.layers:
            self.plot.removeItem(left)
            self.phase_view.removeItem(right)
        self.layers.clear()
        self.curves = curves
        for c in curves:
            left = pg.PlotDataItem(name=c.name, antialias=True, dynamicRangeLimit=None)
            right = pg.PlotDataItem(antialias=True, dynamicRangeLimit=None)
            self.plot.getPlotItem().addItem(left, ignoreBounds=True)
            right.setLogMode(True, False)
            self.phase_view.addItem(right, ignoreBounds=True)
            self.layers.append((left, right))
            for item, values in ((left, c.magnitude), (right, c.phase)):
                finite = np.isfinite(values) & (
                    np.abs(values) <= np.finfo(np.float32).max
                )
                # Keep both samples at a principal-angle wrap but break the line.
                edges = np.zeros(values.size, dtype=bool)
                edges[:-1] = finite[:-1] & finite[1:]
                if item is right:
                    edges[:-1] &= np.abs(np.diff(values)) <= 180
                isolated = finite & ~edges & ~np.roll(edges, 1)
                item.setData(
                    c.hz,
                    np.where(finite, values, np.nan),
                    connect=edges,
                    symbol="o" if isolated.any() else None,
                    symbolSize=np.where(isolated, 5, 0) if isolated.any() else 5,
                    symbolPen=None,
                )
        self.update_display()
        self._style()

    def refresh_curves(self) -> None:
        visible = False
        finite = False
        for c, (left, right) in zip(self.curves, self.layers, strict=True):
            for item, values, bounds, enabled in (
                (left, c.magnitude, self.state.magnitude, True),
                (right, c.phase, self.state.phase, self.state.show_phase),
            ):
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
            "No data"
            if not self.curves
            else ""
            if visible
            else "Outside view"
            if finite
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
            left.setPen(pg.mkPen(color, width=2.6 if c.total else 1.4))
            left.setZValue(3 if c.total else 1)
            right.setPen(pg.mkPen(color, width=1.3, style=Qt.PenStyle.DashLine))
            for item in (left, right):
                item.setSymbolBrush(color)

    def apply_theme(self, theme: Theme) -> None:
        self.theme = theme
        super().apply_theme(theme)
        self._style()
