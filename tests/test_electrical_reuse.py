"""Compare workspace reuse with independent solves of the same immutable data."""

from dataclasses import replace
from unittest.mock import patch
from uuid import uuid4

import numpy as np
import pytest
from test_live_spatial import AX, FRONT, H, changed, edit, fixture, sample, system

from loudspeakerstudio import models as m
from loudspeakerstudio.application import component_fields
from loudspeakerstudio.application import simulation as sim
from loudspeakerstudio.application.live import Request
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.spatial import SpatialSettings
from loudspeakerstudio.simulation import solve_network
from loudspeakerstudio.ui import comparison
from loudspeakerstudio.ui.diagram_layout import Kind


def check_fresh(
    owner: sim.WorkspaceSimulation, project: m.Project, solves: int
) -> None:
    with patch.object(sim, "solve_network", wraps=solve_network) as solve:
        actual = owner.refresh(project)
        assert owner.refresh(project) is actual
        assert solve.call_count == solves
    expected = sim.WorkspaceSimulation().refresh(project)
    assert actual.electrical == expected.electrical
    assert actual.inactive == expected.inactive
    assert actual.reduction == expected.reduction
    assert actual.problem == expected.problem
    assert actual.acoustic and expected.acoustic
    assert actual.acoustic.status == expected.acoustic.status
    assert actual.acoustic.diagnostics == expected.acoustic.diagnostics
    assert actual.acoustic.total and expected.acoustic.total
    np.testing.assert_array_equal(
        actual.acoustic.total.values, expected.acoustic.total.values
    )
    for key, path in actual.acoustic.individuals.items():
        np.testing.assert_array_equal(
            path.values, expected.acoustic.individuals[key].values
        )


def test_acoustic_changes_keep_network_and_refresh_paths() -> None:
    s = ProjectSession(fixture(2, FRONT))
    owner = s.simulation
    driver = sim.elements(s.project)[0]
    uid = driver.driver_id
    assert uid
    check_fresh(owner, s.project, 1)
    initial = owner.current.electrical
    assert initial
    s.edit_driver_field(uid, "level_adjustment_db", "3")
    check_fresh(owner, s.project, 0)
    s.set_component_polarity(driver.component_id, m.Polarity.INVERTED)
    check_fresh(owner, s.project, 0)
    s.set_horizontal_symmetry(uid, m.HorizontalSymmetry.AUTOMATIC)
    check_fresh(owner, s.project, 0)
    s.undo()
    check_fresh(owner, s.project, 0)
    s.redo()
    check_fresh(owner, s.project, 0)
    d = s.project.get_driver(uid)
    timed = replace(d, settings=replace(d.settings, time_offset_s=0.00031))
    p = s.project.update_driver(timed)
    check_fresh(owner, p, 0)
    records = (sample(AX, 8, 24), *timed.definition.acoustic_measurements[1:])
    p = p.update_driver(
        replace(
            timed, definition=replace(timed.definition, acoustic_measurements=records)
        )
    )
    check_fresh(owner, p, 0)
    assert (
        owner.current.electrical and owner.current.electrical.drivers is initial.drivers
    )
    assert owner.current.electrical.circuit == p.active_version.circuit


def test_network_load_source_and_identity_invalidation() -> None:
    p = fixture(2, FRONT)
    owner = sim.WorkspaceSimulation()
    check_fresh(owner, p, 1)
    p = changed(p, 0.002)
    check_fresh(owner, p, 1)
    for kind, field, value in [
        (m.Inductor, "dcr_ohm", "1.5"),
        (m.Capacitor, "esr_ohm", "0.65"),
        (m.ACVoltageSource, "voltage_rms_v", "4"),
    ]:
        p = edit(
            p,
            *(
                component_fields.edit(c, field, value) if isinstance(c, kind) else c
                for c in p.active_version.circuit.components
            ),
        )
        check_fresh(owner, p, 1)
    p = edit(
        p,
        *(
            replace(c, phase_deg=43) if isinstance(c, m.ACVoltageSource) else c
            for c in p.active_version.circuit.components
        ),
    )
    check_fresh(owner, p, 1)
    p = edit(
        p,
        *(
            replace(
                c,
                positive_node_id=c.negative_node_id,
                negative_node_id=c.positive_node_id,
            )
            if isinstance(c, m.DriverElement)
            else c
            for c in p.active_version.circuit.components
        ),
    )
    check_fresh(owner, p, 1)
    d = p.drivers[0]
    z = m.ImpedanceMeasurement([20, 20000], [7, 9], [17, -23])
    p = p.update_driver(
        replace(d, definition=replace(d.definition, impedance_measurement=z))
    )
    check_fresh(owner, p, 1)
    s = ProjectSession(p)
    s.duplicate_version()
    check_fresh(owner, s.project, 1)
    check_fresh(owner, replace(s.project, project_id=uuid4()), 1)
    check_fresh(owner, p, 1)


def test_missing_or_unphased_load_cannot_inherit_a_solution() -> None:
    p = fixture(2, FRONT)
    owner = sim.WorkspaceSimulation()
    check_fresh(owner, p, 1)
    d = p.drivers[0]
    for z in (None, m.ImpedanceMeasurement([20, 20000], [7, 9], None)):
        invalid = p.update_driver(
            replace(d, definition=replace(d.definition, impedance_measurement=z))
        )
        result = owner.refresh(invalid)
        assert result.problem and result.electrical is None
        assert result == sim.WorkspaceSimulation().refresh(invalid)
        check_fresh(owner, p, 0)


@pytest.mark.parametrize("immediate", [False, True])
def test_reduced_bands_share_only_after_individual_consent(immediate: bool) -> None:
    p = system(
        [
            sample(AX),
            sample(FRONT[1], limits=(100, 8000)),
            sample(FRONT[2], limits=(100, 8000)),
        ]
    )
    owner = sim.WorkspaceSimulation(p.project_id)
    for angle in (15, 30):
        owner.set_decision(p, (H, angle), sim.Confirmation(reduced=True))
    with patch.object(sim, "solve_network", wraps=solve_network) as solve:
        owner.refresh(p)
        sweep = owner.angular_results(p) if immediate else None
        snapshot, results = Request(
            owner, p, SpatialSettings(), sweep, frozenset([H])
        ).calculate()
        assert solve.call_count == 2
        assert len(snapshot.electrical) == 2
    for angle in (15, 30):
        expected = sim.calculate(p, (H, angle), {}, reduce_range=True)
        assert results[H, angle].electrical == expected.electrical
    inverted = edit(
        p,
        *(
            replace(c, polarity=m.Polarity.INVERTED)
            if isinstance(c, m.DriverElement)
            else c
            for c in p.active_version.circuit.components
        ),
    )
    with patch.object(sim, "solve_network", wraps=solve_network) as solve:
        updated = owner.angular(inverted, (H, 30))
        solve.assert_not_called()
    fresh = sim.WorkspaceSimulation(inverted.project_id)
    fresh.set_decision(inverted, (H, 30), sim.Confirmation(reduced=True))
    fresh.direction = (H, 30)
    expected = fresh.refresh(inverted)
    assert updated.electrical == expected.electrical
    assert updated.acoustic and updated.acoustic.total
    assert expected.acoustic and expected.acoustic.total
    np.testing.assert_array_equal(
        updated.acoustic.total.values, expected.acoustic.total.values
    )
    owner.refresh(p)
    owner.set_decision(p, (H, 15), sim.Confirmation())
    assert owner.angular(p, (H, 15)).electrical == owner.current.electrical
    owner.direction = (H, 30)
    assert owner.refresh(p).electrical == results[H, 30].electrical
    owner.direction = (H, 0)
    assert owner.refresh(p).electrical == results[H, 0].electrical


def test_comparison_preserves_inactive_identity_and_solves_once() -> None:
    p = fixture(2, FRONT)
    stub = m.Resistor(reference="Loose", resistance_ohm=5)
    p = edit(p, *p.active_version.circuit.components, stub)
    state = ProjectSession(p).state()
    demand = comparison.Demand(
        frozenset([Kind.IMPEDANCE, Kind.HORIZONTAL]),
        SpatialSettings(),
        None,
        "On Axis",
        (0.0,),
    )
    with patch.object(sim, "solve_network", wraps=solve_network) as solve:
        out = comparison.calculate(state, demand)
        assert solve.call_count == 1
    expected = sim.WorkspaceSimulation().refresh(p)
    assert expected.electrical and expected.inactive == (stub.component_id,)
    np.testing.assert_array_equal(
        out.curves[Kind.IMPEDANCE][0].magnitude,
        expected.electrical.impedance_magnitude_ohm,
    )
    assert out.curves[Kind.HORIZONTAL]
