"""Offscreen transitions between measured data, pending work and real failures."""

from dataclasses import replace
from unittest.mock import patch

import numpy as np
import pytest
from pytestqt.qtbot import QtBot
from test_component_properties import show
from test_curve_highlight import move, point
from test_live_presentation import SEVEN, delayed
from test_live_spatial import AX, changed, edit, fixture, sample, system
from test_native_corrections import settle
from test_spatial_workspace import ready

from loudspeakerstudio import models as m
from loudspeakerstudio.application import simulation
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.simulation import AcousticReference, NetworkError
from loudspeakerstudio.simulation.partial import AVAILABLE_DI
from loudspeakerstudio.ui.diagram_layout import Kind, Position
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.simulation_feedback import electrical_advice, electrical_issue

pytestmark = pytest.mark.usefixtures("six_diagrams")


def unreliable(p: m.Project) -> m.Project:
    """A real, unrepresentable branch balance on the source terminals."""
    parts = p.active_version.circuit.components
    source = next(c for c in parts if isinstance(c, m.ACVoltageSource))
    return edit(
        p,
        *parts,
        m.Resistor(
            reference="Rx",
            resistance_ohm=2**60,
            positive_node_id=source.positive_node_id,
            negative_node_id=source.negative_node_id,
        ),
    )


def settings(w: MainWindow) -> dict[str, object]:
    store = w.diagrams.store
    store.sync()
    return {k: store.value(k) for k in store.allKeys() if k.startswith("diagrams/")}


@pytest.mark.parametrize("absolute", [True, False])
@pytest.mark.parametrize("index_only", [True, False])
def test_failure_restoration_and_edits(
    qtbot: QtBot, absolute: bool, index_only: bool
) -> None:
    p = system([sample(d, 82 - abs(d.angle_deg) / 30) for d in SEVEN])
    s = ProjectSession(p)
    w = show(qtbot, s)
    d = w.diagrams
    c = w.results
    if absolute:
        c.model.declare(
            list(p.drivers[0].definition.acoustic_measurements),
            AcousticReference(calibration="absolute", voltage_rms_v=2.83),
        )
    ready(qtbot, w)
    d.select(Position.TOP_RIGHT, Kind.SPL)
    a, b = d.panels[:2]
    assert b.link_level
    b.link_frequency.trigger()
    b.link_level.trigger()
    b.apply_view(replace(b.state, frequency=(300, 12000), magnitude=(70, 105)))
    a.apply_view(replace(a.state, frequency=(65, 16500), magnitude=(55, 105)))
    spin = c.spin_menu
    if index_only:
        spin.hidden = set(spin.available) - {AVAILABLE_DI}
        spin._selection_changed()
        d.power.adjust(1, False)
    c._toggle(None, False)
    settle()
    assert d.power.state.di_only == index_only
    assert a.unit.text() == ("dB SPL" if absolute else "dB rel.")
    assert d.power.unit.text() == ("DI (dB)" if index_only else a.unit.text())
    initial = settings(w)

    def views() -> list[tuple[object, ...]]:
        return [
            (
                panel.state,
                panel.level_group,
                panel.unit.text(),
                panel.frequency_ticks,
                panel.selector.curves.geometry() if panel.selector.curves else None,
            )
            for panel in d.panels
        ]

    prior = views()
    s._apply(unreliable(p))
    assert c.model.current.problem == "current_balance"
    for wait in (False, True):
        if wait:
            ready(qtbot, w)
            settle()
        assert views() == prior and initial == settings(w)
        assert all(not q.curves and not q.layers for q in d.panels)
        assert {panel.empty.text() for panel in d.panels} == {"Current check failed"}
        assert all(
            btn.isVisible() and not btn.isEnabled()
            for q in d.panels
            if (btn := q.selector.curves)
        )
        assert d.power.settings_action.isEnabled()
    hint = w.crossover.canvas.hint
    assert "Current balance" in hint.text() and "20 Hz" in hint.text()
    with patch.object(simulation, "solve_network") as solve:
        a.apply_view(replace(a.state, frequency=(120, 9000), magnitude=(50, 100)))
        d.power.adjust(1, False)
        settle()
        solve.assert_not_called()
    adjusted = views()
    saved = settings(w)
    s._apply(p)
    ready(qtbot, w)
    settle()
    assert views() == adjusted and settings(w) == saved
    assert a.curves and d.power.curves and not hint.text()
    assert not any(curve.total for curve in a.curves)
    assert c.legend.isVisible() and c.legend.isEnabled()


def test_compatible_update_keeps_spinorama_fit(qtbot: QtBot) -> None:
    p = fixture(2, SEVEN)
    s = ProjectSession(p)
    w = show(qtbot, s)
    ready(qtbot, w)
    panel = w.diagrams.power
    assert panel.link_level
    panel.link_level.trigger()
    panel.reset()
    prior = panel.state
    assert panel.automatic and not prior.di_only
    with patch.object(panel, "fit_levels", wraps=panel.fit_levels) as fit:
        with delayed():
            s._apply(changed(p, 0.002))
            assert panel.retained_generation is not None
        ready(qtbot, w)
        fit.assert_not_called()
    assert panel.state == prior and panel.curves


@pytest.mark.parametrize("cursor", [True, False])
def test_withdraw_cached_and_pending_data(qtbot: QtBot, cursor: bool) -> None:
    p = fixture(2, SEVEN)
    s = ProjectSession(p)
    w = show(qtbot, s)
    ready(qtbot, w)
    panel = w.diagrams.response
    info = panel.inspection
    panel.grab()
    y = float(panel.curves[-1].magnitude[np.searchsorted(panel.curves[-1].hz, 1000)])
    if cursor:
        info.cursor.trigger()
        info.inspect(3, y)
        assert info.overlay.text
    else:
        move(panel, point(panel, 3, y))
        settle()
        assert info._dwell.isActive() and info.overlay.highlight.current
    broken = unreliable(p)
    with delayed() as started:
        s._apply(broken)
        assert started.wait(5)
        for q in w.diagrams.panels:
            inspect = q.inspection
            assert not q.curves and not inspect.series and not inspect.overlay.text
            assert (
                not inspect.overlay.highlight.layers and not inspect._dwell.isActive()
            )
            assert inspect.overlay.highlight.current is None
            assert not inspect.overlay.highlight._images
            assert not inspect.paused
        for _ in range(3):
            s._apply(changed(p, 0.0013))
            s._apply(broken)
            assert all(not q.curves for q in w.diagrams.panels)
    ready(qtbot, w)
    assert all(not q.curves for q in w.diagrams.panels)
    assert not info.overlay.text
    s._apply(p)
    ready(qtbot, w)
    assert panel.curves and info.series


def test_new_reference_invalidates_previous_display(qtbot: QtBot) -> None:
    p = system([sample(AX, 80)])
    s = ProjectSession(p)
    w = show(qtbot, s)
    c = w.results
    a = w.diagrams.response
    ready(qtbot, w)
    a.adjust(-1, False)
    s._apply(unreliable(p))
    assert a.unit.text() == "dB rel."
    c.model.declare(
        list(p.drivers[0].definition.acoustic_measurements),
        AcousticReference(calibration="absolute", voltage_rms_v=2.83),
    )
    ready(qtbot, w)
    assert a.unit.text() == "dB" and a.level_group == "empty"
    s._apply(p)
    ready(qtbot, w)
    assert a.unit.text() == "dB SPL" and a.state.magnitude == (60, 110)
    s._apply(unreliable(p))
    s.duplicate_version()
    ready(qtbot, w)
    assert a.unit.text() == "dB" and not a.curves
    s.new_project()
    assert a.unit.text() == "dB" and a.level_group == "empty"
    assert not w.crossover.canvas.hint.text()


def test_independent_results_and_error_categories(qtbot: QtBot) -> None:
    p = fixture(2, SEVEN)
    s = ProjectSession(p)
    w = show(qtbot, s)
    ready(qtbot, w)
    parts = list(p.active_version.circuit.components)
    driver = next(b for b in parts if isinstance(b, m.DriverElement))
    parts[parts.index(driver)] = replace(driver, positive_node_id=None)
    s._apply(edit(p, *parts))
    ready(qtbot, w)
    assert w.diagrams.impedance.curves and w.diagrams.response.curves
    assert "Active paths only" in w.crossover.canvas.hint.text()
    s._apply(
        edit(
            p,
            *(
                replace(b, positive_node_id=None)
                if isinstance(b, m.DriverElement)
                else b
                for b in parts
            ),
        )
    )
    settle()
    assert not w.diagrams.response.curves
    assert "Connect" in w.crossover.canvas.hint.text()
    assert w.diagrams.impedance.curves
    s._apply(p)
    d = p.drivers[0]
    s._apply(
        p.update_driver(
            replace(d, definition=replace(d.definition, impedance_measurement=None))
        )
    )
    ready(qtbot, w)
    assert {q.empty.text() for q in w.diagrams.panels} == {"Check impedance"}
    assert "Import impedance" in w.crossover.canvas.hint.text()


@pytest.mark.parametrize(
    "code,label",
    [
        ("singular", "Singular circuit"),
        ("ill_conditioned", "Unreliable solution"),
        ("shorted_source", "Source shorted"),
        ("source_loop", "Source loop"),
        ("open_terminal", "Open terminal"),
        ("constitutive", "Unreliable solution"),
    ],
)
def test_diagnostics_use_reliable_locations(code: str, label: str) -> None:
    net = fixture(2, SEVEN).active_version.circuit
    ground = net.ground_node_id
    assert ground
    block = tuple(n.node_id for n in net.nodes)
    error = NetworkError(code, nodes=block, frequency_hz=33.5)
    assert electrical_issue(error)[0] == label
    text = electrical_advice(error, net)
    assert "33.5 Hz" in text and "Ground" not in text and str(ground) not in text
    assert "Ground" in electrical_advice(NetworkError(code, nodes=(ground,)), net)


def test_same_missing_impedance_in_new_version_has_no_old_reference(
    qtbot: QtBot,
) -> None:
    p = system([sample(AX, 80)])
    s = ProjectSession(p)
    w = show(qtbot, s)
    ready(qtbot, w)
    a = w.diagrams.response
    d = p.drivers[0]
    s._apply(
        p.update_driver(
            replace(d, definition=replace(d.definition, impedance_measurement=None))
        )
    )
    ready(qtbot, w)
    assert a.unit.text() == "dB rel."
    s.duplicate_version()
    ready(qtbot, w)
    assert a.unit.text() == "dB" and a.level_group == "empty"
    assert a.empty.text() == "Check impedance"
