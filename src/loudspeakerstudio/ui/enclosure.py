"""Native enclosure selection, assignment and design overview."""

from collections.abc import Callable
from dataclasses import replace
from decimal import Decimal
from functools import partial
from html import escape
from pathlib import Path
from uuid import UUID

from PySide6.QtCore import QSettings, QSignalBlocker, QSize, Qt, Signal
from PySide6.QtGui import QIcon, QResizeEvent, QWheelEvent
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QTabBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.application import studies
from loudspeakerstudio.application.box_alignment import advice, aligned
from loudspeakerstudio.application.bracing import inspect as inspect_braces
from loudspeakerstudio.application.chambers import (
    Account,
    fit_room,
    ledger,
    structure,
    sync,
)
from loudspeakerstudio.application.construction import allocation, components
from loudspeakerstudio.application.enclosure_response import Response, response
from loudspeakerstudio.application.rooms import geometry_check
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import DriverDefinition
from loudspeakerstudio.models.cabinet import Geometry
from loudspeakerstudio.models.driver_parameters import NAMES
from loudspeakerstudio.models.enclosure import (
    Balanced,
    Chamber,
    Enclosures,
    Principle,
    Role,
    Topology,
    Variant,
    VolumeMode,
    connections,
)
from loudspeakerstudio.models.project import Project
from loudspeakerstudio.models.proposals import adopt
from loudspeakerstudio.models.tuning import radiator_result
from loudspeakerstudio.models.volume import balance, effective_volume, resolve_port

from .analysis import DesignBrowser
from .appearance import (
    DARK,
    ICON_SIZE,
    Theme,
    header_height,
    secondary_font,
    symbol,
    title_font,
)
from .cabinet_components import Components
from .cabinet_drawing import CabinetView
from .cabinet_inputs import CabinetInputs
from .cabinet_proposals import CabinetProposals
from .driver_assignment import Choice, driver_names
from .driver_images import picture
from .driver_measurements import tab_style
from .driver_toolbar import DriverToolbar, column_heading
from .drivers import driver_style
from .enclosure_form import ParameterForm, choice_row, litres, number
from .enclosure_layout import Cutoffs, EnclosureLayout, SimulationPlots
from .enclosure_selection import (
    PRINCIPLES,
    DesignRow,
    DriverSelection,
    EnclosureEdits,
    new_design,
)
from .enclosure_signal import SignalInput
from .quick_entry import ProjectPicker, QuickEntry
from .recommendation import Recommendation
from .resonances import Resonances
from .sealed_tuning import ClosedTuning
from .simulation_driver import DriverCard
from .simulation_picker import SimulationPicker
from .tuning import TuningInputs


def _menu(label: str) -> Choice:
    box = Choice(label)
    box.fit_choices = True
    box.setFixedHeight(header_height())
    return box


class InstanceLabel(QLabel):
    """Keep long model names legible without widening the properties pane."""

    def __init__(self, value: str) -> None:
        super().__init__()
        self.full = value
        self.setAccessibleName(value)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setText(value)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.setText(
            self.fontMetrics().elidedText(
                self.full, Qt.TextElideMode.ElideRight, self.width()
            )
        )


class Quantity(QSpinBox):
    """Scrolling through a form must never discard instances."""

    def control(self, name: str) -> QWidget:
        self.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.setAccessibleName(name)
        self.setKeyboardTracking(False)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedWidth(54)
        panel = QWidget()
        row = QHBoxLayout(panel)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(3)
        for label, tip, action in (
            ("−", "Decrease", self.stepDown),
            ("+", "Increase", self.stepUp),
        ):
            button = QToolButton()
            button.setText(label)
            button.setFixedSize(header_height(), header_height())
            button.setAccessibleName(f"{tip} {name}")
            button.setToolTip(button.accessibleName())
            button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            button.clicked.connect(action)
            row.addWidget(button)
            if label == "−":
                row.addWidget(self)
        return panel

    def wheelEvent(self, event: QWheelEvent) -> None:
        event.ignore()


class AssignmentSection(QWidget):
    """Use the same project selector and library action for each chassis role."""

    requested = Signal(str, object)

    def __init__(self, role: Role) -> None:
        super().__init__()
        self.role = role
        name = "Drivers" if role == Role.DRIVER else "Passive Radiators"
        form = QVBoxLayout(self)
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(3)
        head = QHBoxLayout()
        head.setSpacing(2)
        title = self.title = QLabel(name)
        title.setFont(title_font())
        title.setWordWrap(True)
        head.addWidget(title, 1)
        self.tools = {}
        for icon, tip in (
            ("new", "Add from Project…"),
            ("library", "Add from Library…"),
            ("quick", "Quick Entry…"),
        ):
            button = QToolButton()
            button.setAutoRaise(True)
            button.setFixedSize(header_height(), header_height())
            button.setIconSize(QSize(ICON_SIZE, ICON_SIZE))
            button.setToolTip(tip)
            button.setAccessibleName(f"{name} · {tip}")
            button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            button.clicked.connect(partial(self.requested.emit, icon, role))
            head.addWidget(button)
            self.tools[icon] = button
        self.library = self.tools["library"]
        form.addLayout(head)
        self.rows = QVBoxLayout()
        self.rows.setSpacing(2)
        form.addLayout(self.rows)


class EnclosureWorkspace(QWidget):
    """Keep the editor and its overview mounted across workspace changes."""

    library_requested = Signal(object, bool)
    parameters_requested = Signal(object)
    history_changed = Signal()
    selection_changed = Signal()

    library_saved = Signal()

    def __init__(self, session: ProjectSession, settings: QSettings) -> None:
        super().__init__()
        self.session = session
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.tabs = QTabBar()
        self.tabs.setDocumentMode(True)
        self.tabs.setDrawBase(False)
        self.tabs.setExpanding(False)
        for name in ("Simulation", "Cabinet Designer", "Resonances"):
            self.tabs.addTab(name)
        nav = QHBoxLayout()
        nav.setContentsMargins(4, 2, 4, 2)
        nav.addWidget(self.tabs)
        nav.addStretch()
        layout.addLayout(nav)
        self.theme = DARK
        self.selection = DriverSelection()
        self.edits = EnclosureEdits(session)
        self.browser = DesignBrowser()
        self.rows: list[DesignRow] = []
        self.browser.reorder.connect(self._move_design)
        self.browser.chosen.connect(self._choose_system)
        self.last_display: Project | None = None
        self.live = Response("")
        self.browser.buttons["new"].clicked.connect(self._add_design)
        for key in ("duplicate", "rename", "delete"):
            self.browser.buttons[key].clicked.connect(partial(self._command, key))
        self.library_path: Path | None = None
        self.settings = settings
        self.last_simulation: UUID | None = None
        self.browser.buttons["cabinet"].clicked.connect(self.create_cabinet)
        self.browser.color_changed.connect(self.choose_color)
        self.browser.visibility.connect(self._visibility)
        self.card = DriverCard()
        self.card.change.clicked.connect(lambda: self.pick_driver(change=True))
        self.card.pencil.clicked.connect(lambda: self.pick_driver(edit=True))
        self.editor = self._editor()
        self.charts = QWidget()
        charts = QVBoxLayout(self.charts)
        charts.setContentsMargins(0, 0, 0, 0)
        charts.setSpacing(0)
        self.graph_title = column_heading("Graphs")
        charts.addWidget(self.graph_title)
        cutoffs = Cutoffs(settings)
        self.pages = [
            SimulationPlots(settings, name, cutoffs)
            for name in ("simulation", "cabinet", "resonances")
        ]
        self.resonances = Resonances(session, self.pages[2])
        self.resonances.cabinet.clicked.connect(self.open_cabinet)
        self.resonances.changed.connect(self.selection_changed.emit)
        self.pinned.addWidget(self.resonances, 1)
        self.resonances.hide()
        self.centre = self._canvas()
        self.components = Components(self)
        self.pinned.insertWidget(2, self.components)
        self.form.insertWidget(1, self.components.structures)
        self.form.insertWidget(2, self.components.details)
        self.form.insertWidget(3, self.components.brace_form)
        self.last_cabinet: Project | None = None
        self.designer_id: UUID | None = None
        self.designer_history = self.session.history
        charts.addWidget(self.empty)
        for plots in self.pages:
            charts.addWidget(plots, 1)
        self.panes = EnclosureLayout(
            self.browser, self.editor, self.centre, self.charts, settings
        )
        layout.addWidget(self.panes, 1)
        self._shown: object = None
        self._displayed: object = None
        self.tabs.currentChanged.connect(self._switch)

    @property
    def graphs(self) -> SimulationPlots:
        return self.pages[self.tabs.currentIndex()]

    def open_cabinet(self) -> None:
        self.tabs.setCurrentIndex(1)

    def finish(self) -> None:
        if not self.resonances.isHidden():
            return
        self.signal.finish()
        self.inputs.finish()
        self.tuning.finish()
        self.closed.finish()

    def _switch(self, index: int) -> None:
        self.components.tools.maximum.setChecked(False)
        self.components.tools.cancel()
        self.finish()
        self.resonances.drawing.setVisible(index == 2)
        self.panes.activate(index)
        # Legacy net-volume designs may appear in both lists. A page switch
        # must still restore each list's own selection by identity.
        preferred = self.last_simulation if index == 0 else self.designer_id
        if (
            preferred
            and preferred != self.designs.selected
            and any(
                v.id == preferred
                and (v.acoustic if index == 0 else v.simulation is None)
                for v in self.designs.variants
            )
        ):
            self.session.select_enclosure(preferred)
        else:
            self.refresh()
        if index == 0 and (item := self.browser.tree.currentItem()):
            self.browser.tree.scrollToItem(item)
        self.viewport_scroll.verticalScrollBar().setValue(0)
        self.panes.viewport_scroll.verticalScrollBar().setValue(0)

    @property
    def designs(self) -> Enclosures:
        return self.edits.project.enclosures

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if self.components.isVisible():
            self.components.fit_rows()

    def _editor(self) -> QWidget:
        editor = QWidget()
        editor.setMinimumWidth(300)
        self.pinned = pinned = QVBoxLayout(editor)
        pinned.setContentsMargins(0, 6, 0, 0)
        pinned.setSpacing(4)
        self.design_box = Choice("Enclosure design")
        self.design_box.setPlaceholderText("No enclosure design")
        self.design_box.currentIndexChanged.connect(self._select_design)
        top = QHBoxLayout()
        top.setContentsMargins(10, 0, 10, 0)
        top.addWidget(self.design_box, 1)
        self.cabinet_bar = DriverToolbar("Cabinet toolbar")
        self.cabinet_buttons = {}
        for key in ("new", "rename", "duplicate", "delete"):
            button = self.cabinet_bar.add_button(key.title() + " Cabinet")
            button.clicked.connect(
                self._new_cabinet if key == "new" else partial(self._command, key)
            )
            self.cabinet_buttons[key] = button
        self.cabinet_bar.row.addStretch()
        pinned.addWidget(self.cabinet_bar)
        pinned.addLayout(top)
        self.legacy = _menu("Legacy volume")
        self.legacy.setToolTip(
            "Earlier project · select the volume to edit. All volumes are preserved."
        )
        self.legacy.currentIndexChanged.connect(self._select_volume)
        pinned.addWidget(self.legacy)
        self.parameter_title = column_heading("Parameters")
        pinned.addWidget(self.parameter_title)
        self.viewport_scroll = QScrollArea()
        self.viewport_scroll.setWidgetResizable(True)
        self.viewport_scroll.setFrameShape(QFrame.Shape.NoFrame)
        pinned.addWidget(self.viewport_scroll, 1)
        body = QWidget()
        self.viewport_scroll.setWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)
        self.details = ParameterForm()
        self.form = form = QVBoxLayout(self.details)
        form.setContentsMargins(10, 4, 10, 8)
        form.setSpacing(5)
        self.remove_buttons: dict[UUID, QToolButton] = {}
        self.parameter_buttons: dict[UUID, QToolButton] = {}
        self.drivers = AssignmentSection(Role.DRIVER)
        self.radiators = AssignmentSection(Role.RADIATOR)
        self.principle = _menu("Enclosure type")
        self.principle.addItems(list(PRINCIPLES.values()))
        self.marker = Recommendation(self.principle)
        self.principle.currentIndexChanged.connect(self._configure)
        self.principle.activated.connect(self._confirm_principle)
        self.drivers.title.setText("Driver Configuration")
        self.compatibility = QLabel(
            "Legacy mixed models · remove individual assignments "
            "or choose one replacement for all."
        )
        self.compatibility.setWordWrap(True)
        self.compatibility.setObjectName("engineeringWarning")
        self.caption = QLabel()
        self.caption.setFont(title_font())
        self.caption.setObjectName("driverSection")
        self.cabinet_section = QWidget()
        cabinet = QVBoxLayout(self.cabinet_section)
        cabinet.setContentsMargins(0, 0, 0, 0)
        cabinet.setSpacing(form.spacing())
        cabinet.addWidget(self.caption)
        self.context_layout = QVBoxLayout()
        cabinet.addLayout(self.context_layout)
        self.kind_row = QWidget()
        self.kind_row.setLayout(choice_row("Enclosure type", self.principle))
        cabinet.addWidget(self.kind_row)
        self.inputs = CabinetInputs(self.edits)
        self.edits.fit_geometry = self._fit_alignment
        self.inputs.summary.setWordWrap(True)
        self.inputs.preview.connect(self._preview)
        self.inputs.shell_preview.connect(self._shell)
        self.inputs.history_changed.connect(self.history_changed.emit)
        cabinet.addWidget(self.inputs)
        self.closed = ClosedTuning(self.edits)
        self.closed.preview.connect(self._preview)
        self.closed.field.history_changed.connect(self.history_changed.emit)
        cabinet.addWidget(self.closed)
        self.name_label = QLabel("Simulation name")
        self.simulation_name = QLineEdit()
        self.simulation_name.setAccessibleName("Simulation name")
        self.simulation_name.setMaxLength(160)
        self.name_label.setBuddy(self.simulation_name)
        self.simulation_name.editingFinished.connect(self._finish_name)
        form.addWidget(self.name_label)
        form.addWidget(self.simulation_name)
        form.addWidget(self.card)
        self.configuration_title = QLabel("Driver Configuration")
        self.configuration_title.setObjectName("driverSection")
        self.configuration_title.setFont(title_font())
        form.addWidget(self.configuration_title)
        form.addWidget(self.compatibility)
        form.addWidget(self.drivers)
        self.batch = QWidget()
        grid = QGridLayout(self.batch)
        grid.setContentsMargins(0, 0, 0, 0)
        self.quantity = Quantity()
        self.quantity.valueChanged.connect(self._quantity)
        grid.addWidget(QLabel("Quantity"), 0, 0)
        grid.setColumnStretch(0, 1)
        grid.addWidget(self.quantity.control("Driver quantity"), 0, 1)
        form.addWidget(self.batch)
        self.connection = _menu("Connection")
        self.choices: tuple[Topology, ...] = ()
        self.connection.setPlaceholderText("Select…")
        self.connection.currentIndexChanged.connect(self._connection)
        self.wiring = QWidget()
        self.wiring.setLayout(choice_row("Wiring", self.connection))
        form.addWidget(self.wiring)
        self.load_row = QWidget()
        load = QHBoxLayout(self.load_row)
        load.setContentsMargins(0, 0, 0, 0)
        load.addWidget(QLabel("Nominal impedance"))
        self.nominal = QLabel()
        self.nominal.setAccessibleName("Resulting nominal impedance")
        self.nominal.setAlignment(Qt.AlignmentFlag.AlignRight)
        load.addWidget(self.nominal, 1)
        form.addWidget(self.load_row)
        form.addWidget(self.cabinet_section)
        self.radiator_quantity = Quantity()
        self.radiator_quantity.valueChanged.connect(self._radiator_count)
        self.radiator_batch = QWidget()
        grid = QGridLayout(self.radiator_batch)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.addWidget(QLabel("Quantity"), 0, 0)
        grid.setColumnStretch(0, 1)
        grid.addWidget(
            self.radiator_quantity.control("Passive radiator quantity"), 0, 1
        )
        for section in (self.drivers, self.radiators):
            section.requested.connect(self._request)
        self.tuning = TuningInputs(self.edits)
        self.tuning.preview.connect(self._preview)
        self.tuning.history_changed.connect(self.history_changed.emit)
        self.tuning.outer.insertWidget(1, self.radiators)
        self.tuning.outer.insertWidget(2, self.radiator_batch)
        self.tuning.title.setObjectName("driverSection")
        form.addWidget(self.tuning)
        form.addWidget(self.tuning.result)
        form.addWidget(self.tuning.readout)
        self.signal = SignalInput(self.edits)
        self.signal.field.history_changed.connect(self.history_changed.emit)
        for signal_field in (
            self.signal.resistance,
            self.signal.capacitance,
            self.signal.esr,
        ):
            signal_field.history_changed.connect(self.history_changed.emit)
        self.signal.preview.connect(lambda: self._preview(self.designs.chamber))
        form.addWidget(self.signal)
        layout.addWidget(self.details)
        layout.addStretch()
        return editor

    def _canvas(self) -> QWidget:
        canvas = QWidget()
        canvas.setObjectName("designCanvas")
        canvas.setMinimumWidth(236)
        layout = QVBoxLayout(canvas)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.empty = QWidget()
        center = QVBoxLayout(self.empty)
        center.setSpacing(12)
        center.addStretch()
        self.intro = QLabel()
        self.intro.setFont(title_font(brand=True))
        self.create_button = QPushButton()
        self.create_button.clicked.connect(self._start)
        for widget in (self.intro, self.create_button):
            center.addWidget(widget, 0, Qt.AlignmentFlag.AlignHCenter)
        center.addStretch()
        self.view = CabinetView()
        for drawing in self.view.strip.drawings:
            drawing.dimension.connect(self._dimension)
        layout.addWidget(self.view, 1)
        self.manual_view = CabinetProposals()
        self.manual_view.requested.connect(self._use_proposal)
        layout.addWidget(self.manual_view, 1)
        self.manual_view.hide()
        layout.addWidget(self.resonances.drawing, 1)
        self.resonances.drawing.hide()
        return canvas

    def apply_theme(self, theme: Theme) -> None:
        self.tabs.setStyleSheet(
            tab_style(theme) + f"QTabBar::tab:disabled {{color:{theme.disabled};}}"
        )
        self.theme = theme
        self.setStyleSheet(
            driver_style(theme) + f"QWidget#designCanvas {{background:{theme.canvas};}}"
            f"QWidget#cabinetBar,QFrame#instanceRow {{background:{theme.header};}}"
            f"QLabel#engineeringWarning {{color:{theme.open_pin};}}"
            f"QLabel#cabinetError {{color:{theme.accent};}}"
        )
        self.resonances.apply_theme(theme)
        self.components.tree.apply_theme(theme)
        self.components.tools.apply_theme(theme)
        self.components.add.setIcon(symbol("new", theme))
        self.components.remove.setIcon(symbol("delete", theme))
        self.view.apply_theme(theme)
        self.manual_view.apply_theme(theme)
        for key, button in self.cabinet_buttons.items():
            button.setIcon(symbol(key, theme))
        self.card.apply_theme(theme)
        self.browser.apply_theme(theme)
        for plots in self.pages:
            plots.apply_theme(theme)
        for remove in self.remove_buttons.values():
            remove.setIcon(symbol("delete", theme))
        for button in self.parameter_buttons.values():
            button.setIcon(symbol("rename", theme))
        self.create_button.setIcon(symbol("new", theme))
        for section in (self.drivers, self.radiators):
            for key, control in section.tools.items():
                control.setIcon(symbol(key, theme))
        self.nominal.setStyleSheet(f"color:{theme.symbol_accent};")

    def _add_design(self) -> None:
        self.pick_driver()

    def pick_driver(self, *, change: bool = False, edit: bool = False) -> None:
        self.finish()
        c = self.designs.chamber
        if (change or edit) and (not c or not c.drivers):
            return
        d = (
            self.session.project.get_driver(c.drivers[0].driver_id)
            if edit and c
            else None
        )
        picker = SimulationPicker(
            self, self.session, self.theme, self.library_path, change=change, edit=d
        )
        picker.exec()
        if picker.saved:
            self.library_saved.emit()
        picker.deleteLater()

    def create_cabinet(self) -> None:
        self.finish()
        project = self.session.project
        try:
            target = studies.cabinet(project)
            self.designer_id = target.enclosures.selected
            self.session.adopt_study(project, target, "Create Cabinet")
            if self.session.project is not project:
                self.tabs.setCurrentIndex(1)
        except ValueError as exc:
            QMessageBox.warning(self, "Create Cabinet", str(exc))

    def _visibility(self) -> None:
        designs = self.session.project.enclosures
        updated = designs
        for uid, (v, _) in self.browser.systems.items():
            state = designs.state(v)
            visible = uid in self.browser.visible
            if state.visible != visible:
                updated = updated.present(v.id, replace(state, visible=visible))
        if updated != designs:
            self.session.edit_enclosure(updated, "Show Simulation Curves")
        else:
            self._compare()

    def choose_color(self, uid: UUID, color: str) -> None:
        designs = self.session.project.enclosures
        v = next((v for v in designs.variants if v.id == uid), None)
        if v and v.acoustic:
            self.session.edit_enclosure(
                designs.present(v.id, replace(designs.state(v), color=color)),
                "Change Curve Color",
            )

    def _select_design(self, index: int) -> None:
        if self.sender() is self.design_box and self.tabs.currentIndex() == 1:
            uid = self.design_box.currentData()
            if isinstance(uid, UUID):
                self.finish()
                match = next(
                    (i for i, row in enumerate(self.rows) if row.variant == uid), None
                )
                if match is None:
                    return
                index = match
            else:
                return
        if index < 0 or index >= len(self.rows):
            return
        row = self.rows[index]
        self.finish()
        if row.driver not in self.selection.groups:
            return
        if row.variant:
            if not any(v.id == row.variant for v in self.selection.groups[row.driver]):
                return
            self.selection.last[row.driver] = row.variant
        self.select_driver(row.driver)

    def _move_design(self, uid: UUID, offset: int) -> None:
        self.finish()
        designs = self.session.project.enclosures
        items = list(designs.variants)
        for i, v in enumerate(items):
            if uid == v.id or any(uid == c.id for c in v.chambers):
                indices = [n for n, item in enumerate(items) if item.acoustic]
                if i not in indices:
                    return
                slot = indices.index(i) + offset
                if 0 <= slot < len(indices):
                    j = indices[slot]
                    # Legacy ranks and the initial drive depend on file order.
                    for n in (i, j):
                        item = items[n]
                        if item.simulation is None:
                            items[n] = replace(item, simulation=designs.state(item))
                    items[i], items[j] = items[j], items[i]
                    self.session.edit_enclosure(
                        replace(
                            designs,
                            variants=tuple(items),
                            simulation_voltage=designs.drive,
                        ),
                        "Move Enclosure Design",
                    )
                return

    def _choose_system(self, uid: UUID) -> None:
        if uid in self.browser.systems:
            v, c = self.browser.systems[uid]
            self.finish()
            self.selection.driver = next(
                row.driver for row in self.rows if row.variant == v.id
            )
            self.selection.last[self.selection.driver] = v.id
            self.session.select_enclosure(v.id, room=uid)
            # A visible Simulation already refreshed through the session listener.
            if self.last_display is not self.session.project:
                self.refresh()
        else:
            for i, row in enumerate(self.rows):
                if uid == (row.variant or row.driver):
                    self._select_design(i)
                    break

    def _compare(self) -> None:
        if self.tabs.currentIndex() != 0:
            return
        traces = self.browser.traces(
            self.session.project,
            self.live,
            self.signal.voltage,
            True,
        )
        self.graphs.compare(traces)
        self.graphs.result = self.live

    def _populate_designs(self, selected: UUID | None) -> None:
        project = self.session.project
        self.rows = self.selection.rows(project)
        browser = self.browser
        c = project.enclosures.chamber if selected else None
        if self.tabs.currentIndex() == 0:
            ids = {v.id for v in project.enclosures.variants if v.acoustic}
            self.rows = [row for row in self.rows if row.variant in ids]
            browser.bind(project, self.rows, c.id if c else None)
        browser.tree.setVisible(bool(self.rows))
        browser.enable_actions(selected is not None)
        browser.to_library.setEnabled(self.selection.driver is not None)
        cabinet = self.tabs.currentIndex() == 1
        self.design_box.setVisible(cabinet)
        with QSignalBlocker(self.design_box):
            self.design_box.clear()
            items = (
                [
                    (v.id, v.name)
                    for v in project.enclosures.variants
                    if v.simulation is None
                ]
                if cabinet
                else [(r.variant or r.driver, r.short) for r in self.rows]
            )
            for i, (key, name) in enumerate(items):
                self.design_box.addItem(name, key)
                self.design_box.setItemData(i, name, Qt.ItemDataRole.ToolTipRole)
            self.design_box.setCurrentIndex(
                next(
                    (
                        i
                        for i, (key, _) in enumerate(items)
                        if key == (selected or self.selection.driver)
                    ),
                    -1,
                )
            )
            self.design_box.setToolTip(self.design_box.currentText())

    def select_driver(self, uid: UUID | None) -> None:
        """A driver without variants changes only the view."""
        self.finish()
        self.selection.driver = uid
        selected = self.selection.preferred(uid)
        if selected and selected.id != self.session.project.enclosures.selected:
            self.session.select_enclosure(selected.id)
        else:
            self.refresh()
        self.selection_changed.emit()

    def _select_volume(self) -> None:
        uid = self.legacy.currentData()
        if isinstance(uid, UUID):
            self.session.select_enclosure(uid, chamber=True)

    def _dimension(self, key: str, internal: bool) -> None:
        self.components.select(None)
        self.inputs.expand.setChecked(True)
        self.inputs.mode.setCurrentIndex(int(internal))
        field = self.inputs.inputs[key]
        self.viewport_scroll.ensureWidgetVisible(field)
        field.setFocus()
        field.selectAll()

    def _edit(self, label: str, change: Callable[[], Enclosures]) -> None:
        try:
            self.edits.edit_enclosure(change(), label)
        except ValueError as exc:
            QMessageBox.warning(self, label, str(exc))
            self.refresh()

    def _new_cabinet(self) -> None:
        def make() -> Enclosures:
            designs = new_design(self.session.project.enclosures, self.selection.driver)
            v = designs.variant
            assert v
            return designs._update(replace(v, cabinet_copy=True))

        self._edit("Create Cabinet", make)

    def _start(self) -> None:
        if self.tabs.currentIndex() == 0:
            self.pick_driver()
            return
        if self.designs.variant in self.selection.variants and not self.designs.chamber:
            self._edit("Initialize Enclosure", self.designs.add_chamber)
        else:
            self._new_cabinet()

    def _finish_name(self) -> None:
        if self.simulation_name.isModified() and self.tabs.currentIndex() == 0:
            self.simulation_name.setModified(False)
            self._rename(self.simulation_name.text())

    def _rename(self, text: str) -> None:
        designs = self.designs
        selected = designs.variant
        if selected:
            name = text.strip() or f"Variant {designs.variants.index(selected) + 1}"
            self._edit("Rename Enclosure Design", lambda: designs.rename_variant(name))
            if self.designs.variant:
                self.simulation_name.setText(
                    studies.custom_name(self.designs.variant.name)
                )

    def _command(self, action: str) -> None:
        self.finish()
        designs = self.session.project.enclosures
        selected = designs.variant
        label = f"{action.title()} Enclosure Design"
        uid = self.selection.driver
        if action == "new":
            if uid and self.tabs.currentIndex() == 0:
                self._edit(label, lambda: studies.start(designs, uid))
            else:
                self._edit(label, lambda: new_design(designs, uid))
        elif selected not in self.selection.variants:
            return
        elif action == "duplicate":
            self._edit(label, lambda: designs.add_variant(duplicate=True))
        elif selected and action == "rename":
            text, ok = QInputDialog.getText(
                self,
                label,
                "Design name (leave blank for automatic)",
                text=studies.custom_name(selected.name),
            )
            if ok and designs is self.designs:
                self._rename(text)
        elif selected and action == "delete":
            dialog = QMessageBox(self)
            dialog.setWindowTitle(label)
            dialog.setTextFormat(Qt.TextFormat.PlainText)
            dialog.setText(
                f"Remove enclosure design “{self.design_box.currentText()}”?"
            )
            dialog.setInformativeText(
                (
                    f"All {len(selected.chambers)} volumes will be removed. "
                    if len(selected.chambers) > 1
                    else ""
                )
                + "Project drivers and crossover assignments will be kept."
            )
            button = QMessageBox.StandardButton
            dialog.setStandardButtons(button.Yes | button.Cancel)
            dialog.setDefaultButton(button.Cancel)
            accepted = dialog.exec() == button.Yes
            dialog.deleteLater()
            if accepted and designs is self.designs:

                def delete() -> Enclosures:
                    remaining = designs.delete_variant()
                    next_id = next(
                        (v.id for v in self.selection.variants if v != selected), None
                    )
                    return (
                        replace(remaining, selected=next_id) if next_id else remaining
                    )

                self._edit(label, delete)

    def _confirm_principle(self, index: int) -> None:
        c = self.designs.chamber
        if c and c.initial:
            self._configure(index)

    def _configure(self, index: int) -> None:
        designs = self.designs
        v = designs.variant
        if self.tabs.currentIndex() == 0 and v and v.acoustic and not v.simulation:
            designs = designs.present(v.id, designs.state(v))
        self._edit(
            "Change Enclosure Principle",
            lambda: designs.configure(tuple(PRINCIPLES)[index]),
        )

    def _quantity(self, count: int) -> None:
        self._edit("Change Driver Quantity", lambda: self.designs.quantity(count))

    def _connection(self, index: int) -> None:
        if index >= 0:
            self._edit(
                "Change Driver Connection",
                lambda: self.designs.connect(self.choices[index]),
            )

    def _connections(self, chamber: Chamber, nominal: float | None) -> None:
        self.choices = connections(len(chamber.drivers))
        self.connection.clear()
        selected = -1
        for index, topology in enumerate(self.choices):
            if isinstance(topology, Balanced):
                name = f"{topology.series}S × {topology.parallel}P"
                description = (
                    f"{topology.parallel} parallel branches with "
                    f"{topology.series} drivers in series per branch."
                )
            else:
                name = topology.value.title()
                description = f"All drivers connected in {topology.value}."
            rating = replace(chamber, connection=topology).nominal(nominal)
            if rating is not None:
                value = number(rating, 2)
                name += f" — {value} Ω"
                description += " Nominal impedance only."
            else:
                description += " Nominal impedance unavailable."
            self.connection.addItem(name)
            self.connection.setItemData(index, description, Qt.ItemDataRole.ToolTipRole)
            if topology == chamber.connection:
                selected = index
        self.connection.setCurrentIndex(selected)
        self.connection.setToolTip(
            self.connection.currentData(Qt.ItemDataRole.ToolTipRole)
            or "Choose a balanced driver connection."
        )

    def _request(self, action: str, role: Role) -> None:
        self.request_component(action, role, False)

    def request_component(self, action: str, role: Role, back: bool) -> None:
        before = self.session.project
        if self.designs.variant not in self.selection.variants:
            return
        if action == "library":
            self.library_requested.emit(role, back)
            return
        if action == "new":
            picker = ProjectPicker(self, before, role)
            ok = picker.exec()
            uid = picker.selected
            picker.deleteLater()
            if ok and uid and self.session.project is before:
                self.assign_existing(uid, role, back=back)
        else:
            dialog = QuickEntry(self, role, self.theme)
            ok = dialog.exec()
            definition = dialog.definition
            dialog.deleteLater()
            if ok and self.session.project is before:
                self.create_copy(definition, role, "Quick Entry", back=back)

    def _confirm(self, role: Role, name: str, uid: UUID | None = None) -> bool:
        before = self.session.project
        c = self.designs.chamber
        if not c or self.designs.variant not in self.selection.variants:
            return False
        passive = role == Role.RADIATOR
        group = c.radiators if passive else c.drivers
        if not (passive and c.legacy_radiators) and not any(
            i.driver_id != uid for i in group
        ):
            return True
        dialog = QMessageBox(self.window())
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setWindowTitle(
            "Replace Passive Radiator" if passive else "Replace Driver"
        )
        kind = "passive" if passive else "active"
        dialog.setText(f"Replace all {len(group)} {kind} instances with “{name}”?")
        dialog.setInformativeText(
            (
                "The target is cleared and added mass resets to 0 g each. "
                if passive
                else ""
            )
            + "Quantity is retained. Displacement overrides for replaced models "
            "are cleared. Project drivers are kept."
        )
        b = QMessageBox.StandardButton
        dialog.setStandardButtons(b.Yes | b.Cancel)
        dialog.setDefaultButton(b.Cancel)
        accepted = dialog.exec() == b.Yes
        dialog.deleteLater()
        return accepted and self.session.project is before

    def assign_existing(self, uid: UUID, role: Role, *, back: bool = False) -> bool:
        if self.components.tools.choosing:
            return self.components.tools.driver(uid, role, back)
        try:
            if back:
                self.session.edit_enclosure(
                    self.designs.sealed_back(uid).keep_dimensions(),
                    "Add Sealed-back Driver",
                )
                return True
            if self._confirm(role, self.session.project.get_driver(uid).name, uid):
                self.session.assign_to_chamber(
                    uid,
                    role=role,
                    replace_model=True,
                    keep_dimensions=self.tabs.currentIndex() == 1,
                )
                return True
        except ValueError as exc:
            QMessageBox.warning(self.window(), "Assign Driver", str(exc))
        return False

    def create_copy(
        self,
        definition: DriverDefinition,
        role: Role,
        label: str,
        *,
        from_library: bool = False,
        back: bool = False,
    ) -> bool:
        name = (
            " ".join(filter(None, (definition.manufacturer, definition.model)))
            or "New driver"
        )
        if self.components.tools.choosing:
            return self.components.tools.copy(definition, role, back, from_library)
        if not back and not self._confirm(role, name):
            return False
        try:
            if from_library:
                self.session.add_from_library(
                    definition,
                    to_chamber=True,
                    role=role,
                    replace_model=True,
                    keep_dimensions=self.tabs.currentIndex() == 1,
                    independent=back,
                )
            else:
                self.session.create_driver_copy(
                    definition,
                    label,
                    role=role,
                    replace_model=True,
                    keep_dimensions=self.tabs.currentIndex() == 1,
                    independent=back,
                )
            return True
        except ValueError as exc:
            QMessageBox.warning(self.window(), label, str(exc))
            return False

    def _select_instance(self, uid: UUID) -> None:
        field = self.inputs.inputs.get(uid)
        if field:
            self.inputs.expand.setChecked(True)
            self.inputs.displacement.setChecked(True)
            field.setFocus()
            field.selectAll()
            self.viewport_scroll.ensureWidgetVisible(field)

    def _remove(self, uid: UUID) -> None:
        c = self.designs.chamber
        if c and not c.legacy_radiators and c.radiators and c.radiators[0].id == uid:
            self._edit("Unassign Radiators", self.designs.clear_radiators)
        elif c and not c.mixed and len(c.drivers) > 1 and c.drivers[0].id == uid:
            designs = self.designs
            self._edit("Unassign Drivers", designs.clear_drivers)
        else:
            self._edit("Unassign Driver", lambda: self.designs.unassign(uid))

    def _fit_alignment(self, designs: Enclosures) -> Enclosures | None:
        """Apply an explicit alignment once to the chosen physical partition."""
        c = designs.chamber
        v = designs.variant
        if not v or not c or c.id not in structure(v).cells:
            return designs
        project = replace(self.edits.project, enclosures=designs)
        suggestion = aligned(c, project)
        volume = suggestion.chamber.volume
        try:
            if suggestion.error or not volume or not volume.manual_m3:
                raise ValueError(suggestion.error or "No alignment volume available.")
            proposed = designs._edit(suggestion.chamber.manual())
            return fit_room(
                replace(project, enclosures=proposed),
                volume.manual_m3,
                self.inputs.wall.currentData(),
            )
        except ValueError as exc:
            self.refresh()
            self.inputs._message(str(exc))
            return None

    def _shell(self, v: Variant) -> None:
        if v.shell and self.tabs.currentIndex() == 1:
            self.components.bind(v, v.shell)
            if v.constructed:
                self.view.show_geometry(v.shell, v.shell.geometry())
                self.view.names[-2].setText("Tuning")
                self.view.names[-1].setText("Chamber net")
                self.view.warning.hide()
                self.partition_balance(v)
            else:
                self.view.show_shared(
                    v.shell,
                    allocation(self.edits.project, v, self.components.scene.parts),
                )
            self.view.metrics.show()

    def partition_balance(self, v: Variant, draft: Chamber | None = None) -> None:
        """Show the whole physical ledger or only the selected acoustic space."""
        project = self.edits.project
        scene = self.components.scene
        c = draft or v.chamber
        if not c:
            return
        wood = Decimal()
        omissions = ""
        if v.shell and v.constructed:
            if v != project.enclosures.variant:
                v = sync(project, v)
                current = project.enclosures.variant
                if (
                    v.shell
                    and current
                    and (
                        scene.pending
                        or scene.internals != current.internals
                        or scene.walls != current.partitions
                    )
                ):
                    scene.preview_geometry(v.shell, components(project, v, v.shell))
            layout = structure(v)
            assert v.shell
            if v.braces:
                scene.assembly = inspect_braces(
                    v, v.shell, scene.preview_parts or scene.parts
                )
            interior = v.shell.geometry().gross
            wood = sum((b.gross for b in layout.boards.values()), Decimal())
            wood += sum((layout.material(uid) for uid in layout.envelopes), Decimal())
            accounts = ledger(project, v)
        elif not v.shell and c.volume_mode == VolumeMode.DIMENSIONS:
            result = balance(c, project)
            omissions = result.omission_note
            interior = result.geometry.gross
            if interior is None:
                return
            drivers = result.drivers or Decimal()
            passive = result.radiators or Decimal()
            extras = result.additional or Decimal()
            duct = result.port.displacement_m3 if result.port else None
            accounts = {
                c.id: Account(
                    interior,
                    drivers + passive + extras,
                    duct or Decimal(),
                    bool(result.omission_note),
                    result.net,
                    drivers,
                    passive,
                    extras,
                )
            }
        else:
            return
        part = next(
            (p for p in scene.preview_parts or scene.parts if p.id == scene.uid), None
        )
        uid = (
            part.chamber
            if part
            else next((b.room for b in v.braces if b.id == scene.uid), scene.room)
        )
        account = accounts.get(uid) if uid else None
        missing = any(a.missing for a in accounts.values())
        gross = sum((a.gross for a in accounts.values()), Decimal())
        displacement = sum((a.fixed + a.ducts for a in accounts.values()), Decimal())
        net = (
            sum((a.net or Decimal() for a in accounts.values()), Decimal())
            if all(a.net is not None for a in accounts.values())
            else None
        )
        rows = (
            ("Interior volume", litres(interior)),
            ("Internal panels", litres(wood)),
            ("Total displacement", litres(displacement)),
            ("Chambers", str(len(accounts))),
            ("Total gross volume", litres(gross)),
            ("Total net volume", litres(net)),
        )
        warning = next((room.issue for room in v.chambers if room.issue), "")
        if account:
            room = c if not v.shell else next(r for r in v.chambers if r.id == uid)
            warning = room.issue
            missing = account.missing
            fb = None
            if not warning:
                if room.principle == Principle.REFLEX:
                    fb = resolve_port(room, project).fb_hz
                elif room.principle == Principle.PASSIVE:
                    fb = radiator_result(room, project).fb_hz
            rows = (
                ("Chamber gross", litres(account.gross)),
                ("Drivers", litres(account.drivers)),
                ("Ports / radiators", litres(account.ducts + account.radiators)),
                (
                    "Displacement",
                    litres(account.fixed + account.ducts),
                ),
                ("Tuning", f"{fb:.2f} Hz" if fb else "—"),
                ("Chamber net", litres(account.net)),
            )
        warning = scene.assembly.error or warning
        if not warning:
            checks = scene.preview_checks or scene.checks
            for item in scene.preview_parts or scene.parts:
                if account and item.chamber != uid:
                    continue
                status = checks.get(item.id)
                if status and status.collisions:
                    warning = f"{item.name} · {status.collisions[0]}"
                    break
        if (account.net if account else net) is None and not warning:
            warning = "Check available air volume, displacements and port dimensions."
        if missing and not omissions:
            omissions = "Only known displacements deducted."
        self.view.warning.setText(warning.strip())
        self.view.warning.setVisible(bool(warning))
        for name, value, (title, display) in zip(
            self.view.names, self.view.values, rows, strict=True
        ):
            name.setText(title)
            value.setText(display)
            value.setToolTip(omissions or title)

    def _preview(self, chamber: Chamber | None) -> None:
        project = self.edits.project
        issue = ""
        if chamber and chamber.automatic:
            alignment = aligned(chamber, project, self.signal.ohms)
            chamber = alignment.chamber
            issue = alignment.error
        if chamber and chamber.principle == Principle.CLOSED:
            alignment = aligned(chamber, project, self.signal.ohms)
            chamber = alignment.chamber
            issue = alignment.error
            self.closed.warn(issue)
        dimensional = (
            balance(chamber, project)
            if chamber and chamber.volume_mode == VolumeMode.DIMENSIONS
            else None
        )
        port = None
        if chamber and chamber.principle == Principle.REFLEX:
            port = dimensional.port if dimensional else resolve_port(chamber, project)
        caption = self.tuning.show_results(chamber, port)
        self.tuning.readout.setVisible(
            bool(chamber and chamber.principle == Principle.REFLEX)
        )
        if caption.startswith("Fb ") and chamber:
            if (
                chamber.principle == Principle.PASSIVE
                or "target_hz" not in self.tuning.inputs
            ):
                self.tuning.result.setText(caption.partition("  ·")[0])
        self.tuning.result.setVisible(bool(self.tuning.result.text()))
        source = chamber or (
            self.designs.chamber if self.tuning.pending is not None else None
        )
        self.inputs.summary.clear()
        self.inputs.summary.hide()
        self.inputs.info.setToolTip("Direct net volume already excludes displacement.")
        net = (
            dimensional.net
            if dimensional
            else effective_volume(chamber, project).net_m3
            if chamber
            else None
        )
        if issue:
            net = None
        if source and self.signal.issue:
            issue = self.signal.issue
        if issue:
            result_view = Response(issue)
        elif (
            chamber
            and self.tabs.currentIndex() == 0
            and chamber.id in self.browser.visible
        ):
            result_view = self.browser.cache.resolved(
                project,
                chamber,
                net,
                self.signal.voltage,
                port,
                self.signal.capacitor,
                self.signal.ohms,
            )
        else:
            result_view = response(
                project,
                chamber,
                net,
                self.signal.voltage,
                port,
                self.signal.capacitor,
                self.signal.ohms,
            )
        if self.tabs.currentIndex() == 0:
            self.live = result_view
            self._compare()
        elif self.tabs.currentIndex() == 1:
            self.graphs.publish(result_view)
        if chamber and chamber.principle == Principle.PASSIVE:
            self.tuning.offer(chamber, result_view)
        if source:
            parts: list[str] = []
            detail = litres(net, full=True)
            if source.volume_mode == VolumeMode.DIMENSIONS:
                result = dimensional or balance(source, project)
                self.inputs.show_port_volume(
                    result.port.displacement_m3 if result.port else None
                )
                note = result.geometry.error or " ".join(result.warnings)
                self.inputs.info.setToolTip(
                    result.omission_note
                    or "Only known displacements are subtracted. "
                    "Unspecified values count as zero."
                )
                self.inputs.summary.setText(note)
                self.inputs.summary.setVisible(bool(note))
                detail += "\n" + note
            if source.principle == Principle.PASSIVE:
                prediction = result_view.prediction
                spectrum = prediction.spectrum if prediction else None
                if spectrum and spectrum.passive:
                    pr = spectrum.passive
                    detail += "\n1 m · 2π · RMS · peak travel per unit"
                    detail += "\nElectrical peaks (Hz) · " + ", ".join(
                        f"{h:.2f}" for h in pr.peaks
                    )
                    detail += "\nActive travel minima (Hz) · " + ", ".join(
                        f"{h:.2f}" for h in pr.dips
                    )
                    detail += f"\nInput minimum at {spectrum.zmin_hz:.2f} Hz"
                    if prediction and prediction.coil:
                        detail += "\n" + prediction.coil.model
                        if prediction.coil.note:
                            detail += "\n" + prediction.coil.note
                self.signal.title.setToolTip(detail)
            else:
                p = result_view.prediction
                info = ["1 m · 2π · 20 µPa RMS"]
                if self.signal.capacitor.enabled:
                    info.append(
                        "GHP" if source.principle == Principle.CLOSED else "BRHP"
                    )
                    detail += "\nAlignment excludes the capacitor. Curves include it."
                if p:
                    if p.fc is not None:
                        parts.append(f"Fc {p.fc:.2f} Hz")
                    if p.qtc is not None and not source.targeting:
                        parts.append(f"Qtc {p.qtc:.3f}")
                    if p.coil:
                        info.append(p.coil.model)
                        if p.coil.note:
                            info.append(p.coil.note)
                    if p.driver.conflicts:
                        info.append(
                            "Check redundant data · "
                            + ", ".join(NAMES[k] for k in p.driver.conflicts)
                        )
                    detail += "\nBasis · " + ", ".join(NAMES[k] for k in p.driver.basis)
                    if p.driver.derived:
                        detail += "\nDerived · " + ", ".join(
                            NAMES[k] for k in p.driver.derived
                        )
                    data = p.spectrum
                    if data:
                        detail += (
                            (
                                "\n"
                                if data.reflex
                                else "\nFc and Qtc use resistive damping. "
                            )
                            + "Cutoffs use the ideal mass-controlled level."
                            f"\n10–1000 Hz · Zmin at {data.zmin_hz:.2f} Hz"
                            f" · Zmax at {data.zmax_hz:.2f} Hz"
                        )
                        if data.reflex:
                            br = data.reflex
                            peak = float(br.speed_peak.max())
                            detail += f"\nPort peak {peak:.2f} m/s"
                            detail += "\nGeometric Fb. Port velocity is peak per port."
                            for label, (freq, z) in zip(
                                ("Lower peak", "Valley", "Upper peak"),
                                br.resonances,
                                strict=False,
                            ):
                                detail += f"\n{label} {freq:.2f} Hz · {z:.2f} Ω"
                            if not br.resonances:
                                detail += "\nNo distinct impedance peak pair in band."
                            for label, frequency in (
                                (
                                    "Excursion dip",
                                    br.excursion_dip_hz
                                    if data.excursion_peak is not None
                                    else None,
                                ),
                                ("Port SPL peak", br.port_peak_hz),
                                ("Port speed peak", br.speed_peak_hz),
                            ):
                                if frequency:
                                    detail += f"\n{label} {frequency:.2f} Hz"
                            if data.excursion_peak is not None:
                                travel = data.excursion_peak.max() * 1000
                                detail += f"\nPeak per driver {travel:.2f} mm"
                            losses = " · ".join(
                                f"{key} {q:g}"
                                for key, q in (
                                    ("Ql", br.vent.ql),
                                    ("Qa", br.vent.qa),
                                    ("Qp", br.vent.qp),
                                )
                                if q
                            )
                            info.append(
                                "Assumed " + losses if losses else "Ideal box and ports"
                            )
                self.signal.title.setToolTip(" · ".join(info) + "\n" + detail.strip())
            self.closed.resonance.setText("  ·  ".join(parts))
            self.closed.resonance.setVisible(bool(parts))
        else:
            self.closed.resonance.hide()
            self.signal.title.setToolTip("")
        prediction = result_view.prediction
        conflicts = prediction.driver.conflicts if prediction else ()
        for key, (title_label, data_label) in self.card.rows.items():
            hint = (
                "Check redundant data · "
                + NAMES.get(key, key)
                + " disagrees with the selected T/S basis."
                if key in conflicts
                else ""
            )
            title_label.setToolTip(hint)
            data_label.setToolTip(hint)
        if self.tabs.currentIndex() != 1:
            return
        v = project.enclosures.variant
        if v and chamber and not v.shell:
            self.components.bind(v, chamber.cabinet)
        if not self.manual_view.isHidden():
            self.manual_view.show_options(None if issue else chamber, project)
            return
        if chamber:
            result = balance(chamber, self.session.project)
            self.inputs.show_port_volume(
                result.port.displacement_m3 if result.port else None
            )
            if v and v.shell:
                self._shell(v)
                self.view.values[-1].setText(litres(net))
                self.view.values[-1].setToolTip(chamber.name)
                self.view.warning.hide()
            else:
                self.view.show_balance(chamber.cabinet, result)
                for n, label in (
                    (0, "Gross volume"),
                    (1, "Drivers"),
                    (3, "Additional"),
                    (5, "Net volume"),
                ):
                    self.view.names[n].setText(label)
        else:
            self.inputs.show_port_volume(None)
            self.view.drawing.geometry_data = Geometry(error="Check the current entry.")
            self.view.strip.arrange(self.view.views.currentIndex())
            self.view.metrics.hide()
        self.view.metrics.setVisible(bool(chamber))
        self.view.values[4].setText(
            caption.split("  ·")[0].removeprefix("Fb ")
            if caption.startswith("Fb ")
            else "—"
        )

        if chamber and v and self.tabs.currentIndex() == 1:
            self.partition_balance(v, chamber)

    def _use_proposal(self, index: int) -> None:
        options = self.manual_view.art.options
        if not self.manual_view.isVisible() or index >= len(options):
            return
        selected = options[index]
        self.finish()
        self._edit(
            "Use " + selected.name + " cabinet",
            lambda: adopt(self.edits.project, selected),
        )

    def _radiator_count(self, count: int) -> None:
        designs = self.designs
        c = designs.chamber
        if not c or not c.radiators or c.legacy_radiators:
            return
        group = c.radiators
        uid = group[0].driver_id
        if count < len(group):
            button = QMessageBox.StandardButton
            answer = QMessageBox.question(
                self,
                "Reduce radiator quantity",
                f"Remove the last {len(group) - count} radiator(s) of this model, "
                "including their displacement overrides?",
                button.Yes | button.Cancel,
                button.Cancel,
            )
            if designs is not self.designs:
                return
            if answer != button.Yes:
                field = self.radiator_quantity
                with QSignalBlocker(field):
                    field.setValue(len(group))
                return
        self._edit(
            "Change Radiator Quantity", lambda: designs.radiator_quantity(uid, count)
        )

    def _rows(self, c: Chamber | None) -> None:
        project = self.session.project
        key = (
            tuple(
                (
                    i.id,
                    i.role,
                    i.driver_id,
                    i.displacement_m3 if i.role == Role.RADIATOR else None,
                )
                for i in c.instances
            )
            if c
            else (),
            c.principle if c else None,
            c.volume_mode if c else None,
            c.legacy_radiators if c else False,
            c.connection if c else None,
            project.drivers,
            self.tabs.currentIndex() == 1,
        )
        if self._shown == key:
            return
        self._shown = key
        shown_radiators: set[UUID] = set()
        self.remove_buttons.clear()
        self.parameter_buttons.clear()
        for section in (self.drivers.rows, self.radiators.rows):
            while section.count():
                item = section.itemAt(0)
                assert item is not None
                widget = item.widget()
                assert widget is not None
                section.removeWidget(widget)
                widget.hide()
                widget.deleteLater()
        enabled = bool(c and c.principle == Principle.PASSIVE)
        self.radiators.setVisible(enabled)
        self.radiator_batch.setVisible(
            bool(enabled and c and c.radiators and not c.legacy_radiators)
        )
        if enabled and c:
            count = len(c.radiators)
            if count and not c.legacy_radiators:
                with QSignalBlocker(self.radiator_quantity):
                    self.radiator_quantity.setRange(1, 512 - len(c.instances) + count)
                    self.radiator_quantity.setValue(count)
            self.radiators.title.setText(f"Radiators ({count})")
        names = driver_names(project)
        self.drivers.tools["new"].setEnabled(bool(project.electrical_drivers))
        self.radiators.tools["new"].setEnabled(
            enabled and any(d.definition.passive for d in project.drivers)
        )
        self.compatibility.setVisible(bool(c and c.mixed))
        active = bool(
            c
            and c.drivers
            and not c.mixed
            and project.chamber_role(c.drivers[0].driver_id) == Role.DRIVER
        )
        self.batch.setVisible(active)
        self.load_row.setVisible(active)
        grouped = bool(active and c and len(c.drivers) > 1)
        self.wiring.setVisible(grouped)
        if c and active:
            count = len(c.drivers)
            with QSignalBlocker(self.quantity), QSignalBlocker(self.connection):
                self.quantity.setRange(1, 512 - len(c.instances) + count)
                self.quantity.setValue(count)
                driver = project.get_driver(c.drivers[0].driver_id)
                rating = driver.definition.specifications.nominal_ohm
                self._connections(c, rating)
                impedance = c.nominal(rating)
                self.nominal.setText(
                    number(impedance, 2) + " Ω" if impedance is not None else "—"
                )
                self.nominal.setToolTip(
                    ""
                    if impedance is not None
                    else "Enter nominal impedance and select a valid connection."
                )
        first = c.drivers[0] if c and c.drivers else None
        for idx, i in enumerate(c.active_instances if c else (), 1):
            if grouped and i.role == Role.DRIVER and i != first:
                continue
            d = project.get_driver(i.driver_id)
            definition = d.definition
            specs = definition.specifications
            title = (
                " ".join(filter(None, (definition.manufacturer, definition.model)))
                or names[d.driver_id]
            )
            passive = i.role == Role.RADIATOR
            if passive:
                if i.driver_id in shown_radiators:
                    continue
                shown_radiators.add(i.driver_id)
            role = (
                "Passive radiator"
                if passive
                else definition.classification or "Active driver"
            )
            if i.role != project.chamber_role(i.driver_id):
                role = "Role mismatch · Unassign"
            elif passive:
                ts = definition.thiele_small
                details = []
                if specs.diameter_m is not None:
                    details.append(f"Ø {specs.diameter_m * 1000:g} mm")
                displaced = (
                    i.displacement_m3
                    if i.displacement_m3 is not None
                    else specs.displacement_m3
                )
                if displaced is not None:
                    details.append(litres(Decimal(str(displaced)), places=2))
                if ts and ts.fs_hz is not None:
                    details.append(f"Fs {ts.fs_hz:g} Hz")
                if ts and ts.mms_kg is not None:
                    details.append(f"Mms {ts.mms_kg * 1000:g} g")
                if details:
                    role = " · ".join(details)
            elif specs.nominal_ohm is not None:
                role += f" · {number(specs.nominal_ohm, 2)} Ω"
            row = QFrame()
            row.setObjectName("instanceRow")
            layout = QHBoxLayout(row)
            layout.setContentsMargins(4, 4, 4, 4)
            layout.setSpacing(4)
            icon = QToolButton()
            icon.setAutoRaise(True)
            editable = bool(c and c.volume_mode == VolumeMode.DIMENSIONS)
            icon.setEnabled(editable)
            if editable:
                icon.setToolTip("Select this instance’s displacement")
            icon.setAccessibleName(f"Select instance {idx} · {title}")
            icon.clicked.connect(partial(self._select_instance, i.id))
            icon.setIconSize(QSize(36, 36))
            icon.setIcon(
                QIcon(
                    picture(
                        definition.classification,
                        specs.photo,
                        36,
                        self.devicePixelRatioF(),
                    )
                )
            )
            layout.addWidget(icon)
            text = QVBoxLayout()
            text.setSpacing(1)
            for value, font in (
                (title, title_font()),
                (
                    f"{idx} · {role}"
                    if c and (c.legacy_radiators if passive else c.mixed)
                    else role,
                    secondary_font(),
                ),
            ):
                line = InstanceLabel(value)
                line.setFont(font)
                line.setToolTip(
                    f"<p>{escape(names[d.driver_id])} · {escape(value)}</p>"
                )
                if passive and c and c.legacy_radiators:
                    line.setToolTip(
                        line.toolTip()
                        + "\n"
                        + ", ".join(
                            f"#{n} · {r.added_kg * 1000:g} g"
                            if r.added_kg is not None
                            else f"#{n} · missing"
                            for n, r in enumerate(c.instances, 1)
                            if r.role == Role.RADIATOR and r.driver_id == i.driver_id
                        )
                    )
                text.addWidget(line)
            layout.addLayout(text, 1)
            for image, tooltip, buttons, callback in (
                (
                    "rename",
                    "Open project driver parameters",
                    self.parameter_buttons,
                    partial(self.parameters_requested.emit, i.driver_id),
                ),
                (
                    "delete",
                    "Unassign all radiators and keep project driver"
                    if passive and c and not c.legacy_radiators
                    else f"Unassign legacy instance {idx} and keep driver"
                    if passive
                    else "Unassign all active instances and keep driver"
                    if grouped and not passive
                    else "Unassign instance and keep driver",
                    self.remove_buttons,
                    partial(self._remove, i.id),
                ),
            ):
                button = QToolButton()
                button.setIcon(symbol(image, self.theme))
                button.setAccessibleName(tooltip)
                button.setToolTip(tooltip)
                button.clicked.connect(callback)
                buttons[i.id] = button
                layout.addWidget(button)
            (self.radiators if passive else self.drivers).rows.addWidget(row)

    def refresh(self, *, allow_selection: bool = True) -> None:
        project = self.session.project
        current = project.enclosures.variant
        key = f"enclosure/selection/{project.project_id}/"
        if self.designer_history is not self.session.history:
            self.designer_history = self.session.history
            self.browser.clear()
            self.resonances.clear()
            self.components.design_id = None
            self.last_display = self.last_cabinet = None
            ids = {str(v.id): v.id for v in project.enclosures.variants}
            self.last_simulation = ids.get(str(self.settings.value(key + "simulation")))
            self.designer_id = ids.get(str(self.settings.value(key + "cabinet")))
            self.components.collapsed.clear()
            self.components.tree_key = None
        index = self.tabs.currentIndex()
        if current and (
            index == 0
            and not current.acoustic
            or index in (1, 2)
            and current.simulation is not None
        ):
            options = [
                item
                for item in project.enclosures.variants
                if (item.acoustic if index == 0 else item.simulation is None)
            ]
            preferred = self.last_simulation if index == 0 else self.designer_id
            # Opening a project also resets hidden views. Only a visible
            # workspace may navigate away from the persisted selection.
            if options and allow_selection:
                if index == 0:
                    self.designer_id = current.id
                target = next((v for v in options if v.id == preferred), options[0])
                self.session.select_enclosure(target.id)
                return
            current = None
        if current and index == 0 and self.last_simulation != current.id:
            self.last_simulation = current.id
            self.settings.setValue(key + "simulation", str(current.id))
        if current and index in (1, 2) and self.designer_id != current.id:
            self.designer_id = current.id
            self.settings.setValue(key + "cabinet", str(current.id))
            self.components.scene.uid = self.components.scene.room = None
        before = self.last_display
        self.last_display = project if index == 0 else None
        prev = self.last_cabinet
        old = prev.enclosures.variant if prev else None
        self.last_cabinet = project if self.tabs.currentIndex() == 1 else None
        if (
            prev
            and prev.drivers is project.drivers
            and self.last_cabinet
            and current
            and old
            and current.chamber
            and old.id == current.id
            and old.chambers == current.chambers
            and old.independent == current.independent
            and old.mounts != current.mounts
            and replace(current, mounts=old.mounts) == old
            and geometry_check(prev, current.chamber)
            == geometry_check(project, current.chamber)
            and effective_volume(current.chamber, prev)
            == effective_volume(current.chamber, project)
        ):
            if current.shell:
                self._shell(current)
            else:
                self.components.bind(current, current.chamber.cabinet)
            return
        self.selection.refresh(project)
        v = current
        c = v.chamber if v else None
        if v:
            if c and c.drivers:
                self.selection.driver = c.drivers[0].driver_id
            elif v not in self.selection.variants:
                self.selection.driver = next(
                    (key for key, items in self.selection.groups.items() if v in items),
                    None,
                )
            self.selection.last[self.selection.driver] = v.id
        uid = self.selection.driver
        self.name_label.setVisible(index == 0)
        self.simulation_name.setVisible(index == 0)
        if index == 0 and v:
            self.simulation_name.setText(studies.custom_name(v.name))
            self.simulation_name.setPlaceholderText(
                project.get_driver(c.drivers[0].driver_id).name
                if c and c.drivers
                else v.name
            )
            prior = before.enclosures.variant if before else None
            if (
                prior
                and before
                and prior.name != v.name
                and prior.id == v.id
                and before.drivers is project.drivers
                and before.enclosures.rename_variant(v.name) == project.enclosures
            ):
                self._populate_designs(v.id)
                self._compare()
                return
        self.card.setVisible(index == 0)
        if index == 0 and c and c.drivers:
            driver = project.get_driver(c.drivers[0].driver_id)
            if self._displayed is not driver:
                self._displayed = driver
                self.card.bind(driver)
        error = ""
        self.resonances.setVisible(index == 2)
        self.design_box.setVisible(index == 1)
        self.cabinet_bar.setVisible(index == 1)
        for key, button in self.cabinet_buttons.items():
            button.setEnabled(key == "new" or v is not None)
        self.viewport_scroll.setVisible(index != 2)
        self.parameter_title.setVisible(index == 0)
        self.graph_title.setVisible(index == 0)
        self.pinned.setContentsMargins(0, 0 if index == 0 else 6, 0, 0)
        if index == 2:
            for widget in (
                self.empty,
                self.components,
                self.legacy,
                self.view,
                self.manual_view,
            ):
                widget.hide()
            for page in self.pages:
                page.setVisible(page is self.graphs)
            self.resonances.refresh(project)
            return
        self._populate_designs(v.id if v else None)
        legacy = bool(v and len(v.chambers) > 1)
        shared = bool(v and v.shell)
        self.legacy.setAccessibleName(
            "Active acoustic chamber" if shared else "Legacy volume"
        )
        self.legacy.setToolTip(
            "Select the simulation shown in the diagrams."
            if shared
            else "Earlier project · select the volume to edit."
        )
        self.legacy.setVisible(legacy and index == 1 and not shared)
        with QSignalBlocker(self.legacy):
            self.legacy.clear()
            if legacy and v:
                for n, item in enumerate(v.chambers, 1):
                    label = f"Legacy volume {n}/{len(v.chambers)}"
                    if shared:
                        volume_label = litres(effective_volume(item, project).net_m3)
                        kind = PRINCIPLES[item.principle]
                        label = f"{item.name} · {kind} · {volume_label}"
                    elif item.name != f"Chamber {n}":
                        label += f" · {item.name}"
                    self.legacy.addItem(label, item.id)
                    if item.id == v.selected:
                        self.legacy.setCurrentIndex(n - 1)
        self.details.setVisible(bool(c))
        self.empty.setVisible(not c)
        self.intro.setText(
            "Select a driver to begin"
            if index == 0
            else ("Empty legacy variant" if v else "No cabinet yet")
        )
        self.create_button.setVisible(not error)
        compact = bool(
            c
            and c.drivers
            and not c.mixed
            and not legacy
            and uid
            and project.chamber_role(c.drivers[0].driver_id) == Role.DRIVER
        )
        self.drivers.setVisible(not compact)
        self.configuration_title.setVisible(compact)
        self.create_button.setText(
            "New Simulation"
            if index == 0
            else "Initialize Enclosure"
            if v
            else "Create empty design"
        )
        for plots in self.pages:
            plots.setVisible(bool(c and plots is self.graphs))
        if c:
            self.graphs.set_principle(c.principle)
        self.view.setVisible(
            bool(
                c and index == 1 and (shared or c.volume_mode == VolumeMode.DIMENSIONS)
            )
        )
        self.manual_view.setVisible(
            bool(c and index == 1 and not shared and c.volume_mode == VolumeMode.NET)
        )
        self.cabinet_section.show()
        self.kind_row.show()

        self.caption.show()
        self.caption.setText(
            ("Acoustic chamber" if shared else "Cabinet") if index == 1 else "Enclosure"
        )
        self.marker.bind(advice(c, self.edits.project))
        if c is None:
            self._shown = None
            self.components.hide()
            self.signal.bind(None)
            self.live = Response("Select a driver")
            self.graphs.publish(self.live)
            return
        with QSignalBlocker(self.principle):
            self.principle.setCurrentIndex(
                tuple(PRINCIPLES).index(c.principle) if c else 0
            )
        self._rows(c)
        physical = bool(
            v
            and v.constructed
            or c
            and c.volume_mode == VolumeMode.DIMENSIONS
            and c.cabinet.geometry().clear
        )
        self.principle.setEnabled(not physical)
        self.radiator_batch.setEnabled(not physical)
        self.closed.bind(c)
        if index != 1:
            self.tuning.duct = None
        self.tuning.refresh(c)
        self.tuning.setVisible(bool(c and c.principle != Principle.CLOSED))
        self.inputs.presentation(index != 1)
        self.signal.setVisible(bool(c))
        self.signal.bind(self.designs.variant, simulation=index == 0)
        self.components.setVisible(index == 1 and bool(c))
        if index != 1:
            self.tuning.inspector(False, True, True)
        if index != 1 or not c:
            self.components.structures.hide()
            self.components.structures.room.hide()
            self.components.structures.inner.hide()
            self.components.details.hide()
            self.components.brace_form.hide()
        self.inputs.expand.setText(
            "Construction" if index == 1 else "Cabinet dimensions"
        )
        self.inputs.refresh(c)
        if index == 1:
            for widget in (
                self.configuration_title,
                self.closed,
                self.drivers,
                self.batch,
                self.wiring,
                self.load_row,
                self.signal,
            ):
                widget.hide()
            if v and c:
                self.components.tools.context(
                    v, self.components.scene.part(self.components.scene.uid)
                )
        if not c:
            self.tuning.result.hide()
            self.tuning.readout.hide()
