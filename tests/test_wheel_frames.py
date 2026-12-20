"""Wheel scheduling across real Qt plots and independent fresh solves."""

from dataclasses import replace
from unittest.mock import patch

import numpy as np
from pytestqt.qtbot import QtBot
from test_component_properties import show, wheel
from test_live_presentation import delayed
from test_live_spatial import BOTH, FRONT, H, changed, fixture, sample
from test_wiring import routed_network

from loudspeakerstudio.application import simulation as sim
from loudspeakerstudio.application.component_fields import component, stepped
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.simulation import solve_network
from loudspeakerstudio.ui.arrangements import Arrangement
from loudspeakerstudio.ui.diagram_layout import Kind, Position
from loudspeakerstudio.ui.main_window import MainWindow


def drain(qtbot: QtBot, w: MainWindow) -> None:
    c = w.results
    qtbot.waitUntil(
        lambda: not c.busy and not c.maps.busy and not c.overlays.running, timeout=15000
    )


def wired(qtbot: QtBot) -> MainWindow:
    p = routed_network(2)[0].project
    drivers = tuple(
        replace(
            d,
            definition=replace(
                d.definition,
                acoustic_measurements=tuple(
                    sample(x, 80 + i + abs(x.angle_deg) / 30, 10 * i) for x in FRONT
                ),
            ),
        )
        for i, d in enumerate(p.drivers)
    )
    w = show(qtbot, ProjectSession(replace(p, drivers=drivers)))
    coil = next(x for x in p.active_version.circuit.components if x.reference == "L")
    w.crossover.canvas.symbols[coil.component_id].setSelected(True)
    drain(qtbot, w)
    return w


def current(w: MainWindow) -> None:
    c = w.results
    p = w.session.project
    fresh = sim.WorkspaceSimulation()
    expected = fresh.refresh(p)
    actual = c.model.current
    assert actual.electrical and expected.electrical
    assert (
        actual.acoustic
        and actual.acoustic.total
        and expected.acoustic
        and expected.acoustic.total
    )
    np.testing.assert_array_equal(
        actual.electrical.impedance_magnitude_ohm,
        expected.electrical.impedance_magnitude_ohm,
    )
    np.testing.assert_array_equal(
        actual.acoustic.total.values, expected.acoustic.total.values
    )
    if c.direction_menus:
        snap = fresh.spatial(p, c.preferences.spatial)
        assert c.snapshot and c.snapshot.version_id == p.active_version.version_id
        for key, q in c.snapshot.directions.items():
            ref = snap.directions[key].spectrum
            if ref:
                assert q.spectrum
                np.testing.assert_array_equal(q.spectrum.level_db, ref.level_db)


def test_coalesced_reversal_and_spin(qtbot: QtBot) -> None:
    w = wired(qtbot)
    d = w.diagrams
    d.arrange(Arrangement.GRID)
    d.select(Position.MIDDLE_RIGHT, Kind.VERTICAL)
    d.select(Position.MIDDLE_LEFT, Kind.VERTICAL_SONOGRAM)
    drain(qtbot, w)
    c = w.results
    view = w.crossover.canvas.view
    (uid,) = view.selected()
    expected = component(w.session.project.active_version, uid)
    with delayed() as started:
        for i, step in enumerate([1, 1, -1, 1, -1, -1, 1, -1, -1]):
            expected = stepped(expected, view.series, step)
            wheel(view.viewport(), 120 * step)
            assert component(w.session.project.active_version, uid) == expected
            if i == 0:
                assert started.wait(5)
        assert c.queued and c.busy and c.live.pending is None
        assert all(m.panel.inspection.paused for m in c.direction_menus.values())
    drain(qtbot, w)
    current(w)
    assert c.snapshot and c.snapshot.quality and d.power.curves
    assert len(c.maps.panels()) == 2
    for panel in c.maps.panels():
        assert panel.current_field and not panel.image.pixmap().isNull()
        assert not panel.inspection.paused
    assert len(c.model._recent) <= 8


def test_reveal_during_pending_input(qtbot: QtBot) -> None:
    w = wired(qtbot)
    d = w.diagrams
    c = w.results
    port = w.crossover.canvas.view.viewport()
    with delayed() as started:
        wheel(port)
        assert started.wait(5)
        wheel(port)
        assert c.queued
        d.toggle_maximum(Position.TOP_LEFT)
        assert not c.queued
        with patch.object(c.live, "submit") as submit:
            wheel(port, -120)
            submit.assert_not_called()
        d.restore()
        assert not d.horizontal.curves
        d.select(Position.TOP_RIGHT, Kind.VERTICAL)
        assert not d.vertical.curves
    drain(qtbot, w)
    current(w)
    assert d.vertical.curves
    c.preferences.set_spatial(BOTH)
    w.session.undo()
    w.session.redo()
    drain(qtbot, w)
    current(w)


def test_workspace_changes_and_versions(qtbot: QtBot) -> None:
    s = ProjectSession(fixture(2, FRONT))
    w = show(qtbot, s)
    drain(qtbot, w)
    old = s.project.active_version.version_id
    w.drivers_button.click()
    with (
        patch.object(w.results.live, "submit") as submit,
        patch.object(sim, "solve_network", wraps=solve_network) as solve,
    ):
        s._apply(changed(s.project, 0.002))
        s.duplicate_version()
        s.set_reference()
        s.compare((old,))
        s._apply(changed(s.project, 0.003))
        submit.assert_not_called()
        solve.assert_not_called()
    assert not any(p.curves for p in w.diagrams.panels)
    w.workspace.click()
    assert not w.diagrams.horizontal.primary
    drain(qtbot, w)
    current(w)
    assert w.results.overlays.jobs
    s.clear_reference()
    s.compare(())
    s.activate_version(old)
    drain(qtbot, w)
    current(w)
    assert not w.results.overlays.jobs


def test_burst_solves_first_and_final_values(qtbot: QtBot) -> None:
    w = wired(qtbot)
    w.diagrams.arrange(Arrangement.SINGLE)
    view = w.crossover.canvas.view
    (uid,) = view.selected()
    expected = component(w.session.project.active_version, uid)
    with patch.object(sim, "solve_network", wraps=solve_network) as solve:
        for _ in range(10):
            expected = stepped(expected, view.series, 1)
            wheel(view.viewport())
            assert component(w.session.project.active_version, uid) == expected
        drain(qtbot, w)
        assert solve.call_count == 2
    current(w)


def test_exact_reversal_and_project_isolation() -> None:
    p = fixture(2, FRONT)
    sim1 = sim.WorkspaceSimulation()
    first = sim1.refresh(p)
    sim1.refresh(changed(p, 0.002))
    assert sim1.refresh(p) is first
    other = fixture(2, FRONT)
    assert sim1.refresh(other) is not first
    assert sim1.refresh(p) is not first
    assert sim1.angular(p, (H, 15)).acoustic
