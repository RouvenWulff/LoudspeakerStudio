"""Electrical invariants of explicit routing and atomic edits."""

from dataclasses import replace
from pathlib import Path
from uuid import UUID

import pytest
from numpy.testing import assert_allclose
from test_acoustic import crossover
from test_project_files import _read

from loudspeakerstudio import models as m
from loudspeakerstudio.application import wiring
from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import Confirmation
from loudspeakerstudio.dev_schematic import example
from loudspeakerstudio.models.schematic import Layout, Placement, Target


def pin(uid: UUID, negative: bool = False) -> Target:
    return Target(uid, "negative" if negative else "positive")


def drawing(s: ProjectSession) -> Layout:
    layout = s.project.active_version.layout
    assert layout
    layout.anchors(s.project.active_version.circuit)
    return layout


def node(s: ProjectSession, t: Target) -> UUID | None:
    return drawing(s).anchors(s.project.active_version.circuit)[t][1]


def routing_session() -> ProjectSession:
    """Fixed routing fixture with the original upper lead on grid row three."""
    project = ProjectSession().project
    version = project.active_version
    assert version.layout
    source = replace(version.layout.parts[0], position=(3, 5))
    ground = replace(version.layout.grounds[0], position=source.anchor(False))
    layout = Layout(parts=(source,), grounds=(ground,))
    return ProjectSession(project.update_version(replace(version, layout=layout)))


def line_session() -> tuple[ProjectSession, Target, Target]:
    s = routing_session()
    a = pin(drawing(s).parts[0].owner)
    b = pin(s.place_symbol(Tool.D, (19, 5)))
    s.connect_wire(a, b)
    return s, a, b


@pytest.mark.parametrize("tool", [Tool.R, Tool.C, Tool.L, Tool.D])
@pytest.mark.parametrize("move", [False, True])
def test_series(tool: Tool, move: bool, tmp_path: Path) -> None:
    s, a, b = line_session()
    old = drawing(s).routes[0]
    if move:
        uid = s.place_symbol(tool, (10, 10))
    changes = []
    s.on_change = lambda: changes.append(s.project)
    if move:
        s.move_symbols({uid}, (0, -7), series=True)
    else:
        uid = s.place_symbol(tool, (10, 3), series=True)
    assert changes == [s.project]
    first, second = drawing(s).routes
    assert first.route_id == old.route_id and first.start == a and second.end == b
    assert {first.end, second.start} == {pin(uid), pin(uid, True)}
    assert node(s, a) != node(s, b) and None not in {node(s, a), node(s, b)}
    assert node(s, first.end) == node(s, a) and node(s, second.start) == node(s, b)
    assert drawing(s).parts[-1].rotation == (180 if tool == Tool.D else 0)
    original = s.project.active_version
    s.duplicate_version()
    s.delete_symbol(uid)
    left, right = drawing(s).routes
    assert left == replace(first, end=left.end) and right == replace(
        second, start=right.start
    )
    assert left.end.role == right.start.role == "junction"
    assert {j.position for j in drawing(s).junctions} == {(8, 3), (12, 3)}
    assert node(s, a) == node(s, left.end) is not None
    assert node(s, b) == node(s, right.start) is not None
    assert node(s, a) != node(s, b)
    file = tmp_path / "series.lss"
    p = s.project
    s.save(file)
    s.open_project(file)
    assert (
        s.project == p
        and s.project.crossover_versions.get(original.version_id) == original
    )


def test_tap_merge_split_and_prune() -> None:
    s, a, b = line_session()
    c = pin(s.place_symbol(Tool.C, (14, 10), 90))
    d = pin(s.place_symbol(Tool.R, (20, 10), 90))
    s.connect_wire(c, d)
    assert node(s, a) != node(s, c)
    s.connect_wire(c, (14, 3))
    j = Target(drawing(s).junctions[0].owner, "junction")
    assert len({node(s, t) for t in (a, b, c, d, j)}) == 1
    r = s.place_symbol(Tool.R, (8, 3), series=True)
    assert node(s, a) == node(s, pin(r)) != node(s, j)
    assert node(s, b) == node(s, j) == node(s, d) == node(s, c)
    before = s.project
    with pytest.raises(ValueError):
        s.connect_wire(j, c)
    assert before is s.project
    s.delete_wire(drawing(s).routes[-1].route_id)
    assert node(s, a) != node(s, b) != node(s, c) == node(s, d)
    assert not drawing(s).junctions
    s.connect_wire(c, (14, 3))
    s.delete_symbol(c.owner)
    # The two unselected legs at C now form a continuous bend to D.
    assert node(s, d) == node(s, b) is not None
    assert any((14, 8) in route.bends for route in drawing(s).routes)
    s.delete_wire(next(r.route_id for r in drawing(s).routes if r.end == b))
    assert not drawing(s).junctions and node(s, b) is None
    assert node(s, d) == node(s, pin(r, True)) != node(s, a)


def test_bend_and_vertical_reverse_insertion() -> None:
    s = routing_session()
    a = pin(drawing(s).parts[0].owner)
    b = pin(s.place_symbol(Tool.C, (13, 19), 90))
    s.connect_wire(b, a, ((13, 12), (13, 6), (13, 3)))
    assert drawing(s).routes[0].bends == ((13, 3),)
    c = pin(s.place_symbol(Tool.L, (20, 3)))
    s.connect_wire(c, (13, 3))
    assert len(drawing(s).junctions) == 1
    r = s.place_symbol(Tool.R, (13, 10), series=True)
    assert drawing(s).parts[-1].rotation == 90
    assert (
        node(s, b)
        == node(s, pin(r, True))
        != node(s, a)
        == node(s, c)
        == node(s, pin(r))
    )


def test_alternate_paths() -> None:
    s, a, b = line_session()
    s.connect_wire(a, b, ((3, 1), (19, 1)))
    old = s.project.active_version.circuit
    s.delete_wire(drawing(s).routes[-1].route_id)
    assert s.project.active_version.circuit is old
    s.connect_wire(a, b, ((3, 1), (19, 1)))
    r = s.place_symbol(Tool.R, (10, 3), series=True)
    assert node(s, a) == node(s, b) == node(s, pin(r)) == node(s, pin(r, True))
    s.delete_wire(drawing(s).routes[-1].route_id)
    assert node(s, a) != node(s, b)


def test_ground_reference_paths() -> None:
    # Two independent returns on a passive branch. Grounding the original
    # source positive is now a rejected short, covered by test_wire_contacts.
    s = routing_session()
    a = pin(s.place_symbol(Tool.C, (9, 1), 270))
    b = pin(s.place_symbol(Tool.R, (19, 1), 270))
    s.place_symbol(Tool.G, (9, -1), direct=True)
    s.connect_wire(a, b)
    g = Target(s.place_symbol(Tool.G, (19, 12)), "ground")
    h = Target(s.place_symbol(Tool.G, (9, 12)), "ground")
    s.connect_wire(g, b)
    s.connect_wire(a, h)
    ground = s.project.active_version.circuit.ground_node_id
    assert node(s, a) == node(s, b) == ground
    s.delete_wire(drawing(s).routes[0].route_id)
    assert node(s, a) == node(s, b) == ground
    s.delete_symbol(g.owner)
    (end,) = drawing(s).junctions
    assert end.position == (19, 12) and end.node == node(s, b) != ground
    assert node(s, a) == node(s, h) == ground
    assert node(s, pin(a.owner, True)) == ground


def test_crossing_and_ambiguous_edits() -> None:
    s, a, b = line_session()
    top = pin(s.place_symbol(Tool.R, (12, -1), 90), True)
    bottom = pin(s.place_symbol(Tool.C, (12, 10), 90))
    s.connect_wire(top, bottom)
    p = s.project
    assert node(s, top) != node(s, a)
    with pytest.raises(ValueError, match="single wire"):
        s.connect_wire(pin(b.owner, True), (12, 3))
    assert s.project is p and not drawing(s).junctions
    for pos in [(12, 3), (10, 3), (4, 3), (18, 3)]:
        assert wiring.insertion(s.project.active_version, pos, 0, 90) is None
    # The driver terminal itself is a valid boundary, one step beyond is not.
    slot = wiring.insertion(s.project.active_version, (17, 3), 0, 90)
    assert slot and slot.last == (19, 3)
    s.move_symbols({top.owner, bottom.owner}, (-4, 4), series=True)
    assert s.project.active_version.circuit is p.active_version.circuit
    assert len(drawing(s).routes) == 2


def test_unrouted_legacy_ambiguity() -> None:
    p, loads = crossover(2)
    s = ProjectSession(p)
    c = p.active_version.circuit
    a = pin(c.components[0].component_id)
    b = pin(next(part.component_id for part in c.components if part.reference == "L"))
    s.connect_wire(a, b, ((-11, 4), (-2, 4)))
    before = s.project
    with pytest.raises(ValueError, match="unrouted"):
        s.delete_wire(drawing(s).routes[0].route_id)
    with pytest.raises(ValueError, match="unrouted"):
        s.move_symbols({loads[0].component_id}, (0, 8), disconnect=True)
    assert s.project is before and before.active_version.circuit is c


def test_connected_branch_with_junctions() -> None:
    s = ProjectSession(example())
    original = s.project.active_version
    layout = drawing(s)
    owners = {p.owner for p in layout.parts[1:4]} | {layout.grounds[1].owner}
    s.move_symbols(owners, (2, -2))
    moved = drawing(s)
    assert moved.junctions[0] == layout.junctions[0]
    assert moved.junctions[1].position == (2, -8)
    assert moved.routes[6].bends == ((9, -8),)
    assert moved.routes[3] == layout.routes[3]
    assert s.project.active_version.circuit is original.circuit
    s.move_symbols(owners, (0, -3), disconnect=True)
    assert node(s, pin(layout.parts[1].owner)) is None
    assert node(s, pin(layout.parts[0].owner)) == node(s, pin(layout.parts[4].owner))
    assert node(s, pin(layout.parts[3].owner, True)) == original.circuit.ground_node_id
    assert drawing(s).junctions[1].position == (2, -11)


def test_unsafe_group_move_and_source_protection() -> None:
    s = ProjectSession(example())
    old = s.project
    source, series, *rest = drawing(s).parts
    with pytest.raises(ValueError, match="collapse"):
        s.move_symbols({series.owner, rest[0].owner}, (-2, 0))
    assert s.project is old and not s.modified
    s.move_symbols({source.owner, series.owner}, (-3, -1))
    assert s.project.active_version.circuit is old.active_version.circuit
    s = routing_session()
    source = drawing(s).parts[0]
    r = s.place_symbol(Tool.R, (13, 3))
    s.connect_wire(pin(source.owner), pin(r))
    s.move_symbols({source.owner, r}, (4, 4), disconnect=True)
    assert drawing(s).grounds[0].position == (7, 11)
    assert (
        node(s, pin(source.owner, True))
        == s.project.active_version.circuit.ground_node_id
    )


def routed_network(ways: int) -> tuple[ProjectSession, m.Project]:
    """Build the existing measured-load fixture from open pins and individual wires."""
    p, _ = crossover(ways)
    c = p.active_version.circuit
    parts = {part.reference: part.component_id for part in c.components}
    opened = replace(
        c,
        components=tuple(
            replace(part, positive_node_id=None, negative_node_id=None)
            for part in c.components
        ),
    )
    positions = {
        "V": (3, 5),
        "L": (10, 3),
        "C": (10, 14),
        "Cm": (10, 25),
        "Lm": (18, 25),
        "D0": (25, 5),
        "D1": (25, 16),
        "D2": (25, 27),
    }
    layout = Layout(
        parts=tuple(
            Placement(uid, positions[k], 90 if k.startswith(("V", "D")) else 0)
            for k, uid in parts.items()
        )
    )
    s = ProjectSession(
        p.update_version(replace(p.active_version, circuit=opened, layout=layout))
    )

    def ground(x: int, y: int) -> Target:
        return Target(s.place_symbol(Tool.G, (x, y)), "ground")

    s.connect_wire(pin(parts["V"], True), ground(3, 9))
    for i, ref in enumerate(("L", "C", "Cm")[:ways]):
        driver = parts[f"D{i}"]
        y = 3 + 11 * i
        if i == 0:
            s.connect_wire(pin(parts["V"]), pin(parts[ref]))
        elif i == 1:
            s.connect_wire(pin(parts[ref]), (6, 3))
        else:
            s.connect_wire(pin(parts[ref]), (6, 14))
        if i == 2:
            s.connect_wire(pin(parts[ref], True), pin(parts["Lm"]))
            ref = "Lm"
        s.connect_wire(pin(parts[ref], True), pin(driver))
        s.connect_wire(pin(driver, True), ground(25, y + 6))
    return s, p


@pytest.mark.parametrize("ways", [2, 3])
def test_equivalence(ways: int, tmp_path: Path) -> None:
    s, p = routed_network(ways)
    direct = ProjectSession(p)
    for session in (s, direct):
        session.simulation.refresh(session.project)
        session.simulation.confirm(session.project, Confirmation(compatible=True))
    reference = direct.simulation.refresh(p)
    model = s.simulation
    original = model.refresh(s.project)
    assert original.electrical and reference.electrical
    assert original.acoustic and original.acoustic.total
    assert reference.acoustic and reference.acoustic.total
    assert_allclose(
        original.electrical.input_impedance_ohm,
        reference.electrical.input_impedance_ohm,
        rtol=3e-12,
        atol=1e-12,
    )
    assert_allclose(
        original.acoustic.total.values,
        reference.acoustic.total.values,
        rtol=3e-12,
        atol=1e-12,
    )
    for key, curve in original.acoustic.individuals.items():
        assert_allclose(
            curve.values,
            reference.acoustic.individuals[key].values,
            rtol=3e-12,
            atol=1e-12,
        )
    layout = drawing(s)
    owners = {
        p.owner for p in layout.parts if p.position[1] in (3, 5) and p.position[0] > 3
    }
    owners.add(layout.grounds[1].owner)
    s.move_symbols(owners, (1, 1))
    assert model.refresh(s.project) is original
    path = tmp_path / "routed.lss"
    s.save(path)
    restored = ProjectSession()
    restored.open_project(path)
    assert restored.project.crossover_versions == s.project.crossover_versions
    copy = tmp_path / "copy.lss"
    restored.save(copy)
    assert _read(path) == _read(copy)
    assert all(
        a.definition is b.definition
        for a, b in zip(s.project.drivers, p.drivers, strict=True)
    )
    s.move_symbols(owners, (2, 1), disconnect=True)
    result = model.refresh(s.project)
    assert result is not original and result.inactive
    assert result.electrical and result.acoustic and result.acoustic.total
    assert len(result.electrical.drivers) == ways - 1


@pytest.mark.parametrize(
    "kind", ["low", "high", "low2", "high2", "notch", "zobel", "bridge"]
)
def test_wired_filter_reference(kind: str) -> None:
    """Independent dividers and a balanced bridge at five frequencies."""
    import numpy as np

    from loudspeakerstudio.simulation import electrical_response, solve_network

    s = routing_session()
    source = pin(drawing(s).parts[0].owner)
    ground = Target(drawing(s).grounds[0].owner, "ground")
    freq = np.array([20.0, 125.0, 1000.0, 5000.0, 20000.0])
    jw = 2j * np.pi * freq
    coil = 0.51 + jw * 0.001
    cap = 1 / (jw * 10e-6)
    high = kind.startswith("high")
    first = s.place_symbol(Tool.C if high else Tool.L, (10, 3))
    s.connect_wire(source, pin(first))
    load = s.place_symbol(Tool.R, (20, 9), 90)
    s.connect_wire(pin(first, True), pin(load))
    s.connect_wire(pin(load, True), ground)
    series = cap if high else coil
    shunt = 1 + 0 * jw
    if kind in {"low2", "high2", "notch", "zobel"}:
        sequence = {
            "low2": [Tool.C],
            "high2": [Tool.L],
            "notch": [Tool.R, Tool.L, Tool.C],
            "zobel": [Tool.R, Tool.C],
        }[kind]
        previous: Target | tuple[int, int] = (15, 3)
        for i, tool in enumerate(sequence):
            part = s.place_symbol(tool, (15, 8 + 6 * i), 90)
            s.connect_wire(previous, pin(part))
            previous = pin(part, True)
        s.connect_wire(previous, Target(s.place_symbol(Tool.G, (15, 27)), "ground"))
        branch = {
            "low2": cap,
            "high2": coil,
            "notch": 1 + coil + cap,
            "zobel": 1 + cap,
        }[kind]
        shunt = branch / (1 + branch)
    if kind == "bridge":
        second = s.place_symbol(Tool.L, (10, 18))
        other = s.place_symbol(Tool.R, (20, 24), 90)
        bridge = s.place_symbol(Tool.R, (24, 12), 90)
        s.connect_wire(pin(second), (5, 3))
        s.connect_wire(pin(second, True), pin(other))
        s.connect_wire(
            pin(other, True), Target(s.place_symbol(Tool.G, (20, 28)), "ground")
        )
        s.connect_wire(pin(load), pin(bridge))
        s.connect_wire(pin(bridge, True), pin(other), ((24, 22),))
    result = solve_network(s.project.active_version.circuit, freq)
    expected = (series + shunt) / (2 if kind == "bridge" else 1)
    assert_allclose(
        electrical_response(result).input_impedance_ohm,
        expected,
        rtol=3e-12,
        atol=1e-12,
    )
    assert_allclose(
        result.branch_voltages_v[load],
        2.83 * shunt / (series + shunt),
        rtol=3e-12,
        atol=1e-12,
    )


def test_connected_move_does_not_splice() -> None:
    s, a, b = line_session()
    other = s.place_symbol(Tool.R, (10, 12))
    s.connect_wire(pin(other), pin(b.owner, True), ((8, 8), (19, 8)))
    old = s.project.active_version
    s.move_symbols({other}, (0, -9), series=True)
    assert s.project.active_version.circuit is old.circuit
    assert len(drawing(s).routes) == 2 and node(s, a) != node(s, pin(other))


def test_detach_at_shared_junction() -> None:
    s, a, b = line_session()
    one = pin(s.place_symbol(Tool.R, (10, 10), 90))
    two = pin(s.place_symbol(Tool.C, (15, 10), 90))
    s.connect_wire(one, (10, 3))
    j = Target(drawing(s).junctions[0].owner, "junction")
    # Restore a legacy drawing where two legs partly overlap. New strokes
    # must leave via the clear side of the junction.
    s.connect_wire(two, j, ((15, 1), (10, 1)))
    layout = drawing(s)
    legacy = replace(layout.routes[-1], bends=((15, 5), (10, 5)))
    s.set_layout(replace(layout, routes=(*layout.routes[:-1], legacy)))
    common = node(s, a)
    s.move_symbols({one.owner, two.owner}, (1, 5), disconnect=True)
    assert node(s, a) == node(s, b) == common
    assert node(s, one) == node(s, two) != common
    assert None not in {node(s, one), node(s, b)}
    layout = drawing(s)
    assert not layout.junctions
    through, moved = layout.routes
    assert (through.start, through.end, through.bends) == (a, b, ())
    assert (moved.start, moved.end) == (one, two)
    assert moved.bends == ((11, 8), (11, 10), (16, 10))
