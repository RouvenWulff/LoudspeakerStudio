"""Production selection, menu, latest-result, export and editing integration."""

from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from numpy.testing import assert_array_equal
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMenu
from pytestqt.qtbot import QtBot
from test_component_properties import wheel
from test_export_selection import ready
from test_wheel_frames import current, drain, wired

from loudspeakerstudio.application.component_fields import component
from loudspeakerstudio.application.tolerance import Analysis
from loudspeakerstudio.models import Inductor
from loudspeakerstudio.ui.arrangements import Arrangement
from loudspeakerstudio.ui.diagram_layout import Kind, Position
from loudspeakerstudio.ui.graphics_dialog import GraphicsDialog
from loudspeakerstudio.ui.tolerance_menu import Options, ToleranceButton


def command(menu: QMenu, label: str) -> None:
    next(a for a in menu.actions() if a.text() == label).trigger()


def test_endpoint_menu_and_final_wheel_revision(qtbot: QtBot) -> None:
    w = wired(qtbot)
    w.diagrams.arrange(Arrangement.SINGLE)
    t = w.results.tolerances
    s = w.session
    uid = next(iter(w.crossover.canvas.view.selected()))
    assert not t.busy and not t.options.shown
    before = s.simulation.current.acoustic
    with patch.object(t.jobs, "request") as disabled:
        s.edit_component(uid, "tolerance_percent", "5")
        assert s.simulation.current.acoustic is before
        disabled.assert_not_called()
    button = w.results.spl.findChild(ToleranceButton)
    assert button
    button.populate()
    scope = next(a.menu() for a in button.menu().actions() if a.text() == "Scope")
    assert isinstance(scope, QMenu)
    command(scope, "Selected component")
    button.populate()
    assert "Distribution" not in [a.text() for a in button.menu().actions()]
    command(button.menu(), "Show tolerances")
    drain(qtbot, w)
    assert t.options.selected and t.options.shown
    assert len(t.curves) == 2 and all(c.dashed and c.band for c in t.curves)
    assert "−5%" in t.curves[0].name and "+5%" in t.curves[1].name
    assert any(c.total and "nominal" in c.name for c in t.decorate([]))
    port = w.crossover.canvas.view.viewport()
    for step in (1, 1, -1, 1, 1, -1):
        wheel(port, step * 120)
    drain(qtbot, w)
    current(w)
    ref = Analysis(s.project, s.simulation)
    for result, expected in zip(t.curves, ref.endpoints(uid), strict=True):
        assert_array_equal(result.magnitude, expected)
    w.crossover.canvas.view.clear_selection()
    drain(qtbot, w)
    assert not t.curves and t.band_issue
    t.configure(Options())
    assert not any(indicator.waiting for indicator in t.labels.values())


def test_rank_and_monte_carlo_share_window_but_not_curve_visibility(
    qtbot: QtBot,
) -> None:
    w = wired(qtbot)
    w.diagrams.arrange(Arrangement.TWO)
    w.diagrams.select(Position.TOP_RIGHT, Kind.SENSITIVITY)
    t = w.results.tolerances
    s = w.session
    uid = next(iter(w.crossover.canvas.view.selected()))
    s.edit_component(uid, "tolerance_percent", "5")
    t.configure(Options(shown=True, samples=100))
    drain(qtbot, w)
    assert not t.error and t.data.samples and t.data.rows
    saved = t.data.samples
    assert t.data.envelope
    assert_array_equal(t.data.envelope.lower, saved.display(95).lower)
    assert all(c.band for c in t.curves)
    with patch.object(Analysis, "monte_carlo", side_effect=AssertionError):
        for display in (50, 100, 0, 95):
            t.configure(replace(t.options, display=display))
            drain(qtbot, w)
            assert t.data.samples is saved
            assert len(t.curves) == (24 if display == 0 else 2)
    assert s.simulation.current.acoustic
    dialog = GraphicsDialog(w)
    dialog.open()
    dialog.content.setCurrentIndex(2)
    charts = ready(qtbot, dialog).options.charts
    assert len(charts) == 2
    assert all(x.traces for x in charts)
    dialog.reject()
    t.configure(replace(t.options, seed=89, samples=10000))
    assert t.busy
    wheel(w.crossover.canvas.view.viewport())
    t.configure(replace(t.options, monte=False))
    drain(qtbot, w)
    expected = Analysis(s.project, s.simulation).limits()
    assert not t.preview and not t.error and t.data.envelope and t.data.samples is None
    assert_array_equal(t.data.envelope.lower, expected[0])
    assert_array_equal(t.data.envelope.upper, expected[1])
    assert not t.jobs.running and not t.jobs.pending
    keep = t.options
    original = s.project.active_version.version_id
    s.duplicate_version()
    drain(qtbot, w)
    assert not t.options.shown
    s.activate_version(original)
    drain(qtbot, w)
    assert t.options == keep
    assert t.data.envelope is not None
    s.new_project()
    w.close()
    assert t.jobs.closed


def test_analysis_follows_reopened_project_and_undo(
    qtbot: QtBot, tmp_path: Path
) -> None:
    w = wired(qtbot)
    s = w.session
    w.diagrams.arrange(Arrangement.SINGLE)
    t = w.results.tolerances
    uid = next(iter(w.crossover.canvas.view.selected()))
    s.edit_component(uid, "tolerance_percent", "5")
    cfg = Options(shown=True, samples=100, seed=82)
    t.configure(cfg)
    drain(qtbot, w)
    assert t.data.samples
    saved = t.data.samples.levels
    path = tmp_path / "Tolerances.lss"
    s.save(path)
    s.edit_component(uid, "tolerance_percent", "1")
    s.undo()
    drain(qtbot, w)
    assert t.data.samples
    assert_array_equal(saved, t.data.samples.levels)
    s.redo()
    drain(qtbot, w)
    assert t.data.samples
    assert (saved != t.data.samples.levels).any()
    w.drivers_button.click()
    assert not t.busy and not t.data.samples
    s.new_project()
    w.workspace.click()
    drain(qtbot, w)
    assert not t.options.shown
    assert s.open_project(path)
    drain(qtbot, w)
    assert t.options == cfg and not s.modified
    assert t.data.samples
    assert_array_equal(saved, t.data.samples.levels)
    w.close()


def test_copy_passive_uses_independent_identity_and_frozen_spec(qtbot: QtBot) -> None:
    w = wired(qtbot)
    s = w.session
    view = w.crossover.canvas.view
    uid = next(iter(view.selected()))
    s.edit_component(uid, "tolerance_percent", "5")
    view.setFocus()
    qtbot.waitUntil(view.hasFocus)
    original = component(s.project.active_version, uid)
    assert isinstance(original, Inductor)
    QTest.keyClick(view, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
    s.edit_component(uid, "tolerance_percent", "1")
    view.setFocus()
    QTest.keyClick(view, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
    assert view.template == original
    view.pointer = QPoint(15, 15)
    view.place()
    new = next(iter(view.selected()))
    copy = component(s.project.active_version, new)
    assert isinstance(copy, Inductor) and new != uid
    assert copy.reference != original.reference
    assert copy.tolerance_percent == 5 and copy.inductance_h == original.inductance_h
    assert copy.dcr_ohm == original.dcr_ohm and copy.coil == original.coil
    assert copy.positive_node_id is None and copy.negative_node_id is None
    s.undo()
    assert new not in w.crossover.canvas.symbols
    s.redo()
    assert component(s.project.active_version, new) == copy
    s.new_project()
    w.close()
