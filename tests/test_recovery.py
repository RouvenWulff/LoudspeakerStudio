"""Simulate interruption, competing instances and late writes in temporary storage."""

from pathlib import Path
from threading import Event
from unittest.mock import patch

import pytest
from pytestqt.qtbot import QtBot
from test_component_properties import show
from test_live_spatial import AX, fixture

from loudspeakerstudio.application import recovery
from loudspeakerstudio.application.project_files import save_project
from loudspeakerstudio.application.recovery import Journal
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import WorkspaceSimulation
from loudspeakerstudio.models import Project
from loudspeakerstudio.ui.recovery import Recovery


def test_atomic_fallback(tmp_path: Path) -> None:
    s = ProjectSession(fixture(1, [AX]))
    j = Journal(tmp_path / "session-a")
    for n in range(3):
        s.rename_project(str(n))
        j.write(s.state(), None)
    assert len(j.generations()) == 2
    latest, previous = j.generations()
    with (
        patch.object(recovery, "save_project", side_effect=OSError("disk full")),
        pytest.raises(OSError),
    ):
        j.write(s.state(), None)
    assert j.generations() == [latest, previous]
    with (
        patch.object(Path, "rename", side_effect=PermissionError),
        pytest.raises(PermissionError),
    ):
        j.write(s.state(), None)
    assert j.generations() == [latest, previous]
    (latest / "project.lss").write_bytes(b"partial")
    other = Journal(j.path)
    point = other.latest()
    assert point and point.state.project.name == "1"
    assert point.state.project.drivers[0].definition.acoustic_measurements
    other.write(s.state(), None)
    assert previous in other.generations()
    other.retire()
    assert not j.path.exists()


@pytest.mark.parametrize("named", [True, False])
def test_restart(qtbot: QtBot, tmp_path: Path, named: bool) -> None:
    s = ProjectSession(fixture(1, [AX]))
    original = tmp_path / "original.lss" if named else None
    if original:
        s.save(original)
    data = original.read_bytes() if original else None
    s.rename_project("Editing")
    s.set_reference()
    w = show(qtbot, s)
    r = Recovery(w, tmp_path)
    w.recovery = r
    r.tick()
    qtbot.waitUntil(lambda: r.job is None)
    assert r.journal
    path = r.journal.path
    r.tick()
    assert r.job is None and len(r.journal.generations()) == 1
    fresh = ProjectSession()
    other = show(qtbot, fresh)
    restart = Recovery(other, tmp_path)
    with patch.object(restart, "_offer", return_value="skip") as prompt:
        restart.startup()
        prompt.assert_not_called()
        r._release()
        restart.startup()
        prompt.assert_called_once()
    assert path.exists()
    with patch.object(restart, "_offer", return_value="recover"):
        restart.startup()
    other.recovery = restart
    assert fresh.modified and fresh.path is None and fresh.project.name == "Editing"
    assert fresh.reference is None and not fresh.history.past
    with pytest.raises(ValueError):
        fresh.save()
    fresh.save(tmp_path / "new.lss")
    assert not path.exists()
    if original:
        assert original.read_bytes() == data


def test_multiple_and_discard(qtbot: QtBot, tmp_path: Path) -> None:
    w = show(qtbot, ProjectSession())
    original = tmp_path / "missing.lss"
    for name in ("a", "b"):
        j = Journal(tmp_path / ("session-" + name))
        j.write(ProjectSession().state(), original)
    manager = Recovery(w, tmp_path)
    w.recovery = manager
    with (
        patch.object(manager, "_offer", side_effect=["open", "discard"]),
        patch("loudspeakerstudio.ui.recovery.QMessageBox.warning") as warning,
    ):
        manager.startup()
        warning.assert_called_once()
    assert (tmp_path / "session-a").exists() and not (tmp_path / "session-b").exists()


@pytest.mark.parametrize("close", [True, False])
def test_pending(qtbot: QtBot, tmp_path: Path, close: bool) -> None:
    s = ProjectSession()
    w = show(qtbot, s)
    r = Recovery(w, tmp_path)
    w.recovery = r
    s.rename_project("First")
    save = save_project
    started, release = Event(), Event()

    def hold(path: Path, p: Project, owner: WorkspaceSimulation) -> None:
        started.set()
        assert release.wait(5)
        save(path, p, owner)

    with patch.object(recovery, "save_project", hold):
        r.tick()
        try:
            qtbot.waitUntil(started.is_set)
            assert r.journal
            folder = r.journal.path
            s.rename_project("Second")
            if close:
                s.save(tmp_path / "saved.lss")
        finally:
            release.set()
        qtbot.waitUntil(lambda: r.job is None)
    if close:
        assert not folder.exists()
        return
    first = Journal(folder).latest()
    assert first and first.state.project.name == "First"
    r.tick()
    qtbot.waitUntil(lambda: r.job is None)
    latest = Journal(folder).latest()
    assert latest and latest.state.project.name == "Second"
    s.new_project()
    assert not folder.exists()
