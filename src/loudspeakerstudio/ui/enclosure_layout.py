"""Independent workspace panes and native engineering diagrams."""

from dataclasses import dataclass, replace
from enum import StrEnum
from functools import partial
from math import ceil, floor

import numpy as np
from PySide6.QtCore import QEvent, QObject, QSettings, QSize, Qt, Slot
from PySide6.QtGui import QAction, QActionGroup, QColor, QResizeEvent
from PySide6.QtWidgets import (
    QFrame,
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
from .diagram_view import DiagramView
from .inspection_overlay import Annotation, number
from .result_plots import Curve, ResultDiagram
from .results import TraceMenu
from .workspace_sizes import SplitPreference


class DiagramType(StrEnum):
    RESPONSE = "Frequency Response"
    IMPEDANCE = "Impedance"
    CONE = "Cone Excursion"
    DELAY = "Group Delay"
    PORT = "Port Velocity"
    RADIATOR = "Passive Radiator Excursion"
    MAXIMUM = "Maximum SPL"
    ELECTRICAL = "Electrical Phase"
    ACOUSTIC = "Acoustic Phase"


AXES = {
    DiagramType.RESPONSE: ("dB SPL", (60, 110, 5)),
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
# Only the visibility of each contribution is editable.
RESPONSE_CURVES = {
    Principle.CLOSED: ("Driver SPL",),
    Principle.REFLEX: ("Driver SPL", "Port SPL", "Total SPL"),
    Principle.PASSIVE: ("Driver SPL", "Passive Radiator SPL", "Total SPL"),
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

    def _entries(self, menu: QMenu) -> None:
        if len(self.available) > 1:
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
            return QColor(theme.accent if self.name == "Xmech" else theme.open_pin)
        return super().color(theme)


class EnclosureDiagram(ResultDiagram):
    """Reuse the normal result layers, cursor and persisted view."""

    picker: ResponseMenu | None = None
    automatic: bool = True
    published: Response | None = None

    available: tuple[DiagramType, ...]
    max_action: QAction

    def restore_ranges(self, settings: QSettings, key: str) -> None:
        self.defaults = _ArrayView(
            self.defaults.magnitude,
            frequency=(10, 1000),
            impedance=self.defaults.impedance,
            delay=self.defaults.delay,
            step=self.defaults.step,
        )
        # Wrapping messages must not request the plot's full preferred height.
        self.plot.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.range_store = settings
        self.key = key
        frequency = read_range(settings, key + "/frequency", frequency=True)
        magnitude = read_range(settings, key + "/magnitude")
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
        super().apply_view(view)

    def apply_view(self, state: DiagramView) -> None:
        self.automatic = state.magnitude == self.defaults.magnitude
        super().apply_view(state)
        save_range(self.range_store, self.key + "/frequency", self.state.frequency)
        save_range(self.range_store, self.key + "/magnitude", self.state.magnitude)

    def publish(self, kind: DiagramType, result: Response) -> None:
        if result == self.published:
            return
        self.published = result
        p = result.prediction
        data = p.spectrum if p else None
        curves: list[Curve] = []
        message = result.message
        if data:
            hz = data.hz
            phase = np.zeros_like(hz)
            if kind == DiagramType.RESPONSE:
                from loudspeakerstudio.simulation.enclosure_grid import Complex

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
        if self.automatic and curves:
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
        prediction = self.published.prediction if self.published else None
        data = prediction.spectrum if prediction else None
        if data and self.picker and any(c.total for c in self.curves):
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
                        f"{action.text()}\n{number(hz)} Hz",
                        hz,
                        level,
                        self.curves[-1].color(self.theme),
                        series=self.curves[-1].name,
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
        page: str = "analysis",
        cutoffs: Cutoffs | None = None,
    ) -> None:
        self.prefix = f"enclosure/{page}/"
        super().__init__(settings, self.prefix + "layout", self.prefix + "proportions")
        self.cutoffs = cutoffs or Cutoffs(settings)
        self.theme = DARK
        self.result = Response("Select a driver")
        self.principle: Principle | None = None
        self.kinds: dict[Position, DiagramType] = {}
        name = settings.value(self.layout_key)
        self.arrangement = Arrangement.__members__.get(
            str(name), Arrangement.ONE_TWO if page == "analysis" else Arrangement.TWO
        )
        self.grid.configure(Arrangement.SINGLE)

    def sizeHint(self) -> QSize:
        # Allow the plots to shrink with the surrounding scroll area.
        return self.minimumSizeHint()

    def reset_layout(self) -> None:
        if self.prefix != "enclosure/analysis/":
            super().reset_layout()
            return
        self.store.remove(self.layout_key)
        self.store.remove(f"{self.grid.prefix}/{Arrangement.ONE_TWO.name}")
        for kind in Principle:
            for slot in tuple(Position)[:3]:
                self.store.remove(self.prefix + f"{kind}/{slot}")
        self.arrangement = Arrangement.ONE_TWO
        self.maximum = None
        if self.principle is not None:
            current = self.principle
            result = self.result
            self.principle = None
            self.set_principle(current)
            self.publish(result)
        self.layout_changed.emit()

    def set_principle(self, principle: Principle) -> None:
        if principle == self.principle:
            return
        self.principle = principle
        self.result = Response("Select a driver")
        self.options = [
            k
            for k in AXES
            if k not in (DiagramType.PORT, DiagramType.RADIATOR)
            or k == DEFAULT_LAST[principle]
        ]
        defaults = (
            DiagramType.RESPONSE,
            DiagramType.IMPEDANCE,
            DiagramType.CONE,
            DEFAULT_LAST[principle],
            DiagramType.DELAY
            if principle != Principle.CLOSED
            else DiagramType.RESPONSE,
            DiagramType.IMPEDANCE,
        )
        for pos, default in zip(Position, defaults, strict=True):
            saved = self.store.value(self.prefix + f"{principle}/{pos}")
            self.kinds[pos] = next(
                (k for k in self.options if k.name == saved), default
            )
        self.maximum = None
        self._transition()

    def publish(self, result: Response) -> None:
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
            if title_focus:
                self.plots[pos].selector.title.setFocus()
            elif chart_focus:
                self.plots[pos].plot.setFocus()

    def _create(self, pos: Position) -> EnclosureDiagram:
        kind = self.kinds[pos]
        unit, scale = AXES[kind]
        panel = EnclosureDiagram(kind.value, unit, scale)
        panel.available = tuple(self.options)
        panel.restore_ranges(self.store, self.prefix + f"axes/{pos}/{kind.name}")
        if kind == DiagramType.RESPONSE:
            panel.picker = ResponseMenu(panel, self.cutoffs)
            panel.selector.install(panel.picker.button)
            for action in self.cutoffs.actions.values():
                action.toggled.connect(panel.annotations)
            if self.principle in (Principle.REFLEX, Principle.PASSIVE):
                prefs = Presentation(self.store, pos, Kind.SPL)
                section = "reflex" if self.principle == Principle.REFLEX else "passive"
                prefs.prefix = self.prefix + f"{section}/{pos}/response/"
                panel.picker.hidden = prefs.names()
                panel.picker.save_selection = prefs.save_hidden
                panel.plot_legend = PlotLegend(panel, prefs, group_sources=False)
                # Keep the low-frequency knee clear on compact grids.
                if not self.store.contains(panel.plot_legend.key + "position"):
                    panel.plot_legend.anchor = (0.55, 1.0)
        if kind == DiagramType.RADIATOR:
            prefs = Presentation(self.store, pos, Kind.SPL)
            prefs.prefix = self.prefix + f"passive/{pos}/excursion/"
            panel.plot_legend = PlotLegend(panel, prefs, group_sources=False)
        panel.publish(kind, self.result)
        menu = panel.selector.title.choices
        group = QActionGroup(menu)
        for option in self.options:
            action = menu.addAction(option.value)
            group.addAction(action)
            action.setCheckable(True)
            action.setChecked(option == kind)
            action.triggered.connect(partial(self.select, pos, option))
        panel.header.installEventFilter(self)
        panel.plot.viewport().installEventFilter(self)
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
            if (
                pos not in cells
                or panel.selector.title.full_title != self.kinds[pos].value
                or panel.available != tuple(self.options)
            ):
                panel.hide()
                panel.deleteLater()
                del self.plots[pos]
        for pos, (row, col, span) in cells.items():
            if pos not in self.plots:
                self.plots[pos] = self._create(pos)
            panel = self.plots[pos]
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

    def apply_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.style_grid(theme)
        for panel in self.plots.values():
            panel.apply_theme(theme)


class _Widths(SplitPreference):
    """Ignore hidden slots when recording the active page's proportions."""

    def _remember(self) -> None:
        sizes = self.splitter.sizes()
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


class DriverColumn(QSplitter):
    """Keep the driver list in place while scrolling through parameters."""

    def __init__(self, browser: QWidget, editor: QWidget, settings: QSettings) -> None:
        super().__init__(Qt.Orientation.Vertical)
        self.setChildrenCollapsible(False)
        self.setHandleWidth(max(6, HANDLE_WIDTH))
        self.addWidget(browser)
        self.addWidget(editor)
        self.rows = SplitPreference(self, settings, "enclosureDriverRows", (42, 58))
        handle = self.handle(1)
        assert handle
        handle.setToolTip("Double-click to reset driver panel heights")
        handle.installEventFilter(self)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.MouseButtonDblClick and watched is self.handle(
            1
        ):
            self.rows.reset()
            return True
        return super().eventFilter(watched, event)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if hasattr(self, "rows"):
            self.rows.restore()


class EnclosureLayout(QSplitter):
    """Keep the editor mounted while switching page-specific preferences."""

    KEYS = ("simulationColumns", "cabinetColumns", "analysisColumns")
    DEFAULTS = ((25, 25, 0, 50), (0, 24, 44, 32), (0, 24, 0, 76))

    def __init__(
        self,
        browser: DriverColumn,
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
        self._scroll(charts, 256)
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

    def activate(self, index: int) -> None:
        self.browser.setVisible(index == 0)
        self.viewport_scroll.setVisible(index == 1)
        self.widths.defaults = self.DEFAULTS[index]
        self.widths.load(self.KEYS[index])
        self.restore()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if hasattr(self, "widths"):
            self.restore()

    def restore(self) -> None:
        self.widths.restore()

    def reset(self) -> None:
        self.widths.reset()
        if not self.browser.isHidden():
            self.browser.rows.reset()
