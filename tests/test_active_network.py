"""Path enumeration and analytical workspace results for unfinished edits."""

from dataclasses import replace
from itertools import combinations, permutations
from uuid import uuid4

import numpy as np
import pytest
from numpy.testing import assert_allclose, assert_array_equal
from test_network import A, B, C, D, G, cap, circuit, coil, r, source
from test_wiring import drawing, pin, routed_network

from loudspeakerstudio import models as m
from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.application.simulation import WorkspaceSimulation, directions
from loudspeakerstudio.simulation.topology import driven_branches, driven_circuit

H = m.MeasurementPlane.HORIZONTAL
V = m.MeasurementPlane.VERTICAL


def measured(
    name: str,
    plane: m.MeasurementPlane = H,
    angle: float = 0,
    low: int = 20,
    phase: float | None = 0,
) -> m.ProjectDriver:
    return m.ProjectDriver(
        name=name,
        definition=m.DriverDefinition(
            impedance_measurement=m.ImpedanceMeasurement([low, 20000], [8, 8], [0, 0]),
            acoustic_measurements=[
                m.AcousticMeasurement(
                    [low, 20000],
                    [80, 80],
                    None if phase is None else [phase, phase],
                    plane=plane,
                    angle_deg=angle,
                )
            ],
        ),
    )


def project(net: m.Circuit, *drivers: m.ProjectDriver) -> m.Project:
    p = m.Project(drivers=drivers)
    return p.set_circuit(p.active_version.version_id, net)


def speaker(d: m.ProjectDriver) -> m.DriverElement:
    return m.DriverElement(
        reference=d.name, driver_id=d.driver_id, positive_node_id=B, negative_node_id=G
    )


@pytest.mark.parametrize(
    "case",
    [
        "reference",
        "open",
        "stub",
        "loose",
        "floating",
        "loop",
        "unassigned",
        "unmeasured",
        "restricted",
    ],
)
def test_series_high_pass(case: str) -> None:
    d = measured("D1")
    spare = (
        measured("D2", V, 45, 300)
        if case != "unmeasured"
        else m.ProjectDriver(name="D2", definition=m.DriverDefinition())
    )
    load = speaker(d)
    extras: dict[str, list[m.Component]] = {
        "reference": [],
        "open": [m.Capacitor(reference="C2", positive_node_id=B, capacitance_f=1e-6)],
        "stub": [replace(cap(B, C), reference="C2")],
        "loose": [
            m.Resistor(reference="R", resistance_ohm=8),
            m.Capacitor(reference="C2", capacitance_f=1e-6),
            m.Inductor(reference="L", inductance_h=1e-3),
        ],
        "floating": [coil(C, D), r("R", 1, C, D)],
        "loop": [coil(B, C), r("R", 1, C, D), r("R2", 1, D, B)],
        "unassigned": [m.DriverElement(reference="D2")],
        "unmeasured": [m.DriverElement(reference="D2", driver_id=spare.driver_id)],
        "restricted": [
            m.DriverElement(
                reference="D2",
                driver_id=spare.driver_id,
                positive_node_id=C,
                negative_node_id=D,
            )
        ],
    }
    parts = extras[case]
    net = circuit(source(2.83), cap(A, B), load, *parts)
    p = project(net, d, spare)
    result = WorkspaceSimulation().refresh(p)
    assert p.active_version.circuit == net
    assert result.inactive == tuple(x.component_id for x in parts)
    assert directions(p) == [(H, 0)] and not result.reduction
    e, a = result.electrical, result.acoustic
    assert e and a and a.total and not a.total.absolute
    assert set(e.drivers) == set(a.individuals) == {load.component_id}
    f = e.frequency_hz
    assert (f[0], f[-1]) == (20, 20000)
    z = 8 + 1 / (2j * np.pi * f * 1e-5)
    assert_allclose(e.input_impedance_ohm, z, rtol=2e-12, atol=2e-14)
    assert_allclose(
        e.drivers[load.component_id].transfer, 8 / z, rtol=2e-12, atol=2e-14
    )
    assert_allclose(a.total.values, 10000 * 8 / z, rtol=3e-12, atol=1e-12)


def test_actual_wire_endpoint_deletion_and_reactivation() -> None:
    s, _ = routed_network(2)
    model = s.simulation
    initial = model.refresh(s.project)
    x = s.place_symbol(Tool.C, (10, 9))
    s.connect_wire(pin(x), pin(drawing(s).parts[0].owner), ((7, 9), (7, 1)))
    before = drawing(s)
    opened = model.refresh(s.project)
    s.connect_wire(pin(x, True), (16, 9), open_end=True)
    wired = model.refresh(s.project)
    s.delete_wire(drawing(s).routes[-1].route_id)
    assert before == drawing(s)
    restored = model.refresh(s.project)
    assert model.angular(s.project, (H, 15)).inactive == (x,)
    for result in (opened, wired, restored):
        assert result.inactive == (x,)
        assert (
            result.acoustic
            and result.acoustic.total
            and initial.acoustic
            and initial.acoustic.total
        )
        assert_array_equal(result.acoustic.total.values, initial.acoustic.total.values)
        assert result.electrical and initial.electrical
        assert_array_equal(
            result.electrical.input_impedance_ohm,
            initial.electrical.input_impedance_ohm,
        )
    s.connect_wire(pin(x, True), pin(before.parts[0].owner, True), ((12, 7),))
    live = model.refresh(s.project)
    assert not live.inactive and live.electrical and initial.electrical
    assert not np.array_equal(
        live.electrical.input_impedance_ohm, initial.electrical.input_impedance_ohm
    )


def test_driver_becomes_active_then_inactive() -> None:
    d = measured("D1")
    spare = measured("D2", phase=90)
    one = replace(speaker(d), positive_node_id=A)
    two = replace(speaker(spare), positive_node_id=A)
    p = project(circuit(source(), one, two), d, spare)
    v = p.active_version
    incomplete = p.set_circuit(
        v.version_id,
        replace(
            v.circuit,
            components=[
                v.circuit.components[0],
                one,
                replace(two, negative_node_id=None),
            ],
        ),
    )
    model = WorkspaceSimulation()
    for current, expected, z in [
        (incomplete, 10000, 8),
        (p, 10000 + 10000j, 4),
        (incomplete, 10000, 8),
    ]:
        result = model.refresh(current)
        assert result.electrical and result.acoustic and result.acoustic.total
        assert_allclose(
            result.electrical.input_impedance_ohm, z, rtol=2e-12, atol=2e-14
        )
        assert_allclose(result.acoustic.total.values, expected, rtol=3e-12, atol=1e-12)


def test_missing_load_and_singular_active_path_are_fatal() -> None:
    extra = m.DriverElement(reference="D2")
    d = m.ProjectDriver(name="D1", definition=m.DriverDefinition())
    net = circuit(source(), r("R", 1, A, B), speaker(d), extra)
    missing = WorkspaceSimulation().refresh(project(net, d))
    assert missing.problem == "Import impedance for D1." and not missing.electrical
    negative = replace(
        d,
        definition=m.DriverDefinition(
            impedance_measurement=m.ImpedanceMeasurement(
                [20, 20000], [1, 1], [180, 180]
            )
        ),
    )
    bad = WorkspaceSimulation().refresh(project(net, negative))
    assert bad.failure and bad.failure.code in {"singular", "ill_conditioned"}
    assert not bad.electrical and not bad.acoustic
    shorted = WorkspaceSimulation().refresh(
        project(circuit(source(n=A), r("R", 1), extra))
    )
    assert shorted.failure and shorted.failure.code == "shorted_source"


def test_all_four_node_graphs_against_simple_path_enumeration() -> None:
    edges = list(combinations((A, B, C, G), 2))
    drive = source()
    for mask in range(1 << len(edges)):
        parts = [
            r(str(i), 1, u, v) for i, (u, v) in enumerate(edges) if mask & (1 << i)
        ]
        parts.append(r("parallel", 2, A, B))
        expected = {drive.component_id}
        for size in range(3):
            for middle in permutations((B, C), size):
                path = (A, *middle, G)
                steps = [
                    {
                        part.component_id
                        for part in parts
                        if {part.positive_node_id, part.negative_node_id} == {u, v}
                    }
                    for u, v in zip(path, path[1:], strict=False)
                ]
                if all(steps):
                    expected.update(*steps)
        assert driven_branches(circuit(*parts, drive), drive.component_id) == expected


def test_long_open_tail_and_ground_reference() -> None:
    drive, load = source(), r("R", 8)
    nodes = [A] + [uuid4() for _ in range(1100)]
    tail = [
        r(f"T{i}", 1, u, v)
        for i, (u, v) in enumerate(zip(nodes, nodes[1:], strict=False))
    ]
    net = m.Circuit(
        nodes=[m.CircuitNode(node_id=n) for n in [G, *nodes]],
        components=[drive, load, *tail],
        ground_node_id=nodes[-1],
    )
    active = driven_circuit(net)
    assert active.components == (drive, load) and active.ground_node_id == A
    assert net.ground_node_id == nodes[-1]


def test_complete_zero_degree_plane_with_phase_has_priority() -> None:
    d = measured("D", phase=None)
    records = [
        *d.definition.acoustic_measurements,
        *measured("V", V).definition.acoustic_measurements,
    ]
    d = replace(d, definition=replace(d.definition, acoustic_measurements=records))
    model = WorkspaceSimulation()
    result = model.refresh(
        project(circuit(source(), replace(speaker(d), positive_node_id=A)), d)
    )
    assert model.direction == (V, 0)
    assert result.acoustic and result.acoustic.total
    assert_allclose(result.acoustic.total.values, 10000, rtol=3e-12, atol=1e-12)


def test_rewire_same_ids_after_value_change() -> None:
    drive, load = source(), r("R", 8)
    original = circuit(drive, load)
    expected = {drive.component_id, load.component_id}
    branches = driven_branches(original, drive.component_id)
    assert branches == expected
    branches.clear()
    changed = replace(load, resistance_ohm=4)
    assert driven_circuit(circuit(drive, changed)).components == (drive, changed)
    disconnected = replace(changed, negative_node_id=B)
    assert driven_branches(circuit(drive, disconnected), drive.component_id) == {
        drive.component_id
    }
    assert driven_branches(original, drive.component_id) == expected
