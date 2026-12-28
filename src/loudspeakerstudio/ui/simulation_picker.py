"""Native project selection and the same full record editor as Driver Library."""

from dataclasses import replace
from pathlib import Path
from uuid import UUID, uuid4

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractButton,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QLineEdit,
    QMessageBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.application import studies
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import DriverDefinition, ProjectDriver
from loudspeakerstudio.models.enclosure import Role
from loudspeakerstudio.models.project import Project
from loudspeakerstudio.persistence import PersistenceError
from loudspeakerstudio.persistence.library import Library

from .appearance import Theme
from .driver_images import thumbnail
from .library import DriverLibrary, database_path
from .quick_entry import ProjectPicker


class SimulationPicker(QDialog):
    """Nothing is added to the project until an actual selection or successful save."""

    def __init__(
        self,
        parent: QWidget,
        session: ProjectSession,
        theme: Theme,
        path: Path | None,
        *,
        change: bool = False,
        edit: ProjectDriver | None = None,
    ) -> None:
        super().__init__(parent)
        self.session = session
        self.base = session.project
        self.theme = theme
        self.path = path
        self.change = change
        self.edit = edit
        self.setWindowTitle(
            "Edit Library Driver"
            if edit
            else "Change Driver"
            if change
            else "New Simulation"
        )
        layout = QVBoxLayout(self)
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.note.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.note)
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        layout.addWidget(self.tabs)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.use = buttons.addButton(
            "Use Driver", QDialogButtonBox.ButtonRole.AcceptRole
        )
        assert self.use
        layout.addWidget(buttons)
        buttons.accepted.connect(self.submit)
        buttons.rejected.connect(self.reject)
        self.pages: dict[int, DriverLibrary] = {}
        self.original = DriverDefinition()
        self.saved = False
        if not edit:
            picker = ProjectPicker(self, self.base, Role.DRIVER)
            self.list = picker.list
            self.list.itemClicked.disconnect(picker._choose)
            self.list.itemActivated.disconnect(picker._choose)
            self.list.itemActivated.connect(self.submit)
            self.tabs.addTab(self.list, "Project Drivers")
            if self.list.count():
                self.list.setCurrentRow(0)
            self.tabs.addTab(QWidget(), "Driver Library")
            self.tabs.addTab(QWidget(), "Create Driver")
        else:
            self.tabs.addTab(QWidget(), "Driver Library")
        self.tabs.currentChanged.connect(self.load)
        self.load(0)
        self.resize(990, 650)

    def load(self, index: int) -> None:
        self.note.clear()
        self.use.setEnabled(True)
        self.use.setText("Use Driver")
        if not self.edit and index == 0:
            self.use.setEnabled(bool(self.list.count()))
            if not self.list.count():
                self.note.setText(
                    "No active project drivers. Choose Driver Library or Create Driver."
                )
            return
        create = index == 2
        if create:
            self.use.setText("Save to Library and Use")
            self.note.setText("Measurements, dimensions and photos are optional.")
        if index in self.pages:
            return
        try:
            store = Library(self.path or database_path(), thumbnail)
            lib = DriverLibrary(store, self.theme)
            page = self.tabs.widget(index)
            assert page
            holder = QVBoxLayout(page)
            holder.setContentsMargins(0, 0, 0, 0)
            holder.addWidget(lib)
            toolbar = lib.buttons["new"].parentWidget()
            assert toolbar
            toolbar.hide()
            lib.save_button.hide()
            lib.revert.hide()
            lib.add.hide()
            if self.edit or create:
                collection = lib.widget(0)
                assert collection
                collection.hide()
                lib.tabs.setTabVisible(2, False)
                if self.edit:
                    self.prepare(lib, self.edit)
                else:
                    lib.create_driver()
            else:
                lib.set_assignment_role(Role.DRIVER, "Simulation")
                # Keep the tabs and scroll areas usable in the selection view.
                for field in lib.stack.findChildren(QLineEdit):
                    field.setReadOnly(True)
                lib.form.notes.setReadOnly(True)
                for section in (lib.form.general, lib.form.mechanical):
                    for box in section.findChildren(QComboBox):
                        box.setEnabled(False)
                    for button in section.findChildren(QAbstractButton):
                        if button is not lib.form.notes_toggle:
                            button.setEnabled(False)
                lib.measurements.setEnabled(False)
                lib.list.doubleClicked.disconnect(lib.edit)
                lib.list.activated.connect(self.submit)
            self.pages[index] = lib
        except (PersistenceError, OSError) as exc:
            self.note.setText(str(exc))
            self.use.setEnabled(False)

    def prepare(self, lib: DriverLibrary, driver: ProjectDriver) -> None:
        match = next(
            (
                e
                for e in lib.entries
                if e.id == driver.library_id
                and UUID(bytes=e.generation) == driver.library_generation
            ),
            None,
        )
        if match and Role.for_classification(match.classification) == Role.DRIVER:
            lib._show_record(match, *lib.store.record(match))
            self.original = lib.draft
            self.use.setText("Save Library and Update Project")
            text = (
                "Editing the saved library record and linked drivers "
                "in this project. Project Undo keeps the library save."
            )
            if match.revision != driver.library_revision:
                text = (
                    f"The library revision ({match.revision}) differs from "
                    f"this project ({driver.library_revision}). Review the saved data. "
                    + text
                )
        else:
            lib.create_driver()
            self.original = replace(driver.definition, definition_id=uuid4())
            lib._bind(self.original, True)
            self.use.setText("Save as New Library Driver and Link")
            text = (
                "No matching library record. Save a new record and link this "
                "driver. Project Undo keeps the library record."
            )
        self.note.setText(text)
        lib.edit()

    def submit(self) -> None:
        try:
            index = self.tabs.currentIndex()
            if self.base is not self.session.project:
                raise ValueError("The project changed. Select the driver again.")
            if not self.edit and index == 0:
                item = self.list.currentItem()
                if not item:
                    return
                result = studies.select(
                    self.base, item.data(Qt.ItemDataRole.UserRole), change=self.change
                )
            else:
                lib = self.pages[index]
                if not self.edit and index == 1:
                    if not lib.entry or lib.entry.id not in lib.rows:
                        raise ValueError("Select an active library driver.")
                    result = studies.from_library(
                        self.base,
                        lib.store.load(lib.entry),
                        lib.entry.key,
                        change=self.change,
                    )
                else:
                    result = self.save_record(lib)
            self.session.adopt_study(self.base, result, self.windowTitle())
        except studies.LocalConflict:
            return
        except (ValueError, PersistenceError, OSError) as exc:
            QMessageBox.warning(self, self.windowTitle(), str(exc))
            return
        self.accept()

    def save_record(self, lib: DriverLibrary) -> Project:
        d = lib.form.read(lib.draft)
        if d.passive or not (d.model or d.manufacturer):
            raise ValueError(
                "Enter a model or manufacturer and choose an active driver."
            )
        entry = lib.entry

        overwrite = False

        def stage(key: studies.Source) -> Project:
            if self.edit:
                return studies.revise(
                    self.base,
                    self.edit.driver_id,
                    self.original,
                    d,
                    key,
                    new=entry is None,
                    overwrite_local=overwrite,
                )
            return studies.from_library(self.base, d, key, change=self.change)

        # Preflight project constraints before writing. Library.save checks the
        # exact revision and generation again inside the write transaction.
        provisional = (
            (str(entry.id), entry.revision + 1, entry.generation)
            if entry
            else (str(d.definition_id), 1, uuid4().bytes)
        )
        try:
            staged = stage(provisional)
        except studies.LocalConflict as exc:
            button = QMessageBox.StandardButton
            if (
                QMessageBox.question(
                    self,
                    "Update Linked Drivers",
                    str(exc),
                    button.Yes | button.Cancel,
                    button.Cancel,
                )
                != button.Yes
            ):
                raise
            if self.base is not self.session.project:
                raise ValueError(
                    "The project changed. Select the driver again."
                ) from exc
            overwrite = True
            staged = stage(provisional)
        staged = self.session.prepare_edit(staged.checked_against(self.base))
        ref = self.session.reference
        if ref and ref.conflict(staged):
            raise ValueError(
                "Clear the crossover reference before changing its measurements."
            )
        key = lib.store.save(d, entry, pdf=lib.form.sources_panel.change)
        self.saved = True
        return stage(key)
