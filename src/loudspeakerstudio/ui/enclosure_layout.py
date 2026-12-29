"""Independent workspace panes and native engineering diagrams."""

from dataclasses import dataclass, replace
from enum import StrEnum
from functools import partial
from math import ceil, floor
from typing import TYPE_CHECKING

import numpy as np
from PySide6.QtCore import QObject, QSettings, QSize, Qt, Slot
from PySide6.QtGui import QAction, QActionGroup, QColor, QResizeEvent
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsItem,
    QMenu,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QWidget,
)

from loudspeakerstudio.application.enclosure_response import Response
from loudspeakerstudio.models.enclosure import Principle

from .appearance import DARK, HANDLE_WIDTH, Theme
from .arrangements import Arrangement
from .curve_styles import IMPEDANCE_RANK, driver
from .diagram_area import DiagramArea
from .diagram_layout import Kind, Position, Presentation, read_range, save_range
from .diagram_legend import PlotLegend
from .diagram_view import SPL_SCALE, DiagramView
from .inspection_overlay import Annotation, number
from .modal_views import exports
from .mode_plot import ModeCurve, ModePlot, ModeSettings
from .result_plots import Curve, ResultDiagram
from .results import TraceMenu
from .submenus import add_submenu
from .workspace_sizes import SplitPreference

if TYPE_CHECKING:
    from loudspeakerstudio.simulation.enclosure_grid import Complex
    from loudspeakerstudio.simulation.resonances import Band


class DiagramType(StrEnum):
    RESPONSE = "Frequency Response"
    IMPEDANCE = "Impedance"
    CONE = "Cone Excursion"
    DELAY = "Group Delay"
    PORT = "Port Velocity"
    RADIATOR = "Passive Radiator Excursion"
    RESONANCES = "Resonances"
    OUTPUT = "Port SPL"
    DRIVER = "Driver SPL"
    ELECTRICAL = "Electrical Phase"
    ACOUSTIC = "Acoustic Phase"


AXES = {
    DiagramType.RESPONSE: ("dB SPL", SPL_SCALE),
    DiagramType.IMPEDANCE: ("Ω", (0, 40, 5)),
    DiagramType.CONE: ("mm", (0, 10, 1)),
    DiagramType.DELAY: ("ms", (-2, 8, 1)),
    DiagramType.PORT: ("m/s", (0, 30, 5)),
    DiagramType.RADIATOR: ("mm", (0, 20, 2)),
}
DEFAULT_LAST = {
    Principle.CLOSED: DiagramType.DELAY,
    Principle.REFLEX: DiagramType.PORT,
    Principle.PASSIVE: DiagramType.RADIATOR,
}


class _ArrayView(DiagramView):
    """Series arrays can exceed the normal single-driver range."""

    @property
    def vertical_limits(self) -> tuple[float, float]:
        if self.impedance:
            return 0.0, float(np.finfo(np.float32).max)
        return super().vertical_limits


class Cutoffs(QObject):
    """One set of actions for every response panel in the workspace."""

    def __init__(self, settings: QSettings) -> None:
        super().__init__()
        self.actions: dict[int, QAction] = {}
        for db in (3, 6, 10):
            key = f"enclosure/markers/F{db}"
            action = QAction(f"F{db} · −{db} dB", self)
            action.setCheckable(True)
            action.setChecked(bool(settings.value(key, db == 3, type=bool)))
            action.toggled.connect(partial(settings.setValue, key))
            self.actions[db] = action


class ResponseMenu(TraceMenu[str, ResultDiagram]):
    def __init__(self, panel: ResultDiagram, cutoffs: Cutoffs) -> None:
        super().__init__(panel)
        self.cutoffs = cutoffs

        self.groups: dict[str, tuple[str, str, str]] = {}
        self.settings: QSettings | None = None
        self.prefix = ""
        self.single_hidden: set[str] = set()
        self.source_principle: Principle | None = None

    def prepare(self, group: tuple["Trace", ...], curves: list[Curve]) -> None:
        if self.settings is None:
            return
        if not self.groups:
            self.single_hidden = self.hidden.copy()
        self.groups.clear()
        self._menu_key = None
        self.hidden = self.single_hidden
        if len(group) < 2:
            return
        self.hidden = set()
        for c in curves:
            rank, _, role = c.name.partition(" · ")
            trace = next(t for t in group if t.name == rank)
            role = {"PR": "Passive Radiator"}.get(role, role)
            key = f"{self.prefix}{trace.uid}/{role}"
            self.groups[c.name] = (trace.title(group), role, key)
            if not self.settings.value(key, c.total, type=bool):
                self.hidden.add(c.name)

    def _selection_changed(self) -> None:
        if self.groups and self.settings is not None:
            for name, (_, _, key) in self.groups.items():
                self.settings.setValue(key, name not in self.hidden)
            self.flush()
            self._menu_key = None
            self._display()
        else:
            super()._selection_changed()

    def _entries(self, menu: QMenu) -> None:
        if self.groups:
            for rank in dict.fromkeys(name.partition(" · ")[0] for name in self.groups):
                title = next(
                    t
                    for name, (t, _, _) in self.groups.items()
                    if name.partition(" · ")[0] == rank
                )
                caption = (
                    title if len(title) <= 44 else title[:39].rstrip() + f"… · {rank}"
                )
                sub = add_submenu(menu, caption.replace("&", "&&"))
                sub.menuAction().setToolTip(title)
                for name, (_, role, _) in sorted(
                    self.groups.items(), key=lambda item: self.available[item[0]].slot
                ):
                    if name.partition(" · ")[0] == rank:
                        action = sub.addAction(role)
                        action.setCheckable(True)
                        action.setChecked(name not in self.hidden)
                        action.toggled.connect(partial(self._toggle, name))
            menu.addSeparator()
        elif len(self.available) > 1:
            super()._entries(menu)
            menu.addSeparator()
        menu.addSection("Lower cutoffs")
        menu.addActions(list(self.cutoffs.actions.values()))


class Contribution(Curve):
    """Use the shared driver inks and legend pens for the two vented sources."""

    @property
    def pen_style(self) -> Qt.PenStyle:
        return Qt.PenStyle.DashLine

    @property
    def long_dash(self) -> bool:
        return self.slot == 2

    def color(self, theme: Theme) -> QColor:
        return driver(self.rank, theme)

    def width(self, theme: Theme) -> float:
        return 1.5


@dataclass(frozen=True, eq=False)
class Limit(Contribution):
    """Use the same threshold for the line, its caption and the clipped stroke."""

    exceeded: bool = False

    @property
    def style(self) -> tuple[int, bool, float | None, bool, str, bool, int]:
        # Include the warning transition in the existing pen cache key.
        return (
            self.rank,
            self.total,
            self.angle,
            self.exceeded,
            self.metric,
            self.index,
            self.slot,
        )

    def color(self, theme: Theme) -> QColor:
        if self.exceeded:
            return QColor(theme.accent if "Xmech" in self.name else theme.open_pin)
        return super().color(theme)


@dataclass(frozen=True)
class Trace:
    name: str
    rank: int
    result: Response
    uid: str = ""
    label: str = ""
    bands: "tuple[Band, ...]" = ()
    ink: str = ""
    principle: Principle | None = None

    def title(self, group: tuple["Trace", ...]) -> str:
        title = self.label or self.name
        if sum(t.label == self.label for t in group) > 1 and self.label:
            title += f" · {self.name}"
        return title


class StudyLegend(PlotLegend):
    def visible_by_choice(self) -> bool:
        return super().visible_by_choice() or (
            self.mode == "auto"
            and (
                any(isinstance(c, ModeCurve) for c in self.panel.curves)
                or sum(
                    isinstance(c, StudyCurve) and not c.slot for c in self.panel.curves
                )
                > 1
            )
        )


class StudyCurve(Curve):
    @property
    def style(self) -> tuple[int, bool, float | None, bool, str, bool, int]:
        # A rank-zero comparison can replace a neutral single-system total.
        return (*super().style[:4], "comparison" + self.owner, self.index, self.slot)

    def color(self, theme: Theme) -> QColor:
        return QColor(self.owner) if self.owner else driver(self.rank, theme)

    @property
    def pen_style(self) -> Qt.PenStyle:
        return Qt.PenStyle.DashLine if self.slot else Qt.PenStyle.SolidLine

    @property
    def long_dash(self) -> bool:
        return self.slot == 2


class EnclosureDiagram(ResultDiagram):
    """Reuse the normal result layers, cursor and persisted view."""

    legend_index: int
    picker: ResponseMenu | None = None
    automatic: bool = True
    published: Response | None = None

    mode_plot: ModePlot | None = None
    ceiling: int = 1500
    frequency_manual = False

    def settings(self) -> None:
        if self.mode_plot:
            self.mode_plot.settings()
        else:
            super().settings()

    def auto_span(self, span: tuple[float, float]) -> None:
        if not self.frequency_manual and self.state.frequency != span:
            ResultDiagram.apply_view(self, replace(self.state, frequency=span))

    group: tuple[Trace, ...] = ()
    roots: dict[str, Response]

    def legend_name(self, index: int) -> str:
        curve = self.curves[index]
        if len(self.group) < 2 or isinstance(curve, Limit):
            return super().legend_name(index)
        rank, _, role = curve.name.partition(" · ")
        trace = next((t for t in self.group if t.name == rank), None)
        if trace is None:
            return super().legend_name(index)
        title = trace.title(self.group)
        if len(title) > 24:
            title = title[:19].rstrip() + f"… · {rank}"
        if role == "Total" and not any(c.slot for c in self.curves):
            role = ""
        return title + (" · " + role if role else "")

    available: tuple[DiagramType, ...] = ()
    choices: QActionGroup
    max_action: QAction

    def restore_ranges(self, settings: QSettings, key: str) -> None:
        self.defaults = _ArrayView(
            self.defaults.magnitude,
            frequency=(10, 1000),
            impedance=self.defaults.impedance,
            delay=self.defaults.delay,
            step=self.defaults.step,
            wrapped_phase=self.defaults.wrapped_phase,
        )
        # Wrapping messages must not request the plot's full preferred height.
        self.plot.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.range_store = settings
        self.key = key
        frequency = read_range(settings, key + "/frequency", frequency=True)
        magnitude = read_range(settings, key + "/magnitude")
        self.frequency_manual = frequency is not None
        self.automatic = magnitude is None
        self.empty.setWordWrap(True)
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        view = self.defaults
        if frequency or magnitude:
            try:
                view = replace(
                    self.defaults,
                    frequency=frequency or self.defaults.frequency,
                    magnitude=magnitude or self.defaults.magnitude,
                )
            except ValueError:
                # A generic graph range may be outside this quantity's limits.
                view = self.defaults
        self._last_frequency = view.frequency
        super().apply_view(view)

    def apply_view(self, state: DiagramView) -> None:
        self.automatic = state.magnitude == self.defaults.magnitude
        super().apply_view(state)
        if state.frequency != self._last_frequency or state == self.defaults:
            self.frequency_manual = state.frequency != self.defaults.frequency
            self._last_frequency = state.frequency
            if self.frequency_manual:
                save_range(self.range_store, self.key + "/frequency", state.frequency)
            else:
                self.range_store.remove(self.key + "/frequency")
        save_range(self.range_store, self.key + "/magnitude", self.state.magnitude)

    def publish(self, kind: DiagramType, result: Response) -> None:
        if result == self.published and not self.group:
            return
        if self.mode_plot:
            return
        self.published = result
        self.group = ()
        self.draw_series(*self.series(kind, result))

    def compare(self, kind: DiagramType, traces: tuple[Trace, ...]) -> None:
        if self.mode_plot:
            self.group = traces
            self.mode_plot.render(traces, self.ceiling)
            return
        # The lower response does not depend on frequency overview settings.
        traces = tuple(replace(t, bands=()) if t.bands else t for t in traces)
        if self.group == traces and self.published:
            return
        self.group = traces
        self.published = (
            traces[0].result if traces else Response("Select a system to display")
        )
        self.roots = {}
        curves: list[Curve] = []
        message = self.published.message
        multiple = len(traces) > 1
        thresholds: dict[tuple[str, float], list[Limit]] = {}
        for trace in traces:
            lines, reason = self.series(kind, trace.result)
            if not lines:
                message = reason or "No matching system"
            for c in lines:
                name = c.name
                if multiple:
                    if kind == DiagramType.RESPONSE:
                        role = (
                            "Total"
                            if c.total
                            else "PR"
                            if c.name == "Passive radiator"
                            else c.name
                        )
                        name = f"{trace.name} · {role}"
                    elif isinstance(c, Limit) or c.slot:
                        name = f"{trace.name} · {c.name}"
                    else:
                        name = trace.name
                if isinstance(c, Limit):
                    thresholds.setdefault((c.name, float(c.magnitude[0])), []).append(
                        replace(c, name=name)
                    )
                else:
                    if not multiple:
                        curves.append(c)
                        if c.total:
                            self.roots[name] = trace.result
                        continue
                    curves.append(
                        StudyCurve(
                            name,
                            c.hz,
                            c.magnitude,
                            c.phase,
                            rank=trace.rank,
                            owner=trace.ink,
                            total=c.total,
                            slot=c.slot,
                        )
                    )
                    if c.total:
                        self.roots[name] = trace.result
        for (label, _), lines_at_limit in thresholds.items():
            first = next(
                (line for line in lines_at_limit if line.exceeded), lines_at_limit[0]
            )
            if len(lines_at_limit) > 1:
                owners = ", ".join(line.name.split(" · ")[0] for line in lines_at_limit)
                first = replace(
                    first,
                    name=label
                    if len(lines_at_limit) == len(traces)
                    else f"{label} ({owners})",
                )
            curves.append(first)
        if self.picker:
            self.picker.prepare(traces, curves)
        if hasattr(self, "plot_legend"):
            self.plot_legend.setToolTip("\n".join(t.title(traces) for t in traces))
        self.draw_series(curves, "" if curves else message)

    @staticmethod
    def series(kind: DiagramType, result: Response) -> tuple[list[Curve], str]:
        p = result.prediction
        data = p.spectrum if p else None
        curves: list[Curve] = []
        message = result.message
        if data:
            hz = data.hz
            phase = np.zeros_like(hz)
            if kind in (DiagramType.ACOUSTIC, DiagramType.ELECTRICAL):
                source = (
                    data.pressure if kind == DiagramType.ACOUSTIC else data.impedance
                )
                angles = np.where(
                    np.abs(source) > 0, np.angle(source, deg=True), np.nan
                )
                return [
                    Curve(
                        kind.value,
                        hz,
                        angles,
                        angles,
                        total=kind == DiagramType.ACOUSTIC,
                        rank=IMPEDANCE_RANK,
                    )
                ], ""
            if kind in (DiagramType.OUTPUT, DiagramType.DRIVER):
                components, _ = EnclosureDiagram.series(DiagramType.RESPONSE, result)
                slot = 2 if kind == DiagramType.OUTPUT else 1
                for curve in components:
                    if (
                        curve.slot == slot
                        or not data.reflex
                        and not data.passive
                        and slot == 1
                    ):
                        return [
                            Curve(
                                kind.value,
                                hz,
                                curve.magnitude,
                                curve.phase,
                                rank=1 if slot == 1 else 0,
                            )
                        ], ""
                return [], "No port response"
            if kind == DiagramType.RESPONSE:
                sources: list[tuple[str, Complex]] = []
                if data.reflex:
                    sources = [
                        ("Driver", data.reflex.driver_pressure),
                        ("Port", data.reflex.port_pressure),
                    ]
                if data.passive:
                    system = data.passive
                    sources = [
                        ("Driver", system.driver_pressure),
                        ("Passive radiator", system.passive_pressure),
                    ]
                if sources:
                    for slot, (name, pressure) in enumerate(sources, 1):
                        # A true motion zero has no finite level or phase.
                        valid = np.abs(pressure) > 0
                        level = 20 * np.log10(
                            np.where(valid, np.abs(pressure) / 20e-6, np.nan)
                        )
                        curves.append(
                            Contribution(
                                name,
                                hz,
                                level,
                                np.where(valid, np.angle(pressure, deg=True), np.nan),
                                rank=1 if slot == 1 else 0,
                                slot=slot,
                            )
                        )
                curves.append(
                    Curve(
                        "Total" if sources else "SPL · 1 m · 2π",
                        hz,
                        data.spl,
                        np.where(
                            abs(data.pressure) > 0,
                            np.angle(data.pressure, deg=True),
                            np.nan,
                        ),
                        total=True,
                    )
                )
            elif kind == DiagramType.IMPEDANCE:
                curves.append(
                    Curve(
                        "Input impedance",
                        hz,
                        np.abs(data.impedance),
                        np.angle(data.impedance, deg=True),
                        rank=IMPEDANCE_RANK,
                    )
                )
            elif kind == DiagramType.DELAY:
                curves.append(
                    Curve("System delay", hz, data.delay_s * 1000, phase, total=True)
                )
            elif kind == DiagramType.PORT:
                if data.reflex and result.velocity_limit:
                    speed = data.reflex.speed_peak
                    guide = result.velocity_limit
                    curves.append(Curve("Peak per port", hz, speed, phase, total=True))
                    curves.append(
                        Limit(
                            "Limit",
                            hz,
                            np.full_like(hz, guide),
                            phase,
                            slot=1,
                            rank=1,
                            exceeded=bool(speed.max() > guide),
                        )
                    )
            elif kind == DiagramType.RADIATOR and not data.passive:
                message = "Select Passive Radiator"
            elif data.excursion_peak is None:
                message = "Missing driver parameter · Sd"
            else:
                if kind == DiagramType.RADIATOR and data.passive:
                    mm = data.passive.peak * 1000
                    unit = data.passive.load.unit
                    limits = unit.xmax, unit.xmech
                    title = "Peak per radiator"
                else:
                    mm = data.excursion_peak * 1000
                    limits = result.xmax, result.xmech
                    title = "Peak per driver"
                curves.append(Curve(title, hz, mm, phase, total=True))
                for i, (name, limit) in enumerate(
                    (("Xmax", limits[0]), ("Xmech", limits[1])), 1
                ):
                    if limit is None:
                        continue
                    value = 1000 * limit
                    curves.append(
                        Limit(
                            name,
                            hz,
                            np.full_like(hz, value),
                            phase,
                            slot=i,
                            rank=2 - i,
                            exceeded=bool(mm.max() > value),
                        )
                    )
        return curves, message

    def _draw(self, curves: list[Curve], unit: str, message: str) -> None:
        super()._draw(curves, unit, message)
        self._cache_strokes()

    def style_curves(self) -> None:
        super().style_curves()
        # Moving between screens can restyle a plot without a new solve.
        self._cache_strokes()

    def _cache_strokes(self) -> None:
        # Reuse unchanged comparison strokes in their original scene order.
        # Qt invalidates item pixels on updates and device transform changes.
        # Avoid evicting other plots from the shared pixmap cache at high DPI
        # or in large comparisons. Ten was the largest profitable test.
        mode = QGraphicsItem.CacheMode
        reuse = 1 < len(self.group) <= 10 and self.devicePixelRatioF() == 1
        target = mode.DeviceCoordinateCache if reuse else mode.NoCache
        for layer in self.layers:
            for item in layer:
                # Setting the same device mode again discards valid strokes.
                if item is not None and item.curve.cacheMode() != target:
                    item.curve.setCacheMode(target)

    def _unchanged_samples(self, old: Curve, new: Curve) -> bool:
        # Comparison layers use 1-D float64 samples, fixed axes and no display
        # transform. Retain the native path only for the exact same values.
        # Styling, bounds, annotations and legend still follow the new trace.
        return (
            len(self.group) > 1
            and not self.mode_plot
            and old.hz.tobytes() == new.hz.tobytes()
            and old.magnitude.tobytes() == new.magnitude.tobytes()
            and old.phase.tobytes() == new.phase.tobytes()
        )

    def draw_series(self, curves: list[Curve], message: str) -> None:
        if self.automatic and curves and self.unit.text() != "dB SPL":
            lo, hi = self.defaults.magnitude
            step = self.defaults.step
            low, high = self.state.vertical_limits
            for curve in curves:
                finite = curve.magnitude[np.isfinite(curve.magnitude)]
                if not finite.size:
                    continue
                a, b = float(finite.min()), float(finite.max())
                if a < lo:
                    lo = max(low, floor(a / step - 0.1) * step)
                if b > hi:
                    hi = min(high, ceil(b / step + 0.1) * step)
            self.state = replace(self.state, magnitude=(lo, hi))
        if self.picker:
            self.picker.update(
                {c.name: c for c in curves}, self.unit.text(), message, []
            )
        else:
            self.display(curves, self.unit.text(), message)

    def display(self, curves: list[Curve], unit: str, message: str = "No data") -> None:
        super().display(curves, unit, message)
        self.annotations()

    def apply_theme(self, theme: Theme) -> None:
        super().apply_theme(theme)
        self.annotations()

    @Slot()
    def annotations(self) -> None:
        if self.state.impedance:
            return
        marks: list[Annotation] = []
        for curve in self.curves:
            if not curve.total or not self.picker:
                continue
            result = self.roots.get(curve.name) if self.group else self.published
            prediction = result.prediction if result else None
            data = prediction.spectrum if prediction else None
            if not data:
                continue
            # The solver inserts its roots into the published total SPL grid.
            for action, hz in zip(
                self.picker.cutoffs.actions.values(), data.cutoffs, strict=True
            ):
                if hz is None or not action.isChecked():
                    continue
                i = int(np.searchsorted(data.hz, hz))
                # A solved crossing below the sampled band has no point to draw.
                level = None
                if data.hz[0] <= hz <= data.hz[-1]:
                    if data.hz[i] != hz or not np.isfinite(data.spl[i]):
                        continue
                    level = float(data.spl[i])
                marks.append(
                    Annotation(
                        (
                            f"{curve.name.split(' · ')[0]} · "
                            f"{action.text().split()[0]}\n{number(hz)} Hz"
                            if len(self.group) > 1
                            else f"{action.text()}\n{number(hz)} Hz"
                        ),
                        hz,
                        level,
                        curve.color(self.theme),
                        series=curve.name,
                    )
                )
        limits = [c for c in self.curves if isinstance(c, Limit)]
        # Place the most important exceeded limit first on cramped charts.
        warning = next((c for c in reversed(limits) if c.exceeded), None)
        for limit in sorted(limits, key=lambda c: c is not warning):
            value = float(limit.magnitude[0])
            text = f"{limit.name} {value:g} {self.unit.text()}"
            if limit is warning:
                text += " · exceeded"
            marks.append(
                Annotation(
                    text,
                    None,
                    value,
                    limit.color(self.theme),
                    limit.exceeded,
                    limit.name,
                )
            )
        overlay = self.inspection.overlay
        overlay.annotations = marks
        overlay.setAccessibleDescription("\n".join(m.text for m in marks))
        overlay.invalidate_labels()


class SimulationPlots(DiagramArea[EnclosureDiagram]):
    """Reuse the Crossover grid, selector, axes, context menu and scaling controls."""

    def __init__(
        self,
        settings: QSettings,
        page: str = "simulation",
        cutoffs: Cutoffs | None = None,
    ) -> None:
        self.prefix = f"enclosure/{page}/"
        super().__init__(settings, self.prefix + "layout", self.prefix + "proportions")
        self.resonances = page == "resonances"
        self.comparison = page != "cabinet"
        self.ceiling = 1500
        self.syncing = False
        self.mode_settings = ModeSettings(settings, self) if self.resonances else None
        self.linked = bool(self.mode_settings and self.mode_settings.link.isChecked())
        if self.mode_settings:
            self.ceiling = self.mode_settings.limit
        if page == "simulation" and not settings.contains(self.prefix + "unified"):
            legacy = [
                k for k in settings.allKeys() if k.startswith("enclosure/analysis/")
            ]
            for key in legacy:
                target = self.prefix + key.removeprefix("enclosure/analysis/")
                if not settings.contains(target):
                    settings.setValue(target, settings.value(key))
            columns = str(settings.value("workspace/analysisStudyColumns", "")).split()
            if len(columns) == 4 and not settings.contains(
                "workspace/simulationColumns"
            ):
                _, left, middle, right = columns
                settings.setValue(
                    "workspace/simulationColumns", f"{left} {middle} 1 {right}"
                )
            # Keep opening a fresh profile read-only.
            if legacy or columns:
                settings.setValue(self.prefix + "unified", True)
        self.traces: tuple[Trace, ...] | None = None
        self.cutoffs = cutoffs or Cutoffs(settings)
        self.theme = DARK
        self.result = Response("Select a driver")
        self.principle: Principle | None = None
        self.kinds: dict[Position, DiagramType] = {}
        name = settings.value(self.layout_key)
        self.arrangement = Arrangement.__members__.get(
            str(name), Arrangement.ONE_TWO if page == "simulation" else Arrangement.TWO
        )
        self.grid.configure(Arrangement.SINGLE)

    def sizeHint(self) -> QSize:
        # Allow the plots to shrink with the surrounding scroll area.
        return self.minimumSizeHint()

    def compare(self, traces: tuple[Trace, ...]) -> None:
        self.traces = traces
        self.result = (
            traces[0].result if traces else Response("Select a system to display")
        )
        for pos, panel in self.plots.items():
            panel.ceiling = self.ceiling
            if self.comparison and not self.resonances and panel.picker:
                self._sources(pos, panel)
            panel.compare(self.kinds[pos], traces)

    def toggle_maximum(self, position: Position) -> None:
        super().toggle_maximum(position)
        if self.comparison:
            self.layout_changed.emit()

    def reset_layout(self) -> None:
        if not self.comparison:
            super().reset_layout()
            return
        self.store.remove(self.layout_key)
        default = Arrangement.TWO if self.resonances else Arrangement.ONE_TWO
        self.store.remove(f"{self.grid.prefix}/{default.name}")
        for kind in Principle:
            for slot in Position:
                self.store.remove(self.prefix + f"{kind}/{slot}")
        self.arrangement = default
        self.maximum = None
        if self.principle is not None:
            current = self.principle
            result = self.result
            self.principle = None
            self.set_principle(current)
            if self.traces is None:
                self.publish(result)
        self.layout_changed.emit()

    def set_principle(self, principle: Principle) -> None:
        if principle == self.principle:
            return
        changing = self.principle is not None and self.maximum is None
        self.principle = principle
        self.result = Response("Select a driver")
        self.options = [
            k
            for k in AXES
            if k not in (DiagramType.PORT, DiagramType.RADIATOR)
            or k == DEFAULT_LAST[principle]
        ]
        extras = (DiagramType.ELECTRICAL, DiagramType.ACOUSTIC)
        if self.comparison:
            self.options.extend([*extras, DiagramType.DRIVER])
            if principle == Principle.REFLEX:
                self.options.append(DiagramType.OUTPUT)
        if self.resonances:
            self.options.append(DiagramType.RESONANCES)
        defaults = [
            DiagramType.RESPONSE,
            DiagramType.IMPEDANCE,
            DiagramType.CONE,
            DEFAULT_LAST[principle],
        ]
        if self.resonances:
            defaults = [
                DiagramType.RESONANCES,
                DiagramType.RESPONSE,
                DiagramType.IMPEDANCE,
                DiagramType.CONE,
                DEFAULT_LAST[principle],
            ]
        for k in (DiagramType.DELAY, *extras):
            if k not in defaults and k in self.options:
                defaults.append(k)
        if not self.comparison:
            self.options.extend(extras)
            defaults.extend(extras)
        used = set()
        for pos, default in zip(Position, defaults):
            key = self.prefix + f"{principle}/{pos}"
            saved = self.store.value(key)
            choice = next((k for k in self.options if k.name == saved), None)
            if choice is None:
                choice = (
                    default
                    if default not in used
                    else next((k for k in defaults if k not in used), default)
                )
                if saved in ("MODES", "SHAPE", "COUPLING"):
                    self.store.setValue(key, choice.name)
            self.kinds[pos] = choice
            used.add(choice)
        self.maximum = None
        # Both grid and axes are keyed by slot and quantity. A change of
        # principle alone need not detach any compatible widget.
        if (
            changing
            and self.plots.keys() == self.arrangement.cells(None).keys()
            and all(self._compatible(pos, panel) for pos, panel in self.plots.items())
        ):
            for pos, panel in self.plots.items():
                panel.inspection.clear()
                self._retarget(pos, panel)
        else:
            self._transition()

    def _compatible(self, pos: Position, panel: EnclosureDiagram) -> bool:
        kind = self.kinds[pos]
        return panel.selector.title.full_title == kind.value

    def _retarget(self, pos: Position, panel: EnclosureDiagram) -> None:
        if panel.available != tuple(self.options):
            self._options(pos, panel)
            if self.comparison and not self.resonances and panel.picker:
                self._sources(pos, panel)
            elif not self.comparison and panel.picker:
                self._cabinet_sources(pos, panel)

    def _cabinet_sources(self, pos: Position, panel: EnclosureDiagram) -> None:
        """Replace only the cabinet legend and rebind the response menu."""
        picker = panel.picker
        assert picker
        picker.hidden = set()
        picker.save_selection = None
        picker._menu_key = None
        panel.published = None
        menu = panel.controls.menu
        if hasattr(panel, "plot_legend"):
            old = panel.plot_legend
            old.hide()
            panel.plot.removeEventFilter(old)
            panel.plot.viewport().removeEventFilter(old)
            panel.view.sigResized.disconnect(old.fit)
            menu.removeAction(old.menu.menuAction())
            old.menu.close()
            old.menu.deleteLater()
            old.deleteLater()
            del panel.plot_legend
        if self.principle in (Principle.REFLEX, Principle.PASSIVE):
            prefs = Presentation(self.store, pos, Kind.SPL)
            section = "reflex" if self.principle == Principle.REFLEX else "passive"
            prefs.prefix = self.prefix + f"{section}/{pos}/response/"
            picker.hidden = prefs.names()
            picker.save_selection = prefs.save_hidden
            legend = panel.plot_legend = PlotLegend(panel, prefs, group_sources=False)
            action = legend.menu.menuAction()
            before = menu.actions()[panel.legend_index]
            if before is not action:
                menu.insertAction(before, action)
            if not self.store.contains(legend.key + "position"):
                legend.anchor = (0.55, 1.0)

    def publish(self, result: Response) -> None:
        self.traces = None
        self.result = result
        for pos, panel in self.plots.items():
            panel.publish(self.kinds[pos], result)

    def select(self, pos: Position, kind: DiagramType) -> None:
        if kind in self.options and self.kinds[pos] != kind:
            self.store.setValue(self.prefix + f"{self.principle}/{pos}", kind.name)
            old = self.plots.get(pos)
            title_focus = old and old.selector.title.hasFocus()
            chart_focus = old and old.plot.hasFocus()
            self.kinds[pos] = kind
            self._transition()
            self.layout_changed.emit()
            if title_focus:
                self.plots[pos].selector.title.setFocus()
            elif chart_focus:
                self.plots[pos].plot.setFocus()

    def _options(self, pos: Position, panel: EnclosureDiagram) -> None:
        """Only the selector menu depends on the set of available quantities."""
        menu = panel.selector.title.choices
        menu.close()
        menu.clear()
        panel.available = tuple(self.options)
        kind = self.kinds[pos]
        for option in self.options:
            action = menu.addAction(option.value)
            panel.choices.addAction(action)
            action.setCheckable(True)
            action.setChecked(option == kind)
            action.triggered.connect(partial(self.select, pos, option))

    def _sources(self, pos: Position, panel: EnclosureDiagram) -> None:
        """Separate the single-system preference from per-trace selections."""
        picker = panel.picker
        assert picker
        # A hidden design can own the editor while another system alone
        # supplies the diagram. Bind preferences to the displayed system.
        principle = self.principle
        if self.traces and len(self.traces) == 1:
            principle = self.traces[0].principle or principle
        if picker.source_principle == principle:
            return
        picker.source_principle = principle
        picker.single_hidden = set()
        picker.save_selection = None
        if principle in (Principle.REFLEX, Principle.PASSIVE):
            section = "reflex" if principle == Principle.REFLEX else "passive"
            single = Presentation(self.store, pos, Kind.SPL)
            single.prefix = self.prefix + f"{section}/{pos}/response/"
            picker.single_hidden = single.names()
            picker.save_selection = lambda names: single.save_hidden(
                {name for name in names if " · " not in name}
            )
        if not picker.groups:
            picker.hidden = picker.single_hidden.copy()
            picker._menu_key = None
            panel.published = None

    def _create(self, pos: Position) -> EnclosureDiagram:
        kind = self.kinds[pos]
        discrete = kind == DiagramType.RESONANCES
        if discrete:
            unit, scale = "Normalized", (0, 1, 1)
        elif kind in (DiagramType.OUTPUT, DiagramType.DRIVER):
            unit, scale = "dB SPL", SPL_SCALE
        elif kind in (DiagramType.ACOUSTIC, DiagramType.ELECTRICAL):
            unit, scale = "°", (-180, 180, 45)
        else:
            unit, scale = AXES[kind]
        panel = EnclosureDiagram(kind.value, unit, scale)
        panel.choices = QActionGroup(panel.selector.title.choices)
        self._options(pos, panel)
        panel.restore_ranges(self.store, self.prefix + f"axes/{pos}/{kind.name}")
        panel.ceiling = self.ceiling
        if self.comparison:
            prefs = Presentation(self.store, pos, Kind.SPL)
            prefs.prefix = self.prefix + f"comparison/{pos}/{kind.name}/"
            panel.plot_legend = StudyLegend(panel, prefs, group_sources=False)
            if not self.store.contains(panel.plot_legend.key + "position"):
                panel.plot_legend.anchor = (
                    (0.22, 0.05)
                    if discrete
                    else (0.08, 0.12)
                    if kind in (DiagramType.CONE, DiagramType.RADIATOR)
                    else (0.99, 0.02)
                    if kind == DiagramType.IMPEDANCE
                    else (0.55, 1.0)
                )
            if kind == DiagramType.RESPONSE:
                panel.picker = ResponseMenu(panel, self.cutoffs)
                if not self.resonances:
                    panel.picker.settings = self.store
                    panel.picker.prefix = self.prefix + f"sources/{pos}/"
                    self._sources(pos, panel)
                panel.selector.install(panel.picker.button)
                for action in self.cutoffs.actions.values():
                    action.toggled.connect(panel.annotations)
        elif kind == DiagramType.RESPONSE:
            panel.picker = ResponseMenu(panel, self.cutoffs)
            panel.selector.install(panel.picker.button)
            for action in self.cutoffs.actions.values():
                action.toggled.connect(panel.annotations)
            panel.legend_index = len(panel.controls.menu.actions())
            self._cabinet_sources(pos, panel)
        if not self.comparison and kind == DiagramType.RADIATOR:
            prefs = Presentation(self.store, pos, Kind.SPL)
            prefs.prefix = self.prefix + f"passive/{pos}/excursion/"
            panel.plot_legend = PlotLegend(panel, prefs, group_sources=False)
        if self.resonances:
            panel.view_changed.connect(self.sync_axes)
            if discrete:
                assert self.mode_settings
                panel.mode_plot = ModePlot(panel, self.mode_settings)
                self.mode_settings.apply_theme(self.theme)
                panel.header.setToolTip(
                    "Unit peaks · display Q = 20 only. No loss or level prediction."
                )
            elif kind in (DiagramType.RESPONSE, DiagramType.OUTPUT, DiagramType.DRIVER):
                panel.header.setToolTip(
                    "Lumped response · 1 m · 2π · position independent"
                )
        if self.traces is None:
            panel.publish(kind, self.result)
        else:
            panel.compare(kind, self.traces)
        panel.header.installEventFilter(self)
        panel.plot.viewport().installEventFilter(self)
        exports(panel, panel.controls.menu)
        panel.controls.menu.addSeparator()
        panel.max_action = panel.controls.menu.addAction("Maximize Diagram")
        panel.max_action.triggered.connect(lambda: self.toggle_maximum(pos))
        panel.apply_theme(self.theme)
        return panel

    def _transition(self) -> None:
        if self.principle is None:
            return
        arrangement = self.arrangement
        cells = arrangement.cells(self.maximum)
        cursor = any(p.inspection.cursor.isChecked() for p in self.plots.values())
        for pos, panel in tuple(self.plots.items()):
            panel.inspection.clear()
            panel.inspection.group = (panel.inspection,)
            self.grid.removeWidget(panel)
            if pos not in cells or not self._compatible(pos, panel):
                panel.hide()
                panel.deleteLater()
                del self.plots[pos]
        for pos, (row, col, span) in cells.items():
            if pos not in self.plots:
                self.plots[pos] = self._create(pos)
            panel = self.plots[pos]
            self._retarget(pos, panel)
            panel.plot_box.single = len(cells) == 1
            panel.plot_box.invalidate()
            label = "Restore Diagram" if self.maximum else "Maximize Diagram"
            panel.setAutoFillBackground(panel.plot_box.single)
            panel.max_action.setText(label)
            panel.max_action.setEnabled(arrangement != Arrangement.SINGLE)
            self.grid.addWidget(panel, row, col, 1, span)
            panel.show()
        self.grid.configure(Arrangement.SINGLE if self.maximum else arrangement)
        self.grid.activate()
        inspections = [self.plots[pos].inspection for pos in cells]
        if len(inspections) > 1:
            inspections[0].link(inspections[1], *inspections[2:])
        inspections[0].enable(cursor)
        if self.linked:
            self.span()

    @Slot(object)
    def sync_axes(self, previous: DiagramView) -> None:
        panel = self.sender()
        if (
            self.linked
            and not self.syncing
            and isinstance(panel, EnclosureDiagram)
            and panel.state.frequency != previous.frequency
        ):
            self.span(panel.state.frequency)

    def span(self, bounds: tuple[float, float] | None = None) -> None:
        self.syncing = True
        try:
            for panel in self.plots.values():
                target = bounds or (10.0, max(1000.0, self.ceiling * 1.04))
                if panel.state.frequency != target:
                    ResultDiagram.apply_view(
                        panel, replace(panel.state, frequency=target)
                    )
        finally:
            self.syncing = False

    def apply_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.style_grid(theme)
        if self.mode_settings:
            self.mode_settings.apply_theme(theme)
        for panel in self.plots.values():
            panel.apply_theme(theme)


class _Widths(SplitPreference):
    """Ignore hidden slots when recording the active page's proportions."""

    def _remember(self) -> None:
        sizes = self.splitter.sizes()
        if not sizes[-1]:
            return
        self.remember(tuple(s or 1 for s in sizes))

    def restore(self) -> None:
        split = self.splitter
        weights: list[int] = []
        for i, weight in enumerate(self.preferred or self.defaults):
            widget = split.widget(i)
            assert widget is not None
            weights.append(0 if widget.isHidden() else weight)
        available = split.width() - split.handleWidth() * (
            len([w for w in weights if w]) - 1
        )
        total = sum(weights)
        if available > 0 and total > 0:
            split.setSizes([round(available * w / total) for w in weights])


class EnclosureLayout(QSplitter):
    """Keep the editor mounted while switching page-specific preferences."""

    KEYS = (
        "simulationColumns",
        "cabinetColumns",
        "resonanceColumns",
    )
    DEFAULTS = ((20, 25, 0, 55), (0, 24, 44, 32), (0, 23, 37, 40))

    def __init__(
        self,
        browser: QWidget,
        editor: QWidget,
        canvas: QWidget,
        charts: QWidget,
        settings: QSettings,
    ) -> None:
        super().__init__(Qt.Orientation.Horizontal)
        self.setChildrenCollapsible(False)
        self.setHandleWidth(HANDLE_WIDTH)
        self.browser = browser
        self.addWidget(browser)
        self.addWidget(editor)
        self.viewport_scroll = self._scroll(canvas, 245)
        self.charts = self._scroll(charts, 256)
        self.saved_sizes: list[int] = []
        self.viewport_scroll.hide()
        self.widths = _Widths(self, settings, self.KEYS[0], self.DEFAULTS[0])

    def _scroll(self, widget: QWidget, width: int) -> QScrollArea:
        area = QScrollArea()
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setWidgetResizable(True)
        area.setMinimumWidth(width)
        area.setWidget(widget)
        self.addWidget(area)
        return area

    def maximize(self, on: bool) -> None:
        if on:
            self.saved_sizes = self.sizes()
            self.charts.hide()
            left = self.saved_sizes[1]
            self.setSizes([0, left, self.width() - left - self.handleWidth(), 0])
        else:
            self.charts.show()
            if self.saved_sizes:
                self.setSizes(self.saved_sizes)
            self.saved_sizes = []

    def activate(self, index: int) -> None:
        self.browser.setVisible(index == 0)
        self.viewport_scroll.setVisible(index != 0)
        self.widths.defaults = self.DEFAULTS[index]
        self.widths.load(self.KEYS[index])
        self.restore()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if hasattr(self, "widths") and not self.saved_sizes:
            self.restore()

    def restore(self) -> None:
        self.widths.restore()

    def reset(self) -> None:
        self.widths.reset()
