"""Ownership boundaries for schematic views, session callbacks and spatial work."""

from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from PySide6.QtCore import QPoint
from pytestqt.qtbot import QtBot
from test_component_properties import show
from test_live_presentation import SEVEN, delayed
from test_live_spatial import fixture

from loudspeakerstudio.application.session import ProjectSession


def test_only_saved_versions_persist_views(qtbot: QtBot, tmp_path: Path) -> None:
    s = ProjectSession()
    w = show(qtbot, s)
    canvas = w.crossover.canvas
    view = canvas.view
    s.save(tmp_path / "design.lss")
    root = s.project.active_version.version_id

    def keys() -> set[str]:
        return {
            k for k in w.files.settings.allKeys() if k.startswith("schematic/views/")
        }

    saved = keys()
    assert len(saved) == 1
    for create in (s.duplicate_version, s.create_version) * 3:
        create()
        draft = s.project.active_version.version_id
        view.zoom(QPoint(80, 90), 1.5)
        scale = view.transform().m11()
        s.activate_version(root)
        assert keys() == saved
        s.activate_version(draft)
        assert view.transform().m11() == pytest.approx(scale)
        s.delete_version()
        assert set(canvas._views) == saved
        assert keys() == saved
    s.create_version()
    s.activate_version(root)
    s.save()
    assert len(keys()) == 2
    assert keys() == set(canvas._views)


def test_close_detaches_only_owned_callback(qtbot: QtBot) -> None:
    s = ProjectSession()
    w = show(qtbot, s)
    with patch.object(w.files, "approve", return_value=False):
        assert not w.close()
    assert s.on_change == w._refresh
    assert w.close()
    assert s.on_change is None
    s.new_project()
    other = show(qtbot, s)
    callback = Mock()
    s.on_change = callback
    assert other.close()
    assert s.on_change is callback


def test_close_releases_in_flight_publication(qtbot: QtBot) -> None:
    s = ProjectSession(fixture(2, SEVEN))
    with delayed() as entered:
        w = show(qtbot, s)
        assert entered.wait(5)
        live = w.results.live
        job = live.future
        assert job is not None
        assert w.close()
        assert live.closed and live.pending is None and live.future is None
    job.result(timeout=10)
    assert live.poll() is None
    assert w.results.snapshot is None
