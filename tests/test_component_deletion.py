"""Wire boundaries, electrical continuity and project data after symbol removal."""

from pathlib import Path
from unittest.mock import patch

import pytest
from test_free_wires import free
from test_schematic_contacts import endpoint, paths, roundtrip
from test_wiring import (
    drawing,
    line_session,
    node,
    pin,
    routed_network,
    routing_session,
)

from loudspeakerstudio.application import simulation
from loudspeakerstudio.application.contacts import degrees, locally_open
from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import Confirmation
from loudspeakerstudio.models.schematic import Target


@pytest.mark.parametrize("tool", [Tool.R, Tool.L, Tool.C])
def test_replace_series_capacitor(tool: Tool, tmp_path: Path) -> None:
    s, a, b = line_session()
    cap = s.place_symbol(Tool.C, (10, 3), series=True)
    before = s.project.active_version
    wires = drawing(s).routes
    changes = []
    s.on_change = lambda: changes.append(s.project)
    s.delete_symbol(cap)
    assert changes == [s.project]
    assert before.layout and before.layout.parts[-1].owner == cap
    assert paths(s) == [((3, 3), (8, 3)), ((12, 3), (19, 3))]
    assert [r.route_id for r in drawing(s).routes] == [r.route_id for r in wires]
    layout = drawing(s)
    anchors = layout.anchors(s.project.active_version.circuit)
    counts = degrees(layout, anchors)
    for x, outer in ((8, a), (12, b)):
        t = endpoint(s, (x, 3))
        assert locally_open(t, node(s, t), counts[t])
        assert node(s, t) == node(s, outer) is not None
    assert node(s, a) != node(s, b)
    s = roundtrip(s, tmp_path)
    replacement = s.place_symbol(tool, (10, 3), direct=True)
    assert cap != replacement
    assert node(s, a) == node(s, pin(replacement)) is not None
    assert node(s, b) == node(s, pin(replacement, True)) is not None
    assert node(s, a) != node(s, b)
    assert paths(s) == [((3, 3), (8, 3)), ((12, 3), (19, 3))]


@pytest.mark.parametrize("mixed", [False, True])
def test_preserve_wire_between_deleted_parts(mixed: bool, tmp_path: Path) -> None:
    s = ProjectSession()
    source = drawing(s).parts[0].owner
    ground = drawing(s).grounds[0].owner
    a = s.place_symbol(Tool.L, (10, 3))
    b = s.place_symbol(Tool.C, (20, 8))
    s.connect_wire(pin(source), pin(a))
    s.connect_wire(pin(a, True), pin(b), ((16, 3), (16, 8)))
    free(s, (10, 12), (16, 12))
    left, middle, independent = drawing(s).routes
    before = paths(s)
    edits = []
    s.on_change = lambda: edits.append(s.project)
    s.delete_selection({source, ground, a, b}, {left.route_id} if mixed else set())
    assert edits == [s.project]
    layout = drawing(s)
    assert layout.parts[0].owner == source and len(layout.parts) == 1
    assert layout.grounds[0].owner == ground
    assert paths(s) == before[int(mixed) :]
    assert (node(s, pin(source)) is None) == mixed
    assert layout.routes[-1] == independent
    wire = layout.routes[-2]
    assert wire.route_id == middle.route_id and wire.bends == middle.bends
    assert wire.start == endpoint(s, (12, 3)) and wire.end == endpoint(s, (18, 8))
    assert node(s, wire.start) == node(s, wire.end) is not None
    assert node(s, wire.start) not in {
        node(s, independent.start),
        node(s, pin(source)),
        node(s, pin(source, True)),
    }
    restored = roundtrip(s, tmp_path)
    restored.delete_wire(middle.route_id)
    assert drawing(restored).routes[-1] == independent


def test_direct_contact_without_wire_and_shared_contact_with_wire() -> None:
    s = routing_session()
    a = pin(drawing(s).parts[0].owner)
    coil = s.place_symbol(Tool.L, (5, 3), direct=True)
    s.delete_symbol(coil)
    assert node(s, a) is None and not drawing(s).routes and not drawing(s).junctions
    coil = s.place_symbol(Tool.L, (5, 3), direct=True)
    s.connect_wire(pin(coil), (3, 1), open_end=True)
    before = paths(s)
    s.delete_symbol(coil)
    assert paths(s) == before and drawing(s).routes[0].start == a
    assert node(s, a) == node(s, endpoint(s, (3, 1))) is not None
    assert len(drawing(s).junctions) == 1


@pytest.mark.parametrize("legs", [2, 3])
def test_delete_shared_pins_on_branch(legs: int) -> None:
    s = ProjectSession()
    a = s.place_symbol(Tool.R, (10, 8))
    b = s.place_symbol(Tool.C, (12, 10), 90, direct=True)
    s.connect_wire(pin(a, True), (7, 8), open_end=True)
    s.connect_wire(pin(b), (12, 4), open_end=True)
    if legs == 3:
        s.connect_wire(pin(b), (17, 8), open_end=True)
    original = paths(s)
    s.delete_selection({a, b}, set())
    layout = drawing(s)
    if legs == 2:
        assert paths(s) == [((7, 8), (12, 8), (12, 4))]
        assert len(layout.junctions) == 2
    else:
        assert paths(s) == original
        anchors = layout.anchors(s.project.active_version.circuit)
        assert degrees(layout, anchors)[endpoint(s, (12, 8))] == 3
    assert len({j.node for j in layout.junctions}) == 1


def test_delete_ground_on_shared_return() -> None:
    s = ProjectSession()
    g = Target(s.place_symbol(Tool.G, (10, 12)), "ground")
    h = Target(s.place_symbol(Tool.G, (20, 12)), "ground")
    s.connect_wire(g, h, ((10, 9), (20, 9)))
    original = paths(s)
    ground = s.project.active_version.circuit.ground_node_id
    s.delete_symbol(g.owner)
    end = endpoint(s, (10, 12))
    assert paths(s) == original
    assert node(s, end) == node(s, h) == ground
    s.delete_symbol(h.owner)
    assert paths(s) == original
    assert node(s, end) == node(s, endpoint(s, (20, 12))) != ground
    assert s.project.active_version.circuit.ground_node_id == ground


@pytest.mark.parametrize("ways", [2, 3])
def test_delete_driver_invalidates_results_preserves_data(
    ways: int, tmp_path: Path
) -> None:
    s, _ = routed_network(ways)
    model = s.simulation
    model.refresh(s.project)
    model.confirm(s.project, Confirmation(compatible=True))
    old = model.refresh(s.project)
    assert old.acoustic and old.electrical
    before = s.project
    parts = {c.reference: c for c in before.active_version.circuit.components}
    driver = parts["D0"].component_id
    original = paths(s)
    with patch.object(simulation, "calculate", wraps=simulation.calculate) as calc:
        s.delete_symbol(driver)
        result = model.refresh(s.project)
        assert calc.call_count == 1
        assert result is not old and result.acoustic is not old.acoustic
        assert result.electrical is not old.electrical
    assert paths(s) == original
    assert all(a is b for a, b in zip(s.project.drivers, before.drivers, strict=True))
    remaining = s.project.active_version.circuit.components
    assert remaining == tuple(c for c in parts.values() if c.component_id != driver)
    assert node(s, endpoint(s, (25, 3))) == parts["L"].negative_node_id
    assert node(s, endpoint(s, (25, 7))) == before.active_version.circuit.ground_node_id
    roundtrip(s, tmp_path)


@pytest.mark.parametrize("remove", ["start", "end", "both"])
def test_preserve_loop_after_pins_coincide(remove: str) -> None:
    s = ProjectSession()
    a = pin(s.place_symbol(Tool.C, (10, 6)))
    b = pin(s.place_symbol(Tool.R, (16, 6)))
    s.connect_wire(a, b, ((8, 2), (14, 2)))
    s.transform_symbol(b.owner, (10, 6))
    original = paths(s)
    owners = {"start": {a.owner}, "end": {b.owner}, "both": {a.owner, b.owner}}
    s.delete_selection(owners[remove], set())
    (loop,) = drawing(s).routes
    assert paths(s) == original and loop.start != loop.end
    assert node(s, loop.start) == node(s, loop.end) is not None
    assert {loop.start.owner, loop.end.owner}.isdisjoint(owners[remove])
