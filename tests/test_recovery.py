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


@pytest.mark.parametrize(
    ("named", "migrated"), [(True, False), (False, False), (True, True)]
)
def test_restart(qtbot: QtBot, tmp_path: Path, named: bool, migrated: bool) -> None:
    s = ProjectSession(fixture(1, [AX]))
    original = tmp_path / "original.lss" if named else None
    if original:
        s.save(original)
    data = original.read_bytes() if original else None
    if migrated:
        s.geometry_original = original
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
    if original and migrated:
        assert fresh.geometry_original == original
        with pytest.raises(OSError, match="preserve the original"):
            fresh.save(original)
        assert original.read_bytes() == data
    fresh.save(tmp_path / "new.lss")
    assert fresh.geometry_original is None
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


def test_discard_on_close_cannot_resurrect(qtbot: QtBot, tmp_path: Path) -> None:
    """P-46. Use the actual window close and subsequent startup paths."""
    from PySide6.QtWidgets import QMessageBox

    s = ProjectSession(fixture(1, [AX]))
    original = tmp_path / "saved.lss"
    s.save(original)
    data = original.read_bytes()
    w = show(qtbot, s)
    r = Recovery(w, tmp_path)
    w.recovery = r
    s.rename_project("Discarded")
    r.tick()
    qtbot.waitUntil(lambda: r.job is None)
    assert r.journal and r.journal.latest()
    with patch.object(
        QMessageBox, "exec", return_value=QMessageBox.StandardButton.Discard
    ):
        assert w.close()
    assert original.read_bytes() == data
    fresh = show(qtbot, ProjectSession())
    manager = Recovery(fresh, tmp_path)
    fresh.recovery = manager
    with patch.object(manager, "_offer") as offer:
        manager.startup()
        offer.assert_not_called()
    assert not list(tmp_path.glob("session-*"))
    assert fresh.close()


@pytest.mark.parametrize("damage", ["missing", "truncated", "metadata", "invalid_path"])
def test_restart_after_interruption(qtbot: QtBot, tmp_path: Path, damage: str) -> None:
    """P-47 to P-49. Abandon a real lock and fall back after rotation."""
    import subprocess
    import sys

    state = ProjectSession(fixture(2, [AX]))
    state.duplicate_version()
    project = tmp_path / "Quelle ä.lss"
    state.save(project)
    initial = project.read_bytes()
    named = damage in ("missing", "metadata")
    subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            """
import os,sys
from pathlib import Path
from PySide6.QtCore import QCoreApplication, QLockFile
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.recovery import Journal
app=QCoreApplication([])
claim=QLockFile("session-interrupted.lock")
assert claim.tryLock(0)
s=ProjectSession()
s.open_project(Path(sys.argv[1]))
journal=Journal(Path("session-interrupted"))
for i in range(3):
    s.rename_project(str(i))
    journal.write(s.state(),s.path if sys.argv[2]=="named" else None)
os._exit(0)
""",
            str(project),
            "named" if named else "unnamed",
        ],
        cwd=tmp_path,
        check=True,
        timeout=30,
    )
    path = tmp_path / "session-interrupted"
    newest, older = Journal(path).generations()
    if damage == "missing":
        (newest / "project.lss").unlink()
    elif damage == "truncated":
        (newest / "project.lss").write_bytes(b"PK")
    elif damage == "metadata":
        (newest / "info.json").write_text("{")
    else:
        (newest / "info.json").write_text(
            '{"path":[],"time":"2026-01-01T00:00:00+00:00"}'
        )
    assert older.is_dir()
    s = ProjectSession()
    w = show(qtbot, s)
    manager = Recovery(w, tmp_path)
    with patch.object(manager, "_offer", return_value="recover") as prompt:
        manager.startup()
        assert prompt.call_args.args[0].original == (project if named else None)
    w.recovery = manager
    assert s.modified and s.path is None and s.project.name == "1"
    assert s.project.project_id == state.project.project_id
    assert s.project.crossover_versions == state.project.crossover_versions
    assert [d.driver_id for d in s.project.drivers] == [
        d.driver_id for d in state.project.drivers
    ]
    assert s.simulation.current.acoustic and s.simulation.current.acoustic.total
    with patch.object(w.files, "choose_save", return_value=None):
        assert not w.files.save() and s.modified and path.exists()
    with patch.object(w.files, "choose_save", return_value=tmp_path / "copy.lss"):
        assert w.files.save()
    assert project.read_bytes() == initial and not path.exists()
    assert w.close()


def test_corrupt_maximum_generation_preserves_fallback(tmp_path: Path) -> None:
    journal = Journal(tmp_path / "recovery")
    session = ProjectSession()
    journal.write(session.state(), None)
    (journal.path / ("9" * 16)).mkdir()
    session.rename_project("after")
    with pytest.raises(OSError, match="generation limit"):
        journal.write(session.state(), None)
    point = Journal(journal.path).latest()
    assert point and point.state.project.name != "after"
    assert len(list(journal.path.iterdir())) == 2


def test_recovery_rejects_unreadable_metadata(tmp_path: Path) -> None:
    journal = Journal(tmp_path / "recovery")
    session = ProjectSession()
    for original in (None, Path("relative.lss"), tmp_path / "invalid\x00.lss"):
        with pytest.raises(ValueError):
            journal.write(session.state(), original, migrated=True)
    assert not journal.path.exists()
