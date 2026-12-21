"""Driver Library version boundaries, attachments, and explicit upgrades."""

import json
import sqlite3
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import pytest
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtGui import QDesktopServices
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog, QMessageBox
from pytestqt.qtbot import QtBot

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import DriverDefinition
from loudspeakerstudio.models.specifications import Specifications
from loudspeakerstudio.persistence import PersistenceError
from loudspeakerstudio.persistence.datasheets import MAX_PDF, Datasheet
from loudspeakerstudio.persistence.library import DRIVER, LIBRARY, Library
from loudspeakerstudio.persistence.project import needs_upgrade
from loudspeakerstudio.ui.appearance import LIGHT
from loudspeakerstudio.ui.datasheets import Sources, supported_url
from loudspeakerstudio.ui.library import DriverLibrary
from loudspeakerstudio.ui.main_window import MainWindow


def sample_pdf(extra: int = 0) -> bytes:
    """One blank page with byte-accurate PDF offsets."""
    data = b"%PDF-1.4\n%" + b"x" * extra + b"\n"
    offsets = []
    for i, body in enumerate(
        (
            "/Type /Catalog /Pages 2 0 R",
            "/Type /Pages /Count 1 /Kids [3 0 R]",
            "/Type /Page /Parent 2 0 R /MediaBox [0 0 300 300]",
        ),
        1,
    ):
        offsets.append(len(data))
        data += f"{i} 0 obj\n<< {body} >>\nendobj\n".encode()
    xref = len(data)
    data += b"xref\n0 4\n0000000000 65535 f \n"
    data += b"".join(f"{n:010d} 00000 n \n".encode() for n in offsets)
    return (
        data
        + f"trailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )


def test_migration_and_recovery(tmp_path: Path) -> None:
    path = tmp_path / "v1.db"
    db = Library(path)
    d = DriverDefinition(
        model="One",
        specifications=Specifications(holes=8, bolt_circle_m=0.2, hole_m=0.005),
    )
    db.save(d)
    old = tmp_path / "v1.lssd"
    db.export(old, db.entries()[0])
    with ZipFile(old) as z:
        assert json.loads(z.read("manifest.json"))["schema"] == 1
    with sqlite3.connect(path) as con:
        con.execute("DROP INDEX driver_generation")
        con.execute("ALTER TABLE drivers DROP COLUMN generation")
        con.execute("DROP TABLE datasheets")
        con.execute("PRAGMA user_version=1")
    con.close()
    original = path.read_bytes()
    with (
        patch.object(Library, "_backup", side_effect=OSError("disk full")),
        pytest.raises(PersistenceError),
    ):
        Library(path)
    assert path.read_bytes() == original

    def interrupt(db: sqlite3.Connection) -> None:
        db.execute("CREATE TABLE partial(x)")
        db.execute("PRAGMA user_version=2")
        raise sqlite3.OperationalError("interrupted")

    with (
        patch.object(Library, "_migrate", side_effect=interrupt),
        pytest.raises(PersistenceError),
    ):
        Library(path)
    assert path.read_bytes() == original
    db = Library(path)
    for copy in [path, *tmp_path.glob("*.bak")]:
        with sqlite3.connect(copy) as con:
            assert con.execute("PRAGMA user_version").fetchone() == (
                3 if copy == path else 1,
            )
            assert con.execute("SELECT model FROM drivers").fetchall() == [("One",)]
        con.close()
    assert len(list(tmp_path.glob("*.bak"))) == 2
    db.import_file(old, DRIVER)
    assert len(db.entries()) == 2
    for entry in db.entries():
        assert db.load(entry).specifications == d.specifications


@pytest.mark.parametrize("kind", [DRIVER, LIBRARY])
def test_pdf_transfer_and_corruption(tmp_path: Path, kind: str) -> None:
    db = Library(tmp_path / "one.db")
    pdf = Datasheet("woof.pdf", sample_pdf())
    d = DriverDefinition(model="A")
    db.save(d, pdf=pdf)
    db.save(replace(d, model="B"), db.entries()[0])
    (entry,) = db.entries()
    with patch.object(Library, "_pdf", side_effect=AssertionError):
        assert db.entries()[0].filename == pdf.name
        assert db.load(entry).model == "B"
    out = tmp_path / "transfer"
    db.export(out, entry if kind == DRIVER else None)
    other = Library(tmp_path / "two.db")
    other.import_file(out, kind)
    before = other.entries()
    assert other.attachment(before[0]) == pdf
    with ZipFile(out) as z:
        data = {name: z.read(name) for name in z.namelist()}
    assert data["datasheets/0.pdf"] == pdf.data
    with ZipFile(out, "w") as z:
        for name, value in data.items():
            z.writestr(name, b"bad" if name.endswith(".pdf") else value)
    with pytest.raises(PersistenceError):
        other.import_file(out, kind)
    assert other.entries() == before
    with sqlite3.connect(other.path) as con:
        con.execute("UPDATE datasheets SET content=?", (sample_pdf(1),))
    con.close()
    with pytest.raises(PersistenceError):
        other.attachment(before[0])
    for raw in (
        b"",
        b"no",
        pdf.data[:-30],
        b"0" * (MAX_PDF + 1),
        b"%PDF-1.4\nstartxref\n0\n%%EOF",
    ):
        with pytest.raises(ValueError):
            Datasheet("bad.pdf", raw)
    with pytest.raises(ValueError):
        Datasheet("../file.pdf", pdf.data)


def test_attachment_controls(qtbot: QtBot, tmp_path: Path) -> None:
    db = Library(tmp_path / "test.db")
    legacy = Specifications(
        datasheet="/old/local/file.pdf", holes=8, bolt_circle_m=0.178, hole_m=0.006
    )
    db.save(DriverDefinition(specifications=legacy))
    c = DriverLibrary(db, LIGHT)
    qtbot.addWidget(c)
    c.show()
    c.edit()
    src = c.form.sources_panel
    assert src.reference.text() == legacy.datasheet and not src.url.text()
    assert not src.browse.isEnabled() and not src.open_pdf.isEnabled()
    file = tmp_path / "test.pdf"
    url = "https://example.org/details"
    with patch.object(QDesktopServices, "openUrl", return_value=True) as launch:
        QTest.keyClicks(src.url, url)
        for i in range(2):
            file.write_bytes(sample_pdf(i))
            with patch.object(
                QFileDialog, "getOpenFileName", return_value=(str(file), "")
            ):
                src.attach.click()
            file.unlink()
            assert c.dirty and c.save() and c.entry
            assert src.filename.toolTip() == file.name
            assert c.draft.specifications == replace(legacy, datasheet_url=url)
        launch.assert_not_called()
        src.browse.click()
        assert launch.call_args.args[0].toString() == url
        src.open_pdf.click()
        path = Path(launch.call_args.args[0].toLocalFile())
        assert path.suffix == ".pdf" and path.read_bytes() == sample_pdf(1)
    c.duplicate()
    with patch.object(
        QMessageBox, "question", return_value=QMessageBox.StandardButton.Cancel
    ):
        src.remove.click()
        assert not c.dirty
    with patch.object(
        QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes
    ):
        src.remove.click()
    assert c.save() and c.entry and not c.entry.filename
    reopened = Library(db.path)
    entries = reopened.entries()
    assert len(entries) == 2
    original = next(e for e in entries if e.filename)
    assert reopened.attachment(original) == Datasheet("test.pdf", sample_pdf(1))
    s = ProjectSession()
    uid = s.add_from_library(reopened.load(original))
    p = tmp_path / "copy.lss"
    s.save(p)
    assert b"%PDF" not in p.read_bytes()
    s.open_project(p)
    assert s.project.get_driver(uid).definition.specifications == replace(
        legacy, datasheet_url=url
    )
    db.save(DriverDefinition(specifications=Specifications(datasheet=url)))
    c.reload()
    src.load(Specifications(datasheet=url), None)
    assert src.url.text() == url and not src.reference.text()
    for bad in (
        "file:///tmp/x",
        "javascript:alert(1)",
        "data:,hello",
        "https://",
        "ftp://server",
        "https://a@b",
    ):
        assert not supported_url(bad)


def test_viewer_cleanup(qtbot: QtBot, tmp_path: Path) -> None:
    panel = Sources(Library(tmp_path / "test.db"))
    panel.change = Datasheet("view.pdf", sample_pdf())
    with patch.object(QDesktopServices, "openUrl", return_value=True) as launch:
        panel._open()
    path = Path(launch.call_args.args[0].toLocalFile())
    assert path.is_file()
    # The Python wrapper is still referenced when Qt destroys the panel.
    panel.deleteLater()
    QCoreApplication.sendPostedEvents(panel, QEvent.Type.DeferredDelete)
    assert not path.parent.exists()


def test_upgrade_guard(qtbot: QtBot, tmp_path: Path) -> None:
    s = ProjectSession()
    old = tmp_path / "legacy.lss"
    s.add_driver()
    s.save(old)
    s.open_project(old)
    w = MainWindow(s, library_path=tmp_path / "local.db")
    qtbot.addWidget(w, before_close_func=lambda _: s.new_project())
    w.show()
    before = old.read_bytes()
    assert not needs_upgrade(old, s.project)
    s.add_from_library(DriverDefinition(specifications=Specifications(nominal_ohm=8)))
    assert needs_upgrade(old, s.project)
    role = QMessageBox.ButtonRole
    with patch.object(w.files, "_upgrade", return_value=role.RejectRole):
        assert not w.files.save() and s.modified
    assert old.read_bytes() == before
    copy = tmp_path / "new.lss"
    with (
        patch.object(w.files, "_upgrade", return_value=role.AcceptRole),
        patch.object(w.files, "choose_save", side_effect=[None, copy]),
    ):
        assert not w.files.save()
        assert w.files.save() and s.path == copy and old.read_bytes() == before
    with (
        patch.object(w.files, "_upgrade", return_value=role.DestructiveRole) as ask,
        patch.object(w.files, "choose_save", return_value=old),
    ):
        assert w.files.save(choose=True)
        assert not needs_upgrade(old, s.project)
        assert w.files.save()
        ask.assert_called_once()
