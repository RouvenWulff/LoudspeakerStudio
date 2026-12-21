"""Two independent workspace widths and native, empty engineering diagrams."""

from dataclasses import replace
from enum import StrEnum
from functools import partial

from PySide6.QtCore import QSettings, QSize, Qt
from PySide6.QtGui import QAction, QActionGroup, QResizeEvent
from PySide6.QtWidgets import (
    QFrame,
    QScrollArea,
    QSplitter,
    QWidget,
)

from loudspeakerstudio.models.enclosure import Principle

from .appearance import DARK, HANDLE_WIDTH, Theme
from .arrangements import Arrangement
from .diagram_area import DiagramArea
from .diagram_layout import Position, read_range, save_range
from .diagram_view import DiagramView
from .interactive_diagram import InteractiveDiagram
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
# Total SPL will require complex coherent summation before conversion to dB.
RESPONSE_CURVES = {
    Principle.CLOSED: ("Driver SPL",),
    Principle.REFLEX: ("Driver SPL", "Port SPL", "Total SPL"),
    Principle.PASSIVE: ("Driver SPL", "Passive Radiator SPL", "Total SPL"),
}
PREFIX = "enclosure/diagrams/"


class EnclosureDiagram(InteractiveDiagram):
    """Offer the normal axes and interaction without a measurement data source."""

    available: tuple[DiagramType, ...]
    max_action: QAction

    def restore_ranges(self, settings: QSettings, key: str) -> None:
        self.defaults = replace(self.defaults, frequency=(10, 1000))
        self.range_store = settings
        self.key = key
        frequency = read_range(settings, key + "/frequency", frequency=True)
        magnitude = read_range(settings, key + "/magnitude")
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
        super().apply_view(state)
        save_range(self.range_store, self.key + "/frequency", self.state.frequency)
        save_range(self.range_store, self.key + "/magnitude", self.state.magnitude)

    def samples(self) -> tuple[()]:
        return ()

    def inspection_keys(self) -> tuple[()]:
        return ()

    def inspection_layers(self) -> tuple[()]:
        return ()

    def refresh_curves(self) -> None:
        self.empty.setText("No enclosure simulation")


class SimulationPlots(DiagramArea[EnclosureDiagram]):
    """Reuse the Crossover grid, selector, axes, context menu and scaling controls."""

    def __init__(self, settings: QSettings) -> None:
        super().__init__(settings, PREFIX + "layout", PREFIX + "proportions")
        self.theme = DARK
        self.principle: Principle | None = None
        self.kinds: dict[Position, DiagramType] = {}
        name = settings.value(self.layout_key)
        self.arrangement = Arrangement.__members__.get(str(name), Arrangement.FOUR)
        self.grid.configure(Arrangement.SINGLE)
        self.setMinimumWidth(410)

    def sizeHint(self) -> QSize:
        # QScrollArea otherwise uses the plot library's full preferred height
        # for each row when a wrapping results label shares the canvas.
        return self.minimumSizeHint()

    def set_principle(self, principle: Principle) -> None:
        if principle == self.principle:
            return
        self.principle = principle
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
            saved = self.store.value(PREFIX + f"{principle}/{pos}")
            self.kinds[pos] = next(
                (k for k in self.options if k.name == saved), default
            )
        self.maximum = None
        self._transition()

    def select(self, pos: Position, kind: DiagramType) -> None:
        if kind in self.options and self.kinds[pos] != kind:
            self.store.setValue(PREFIX + f"{self.principle}/{pos}", kind.name)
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
        panel = EnclosureDiagram(
            kind.value, unit, scale, phase_overlay=False, selectable=True
        )
        panel.available = tuple(self.options)
        panel.restore_ranges(self.store, PREFIX + f"axes/{pos}/{kind.name}")
        panel.refresh_curves()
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
        for pos, panel in tuple(self.plots.items()):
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

    def apply_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.style_grid(theme)
        for panel in self.plots.values():
            panel.apply_theme(theme)


class EnclosureLayout(QSplitter):
    """One mounted editor. Swap preference owners without moving the editor."""

    KEYS = ("enclosureDesign", "enclosureSimulation", "enclosureResonances")

    def __init__(self, editor: QWidget, canvas: QWidget, settings: QSettings) -> None:
        super().__init__(Qt.Orientation.Horizontal)
        self.setChildrenCollapsible(False)
        self.setHandleWidth(HANDLE_WIDTH)
        self.addWidget(editor)
        self.viewport_scroll = QScrollArea()
        self.viewport_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.viewport_scroll.setWidgetResizable(True)
        self.viewport_scroll.setMinimumWidth(280)
        self.viewport_scroll.setWidget(canvas)
        self.addWidget(self.viewport_scroll)
        self.settings = settings
        self.widths = SplitPreference(self, settings, self.KEYS[0], (1, 3))

    def activate(self, index: int) -> None:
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
