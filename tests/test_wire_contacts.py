"""Exact route contacts in the electrical graph, independent of screen geometry."""

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from numpy.testing import assert_allclose
from test_schematic_contacts import endpoint, roundtrip
from test_wiring import drawing, node, pin, routing_session

from loudspeakerstudio.application import wiring
from loudspeakerstudio.application.contacts import degrees
from loudspeakerstudio.application.route_contacts import Grid
from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import ComponentState
from loudspeakerstudio.models.schematic import Target
from loudspeakerstudio.simulation import (
    ResolvedImpedance,
    electrical_response,
    solve_network,
)


def parallel() -> tuple[ProjectSession, Target, list[Target]]:
    s = routing_session()
    source = pin(drawing(s).parts[0].owner)
    s.connect_wire(source, (6, 3), open_end=True)
    pins = []
    for x, kind in zip((10, 16, 22, 28), (Tool.L, Tool.C, Tool.R, Tool.D), strict=True):
        uid = s.place_symbol(kind, (x, 5), 90, create_driver=kind is Tool.D)
        s.place_symbol(Tool.G, (x, 7), direct=True)
        pins.append(pin(uid))
    return s, endpoint(s, (6, 3)), pins


def test_parallel_bus(tmp_path: Path) -> None:
    s, start, pins = parallel()
    before = s.project
    manual = ProjectSession(before)
    previous = start
    for target in pins:
        manual.connect_wire(previous, target)
        previous = target
    s.connect_wire(start, pins[-1])
    source = pin(drawing(s).parts[0].owner)
    assert all(node(s, p) == node(s, source) is not None for p in pins)
    circuit = s.project.active_version.circuit
    assert circuit == manual.project.active_version.circuit
    assert len(drawing(s).routes) == 4
    hz = np.array([20.0, 100.0, 1000.0, 10000.0, 20000.0])
    loads = {pins[-1].owner: ResolvedImpedance(hz, [8.0] * len(hz))}
    result = electrical_response(solve_network(circuit, hz, loads))
    jw = 2j * np.pi * hz
    expected = 1 / (1 / (0.48 + jw * 0.001) + jw * 0.00001 + 1 + 1 / 8)
    assert_allclose(result.input_impedance_ohm, expected, rtol=1e-12, atol=1e-14)
    after = s.project
    s.undo()
    assert s.project == before
    s.redo()
    assert s.project == after
    roundtrip(s, tmp_path)


def grid(s: ProjectSession) -> Grid:
    v = s.project.active_version
    layout = drawing(s)
    return Grid(layout.anchors(v.circuit), layout, v.circuit)


@pytest.mark.parametrize("reverse", [False, True])
def test_three_legs_and_bend(reverse: bool) -> None:
    s = routing_session()
    driver = pin(s.place_symbol(Tool.D, (14, 14), 90, create_driver=True))
    at_bend = pin(s.place_symbol(Tool.C, (14, 1), 270))
    vertical = pin(s.place_symbol(Tool.L, (16, 8), 0))
    left = pin(s.place_symbol(Tool.R, (11, 1), 270))
    near = pin(s.place_symbol(Tool.C, (10, 6), 90))
    ground = Target(s.place_symbol(Tool.G, (20, 12)), "ground")
    # Route from (7,3) to (24,12), by way of (14,3) and (14,12).
    a, b = (7, 3), (24, 12)
    via = ((14, 3), (14, 12))
    contacts = [left, at_bend, vertical, driver, ground]
    if reverse:
        a, b = b, a
        via = via[::-1]
        contacts.reverse()
    plan = wiring.wire_plan(grid(s), a, b, via, open_start=True, open_end=True)
    assert list(plan.intermediate) == contacts
    s.connect_wire(a, b, via, open_start=True, open_end=True)
    assert len(drawing(s).routes) == 6
    assert all(
        node(s, t) == s.project.active_version.circuit.ground_node_id for t in contacts
    )
    assert node(s, near) is None
    assert all(degrees(drawing(s), grid(s).anchors)[t] == 3 for t in contacts)


def test_branch_free_end_crossing_and_deletion() -> None:
    s = routing_session()
    s.connect_wire((11, 3), (11, 8), open_start=True, open_end=True)
    free = endpoint(s, (11, 3))
    s.connect_wire((16, 1), (16, 6), open_start=True, open_end=True)
    cross = endpoint(s, (16, 1))
    s.connect_wire((21, 1), (21, 6), open_start=True, open_end=True)
    s.connect_wire((21, 3), (21, 3 + 6), ((23, 3), (23, 9)), open_end=True)
    branch = endpoint(s, (21, 3))
    count = len(drawing(s).junctions)
    s.connect_wire((7, 3), branch, open_start=True)
    assert node(s, branch) == node(s, free) != node(s, cross)
    assert len(drawing(s).junctions) == count + 1
    assert degrees(drawing(s), grid(s).anchors)[branch] == 4
    before = s.project
    with pytest.raises(ValueError, match="already exists"):
        s.connect_wire(branch, free)
    assert s.project is before
    s.delete_wire(drawing(s).routes[-1].route_id)
    assert free not in grid(s).anchors  # Two remaining legs normalize to a bend.
    assert node(s, branch) != node(s, endpoint(s, (11, 8)))


def test_declared_junction_midway_and_taps() -> None:
    s = routing_session()
    s.connect_wire((9, 1), (9, 9), open_start=True, open_end=True)
    s.connect_wire((24, 1), (24, 9), open_start=True, open_end=True)
    # A stored explicit junction in the middle of a vertical conductor.
    v = s.project.active_version
    layout = drawing(s)
    layout, j = wiring._tap(layout, layout.anchors(v.circuit), (9, 5))
    s = ProjectSession(s.project.update_version(replace(v, layout=layout)))
    pin1 = pin(s.place_symbol(Tool.C, (17, 7), 90))
    s.connect_wire((6, 5), (24, 5), open_start=True)
    assert node(s, pin1) == node(s, j) == node(s, endpoint(s, (24, 9)))
    assert degrees(drawing(s), grid(s).anchors)[j] == 4
    assert sum(x.position == (9, 5) for x in drawing(s).junctions) == 1
    # Drawing between two taps on a single existing leg would duplicate it.
    with pytest.raises(ValueError, match="already exists"):
        s.connect_wire((11, 5), (13, 5))


@pytest.mark.parametrize(
    "kind", ["source", "through", "bypass", "connected", "overlap", "ideal"]
)
def test_invalid_contact_never_changes_project(kind: str) -> None:
    s = routing_session()
    source = pin(drawing(s).parts[0].owner)
    resistor = s.place_symbol(Tool.R, (15, 5), 90)
    if kind == "overlap":
        s.place_symbol(Tool.D, (15, 5), 90)
    if kind in {"connected", "ideal"}:
        s.connect_wire(source, pin(resistor))
        if kind == "ideal":
            s.set_component_state(resistor, ComponentState.BYPASSED)

    def draw() -> None:
        match kind:
            case "source":
                s.connect_wire(source, Target(drawing(s).grounds[0].owner, "ground"))
            case "through":
                s.connect_wire((18, 10), source, open_start=True)
            case "bypass":
                s.connect_wire((15, 1), (15, 10), open_start=True, open_end=True)
            case "connected":
                s.connect_wire(source, (18, 7), ((3, 5), (7, 5), (7, 7)), open_end=True)
            case "ideal":
                s.connect_wire(
                    pin(resistor, True), Target(drawing(s).grounds[0].owner, "ground")
                )
            case "overlap":
                s.connect_wire(source, (19, 3), open_end=True)

    old = s.project
    revision = s.history.revision
    with pytest.raises(ValueError, match="(bypass|short|Overlapping)"):
        draw()
    assert s.project is old and s.history.revision == revision


def test_old_geometry_remains_electrically_open(tmp_path: Path) -> None:
    s = routing_session()
    source = pin(drawing(s).parts[0].owner)
    end = pin(s.place_symbol(Tool.D, (28, 5), 90, create_driver=True))
    s.connect_wire(source, end)
    # Old projects can contain electrically unrelated terminals on a conductor.
    open_pin = pin(s.place_symbol(Tool.L, (12, 5), 90))
    before = s.project
    restored = roundtrip(s, tmp_path)
    assert restored.project == before and node(restored, open_pin) is None
    assert len(drawing(restored).routes) == 1
    with pytest.raises(ValueError, match="overlaps"):
        restored.connect_wire((12, 1), (12, 4), open_start=True, open_end=True)


def test_partial_overlap_and_retraced_waypoints() -> None:
    s = routing_session()
    s.connect_wire((7, 4), (19, 4), open_start=True, open_end=True)
    before = s.project
    with pytest.raises(ValueError, match="already exists"):
        s.connect_wire((10, 4), (12, 9), open_end=True)
    with pytest.raises(ValueError, match="overlaps itself"):
        s.connect_wire(
            (10, 10),
            (18, 10),
            ((16, 10), (16, 13), (12, 13), (12, 10)),
            open_start=True,
            open_end=True,
        )
    assert s.project is before


def test_intermediate_contact_across_bypassed_link() -> None:
    s = routing_session()
    link = s.place_symbol(Tool.C, (10, 3))
    r = s.place_symbol(Tool.R, (18, 5), 90)
    s.connect_wire(pin(link, True), pin(r))
    s.set_component_state(link, ComponentState.BYPASSED)
    before = s.project
    with pytest.raises(ValueError, match="bypass R1"):
        s.connect_wire(pin(link), (22, 7), ((8, 7),), open_end=True)
    assert s.project is before
