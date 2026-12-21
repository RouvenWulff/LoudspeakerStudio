"""Local generations, process boundaries and recovery of complete drafts."""

import multiprocessing
import sqlite3
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtGui import QDesktopServices
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox
from pytestqt.qtbot import QtBot
from test_datasheets import sample_pdf
from test_driver_library import populated, same
from test_driver_library_ui import photo

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import DriverDefinition
from loudspeakerstudio.persistence import PersistenceError
from loudspeakerstudio.persistence.datasheets import Datasheet
from loudspeakerstudio.persistence.library import (
    DRIVER,
    LIBRARY,
    Attachment,
    Library,
    LibraryConflict,
)
from loudspeakerstudio.ui.appearance import LIGHT
from loudspeakerstudio.ui.library import DriverLibrary

OLD = Datasheet("data.pdf", sample_pdf())
NEW = Datasheet("data.pdf", sample_pdf(7))


def writer(path: Path, action: str) -> None:
    db = Library(path)
    (entry,) = db.entries()
    if action == "delete":
        db.delete(entry)
        return
    d = replace(db.load(entry), notes="Latest")
    db.save(d, entry, pdf=NEW)
    if action in (DRIVER, LIBRARY):
        archive = path.with_suffix(".lssd" if action == DRIVER else ".lssl")
        (current,) = db.entries()
        db.export(archive, current if action == DRIVER else None)
        db.delete(current)
        assert db.import_file(archive, action) == [entry.id]
        if entry.revision == 2:
            db.save(replace(d, notes="Fresh and unexported"), db.entries()[0])


def run_writer(db: Library, action: str) -> None:
    # Parent holds the stale snapshot. Joining is the barrier before retries.
    worker = multiprocessing.get_context("spawn").Process(
        target=writer, args=(db.path, action)
    )
    worker.start()
    worker.join(30)
    assert worker.exitcode == 0
    worker.close()


@pytest.mark.parametrize("revision", [1, 2])
@pytest.mark.parametrize("action", ["edit", "delete", DRIVER, LIBRARY])
def test_independent_writer(tmp_path: Path, action: str, revision: int) -> None:
    db = Library(tmp_path / "library.db")
    d = DriverDefinition(notes="Old")
    db.save(d, pdf=OLD)
    if revision == 2:
        db.save(d, db.entries()[0])
    (stale,) = db.entries()
    project = ProjectSession()
    uid = project.add_from_library(db.load(stale))
    run_writer(db, action)
    after = db.entries()
    latest = "Latest"
    if action == "delete":
        assert not after
    else:
        (fresh,) = after
        assert fresh.id == stale.id
        if action == "edit":
            assert fresh.generation == stale.generation and fresh.revision > revision
        else:
            assert fresh.revision == stale.revision == revision
            assert fresh.generation != stale.generation
            if revision == 2:
                latest = "Fresh and unexported"
    out = tmp_path / "stale.lssd"
    for attempt in (
        lambda: db.save(d, stale),
        lambda: db.save(d, stale, pdf=OLD),
        lambda: db.save(d, stale, pdf=None),
        lambda: db.delete(stale),
        lambda: db.load(stale),
        lambda: db.record(stale),
        lambda: db.attachment(stale),
        lambda: db.duplicate(stale),
        lambda: db.export(out, stale),
    ):
        with pytest.raises(LibraryConflict):
            attempt()
        assert db.entries() == after and not out.exists()
        if after:
            assert db.record(after[0]) == (replace(d, notes=latest), NEW)
    assert project.project.get_driver(uid).definition.notes == "Old"


def open_library(path: Path, barrier: Barrier) -> None:
    barrier.wait(timeout=20)
    assert len(Library(path).entries()) == 2


def test_v2_rollback_and_simultaneous_start(tmp_path: Path) -> None:
    path = tmp_path / "library.db"
    db = Library(path, lambda _: b"thumb")
    d = populated(tmp_path)
    db.save(d, pdf=OLD)
    db.save(d, db.entries()[0])
    db.duplicate(db.entries()[0])
    with closing(sqlite3.connect(path)) as con, con:
        con.execute("DROP INDEX driver_generation")
        con.execute("ALTER TABLE drivers DROP COLUMN generation")
        con.execute("PRAGMA user_version=2")
        rows = con.execute("SELECT * FROM drivers ORDER BY id").fetchall()
        pdfs = con.execute("SELECT * FROM datasheets ORDER BY id").fetchall()
    original = path.read_bytes()
    migrate = Library._migrate

    def interrupt(connection: sqlite3.Connection) -> None:
        migrate(connection)
        raise sqlite3.OperationalError("interrupted")

    with (
        patch.object(Library, "_migrate", side_effect=interrupt),
        pytest.raises(PersistenceError, match="interrupted"),
    ):
        Library(path)
    assert path.read_bytes() == original
    ctx = multiprocessing.get_context("spawn")
    barrier = ctx.Barrier(2)
    workers = [ctx.Process(target=open_library, args=(path, barrier)) for _ in range(2)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(40)
        assert worker.exitcode == 0
        worker.close()
    backups = list(tmp_path.glob("library.db.v2-*.bak"))
    assert len(backups) == 2  # interrupted attempt and exactly one successful upgrade
    for copy in [*backups, path]:
        with closing(sqlite3.connect(copy)) as con:
            assert con.execute("PRAGMA quick_check").fetchone() == ("ok",)
            assert con.execute("PRAGMA user_version").fetchone() == (
                3 if copy == path else 2,
            )
            data = con.execute("SELECT * FROM drivers ORDER BY id").fetchall()
            assert [r[:8] for r in data] == rows
            assert (
                con.execute("SELECT * FROM datasheets ORDER BY id").fetchall() == pdfs
            )
    assert len({e.generation for e in db.entries()}) == 2
    for entry in db.entries():
        same(d, db.load(entry))
        assert db.attachment(entry) == OLD


def respond(*actions: str) -> list[set[str]]:
    seen: list[set[str]] = []

    def next_button() -> None:
        box = QApplication.activeModalWidget()
        assert isinstance(box, QMessageBox)
        buttons = {b.text().replace("&", ""): b for b in box.buttons()}
        action = actions[len(seen)]
        seen.append(set(buttons))
        if len(seen) < len(actions):
            QTimer.singleShot(20, next_button)
        cancel = box.button(QMessageBox.StandardButton.Cancel)
        assert cancel and cancel == box.defaultButton() == box.escapeButton()
        if action == "Cancel":
            cancel.click()
        elif action in buttons:
            buttons[action].click()
        else:
            box.reject()

    QTimer.singleShot(20, next_button)
    return seen


@pytest.mark.parametrize(
    "change", [Attachment.KEEP, None, Datasheet("draft.pdf", sample_pdf(9))]
)
def test_complete_draft_recovery(
    qtbot: QtBot, tmp_path: Path, change: Datasheet | Attachment | None
) -> None:
    db = Library(tmp_path / "db")
    d = populated(tmp_path)
    d = replace(d, specifications=replace(d.specifications, photo=photo(0xFF1100)))
    db.save(d, pdf=OLD)
    db.save(d, db.entries()[0])
    c = DriverLibrary(db, LIGHT)
    qtbot.addWidget(c)
    c.show()
    f = c.form
    QTest.keyClicks(f.lines["remarks"], "A edited remarks")
    f.lines["model"].setText("New model")
    f.lines["depth_m"].setText("43")
    f.lines["fs_hz"].setText("48")
    f.photo = photo(0x1122FF)
    f.sources_panel.url.setText("https://example.org/data")
    f.sources_panel.change = change
    f.notes.setPlainText("Draft Ω")
    expected = f.read(c.draft)
    run_writer(db, DRIVER)
    (current,) = db.entries()
    latest = replace(d, notes="Fresh and unexported")
    assert c.entry and current.revision == c.entry.revision == 2
    for actions in (("Cancel",), ("Reload Driver", "Cancel")):
        seen = respond(*actions)
        assert not c.save() and c.dirty
        assert len(seen) == len(actions)
        assert {"Reload Driver", "Save as New Driver"} <= seen[0]
        same(expected, f.read(c.draft))
        assert f.sources_panel.change == change
        same(latest, db.load(current))
        assert db.attachment(current) == NEW
    respond("Save as New Driver")
    assert c.save() and c.entry and c.entry.id != current.id
    assert len(db.entries()) == 2
    same(expected, db.load(c.entry))
    assert db.attachment(c.entry) == (OLD if change is Attachment.KEEP else change)
    same(latest, db.load(current))
    assert db.attachment(current) == NEW


def test_reload_race_and_deletion(qtbot: QtBot, tmp_path: Path) -> None:
    db = Library(tmp_path / "db")
    d = DriverDefinition(notes="Original")
    db.save(d, pdf=OLD)
    c = DriverLibrary(db, LIGHT)
    qtbot.addWidget(c)
    c.show()
    c.form.notes.setPlainText("Local")
    writer(db.path, "edit")
    respond("Reload Driver", "Discard Changes")
    assert not c.save() and not c.dirty
    assert c.entry and c.draft.notes == "Latest" and c.original_pdf == NEW
    c.form.notes.setPlainText("Keep")
    db.save(d, c.entry, pdf=OLD)
    with patch.object(c, "_error") as warning:
        QTimer.singleShot(0, lambda: writer(db.path, "delete"))
        respond("Reload Driver", "Discard Changes")
        assert not c.save() and c.dirty
        warning.assert_called_once()
    assert c.form.notes.toPlainText() == "Keep" and db.entries() == []
    seen = respond("Cancel")
    assert not c.save() and c.dirty and "Reload Driver" not in seen[0]
    respond("Save as New Driver")
    assert c.save() and c.entry and c.entry.id != d.definition_id
    assert db.record(c.entry) == (replace(c.draft, notes="Keep"), NEW)


def test_stale_list_commands_and_pdf(qtbot: QtBot, tmp_path: Path) -> None:
    db = Library(tmp_path / "test.db")
    d = DriverDefinition(notes="Original")
    db.save(d, pdf=OLD)
    c = DriverLibrary(db, LIGHT)
    qtbot.addWidget(c)
    c.show()
    writer(db.path, LIBRARY)
    (fresh,) = db.entries()
    assert c.entry and fresh.id == c.entry.id and fresh.key != c.entry.key
    with (
        patch.object(
            QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes
        ),
        patch.object(QDesktopServices, "openUrl", side_effect=AssertionError),
    ):
        for command in (c.delete, c.duplicate, c.form.sources_panel.open_pdf.click):
            seen = respond("Cancel")
            command()
            assert len(seen) == 1 and "Reload Driver" in seen[0]
            assert "Save as New Driver" not in seen[0]
            assert db.entries() == [fresh]
            assert db.record(fresh) == (replace(d, notes="Latest"), NEW)


def test_wrong_owner_and_no_pdf(tmp_path: Path) -> None:
    db = Library(tmp_path / "test.db")
    first = DriverDefinition()
    second = DriverDefinition()
    db.save(first)
    (original,) = db.entries()
    db.delete(original)
    db.save(first)
    (current,) = db.entries()
    db.save(second)
    with pytest.raises(LibraryConflict):
        db.attachment(original)
    with pytest.raises(LibraryConflict):
        db.save(second, current, pdf=NEW)
    assert db.record(current) == (first, None)
    other = next(e for e in db.entries() if e.id == second.definition_id)
    assert db.record(other) == (second, None)


def test_stale_comparison_preserves_primary(qtbot: QtBot, tmp_path: Path) -> None:
    db = Library(tmp_path / "compare.db")
    first = DriverDefinition(model="A")
    second = DriverDefinition(model="B")
    db.save(first, pdf=OLD)
    db.save(second)
    c = DriverLibrary(db, LIGHT)
    qtbot.addWidget(c)
    c.show()
    c.form.notes.setPlainText("Local draft")
    original = c.entry
    other = next(e for e in db.entries() if e.id == second.definition_id)
    db.delete(other)
    db.save(replace(second, notes="Replacement"), pdf=NEW)
    with patch.object(QMessageBox, "warning") as warning:
        c.tabs.setCurrentWidget(c.compare)
        warning.assert_called_once()
    assert c.entry == original and c.dirty and not c.compare.pair
    assert c.form.read(c.draft).notes == "Local draft" and c.original_pdf == OLD
    assert c.save() and c.compare.pair[1].notes == "Replacement"
    assert c.entry and db.load(c.entry).notes == "Local draft"
