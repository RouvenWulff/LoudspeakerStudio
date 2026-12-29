"""Check selective repainting and rebinding in Simulation."""

from pathlib import Path
from unittest.mock import patch

from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from simulation_examples import example
from test_enclosure_ui import window


def test_simulation_activation_refreshes_once(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    path = tmp_path / "click.lss"
    example(27).save(path)
    assert w.session.open_project(path)
    w.enclosure_button.click()
    e = w.enclosure
    e._select_design(0)
    rows = list(e.browser.rows.values())
    original = [row.icon(0).cacheKey() for row in rows]
    history = len(w.session.history.past)
    with patch.object(e, "refresh", wraps=e.refresh) as refresh:
        e.browser.activate(rows[1])
        assert refresh.call_count == 1
    assert len(w.session.history.past) == history
    assert e.designs.variant == e.designs.variants[1]
    assert e.graphs.traces and e.graphs.traces[1].result == e.live
    assert [row.icon(0).cacheKey() for row in rows] == original
    e.choose_color(e.designs.variants[1].id, "#901234")
    assert rows[1].icon(0).cacheKey() != original[1]
    assert rows[0].icon(0).cacheKey() == original[0]
    assert e.graphs.traces[1].ink == "#901234"
    w.session.undo()
    assert e.graphs.traces and not e.graphs.traces[1].ink


def test_tuning_reuse_rebinds_fields_and_history(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    path = tmp_path / "tuning.lss"
    example(27).save(path)
    assert w.session.open_project(path)
    w.enclosure_button.click()
    e = w.enclosure
    e._select_design(1)
    t = e.tuning
    reflex = t.panel
    target = t.inputs["target_hz"]
    assert float(target.text()) == 35
    t.advanced.click()
    assert t.loss_panel.isVisible()
    e._select_design(4)
    passive = t.panel
    assert reflex.isHidden() and passive.isVisible() and t.loss_panel.isVisible()
    assert "added_kg" in t.inputs and "target_hz" not in t.inputs
    t.advanced.click()
    for _ in range(3):
        e._select_design(3)
        QApplication.processEvents()
        assert t.panel is reflex and t.inputs["target_hz"] is target
        assert float(target.text()) == 30 and t.loss_panel.isHidden()
        assert passive.isHidden() and not target.isUndoAvailable()
        e._select_design(4)
        assert t.panel is passive and t.loss_panel.isHidden()
    e._select_design(1)
    assert float(target.text()) == 35
    before = e.designs
    target.stepped.emit(1, False)
    assert e.designs.variants[1] != before.variants[1]
    assert e.designs.variants[3:] == before.variants[3:]
    after = e.designs
    w.session.undo()
    assert e.designs == before and float(target.text()) == 35
    w.session.redo()
    assert e.designs == after
