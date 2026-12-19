"""One live result plot per position, independent of the chosen type."""

from collections.abc import Callable
from typing import cast

from PySide6.QtCore import QSettings
from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import QDialog, QGridLayout, QMenu, QWidget

from loudspeakerstudio.models import MeasurementPlane

from .appearance import DARK, Theme
from .axis_links import AxisLinks
from .delay_diagram import DelayDiagram
from .diagram_layout import DEFAULTS, Kind, Position, Presentation, assignment, selected
from .result_plots import ResultDiagram, SolvedDiagram, SpinoramaDiagram, TraceDiagram
from .sonogram import SonogramDiagram

# Menu order and labels can change without changing saved assignments.
_LEVEL = (60, 110, 5)
PLOTS: dict[Kind, tuple[str, str, tuple[int, int, int], type[SolvedDiagram]]] = {
    Kind.SPL: ("SPL", "dB", _LEVEL, ResultDiagram),
    Kind.PHASE: ("Acoustic Phase", "°", (-180, 180, 45), TraceDiagram),
    Kind.DELAY: ("Group Delay", "ms", (-2, 8, 1), DelayDiagram),
    Kind.IMPEDANCE: ("Impedance", "Ω", (0, 40, 5), ResultDiagram),
    Kind.SPINORAMA: ("Spinorama", "dB", _LEVEL, SpinoramaDiagram),
    Kind.HORIZONTAL: ("Horizontal Directivity", "dB", _LEVEL, TraceDiagram),
    Kind.VERTICAL: ("Vertical Directivity", "dB", _LEVEL, TraceDiagram),
    Kind.HORIZONTAL_SONOGRAM: (
        "Horizontal Sonogram",
        "dB",
        (-90, 90, 15),
        SonogramDiagram,
    ),
    Kind.VERTICAL_SONOGRAM: ("Vertical Sonogram", "dB", (-90, 90, 15), SonogramDiagram),
}


class DiagramWorkspace(QWidget):
    """Own six active panels and a bounded set of reusable plot widgets."""

    def __init__(self, store: QSettings) -> None:
        super().__init__()
        self.setObjectName("diagrams")
        self.store = store
        self.axes = AxisLinks(self, store)
        self.theme = DARK
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(1)
        self.kinds = {p: selected(store, p) for p in Position}
        self.plots: dict[Position, SolvedDiagram] = {}
        # A fixed upper bound of one lazily built shell per cell and type.
        # Idle shells retain no plotted observations or rendered pixels.
        self._shells: dict[tuple[Position, Kind], SolvedDiagram] = {}
        self.replaced: Callable[[Position], None] | None = None
        for position in Position:
            self._mount(position)
        self.axes.initialize()
        self._link()
        sample = self.panels[0]
        minimum = (
            sample.title.fontMetrics().horizontalAdvance("H Dir.")
            + sample.fontMetrics().horizontalAdvance("dB SPL")
            + 2 * sample.controls.plus.width()
            + 24
            + sample.fontMetrics().horizontalAdvance("Curves")
            + 15
        )
        for column in range(2):
            self.grid.setColumnMinimumWidth(column, minimum)
            self.grid.setColumnStretch(column, 1)
        for row in range(3):
            self.grid.setRowStretch(row, 1)

    @property
    def panels(self) -> list[SolvedDiagram]:
        return list(self.plots.values())

    def _mount(self, position: Position) -> SolvedDiagram:
        kind = self.kinds[position]
        key = position, kind
        if key not in self._shells:
            self._shells[key] = self._create(position)
        panel = self._shells[key]
        self.plots[position] = panel
        self.grid.addWidget(panel, *divmod(tuple(Position).index(position), 2))
        panel.blockSignals(False)
        for action in panel.findChildren(QAction):
            action.blockSignals(False)
        for action in panel.selector.title.choices.actions():
            if action.data() == kind.value:
                action.setChecked(True)
        return panel

    def _create(self, position: Position) -> SolvedDiagram:
        kind = self.kinds[position]
        name, unit, scale, factory = PLOTS[kind]
        panel = factory(name, unit, scale)
        menu = panel.selector.title.choices
        group = QActionGroup(menu)
        for option, (label, *_) in PLOTS.items():
            if option in (Kind.HORIZONTAL, Kind.HORIZONTAL_SONOGRAM):
                menu.addSeparator()
            action = menu.addAction(label)
            group.addAction(action)
            action.setCheckable(True)
            action.setChecked(option == kind)
            action.setData(option.value)
        group.triggered.connect(
            lambda action: (
                self.select(position, Kind(action.data()))
                if self.plots[position] is panel
                else None
            )
        )
        prefs = Presentation(self.store, position, kind)
        panel.state, automatic = prefs.view(
            panel.defaults, can_fit=isinstance(panel, TraceDiagram)
        )
        if isinstance(panel, TraceDiagram):
            panel.automatic = automatic
        if isinstance(panel, SonogramDiagram):
            panel.restore(
                prefs,
                MeasurementPlane.HORIZONTAL
                if kind == Kind.HORIZONTAL_SONOGRAM
                else MeasurementPlane.VERTICAL,
            )
        panel.controls.sync(panel.state)
        self.axes.bind(
            panel,
            prefs,
            kind in (Kind.SPL, Kind.SPINORAMA, Kind.HORIZONTAL, Kind.VERTICAL),
        )
        panel.controls.wheel.shift_range = (
            panel.link_level is not None or kind == Kind.DELAY
        )
        if kind == Kind.IMPEDANCE:
            key = prefs.prefix + "extrema"
            legacy = (
                self.store.value("diagrams/impedanceExtrema")
                if prefs.original
                else False
            )
            panel.inspection.extrema.setChecked(
                self.store.value(key, legacy) in (True, "true")
            )
            panel.inspection.extrema.toggled.connect(
                lambda checked: self.store.setValue(key, checked)
            )
        return panel

    def _link(self) -> None:
        first, *others = (p.inspection for p in self.panels)
        first.link(others[0], *others[1:])

    def select(self, position: Position, kind: Kind) -> None:
        """Replace one widget, retiring all input and rendering state with it."""
        if self.kinds[position] == kind:
            return
        old = self.plots[position]
        cursor = old.inspection.cursor.isChecked()
        focused = old.selector.title.hasFocus()
        old.inspection.clear()
        old.inspection.group = (old.inspection,)
        for menu in old.findChildren(QMenu):
            menu.close()
        for dialog in old.findChildren(QDialog):
            dialog.reject()
        # Disable idle actions before detaching the plot from publication.
        old.blockSignals(True)
        for action in old.findChildren(QAction):
            action.blockSignals(True)
        old.hide()
        self.grid.removeWidget(old)
        old.inspection.cache.release()
        old.release_results()
        self.kinds[position] = kind
        self.store.setValue(assignment(position), kind.value)
        created = (position, kind) not in self._shells
        panel = self._mount(position)
        self.axes.mount(panel)
        panel.inspection.cursor.setChecked(cursor)
        self._link()
        if created or panel.theme != self.theme:
            panel.apply_theme(self.theme)
        if self.replaced:
            self.replaced(position)
        panel.show()
        if focused:
            panel.selector.title.setFocus()

    def reset_layout(self) -> None:
        for position, kind in DEFAULTS.items():
            self.select(position, kind)
            self.store.remove(assignment(position))

    def apply_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.setStyleSheet(f"#diagrams {{background: {theme.border}}}")
        for panel in self.panels:
            # Menu swatches are rendered on opening and would keep the old inks.
            button = panel.selector.curves
            if button and button.menu() and button.menu().isVisible():
                button.menu().close()
            panel.apply_theme(theme)

    def first(self, kind: Kind) -> SolvedDiagram:
        """Convenience access to the first visible instance of a given type."""
        return next(self.plots[p] for p, k in self.kinds.items() if k == kind)

    @property
    def response(self) -> ResultDiagram:
        return cast(ResultDiagram, self.first(Kind.SPL))

    @property
    def impedance(self) -> ResultDiagram:
        return cast(ResultDiagram, self.first(Kind.IMPEDANCE))

    @property
    def phase(self) -> TraceDiagram:
        return cast(TraceDiagram, self.first(Kind.PHASE))

    @property
    def horizontal(self) -> TraceDiagram:
        return cast(TraceDiagram, self.first(Kind.HORIZONTAL))

    @property
    def vertical(self) -> TraceDiagram:
        return cast(TraceDiagram, self.first(Kind.VERTICAL))

    @property
    def power(self) -> SpinoramaDiagram:
        return cast(SpinoramaDiagram, self.first(Kind.SPINORAMA))
