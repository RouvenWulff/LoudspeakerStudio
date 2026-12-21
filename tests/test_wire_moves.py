"""Passive moves across a routed lead. Check both the graph and its drawing."""

from pathlib import Path
from uuid import UUID

import numpy as np
import pytest
from numpy.testing import assert_allclose
from test_schematic_contacts import endpoint, paths, roundtrip
from test_wiring import drawing, node, pin, routing_session

from loudspeakerstudio.application.contacts import degrees
from loudspeakerstudio.application.schematic import MoveFeedback, Tool, move
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.simulation import (
    NetworkError,
    electrical_response,
    solve_network,
)


def series_pair(gap: int = 1) -> tuple[ProjectSession, UUID, UUID]:
    s = routing_session()
    c = s.place_symbol(Tool.C, (12, 3))
    s.edit_component(c, "reference", "C5")
    r = s.place_symbol(Tool.R, (16 + gap, 3))
    s.connect_wire(pin(drawing(s).parts[0].owner), pin(c))
    s.connect_wire(pin(c, True), pin(r))
    s.place_symbol(Tool.G, (18 + gap, 3), direct=True)
    return s, c, r


def test_c5_moves_to_r1(tmp_path: Path) -> None:
    s, c, r = series_pair()
    s.duplicate_version()
    baseline = s.project
    previous = baseline.active_version
    source = pin(drawing(s).parts[0].owner)
    feedback = MoveFeedback()
    candidate = move(previous, {c}, (1, 0), disconnect=True, feedback=feedback)
    assert s.project is baseline and candidate.layout
    assert len(candidate.layout.routes) == 1
    assert feedback.contacts == ((15, 3),)
    changes = []
    s.on_change = lambda: changes.append(s.project)
    s.move_symbols({c}, (1, 0), disconnect=True)
    assert changes == [s.project] and s.modified
    assert paths(s) == [((3, 3), (10, 3))]
    assert node(s, endpoint(s, (10, 3))) == node(s, source) is not None
    assert len(drawing(s).junctions) == 1
    assert node(s, pin(c)) is None
    assert node(s, pin(c, True)) == node(s, pin(r)) is not None
    counts = degrees(drawing(s), drawing(s).anchors(s.project.active_version.circuit))
    assert counts[pin(r)] == counts[pin(c, True)] == 2
    with pytest.raises(NetworkError, match="open_terminal"):
        solve_network(s.project.active_version.circuit, np.array([100.0, 1000.0]))
    assert set(s.simulation.refresh(s.project).inactive) == {c, r}
    restored = roundtrip(s, tmp_path)
    assert paths(restored) == paths(s)
    assert (
        restored.project.crossover_versions.get(
            baseline.crossover_versions.versions[0].version_id
        )
        == baseline.crossover_versions.versions[0]
    )


@pytest.mark.parametrize("kind", [Tool.R, Tool.C, Tool.L])
@pytest.mark.parametrize("angle", [0, 90, 180, 270])
@pytest.mark.parametrize("steps", [-3, -1, 1, 2])
def test_shorten_only_the_arriving_lead(kind: Tool, angle: int, steps: int) -> None:
    s = routing_session()
    vertical = angle % 180 == 90

    def at(n: int) -> tuple[int, int]:
        return (12, n) if vertical else (n, 12)

    c = s.place_symbol(kind, at(12), angle)
    left = pin(c, angle >= 180)
    right = pin(c, angle < 180)
    s.connect_wire(left, at(4), open_end=True)
    s.connect_wire(right, at(21), open_end=True)
    ids = [route.route_id for route in drawing(s).routes]
    s.move_symbols({c}, (0, steps) if vertical else (steps, 0), disconnect=True)
    assert paths(s) == [
        (at(10 + min(steps, 0)), at(4)),
        (at(14 + max(steps, 0)), at(21)),
    ]
    assert [route.route_id for route in drawing(s).routes] == ids
    near, far = (left, right) if steps < 0 else (right, left)
    assert node(s, near) == node(s, endpoint(s, at(4 if steps < 0 else 21))) is not None
    assert node(s, far) is None


def test_repeated_moves_and_series_reference() -> None:
    s, c, r = series_pair(5)
    for i in range(1, 6):
        s.move_symbols({c}, (1, 0), disconnect=True)
        assert len(drawing(s).junctions) == 1
        assert node(s, pin(c, True)) == node(s, pin(r)) is not None
        assert paths(s) == [((3, 3), (10, 3))] + (
            [((14 + i, 3), (19, 3))] if i < 5 else []
        )
    s.connect_wire(endpoint(s, (10, 3)), pin(c))
    # Independent reference, placed into an uninterrupted source-to-load wire.
    ref = routing_session()
    load = ref.place_symbol(Tool.R, (21, 3))
    ref.place_symbol(Tool.G, (23, 3), direct=True)
    ref.connect_wire(pin(drawing(ref).parts[0].owner), pin(load))
    ref.place_symbol(Tool.C, (17, 3), series=True)
    hz = np.array([20.0, 125.0, 1000.0, 5000.0, 20000.0])
    z = 1 + 1 / (2j * np.pi * hz * 10e-6)
    for session, part in ((s, r), (ref, load)):
        solved = solve_network(session.project.active_version.circuit, hz)
        assert_allclose(
            electrical_response(solved).input_impedance_ohm, z, rtol=3e-12, atol=1e-12
        )
        assert_allclose(
            solved.branch_voltages_v[part] / 2.83, 1 / z, rtol=3e-12, atol=1e-12
        )


def test_branch_on_pin_retains_all_legs() -> None:
    s, c, r = series_pair(5)
    s.connect_wire((15, 3), (15, 8), open_end=True)
    s.move_symbols({c}, (1, 0), disconnect=True)
    assert (
        node(s, pin(c, True))
        == node(s, pin(r))
        == node(s, endpoint(s, (15, 8)))
        is not None
    )
    assert set(paths(s)) == {((3, 3), (10, 3)), ((15, 3), (19, 3)), ((15, 3), (15, 8))}
    assert (
        degrees(drawing(s), drawing(s).anchors(s.project.active_version.circuit))[
            pin(c, True)
        ]
        == 3
    )


@pytest.mark.parametrize("case", ["branch", "crossing", "free", "bypass"])
def test_ambiguous_drop_is_atomic(case: str, tmp_path: Path) -> None:
    s, c, r = series_pair(5)
    if case == "branch":
        s.connect_wire((15, 3), (15, 8), open_end=True)
    if case == "crossing":
        s.connect_wire((15, 1), (15, 8), open_start=True, open_end=True)
    if case == "free":
        s.connect_wire((14, 9), (20, 9), open_start=True, open_end=True)
    if case == "bypass":
        s.connect_wire(pin(r), (12, 3), via=((19, 8), (12, 8)), open_end=True)
    s.save(tmp_path / "original.lss")
    before = s.project
    result = s.simulation.refresh(before)
    with pytest.raises(ValueError):
        s.move_symbols({c}, (1, 6) if case == "free" else (2, 0), disconnect=True)
    assert s.project is before and not s.modified and s.simulation.current is result


@pytest.mark.parametrize("reverse", [False, True])
def test_move_to_bend_preserves_turn_and_remote_end(reverse: bool) -> None:
    s = routing_session()
    c = s.place_symbol(Tool.C, (10, 10))
    start = pin(c, True)
    corner, end = (14, 10), (14, 14)
    if reverse:
        s.connect_wire(end, start, (corner,), open_start=True)
    else:
        s.connect_wire(start, end, (corner,), open_end=True)
    s.move_symbols({c}, (2, 0), disconnect=True)
    assert paths(s) == [(end, corner) if reverse else (corner, end)]
    assert node(s, start) == node(s, endpoint(s, end)) is not None


@pytest.mark.parametrize("distance", [4, 5, 7])
def test_full_insertion_into_long_departing_wire(distance: int) -> None:
    s, c, r = series_pair(7)
    s.move_symbols({c}, (distance, 0), disconnect=True)
    expected = [((3, 3), (10, 3))]
    if distance > 4:
        expected.append(((14, 3), (10 + distance, 3)))
    if distance < 7:
        expected.append(((14 + distance, 3), (21, 3)))
    assert paths(s) == expected
    assert node(s, pin(c, True)) == node(s, pin(r)) is not None
    assert node(s, pin(c)) != node(s, pin(r))
    assert node(s, pin(c)) != node(s, endpoint(s, (10, 3)))


def test_closed_branch_survives_open_c5_and_reconnection() -> None:
    s, c, r = series_pair()
    shunt = s.place_symbol(Tool.R, (6, 5), 90, direct=True)
    s.place_symbol(Tool.G, (6, 7), direct=True)
    s.move_symbols({c}, (1, 0), disconnect=True)
    result = s.simulation.refresh(s.project)
    assert set(result.inactive) == {c, r} and result.electrical
    assert_allclose(result.electrical.input_impedance_ohm, 1, rtol=3e-12, atol=1e-12)
    assert node(s, pin(shunt)) == node(s, pin(drawing(s).parts[0].owner))
    s.connect_wire(endpoint(s, (10, 3)), pin(c))
    assert not s.simulation.refresh(s.project).inactive
    hz = np.array([100.0, 1000.0, 10000.0])
    z = 1 + 1 / (2j * np.pi * hz * 10e-6)
    result_z = electrical_response(solve_network(s.project.active_version.circuit, hz))
    assert_allclose(result_z.input_impedance_ohm, z / (z + 1), rtol=3e-12, atol=1e-12)


@pytest.mark.parametrize("disconnect", [True, False])
@pytest.mark.parametrize("continuous", [True, False])
def test_move_cannot_bridge_connected_contacts(
    disconnect: bool, continuous: bool
) -> None:
    s = routing_session()
    c = s.place_symbol(Tool.C, (12, 10))
    left = pin(s.place_symbol(Tool.L, (8, 5)), True)
    right = pin(s.place_symbol(Tool.R, (16, 5)))
    s.connect_wire(left, right, ((10, 1), (14, 1)))
    if continuous:
        s.connect_wire(left, right)
    before = s.project
    with pytest.raises(ValueError, match="one node"):
        s.move_symbols({c}, (0, -5), disconnect=disconnect, series=True, direct=True)
    assert s.project is before
