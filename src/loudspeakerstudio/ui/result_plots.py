"""Rendering adapters for immutable solved curves, with gaps at undefined values."""

from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, replace
from math import ceil, floor
from typing import TYPE_CHECKING

import numpy as np
import pyqtgraph as pg  # type: ignore[import-untyped]
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import QLabel

from .appearance import DARK, Theme
from .curve_highlight import Layer
from .curve_styles import REFERENCE, SPATIAL, angular, driver, themed
from .diagram_view import DiagramView, Limits, Samples
from .interactive_diagram import InteractiveDiagram
from .spatial_details import AAEA

if TYPE_CHECKING:
    from .axis_links import AxisLinks
    from .diagram_layout import Presentation


@dataclass(frozen=True, eq=False)
class Curve:
    name: str
    hz: Samples
    magnitude: Samples
    phase: Samples
    rank: int = 0
    total: bool = False
    angle: float | None = None
    dashed: bool = False
    index: bool = False
    origin: str = ""

    metric: str = ""
    plane: str = ""

    @property
    def style(self) -> tuple[int, bool, float | None, bool, str, bool]:
        return self.rank, self.total, self.angle, self.dashed, self.metric, self.index

    def width(self, theme: Theme) -> float:
        if self.total:
            return 1.8
        if self.angle is not None:
            return 1.2 if theme == DARK else 1.3
        return 1.4 if self.index else 1.3

    def color(self, theme: Theme) -> QColor:
        if self.metric:
            return themed(SPATIAL[self.metric], theme)
        if self.angle is not None:
            return angular(self.angle, theme)
        if self.total:
            return themed(REFERENCE, theme)
        return driver(self.rank, theme)


class SolvedDiagram(InteractiveDiagram):
    """The data arrays always remain in original Hz and physical units."""

    managed_plot = True
    view_changed = Signal(object)
    axes: "AxisLinks | None" = None
    preferences: "Presentation"
    link_frequency: QAction
    link_level: QAction | None = None
    level_group: str | None = None
    frequency_ticks: list[tuple[float, str]] | None = None

    def apply_view(self, state: DiagramView) -> None:
        previous = self.state
        if previous != state:
            pointer = self.inspection.pointer()
            super().apply_view(state)
            self.view_changed.emit(previous)
            if pointer:
                pointer[0].repick(pointer[1])

    def reset(self) -> None:
        magnitude = (
            self.axes.reset_level(self) if self.axes else self.defaults.magnitude
        )
        self.apply_view(
            replace(
                self.defaults, magnitude=magnitude, show_phase=self.state.show_phase
            )
        )

    def __init__(self, title: str, unit: str, scale: tuple[int, int, int]) -> None:
        super().__init__(title, unit, scale, phase_overlay=unit == "Ω", selectable=True)
        self.setToolTip("")
        self.inspection.simulated = True
        if unit.startswith("dB"):
            # Keep the header controls stationary across reference changes.
            self.unit.setAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            self.unit.setMinimumWidth(
                max(
                    self.unit.fontMetrics().horizontalAdvance(label)
                    for label in ("dB SPL", "dB rel.", "DI (dB)")
                )
            )
        self.selector.title.choices.aboutToShow.connect(self.inspection.clear)
        self.message = "No data"
        self.curves: list[Curve] = []
        self.layers: list[tuple[pg.PlotDataItem, pg.PlotDataItem | None]] = []
        self.theme = DARK

    def release_results(self) -> None:
        """Drop all buffers and graphic layers, including a suspended sweep."""
        self.inspection.selection = None
        self._render([], self.unit.text(), "No data")

    def inspection_layers(self) -> Iterator[Layer]:
        yield from self.layers

    def identification(self, index: int, name: str) -> str:
        c = self.curves[index]
        if c.angle is not None and c.plane:
            sign = "+" if c.angle > 0 else ""
            label = f"{c.plane} · {sign}{name}".replace("-", "−")
            if c.origin == "System symmetry":
                return label + " · Mirrored"
            if c.origin == "Shared measured axis":
                return label + " · Shared axis"
            return label
        if c.metric == AAEA:
            return f"{AAEA} (AAEA)"
        return c.metric or name

    def inspection_keys(self) -> Iterator[tuple[str, QColor, bool]]:
        for c in self.curves:
            yield c.name, c.color(self.theme), c.total

    def ordinate_values(self, c: Curve) -> Samples:
        return c.phase if self.primary_phase else c.magnitude

    def samples(self) -> Iterator[tuple[Samples, Samples, Samples | None]]:
        for c in self.curves:
            yield (
                c.hz,
                self.ordinate_values(c),
                c.phase if self.phase_overlay else None,
            )

    def _render(self, curves: list[Curve], unit: str, message: str) -> None:
        restyle = len(curves) != len(self.curves) or any(
            old.style != new.style for old, new in zip(self.curves, curves, strict=True)
        )
        if self.unit.text() != unit:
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
            _set_samples(left, hz, values, phase=self.primary_phase)
            if right is not None and phase is not None:
                _set_samples(right, hz, phase, phase=True)
        self.update_display()
        if restyle:
            self.style_curves()

    def refresh_curves(self) -> None:
        visible = False
        finite = False
        for c, (left, right) in zip(self.curves, self.layers, strict=True):
            for item, values, bounds, enabled in (
                (
                    left,
                    self.ordinate_values(c),
                    self.state.ordinate,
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
                show = enabled and (
                    bool(inside.any())
                    or _crosses_view(
                        c.hz,
                        values,
                        self.state,
                        bounds,
                        phase=item is right or self.primary_phase,
                    )
                )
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

    def style_curves(self) -> None:
        ratio = self.devicePixelRatioF()
        for c, (left, right) in zip(self.curves, self.layers, strict=True):
            color = c.color(self.theme)
            _style_curve(left, c, color, c.width(self.theme) * ratio)
            if right is not None:
                right.setPen(
                    pg.mkPen(color, width=1.3 * ratio, style=Qt.PenStyle.DashLine)
                )
                right.setSymbolBrush(color)

    def apply_theme(self, theme: Theme) -> None:
        self.theme = theme
        super().apply_theme(theme)
        self.style_curves()


def _crosses_view(
    hz: Samples, values: Samples, state: DiagramView, bounds: Limits, *, phase: bool
) -> bool:
    """Keep connected segments crossing a zoomed view without a vertex inside."""
    lo, hi = state.frequency
    low, high = bounds
    if len(hz) < 2 or hz[0] > hi or hz[-1] < lo:
        return False
    valid = np.isfinite(values) & (np.abs(values) <= np.finfo(np.float32).max)
    spans = valid[:-1] & valid[1:] & (hz[1:] >= lo) & (hz[:-1] <= hi)
    if phase:
        spans &= np.abs(np.diff(values)) <= 180
    if not spans.any():
        return False
    x0, x1 = np.log10(hz[:-1][spans]), np.log10(hz[1:][spans])
    y0, y1 = values[:-1][spans], values[1:][spans]
    left, right = state.log_frequency
    slope = np.divide(y1 - y0, x1 - x0, out=np.zeros_like(x0), where=x1 > x0)
    a = y0 + slope * np.maximum(0, left - x0)
    b = y1 - slope * np.maximum(0, x1 - right)
    return bool(((np.minimum(a, b) <= high) & (np.maximum(a, b) >= low)).any())


type PlotData = dict[str, object]
_batch: ContextVar[dict[tuple[int, bool], tuple[Samples, PlotData]] | None] = (
    ContextVar("plot_samples", default=None)
)


@contextmanager
def sample_batch() -> Iterator[None]:
    """Share conversion only within one synchronous display publication."""
    cache: dict[tuple[int, bool], tuple[Samples, PlotData]] = {}
    token = _batch.set(cache)
    try:
        yield
    finally:
        cache.clear()
        _batch.reset(token)


def _set_samples(
    item: pg.PlotDataItem, hz: Samples, values: Samples, *, phase: bool
) -> None:
    cache = _batch.get()
    key = id(values), phase
    if cache is not None and key in cache:
        _, data = cache[key]
    else:
        data = _samples(values, phase)
        if cache is not None:
            # Keep the source alive until reset, so IDs cannot be recycled.
            cache[key] = values, data
    item.setData(x=hz, **data)


def _samples(values: Samples, phase: bool) -> PlotData:
    """Break lines at unavailable samples and principal phase wraps."""
    finite = np.isfinite(values) & (np.abs(values) <= np.finfo(np.float32).max)
    # Keep both samples at a principal-angle wrap but break the line.
    edges = np.zeros(values.size, dtype=bool)
    edges[:-1] = finite[:-1] & finite[1:]
    if phase:
        edges[:-1] &= np.abs(np.diff(values)) <= 180
    isolated = finite & ~edges & ~np.roll(edges, 1)
    markers = isolated.any()
    return {
        "y": np.where(finite, values, np.nan),
        "connect": edges,
        "symbol": "o" if markers else None,
        "symbolSize": np.where(isolated, 5, 0) if markers else 5,
        "symbolPen": None,
    }


def _style_curve(
    item: pg.PlotDataItem, curve: Curve, color: QColor, width: float
) -> None:
    style = Qt.PenStyle.DashLine if curve.dashed else Qt.PenStyle.SolidLine
    pen = pg.mkPen(color, width=width, style=style)
    if curve.dashed:
        pen.setCapStyle(Qt.PenCapStyle.FlatCap)
    item.setPen(pen)
    item.setZValue(3 if curve.total else 1)
    item.setSymbolBrush(color)


class ResultDiagram(SolvedDiagram):
    """SPL and impedance with an optional secondary impedance phase axis."""

    def display(self, curves: list[Curve], unit: str, message: str = "No data") -> None:
        self._render(curves, unit, message)


def fitted_levels(curves: Iterable[Curve], bounds: Limits) -> Limits | None:
    limits: list[float] = []
    for curve in curves:
        if curve.index:
            continue
        finite = curve.magnitude[np.isfinite(curve.magnitude)]
        if finite.size:
            limits.extend((float(finite.min()), float(finite.max())))
    if not limits:
        return None
    # Intersect the proposed view before computing padding. Keep the
    # current view when the entire sweep lies outside the display range.
    bottom, top = bounds
    minimum, maximum = max(bottom, min(limits)), min(top, max(limits))
    if minimum > maximum:
        return None
    step = max(5, 5 * ceil((maximum - minimum) / 50))
    low = max(bottom, step * floor((minimum - 1) / step))
    high = min(top, step * ceil((maximum + 1) / step))
    return low, high


class TraceDiagram(SolvedDiagram):
    """Wrapped reference phase or measured system levels for each direction."""

    def __init__(
        self, title: str, unit: str, scale: tuple[int, int, int] | None
    ) -> None:
        assert scale is not None
        super().__init__(title, unit, scale)
        self.automatic = True
        self.retained_generation: int | None = None
        self.pending = QLabel("Previous result · Updating…", self.inspection.overlay)
        self.pending.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.pending.setAutoFillBackground(True)
        self.pending.move(6, 6)
        self.pending.hide()
        self._delay = QTimer(self)
        self._delay.setSingleShot(True)
        self._delay.timeout.connect(self.pending.show)
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)

    @property
    def traces(self) -> list[pg.PlotDataItem]:
        return [left for left, _ in self.layers]

    def apply_view(self, state: DiagramView) -> None:
        if state.magnitude != self.state.magnitude:
            self.automatic = False
        super().apply_view(state)

    def reset(self) -> None:
        # Reset is automatic even when it changes the previous manual range.
        was_manual = not self.automatic
        self.automatic = True
        previous = self.state
        super().apply_view(
            replace(
                self.defaults,
                magnitude=self.axes.reset_level(self)
                if self.axes
                else self.defaults.magnitude,
                show_phase=self.state.show_phase,
                directivity=self.state.directivity,
            )
        )

        if was_manual and previous == self.state and self.axes:
            self.preferences.save_view(self.state, True)

    def fit_levels(self, curves: list[Curve]) -> None:
        """Fit available directions together, independent of individual visibility."""
        if self.primary_phase:
            return
        fit = fitted_levels(curves, self.defaults.vertical_limits)
        if not fit:
            return
        low, high = fit
        self.defaults = replace(self.defaults, magnitude=(low, high))
        if self.automatic:
            self.state = replace(self.state, magnitude=self.defaults.magnitude)

    def _resume(self) -> None:
        if self.retained_generation is not None:
            self._delay.stop()
            self.pending.hide()
            self.retained_generation = None
            self.inspection.paused = False
            self.setAccessibleDescription("")
            self.setToolTip("")

    def release_results(self) -> None:
        self._resume()
        super().release_results()

    def suspend(self, generation: int | None) -> None:
        if generation is not None and self.curves:
            if self.retained_generation is None:
                self.retained_generation = generation
                self.inspection.pause()
                self.setAccessibleDescription(self.pending.text())
                self.setToolTip(self.pending.text())
                self.pending.adjustSize()
                self._delay.start(150)
            return
        self._resume()
        self.setToolTip("")
        self._render([], self.unit.text(), "Updating…")

    def display(self, curves: list[Curve], message: str, unit: str) -> None:
        self._resume()
        self._render(curves, unit, message)


class SpinoramaDiagram(TraceDiagram):
    """Project index curves onto the common viewport for rendering and hit tests."""

    def __init__(
        self, title: str, unit: str, scale: tuple[int, int, int] | None
    ) -> None:
        super().__init__(title, unit, scale)
        self.defaults = self.state = replace(self.state, directivity=(-10, 20))
        menu = self.controls.menu
        menu.addSeparator()
        self.settings_action = menu.addAction("Spatial Calculation Settings…")
        self._indices: dict[Curve, Samples] = {}
        self._offset = self._index_zero()

    def _index_zero(self) -> float:
        if self.state.di_only:
            return 0.0
        low, high = self.state.magnitude
        return low + 0.10 * (high - low)

    def _project(self, curve: Curve) -> Samples:
        if self.state.di_only:
            return curve.magnitude
        return curve.magnitude + self._offset

    def ordinate_values(self, c: Curve) -> Samples:
        return self._indices[c] if c.index else c.magnitude

    def tip_value(
        self, index: int, value: float, frequency: float | None = None
    ) -> tuple[float, str]:
        curve = self.curves[index]
        if not curve.index:
            return super().tip_value(index, value)
        if frequency is not None and not self.state.di_only:
            # Read the original samples even when a tiny DI could be lost to
            # rounding during translation to the acoustic display coordinates.
            series = replace(self.inspection.series[index], values=curve.magnitude)
            reading = series.read(frequency, False)
            if reading is not None:
                return reading.magnitude, "dB"
        return value - self._offset, "dB"

    def reset(self) -> None:
        if self.state.di_only:
            self.apply_view(
                replace(
                    self.state,
                    frequency=self.defaults.frequency,
                    directivity=self.defaults.directivity,
                )
            )
        else:
            super().reset()

    def _render(self, curves: list[Curve], unit: str, message: str) -> None:
        # Empty and withdrawn publications carry no new selection evidence.
        if curves:
            di_only = all(c.index for c in curves)
            if di_only != self.state.di_only:
                self.state = replace(self.state, di_only=di_only)
                for button, verb in (
                    (self.controls.minus, "Decrease"),
                    (self.controls.plus, "Increase"),
                ):
                    quantity = "DI" if di_only else "level"
                    hint = f"{verb} upper {quantity} limit by {self.state.step} dB"
                    button.setAccessibleName(hint)
                    button.setToolTip(hint)
        self._offset = self._index_zero()
        self._indices = {c: self._project(c) for c in curves if c.index}
        super()._render(curves, "DI (dB)" if self.state.di_only else unit, message)

    def update_display(self) -> None:
        # A range or translation can change the origin without new samples.
        offset = self._index_zero()
        if self._offset != offset:
            self._offset = offset
            for c, (line, _) in zip(self.curves, self.layers, strict=True):
                if c.index:
                    self._indices[c] = self._project(c)
                    _set_samples(line, c.hz, self._indices[c], phase=False)
        super().update_display()
