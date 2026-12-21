"""Smart-Guides – Auto Complete, from real viewport events to circuit results."""

from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
from numpy.testing import assert_allclose
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from pytestqt.qtbot import QtBot
from test_schematic_contacts import endpoint, paths, roundtrip
from test_smart_guides import show
from test_wire_contacts import parallel
from test_wiring import drawing, node, pin, routing_session
from test_wiring_ui import KEY, LEFT, RIGHT, hover

from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models.schematic import Point, Target
from loudspeakerstudio.simulation import (
    ResolvedImpedance,
    electrical_response,
    solve_network,
)
from loudspeakerstudio.ui.schematic import SchematicCanvas, scene_point
from loudspeakerstudio.ui.schematic_preview import Preview

PROMPT = "Right-click or press Enter to complete connection"


def pos(c: SchematicCanvas, p: Point) -> QPoint:
    return c.view.mapFromScene(scene_point(p))


def click(c: SchematicCanvas, p: Point, *, right: bool = False) -> None:
    QTest.mouseClick(c.view.viewport(), RIGHT if right else LEFT, pos=pos(c, p))


def preview(c: SchematicCanvas, p: Point) -> Target | None:
    port = c.view.viewport()
    hover(port, pos(c, p))
    with patch.object(Preview, "badge", autospec=True) as badge:
        assert not port.grab().isNull()
        offer = c.view.offered
        assert (badge.call_args.args[1] == PROMPT) == bool(offer)
    return offer.end if offer else None


@pytest.mark.parametrize("vertical", [False, True])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("bend", [False, True])
@pytest.mark.parametrize("side", [-1, 1])
def test_orientations(
    qtbot: QtBot, vertical: bool, reverse: bool, bend: bool, side: int
) -> None:
    initial = routing_session()

    def xy(x: int, y: int) -> Point:
        return (y, x) if vertical else (x, y)

    a = xy(20, 16)
    cursor = xy(20 + (-5 if reverse else 5), 16)
    b = (
        xy(cursor[vertical], 16 + 7 * side)
        if bend
        else xy(20 + (-12 if reverse else 12), 16)
    )
    # Ground is a real one-pin destination. Start with a clear wire end.
    initial.connect_wire(xy(20, 13), a, open_start=True, open_end=True)
    target = Target(initial.place_symbol(Tool.G, b), "ground")
    s = ProjectSession(initial.project)
    c = show(qtbot, s)
    c.tools.modes[reverse].click()
    click(c, a)
    assert preview(c, cursor) == target
    QTest.keyClick(c.view, KEY.Key_Return)
    assert not c.view.start and len(s.history.past) == 1
    assert paths(s)[0] in ((xy(20, 13), a, cursor, b), (xy(20, 13), a, b))
    assert node(s, target) == node(s, endpoint(s, xy(20, 13)))


def test_two_drivers(qtbot: QtBot, tmp_path: Path) -> None:
    initial = routing_session()
    src = pin(drawing(initial).parts[0].owner)
    drivers = []
    for y in (5, 16):
        drivers.append(
            pin(initial.place_symbol(Tool.D, (28, y), 90, create_driver=True))
        )
        initial.place_symbol(Tool.G, (28, y + 2), direct=True)
    s = ProjectSession(initial.project)
    c = show(qtbot, s)
    click(c, (3, 3))
    assert preview(c, (12, 3)) == drivers[0]
    click(c, (12, 3), right=True)
    assert paths(s) == [((3, 3), (28, 3))]
    first = s.project
    QTest.mouseDClick(c.view.viewport(), LEFT, pos=pos(c, (15, 3)))
    assert preview(c, (15, 14)) == drivers[1]
    assert s.project is first and len(s.history.past) == 1
    QTest.keyClick(c.view, KEY.Key_Enter, Qt.KeyboardModifier.KeypadModifier)
    assert paths(s) == [
        ((3, 3), (15, 3)),
        ((15, 3), (28, 3)),
        ((15, 3), (15, 14), (28, 14)),
    ]
    assert len(s.history.past) == 2
    manual = ProjectSession(initial.project)
    manual.connect_wire(src, drivers[0])
    manual.connect_wire((15, 3), drivers[1], ((15, 14),))
    # Each first wire allocates its own node UUID. Compare both partitions
    # independently, including every return, then solve both networks.
    hz = np.array([20.0, 1000.0, 20000.0])
    loads = {d.owner: ResolvedImpedance(hz, [8.0] * len(hz)) for d in drivers}
    for session in (manual, s):
        circuit = session.project.active_version.circuit
        hot = node(session, src)
        ground = circuit.ground_node_id
        assert hot and ground and hot != ground and len(circuit.nodes) == 2
        for part in circuit.components:
            assert (part.positive_node_id, part.negative_node_id) == (hot, ground)
        result = electrical_response(solve_network(circuit, hz, loads))
        assert_allclose(result.input_impedance_ohm, 4.0, rtol=1e-12, atol=1e-14)
    assert paths(manual) == paths(s)
    full = s.project
    s.undo()
    assert s.project == first
    s.redo()
    assert s.project == full
    roundtrip(s, tmp_path)


def test_alpha6_bus(qtbot: QtBot, tmp_path: Path) -> None:
    initial, start, pins = parallel()
    initial.connect_wire((19, 1), (19, 10), open_start=True, open_end=True)
    cross = endpoint(initial, (19, 1))
    s = ProjectSession(initial.project)
    c = show(qtbot, s)
    click(c, (6, 3))
    assert preview(c, (8, 3)) is None
    click(c, (8, 3), right=True)
    assert c.view.start == start and not s.modified
    assert preview(c, (24, 3)) == pins[-1]
    assert c.view.offered and c.view.offered.plan.intermediate == tuple(pins[:-1])
    click(c, (24, 3), right=True)
    assert node(s, cross) != node(s, pins[0])
    assert len(s.history.past) == 1
    manual = ProjectSession(initial.project)
    prev = start
    for target in pins:
        manual.connect_wire(prev, target)
        prev = target
    assert paths(manual) == paths(s)
    assert s.project.active_version.circuit == manual.project.active_version.circuit
    hz = np.array([20.0, 100.0, 1000.0, 10000.0, 20000.0])
    loads = {pins[-1].owner: ResolvedImpedance(hz, [8.0] * len(hz))}
    for circuit in (
        manual.project.active_version.circuit,
        s.project.active_version.circuit,
    ):
        response = electrical_response(solve_network(circuit, hz, loads))
        jw = 2j * np.pi * hz
        expected = 1 / (1 / (jw * 0.001) + jw * 0.00001 + 1 + 1 / 8)
        assert_allclose(response.input_impedance_ohm, expected, rtol=1e-12, atol=1e-14)
    s.undo()
    assert s.project == initial.project
    s.redo()
    roundtrip(s, tmp_path)


def test_waypoints_and_free_end(qtbot: QtBot) -> None:
    s = routing_session()
    s.connect_wire((26, 14), (26, 20), open_start=True, open_end=True)
    end = endpoint(s, (26, 14))
    c = show(qtbot, s)
    click(c, (3, 3))
    click(c, (10, 3))
    click(c, (10, 14))
    assert preview(c, (18, 14)) == end
    QTest.keyClick(c.view, KEY.Key_Enter)
    assert paths(s)[0] in (
        ((3, 3), (10, 3), (10, 14), (26, 14), (26, 20)),
        ((26, 20), (26, 14), (10, 14), (10, 3), (3, 3)),
    )


@pytest.mark.parametrize(
    "case",
    ["ambiguous", "missing", "short", "bypass", "duplicate", "overlap"],
)
def test_no_commit(qtbot: QtBot, case: str) -> None:
    initial = routing_session()
    src = pin(drawing(initial).parts[0].owner)
    point = (10, 3)
    if case == "short":
        initial.place_symbol(Tool.G, (18, 3))
    if case == "ambiguous":
        initial.place_symbol(Tool.L, (18, 5), 90)
        initial.place_symbol(Tool.C, (12, 15), 0)
    if case == "bypass":
        initial.place_symbol(Tool.R, (11, 3))
        point = (16, 3)
        initial.place_symbol(Tool.C, (21, 5), 90)
    if case == "duplicate":
        initial.connect_wire(src, (7, 3), open_end=True)
        initial.place_symbol(Tool.R, (18, 5), 90)
    if case == "overlap":
        for kind in (Tool.L, Tool.C):
            initial.place_symbol(kind, (18, 5), 90)
    s = ProjectSession(initial.project)
    c = show(qtbot, s)
    click(c, (3, 3))
    assert preview(c, point) is None
    click(c, point, right=True)
    QTest.keyClick(c.view, KEY.Key_Return)
    assert c.view.start == src and s.project is initial.project and not s.history.past
    QTest.keyClick(c.view, KEY.Key_Escape)
    assert c.view.start is None


def test_stale_disabled_manual_and_cancel(qtbot: QtBot) -> None:
    initial = routing_session()
    part = pin(initial.place_symbol(Tool.C, (18, 5), 90))
    src = pin(drawing(initial).parts[0].owner)
    s = ProjectSession(initial.project)
    c = show(qtbot, s)
    v = c.view
    scene = v.scene()
    count = len(scene.items())
    with patch.object(s.simulation, "refresh") as refresh:
        for _ in range(12):
            click(c, (18, 3))
            assert preview(c, (9, 3)) == src
            click(c, (9, 10), right=True)
            assert v.start == part
            assert preview(c, (9, 10)) is None
            QTest.keyClick(v, KEY.Key_Escape)
            assert not v.offered and not v.start
            assert len(scene.items()) == count
        click(c, (3, 3))
        assert preview(c, (10, 3)) == part
        c.tools.guides.setChecked(False)
        QTest.keyClick(v, KEY.Key_Enter)
        assert v.start == src and preview(c, (10, 3)) is None
        assert s.project is initial.project and not s.history.past
        refresh.assert_not_called()
    click(c, (18, 3))
    assert node(s, src) == node(s, part) is not None


def test_stale_session_and_hidden_goal(qtbot: QtBot) -> None:
    initial = routing_session()
    destination = pin(initial.place_symbol(Tool.C, (22, 5), 90))
    s = ProjectSession(initial.project)
    c = show(qtbot, s)
    click(c, (3, 3))
    assert preview(c, (10, 3)) == destination
    c.view.zoom(pos(c, (3, 3)), 4.0)
    assert preview(c, (10, 3)) is None
    c.view.restore_view("0 0 1")
    assert preview(c, (10, 3)) == destination
    # Deliberately hold back the observer's canvas refresh.
    s.on_change = lambda: None
    s.move_symbols({destination.owner}, (0, 3))
    changed = s.project
    QTest.keyClick(c.view, KEY.Key_Return)
    assert s.project is changed and not drawing(s).routes and c.view.start


def test_ambiguous_then_manual_waypoint(qtbot: QtBot) -> None:
    initial = routing_session()
    a = pin(initial.place_symbol(Tool.R, (15, 5), 90))
    b = pin(initial.place_symbol(Tool.D, (26, 5), 90, create_driver=True))
    s = ProjectSession(initial.project)
    c = show(qtbot, s)
    click(c, (3, 3))
    assert preview(c, (13, 3)) is None
    click(c, (13, 3), right=True)
    assert c.view.start and not s.modified
    assert preview(c, (20, 3)) == b
    click(c, (20, 3))
    assert c.view.start and not s.modified
    click(c, (26, 3))
    assert node(s, a) == node(s, b) is not None
    assert len(s.history.past) == 1


def test_inferred_shunt_protection(qtbot: QtBot) -> None:
    initial = routing_session()
    src = pin(drawing(initial).parts[0].owner)
    part = initial.place_symbol(Tool.R, (18, 5), 90)
    initial.connect_wire(src, pin(part, True), ((3, 1), (22, 1), (22, 7)))
    s = ProjectSession(initial.project)
    c = show(qtbot, s)
    click(c, (3, 3))
    assert preview(c, (10, 3)) is None
    click(c, (10, 3), right=True)
    assert not s.modified
    # An explicit, remote terminal-to-terminal shunt remains a manual choice.
    click(c, (18, 3))
    assert node(s, src) == node(s, pin(part)) is not None
