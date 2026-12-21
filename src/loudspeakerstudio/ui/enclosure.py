"""Native enclosure selection, assignment and design overview."""

from collections.abc import Callable
from dataclasses import replace
from decimal import Decimal
from functools import partial
from html import escape
from uuid import UUID

from PySide6.QtCore import QSettings, QSignalBlocker, QSize, Qt, Signal
from PySide6.QtGui import QAction, QIcon, QResizeEvent, QWheelEvent
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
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

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import DriverDefinition
from loudspeakerstudio.models.cabinet import Geometry
from loudspeakerstudio.models.enclosure import (
    Balanced,
    Chamber,
    Enclosures,
    Principle,
    Role,
    Topology,
    VolumeMode,
    connections,
)
from loudspeakerstudio.models.volume import balance, effective_volume

from .appearance import (
    DARK,
    ICON_SIZE,
    Theme,
    header_height,
    secondary_font,
    symbol,
    title_font,
)
from .cabinet_drawing import CabinetView
from .cabinet_inputs import CabinetInputs, section_toggle
from .driver_assignment import Choice, driver_names
from .driver_images import picture
from .driver_measurements import tab_style
from .drivers import driver_style
from .enclosure_form import ParameterForm, choice_row, litres, numeric_row
from .enclosure_layout import EnclosureLayout, SimulationPlots
from .quick_entry import ProjectPicker, QuickEntry
from .tuning import TuningInputs

PRINCIPLES = {
    Principle.CLOSED: "Closed Box",
    Principle.REFLEX: "Bass Reflex",
    Principle.PASSIVE: "Passive Radiator",
}


def _menu(label: str) -> Choice:
    box = Choice(label)
    box.fit_choices = True
    box.setFixedHeight(header_height())
    return box


class Selector(QWidget):
    """Keep the four variant actions pinned beside the selector."""

    command = Signal(str)

    def __init__(self, title: str) -> None:
        super().__init__()
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(2)
        self.box = _menu(title)
        self.grid.addWidget(self.box, 0, 0)
        self.grid.setColumnStretch(0, 1)
        self.buttons: dict[str, QAction] = {}
        self.controls = QWidget()
        bar = QHBoxLayout(self.controls)
        bar.setContentsMargins(0, 0, 0, 0)
        bar.setSpacing(2)
        for key, label in (
            ("new", "Create"),
            ("duplicate", "Duplicate"),
            ("rename", "Rename"),
            ("delete", "Delete"),
        ):
            action = QAction(
                f"{label} {title}" + ("…" if key in ("rename", "delete") else ""), self
            )
            action.triggered.connect(partial(self.command.emit, key))
            self.buttons[key] = action
            button = QToolButton()
            button.setDefaultAction(action)
            button.setAutoRaise(True)
            button.setIconSize(QSize(ICON_SIZE, ICON_SIZE))
            button.setFixedSize(header_height(), header_height())
            button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            button.setToolTip(action.text().rstrip("…"))
            button.setAccessibleName(action.text())
            bar.addWidget(button)
        self.grid.addWidget(self.controls, 0, 1)

    def populate(self, choices: list[tuple[str, UUID]], selected: UUID | None) -> None:
        with QSignalBlocker(self.box):
            self.box.clear()
            for index, (text, uid) in enumerate(choices):
                self.box.addItem(text, uid)
                if selected == uid:
                    self.box.setCurrentIndex(index)
        self.box.setEnabled(bool(choices))
        self.box.setPlaceholderText("None")
        self.box.setToolTip(self.box.currentText())
        for icon, button in self.buttons.items():
            button.setEnabled(bool(choices) or icon == "new")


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

    library_requested = Signal(object)
    parameters_requested = Signal(object)
    history_changed = Signal()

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
        for name in ("Design", "Simulation", "Resonances"):
            self.tabs.addTab(name)
        self.tabs.setTabEnabled(2, False)
        layout.addWidget(self.tabs)
        self.theme = DARK
        self.editor = self._editor()
        self.graphs = SimulationPlots(settings)
        self.centre = self._canvas()
        self.panes = EnclosureLayout(self.editor, self.centre, settings)
        layout.addWidget(self.panes, 1)
        self._shown: object = None
        self.tabs.currentChanged.connect(self._switch)

    def _switch(self, index: int) -> None:
        self.inputs.finish()
        self.tuning.finish()
        self.panes.activate(index)
        self.refresh()
        self.viewport_scroll.verticalScrollBar().setValue(0)
        self.panes.viewport_scroll.verticalScrollBar().setValue(0)

    @property
    def designs(self) -> Enclosures:
        return self.session.project.enclosures

    def _editor(self) -> QWidget:
        editor = QWidget()
        editor.setMinimumWidth(296)
        pinned = QVBoxLayout(editor)
        pinned.setContentsMargins(0, 6, 0, 0)
        pinned.setSpacing(4)
        self.variant = Selector("Variant")
        self.variant.setContentsMargins(8, 0, 8, 0)
        pinned.addWidget(self.variant)
        self.variant.command.connect(self._command)
        self.variant.box.currentIndexChanged.connect(
            lambda: self._select(self.variant.box, False)
        )
        self.legacy = _menu("Legacy volume")
        self.legacy.setToolTip(
            "Earlier project · select the volume to edit. All volumes are preserved."
        )
        self.legacy.currentIndexChanged.connect(lambda: self._select(self.legacy, True))
        pinned.addWidget(self.legacy)
        self.viewport_scroll = QScrollArea()
        self.viewport_scroll.setWidgetResizable(True)
        self.viewport_scroll.setFrameShape(QFrame.Shape.NoFrame)
        pinned.addWidget(self.viewport_scroll, 1)
        body = QWidget()
        self.viewport_scroll.setWidget(body)
        layout = QVBoxLayout(body)
        # Keep the editor edge stable when optional fields bring up a scrollbar.
        bar = self.viewport_scroll.verticalScrollBar()

        def reserve_scrollbar(low: int, high: int) -> None:
            gutter = bar.sizeHint().width() if high == low else 0
            layout.setContentsMargins(10, 4, 10 + gutter, 10)

        bar.rangeChanged.connect(reserve_scrollbar)
        reserve_scrollbar(0, 0)
        layout.setSpacing(5)
        self.details = ParameterForm()
        form = QVBoxLayout(self.details)
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(5)
        self.remove_buttons: dict[UUID, QToolButton] = {}
        self.parameter_buttons: dict[UUID, QToolButton] = {}
        self.drivers = AssignmentSection(Role.DRIVER)
        self.radiators = AssignmentSection(Role.RADIATOR)
        self.principle = _menu("Enclosure type")
        self.principle.addItems(list(PRINCIPLES.values()))
        self.principle.currentIndexChanged.connect(self._configure)
        form.addLayout(choice_row("Enclosure type", self.principle))
        self.compatibility = QLabel(
            "Legacy mixed models · remove individual assignments "
            "or choose one replacement for all."
        )
        self.compatibility.setWordWrap(True)
        self.compatibility.setObjectName("engineeringWarning")
        form.addWidget(self.compatibility)
        form.addWidget(self.drivers)
        self.batch = QWidget()
        grid = QGridLayout(self.batch)
        grid.setContentsMargins(0, 0, 0, 0)
        self.quantity = Quantity()
        self.quantity.setAccessibleName("Driver quantity")
        self.quantity.setKeyboardTracking(False)
        self.quantity.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.quantity.valueChanged.connect(self._quantity)
        numeric_row(grid, 0, "Quantity", self.quantity)
        form.addWidget(self.batch)
        self.connection = _menu("Connection")
        self.choices: tuple[Topology, ...] = ()
        self.connection.setPlaceholderText("Select…")
        self.connection.currentIndexChanged.connect(self._connection)
        self.wiring = QWidget()
        self.wiring.setLayout(choice_row("Connection", self.connection))
        form.addWidget(self.wiring)
        form.addWidget(self.radiators)
        for section in (self.drivers, self.radiators):
            section.requested.connect(self._request)
        self.caption = QLabel()
        self.caption.setFont(title_font())
        self.caption.setObjectName("driverSection")
        form.addWidget(self.caption)
        self.inputs = CabinetInputs(self.session)
        self.inputs.summary.setWordWrap(True)
        self.inputs.preview.connect(self._preview)
        self.inputs.history_changed.connect(self.history_changed.emit)
        form.addWidget(self.inputs)
        self.port_section = section_toggle("Bass Reflex")
        form.addWidget(self.port_section)
        self.port_section.toggled.connect(self._port_visibility)
        self.tuning = TuningInputs(self.session)
        self.tuning.preview.connect(self._preview)
        self.tuning.history_changed.connect(self.history_changed.emit)
        form.addWidget(self.tuning)
        self.shortcut = QWidget()
        brief = QHBoxLayout(self.shortcut)
        brief.setContentsMargins(0, 0, 0, 0)
        self.brief = QLabel()
        self.brief.setWordWrap(True)
        brief.addWidget(self.brief, 1)
        self.adjust = QPushButton("Edit in Simulation →")
        self.adjust.clicked.connect(lambda: self.tabs.setCurrentIndex(1))
        brief.addWidget(self.adjust)
        form.addWidget(self.shortcut)
        layout.addWidget(self.details)
        layout.addStretch()
        return editor

    def _port_visibility(self) -> None:
        if self.tabs.currentIndex() == 0:
            self.tuning.setVisible(
                not self.port_section.isHidden() and self.port_section.isChecked()
            )

    def _canvas(self) -> QWidget:
        canvas = QWidget()
        canvas.setObjectName("designCanvas")
        canvas.setMinimumWidth(280)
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
        layout.addWidget(self.empty)
        layout.addWidget(self.graphs, 1)
        self.view = CabinetView()
        for drawing in self.view.strip.drawings:
            drawing.dimension.connect(self._dimension)
        layout.addWidget(self.view, 1)
        self.manual_view = QWidget()
        column = QVBoxLayout(self.manual_view)
        column.addStretch()
        caption = QLabel("Net volume · Manual")
        caption.setObjectName("driverHint")
        caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        column.addWidget(caption)
        self.net_value = QLabel()
        self.net_value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        font = title_font(brand=True)
        font.setPointSizeF(font.pointSizeF() * 1.5)
        self.net_value.setFont(font)
        column.addWidget(self.net_value)
        column.addStretch()
        layout.addWidget(self.manual_view, 1)
        self.manual_view.hide()
        self.tuning_caption = QLabel()
        self.tuning_caption.setFont(title_font())
        self.tuning_caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.tuning_caption.setWordWrap(True)
        self.tuning_caption.setContentsMargins(5, 6, 5, 6)
        self.tuning_caption.setObjectName("tuningCaption")
        self.tuning_caption.hide()
        layout.addWidget(self.tuning_caption)
        self.tuning.result.setContentsMargins(10, 4, 10, 6)
        layout.addWidget(self.tuning.result)
        layout.addWidget(self.tuning.readout)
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
        self.tuning_caption.setStyleSheet(
            f"color:{theme.symbol_accent}; background:{theme.header};"
        )
        self.view.apply_theme(theme)
        self.graphs.apply_theme(theme)
        for remove in self.remove_buttons.values():
            remove.setIcon(symbol("delete", theme))
        for button in self.parameter_buttons.values():
            button.setIcon(symbol("rename", theme))
        self.variant.controls.setStyleSheet(theme.button_style())
        for icon, action in self.variant.buttons.items():
            action.setIcon(symbol(icon, theme))
        self.create_button.setIcon(symbol("new", theme))
        for section in (self.drivers, self.radiators):
            for key, control in section.tools.items():
                control.setIcon(symbol(key, theme))
        for label in (self.inputs.summary, self.net_value, self.brief):
            label.setStyleSheet(f"color:{theme.symbol_accent};")

    def _select(self, box: Choice, legacy: bool) -> None:
        uid = box.currentData()
        if isinstance(uid, UUID):
            self.session.select_enclosure(uid, chamber=legacy)

    def _dimension(self, key: str, internal: bool) -> None:
        self.inputs.mode.setCurrentIndex(int(internal))
        field = self.inputs.inputs[key]
        self.viewport_scroll.ensureWidgetVisible(field)
        field.setFocus()
        field.selectAll()

    def _edit(self, label: str, change: Callable[[], Enclosures]) -> None:
        try:
            self.session.edit_enclosure(change(), label)
        except ValueError as exc:
            QMessageBox.warning(self, label, str(exc))
            self.refresh()

    def _start(self) -> None:
        if self.designs.variant and not self.designs.chamber:
            self._edit("Initialize Enclosure", self.designs.add_chamber)
        else:
            self._command("new")

    def _command(self, action: str) -> None:
        designs = self.designs
        selected = designs.variant
        label = f"{action.title()} Variant"
        if action in ("new", "duplicate"):
            self._edit(
                label, lambda: designs.add_variant(duplicate=action == "duplicate")
            )
        elif selected and action == "rename":
            text, ok = QInputDialog.getText(self, label, "Name", text=selected.name)
            if ok and designs is self.designs:
                rename = designs.rename_variant
                self._edit(label, lambda: rename(text.strip()))
        elif selected and action == "delete":
            dialog = QMessageBox(self)
            dialog.setWindowTitle(label)
            dialog.setTextFormat(Qt.TextFormat.PlainText)
            dialog.setText(f"Delete variant “{selected.name}”?")
            dialog.setInformativeText(
                (
                    f"All {len(selected.chambers)} volumes will be removed. "
                    if len(selected.chambers) > 1
                    else ""
                )
                + "Project drivers will be kept."
            )
            button = QMessageBox.StandardButton
            dialog.setStandardButtons(button.Yes | button.Cancel)
            dialog.setDefaultButton(button.Cancel)
            accepted = dialog.exec() == button.Yes
            dialog.deleteLater()
            if accepted and designs is self.designs:
                self._edit(label, designs.delete_variant)

    def _configure(self, index: int) -> None:
        self._edit(
            "Change Enclosure Principle",
            lambda: self.designs.configure(tuple(PRINCIPLES)[index]),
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
                value = (
                    f"{rating:.2f}".rstrip("0").rstrip(".")
                    if 0.01 <= rating < 100000
                    else f"{rating:.3g}"
                )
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
        before = self.session.project
        if action == "library":
            self.library_requested.emit(role)
            return
        if action == "new":
            picker = ProjectPicker(self, before, role)
            ok = picker.exec()
            uid = picker.selected
            picker.deleteLater()
            if ok and uid and self.session.project is before:
                self._assign(uid, role)
        else:
            dialog = QuickEntry(self, role, self.theme)
            ok = dialog.exec()
            definition = dialog.definition
            dialog.deleteLater()
            if ok and self.session.project is before:
                self.create_copy(definition, role, "Quick Entry")

    def _confirm(self, role: Role, name: str, uid: UUID | None = None) -> bool:
        before = self.session.project
        c = self.designs.chamber
        if not c:
            return False
        if role != Role.DRIVER or not any(i.driver_id != uid for i in c.drivers):
            return True
        dialog = QMessageBox(self.window())
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setWindowTitle("Replace Driver")
        dialog.setText(f"Replace all {len(c.drivers)} active instances with “{name}”?")
        dialog.setInformativeText(
            "Quantity is retained. Displacement overrides for replaced models "
            "are cleared. Project drivers are kept."
        )
        b = QMessageBox.StandardButton
        dialog.setStandardButtons(b.Yes | b.Cancel)
        dialog.setDefaultButton(b.Cancel)
        accepted = dialog.exec() == b.Yes
        dialog.deleteLater()
        return accepted and self.session.project is before

    def _assign(self, uid: UUID, role: Role) -> None:
        try:
            if self._confirm(role, self.session.project.get_driver(uid).name, uid):
                self.session.assign_to_chamber(uid, role=role, replace_model=True)
        except ValueError as exc:
            QMessageBox.warning(self.window(), "Assign Driver", str(exc))

    def create_copy(self, definition: DriverDefinition, role: Role, label: str) -> bool:
        name = (
            " ".join(filter(None, (definition.manufacturer, definition.model)))
            or "New driver"
        )
        if not self._confirm(role, name):
            return False
        try:
            self.session.create_driver_copy(
                definition, label, role=role, replace_model=True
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
        if c and not c.mixed and len(c.drivers) > 1 and c.drivers[0].id == uid:
            designs = self.designs
            self._edit("Unassign Drivers", designs.clear_drivers)
        else:
            self._edit("Unassign Driver", lambda: self.designs.unassign(uid))

    def _preview(self, chamber: Chamber | None) -> None:
        caption = self.tuning.show_results(chamber)
        simulation = self.tabs.currentIndex() == 1
        self.tuning_caption.setToolTip("")
        self.inputs.summary.setToolTip("")
        self.tuning_caption.setText(caption)
        self.tuning_caption.setVisible(bool(caption) and simulation)
        self.tuning.readout.setVisible(
            bool(simulation and chamber and chamber.principle == Principle.REFLEX)
        )
        self.tuning.result.setVisible(simulation and bool(self.tuning.result.text()))
        self.brief.setText(caption.split("  ·")[0] or "Tuning · —")
        if simulation:
            if chamber or self.tuning.pending is not None:
                source = chamber or self.designs.chamber
                assert source
                v = effective_volume(source, self.session.project)
                net_text = "Net volume · " + litres(v.net_m3)
                color = (
                    self.theme.accent
                    if v.has_invalid_inputs
                    else self.theme.symbol_accent
                    if v.valid
                    else self.theme.muted
                )
                self.inputs.summary.setStyleSheet(f"color:{color};")
                self.inputs.summary.setText(net_text)
                if v.valid:
                    self.tuning_caption.setToolTip(litres(v.net_m3, full=True))
                    self.tuning_caption.setText(
                        net_text + ("     ·     " + caption if caption else "")
                    )
                    self.tuning_caption.setVisible(
                        bool(caption) or source.principle == Principle.CLOSED
                    )
                if source.volume_mode == VolumeMode.DIMENSIONS:
                    result = balance(source, self.session.project)
                    reason = result.geometry.error or " ".join(result.warnings)
                    if reason:
                        self.inputs.summary.setToolTip(reason)
                        self.inputs.summary.setText("Net volume · —\n" + reason)
                    else:
                        detail = (
                            litres(v.net_m3, full=True) + "\n" + result.omission_note
                        ).strip()
                        self.inputs.summary.setToolTip(detail)
                        self.tuning_caption.setToolTip(detail)
            else:
                self.inputs.summary.setText("Net volume · —")
            return
        if not self.manual_view.isHidden():
            if chamber is None and self.tuning.pending is not None:
                chamber = self.designs.chamber
            value = (
                effective_volume(chamber, self.session.project).net_m3
                if chamber
                else None
            )
            self.net_value.setToolTip(
                litres(value, full=True) if value is not None else ""
            )
            if value is None:
                self.net_value.setText("Unspecified" if chamber else "Invalid entry")
            else:
                self.net_value.setText(litres(value))
            return
        if chamber:
            result = balance(chamber, self.session.project)
            self.inputs.show_port_volume(
                result.port.displacement_m3 if result.port else None
            )
            self.view.show_balance(chamber.cabinet, result)
        else:
            self.inputs.show_port_volume(None)
            self.view.drawing.geometry_data = Geometry(error="Check the current entry.")
            self.view.strip.arrange(self.view.views.currentIndex())
            self.view.legend.hide()
            self.view.metrics.hide()
        self.view.metrics.setVisible(bool(chamber))
        self.view.values[4].setText(
            caption.split("  ·")[0].removeprefix("Fb ")
            if caption.startswith("Fb ")
            else "—"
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
            c.connection if c else None,
            project.drivers,
        )
        if self._shown == key:
            return
        self._shown = key
        self.remove_buttons.clear()
        self.parameter_buttons.clear()
        for section in (self.drivers.rows, self.radiators.rows):
            while section.count():
                item = section.takeAt(0)
                assert item is not None
                widget = item.widget()
                assert widget is not None
                widget.hide()
                widget.deleteLater()
        enabled = bool(c and c.principle == Principle.PASSIVE)
        self.radiators.setVisible(enabled)
        if enabled and c:
            count = sum(i.role == Role.RADIATOR for i in c.active_instances)
            self.radiators.title.setText(f"Passive Radiators ({count})")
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
        grouped = bool(active and c and len(c.drivers) > 1)
        self.wiring.setVisible(grouped)
        if c and active:
            count = len(c.drivers)
            with QSignalBlocker(self.quantity), QSignalBlocker(self.connection):
                self.quantity.setRange(1, 512 - len(c.instances) + count)
                self.quantity.setValue(count)
                driver = project.get_driver(c.drivers[0].driver_id)
                self._connections(c, driver.definition.specifications.nominal_ohm)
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
                    details.append(litres(Decimal(str(displaced))))
                if ts and ts.fs_hz is not None:
                    details.append(f"Fs {ts.fs_hz:g} Hz")
                if ts and ts.mms_kg is not None:
                    details.append(f"Mms {ts.mms_kg * 1000:g} g")
                if details:
                    role = " · ".join(details)
            elif specs.nominal_ohm is not None:
                role += f" · {specs.nominal_ohm:g} Ω"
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
                    f"{idx} · {role}" if passive or (c and c.mixed) else role,
                    secondary_font(),
                ),
            ):
                line = InstanceLabel(value)
                line.setFont(font)
                line.setToolTip(
                    f"<p>{escape(names[d.driver_id])} · {escape(value)}</p>"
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
                    "Unassign all active instances and keep driver"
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

    def refresh(self) -> None:
        design = self.designs
        v, c = design.variant, design.chamber
        self.variant.populate(
            [(a.name, a.id) for a in design.variants], design.selected
        )
        legacy = bool(v and len(v.chambers) > 1)
        self.legacy.setVisible(legacy)
        with QSignalBlocker(self.legacy):
            self.legacy.clear()
            if legacy and v:
                for n, item in enumerate(v.chambers, 1):
                    label = f"Legacy volume {n}/{len(v.chambers)}"
                    if item.name != f"Chamber {n}":
                        label += f" · {item.name}"
                    self.legacy.addItem(label, item.id)
                    if item.id == v.selected:
                        self.legacy.setCurrentIndex(n - 1)
        self.details.setVisible(bool(c))
        self.empty.setVisible(not c)
        self.intro.setText("Empty legacy variant" if v else "No enclosure yet")
        self.create_button.setText("Initialize Enclosure" if v else "Create Variant")
        simulation = self.tabs.currentIndex() == 1
        self.graphs.setVisible(bool(c and simulation))
        if c and simulation:
            self.graphs.set_principle(c.principle)
        self.view.setVisible(
            bool(c and not simulation and c.volume_mode == VolumeMode.DIMENSIONS)
        )
        self.manual_view.setVisible(
            bool(c and not simulation and c.volume_mode == VolumeMode.NET)
        )
        self.caption.setText("Volume" if simulation else "Cabinet")
        with QSignalBlocker(self.principle):
            self.principle.setCurrentIndex(
                tuple(PRINCIPLES).index(c.principle) if c else 0
            )
        self._rows(c)
        self.tuning.presentation(not simulation)
        self.tuning.refresh(c)
        tuned = bool(c and c.principle != Principle.CLOSED)
        self.port_section.setVisible(
            bool(c and c.principle == Principle.REFLEX and not simulation)
        )
        if simulation:
            self.tuning.setVisible(tuned)
        else:
            self._port_visibility()
        self.shortcut.setVisible(not simulation and tuned)
        self.inputs.presentation(simulation)
        self.inputs.refresh(c)
        if not c:
            self.tuning_caption.hide()
            self.tuning.result.hide()
            self.tuning.readout.hide()
