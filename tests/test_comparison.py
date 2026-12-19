"""Offscreen interaction through the actual crossover and cursor pipeline."""

from dataclasses import replace
from threading import Event
from unittest.mock import patch

import numpy as np
import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QToolButton
from pytestqt.qtbot import QtBot
from test_component_properties import show
from test_live_spatial import AX, FRONT, changed, fixture
from test_sonogram_ui import HOR, VER, plot
from test_wire_moves import series_pair

from loudspeakerstudio.application.editing import State
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import ComponentState, Inductor
from loudspeakerstudio.simulation.sonogram import Difference
from loudspeakerstudio.ui import comparison
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.diagram_layout import Kind, Position
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.result_plots import Curve

pytestmark = pytest.mark.usefixtures("six_diagrams")


def wait(qtbot: QtBot, w: MainWindow) -> None:
    c = w.results
    qtbot.waitUntil(
        lambda: not c.overlays.running and not c.busy and not c.maps.busy, timeout=15000
    )


def test_combined_and_invalid(qtbot: QtBot) -> None:
    s = ProjectSession(fixture(1, FRONT))
    s.duplicate_version()
    s.duplicate_version()
    w = show(qtbot, s)
    controls = w.compare_controls
    controls.populate()
    for i in (1, 2):
        controls.menu.actions()[i].trigger()
        controls.populate()
    assert len(s.comparisons) == 2
    controls.buttons[1].click()
    wait(qtbot, w)
    assert w.results.spl.plot_legend.isVisible() and s.reference
    sol = w.results.overlays
    assert len(sol.jobs) == 3
    outputs = [j.output for j in sol.jobs.values()]
    assert all(outputs)
    for panel in w.diagrams.panels:
        assert {c.slot for c in panel.curves} == {0, 1, 2, 3}, panel.title.text()
    s._apply(changed(s.project, 0.0015))
    wait(qtbot, w)
    assert all(
        j.output is out for j, out in zip(sol.jobs.values(), outputs, strict=True)
    )
    spl = w.results.spl
    pick = spl.inspection
    i = next(i for i, c in enumerate(spl.curves) if c.slot == 3)
    ref = pick.series[i].read(1000, False)
    assert ref and "Reference" in ref.name
    assert "Δ Reference" in pick._tip(1000, ref)
    controls.populate()
    controls.menu.actions()[1].trigger()
    assert len(s.comparisons) == 1
    s.set_component_state(
        next(
            p.component_id
            for p in s.project.active_version.circuit.components
            if isinstance(p, Inductor)
        ),
        ComponentState.OPEN_CIRCUIT,
    )
    wait(qtbot, w)
    assert not spl.primary and any(c.slot == 3 for c in spl.curves)
    controls.buttons[3].click()
    wait(qtbot, w)
    assert not s.reference and s.comparisons and all(c.slot != 3 for c in spl.curves)
    s.compare(())
    assert not sol.jobs and not w.results.spl.plot_legend.isVisible()


def test_delay_driver_and_stale(qtbot: QtBot) -> None:
    s = ProjectSession(fixture(1, [AX]))
    w = show(qtbot, s)
    w.diagrams.select(Position.TOP_LEFT, Kind.DELAY)
    original = comparison.calculate
    started, release = Event(), Event()

    def hold(state: State, demand: comparison.Demand) -> comparison.Output:
        started.set()
        assert release.wait(5)
        return original(state, demand)

    with patch.object(comparison, "calculate", hold):
        s.set_reference()
        try:
            qtbot.waitUntil(started.is_set)
            s.clear_reference()
            assert not w.results.overlays.jobs
        finally:
            release.set()
        wait(qtbot, w)
    panel = w.diagrams.plots[Position.TOP_LEFT]
    assert not panel.extra
    s.set_reference()
    w.results.overlays.select(s.project.drivers[0].driver_id)
    wait(qtbot, w)
    assert (
        panel.extra
        and panel.extra[0].path
        and np.isfinite(panel.extra[0].magnitude).any()
    )


@pytest.mark.parametrize("kind", [HOR, VER])
def test_map_modes(qtbot: QtBot, kind: Kind) -> None:
    s = ProjectSession(fixture(1, FRONT))
    w = show(qtbot, s)
    s.set_reference()
    panel = plot(w, kind=kind)
    wait(qtbot, w)
    assert panel.current_field and panel.field is panel.current_field
    panel.mode_group.actions()[1].trigger()
    wait(qtbot, w)
    assert panel.field is w.results.maps.reference[panel.plane]
    s._apply(changed(s.project, 0.002))
    wait(qtbot, w)
    panel.set_mode("Difference")
    wait(qtbot, w)
    assert isinstance(panel.field, Difference) and panel.resolution
    assert panel.render_options.top == 10 and panel.render_options.span == 20
    assert "Δ Reference" in panel._tip(1000, 15)
    panel.configure(replace(panel.options, normalized=False))
    wait(qtbot, w)
    read = panel.field.read(1000, 15, normalized=False, interpolate=True)
    assert read and read[0] < 0
    s.restore_reference()
    wait(qtbot, w)
    assert panel.mode == "Current" and panel.current_field is panel.field
    assert not w.results.maps.reference


def test_circular_and_unavailable(qtbot: QtBot) -> None:
    w = show(qtbot, ProjectSession())
    panel = w.results.phase
    f = np.array([100.0, 200.0])
    c = Curve("Sum", f, np.zeros(2), np.array([-179.0, np.nan]))
    panel.display([c], "", "°")
    panel.overlays(
        "A", [replace(c, slot=3, owner="Reference", phase=np.array([179.0, 175.0]))]
    )
    picker = panel.inspection
    actual = picker.series[1].read(100, False)
    assert actual and "Δ Reference 2" in picker._tip(100, actual)
    assert "Δ Reference" not in picker._tip(200, picker.series[1].read(200, False))


def test_edit_focus_state_and_reference(qtbot: QtBot) -> None:
    s, c, _ = series_pair()
    w = show(qtbot, s)
    canvas = w.crossover.canvas
    canvas.symbols[c].setSelected(True)
    props = w.crossover.properties
    assert props.state.isVisible()
    s.set_reference()
    assert props.original.isVisible() and "µF" in props.original.text()
    prior = s.project
    editor = props.nominal
    editor.setFocus()
    editor.selectAll()
    QTest.keyClicks(editor, "7")
    QTest.keyClick(editor, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert s.project is prior
    canvas.view.setFocus()
    props.state.activated.emit(1)
    assert canvas.symbols[c].state == ComponentState.BYPASSED
    canvas.view.setFocus()
    QTest.keyClick(canvas.view, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert s.project == prior
    w.redo_action.trigger()
    assert canvas.symbols[c].state == ComponentState.BYPASSED
    s.clear_reference()
    assert props.original.isHidden()


def test_header_priority(qtbot: QtBot) -> None:
    s = ProjectSession()
    s.rename_project("Project " * 60)
    s.rename_version("Long " * 60)
    w = show(qtbot, s)
    nav = QToolButton()
    nav.setText("Extra Workspace")
    w.toolbar.insertWidget(w.compare_entry, nav)
    for theme in (DARK, LIGHT):
        w.apply_theme(theme)
        controls = w.compare_controls

        def order() -> list[str]:
            return [
                b.text()
                for b in sorted(controls.buttons, key=lambda b: b.x())
                if b.isVisible()
            ]

        QApplication.processEvents()
        assert order() == ["Set Reference", "Compare"]
        s.set_reference()
        QApplication.processEvents()
        assert order() == ["Restore", "Clear", "Compare"]
        for b in (
            w.workspace,
            w.drivers_button,
            nav,
            *[w.compare_controls.buttons[i] for i in (0, 2, 3)],
            w.layout_picker,
            w.new_button,
        ):
            assert b.isVisible() and not b.visibleRegion().isEmpty(), b.text()
        assert (
            w.compare_controls.buttons[2].toolButtonStyle()
            == Qt.ToolButtonStyle.ToolButtonIconOnly
        )
        s.clear_reference()
    w.drivers_button.click()
    QApplication.processEvents()
    assert not w.compare_controls.isVisible()


@pytest.mark.parametrize("scale", [0.225, 1.35, 4.5])
@pytest.mark.parametrize("pan", [0, 350])
def test_reset_corner(qtbot: QtBot, scale: float, pan: int) -> None:
    s, _, _ = series_pair()
    w = show(qtbot, s)
    v = w.crossover.canvas.view
    v._set_scale(scale)
    v._pan(QPoint(-pan, -pan))
    before = v.mapToScene(QPoint())
    for _ in range(5):
        w.crossover.canvas.tools.percentage.click()
        assert v.transform().m11() == 0.90
        assert v.viewportTransform().map(before).manhattanLength() <= 1.001


def test_replacement_drops_every_overlay(qtbot: QtBot) -> None:
    s = ProjectSession(fixture(1, FRONT))
    w = show(qtbot, s)
    panel = plot(w)
    s.set_reference()
    wait(qtbot, w)
    panel.set_mode("Reference")
    wait(qtbot, w)
    assert w.results.maps.reference
    s.new_project()
    assert panel.mode == "Current" and not panel.field
    assert not w.results.maps.reference and not w.results.overlays.jobs
    assert not any(p.extra for p in w.diagrams.panels)


def test_changes_only_invalidate_affected_jobs(qtbot: QtBot) -> None:
    s = ProjectSession(fixture(1, [AX]))
    s.duplicate_version()
    s.compare((s.project.crossover_versions.versions[0].version_id,))
    w = show(qtbot, s)
    s.set_reference()
    wait(qtbot, w)
    before = w.results.overlays.jobs.copy()
    s.edit_driver_field(s.project.drivers[0].driver_id, "time_offset_s", "2")
    after = w.results.overlays.jobs
    assert after[1] is not before[1] and after[3] is before[3]
    wait(qtbot, w)
    s.clear_reference()
    assert w.results.overlays.jobs == {1: after[1]}


def test_state_menu_and_recycled_designation(qtbot: QtBot) -> None:
    s, c, _ = series_pair()
    w = show(qtbot, s)
    canvas = w.crossover.canvas
    canvas.symbols[c].setSelected(True)
    s.set_reference()
    view = canvas.view
    view._menu(c, QPoint(0, 0))
    action = next(a for a in view.menu.actions() if a.text() == "Open Circuit")
    view.menu.close()
    action.trigger()
    assert canvas.symbols[c].state == ComponentState.OPEN_CIRCUIT
    s.delete_symbol(c)
    from loudspeakerstudio.application.schematic import Tool

    new = s.place_symbol(Tool.C, (24, 12))
    s.edit_component(new, "reference", "C5")
    canvas.symbols[new].setSelected(True)
    assert w.crossover.properties.original.isHidden()


def test_large_font_header_and_integrated_legends(qtbot: QtBot) -> None:
    from PySide6.QtGui import QFont

    font = QApplication.font()
    large = QFont(font)
    large.setPointSizeF(max(14.0, font.pointSizeF() * 1.25))
    QApplication.setFont(large)
    try:
        s = ProjectSession()
        for i in range(2):
            s.duplicate_version()
        s.rename_project("Loudspeaker " * 30)
        s.compare(
            tuple(v.version_id for v in s.project.crossover_versions.versions[:2])
        )
        w = show(qtbot, s)
        s.set_reference()
        QApplication.processEvents()
        for button in (
            w.workspace,
            w.drivers_button,
            w.layout_picker,
            w.new_button,
        ):
            assert button.isVisible() and not button.visibleRegion().isEmpty()
        assert not hasattr(w.compare_controls, "legend")
        assert w.diagrams.contentsMargins().top() == 0
        w.resize(1600, 1000)
        QApplication.processEvents()
        assert all(
            b.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonTextBesideIcon
            for b in w.compare_controls.buttons
            if b.isVisible()
        )
    finally:
        QApplication.setFont(font)
