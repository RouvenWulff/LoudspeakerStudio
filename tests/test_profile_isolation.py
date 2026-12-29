"""Default UI destinations must remain inside this test's private directory."""

from pathlib import Path

import pytest
from PySide6.QtCore import QSettings
from pytestqt.qtbot import QtBot

from loudspeakerstudio.ui import inspection, library, project_actions, recovery, support


def test_disposable_window_profile(qtbot: QtBot, tmp_path: Path) -> None:
    for module in (project_actions, inspection):
        store = module.QSettings("LoudspeakerStudio", "LoudspeakerStudio")
        assert store.format() == QSettings.Format.IniFormat
        assert not store.fallbacksEnabled()
        assert Path(store.fileName()).resolve() == tmp_path.resolve() / "local.ini"
    for path in (library.database_path(), recovery.directory(), support.directory()):
        assert path.resolve().is_relative_to(tmp_path.resolve())


def test_settings_alias_rejected(qtbot: QtBot, tmp_path: Path) -> None:
    target = tmp_path / "other.ini"
    target.write_bytes(b"untouched")
    try:
        (tmp_path / "local.ini").hardlink_to(target)
    except OSError:
        pytest.skip("This file system does not support hard links")
    for module in (project_actions, inspection):
        with pytest.raises(RuntimeError, match="Unsafe test settings"):
            module.QSettings("LoudspeakerStudio", "LoudspeakerStudio")
    assert target.read_bytes() == b"untouched"
