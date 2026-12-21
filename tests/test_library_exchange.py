"""Portable backups, replacement boundaries and user-directed exchange."""

import json
import shutil
import sqlite3
from contextlib import closing
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QProgressDialog
from pytestqt.qtbot import QtBot
from test_datasheets import sample_pdf
from test_driver_library import populated, same
from test_driver_library_ui import photo

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import DriverDefinition
from loudspeakerstudio.persistence import PersistenceError
from loudspeakerstudio.persistence import _library_archive as archive
from loudspeakerstudio.persistence._archive import install
from loudspeakerstudio.persistence.datasheets import Datasheet
from loudspeakerstudio.persistence.library import (
    LIBRARY,
    Library,
    LibraryConflict,
    _write,
    read_drivers,
)
from loudspeakerstudio.ui import library_exchange as ui
from loudspeakerstudio.ui.appearance import LIGHT
from loudspeakerstudio.ui.library import DriverLibrary

PDF = Datasheet("測定.pdf", sample_pdf(9))


def sample(tmp_path: Path) -> tuple[Library, Path, DriverDefinition]:
    db = Library(tmp_path / "source")
    d = populated(tmp_path)
    d = replace(
        d,
        notes="Ω\r\n測定",
        specifications=replace(d.specifications, photo=photo(0xFFDDAA)),
    )
    db.save(d, pdf=PDF)
    out = tmp_path / "library.lssl"
    db.export(out)
    return db, out, d


@pytest.mark.parametrize("with_pdf", [False, True])
def test_legacy_and_multiple_rounds(tmp_path: Path, with_pdf: bool) -> None:
    db, out, d = sample(tmp_path)
    pdf = PDF if with_pdf else None
    install(
        out,
        lambda a: _write(a, [(d, pdf)], LIBRARY),
        lambda p: read_drivers(p, LIBRARY),
    )
    with ZipFile(out) as z:
        assert json.loads(z.read("manifest.json"))["schema"] == (2 if pdf else 1)
    db.path.unlink()
    for i in range(3):
        current = Library(tmp_path / f"restored{i}")
        assert current.import_file(out, LIBRARY) == [d.definition_id]
        (entry,) = current.entries()
        same(d, current.load(entry))
        assert current.attachment(entry) == pdf
        current.export(out)
        with ZipFile(out) as z:
            assert json.loads(z.read("manifest.json"))["schema"] == 3
            assert b"generation" not in z.read("index/0.json")
        current.path.unlink()


def test_blocks_and_zip64_offsets(tmp_path: Path) -> None:
    db = Library(tmp_path / "data")
    with db._connection(write=True) as con:
        for i in range(archive.BLOCK + 1):
            db._save(con, DriverDefinition(model=str(i)), None)
    out = tmp_path / "large.lssl"
    with patch("zipfile.ZIP64_LIMIT", 100000):
        db.export(out)
    with ZipFile(out) as z:
        assert len(json.loads(z.read("manifest.json"))["blocks"]) == 2
        assert any(info.extra for info in z.infolist())
    copy = Library(tmp_path / "dest")
    assert set(copy.import_file(out, LIBRARY)) == {e.id for e in db.entries()}


def test_merge_and_replace(tmp_path: Path) -> None:
    db, out, d = sample(tmp_path)
    (first,) = db.entries()
    session = ProjectSession()
    uid = session.add_from_library(d)
    (duplicate,) = db.import_file(out, LIBRARY)
    assert duplicate != first.id and db.attachment(first) == PDF
    assert not list(tmp_path.glob("*.bak"))
    other = next(e for e in db.entries() if e.id == duplicate)
    same(d, db.load(other))
    assert db.attachment(other) == PDF
    staged = db.stage(out, tmp_path)
    expected = db.inventory()
    db.apply_library(staged, replace_existing=expected)
    (current,) = db.entries()
    assert first.id == current.id and first.revision == current.revision == 1
    assert first.generation != current.generation and db.attachment(current) == PDF
    same(d, db.load(current))
    same(d, session.project.get_driver(uid).definition)
    with pytest.raises(LibraryConflict):
        db.save(d, first)
    with pytest.raises(LibraryConflict):
        db.delete(first)
    assert db.last_backup
    previous = Library(db.last_backup)
    assert previous.inventory() == expected
    same(d, previous.load(first))
    assert previous.attachment(first) == PDF


@pytest.mark.parametrize(
    "problem",
    ["version", "missing", "extra", "bad_hash", "truncated", "duplicate", "encoding"],
)
def test_failed_staging(tmp_path: Path, problem: str) -> None:
    db, out, d = sample(tmp_path)
    original = db.entries()
    with ZipFile(out) as z:
        members = {n: z.read(n) for n in z.namelist()}
    manifest = json.loads(members["manifest.json"])
    if problem == "version":
        manifest["schema"] = 99
    elif problem == "missing":
        del members["datasheets/0.pdf"]
    elif problem == "extra":
        members["../unknown"] = b""
    elif problem == "bad_hash":
        members["datasheets/0.pdf"] = sample_pdf(8)
    elif problem == "duplicate":
        index = json.loads(members["index/0.json"])
        index["drivers"] *= 2
        members["drivers/1.lssd"] = members["drivers/0.lssd"]
        members["datasheets/1.pdf"] = PDF.data
        manifest["count"] = 2
        members["index/0.json"] = json.dumps(index).encode()
        manifest["blocks"] = [sha256(members["index/0.json"]).hexdigest()]
    members["manifest.json"] = json.dumps(manifest).encode()
    with ZipFile(out, "w", compression=8 if problem == "encoding" else 0) as z:
        for n, b in members.items():
            z.writestr(n, b)
    if problem == "truncated":
        out.write_bytes(out.read_bytes()[:-20])
    with pytest.raises(PersistenceError):
        db.import_file(out, LIBRARY)
    assert original == db.entries() and db.attachment(original[0]) == PDF
    same(d, db.load(original[0]))


def test_concurrent_change_before_confirmation(tmp_path: Path) -> None:
    db, out, d = sample(tmp_path)
    stage = db.stage(out, tmp_path)
    inventory = db.inventory()
    other = Library(db.path)
    other.save(replace(d, notes="Latest"), other.entries()[0])
    with pytest.raises(PersistenceError, match="changed"):
        db.apply_library(stage, replace_existing=inventory)
    assert db.load(db.entries()[0]).notes == "Latest" and not db.last_backup


@pytest.mark.parametrize(
    "where",
    [
        "Creating recovery backup",
        "Verifying recovery backup",
        "Replacing drivers",
        "Importing drivers",
        "Finishing import",
    ],
)
def test_cancel_replacement(tmp_path: Path, where: str) -> None:
    db, out, d = sample(tmp_path)
    stage = db.stage(out, tmp_path)
    db.save(DriverDefinition(notes="Retain"))
    original = db.entries()

    def cancel(label: str, done: int, total: int) -> None:
        if label == where:
            raise archive.Cancelled()

    with pytest.raises(archive.Cancelled):
        db.apply_library(stage, replace_existing=db.inventory(), progress=cancel)
    assert original == db.entries()
    entry = next(e for e in original if e.id == d.definition_id)
    same(d, db.load(entry))
    assert db.attachment(entry) == PDF
    if db.last_backup:
        assert Library(db.last_backup).entries() == original


def test_write_and_backup_failures(tmp_path: Path) -> None:
    db, out, d = sample(tmp_path)
    stage = db.stage(out, tmp_path)
    original = db.inventory()
    saved = out.read_bytes()
    with patch.object(shutil, "disk_usage", return_value=SimpleNamespace(free=0)):
        with pytest.raises(PersistenceError, match="space"):
            db.export(out)
        with pytest.raises(PersistenceError, match="space"):
            db.apply_library(stage, replace_existing=original)
    with (
        patch("os.fsync", side_effect=OSError("interrupted")),
        pytest.raises(PersistenceError),
    ):
        db.export(out)
    assert out.read_bytes() == saved and not list(tmp_path.glob(".lss-*"))
    with (
        patch.object(db, "_backup", side_effect=OSError("disk full")),
        pytest.raises(PersistenceError),
    ):
        db.apply_library(stage, replace_existing=original)
    with closing(sqlite3.connect(db.path)) as conn:
        conn.execute(
            "CREATE TRIGGER reject BEFORE INSERT ON drivers "
            "BEGIN SELECT RAISE(ABORT,'write failure'); END"
        )
    with pytest.raises(PersistenceError, match="write failure"):
        db.apply_library(stage, replace_existing=original)
    assert db.last_backup and Library(db.last_backup).inventory() == original
    assert db.inventory() == original and db.attachment(db.entries()[0]) == PDF


def test_ui_draft_and_mode(qtbot: QtBot, tmp_path: Path) -> None:
    db, out, d = sample(tmp_path)
    c = DriverLibrary(db, LIGHT)
    qtbot.addWidget(c)
    c.show()
    c.form.notes.setPlainText("Unsaved")
    c.form.sources_panel.change = PDF
    original = c.entry

    def choose(mode: ui.ImportMode) -> int:
        assert mode.merge.isChecked()
        mode.replace.click()
        return 1

    with (
        patch.object(QFileDialog, "getOpenFileName", return_value=(str(out), "")),
        patch.object(QMessageBox, "information"),
    ):
        with patch.object(ui.ImportMode, "exec", return_value=0):
            c.exchange(True, True)
        with (
            patch.object(ui.ImportMode, "exec", choose),
            patch.object(ui, "confirm_replace", return_value=False),
        ):
            c.exchange(True, True)
        assert (
            db.entries() == [original]
            and c.dirty
            and c.form.notes.toPlainText() == "Unsaved"
        )
        assert not db.last_backup and c.form.sources_panel.change == PDF
        with patch.object(ui.ImportMode, "exec", return_value=1):
            c.exchange(True, True)
        assert len(db.entries()) == 2 and c.entry == original and c.dirty
        assert c.form.notes.toPlainText() == "Unsaved"
        with (
            patch.object(ui.ImportMode, "exec", choose),
            patch.object(ui, "confirm_replace", return_value=True),
        ):
            c.exchange(True, True)
        assert len(db.entries()) == 1 and not c.dirty and c.entry != original
        same(d, c.draft)


def test_progress_cancel(qtbot: QtBot, tmp_path: Path) -> None:
    import time

    c = DriverLibrary(Library(tmp_path / "db"), LIGHT)
    qtbot.addWidget(c)
    c.show()

    def work(progress: archive.Progress) -> None:
        for i in range(300):
            progress("Checking", i, 300)
            time.sleep(0.01)

    def cancel() -> None:
        dialog = QApplication.activeModalWidget()
        assert isinstance(dialog, QProgressDialog) and dialog.isEnabled()
        dialog.close()

    QTimer.singleShot(900, cancel)
    with pytest.raises(archive.Cancelled):
        ui.run(c, work)
    assert c.isEnabled()


def test_rejected_backup_and_changed_staging(tmp_path: Path) -> None:
    db, out, _ = sample(tmp_path)
    stage = db.stage(out, tmp_path)
    original = db.inventory()

    def damage(label: str, done: int, total: int) -> None:
        if label == "Verifying recovery backup":
            (backup,) = tmp_path.glob("source.v3-*.bak")
            with closing(sqlite3.connect(backup)) as con:
                con.execute("PRAGMA user_version=9")

    with pytest.raises(PersistenceError, match="could not be verified"):
        db.apply_library(stage, replace_existing=original, progress=damage)
    assert db.inventory() == original and not list(tmp_path.glob("*.bak"))
    stage.delete(stage.entries()[0])
    with pytest.raises(PersistenceError, match="staged library changed"):
        db.apply_library(stage, replace_existing=original)
    assert db.inventory() == original and not db.last_backup


def test_cancel_export_and_merge(tmp_path: Path) -> None:
    db, out, _ = sample(tmp_path)
    existing = out.read_bytes()
    original = db.inventory()

    def stop(label: str, done: int, total: int) -> None:
        if label in ("Installing library", "Finishing import"):
            raise archive.Cancelled()

    with pytest.raises(archive.Cancelled):
        db.export(out, progress=stop)
    assert out.read_bytes() == existing and not list(tmp_path.glob(".lss-*"))
    with pytest.raises(archive.Cancelled):
        db.import_file(out, LIBRARY, progress=stop)
    assert db.inventory() == original and not db.last_backup


def test_empty_and_capacity(tmp_path: Path) -> None:
    db = Library(tmp_path / "data")
    out = tmp_path / "empty.lssl"
    db.export(out)
    assert not read_drivers(out.read_bytes(), LIBRARY)
    stage = db.stage(out, tmp_path)
    db.save(DriverDefinition())
    original = db.inventory()
    assert db.apply_library(stage) == [] and db.inventory() == original
    assert db.apply_library(stage, replace_existing=original) == []
    assert not db.entries() and db.last_backup
    assert Library(db.last_backup).inventory() == original
    with pytest.raises(PersistenceError, match="64 GiB"):
        archive.write_library(
            out, 1, archive.MAX_LIBRARY, [], lambda _: None, archive.quiet
        )


def test_edit_during_staging(qtbot: QtBot, tmp_path: Path) -> None:
    db, out, d = sample(tmp_path)
    editor = DriverLibrary(db, LIGHT)
    qtbot.addWidget(editor)
    editor.show()
    editor.form.notes.setPlainText("Local draft")
    stage = db.stage

    def concurrent(path: Path, folder: Path, progress: archive.Progress) -> Library:
        other = Library(db.path)
        other.save(replace(d, notes="Concurrent"), other.entries()[0])
        return stage(path, folder, progress)

    def choose_replace(mode: ui.ImportMode) -> int:
        mode.replace.click()
        return 1

    with (
        patch.object(QFileDialog, "getOpenFileName", return_value=(str(out), "")),
        patch.object(db, "stage", concurrent),
        patch.object(ui.ImportMode, "exec", choose_replace),
        patch.object(ui, "confirm_replace", side_effect=AssertionError),
        patch.object(editor, "_error") as warning,
    ):
        editor.exchange(True, True)
        warning.assert_called_once()
    assert db.load(db.entries()[0]).notes == "Concurrent" and not db.last_backup
    assert editor.dirty and editor.form.notes.toPlainText() == "Local draft"


def test_completed_progress_stops_delayed_show(qtbot: QtBot, tmp_path: Path) -> None:
    parent = DriverLibrary(Library(tmp_path / "db"), LIGHT)
    qtbot.addWidget(parent)
    parent.show()
    ui.run(parent, lambda report: None)
    # A nested ImportMode.exec() can defer deleteLater past Qt's show timer.
    for dialog in parent.findChildren(QProgressDialog):
        assert not dialog.isVisible()
        assert not any(timer.isActive() for timer in dialog.findChildren(QTimer))
    assert parent.isEnabled()
