"""Native project dialogs and per-user history for one application window."""

import re
from collections.abc import Callable
from functools import partial
from pathlib import Path

from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import QFileDialog, QMenu, QMessageBox, QWidget

from loudspeakerstudio.application.project_files import PersistenceError
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.persistence.project import (
    has_coil_data,
    has_construction,
    has_extension,
    needs_upgrade,
    requires_schema_14,
    requires_schema_15,
    requires_schema_16,
    requires_schema_17,
)

from .appearance import APP_NAME

_FILTER = "LoudspeakerStudio Projects (*.lss)"
_BUTTON = QMessageBox.StandardButton


def _reason(error: PersistenceError | OSError) -> str:
    cause = error if isinstance(error, OSError) else error.__cause__
    if isinstance(cause, FileNotFoundError):
        return "The file or folder could not be found."
    if isinstance(cause, PermissionError):
        return "Access denied. Check permissions and whether the file is in use."
    return {
        "format": "This is not a LoudspeakerStudio project.",
        "schema": "This project format version is unsupported.",
        "limit": "The project exceeds the supported size or complexity limits.",
        "io": "Check the folder, free disk space and file permissions.",
        "cleanup": "Could not remove a temporary project file. Check permissions.",
        "serialization": "The project could not be encoded.",
    }.get(
        "io" if isinstance(error, OSError) else error.code,
        "The project is incomplete, damaged or contains invalid data.",
    )


class ProjectActions:
    """Share one save and replacement workflow across menu and window events."""

    def __init__(
        self,
        parent: QWidget,
        session: ProjectSession,
        menu: QMenu,
        finish: Callable[[], None],
        settings: QSettings | None = None,
    ) -> None:
        self.finish = finish
        self.parent = parent
        self.session = session
        self.menu = menu
        self.settings = (
            settings if settings is not None else QSettings(APP_NAME, APP_NAME)
        )
        self._prompting = False
        self._rebuild()

    def _recent(self) -> list[Path]:
        values = self.settings.value("projects/recent", [])
        if isinstance(values, str):
            values = [values]
        if not isinstance(values, list):
            return []
        return [
            Path(v) for v in values if isinstance(v, str) and Path(v).is_absolute()
        ][:10]

    def _rebuild(self) -> None:
        self.menu.clear()
        paths = self._recent()
        for path in paths:
            label = path.name
            if sum(p.name == label for p in paths) > 1:
                label = str(path)
            action = self.menu.addAction(label.replace("&", "&&"))
            action.setStatusTip(str(path))
            action.setToolTip(str(path))
            action.triggered.connect(partial(self.open_recent, path))
        self.menu.addSeparator()
        clear = self.menu.addAction("Clear Recent Projects")
        clear.setEnabled(bool(paths))
        clear.triggered.connect(self._clear)

    def _clear(self) -> None:
        self.settings.remove("projects/recent")
        self._rebuild()

    def _remember(self) -> None:
        path = self.session.path
        assert path is not None
        self.settings.setValue("projects/directory", str(path.parent))
        paths = [str(path)]
        for old in self._recent():
            if old == path:
                continue
            try:
                same = old.samefile(path)
            except OSError:
                # Keep entries on removable volumes even while disconnected.
                same = False
            if not same:
                paths.append(str(old))
        self.settings.setValue("projects/recent", paths[:10])
        self._rebuild()

    def _directory(self) -> Path:
        value = self.settings.value("projects/directory", "")
        return Path(value) if isinstance(value, str) and value else Path.home()

    def _error(
        self, operation: str, path: Path, error: PersistenceError | OSError
    ) -> None:
        box = QMessageBox(self.parent)
        box.setIcon(QMessageBox.Icon.Critical)
        box.setWindowTitle(f"{operation} Project")
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText(f"Could not {operation.lower()} “{path.name}”.")
        box.setInformativeText(_reason(error))
        box.exec()
        box.deleteLater()

    def choose_save(self) -> Path | None:
        name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", self.session.project.name)
        name = name.strip(" .") or "Untitled"
        if not name.lower().endswith(".lss"):
            name += ".lss"
        suggested = self.session.path or self._directory() / name
        selected, _ = QFileDialog.getSaveFileName(
            self.parent, "Save Project As", str(suggested), _FILTER
        )
        if not selected:
            return None
        path = Path(selected)
        if not path.name.lower().endswith(".lss"):
            path = path.with_name(path.name + ".lss")
            # The native dialog only checked the originally selected name.
            try:
                exists = path.exists()
            except OSError as error:
                self._error("Save", path, error)
                return None
            if (
                exists
                and QMessageBox.question(
                    self.parent,
                    "Replace Project",
                    "The project file already exists. Replace it?",
                    _BUTTON.Yes | _BUTTON.Cancel,
                    _BUTTON.Cancel,
                )
                != _BUTTON.Yes
            ):
                return None
        return path

    def _upgrade(self, path: Path) -> QMessageBox.ButtonRole:
        box = QMessageBox(self.parent)
        box.setWindowTitle("Project Compatibility")
        box.setIcon(QMessageBox.Icon.Warning)
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText(f"“{path.name}” requires a newer project format.")
        box.setInformativeText(
            (
                "Advanced braces require schema 17. Keep a copy for older readers."
                if requires_schema_17(self.session.project)
                else "Simulations require schema 16. Keep a copy for older readers. "
                if requires_schema_16(self.session.project)
                else "Braces require schema 15. Keep a copy for older readers. "
                if requires_schema_15(self.session.project)
                else "This cabinet needs schema 14. Keep a copy for older readers. "
                if requires_schema_14(self.session.project)
                else "Rotated openings require schema 13. "
                if any(
                    m.rotated
                    for v in self.session.project.enclosures.variants
                    for m in v.mounts
                )
                else "Partitions require schema 11 and internal chambers schema 12. "
                "Keep a copy for older readers. "
                if any(v.constructed for v in self.session.project.enclosures.variants)
                else "Alpha 9 and earlier cannot read construction data. "
                if has_construction(self.session.project)
                else "Older versions cannot read low frequency extension settings. "
                if has_extension(self.session.project)
                else "Alpha 8 and older versions cannot open files with coil settings. "
                if has_coil_data(self.session.project)
                else "Alpha 6 and older versions cannot open projects with enclosures. "
                if self.session.project.enclosures.variants
                else "Alpha 4 and older versions cannot open the upgraded file. "
            )
            + "Save a separate copy to keep the original."
        )
        role = QMessageBox.ButtonRole
        copy = box.addButton("Save As…", role.AcceptRole)
        box.addButton("Upgrade and Save", role.DestructiveRole)
        box.addButton(_BUTTON.Cancel)
        box.setDefaultButton(copy)
        box.exec()
        result = (
            box.buttonRole(box.clickedButton())
            if box.clickedButton()
            else role.RejectRole
        )
        box.deleteLater()
        return result

    def save(self, *, choose: bool = False) -> bool:
        self.finish()
        if self.session.geometry_original:
            QMessageBox.information(
                self.parent,
                "Cabinet geometry",
                "Chambers were resolved from the physical layout. "
                "Use Save As to keep the original planning data.",
            )
            choose = True
        path = (
            self.choose_save()
            if choose or self.session.path is None
            else self.session.path
        )
        if path is None:
            return False
        try:
            while needs_upgrade(path, self.session.project):
                choice = self._upgrade(path)
                if choice == QMessageBox.ButtonRole.DestructiveRole:
                    break
                if choice != QMessageBox.ButtonRole.AcceptRole:
                    return False
                other = self.choose_save()
                if other is None:
                    return False
                path = other
            self.session.save(path)
        except (PersistenceError, OSError) as error:
            self._error("Save", path, error)
            return False
        self._remember()
        return True

    def approve(self) -> bool:
        if self._prompting:
            return False
        self.finish()
        if not self.session.modified:
            return True
        self._prompting = True
        try:
            box = QMessageBox(self.parent)
            box.setWindowTitle("Unsaved Changes")
            box.setIcon(QMessageBox.Icon.Warning)
            box.setTextFormat(Qt.TextFormat.PlainText)
            box.setText(f"Save changes to “{self.session.project.name}”?")
            box.setInformativeText("Unsaved changes will be lost.")
            box.setStandardButtons(_BUTTON.Save | _BUTTON.Discard | _BUTTON.Cancel)
            box.button(_BUTTON.Discard).setText("Don’t Save")
            box.setDefaultButton(_BUTTON.Cancel)
            answer = box.exec()
            box.deleteLater()
            return answer == _BUTTON.Discard or (answer == _BUTTON.Save and self.save())
        finally:
            self._prompting = False

    def open(self) -> None:
        selected, _ = QFileDialog.getOpenFileName(
            self.parent, "Open Project", str(self._directory()), _FILTER
        )
        if selected:
            self.open_recent(Path(selected))

    def open_recent(self, path: Path) -> None:
        self.finish()
        try:
            if self.session.open_project(path, self.approve):
                self._remember()
        except PersistenceError as error:
            self._error("Open", path, error)
