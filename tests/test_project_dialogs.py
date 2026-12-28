"""Drive actual file and recovery decisions using isolated desktop settings."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox
from pytestqt.qtbot import QtBot
from test_enclosure_ui import window
from test_project_compatibility import feature, schema

from loudspeakerstudio.application.project_files import load_project
from loudspeakerstudio.application.recovery import Journal
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import DriverDefinition, Project, ProjectDriver
from loudspeakerstudio.persistence.library import Library
from loudspeakerstudio.persistence.project import needs_upgrade
from loudspeakerstudio.ui.recovery import Recovery


@contextmanager
def choose(label: str, default: str, *, named: bool = False) -> Iterator[list[str]]:
    """Bound the nested event loop and inspect real buttons before clicking."""
    messages: list[str] = []
    errors: list[str] = []

    def click() -> None:
        dialog = QApplication.activeModalWidget()
        if isinstance(dialog, QMessageBox):
            messages.append(dialog.informativeText() or dialog.text())
            buttons = {
                button.text().replace("&", ""): button for button in dialog.buttons()
            }
            chosen = buttons.get(label)
            if label in ("Cancel", "OK"):
                chosen = dialog.button(
                    QMessageBox.StandardButton.Cancel
                    if label == "Cancel"
                    else QMessageBox.StandardButton.Ok
                )
            if default and (
                default not in buttons or dialog.defaultButton() is not buttons[default]
            ):
                errors.append("Unexpected default action")
            if ("Open Saved Version" in buttons) != named:
                errors.append("Unexpected saved copy action")
            if chosen and not errors and len(messages) == 1:
                chosen.click()
            else:
                errors.append(str(list(buttons)))
                dialog.reject()

    def timeout() -> None:
        errors.append("Timed out waiting for dialog")
        dialog = QApplication.activeModalWidget()
        if isinstance(dialog, QDialog):
            dialog.reject()

    button = QTimer()
    limit = QTimer()
    button.timeout.connect(click)
    limit.timeout.connect(timeout)
    button.start(20)
    limit.start(5000)
    try:
        yield messages
    finally:
        button.stop()
        limit.stop()
    assert len(messages) == 1 and not errors, errors


@pytest.mark.parametrize("decision", ["Cancel", "Upgrade and Save", "Save As…"])
def test_upgrade_16_to_17(qtbot: QtBot, tmp_path: Path, decision: str) -> None:
    project = feature(17)
    old = tmp_path / "previous.lss"
    copy = tmp_path / "copy.lss"
    e = project.enclosures
    cleared = tuple(replace(v, braces=()) for v in e.variants)
    ProjectSession(replace(project, enclosures=replace(e, variants=cleared))).save(old)
    original = old.read_bytes()
    assert schema(old) == 16
    w = window(qtbot, tmp_path)
    s = w.session
    assert s.open_project(old)
    s.edit_enclosure(e, "Add advanced braces")
    assert needs_upgrade(old, s.project)
    with (
        patch.object(w.files, "choose_save", return_value=copy),
        choose(decision, "Save As…") as messages,
    ):
        saved = w.files.save()
    assert "schema 17" in messages[0]
    assert saved == (decision != "Cancel") and s.modified != saved
    assert s.path == (copy if decision == "Save As…" else old)
    assert copy.exists() == (decision == "Save As…")
    if decision != "Upgrade and Save":
        assert old.read_bytes() == original
    if saved:
        assert s.path and schema(s.path) == 17 and load_project(s.path)[0] == s.project


@pytest.mark.parametrize("named", [False, True])
@pytest.mark.parametrize("decision", ["Recover Project", "Discard Recovery", "Cancel"])
def test_recovery_choice(
    qtbot: QtBot, tmp_path: Path, decision: str, named: bool
) -> None:
    w = window(qtbot, tmp_path)
    s = w.session
    pending = ProjectSession()
    path = tmp_path / "saved.lss" if named else None
    if path:
        pending.save(path)
    original = path.read_bytes() if path else None
    pending.rename_project("Unsaved")
    journal = Journal(tmp_path / "session-test")
    journal.write(pending.state(), path)
    recovery = Recovery(w, tmp_path)
    prior = s.state()
    try:
        with choose(decision, "Recover Project", named=named):
            recovery.startup()
        if decision == "Recover Project":
            assert s.project == pending.project and s.modified and s.path is None
        else:
            assert s.state() == prior and not s.modified
        assert journal.path.exists() == (decision != "Discard Recovery")
        if path:
            assert path.read_bytes() == original
    finally:
        recovery.close()


def test_recovery_original_and_damage(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    path = tmp_path / "saved.lss"
    pending = ProjectSession()
    pending.save(path)
    saved = pending.project
    original = path.read_bytes()
    pending.rename_project("Unsaved")
    journal = Journal(tmp_path / "session-test")
    journal.write(pending.state(), path)
    recovery = Recovery(w, tmp_path)
    s = w.session
    try:
        with choose("Open Saved Version", "Recover Project", named=True):
            recovery.startup()
        assert s.path == path and s.project == saved and not s.modified
        assert journal.path.exists()
        s.rename_project("Working copy")
        prior, history = s.state(), s.history
        broken = journal.generations()[0] / "project.lss"
        broken.write_bytes(b"partial")
        with choose("OK", "") as messages:
            recovery.startup()
        assert "Recovery files have been kept" in messages[0]
        assert broken.read_bytes() == b"partial" and path.read_bytes() == original
        assert (
            s.state() == prior
            and s.path == path
            and s.history is history
            and s.modified
        )
    finally:
        recovery.close()


def test_automatic_recovery_library_copy(qtbot: QtBot, tmp_path: Path) -> None:
    db = Library(tmp_path / "test.db")
    db.save(DriverDefinition(model="Model only"))
    w = window(qtbot, tmp_path)
    w.drivers.from_library.click()
    assert w.library
    w.library.add.click()
    assert w.session.project.drivers[0].library_id == db.entries()[0].id
    recovery = Recovery(w, tmp_path)
    try:
        recovery.tick()
        qtbot.waitUntil(lambda: recovery.job is None)
        assert recovery.journal
        point = recovery.journal.latest()
        assert point and point.state.project == w.session.project
    finally:
        recovery.close()
    blocked = tmp_path / "blocked"
    blocked.write_bytes(b"occupied")
    recovery = Recovery(w, blocked)
    try:
        recovery.tick()
        assert "Local recovery failed" in w.statusBar().currentMessage()
        assert w.session.modified and recovery.job is None
        assert blocked.read_bytes() == b"occupied"
    finally:
        recovery.close()


def test_driver_limit_in_editor(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    source = DriverDefinition(model="Model")
    project = Project(
        drivers=tuple(
            ProjectDriver(name=f"D{n}", definition=source) for n in range(512)
        )
    )
    path = tmp_path / "full.lss"
    ProjectSession(project).save(path)
    assert w.session.open_project(path)
    w.drivers.refresh(w.session.project.drivers[0].driver_id)
    for operation in (
        w.drivers.buttons["new"].click,
        w.drivers.buttons["duplicate"].click,
        lambda: w._from_library(source),
    ):
        with choose("OK", "") as messages:
            operation()
        assert "512" in messages[0] and not w.session.modified
        assert w.session.project == project and not w.session.history.past
