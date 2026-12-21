"""Series cuts ending at actual contacts or bends, including exact fits."""

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from numpy.testing import assert_allclose
from test_free_wires import free
from test_schematic_contacts import endpoint, paths, roundtrip
from test_wiring import drawing, line_session, node, pin

from loudspeakerstudio.application import wiring
from loudspeakerstudio.application.contacts import degrees
from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models.schematic import Point, Target
from loudspeakerstudio.simulation import electrical_response, solve_network


@pytest.mark.parametrize("vertical", [False, True])
@pytest.mark.parametrize("reverse", [False, True])
def test_capacitor_to_bend(vertical: bool, reverse: bool, tmp_path: Path) -> None:
    s = ProjectSession()

    def xy(x: int, y: int) -> Point:
        return (y, x) if vertical else (x, y)

    c1 = s.place_symbol(Tool.C, xy(7, 9), 90 if vertical else 0)
    start = pin(c1, True)
    corner, end = xy(13, 9), xy(13, 4)
    if reverse:
        s.connect_wire(end, start, (corner,), open_start=True)
    else:
        s.connect_wire(start, end, (corner,), open_end=True)
    old = drawing(s).routes[0]
    free_end = endpoint(s, end)
    original_node = node(s, start)
    edits = []
    s.on_change = lambda: edits.append(s.project)
    c2 = s.place_symbol(Tool.C, xy(11, 9), series=True, direct=True)
    assert edits == [s.project]
    assert paths(s) == [(end, corner) if reverse else (corner, end)]
    (remaining,) = drawing(s).routes
    assert remaining.route_id == old.route_id and not remaining.bends
    assert {remaining.start, remaining.end} == {pin(c2, True), free_end}
    assert len(drawing(s).junctions) == 1
    assert node(s, start) == node(s, pin(c2)) is not None
    assert node(s, free_end) == node(s, pin(c2, True)) is not None
    assert node(s, start) != node(s, free_end)
    assert original_node in {node(s, start), node(s, free_end)}
    assert drawing(s).parts[-1].rotation == (90 if vertical else 0)
    restored = roundtrip(s, tmp_path)
    restored.delete_symbol(c2)
    assert node(restored, start) is None
    assert paths(restored) == paths(s)
    assert node(restored, endpoint(restored, corner)) == node(restored, free_end)


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("x", [8, 10, 12])
def test_cut_between_bends(reverse: bool, x: int) -> None:
    s = ProjectSession()
    path = [(4, 4), (6, 4), (6, 9), (14, 9), (14, 12), (18, 12)]
    if reverse:
        path.reverse()
    free(s, path[0], path[-1], tuple(path[1:-1]))
    uid = s.place_symbol(Tool.R, (x, 9), series=True)
    left = ((4, 4), (6, 4)) + (() if x == 8 else ((6, 9),)) + ((x - 2, 9),)
    right = ((x + 2, 9),) + (() if x == 12 else ((14, 9),)) + ((14, 12), (18, 12))
    assert paths(s) == ([right[::-1], left[::-1]] if reverse else [left, right])
    assert node(s, endpoint(s, (4, 4))) == node(s, pin(uid)) is not None
    assert node(s, endpoint(s, (18, 12))) == node(s, pin(uid, True)) is not None
    assert node(s, pin(uid)) != node(s, pin(uid, True))


@pytest.mark.parametrize("bypass", [False, True])
def test_full_segment_between_branches(bypass: bool, tmp_path: Path) -> None:
    s, a, b = line_session()
    for x in (8, 12):
        s.connect_wire((x, 3), (x, 8), open_end=True)
    left, right = endpoint(s, (8, 3)), endpoint(s, (12, 3))
    if bypass:
        s.connect_wire(a, b, ((3, 1), (19, 1)))
    other = tuple(r for r in drawing(s).routes if {r.start, r.end} != {left, right})
    uid = s.place_symbol(Tool.L, (10, 3), series=True)
    layout = drawing(s)
    assert layout.routes == other
    counts = degrees(layout, layout.anchors(s.project.active_version.circuit))
    assert counts[left] == counts[right] == 3
    assert (
        node(s, a)
        == node(s, left)
        == node(s, pin(uid))
        == node(s, endpoint(s, (8, 8)))
        is not None
    )
    assert (
        node(s, b)
        == node(s, right)
        == node(s, pin(uid, True))
        == node(s, endpoint(s, (12, 8)))
        is not None
    )
    assert (node(s, a) == node(s, b)) == bypass
    roundtrip(s, tmp_path)
    s.delete_symbol(uid)
    assert node(s, a) == node(s, endpoint(s, (8, 8)))
    assert node(s, b) == node(s, endpoint(s, (12, 8)))
    assert (node(s, a) == node(s, b)) == bypass


@pytest.mark.parametrize("length", [3, 4, 5])
def test_free_wire_minimum_length(length: int) -> None:
    s = ProjectSession()
    free(s, (6, 8), (6 + length, 8))
    old = drawing(s)
    slot = wiring.insertion(s.project.active_version, (8, 8), 0, 90)
    uid = s.place_symbol(Tool.C, (8, 8), series=True, direct=True)
    assert node(s, pin(uid)) is None
    if length == 3:
        assert slot is None and drawing(s).routes == old.routes
        assert drawing(s).junctions == old.junctions
        assert node(s, pin(uid, True)) is None
    elif length == 4:
        assert slot and slot.open_ends == ((6, 8), (10, 8))
        assert not drawing(s).routes and not drawing(s).junctions
        assert node(s, pin(uid, True)) is None
        assert len(s.project.active_version.circuit.nodes) == 1
    else:
        assert slot and slot.open_ends == ((6, 8),)
        assert paths(s) == [((10, 8), (11, 8))]
        assert node(s, pin(uid, True)) == node(s, endpoint(s, (11, 8))) is not None


@pytest.mark.parametrize("kind", ["branch", "crossing", "ambiguous pin", "same route"])
def test_blocked_span_is_not_cut(kind: str) -> None:
    s = ProjectSession()
    a = pin(s.place_symbol(Tool.C, (6, 8)), True)
    if kind == "same route":
        # A legacy drawing can return across its own start. Keep the
        # original geometry for the insertion test, even though a new
        # gesture must now reject the repeated terminal.
        bends = ((15, 8), (15, 4), (8, 4))
        with pytest.raises(ValueError, match="returns to a terminal"):
            s.connect_wire(a, (8, 12), bends, open_end=True)
        s.connect_wire(a, (8, 12), open_end=True)
        layout = drawing(s)
        legacy = replace(layout.routes[0], bends=bends)
        s.set_layout(replace(layout, routes=(legacy,)))
    else:
        s.connect_wire(a, (15, 8), open_end=True)
        if kind == "branch":
            s.connect_wire((11, 8), (11, 11), open_end=True)
        elif kind == "crossing":
            free(s, (12, 4), (12, 12))
        else:
            s.place_symbol(Tool.R, (8, 6), 90)
    before = drawing(s)
    assert wiring.insertion(s.project.active_version, (10, 8), 0, 90) is None
    uid = s.place_symbol(Tool.L, (10, 8), series=True, direct=True)
    assert node(s, pin(uid)) is node(s, pin(uid, True)) is None
    assert (
        drawing(s).routes == before.routes and drawing(s).junctions == before.junctions
    )


def test_series_pair_compared_with_independent_circuit() -> None:
    s = ProjectSession()
    c1 = s.place_symbol(Tool.C, (7, 9))
    load = s.place_symbol(Tool.R, (15, 4))
    s.connect_wire(pin(drawing(s).parts[0].owner), pin(c1))
    s.connect_wire(pin(c1, True), pin(load))
    s.place_symbol(Tool.G, (17, 4), direct=True)
    s.place_symbol(Tool.C, (11, 9), series=True)
    # Build the same series chain with explicit pin-to-pin wires only.
    ref = ProjectSession()
    first = ref.place_symbol(Tool.C, (10, 3))
    second = ref.place_symbol(Tool.C, (19, 3))
    resistor = ref.place_symbol(Tool.R, (28, 3))
    ref.connect_wire(pin(drawing(ref).parts[0].owner), pin(first))
    ref.connect_wire(pin(first, True), pin(second))
    ref.connect_wire(pin(second, True), pin(resistor))
    ref.place_symbol(Tool.G, (30, 3), direct=True)
    hz = np.array([20.0, 125.0, 1000.0, 5000.0, 20000.0])
    actual = solve_network(s.project.active_version.circuit, hz)
    expected = solve_network(ref.project.active_version.circuit, hz)
    impedance = electrical_response(actual).input_impedance_ohm
    assert_allclose(
        impedance,
        electrical_response(expected).input_impedance_ohm,
        rtol=3e-12,
        atol=1e-12,
    )
    assert_allclose(
        impedance, 1 + 2 / (2j * np.pi * hz * 10e-6), rtol=3e-12, atol=1e-12
    )
    assert_allclose(
        actual.branch_voltages_v[load],
        expected.branch_voltages_v[resistor],
        rtol=3e-12,
        atol=1e-12,
    )


@pytest.mark.parametrize("ground", [False, True])
def test_no_residual_lead_between_terminals(ground: bool) -> None:
    s = ProjectSession()
    source = drawing(s).parts[0]
    start = pin(source.owner)
    row = source.anchor(True)[1]
    if ground:
        # Use a passive return for the exact four-step Ground span.
        # Directly grounding the positive source terminal is a short.
        row = 12
        start = pin(s.place_symbol(Tool.R, (3, row + 2), 90))
        end = Target(s.place_symbol(Tool.G, (7, row)), "ground")
    else:
        end = pin(s.place_symbol(Tool.C, (9, row)))
    s.connect_wire(start, end)
    original = node(s, start)
    uid = s.place_symbol(Tool.D, (5, row), series=True)
    assert drawing(s).parts[-1].rotation == 180
    assert not drawing(s).routes and not drawing(s).junctions
    assert node(s, start) == node(s, pin(uid, True)) is not None
    assert node(s, end) == node(s, pin(uid)) is not None
    assert node(s, start) != node(s, end)
    if ground:
        assert (
            node(s, end) == original == s.project.active_version.circuit.ground_node_id
        )


def test_complete_span_between_two_bends() -> None:
    s = ProjectSession()
    free(s, (8, 5), (12, 13), ((8, 9), (12, 9)))
    uid = s.place_symbol(Tool.R, (10, 9), series=True)
    assert paths(s) == [((8, 5), (8, 9)), ((12, 9), (12, 13))]
    assert node(s, pin(uid)) == node(s, endpoint(s, (8, 5))) is not None
    assert node(s, pin(uid, True)) == node(s, endpoint(s, (12, 13))) is not None
    assert node(s, pin(uid)) != node(s, pin(uid, True))
