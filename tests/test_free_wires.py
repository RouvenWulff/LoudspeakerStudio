"""Free wire networks and snapped boundary connections after detachment."""

from pathlib import Path
from unittest.mock import patch
from uuid import UUID

import numpy as np
import pytest
from numpy.testing import assert_allclose
from test_schematic_contacts import endpoint, paths, roundtrip
from test_wiring import drawing, node, pin, routed_network, routing_session

from loudspeakerstudio.application import simulation
from loudspeakerstudio.application.schematic import MoveFeedback, Tool, move
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import Confirmation
from loudspeakerstudio.models.schematic import Point, Target
from loudspeakerstudio.simulation import electrical_response, solve_network


def free(
    s: ProjectSession, start: Point, end: Point, via: tuple[Point, ...] = ()
) -> UUID:
    s.connect_wire(start, end, via, open_start=True, open_end=True)
    return drawing(s).routes[-1].route_id


def test_free_round_trip_and_version_isolation(tmp_path: Path) -> None:
    s = ProjectSession()
    c = s.project.active_version.circuit
    uid = free(s, (6, 3), (13, 8), ((8, 3), (8, 6), (13, 6)))
    assert paths(s) == [((6, 3), (8, 3), (8, 6), (13, 6), (13, 8))]
    assert len(drawing(s).junctions) == 2
    assert s.project.active_version.circuit.components == c.components
    assert len(s.project.active_version.circuit.nodes) == len(c.nodes) + 1
    assert (
        node(s, endpoint(s, (6, 3)))
        == node(s, endpoint(s, (13, 8)))
        != c.ground_node_id
    )
    s = roundtrip(s, tmp_path)
    old = s.project.active_version
    s.duplicate_version()
    s.move_symbols(set(), (0, 3), wire_ids={uid}, disconnect=True)
    s.connect_wire(endpoint(s, (6, 6)), (5, 6), open_end=True)
    (path,) = paths(s)
    expected = ((5, 6), (8, 6), (8, 9), (13, 9), (13, 11))
    assert path in (expected, expected[::-1])
    assert len(drawing(s).junctions) == 2
    s.delete_wire(uid)
    assert not drawing(s).routes and not drawing(s).junctions
    assert s.project.active_version.circuit == c
    assert s.project.crossover_versions.get(old.version_id) == old


@pytest.mark.parametrize("target", ["pin", "ground", "end", "segment", "junction"])
def test_finish_free_wire(target: str) -> None:
    s = routing_session()
    a = pin(drawing(s).parts[0].owner)
    dest: Target | Point
    if target == "pin":
        dest = a
    elif target == "ground":
        dest = Target(s.place_symbol(Tool.G, (10, 3)), "ground")
    else:
        s.connect_wire(a, (15, 3), open_end=True)
        if target == "end":
            dest = endpoint(s, (15, 3))
        elif target == "segment":
            dest = (10, 3)
        else:
            s.connect_wire((10, 3), (10, 1), open_end=True)
            dest = endpoint(s, (10, 3))
    prior = node(s, a)
    # Approach the source from the side to avoid its grounded lower pin.
    via = ((18, 3),) if target == "pin" else ()
    s.connect_wire((18, 10), dest, via, open_start=True)
    first = endpoint(s, (18, 10))
    if target == "ground":
        assert node(s, first) == s.project.active_version.circuit.ground_node_id
    else:
        assert node(s, first) == node(s, a) is not None
        if prior:
            assert node(s, a) == prior
    if target == "end":
        assert len(drawing(s).routes) == len(drawing(s).junctions) == 1
    if target == "segment":
        assert node(s, endpoint(s, (10, 3))) == node(s, a)


@pytest.mark.parametrize("target", ["same", "occupied", "wire", "duplicate"])
def test_invalid_free_wire_is_atomic(target: str) -> None:
    s = routing_session()
    free(s, (6, 3), (17, 3))
    before = s.project
    with pytest.raises(ValueError):
        if target == "duplicate":
            s.connect_wire((11, 8), endpoint(s, (6, 3)), open_start=True, open_end=True)
        else:
            start = {"same": (11, 8), "occupied": (3, 3), "wire": (10, 3)}[target]
            free(s, start, (11, 8))
    assert s.project is before


@pytest.mark.parametrize("tool", [Tool.R, Tool.L, Tool.C, Tool.D])
@pytest.mark.parametrize("series", [True, False])
def test_attach_to_floating_wire(tool: Tool, series: bool) -> None:
    s = ProjectSession()
    free(s, (5, 5), (21, 5))
    uid = s.place_symbol(tool, (12, 5 if series else 7), 90, series=True, direct=True)
    a = endpoint(s, (5, 5))
    b = endpoint(s, (21, 5))
    # The driver's horizontal orientation puts its positive lead on the right.
    reversed_leads = series and tool is Tool.D
    assert node(s, pin(uid, reversed_leads)) == node(s, a) is not None
    if series:
        assert node(s, a) != node(s, b) == node(s, pin(uid, not reversed_leads))
        assert paths(s) == [((5, 5), (10, 5)), ((14, 5), (21, 5))]
    else:
        assert node(s, a) == node(s, b) == node(s, endpoint(s, (12, 5)))
        assert node(s, pin(uid, True)) is None
        assert paths(s) == [((5, 5), (12, 5)), ((12, 5), (21, 5))]
    s.place_symbol(Tool.G, (5, 5), direct=True)
    assert node(s, a) == s.project.active_version.circuit.ground_node_id


def test_wire_first_low_pass() -> None:
    s = ProjectSession()
    free(s, (6, 3), (20, 3))
    free(s, (15, 7), (20, 7))
    s.connect_wire(pin(drawing(s).parts[0].owner), endpoint(s, (6, 3)))
    s.place_symbol(Tool.L, (10, 3), series=True)
    s.place_symbol(Tool.C, (15, 5), 90, direct=True)
    load = s.place_symbol(Tool.R, (20, 5), 90, direct=True)
    s.place_symbol(Tool.G, (17, 7), direct=True)
    hz = np.array([20.0, 125.0, 1000.0, 5000.0, 20000.0])
    jw = 2j * np.pi * hz
    parallel = 1 / (1 + 10e-6 * jw)
    impedance = 0.51 + 1e-3 * jw + parallel
    result = solve_network(s.project.active_version.circuit, hz)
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
def test_floating_geometry_preserves_calculation_and_consent(
    ways: int, tmp_path: Path
) -> None:
    s, _ = routed_network(ways)
    model = s.simulation
    model.refresh(s.project)
    model.confirm(s.project, Confirmation(compatible=True, reduced=True))
    original = model.refresh(s.project)
    assert original.electrical and original.acoustic and original.acoustic.total
    with patch.object(simulation, "calculate", wraps=simulation.calculate) as calculate:
        free(s, (4, 34), (14, 34))
        active = model.refresh(s.project)
        assert active.acoustic is original.acoustic and active.electrical
        assert active.electrical.circuit == s.project.active_version.circuit
        assert active.electrical.drivers is original.electrical.drivers
        free(s, (19, 34), (24, 34))
        s.connect_wire(endpoint(s, (14, 34)), endpoint(s, (19, 34)))
        assert model.refresh(s.project).acoustic is original.acoustic
        s.connect_wire((10, 34), (10, 36), open_end=True)
        assert model.refresh(s.project).acoustic is original.acoustic
        s.delete_wire(drawing(s).routes[-1].route_id)
        assert model.refresh(s.project).acoustic is original.acoustic
        assert model.confirmation(s.project).reduced
        assert not calculate.called
        old = s.project.active_version.circuit.components
        s.connect_wire(endpoint(s, (4, 34)), (15, 3), ((4, 31), (15, 31)))
        assert s.project.active_version.circuit.components == old
        assert model.refresh(s.project).acoustic is original.acoustic
        assert not calculate.called
        ground = Target(drawing(s).grounds[0].owner, "ground")
        s.connect_wire(endpoint(s, (24, 34)), ground, ((26, 34), (26, 9)))
        assert (
            node(s, endpoint(s, (15, 3)))
            == s.project.active_version.circuit.ground_node_id
        )
        assert s.project.active_version.circuit.components != old
        assert model.refresh(s.project) is not original
        assert calculate.call_count == 1 and not model.confirmation(s.project).reduced
    roundtrip(s, tmp_path)


def test_open_terminal_diagnostic_survives_free_wire() -> None:
    s = ProjectSession()
    r = s.simulation.refresh(s.project)
    assert r.problem == "open_terminal"
    uid = free(s, (6, 8), (14, 8))
    assert s.simulation.refresh(s.project) is r
    s.delete_wire(uid)
    assert s.simulation.refresh(s.project) is r


def test_detach_and_return_between_capacitors(tmp_path: Path) -> None:
    s = ProjectSession()
    a = pin(s.place_symbol(Tool.C, (7, 5), 90))
    b = pin(s.place_symbol(Tool.C, (16, 5), 90))
    s.connect_wire(a, b, ((7, 1), (16, 1)))
    (r,) = drawing(s).routes
    original = s.project.active_version
    s.move_symbols(set(), (0, 9), wire_ids={r.route_id}, disconnect=True)
    assert node(s, a) is node(s, b) is None
    assert paths(s) == [((7, 12), (7, 10), (16, 10), (16, 12))]
    s = roundtrip(s, tmp_path)
    before = s.project
    changes = []
    s.on_change = lambda: changes.append(s.project)
    feedback = MoveFeedback()
    predicted = move(
        before.active_version,
        set(),
        (0, -9),
        wire_ids={r.route_id},
        disconnect=True,
        feedback=feedback,
    )
    assert s.project is before and not changes
    assert set(feedback.contacts) == {(7, 3), (16, 3)}
    assert predicted == original
    s.move_symbols(set(), (0, -9), wire_ids={r.route_id}, disconnect=True)
    assert changes == [s.project] and s.project.active_version == original


@pytest.mark.parametrize(
    "kind", ["one", "end", "segment", "junction", "ground", "crossing"]
)
def test_land_wire_endpoint(kind: str) -> None:
    s = ProjectSession()
    uid = free(s, (8, 14), (16, 14))
    other: Target
    if kind == "ground":
        other = Target(s.place_symbol(Tool.G, (8, 6)), "ground")
    elif kind == "one":
        other = pin(s.place_symbol(Tool.C, (8, 8), 90))
    else:
        free(s, (8, 2), (8, 6 if kind == "end" else 10))
        other = endpoint(s, (8, 2))
        if kind == "junction":
            s.connect_wire((8, 6), (5, 6), open_end=True)
        if kind == "crossing":
            free(s, (5, 6), (10, 6))
    changes = MoveFeedback()
    move(
        s.project.active_version,
        set(),
        (0, -8),
        wire_ids={uid},
        disconnect=True,
        feedback=changes,
    )
    s.move_symbols(set(), (0, -8), wire_ids={uid}, disconnect=True)
    end = endpoint(s, (16, 6))
    if kind == "crossing":
        assert not changes.contacts and node(s, other) != node(s, end)
        assert len(drawing(s).routes) == 3
        return
    assert changes.contacts == ((8, 6),)
    assert node(s, other) == node(s, end) is not None
    if kind == "end":
        assert len(drawing(s).junctions) == 2
        (path,) = paths(s)
        assert path in (((8, 2), (8, 6), (16, 6)), ((16, 6), (8, 6), (8, 2)))
    else:
        assert ((8, 6), (16, 6)) in paths(s)
    if kind in ("segment", "junction"):
        assert node(s, endpoint(s, (8, 6))) == node(s, other)
        s.delete_wire(uid)
        assert (len(drawing(s).routes) == 1) == (kind == "segment")


def test_two_joined_ends_and_independent_interior_crossing() -> None:
    s = ProjectSession()
    free(s, (4, 8), (8, 8))
    free(s, (16, 8), (21, 8))
    vertical = free(s, (12, 3), (12, 10))
    uid = free(s, (8, 14), (16, 14))
    s.move_symbols(set(), (0, -6), wire_ids={uid}, disconnect=True)
    assert len(drawing(s).junctions) == 4
    assert len(drawing(s).routes) == 2
    assert any(p in (((4, 8), (21, 8)), ((21, 8), (4, 8))) for p in paths(s))
    assert (
        node(s, endpoint(s, (4, 8)))
        == node(s, endpoint(s, (21, 8)))
        != node(s, endpoint(s, (12, 3)))
    )
    assert vertical in {r.route_id for r in drawing(s).routes}


@pytest.mark.parametrize("mixed", [False, True])
def test_multiple_wire_boundaries(mixed: bool) -> None:
    s = ProjectSession()
    c = s.place_symbol(Tool.C, (11, 12))
    s.connect_wire(pin(c), (5, 12), open_end=True)
    s.connect_wire(pin(c, True), (17, 12), open_end=True)
    ids = {r.route_id for r in drawing(s).routes}
    a = pin(s.place_symbol(Tool.R, (5, 7), 90))
    b = pin(s.place_symbol(Tool.L, (17, 7), 90))
    s.move_symbols({c} if mixed else set(), (0, -7), wire_ids=ids, disconnect=True)
    assert paths(s) == [((9, 5), (5, 5)), ((13, 5), (17, 5))]
    assert node(s, a) != node(s, b) and None not in {node(s, a), node(s, b)}
    if mixed:
        assert node(s, pin(c)) == node(s, a)
        assert node(s, pin(c, True)) == node(s, b)
        assert not drawing(s).junctions
    else:
        assert node(s, pin(c)) is node(s, pin(c, True)) is None
        assert len(drawing(s).junctions) == 2


def test_free_branch_rejoins_without_rewriting_through_route() -> None:
    s = ProjectSession()
    free(s, (6, 4), (20, 4))
    s.connect_wire((12, 4), (12, 10), open_end=True)
    uid = drawing(s).routes[-1].route_id
    s.move_symbols(set(), (3, 0), disconnect=True, wire_ids={uid})
    assert paths(s) == [((6, 4), (15, 4)), ((15, 4), (15, 10)), ((15, 4), (20, 4))]
    assert node(s, endpoint(s, (15, 4))) == node(s, endpoint(s, (6, 4)))
    s.delete_wire(uid)
    assert paths(s) == [((6, 4), (20, 4))]


@pytest.mark.parametrize("x", [6, 8])
def test_overlapped_wire_legs_are_ambiguous(x: int) -> None:
    s = ProjectSession()
    free(s, (6, 3), (16, 3))
    uid = free(s, (x, 9), (14, 9))
    before = s.project.active_version.circuit
    s.move_symbols(set(), (0, -6), disconnect=True, wire_ids={uid})
    assert s.project.active_version.circuit is before
    assert paths(s) == [((6, 3), (16, 3)), ((x, 3), (14, 3))]
    assert node(s, endpoint(s, (16, 3))) != node(s, endpoint(s, (14, 3)))


def test_return_wire_with_parallel_path() -> None:
    s = ProjectSession()
    a = pin(s.place_symbol(Tool.C, (7, 5), 90))
    b = pin(s.place_symbol(Tool.C, (16, 5), 90))
    s.connect_wire(a, b)
    s.connect_wire(a, b, ((7, 1), (16, 1)))
    wire, bypass = drawing(s).routes
    old = s.project.active_version
    common = node(s, a)
    s.move_symbols(set(), (0, 7), disconnect=True, wire_ids={wire.route_id})
    assert node(s, a) == node(s, b) == common != node(s, endpoint(s, (7, 10)))
    assert drawing(s).routes[1] == bypass
    s.move_symbols(set(), (0, -7), disconnect=True, wire_ids={wire.route_id})
    assert s.project.active_version == old
