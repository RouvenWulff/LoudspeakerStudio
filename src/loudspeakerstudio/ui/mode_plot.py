"""A normalized frequency overview with exact root tooltips."""

from functools import lru_cache
from math import log10
from typing import TYPE_CHECKING

import numpy as np
from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QHelpEvent
from PySide6.QtWidgets import QToolTip

from loudspeakerstudio.simulation.resonances import GROUPS, Band, envelope

from .appearance import Theme
from .result_plots import Curve

if TYPE_CHECKING:
    from .enclosure_layout import EnclosureDiagram, Trace


class ModeCurve(Curve):
    @property
    def pen_style(self) -> Qt.PenStyle:
        if self.dashed:
            return Qt.PenStyle.DashDotLine
        return Qt.PenStyle.DashLine if self.index else Qt.PenStyle.SolidLine

    @property
    def long_dash(self) -> bool:
        return self.index and not self.dashed

    def width(self, theme: Theme) -> float:
        return 1.8


@lru_cache(maxsize=48)
def peak_curve(
    band: Band, low: float, high: float, name: str, frozen: bool, alternate: bool
) -> ModeCurve:
    f, values = envelope(band.hz, low, high)
    return ModeCurve(
        name,
        f,
        values,
        np.zeros_like(f),
        rank=GROUPS.index(band.group),
        dashed=frozen,
        index=alternate,
    )


class ModePlot(QObject):
    def __init__(self, panel: "EnclosureDiagram") -> None:
        super().__init__(panel)
        self.panel = panel
        self.roots: list[tuple[float, str]] = []
        panel.plot.viewport().installEventFilter(self)

    def render(self, traces: tuple["Trace", ...], limit: int) -> None:
        self.roots = []
        bands = [(line, b) for line in traces for b in line.bands if b.hz]
        low = min((b.hz[0] for _, b in bands), default=100.0) * 0.78
        high = max(
            float(limit),
            max((b.hz[-1] for _, b in bands), default=1.0) * 1.04,
            low * 1.1,
        )
        low = float(f"{low:.2g}")
        high = float(np.ceil(high))
        curves: list[Curve] = []
        for line, b in bands:
            name = (
                f"{line.name} · {b.group}"
                if len(traces) > 1 or line.frozen
                else b.group
            )
            curves.append(
                peak_curve(
                    b,
                    low,
                    high,
                    name,
                    line.frozen,
                    len(traces) > 1 and bool(line.rank % 2),
                )
            )
            self.roots.extend((f, name) for f in b.hz)
        self.panel.auto_span((low, high))
        self.panel.display(
            curves,
            "Normalized",
            "No frequencies in this range. Check geometry, groups and upper frequency.",
        )

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if isinstance(event, QHelpEvent) and event.type() == QEvent.Type.ToolTip:
            v = self.panel.view
            lo, hi = self.panel.state.log_frequency
            target = lo + (hi - lo) * (
                event.pos().x() - v.sceneBoundingRect().left()
            ) / max(1, v.width())
            near = sorted(
                (abs(log10(f) - target), name, f)
                for f, name in self.roots
                if abs(log10(f) - target) * v.width() <= 8 * (hi - lo)
            )
            if near:
                QToolTip.showText(
                    event.globalPos(),
                    "\n".join(f"{name} · {f:.2f} Hz" for _, name, f in near[:10]),
                    self.panel,
                )
                return True
        return super().eventFilter(obj, event)
