"""Rendering adapters for immutable solved curves, with gaps at undefined values."""

from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, replace
from math import ceil, floor, log10
from typing import TYPE_CHECKING
from uuid import UUID

import numpy as np
import pyqtgraph as pg  # type: ignore[import-untyped]
from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QAction,
    QBrush,
    QColor,
    QImage,
    QMouseEvent,
    QPainter,
    QPen,
    QTransform,
)
from PySide6.QtWidgets import QGraphicsPathItem

from .appearance import DARK, Theme
from .curve_highlight import Layer
from .curve_styles import (
    COMPONENTS,
    ENDPOINTS,
    INDIVIDUAL_TRIALS,
    REFERENCE,
    SPATIAL,
    angular,
    driver,
    themed,
)
from .diagram_legend import PlotLegend, entry
from .diagram_view import SPL_BOUNDS, DiagramView, Limits, Samples
from .inspection_overlay import Annotation
from .interactive_diagram import InteractiveDiagram
from .spatial_details import AAEA
from .tolerance_bands import BAND_Z, band_color, band_path, tint
from .tolerance_peak import wash
from .update_indicator import UpdateIndicator

if TYPE_CHECKING:
    from .axis_links import AxisLinks
    from .diagram_layout import Presentation


def comparison_color(slot: int, theme: Theme) -> QColor:
    colors = (
        ("#ffad59", "#c6a2ff", "#45d4be")
        if theme == DARK
        else ("#b75000", "#763fb7", "#007969")
    )
    return QColor(colors[slot - 1])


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
    slot: int = 0
    owner: str = ""
    path: UUID | None = None
    comparable: bool = True
    level_unit: str = ""
    band: str = ""
    faint: bool = False
    emphasis: bool = False
    tolerance: bool = False
    peak: float = float("nan")
    peak_hz: float = float("nan")
    coverage: int = 95
    subdued: bool = False

    def focused(self, uid: UUID | None) -> "Curve":
        """Style a visible component without changing its persistent selection."""
        selected = uid is not None and uid == self.path
        return replace(
            self, emphasis=selected, subdued=uid is not None and not selected
        )

    @property
    def role(self) -> tuple[object, ...]:
        return self.metric, self.angle, self.path

    @property
    def long_dash(self) -> bool:
        return (
            self.band == "worst"
            or self.slot == 1
            and (self.index or (self.angle is not None and self.angle < 0))
        )

    @property
    def pen_style(self) -> Qt.PenStyle:
        style = Qt.PenStyle
        if self.slot:
            return (style.DashLine, style.DotLine, style.DashDotLine)[self.slot - 1]
        if self.tolerance and self.path is not None:
            cycle = self.rank // len(COMPONENTS)
            return (style.SolidLine, style.DashLine, style.DashDotLine, style.DotLine)[
                cycle % 4
            ]
        return style.DashLine if self.dashed else style.SolidLine

    @property
    def style(
        self,
    ) -> (
        tuple[int, bool, float | None, bool, str, bool, int]
        | tuple[int, bool, float | None, bool, str, bool, int, str, bool, bool, bool]
    ):
        return (
            self.rank,
            self.total,
            self.angle,
            self.dashed,
            self.metric,
            self.index,
            self.slot,
            self.band,
            self.faint,
            self.emphasis,
            self.tolerance,
        )

    def width(self, theme: Theme) -> float:
        if self.emphasis:
            return 2.5
        if self.subdued:
            return 1.0
        if self.faint:
            return 0.9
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
        if self.slot:
            return comparison_color(self.slot, theme)
        if self.total:
            return themed(REFERENCE, theme)
        if self.faint:
            color = themed(INDIVIDUAL_TRIALS, theme)
            color.setAlpha(58 if theme == DARK else 46)
            return color
        if self.band:
            return band_color(theme, self.band)
        if self.tolerance:
            if self.path is not None:
                ink = themed(COMPONENTS[self.rank % len(COMPONENTS)], theme)
                if self.subdued:
                    ink.setAlpha(102)
                return ink
            return themed(ENDPOINTS[int(self.rank == 4)], theme)
        return driver(self.rank, theme)


class SolvedDiagram(InteractiveDiagram):
    """The data arrays always remain in original Hz and physical units."""

    plot_legend: PlotLegend
    managed_plot = True
    view_changed = Signal(object)
    component_clicked = Signal(object)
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
        if self.state.impedance:
            self.inspection.extrema.setChecked(True)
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
        self.column_span = 1
        self.selector.title.choices.aboutToShow.connect(self.inspection.clear)
        self.message = "No data"
        self.bands: dict[str, QGraphicsPathItem] = {}
        self.curves: list[Curve] = []
        self.primary: list[Curve] = []
        self.extra: list[Curve] = []
        self.active_label = ""
        self.hidden_roles: frozenset[object] = frozenset()
        self._primary_unit = unit
        self.layers: list[tuple[pg.PlotDataItem, pg.PlotDataItem | None]] = []
        self.theme = DARK

    def release_results(self) -> None:
        """Drop all buffers and graphic layers, including a suspended sweep."""
        self.inspection.selection = None
        self.extra = []
        self.active_label = ""
        self._render([], self.unit.text(), "No data")

    def inspection_layers(self) -> Iterator[Layer]:
        yield from self.layers

    def identification(self, index: int, name: str) -> str:
        c = self.curves[index]
        owner = c.owner or self.active_label
        prefix = owner + " · " if owner else ""
        name = c.name
        if c.angle is not None and c.plane:
            sign = "+" if c.angle > 0 else ""
            label = prefix + f"{c.plane} · {sign}{name}".replace("-", "−")
            if c.origin in ("System symmetry", "Driver symmetry"):
                return label + " · Mirrored"
            if c.origin == "Shared measured axis":
                return label + " · Shared axis"
            return label
        if c.metric == AAEA:
            return prefix + f"{AAEA} (AAEA)"
        return prefix + (c.metric or name)

    def legend_name(self, index: int) -> str:
        """Keep individual trial numbers and the directivity plane in tips."""
        c = self.curves[index]
        owner = c.owner or self.active_label
        prefix = owner + " · " if owner else ""
        if (c.faint or c.band) and c.origin:
            return prefix + c.origin
        if c.angle is None or not c.plane:
            return self.identification(index, c.name)
        angle = str(abs(float(c.angle))).removesuffix(".0")
        sign = "+" if c.angle > 0 else "−" if c.angle < 0 else ""
        suffix = {
            "System symmetry": " · Mirrored",
            "Driver symmetry": " · Mirrored",
            "Shared measured axis": " · Shared axis",
        }.get(c.origin, "")
        qualifier = c.name.partition("°")[2]
        return f"{prefix}{sign}{angle}°{qualifier}{suffix}"

    def inspection_keys(self) -> Iterator[tuple[str, QColor, bool]]:
        for c in self.curves:
            owner = c.owner or self.active_label
            yield (
                (owner + " · " if owner else "") + c.name,
                c.color(self.theme),
                c.total and not c.slot,
            )

    def ordinate_values(self, c: Curve) -> Samples:
        return c.phase if self.primary_phase else c.magnitude

    def samples(self) -> Iterator[tuple[Samples, Samples, Samples | None]]:
        for c in self.curves:
            yield (
                c.hz,
                self.ordinate_values(c),
                c.phase if self.phase_overlay else None,
            )

    def _unchanged_samples(self, old: Curve, new: Curve) -> bool:
        return False

    def _draw(self, curves: list[Curve], unit: str, message: str) -> None:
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
        previous = self.curves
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
            if index < len(previous) and self._unchanged_samples(
                previous[index], curves[index]
            ):
                continue
            _set_samples(left, hz, values, phase=self.primary_phase)
            if right is not None and phase is not None:
                _set_samples(right, hz, phase, phase=True)
        self.update_display()
        if restyle:
            self.style_curves()

    def overlays(self, label: str, extra: list[Curve]) -> None:
        if (
            self.active_label != label
            or len(self.extra) != len(extra)
            or any(
                old.magnitude is not new.magnitude
                or old.owner != new.owner
                or old.slot != new.slot
                or old.comparable != new.comparable
                or old.role != new.role
                for old, new in zip(self.extra, extra, strict=True)
            )
        ):
            self.active_label = label
            self.extra = extra
            self._render(self.primary, self._primary_unit, self.message)

    def _render(self, curves: list[Curve], unit: str, message: str) -> None:
        self.primary = curves
        self._primary_unit = unit
        extra = self.extra
        if extra:
            extra = [
                c
                for c in extra
                if not (
                    (c.metric and c.metric in self.hidden_roles)
                    or (c.angle is not None and c.angle in self.hidden_roles)
                )
            ]
            if not curves and unit.startswith("dB"):
                unit = next(
                    (c.level_unit for c in extra if c.level_unit and not c.index), unit
                )
            if unit in ("dB SPL", "dB rel."):
                extra = [
                    c
                    for c in extra
                    if c.index or not c.level_unit or c.level_unit == unit
                ]
        self._draw(curves + extra if extra else curves, unit, message)

    def refresh_curves(self) -> None:
        # A zoom can show the interior of a band even with both edges
        # outside. Keep its two legend and export traces together.
        fills: set[str] = set()
        if self.bands:
            x0, x1 = self.state.log_frequency
            y0, y1 = self.state.ordinate
            area = QRectF(x0, y0, x1 - x0, y1 - y0)
            fills = {
                name
                for name, item in self.bands.items()
                if item.path().intersects(area)
            }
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
                    c.band in fills
                    or bool(inside.any())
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
            else "Undefined |ΔSPL|"
            if self.state.sensitivity
            else "−∞ dB"
        )
        if hasattr(self, "plot_legend"):
            self.plot_legend.sync()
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

    def _styled(self) -> Iterable[Curve]:
        return self.curves

    def style_curves(self) -> None:
        ratio = self.devicePixelRatioF()
        for c, (left, right) in zip(self._styled(), self.layers, strict=True):
            for item, phase in ((left, False), (right, True)):
                if item is not None:
                    key = entry(c, "", self.theme, phase)
                    pen = key.pen()
                    # View transforms must never stretch the screen stroke.
                    pen.setCosmetic(True)
                    pen.setWidthF(key.width * ratio)
                    item.setPen(pen)
                    item.setSymbolBrush(key.color)
            if c.band:
                left.setZValue(BAND_Z[c.band] + 1)
            else:
                left.setZValue(
                    4 if c.emphasis else 3 if c.total else 0.5 if c.faint else 1
                )

    def apply_theme(self, theme: Theme) -> None:
        self.theme = theme
        super().apply_theme(theme)
        self.style_curves()
        if hasattr(self, "plot_legend"):
            self.plot_legend.sync()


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


class ResultDiagram(SolvedDiagram):
    """SPL and impedance with an optional secondary impedance phase axis."""

    presentation_changed = Signal()

    def _fill(self, curves: list[Curve]) -> None:
        first: dict[str, Curve] = {}
        used = set()
        for c in curves:
            if not c.band:
                continue
            if c.band not in first:
                first[c.band] = c
                continue
            other = first.pop(c.band)
            if not np.array_equal(other.hz, c.hz):
                raise ValueError("Tolerance edges must share the same grid")
            if c.band not in self.bands:
                item = QGraphicsPathItem()
                item.setPen(QPen(Qt.PenStyle.NoPen))
                item.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
                self.plot.getPlotItem().addItem(item, ignoreBounds=True)
                item.setZValue(BAND_Z[c.band])
                self.bands[c.band] = item
            used.add(c.band)
            self.bands[c.band].setBrush(tint(self.theme, c.band, c.coverage))
            self.bands[c.band].setPath(
                band_path(np.log10(c.hz), other.magnitude, c.magnitude)
            )
        for name in self.bands.keys() - used:
            self.plot.removeItem(self.bands.pop(name))

    def _draw(self, curves: list[Curve], unit: str, message: str) -> None:
        if self.bands or any(c.band for c in curves):
            self._fill(curves)
        super()._draw(curves, unit, message)
        self.presentation_changed.emit()

    _transition: tuple[float, float] | None = None
    _stroke_key: tuple[object, ...] | None = None

    def plot_bounds(self) -> QRectF:
        bounds: QRectF = self.plot.viewportTransform().mapRect(
            self.view.mapRectToScene(self.view.rect())
        )
        return bounds

    def style_curves(self) -> None:
        super().style_curves()
        self._stroke_key = None
        if self.bands:
            for c in self.curves:
                if c.band in self.bands:
                    self.bands[c.band].setBrush(tint(self.theme, c.band, c.coverage))
        if self._transition:
            self.set_transition(self._transition)
        self.presentation_changed.emit()

    def set_transition(self, band: tuple[float, float] | None) -> None:
        """Color the existing sum stroke in one pass, independent of sample spacing."""
        if band is None and self._transition is None:
            return
        self._transition = band
        rect = self.plot_bounds()
        ratio = self.devicePixelRatioF()
        lo, hi = self.state.log_frequency
        key = (band, rect.left(), rect.width(), ratio, lo, hi, self.theme)
        if key == self._stroke_key:
            return
        self._stroke_key = key
        for curve, (item, _) in zip(self.curves, self.layers, strict=True):
            if curve.slot or not curve.total:
                continue
            pen = QPen(item.opts["pen"])
            normal = curve.color(self.theme)
            pen.setColor(normal)
            if (
                band
                and rect.width() > 0
                and band[0] < self.state.frequency[1]
                and band[1] > self.state.frequency[0]
            ):
                # A single row of physical pixels avoids gradient quantization
                # at high zoom. Map its texels back into log10 plot coordinates.
                scale = (hi - lo) / (rect.width() * ratio)
                origin = lo - rect.left() * ratio * scale
                width = max(1, ceil(self.plot.viewport().width() * ratio))
                start, end = (
                    max(0, min(width, round((log10(hz) - origin) / scale)))
                    for hz in band
                )
                row = QImage(width, 1, QImage.Format.Format_RGB32)
                row.fill(normal)
                with QPainter(row) as painter:
                    painter.fillRect(
                        start, 0, end - start, 1, QColor(self.theme.symbol_accent)
                    )
                brush = QBrush(row)
                brush.setTransform(QTransform(scale, 0, 0, 1, origin, 0))
                pen.setBrush(brush)
            item.setPen(pen)
            self.inspection.cache.invalidate()
            self.inspection.overlay.highlight.restyled(item)
            self.inspection.overlay.update()
            break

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
        self.pending = UpdateIndicator(self, self.inspection.overlay)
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

    def fit_levels(self, curves: list[Curve], *, absolute: bool = False) -> None:
        """Fit available directions together, independent of individual visibility."""
        if self.primary_phase:
            return
        fit = (
            SPL_BOUNDS
            if absolute
            else fitted_levels(curves, self.defaults.vertical_limits)
        )
        if not fit:
            return
        low, high = fit
        self.defaults = replace(self.defaults, magnitude=(low, high))
        if self.automatic:
            self.state = replace(self.state, magnitude=self.defaults.magnitude)

    def release_results(self) -> None:
        self.pending.finish()
        self.retained_generation = None
        self.inspection.paused = False
        super().release_results()

    def suspend(self, generation: int | None) -> None:
        self.pending.wait()
        if generation is not None and self.curves:
            if self.retained_generation is None:
                self.retained_generation = generation
                self.inspection.pause()
                self.setToolTip("")
            return
        self.retained_generation = None
        self.inspection.paused = False
        self.setToolTip("")
        self._render([], self.unit.text(), "")

    def display(self, curves: list[Curve], message: str, unit: str) -> None:
        self.retained_generation = None
        if not self.pending.intermediate:
            self.pending.finish()
            self.inspection.paused = False
        self._render(curves, unit, message)


class SensitivityDiagram(TraceDiagram):
    """Single-part excursions measured from the nominal coherent sum."""

    def __init__(self, title: str, unit: str, scale: tuple[int, int, int]) -> None:
        super().__init__(title, unit, scale)
        self.defaults = self.state = replace(self.state, sensitivity=True)
        self._press: tuple[QPointF, UUID | None] | None = None
        self.plot.viewport().installEventFilter(self)
        self._styled_focus: UUID | None = None
        self.shade = QGraphicsPathItem()
        self.shade.setPen(QPen(Qt.PenStyle.NoPen))
        self.shade.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        self.plot.getPlotItem().addItem(self.shade, ignoreBounds=True)
        self.shade.hide()
        self.empty.setWordWrap(True)
        for button, verb in (
            (self.controls.minus, "Decrease"),
            (self.controls.plus, "Increase"),
        ):
            hint = f"{verb} upper deviation limit by one scale step"
            button.setAccessibleName(hint)
            button.setToolTip(hint)
        self.selector.title.setToolTip(
            "Tolerance Analysis · Estimated |ΔSPL| across tolerance. "
            "One component varies at a time. Choose diagram type."
        )

    @property
    def focus(self) -> UUID | None:
        return next(
            (
                c.path
                for c, (line, _) in zip(self.curves, self.layers, strict=True)
                if c.emphasis and line.isVisible()
            ),
            None,
        )

    def _component_at(self, point: QPointF, pressed: UUID | None = None) -> UUID | None:
        preferred = next(
            (
                item
                for curve, (item, _) in zip(self.curves, self.layers, strict=True)
                if pressed and curve.path == pressed
            ),
            None,
        )
        hit = self.inspection.overlay.highlight.pick(point, preferred=preferred)
        return next(
            (
                curve.path
                for curve, (item, _) in zip(self.curves, self.layers, strict=True)
                if item is hit
            ),
            None,
        )

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        # Keep the regular cursor, zoom and context menu handlers in charge.
        # Pick before Inspection clears its current hit on button press.
        kind = event.type()
        if kind in (
            QEvent.Type.Hide,
            QEvent.Type.Leave,
            QEvent.Type.ContextMenu,
            QEvent.Type.Wheel,
            QEvent.Type.WindowDeactivate,
        ):
            self._press = None
        if not isinstance(event, QMouseEvent):
            return False
        point = event.position()
        if self._press and (point - self._press[0]).manhattanLength() >= 4:
            self._press = None
        if kind in (
            QEvent.Type.MouseButtonPress,
            QEvent.Type.MouseButtonDblClick,
            QEvent.Type.MouseButtonRelease,
        ):
            pressed, self._press = self._press, None
            if (
                event.button() == Qt.MouseButton.LeftButton
                and event.modifiers() == Qt.KeyboardModifier.NoModifier
                and not self.inspection.paused
                and self.inspection.overlay.highlight.contains(point)
            ):
                uid = self._component_at(point, pressed[1] if pressed else None)
                if kind != QEvent.Type.MouseButtonRelease:
                    self._press = (point, uid)
                elif pressed and uid == pressed[1]:
                    self.inspection.clear()
                    self.component_clicked.emit(uid)
        return False

    def _unchanged_samples(self, old: Curve, new: Curve) -> bool:
        return old.hz is new.hz and old.magnitude is new.magnitude

    def _styled(self) -> Iterable[Curve]:
        focus = self.focus
        return (c.focused(focus) for c in self.curves)

    def refresh_curves(self) -> None:
        super().refresh_curves()
        # A zoom can hide the entire selection even if the data did not change.
        if self.focus != self._styled_focus:
            self.style_curves()
        else:
            self._focus_overlay()

    def style_curves(self) -> None:
        super().style_curves()
        self._styled_focus = self.focus
        for line, _ in self.layers:
            self.inspection.overlay.highlight.restyled(line)
        self._focus_overlay()

    def _focus_overlay(self) -> None:
        uid = self.focus
        self.shade.hide()
        if uid is not None:
            curve = next(c for c in self.curves if c.path == uid)
            self.shade.setBrush(wash(curve.color(self.theme)))
            self.shade.setPath(
                band_path(np.log10(curve.hz), curve.magnitude, np.zeros_like(curve.hz))
            )
            self.shade.show()
        self.refresh_peak()

    def peak_marker(self, c: Curve, theme: Theme) -> Annotation | None:
        """Only the calculated global peak may be marked, even on a zoom."""
        if not self.inspection.overlay.in_view(c.peak_hz, c.peak):
            return None
        key = entry(c, c.name, theme)
        label = key.component
        if not label:
            return None
        title = " ".join(label.title.split()).replace(" ±", " · ±")
        return Annotation(
            f"{title}\n{label.level} · {label.frequency}",
            c.peak_hz,
            c.peak,
            key.color,
            series=c.name,
        )

    def refresh_peak(self) -> None:
        uid = self.focus
        overlay = self.inspection.overlay
        overlay.annotations = [
            marker
            for c in self.curves
            if uid is not None
            and c.path == uid
            and (marker := self.peak_marker(c, self.theme))
        ]
        overlay.invalidate_labels()

    def fit_levels(self, curves: list[Curve], *, absolute: bool = False) -> None:
        peaks = [
            float(v.max())
            for c in curves
            if (v := c.magnitude[np.isfinite(c.magnitude)]).size
        ]
        peak = max(peaks, default=0.0)
        if peak > 0:
            limit = max(1e-12, peak * 1.06)
            step = 10.0 ** floor(log10(limit / 5))
            top = ceil(limit / step) * step
        else:
            top = 1.0
        self.defaults = replace(self.defaults, magnitude=(0, top))
        if self.automatic:
            self.state = replace(self.state, magnitude=self.defaults.magnitude)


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

    def _draw(self, curves: list[Curve], unit: str, message: str) -> None:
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
        super()._draw(curves, "DI (dB)" if self.state.di_only else unit, message)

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
