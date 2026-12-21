"""Qt gestures for free drawing, wire movement and mixed destinations."""

from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QWidget
from test_free_wires import free
from test_schematic_contacts import endpoint, paths
from test_schematic_gestures import assert_ring, dots, grid, markers_at
from test_wiring import drawing, node, pin
from test_wiring_ui import ALT, KEY, LEFT, hover
from test_wiring_ui import window as window

from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.schematic_preview import Preview, scene_point


def double(port: QWidget, pos: QPoint) -> None:
    QTest.mouseClick(port, LEFT, pos=pos)
    QTest.mouseDClick(port, LEFT, pos=pos)


@pytest.mark.parametrize("theme", [DARK, LIGHT])
def test_free_wire_preview_and_cancel(
    window: MainWindow, theme: Theme, tmp_path: Path
) -> None:
    window.apply_theme(theme)
    s = window.session
    v = window.crossover.canvas.view
    port = v.viewport()
    before = s.project
    current = s.simulation.current
    changes = []
    s.on_change = lambda: changes.append(s.project)
    double(port, grid(7, 4) + QPoint(5, -4))
    assert v.start == (7, 4) and v.open_start
    QTest.mouseClick(port, LEFT, pos=grid(11, 7))
    assert v.via == ((11, 4), (11, 7))
    hover(port, grid(16, 7))
    pix = port.grab()
    ratio = pix.devicePixelRatio()
    img = pix.toImage()
    center = grid(7, 4)
    assert any(
        img.pixelColor(round((center.x() + x) * ratio), round((center.y() + y) * ratio))
        == QColor(theme.open_pin)
        for x in range(-6, 7)
        for y in range(-6, 7)
    )
    assert s.project is before and not changes and not s.modified
    assert s.simulation.current is current
    QTest.keyClick(v, KEY.Key_Escape)
    assert not v.start and not v.open_start and not v.via
    assert s.project is before and not changes and not s.modified
    double(port, grid(7, 4))
    path = tmp_path / "pending.lss"
    s.save(path)
    restored = ProjectSession()
    restored.open_project(path)
    assert restored.project == before
    assert not drawing(restored).routes and not drawing(restored).junctions


@pytest.mark.parametrize("theme", [DARK, LIGHT])
def test_free_wire_complete_extend_select_delete(
    window: MainWindow, theme: Theme
) -> None:
    window.apply_theme(theme)
    s = window.session
    v = window.crossover.canvas.view
    port = v.viewport()
    before = s.project
    changes = []

    def changed() -> None:
        changes.append(s.project)
        window._refresh()

    s.on_change = changed
    double(port, grid(7, 3))
    double(port, grid(7, 3))
    assert v.start == (7, 3) and s.project is before and not changes
    QTest.mouseClick(port, LEFT, pos=grid(10, 6))
    double(port, grid(14, 6))
    assert not v.open_start and not v.start and not v.via
    assert changes == [s.project]
    assert paths(s) == [((7, 3), (10, 3), (10, 6), (14, 6))]
    assert_ring(window, 7, 3)
    assert_ring(window, 14, 6)
    assert not markers_at(window, 10, 3) and not markers_at(window, 10, 6)
    QTest.mouseClick(port, LEFT, pos=grid(14, 6))
    assert v.start == endpoint(s, (14, 6)) and not v.open_start
    double(port, grid(16, 9))
    assert dots(window) == (3, 0) and len(drawing(s).routes) == 1
    QTest.mouseClick(port, LEFT, pos=grid(10, 5))
    assert v.wire_id
    QTest.mouseClick(port, LEFT, pos=grid(12, 10))
    assert not v.wires and not v.start
    QTest.mousePress(port, LEFT, pos=grid(6, 1))
    QTest.mouseMove(port, grid(17, 11))
    assert v.marquee is not None
    QTest.mouseRelease(port, LEFT, pos=grid(17, 11))
    assert v.wire_id and not v.start
    QTest.keyClick(v, KEY.Key_Backspace)
    assert not drawing(s).routes and not drawing(s).junctions
    assert (
        dots(window) == (1, 0)
        and s.project.active_version.circuit == before.active_version.circuit
    )


def test_double_click_across_snap_boundary(window: MainWindow) -> None:
    s = window.session
    v = window.crossover.canvas.view
    port = v.viewport()
    double(port, grid(7, 4))
    QTest.mouseClick(port, LEFT, pos=grid(11, 8) + QPoint(7, 0))
    assert v.via == ((11, 4), (11, 8))
    QTest.mouseDClick(port, LEFT, pos=grid(11, 8) + QPoint(8, 0))
    assert paths(s) == [((7, 4), (12, 4), (12, 8))]
    assert not v.start and len(drawing(s).junctions) == 2


@pytest.mark.parametrize("target", ["pin", "end", "branch", "ground"])
def test_free_start_to_target(window: MainWindow, target: str) -> None:
    s = window.session
    v = window.crossover.canvas.view
    port = v.viewport()
    a = pin(drawing(s).parts[0].owner)
    if target in {"end", "branch"}:
        s.connect_wire(a, (15, 3), open_end=True)
    pos = {"pin": (3, 3), "end": (15, 3), "branch": (9, 3), "ground": (3, 7)}[target]
    double(port, grid(16, 11))
    assert v.open_start
    if target == "pin":
        # Approach horizontally without traversing the source return.
        QTest.mouseClick(port, LEFT, pos=grid(16, 3))
    hover(port, grid(*pos))
    assert v.destination()[1] is not None
    double(port, grid(*pos))
    assert not v.start and not v.open_start
    t = endpoint(s, (16, 11))
    assert_ring(window, 16, 11)
    assert node(s, t) == node(s, pin(a.owner, target == "ground")) is not None
    if target == "branch":
        assert dots(window) == (2, 1)
    if target == "end":
        assert not markers_at(window, 15, 3)
        assert len(drawing(s).routes) == len(drawing(s).junctions) == 1


@pytest.mark.parametrize(
    "gesture", ["tool", "placed", "space", "pan", "move", "marquee", "body"]
)
def test_no_free_start_during_other_gesture(window: MainWindow, gesture: str) -> None:
    v = window.crossover.canvas.view
    port = v.viewport()
    pos = grid(12, 9)
    s = window.session
    if gesture == "tool":
        v.begin(Tool.R)
    elif gesture == "placed":
        v.begin(Tool.R)
        QTest.mouseClick(port, LEFT, pos=pos)
    elif gesture == "space":
        QTest.keyPress(v, KEY.Key_Space)
    elif gesture == "pan":
        QTest.mousePress(port, Qt.MouseButton.MiddleButton, pos=grid(8, 5))
    elif gesture in {"move", "marquee"}:
        QTest.mousePress(
            port, LEFT, pos=grid(3, 5) if gesture == "move" else grid(7, 4)
        )
        QTest.mouseMove(port, pos)
    else:
        pos = grid(3, 5)
    before = s.project
    QTest.mouseDClick(port, LEFT, pos=pos)
    assert not v.start and not v.open_start and before is s.project
    if gesture == "space":
        QTest.keyRelease(v, KEY.Key_Space)
    if gesture == "pan":
        QTest.mouseRelease(port, Qt.MouseButton.MiddleButton, pos=pos)
    QTest.keyClick(v, KEY.Key_Escape)
    if gesture in {"move", "marquee"}:
        QTest.mouseRelease(port, LEFT, pos=pos)


@pytest.mark.parametrize("theme", [DARK, LIGHT])
@pytest.mark.parametrize("option", [False, True])
def test_offset_wire_reconnection(
    window: MainWindow, theme: Theme, option: bool
) -> None:
    window.apply_theme(theme)
    s = window.session
    v = window.crossover.canvas.view
    port = v.viewport()
    a = pin(s.place_symbol(Tool.C, (7, 5), 90))
    b = pin(s.place_symbol(Tool.C, (16, 5), 90))
    s.connect_wire(a, b)
    original = s.project.active_version
    QTest.mouseClick(v.canvas.tools.modes[not option], LEFT)
    mods = ALT if option else Qt.KeyboardModifier.NoModifier
    QTest.mousePress(port, LEFT, mods, grid(11, 3))
    QTest.mouseMove(port, grid(11, 11))
    QTest.mouseRelease(port, LEFT, mods, grid(11, 11))
    detached = s.project
    current = s.simulation.current
    assert node(s, a) is node(s, b) is None
    assert paths(s) == [((7, 11), (16, 11))]
    for x in (7, 16):
        for y in (3, 11):
            assert_ring(window, x, y)
    for cancel in (True, False):
        start = grid(11, 11) + QPoint(0, 3)
        final = grid(11, 3) + QPoint(6, 10)
        QTest.mousePress(port, LEFT, mods, start)
        QTest.mouseMove(port, final)
        assert v.dragging and v.detaching and v.delta() == (0, -8)
        with patch.object(
            Preview, "ring", autospec=True, side_effect=Preview.ring
        ) as ring:
            assert not port.grab().isNull()
            assert {(7, 3), (16, 3)} <= {call.args[1] for call in ring.call_args_list}
        assert s.project is detached and s.simulation.current is current
        if cancel:
            QTest.keyClick(v, KEY.Key_Escape)
        QTest.mouseRelease(port, LEFT, mods, final)
        if cancel:
            assert s.project is detached and not v.dragging
    assert s.project.active_version == original
    assert dots(window) == (3, 0)


def test_free_marquee_with_component(window: MainWindow) -> None:
    s = window.session
    v = window.crossover.canvas.view
    port = v.viewport()
    dest = pin(s.place_symbol(Tool.R, (4, 4)), True)
    c = s.place_symbol(Tool.C, (15, 12))
    wire = free(s, (6, 12), (12, 12))
    QTest.mouseClick(v.canvas.tools.modes[True], LEFT)
    QTest.mousePress(port, LEFT, pos=grid(5, 10))
    QTest.mouseMove(port, grid(18, 14))
    QTest.mouseRelease(port, LEFT, pos=grid(18, 14))
    assert v.selected() == {c} and v.wires == {wire}
    QTest.mousePress(port, LEFT, pos=grid(9, 12))
    QTest.mouseMove(port, grid(9, 4))
    QTest.mouseRelease(port, LEFT, pos=grid(9, 4))
    assert node(s, dest) == node(s, endpoint(s, (12, 4))) is not None
    assert_ring(window, 12, 4)
    assert node(s, pin(c)) is None and dots(window)[1] == 0


def test_new_wire_insertion_and_branch(window: MainWindow) -> None:
    s = window.session
    v = window.crossover.canvas.view
    port = v.viewport()
    double(port, grid(6, 5))
    double(port, grid(17, 5))
    double(port, grid(13, 5))
    assert v.start == (13, 5) and not v.open_start
    double(port, grid(13, 10))
    assert dots(window) == (4, 1)
    v.begin(Tool.L)
    pos = v.mapFromScene(scene_point((9, 5))) + QPoint(6, 6)
    hover(port, pos)
    assert v.slot()
    QTest.mouseClick(port, LEFT, pos=pos)
    assert node(s, endpoint(s, (6, 5))) != node(s, endpoint(s, (17, 5)))
    assert dots(window) == (4, 1)
