"""Direct contacts, wire boundaries and local normalization on real snapshots."""

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from numpy.testing import assert_allclose
from test_project_files import _read
from test_wiring import (
    drawing,
    line_session,
    node,
    pin,
    routed_network,
    routing_session,
)

from loudspeakerstudio import models as m
from loudspeakerstudio.application import wiring
from loudspeakerstudio.application.contacts import degrees
from loudspeakerstudio.application.schematic import MoveFeedback, Tool, move
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import Confirmation
from loudspeakerstudio.models.schematic import Point, Target
from loudspeakerstudio.simulation import electrical_response, solve_network


def endpoint(s: ProjectSession, pos: Point) -> Target:
    (j,) = (j for j in drawing(s).junctions if j.position == pos)
    return Target(j.owner, "junction")


def paths(s: ProjectSession) -> list[tuple[Point, ...]]:
    layout = drawing(s)
    anchors = layout.anchors(s.project.active_version.circuit)
    return [wiring.points(r, anchors) for r in layout.routes]


def roundtrip(s: ProjectSession, folder: Path) -> ProjectSession:
    path = folder / "edit.lss"
    s.save(path)
    restored = ProjectSession()
    assert restored.open_project(path)
    assert restored.project.crossover_versions == s.project.crossover_versions
    copy = folder / "copy.lss"
    restored.save(copy)
    assert _read(path) == _read(copy)
    return restored


@pytest.mark.parametrize("move", [False, True])
def test_shunt_and_local_cleanup(move: bool, tmp_path: Path) -> None:
    s, a, b = line_session()
    original = drawing(s).routes
    if move:
        c = s.place_symbol(Tool.C, (10, 12), 90)
        s.move_symbols({c}, (0, -7), series=True, direct=True)
    else:
        c = s.place_symbol(Tool.C, (10, 5), 90, series=True, direct=True)
    j = endpoint(s, (10, 3))
    assert node(s, a) == node(s, b) == node(s, j) == node(s, pin(c)) is not None
    assert node(s, pin(c, True)) is None
    assert paths(s) == [((3, 3), (10, 3)), ((10, 3), (19, 3))]
    s = roundtrip(s, tmp_path)
    previous = s.project.active_version
    s.duplicate_version()
    s.delete_symbol(c)
    assert drawing(s).routes == original and not drawing(s).junctions
    assert s.project.crossover_versions.get(previous.version_id) is previous
    assert previous.layout and len(previous.layout.junctions) == 1


@pytest.mark.parametrize("ground", [False, True])
@pytest.mark.parametrize("where", ["wire", "junction", "pin", "free"])
def test_deliberate_destination(ground: bool, where: str) -> None:
    s, a, b = line_session()
    x, y = 10, 3
    if where == "junction":
        s.connect_wire((x, y), (10, 1), open_end=True)
    if where == "free":
        s.connect_wire((x, y), (10, 7), open_end=True)
        y = 7
    if where == "pin":
        x = 19
    before = len(drawing(s).routes)
    if ground:
        placed = s.place_symbol(Tool.G, (x, y), direct=True, series=True)
        t = Target(placed, "ground")
        assert node(s, a) == s.project.active_version.circuit.ground_node_id
        assert len(drawing(s).grounds) == 2
    else:
        placed = s.place_symbol(Tool.C, (x, y + 2), 90, direct=True, series=True)
        t = pin(placed)
    assert node(s, a) == node(s, b) == node(s, t) is not None
    assert len(drawing(s).routes) == before + int(where == "wire")
    layout = drawing(s)
    counts = degrees(layout, layout.anchors(s.project.active_version.circuit))
    assert counts[t] == {"wire": 3, "junction": 4, "pin": 3, "free": 2}[where]


def test_both_pins_and_separation(tmp_path: Path) -> None:
    s = routing_session()
    a = pin(drawing(s).parts[0].owner)
    b = pin(s.place_symbol(Tool.R, (9, 3)))
    coil = s.place_symbol(Tool.L, (5, 3), direct=True)
    assert node(s, a) == node(s, pin(coil)) != node(s, pin(coil, True)) == node(s, b)
    assert None not in {node(s, a), node(s, b)}
    assert not drawing(s).routes
    s = roundtrip(s, tmp_path)
    c = s.project.active_version.circuit
    s.move_symbols({coil}, (0, 3))
    assert s.project.active_version.circuit is c
    assert {frozenset(path) for path in paths(s)} == {
        frozenset(((3, 3), (3, 6))),
        frozenset(((7, 3), (7, 6))),
    }
    leads = paths(s)
    s.delete_symbol(coil)
    assert paths(s) == leads
    assert node(s, a) == node(s, endpoint(s, (3, 6))) is not None
    assert node(s, b) == node(s, endpoint(s, (7, 6))) is not None
    assert node(s, a) != node(s, b)


def test_crossing_body_and_series_priority() -> None:
    s, a, b = line_session()
    top = pin(s.place_symbol(Tool.R, (10, -1), 90), True)
    bottom = pin(s.place_symbol(Tool.L, (10, 11), 90))
    s.connect_wire(top, bottom)
    p = s.project
    with pytest.raises(ValueError, match="crossings"):
        s.connect_wire((10, 3), (15, 5), open_end=True)
    assert s.project is p
    for pos in [(10, 5), (15, 3)]:
        uid = s.place_symbol(Tool.C, pos, 90, direct=True)
        assert node(s, pin(uid)) is node(s, pin(uid, True)) is None
    assert not drawing(s).junctions and node(s, a) != node(s, top)
    coil = s.place_symbol(Tool.L, (6, 3), 90, series=True, direct=True)
    assert node(s, a) == node(s, pin(coil)) != node(s, pin(coil, True)) == node(s, b)
    assert len(drawing(s).routes) == 3


@pytest.mark.parametrize("bend", [False, True])
def test_join_free_ends(bend: bool, tmp_path: Path) -> None:
    s = routing_session()
    a = pin(drawing(s).parts[0].owner)
    y = 8 if bend else 3
    b = pin(s.place_symbol(Tool.R, (20, y)))
    s.connect_wire(a, (7, 3), open_end=True)
    s.connect_wire(b, (13, y), open_end=True)
    assert node(s, a) != node(s, b)
    s = roundtrip(s, tmp_path)
    s.connect_wire(endpoint(s, (7, 3)), endpoint(s, (13, y)))
    assert not drawing(s).junctions and node(s, a) == node(s, b) is not None
    (path,) = paths(s)
    expected = ((3, 3), (13, 3), (13, 8), (18, 8)) if bend else ((3, 3), (18, 3))
    assert path in (expected, expected[::-1])
    roundtrip(s, tmp_path)


def test_open_extension_and_contact_motion() -> None:
    s = routing_session()
    a = pin(drawing(s).parts[0].owner)
    s.connect_wire(a, (8, 3), open_end=True)
    s.connect_wire(endpoint(s, (8, 3)), (11, 7), open_end=True)
    assert paths(s) == [((3, 3), (11, 3), (11, 7))]
    d = s.place_symbol(Tool.D, (11, 9), direct=True)
    assert node(s, a) == node(s, pin(d))
    c = s.project.active_version.circuit
    s.move_symbols({d}, (0, 2))
    assert paths(s) == [((3, 3), (11, 3), (11, 9))]
    assert not drawing(s).junctions and s.project.active_version.circuit is c
    s.move_symbols({d}, (2, 0), disconnect=True)
    assert node(s, pin(d)) is None
    assert node(s, endpoint(s, (11, 9))) == node(s, a)
    s.delete_wire(drawing(s).routes[0].route_id)
    assert not drawing(s).junctions and node(s, a) is None


def test_shared_branch_and_remaining_paths(tmp_path: Path) -> None:
    s, a, b = line_session()
    c = s.place_symbol(Tool.C, (10, 5), 90, direct=True)
    r = s.place_symbol(Tool.R, (15, 9), 90)
    j = endpoint(s, (10, 3))
    s.connect_wire(j, pin(r), ((10, 6), (15, 6)))
    s.connect_wire(a, b, ((3, 1), (19, 1)))
    old = paths(s)
    s.move_symbols({c, r}, (0, 8), disconnect=True)
    assert node(s, a) == node(s, b) != node(s, pin(c)) == node(s, pin(r))
    assert node(s, pin(c)) is not None
    assert old[-1] in paths(s) and ((3, 3), (19, 3)) in paths(s)
    assert ((10, 11), (10, 14), (15, 14), (15, 15)) in paths(s)
    s = roundtrip(s, tmp_path)
    s.delete_wire(drawing(s).routes[0].route_id)
    assert node(s, a) == node(s, b) is not None


@pytest.mark.parametrize("disconnect", [False, True])
@pytest.mark.parametrize("mixed", [False, True])
@pytest.mark.parametrize("dy", [4, 6])
def test_wire_drag(disconnect: bool, mixed: bool, tmp_path: Path, dy: int) -> None:
    s, a, b = line_session()
    old = s.project.active_version.circuit
    (r,) = drawing(s).routes
    s.move_symbols(
        {b.owner} if mixed else set(),
        (0, dy),
        wire_ids={r.route_id},
        disconnect=disconnect,
    )
    assert drawing(s).routes[0].route_id == r.route_id
    y = 3 + dy
    if disconnect:
        assert paths(s) == [((3, y), (19, y))]
        assert node(s, a) is None
        assert (node(s, b) is not None) == mixed
        if y == 7:
            # The original four-step drag lands on the source return and
            # either the fixed driver's negative pin or the moving positive.
            assert not drawing(s).junctions
            assert node(s, pin(b.owner, not mixed)) == old.ground_node_id
            assert node(s, drawing(s).routes[0].start) == old.ground_node_id
        else:
            assert len(drawing(s).junctions) == 2 - int(mixed)
            assert node(s, endpoint(s, (3, y))) != old.ground_node_id
    else:
        assert paths(s) == [((3, 3), (3, y), (19, y)) + (() if mixed else ((19, 3),))]
        assert s.project.active_version.circuit is old
    roundtrip(s, tmp_path)


def test_protected_bulk_delete_and_atomic_failure() -> None:
    s, p = routed_network(2)
    layout = drawing(s)
    ids = {
        c.reference: c.component_id for c in s.project.active_version.circuit.components
    }
    before = s.project
    edits = []
    s.on_change = lambda: edits.append(s.project)
    with pytest.raises(ValueError, match="Unknown wire"):
        s.delete_selection({ids["D0"]}, {ids["V"]})
    assert s.project is before and not edits
    selected = {ids[k] for k in ("V", "D0", "L")}
    s.delete_selection(selected, {r.route_id for r in layout.routes[:2]})
    assert edits == [s.project]
    assert {c.reference for c in s.project.active_version.circuit.components} == {
        "V",
        "C",
        "D1",
    }
    assert all(
        x.definition is y.definition
        for x, y in zip(s.project.drivers, p.drivers, strict=True)
    )
    assert node(s, pin(ids["D1"])) == node(s, pin(ids["C"], True)) is not None
    assert node(s, pin(ids["V"])) is None


def test_direct_low_pass_analytical() -> None:
    s = routing_session()
    coil = s.place_symbol(Tool.L, (5, 3), direct=True)
    load = s.place_symbol(Tool.R, (16, 5), 90)
    s.connect_wire(pin(coil, True), (12, 3), open_end=True)
    s.connect_wire(endpoint(s, (12, 3)), pin(load))
    s.place_symbol(Tool.G, (16, 7), direct=True)
    s.place_symbol(Tool.C, (11, 5), 90, direct=True)
    s.place_symbol(Tool.G, (11, 7), direct=True)
    freq = np.array([20.0, 125.0, 1000.0, 5000.0, 20000.0])
    jw = 2j * np.pi * freq
    parallel = 1 / (1 + 10e-6 * jw)
    impedance = 0.48 + 1e-3 * jw + parallel
    result = solve_network(s.project.active_version.circuit, freq)
    assert_allclose(
        electrical_response(result).input_impedance_ohm,
        impedance,
        rtol=3e-12,
        atol=1e-12,
    )
    assert_allclose(
        result.branch_voltages_v[load],
        2.83 * parallel / impedance,
        rtol=3e-12,
        atol=1e-12,
    )


@pytest.mark.parametrize("ways", [2, 3])
def test_direct_shunt_equivalence(ways: int, tmp_path: Path) -> None:
    s, p = routed_network(ways)
    cap = s.place_symbol(Tool.C, (18, 5), 90, direct=True)
    ground = s.place_symbol(Tool.G, (18, 7), direct=True)
    v = p.active_version
    circuit = v.circuit
    coil = next(c for c in circuit.components if c.reference == "L")
    extra = m.Capacitor(
        reference="Shunt",
        capacitance_f=10e-6,
        positive_node_id=coil.negative_node_id,
        negative_node_id=circuit.ground_node_id,
    )
    equivalent = replace(circuit, components=(*circuit.components, extra))
    control = ProjectSession(p.update_version(replace(v, circuit=equivalent)))
    for session in (s, control):
        session.simulation.refresh(session.project)
        session.simulation.confirm(session.project, Confirmation(compatible=True))
    ref = control.simulation.refresh(control.project)
    result = s.simulation.refresh(s.project)
    assert result.electrical and ref.electrical
    assert (
        result.acoustic
        and result.acoustic.total
        and ref.acoustic
        and ref.acoustic.total
    )
    assert_allclose(
        result.electrical.input_impedance_ohm,
        ref.electrical.input_impedance_ohm,
        rtol=3e-12,
        atol=1e-12,
    )
    assert_allclose(
        result.acoustic.total.values, ref.acoustic.total.values, rtol=3e-12, atol=1e-12
    )
    assert result.electrical.drivers.keys() == ref.electrical.drivers.keys()
    for key, transfer in ref.electrical.drivers.items():
        assert_allclose(
            result.electrical.drivers[key].transfer,
            transfer.transfer,
            rtol=3e-12,
            atol=1e-12,
        )
        assert_allclose(
            result.acoustic.individuals[key].values,
            ref.acoustic.individuals[key].values,
            rtol=3e-12,
            atol=1e-12,
        )
    s.connect_wire((15, 3), (15, 1), open_end=True)
    assert s.simulation.refresh(s.project) is result
    s.delete_wire(drawing(s).routes[-1].route_id)
    assert s.simulation.refresh(s.project) is result
    s.move_symbols({cap, ground}, (2, 1))
    assert s.simulation.refresh(s.project) is result
    s.move_symbols({cap, ground}, (1, 1), disconnect=True)
    assert node(s, pin(cap)) is None
    assert node(s, pin(cap, True)) == circuit.ground_node_id
    partial = s.simulation.refresh(s.project)
    assert partial.electrical and cap in partial.inactive
    roundtrip(s, tmp_path)


def test_detach_keeps_other_three_arms_and_their_ids() -> None:
    s, a, b = line_session()
    s.connect_wire((11, 3), (11, 1), open_end=True)
    j = endpoint(s, (11, 3))
    c = s.place_symbol(Tool.C, (11, 10), 90)
    s.connect_wire(j, pin(c))
    original = drawing(s)
    geometry = paths(s)
    s.move_symbols({c}, (4, 4), disconnect=True)
    assert node(s, a) == node(s, b) == node(s, j) is not None
    assert paths(s) == geometry and drawing(s).routes[:-1] == original.routes[:-1]
    assert node(s, pin(c)) is None
    free = endpoint(s, (11, 8))
    assert node(s, free) == node(s, j)
    s.delete_wire(original.routes[-1].route_id)
    assert endpoint(s, (11, 3)) == j
    assert len(drawing(s).junctions) == 2
    s.delete_wire(original.routes[-2].route_id)
    assert not drawing(s).junctions and paths(s) == [((3, 3), (19, 3))]


def test_two_selected_leads_split_from_fixed_tap() -> None:
    s, a, b = line_session()
    s.connect_wire((11, 3), (11, 8), open_end=True)
    left, right, branch = drawing(s).routes
    s.move_symbols(
        set(), (0, 2), wire_ids={left.route_id, right.route_id}, disconnect=True
    )
    assert paths(s) == [((3, 5), (19, 5)), ((11, 3), (11, 8))]
    assert drawing(s).routes[-1] == branch
    assert node(s, a) is node(s, b) is None
    assert node(s, endpoint(s, (3, 5))) != node(s, endpoint(s, (11, 3)))
    assert len(drawing(s).junctions) == 4
    s.delete_selection(set(), {r.route_id for r in drawing(s).routes})
    assert not drawing(s).routes and not drawing(s).junctions
    assert len(s.project.active_version.circuit.nodes) == 1


def test_source_and_detached_ground_group() -> None:
    s, a, b = line_session()
    (g,) = drawing(s).grounds
    ground = s.project.active_version.circuit.ground_node_id
    s.move_symbols({a.owner}, (1, 2), disconnect=True)
    assert drawing(s).grounds[0].position == (4, 9)
    assert node(s, pin(a.owner, True)) == node(s, Target(g.owner, "ground")) == ground
    assert node(s, a) is None
    assert paths(s) == [((3, 3), (19, 3))]
    s.delete_selection({a.owner, g.owner, b.owner}, set())
    assert drawing(s).grounds[0].owner == g.owner
    assert drawing(s).parts[0].owner == a.owner and len(drawing(s).parts) == 1
    assert paths(s) == [((3, 3), (19, 3))]
    assert node(s, endpoint(s, (3, 3))) == node(s, endpoint(s, (19, 3))) is not None
    assert node(s, a) is None


def test_parallel_wire_drag_and_invalid_mixed_delete_are_atomic() -> None:
    s, a, _ = line_session()
    before = s.project
    (r,) = drawing(s).routes
    with pytest.raises(ValueError, match="Drag across"):
        s.move_symbols(set(), (2, 0), wire_ids={r.route_id})
    with pytest.raises(ValueError, match="Unknown symbol"):
        s.delete_selection({a.owner, r.route_id}, {r.route_id})
    assert s.project is before


@pytest.mark.parametrize(
    "target", ["ends", "terminals", "branches", "junctions", "series"]
)
def test_detach_and_reconnect_in_one_edit(target: str, tmp_path: Path) -> None:
    s, a, b = line_session()
    uid = s.place_symbol(Tool.R, (10, 3), 180, series=True)
    old = s.project.active_version.circuit.components[-1]
    assert node(s, pin(uid)) == node(s, b) != node(s, a)
    if target in {"branches", "junctions"}:
        left = pin(s.place_symbol(Tool.L, (8, 5), 90), True)
        right = pin(s.place_symbol(Tool.C, (12, 5), 90), True)
        for t, x in ((left, 8), (right, 12)):
            s.connect_wire(t, (x, 15), open_end=True)
            if target == "junctions":
                s.connect_wire((x, 11), (x + 1, 11), open_end=True)
    else:
        x = 6 if target == "terminals" else 2
        left = pin(s.place_symbol(Tool.L, (x, 11)), True)
        right = pin(s.place_symbol(Tool.C, (20 - x, 11)))
        if target == "ends":
            s.connect_wire(left, (8, 11), open_end=True)
            s.connect_wire(right, (12, 11), open_end=True)
        if target == "series":
            s.connect_wire(left, right)
    before = s.project
    original = paths(s)[:2]
    changes = []
    s.on_change = lambda: changes.append(s.project)
    feedback = MoveFeedback()
    predicted = move(
        before.active_version, {uid}, (0, 8), disconnect=True, feedback=feedback
    )
    assert s.project is before and not changes
    assert feedback.cuts == {(8, 3), (12, 3)}
    assert set(feedback.contacts) == {(8, 11), (12, 11)}
    assert (feedback.insertion is not None) == (target == "series")
    s.move_symbols({uid}, (0, 8), disconnect=True)
    assert changes == [s.project]
    assert paths(s)[:2] == original
    assert node(s, endpoint(s, (8, 3))) == node(s, a) is not None
    assert node(s, endpoint(s, (12, 3))) == node(s, b) is not None
    assert (
        node(s, pin(uid)) == node(s, right) != node(s, left) == node(s, pin(uid, True))
    )
    assert None not in {node(s, left), node(s, right)}
    part = next(
        c for c in s.project.active_version.circuit.components if c.component_id == uid
    )
    assert (
        replace(
            part,
            positive_node_id=old.positive_node_id,
            negative_node_id=old.negative_node_id,
        )
        == old
    )
    assert next(t for t in drawing(s).parts if t.owner == uid).rotation == 180
    assert predicted.layout
    anchors = predicted.layout.anchors(predicted.circuit)
    for pin_id, dest in ((pin(uid), right), (pin(uid, True), left)):
        assert anchors[pin_id][1] == anchors[dest][1] is not None
    assert paths(s) == [wiring.points(r, anchors) for r in predicted.layout.routes]
    s.on_change = None
    roundtrip(s, tmp_path)


@pytest.mark.parametrize(
    "case", ["group", "mixed", "crossing", "body", "group_body", "mixed_body"]
)
def test_detached_contact_requires_free_pin(case: str) -> None:
    s, a, b = line_session()
    uid = s.place_symbol(Tool.C, (10, 3), series=True)
    owners = {uid}
    wires = set()
    x = 10 if case.endswith("body") else 8
    fixed = pin(s.place_symbol(Tool.L, (x, 5), 90), True)
    s.connect_wire(fixed, (x, 16), open_end=True)
    if case.startswith("group"):
        owners.add(s.place_symbol(Tool.C, (16, 3)))
    elif case.startswith("mixed"):
        wires.add(drawing(s).routes[1].route_id)
    elif case == "crossing":
        other = pin(s.place_symbol(Tool.R, (2, 11)), True)
        s.connect_wire(other, (9, 11), open_end=True)
    feedback = MoveFeedback()
    move(
        s.project.active_version,
        owners,
        (0, 8),
        disconnect=True,
        wire_ids=wires,
        feedback=feedback,
    )
    expected = case in ("group", "mixed")
    assert feedback.contacts == (((8, 11),) if expected else ())
    assert not feedback.insertion
    s.move_symbols(owners, (0, 8), disconnect=True, wire_ids=wires)
    assert node(s, pin(uid)) == (node(s, fixed) if expected else None)
    assert node(s, fixed) not in {node(s, pin(uid, True)), None}
    assert node(s, a) != node(s, b)
    if case.startswith("mixed"):
        assert node(s, pin(uid, True)) is not None
    else:
        assert node(s, pin(uid, True)) is None


def test_reconnected_driver_restores_response_and_identity() -> None:
    s, _ = routed_network(2)
    s.simulation.refresh(s.project)
    s.simulation.confirm(s.project, Confirmation(compatible=True))
    original = s.simulation.refresh(s.project)
    assert original.electrical and original.acoustic and original.acoustic.total
    before = s.project.active_version.circuit
    driver = next(c for c in before.components if c.reference == "D0")
    original_paths = paths(s)
    for _ in range(2):
        s.move_symbols({driver.component_id}, (6, 0), disconnect=True)
        partial = s.simulation.refresh(s.project)
        assert partial.electrical and driver.component_id in partial.inactive
        assert driver.component_id not in partial.electrical.drivers
        assert partial.acoustic and partial.acoustic.total
        assert paths(s) == original_paths
        s.move_symbols({driver.component_id}, (-6, 0), disconnect=True)
        assert paths(s) == original_paths and s.project.active_version.circuit == before
        result = s.simulation.refresh(s.project)
        assert result.electrical and result.acoustic and result.acoustic.total
        assert_allclose(
            result.electrical.input_impedance_ohm,
            original.electrical.input_impedance_ohm,
            rtol=3e-12,
            atol=1e-12,
        )
        assert_allclose(
            result.acoustic.total.values,
            original.acoustic.total.values,
            rtol=3e-12,
            atol=1e-12,
        )


def test_detach_one_pin_and_reconnect_only_the_other() -> None:
    s, a, b = line_session()
    cap = s.place_symbol(Tool.C, (9, 5), 90, direct=True)
    ref = s.project.active_version.circuit.ground_node_id
    g = s.place_symbol(Tool.G, (9, 7), direct=True)
    assert node(s, pin(cap)) == node(s, a)
    assert node(s, pin(cap, True)) == ref
    s.move_symbols({cap}, (4, 0), disconnect=True)
    assert node(s, pin(cap)) == node(s, a) == node(s, b) is not None
    assert node(s, pin(cap, True)) is None
    assert paths(s) == [((3, 3), (13, 3)), ((13, 3), (19, 3))]
    s.move_symbols({g}, (4, 0), disconnect=True)
    assert node(s, pin(cap, True)) == node(s, Target(g, "ground")) == ref
    s.move_symbols({g}, (-2, -4), disconnect=True)
    assert node(s, a) == node(s, b) == ref
    assert node(s, pin(cap, True)) is None
    assert node(s, endpoint(s, (11, 3))) == ref


def test_reconnect_to_already_grounded_terminal() -> None:
    s = routing_session()
    source = drawing(s).parts[0].owner
    g = drawing(s).grounds[0].owner
    s.move_symbols({g}, (6, 3), disconnect=True)
    feedback = MoveFeedback()
    candidate = move(
        s.project.active_version, {g}, (-6, -3), disconnect=True, feedback=feedback
    )
    assert feedback.contacts == ((3, 7),)
    s.move_symbols({g}, (-6, -3), disconnect=True)
    assert s.project.active_version == candidate
    assert node(s, pin(source, True)) == node(s, Target(g, "ground")) is not None
    assert not drawing(s).routes
