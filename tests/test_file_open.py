"""Desktop path dispatch, with real project and library workflows."""

import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import pytest
from PySide6.QtWidgets import QFileDialog, QMessageBox
from pytestqt.qtbot import QtBot
from test_driver_library import same
from test_library_exchange import sample

from loudspeakerstudio.__main__ import open_document
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.persistence.library import Library
from loudspeakerstudio.ui import library_exchange as exchange
from loudspeakerstudio.ui.main_window import MainWindow

BUTTON = QMessageBox.StandardButton


@pytest.fixture
def desktop(qtbot: QtBot, tmp_path: Path) -> MainWindow:
    window = MainWindow(library_path=tmp_path / "personal.sqlite3")
    qtbot.addWidget(window, before_close_func=lambda _: window.session.new_project())
    window.show()
    return window


def test_project_path_and_cancel(desktop: MainWindow, tmp_path: Path) -> None:
    target = tmp_path / "測定 & (Studio) %1 # Ä.LsS"
    other = ProjectSession()
    other.save(target)
    desktop.session.create_version()
    draft = desktop.session.project
    with patch.object(QMessageBox, "exec", return_value=int(BUTTON.Cancel)) as ask:
        open_document(desktop, [str(target)])
        ask.assert_called_once()
    assert desktop.session.project is draft and desktop.session.modified
    desktop.session.new_project()
    with patch.object(QFileDialog, "getOpenFileName", side_effect=AssertionError):
        open_document(desktop, [str(target)])
    assert desktop.session.path == target and desktop.session.project == other.project
    assert desktop.library is None


def test_driver_confirmation_and_library_safety(
    desktop: MainWindow, tmp_path: Path
) -> None:
    src, archive, driver = sample(tmp_path)
    single = tmp_path / "S & Ω %.LsSd"
    src.export(single, src.entries()[0])
    with patch.object(QMessageBox, "question", return_value=BUTTON.Cancel):
        open_document(desktop, [str(single)])
    assert desktop.library_path and not desktop.library_path.exists()
    with (
        patch.object(QFileDialog, "getOpenFileName", side_effect=AssertionError),
        patch.object(QMessageBox, "question", return_value=BUTTON.Yes),
        patch.object(QMessageBox, "information"),
    ):
        open_document(desktop, [str(single)])
        ui = desktop.library
        assert ui is not None
        store = ui.store
        (entry,) = store.entries()
        same(driver, store.load(entry))
        assert store.attachment(entry) == src.attachment(src.entries()[0])
        ui.form.notes.setPlainText("Unsaved")
        with patch.object(exchange.ImportMode, "exec", return_value=0):
            open_document(desktop, [str(archive)])
        assert ui.dirty and ui.form.notes.toPlainText() == "Unsaved"

        def choose_replace(mode: exchange.ImportMode) -> int:
            assert mode.merge.isChecked()
            mode.replace.click()
            return 1

        with (
            patch.object(exchange.ImportMode, "exec", choose_replace),
            patch.object(exchange, "confirm_replace", return_value=False) as confirm,
        ):
            open_document(desktop, [str(archive)])
            confirm.assert_called_once_with(ui, 1, 1, True)
        assert store.entries() == [entry] and not store.last_backup and ui.dirty
        with patch.object(exchange.ImportMode, "exec", return_value=1):
            open_document(desktop, [str(archive)])
        assert len(store.entries()) == 2 and ui.dirty
        assert (
            ui.form.notes.toPlainText() == "Unsaved"
            and store.load(entry).notes == driver.notes
        )
        ui.discard()


def test_rejected_requests(desktop: MainWindow, tmp_path: Path) -> None:
    with patch.object(QMessageBox, "warning") as warn:
        for i, args in enumerate(
            [
                [],
                ["x.lss", "y.lss"],
                ["--style"],
                ["missing.lssl"],
                [str(tmp_path / "unknown.exe")],
            ],
            1,
        ):
            open_document(desktop, args)
            assert warn.call_count == i
        with patch.object(Path, "is_file", side_effect=PermissionError):
            open_document(desktop, ["denied.lssl"])
        assert warn.call_count == 6
    assert desktop.library is None and not desktop.session.modified


@pytest.mark.parametrize("ext", [".lss", ".lssd", ".lssl"])
def test_damage_and_unsupported(desktop: MainWindow, tmp_path: Path, ext: str) -> None:
    src, _, _ = sample(tmp_path)
    assert desktop.library_path
    db = Library(desktop.library_path)
    db.save(src.load(src.entries()[0]))
    before = db.inventory()
    project = desktop.session.project
    path = tmp_path / ("Unreadable" + ext)
    path.write_bytes(b"broken")
    with (
        patch.object(QMessageBox, "exec", return_value=int(BUTTON.Cancel)) as error,
        patch.object(QMessageBox, "warning") as warning,
        patch.object(QMessageBox, "question", return_value=BUTTON.Yes),
        patch.object(exchange.ImportMode, "exec", side_effect=AssertionError),
    ):
        open_document(desktop, [str(path)])
        with ZipFile(path, "w") as file:
            formats = {
                ".lss": "LoudspeakerStudio",
                ".lssd": "LoudspeakerStudio Driver",
                ".lssl": "LoudspeakerStudio Library",
            }
            manifest = {"format": formats[ext], "schema": 999}
            if ext == ".lssd":
                manifest["sha256"] = "0" * 64
            file.writestr("manifest.json", json.dumps(manifest))
        open_document(desktop, [str(path)])
        assert (error if ext == ".lss" else warning).call_count == 2
    assert db.inventory() == before and desktop.session.project is project


def test_actual_command_line(tmp_path: Path) -> None:
    path = tmp_path / "Ä 100% & # 驱动器.lss"
    ProjectSession().save(path)
    program = """
import runpy, sys
from pathlib import Path
from PySide6.QtCore import QSettings, QTimer
from PySide6.QtWidgets import QApplication
from loudspeakerstudio.ui import project_actions, recovery, support
from loudspeakerstudio.ui.main_window import MainWindow
project_actions.QSettings=lambda *_: QSettings("test.ini", QSettings.Format.IniFormat)
support.directory=lambda: Path.cwd()/"logs"
recovery.directory=lambda: Path.cwd()/"recovery"
recovery.Recovery.startup=lambda self: sys.exit(9)
app=QApplication([])
def check():
    window, = [w for w in app.topLevelWidgets() if isinstance(w, MainWindow)]
    if window.session.path is None:
        QTimer.singleShot(100,check)
    elif window.session.path == Path(sys.argv[1]) and window.close():
        app.exit(0)
    else:
        app.exit(2)
QTimer.singleShot(100,check)
QTimer.singleShot(15000,lambda:app.exit(3))
runpy.run_module("loudspeakerstudio",run_name="__main__")
"""
    subprocess.run(
        [sys.executable, "-I", "-c", program, str(path)],
        cwd=tmp_path,
        check=True,
        timeout=45,
        env={**os.environ, "QT_QPA_PLATFORM": "offscreen"},
    )
