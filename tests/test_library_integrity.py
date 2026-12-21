"""Preserve original field representations and safely retry PDF viewing."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from io import FileIO
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtGui import QDesktopServices
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox
from pytestqt.qtbot import QtBot
from test_datasheets import sample_pdf

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import DriverDefinition, ThieleSmallParameters
from loudspeakerstudio.models.specifications import Specifications
from loudspeakerstudio.persistence.datasheets import Datasheet
from loudspeakerstudio.persistence.library import DRIVER, Library
from loudspeakerstudio.ui import datasheets
from loudspeakerstudio.ui.appearance import LIGHT
from loudspeakerstudio.ui.datasheets import Sources
from loudspeakerstudio.ui.library import DriverLibrary


@pytest.mark.parametrize("category", [None, "", "Unclassified", "測定 Ω"])
def test_original_fields(qtbot: QtBot, tmp_path: Path, category: str | None) -> None:
    db = Library(tmp_path / "db")
    original = DriverDefinition(
        manufacturer="",
        model="Test\u00a0β",
        classification=category,
        notes="1\u00a0234 Ω\r\nMeasurement\u2028two\n三\rÅ\u2029😊",
        thiele_small=ThieleSmallParameters(),
        specifications=Specifications(datasheet_url="https://example.org/a"),
    )
    db.save(original)
    c = DriverLibrary(db, LIGHT)
    qtbot.addWidget(c)
    assert c.save() and c.entry and db.load(c.entry) == original
    f = c.form
    QTest.keyClicks(f.lines["remarks"], "A")
    expected = replace(
        original, specifications=replace(original.specifications, remarks="A")
    )
    assert c.save() and db.load(c.entry) == expected
    QTest.keyClicks(f.lines["depth_m"], "81")
    expected = replace(
        expected, specifications=replace(expected.specifications, depth_m=0.081)
    )
    assert c.save() and db.load(c.entry) == expected
    c.duplicate()
    assert c.entry and c.entry.id != expected.definition_id
    duplicate = replace(expected, definition_id=c.entry.id)
    assert db.load(c.entry) == duplicate
    saved = tmp_path / "copy.lssd"
    db.export(saved, c.entry)
    other = Library(tmp_path / "other.db")
    other.import_file(saved, DRIVER)
    stored = other.load(other.entries()[0])
    assert stored == duplicate
    session = ProjectSession()
    uid = session.add_from_library(stored)
    project = tmp_path / "project.lss"
    session.save(project)
    session.open_project(project)
    copy = session.project.get_driver(uid).definition
    assert copy == replace(stored, definition_id=copy.definition_id)
    f.notes.setPlainText("New\u00a0Ω\n測定")
    f.category.setCurrentText("Woofer")
    assert c.save()
    assert db.load(c.entry) == replace(
        duplicate, notes="New\u00a0Ω\n測定", classification="Woofer"
    )
    f.notes.clear()
    f.category.setCurrentIndex(0)
    f.lines["model"].clear()
    f.sources_panel.url.clear()
    assert c.save()
    assert db.load(c.entry) == replace(
        duplicate,
        notes=None,
        classification=None,
        model=None,
        specifications=replace(duplicate.specifications, datasheet_url=""),
    )


@pytest.mark.parametrize("missing", [None, ""])
def test_empty_notes(qtbot: QtBot, tmp_path: Path, missing: str | None) -> None:
    db = Library(tmp_path / "db")
    d = DriverDefinition(notes=missing, manufacturer=missing, model=missing)
    db.save(d)
    c = DriverLibrary(db, LIGHT)
    qtbot.addWidget(c)
    assert c.save() and c.entry and db.load(c.entry) == d


@pytest.mark.parametrize(
    "failure", ["interrupt", "short", "close", "busy", "unreadable"]
)
def test_retry_pdf(qtbot: QtBot, tmp_path: Path, failure: str) -> None:
    panel = Sources(Library(tmp_path / "db"))
    qtbot.addWidget(panel)
    pdf = Datasheet("data.pdf", sample_pdf())
    panel.change = pdf

    @contextmanager
    def broken(path: Path, mode: str) -> Iterator[Mock]:
        with FileIO(path, mode) as stream:

            def write(data: bytes) -> int | None:
                if failure == "close":
                    return stream.write(data)
                size = stream.write(data[:7])
                if failure == "interrupt":
                    raise OSError("interrupted")
                return size

            wrapper = Mock(wraps=stream)
            wrapper.write.side_effect = write
            yield wrapper
        if failure == "close":
            raise OSError("could not close")

    with (
        patch.object(QDesktopServices, "openUrl", return_value=True) as launch,
        patch.object(QMessageBox, "warning") as warning,
    ):
        with patch.object(datasheets, "FileIO", broken):
            if failure == "busy":
                with patch.object(Path, "unlink", side_effect=PermissionError):
                    panel._open()
            elif failure == "unreadable":
                with patch.object(
                    datasheets.ViewerCopies, "_read", side_effect=PermissionError
                ):
                    panel._open()
            else:
                panel._open()
        launch.assert_not_called()
        warning.assert_called_once()
        assert panel.viewer
        assert len(list(panel.viewer.directory.iterdir())) == int(
            failure in ("busy", "unreadable")
        )
        panel._open()
        launch.assert_called_once()
        path = Path(launch.call_args.args[0].toLocalFile())
        assert path.read_bytes() == pdf.data
        assert list(panel.viewer.directory.iterdir()) == [path]


@pytest.mark.parametrize("replace_file", [True, False])
def test_protect_external_files(
    qtbot: QtBot, tmp_path: Path, replace_file: bool
) -> None:
    panel = Sources(Library(tmp_path / "db"))
    pdf = Datasheet("data.pdf", sample_pdf())
    panel.change = pdf
    with (
        patch.object(QDesktopServices, "openUrl", return_value=True) as launch,
        patch.object(QMessageBox, "warning") as warning,
    ):
        panel._open()
        path = Path(launch.call_args.args[0].toLocalFile())
        foreign = path.parent / "other"
        foreign.write_bytes(b"untouched")
        if replace_file:
            replacement = path.with_suffix(".new")
            replacement.write_bytes(pdf.data)
            replacement.replace(path)
        else:
            path.write_bytes(b"x" * len(pdf.data))
        expected = path.read_bytes()
        panel._open()
        launch.assert_called_once()
        warning.assert_called_once()
        panel.deleteLater()
        QCoreApplication.sendPostedEvents(panel, QEvent.Type.DeferredDelete)
        assert path.read_bytes() == expected and foreign.read_bytes() == b"untouched"
        path.unlink()
        foreign.unlink()
        path.parent.rmdir()


def test_busy_eviction(qtbot: QtBot, tmp_path: Path) -> None:
    panel = Sources(Library(tmp_path / "db"))
    with (
        patch.object(QDesktopServices, "openUrl", return_value=True) as launch,
        patch.object(QMessageBox, "warning") as warning,
    ):
        for i in range(8):
            panel.change = Datasheet("data.pdf", sample_pdf(i))
            panel._open()
        first = Path(launch.call_args_list[0].args[0].toLocalFile())
        panel.change = Datasheet("next.pdf", sample_pdf(9))
        with patch.object(Path, "unlink", side_effect=PermissionError):
            panel._open()
        warning.assert_called_once()
        assert first.exists() and launch.call_count == 8
        panel._open()
        assert not first.exists() and launch.call_count == 9
        assert len(list(first.parent.iterdir())) == 8
        panel.deleteLater()
        QCoreApplication.sendPostedEvents(panel, QEvent.Type.DeferredDelete)
        assert not first.parent.exists()
