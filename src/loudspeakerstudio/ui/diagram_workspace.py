"""One live result plot per position, independent of the chosen type."""

from collections.abc import Callable
from typing import cast

from PySide6.QtCore import QEvent, QObject, QSettings, Qt, Signal
from PySide6.QtGui import QAction, QActionGroup, QKeyEvent, QMouseEvent
from PySide6.QtWidgets import QApplication, QDialog, QMenu, QWidget

from loudspeakerstudio.models import MeasurementPlane

from .appearance import DARK, Theme
from .arrangements import LAYOUT_KEY, Arrangement, restore_layout
from .axis_links import AxisLinks
from .delay_diagram import DelayDiagram
from .diagram_grid import PROPORTIONS, DiagramGrid
from .diagram_layout import Kind, Position, Presentation, assignment
from .diagram_legend import PlotLegend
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
    """Map six stable positions to a bounded set of active plots."""

    layout_changed = Signal()

    def __init__(self, store: QSettings, *, single: Position | None = None) -> None:
        super().__init__()
        self.setObjectName("diagrams")
        self.store = store
        self.axes = AxisLinks(self, store)
        self.theme = DARK
        self.grid = DiagramGrid(self, store)
        self.arrangement, self.kinds = restore_layout(store)
        self.plots: dict[Position, SolvedDiagram] = {}
        # A fixed upper bound of one lazily built shell per cell and type.
        # Idle shells retain no plotted observations or rendered pixels.
        self._shells: dict[tuple[Position, Kind], SolvedDiagram] = {}
        self.replaced: Callable[[], None] | None = None
        self.maximum: Position | None = single
        self._actions: dict[SolvedDiagram, QAction] = {}
        for position in self.arrangement.cells(single):
            self._mount(position)
        self._place()
        self.axes.initialize()
        self._link()
        minimum = self.panels[0].selector.minimum_column()
        for column in range(2):
            self.grid.setColumnMinimumWidth(column, minimum)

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

        panel.blockSignals(False)
        for action in panel.findChildren(QAction):
            action.blockSignals(False)
        for action in panel.selector.title.choices.actions():
            if action.data() == kind.value:
                action.setChecked(True)
        return panel

    def retained_position(self, kind: Kind) -> Position:
        for pos, existing in reversed(self._shells):
            if existing == kind:
                return pos
        keys = self.store.allKeys()
        for pos in Position:
            prefix = Presentation(self.store, pos, kind).prefix
            if any(k.startswith(prefix) for k in keys):
                return pos
        return next(
            (pos for pos in Position if self.kinds[pos] == kind), Position.TOP_LEFT
        )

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
                if self.plots.get(position) is panel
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
        if not isinstance(panel, SonogramDiagram):
            panel.plot_legend = PlotLegend(panel, prefs)
        panel.controls.menu.addSeparator()
        action = panel.controls.menu.addAction("Maximize Diagram")
        self._actions[panel] = action
        action.triggered.connect(lambda: self.toggle_maximum(position))
        panel.header.installEventFilter(self)
        panel.plot.viewport().installEventFilter(self)
        if kind == Kind.IMPEDANCE:
            key = prefs.prefix + "extrema"
            legacy = (
                self.store.value("diagrams/impedanceExtrema", True)
                if prefs.original
                else True
            )
            panel.inspection.extrema.setChecked(
                self.store.value(key, legacy) in (True, "true")
            )
            panel.inspection.extrema.toggled.connect(
                lambda checked: self.store.setValue(key, checked)
            )
        return panel

    def _link(self) -> None:
        group = tuple(p.inspection for p in self.panels)
        for inspection in group:
            inspection.group = group

    def _place(self) -> None:
        cells = self.arrangement.cells(self.maximum)
        for pos, (row, column, span) in cells.items():
            panel = self.plots[pos]
            panel.column_span = span
            panel.plot_box.single = len(cells) == 1
            panel.plot_box.invalidate()
            panel.setAutoFillBackground(panel.plot_box.single)
            action = self._actions[panel]
            action.setText("Restore Diagram" if self.maximum else "Maximize Diagram")
            action.setEnabled(self.arrangement != Arrangement.SINGLE)
            self.grid.addWidget(panel, row, column, 1, span)

        self.grid.configure(Arrangement.SINGLE if self.maximum else self.arrangement)

    def _retire(self, panel: SolvedDiagram) -> None:
        # A retained plot may have been used long after its first mount.
        key = next(k for k, value in self._shells.items() if value is panel)
        self._shells[key] = self._shells.pop(key)
        panel.inspection.group = (panel.inspection,)
        for menu in panel.findChildren(QMenu):
            menu.close()
        for dialog in panel.findChildren(QDialog):
            dialog.reject()
        panel.blockSignals(True)
        for action in panel.findChildren(QAction):
            action.blockSignals(True)
        panel.hide()
        panel.inspection.cache.release()
        panel.release_results()

    def _transition(self) -> None:
        """Retire outgoing plots before subscribing new ones to current results."""
        previous = self.plots.copy()
        cursor = self.panels[0].inspection.cursor.isChecked()
        self.panels[0].inspection.clear()
        cells = self.arrangement.cells(self.maximum)
        for pos, old in previous.items():
            self.grid.removeWidget(old)
            if pos not in cells or self._shells.get((pos, self.kinds[pos])) is not old:
                self._retire(old)
        self.plots.clear()
        joining = []
        for pos in cells:
            key = pos, self.kinds[pos]
            if pos in previous and previous[pos] is self._shells.get(key):
                self.plots[pos] = previous[pos]
                continue
            created = key not in self._shells
            panel = self._mount(pos)
            self.axes.mount(panel)
            panel.inspection.cursor.setChecked(cursor)
            if created or panel.theme != self.theme:
                panel.apply_theme(self.theme)
            joining.append(panel)
        self._place()
        self._link()
        if self.replaced and previous != self.plots:
            self.replaced()
        for panel in joining:
            panel.show()
        self.grid.activate()
        self.axes.schedule_labels()

    def arrange(self, layout: Arrangement) -> None:
        if self.arrangement == layout:
            return
        self.arrangement = layout
        self.store.setValue(LAYOUT_KEY, layout.name)
        self.maximum = None
        self._transition()
        self.layout_changed.emit()

    def toggle_maximum(self, position: Position) -> None:
        if position not in self.plots or self.arrangement == Arrangement.SINGLE:
            return
        self.maximum = None if self.maximum else position
        self._transition()
        self.plots[position].plot.setFocus(Qt.FocusReason.OtherFocusReason)

    def restore(self) -> None:
        if self.maximum:
            self.toggle_maximum(self.maximum)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if (
            self.maximum
            and event.key() == Qt.Key.Key_Escape
            and not QApplication.activePopupWidget()
            and not QApplication.activeModalWidget()
        ):
            self.restore()
            event.accept()
            return
        super().keyPressEvent(event)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if (
            event.type() != QEvent.Type.MouseButtonDblClick
            or not isinstance(event, QMouseEvent)
            or event.button() != Qt.MouseButton.LeftButton
            or event.modifiers() != Qt.KeyboardModifier.NoModifier
            or self.arrangement == Arrangement.SINGLE
        ):
            return False
        point = event.position()
        for pos, panel in self.plots.items():
            if watched is panel.header:
                child = panel.header.childAt(point.toPoint())
                if child and child is not panel.unit:
                    return False
            elif watched is panel.plot.viewport():
                inspection = panel.inspection
                scene = panel.plot.mapToScene(point.toPoint())
                if (
                    inspection.cursor.isChecked()
                    or inspection.paused
                    or not panel.view.sceneBoundingRect().contains(scene)
                    or inspection.overlay.highlight.pick(point) is not None
                ):
                    return False
            else:
                continue
            self.toggle_maximum(pos)
            return True
        return False

    def select(self, position: Position, kind: Kind) -> None:
        """Change only this position, retaining all other display choices."""
        if self.kinds[position] == kind:
            return
        self.kinds[position] = kind
        self.store.setValue(LAYOUT_KEY, self.arrangement.name)
        self.store.setValue(assignment(position), kind.value)
        if position in self.plots:
            previous = self.plots[position]
            focused = previous.selector.title.hasFocus()
            chart_focus = previous.plot.hasFocus()
            self._transition()
            if focused:
                self.plots[position].selector.title.setFocus()
            elif chart_focus:
                self.plots[position].plot.setFocus()

    def reset_layout(self) -> None:
        """Reset only the selected layout's geometry, even while maximized."""
        if self.arrangement == Arrangement.SINGLE:
            return
        self.store.remove(f"{PROPORTIONS}/{self.arrangement.name}")
        if self.maximum:
            self.restore()
        else:
            self.grid.configure(self.arrangement)
            self.grid.activate()

    def apply_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.setStyleSheet(
            f"#diagrams {{background: {theme.border}}}"
            f"Separator:hover {{background: {theme.accent};}}"
        )
        for panel in self.panels:
            # Menu swatches are rendered on opening and would keep the old inks.
            button = panel.selector.curves
            if button and button.menu() and button.menu().isVisible():
                button.menu().close()
            panel.apply_theme(theme)

    def first(self, kind: Kind) -> SolvedDiagram:
        """Convenience access to the first visible instance of a given type."""
        return next(
            panel for pos, panel in self.plots.items() if self.kinds[pos] == kind
        )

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
