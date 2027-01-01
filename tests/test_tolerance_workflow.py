"""Production selection, menu, latest-result, export and editing integration."""

from dataclasses import replace
from pathlib import Path
from threading import Event
from unittest.mock import patch

import numpy as np
from numpy.testing import assert_array_equal
from numpy.typing import NDArray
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
from loudspeakerstudio.ui.result_plots import SensitivityDiagram
from loudspeakerstudio.ui.tolerance_bands import tint
from loudspeakerstudio.ui.tolerance_menu import Options


def command(menu: QMenu, label: str) -> None:
    next(a for a in menu.actions() if a.text() == label).trigger()


def test_endpoint_menu_and_final_wheel_revision(qtbot: QtBot) -> None:
    w = wired(qtbot)
    w.diagrams.arrange(Arrangement.SINGLE)
    t = w.results.tolerances
    s = w.session
    uid = next(iter(w.crossover.canvas.view.selected()))
    assert not t.busy and t.options == Options()
    before = s.simulation.current.acoustic
    with patch.object(t.jobs, "request") as disabled:
        s.edit_component(uid, "tolerance_percent", "5")
        assert s.simulation.current.acoustic is before
        disabled.assert_not_called()
    menu = w.results.spl_menus[Position.TOP_LEFT].button.menu()
    menu.aboutToShow.emit()
    command(menu, "Selected Component")
    drain(qtbot, w)
    assert t.options.selected and not t.options.monte
    assert len(t.curves) == 2 and all(c.dashed and not c.band for c in t.curves)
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
    t.configure(Options(monte=True, samples=100))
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
            if display:
                plot = w.results.spl
                fill = plot.bands["mc"].brush().color()
                assert fill == tint(plot.theme, "mc", display)
                assert any(key.fill == fill for key in plot.plot_legend.items)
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
    t.configure(replace(t.options, monte=False, worst=True))
    drain(qtbot, w)
    expected = Analysis(s.project, s.simulation).worst_case()
    assert not t.preview and not t.error and t.data.worst and t.data.samples is None
    assert_array_equal(t.data.worst.lower, expected.lower)
    assert_array_equal(t.data.worst.upper, expected.upper)
    assert not t.jobs.running and not t.jobs.pending
    keep = t.options
    original = s.project.active_version.version_id
    s.duplicate_version()
    drain(qtbot, w)
    assert t.options == Options()
    s.activate_version(original)
    drain(qtbot, w)
    assert t.options == keep
    assert t.data.worst is not None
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
    cfg = Options(monte=True, samples=100, seed=82)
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
    assert t.options == Options()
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


def test_all_overlays_and_legend_selection(qtbot: QtBot) -> None:
    w = wired(qtbot)
    w.resize(1480, 1000)
    w.diagrams.arrange(Arrangement.TWO)
    w.diagrams.select(Position.TOP_RIGHT, Kind.SENSITIVITY)
    t = w.results.tolerances
    s = w.session
    first = next(iter(w.crossover.canvas.view.selected()))
    second = next(
        c.component_id
        for c in s.project.active_version.circuit.components
        if c.reference == "C"
    )
    for uid in (first, second):
        s.edit_component(uid, "tolerance_percent", "10")
    cfg = Options(monte=True, worst=True, selected=True, samples=100)
    t.configure(cfg)
    drain(qtbot, w)
    assert not t.error and t.data.samples and t.data.worst and t.data.edges
    curves = t.curves
    assert [c.band for c in curves] == ["worst", "worst", "mc", "mc", "", ""]
    assert (curves[0].magnitude <= t.data.samples.levels.min(axis=0)).all()
    assert (curves[1].magnitude >= t.data.samples.levels.max(axis=0)).all()
    assert {i.text for i in w.results.spl.plot_legend.items if i.fill} == {
        "Monte Carlo · 95%",
        "Estimated Worst Case",
    }
    old = t.data
    plot = w.diagrams.plots[Position.TOP_RIGHT]
    assert isinstance(plot, SensitivityDiagram)
    legend = plot.plot_legend
    w.crossover.toggle.setChecked(False)
    qtbot.waitUntil(lambda: len(legend.cells) == 2)
    cell = next(
        c
        for c in legend.cells
        if c.key.samples[0].component and c.key.samples[0].component.uid == second
    )
    QTest.mouseClick(legend, Qt.MouseButton.LeftButton, pos=cell.rect.center())
    drain(qtbot, w)
    assert w.crossover.canvas.view.selected() == {second}
    assert w.crossover.properties.isVisible() and w.crossover.properties.owner == second
    assert t.data.samples is old.samples and t.data.worst is old.worst
    assert t.data.edges is not old.edges and t.curves[-1].name.startswith("C ")
    assert [c.path for c in plot.curves if c.emphasis] == [second]
    assert any(
        i.component and i.component.uid == second and i.component.selected
        for i in legend.items
    )
    t.configure(Options())
    drain(qtbot, w)
    assert not t.curves
    t.configure(Options(worst=True))
    drain(qtbot, w)
    assert old.samples and t.data.worst
    assert (t.data.worst.lower <= old.samples.levels.min(axis=0)).all()
    assert (t.data.worst.upper >= old.samples.levels.max(axis=0)).all()
    s.new_project()
    w.close()


def test_superseded_preview_cannot_become_final(qtbot: QtBot) -> None:
    w = wired(qtbot)
    w.diagrams.arrange(Arrangement.SINGLE)
    s = w.session
    t = w.results.tolerances
    uid = next(iter(w.crossover.canvas.view.selected()))
    s.edit_component(uid, "tolerance_percent", "5")
    entered = Event()
    release = Event()
    original = Analysis._pressure

    def pause(analysis: Analysis, x: NDArray[np.float64]) -> NDArray[np.complex128]:
        if not entered.is_set() and t.jobs.running and t.jobs.running.partial:
            entered.set()
            assert release.wait(10)
        return original(analysis, x)

    with patch.object(Analysis, "_pressure", pause):
        try:
            t.configure(Options(monte=True, samples=100))
            qtbot.waitUntil(lambda: entered.is_set() and t.preview)
            assert w.results.busy and t.curves[0].origin.startswith("Preview")
            t.configure(replace(t.options, selected=True))
            assert w.results.busy and not t.data.envelope
        finally:
            release.set()
        drain(qtbot, w)
    assert t.data.samples and t.data.samples.levels.shape[0] == 100 and not t.preview
    assert "Preview" not in t.curves[0].name
    t.configure(Options(worst=True))
    assert t.busy
    t.configure(Options())
    drain(qtbot, w)
    qtbot.waitUntil(lambda: t.jobs.future is None)
    assert not t.curves and not t.error
    s.new_project()
    w.close()
