"""Secondary clicks during a primary toolbar drag and replacement feedback."""

import pytest
from PySide6.QtCore import QPoint
from PySide6.QtGui import QContextMenuEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QToolButton, QWidget
from test_schematic_contacts import paths
from test_schematic_gestures import assert_ring, grid
from test_wiring import drawing, node, pin
from test_wiring_ui import KEY, LEFT, RIGHT, hover
from test_wiring_ui import window as window

from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.main_window import MainWindow


def drag_tool(
    window: MainWindow, tool: Tool, point: QPoint
) -> tuple[QToolButton, QPoint]:
    view = window.crossover.canvas.view
    button = view.canvas.tools.buttons[tool]
    local = button.mapFromGlobal(view.viewport().mapToGlobal(point))
    QTest.mousePress(button, LEFT)
    QTest.mouseMove(button, local)
    assert view.from_drag and view.tool is tool and view.pointer == point
    return button, local


@pytest.mark.parametrize("tool", list(Tool))
def test_toolbar_rotation_and_release(window: MainWindow, tool: Tool) -> None:
    s = window.session
    if tool is Tool.D:
        s.add_driver()
    view = window.crossover.canvas.view
    before, result = s.project, s.simulation.current
    edits = []

    def changed() -> None:
        edits.append(s.project)
        window._refresh()

    s.on_change = changed
    point = grid(11, 6) + QPoint(5, -4)
    button, local = drag_tool(window, tool, point)
    initial, turned = (90, 180) if tool == Tool.D else (0, 90)
    assert view.angle == initial
    for press, expected in (
        (QTest.mousePress, turned),
        (QTest.mouseDClick, initial),
        (QTest.mousePress, turned),
    ):
        press(button, RIGHT, pos=local)
        assert view.angle == expected and view._grid() == (11, 6)
        menu = QContextMenuEvent(
            QContextMenuEvent.Reason.Mouse, local, button.mapToGlobal(local)
        )
        QApplication.sendEvent(button, menu)
        assert menu.isAccepted() and not view.menu.isVisible()
        QTest.mouseRelease(button, RIGHT, pos=local)
        assert view.angle == expected and view.from_drag and view.tool == tool
        assert not view.start and not view.selected() and not view.wires
        assert s.project is before and not edits and s.simulation.current is result
        assert not view.viewport().grab().isNull()
    QTest.mouseRelease(button, LEFT, pos=local)
    assert edits == [s.project] and len(view.canvas.symbols) == 3
    assert not view.tool and not view.from_drag and not button.isChecked()
    layout = drawing(s)
    part = (layout.grounds if tool is Tool.G else layout.parts)[-1]
    assert view.selected() == {part.owner}
    assert part.rotation == turned and part.position == (11, 6)
    if tool is not Tool.G:
        assert (part.anchor(True), part.anchor(False)) == (
            ((13, 6), (9, 6)) if tool is Tool.D else ((11, 4), (11, 8))
        )
        assert (
            s.project.active_version.circuit.components[-1].component_id == part.owner
        )


@pytest.mark.parametrize("cancel", [True, False])
def test_release_left_before_right(window: MainWindow, cancel: bool) -> None:
    s = window.session
    view = window.crossover.canvas.view
    before = s.project
    button, local = drag_tool(window, Tool.L, grid(9, 3))
    QTest.mousePress(button, RIGHT, pos=local)
    assert view.angle == 90 and view.from_drag
    if cancel:
        QTest.keyClick(view, KEY.Key_Escape)
    QTest.mouseRelease(button, LEFT, pos=local)
    after = s.project
    QTest.mouseRelease(button, RIGHT, pos=local)
    assert s.project is after and not view.tool and not view.start
    assert not view.menu.isVisible() and not view.from_drag
    if cancel:
        assert after is before and not s.modified
    else:
        assert len(drawing(s).parts) == 2 and drawing(s).parts[-1].rotation == 90


@pytest.mark.parametrize("mode", ["button", "key", "drag"])
@pytest.mark.parametrize("branch", [False, True])
def test_rotated_pin_target(window: MainWindow, mode: str, branch: bool) -> None:
    s = window.session
    view = window.crossover.canvas.view
    port = view.viewport()
    a = pin(drawing(s).parts[0].owner)
    b = pin(s.place_symbol(Tool.R, (20, 3)))
    if branch:
        s.connect_wire(a, b)
    x = 10 if branch else 18
    pos = grid(x, 5) + QPoint(-5, 6)
    before = s.project
    target: QWidget
    if mode == "drag":
        target, local = drag_tool(window, Tool.C, pos)
    else:
        if mode == "button":
            QTest.mouseClick(view.canvas.tools.buttons[Tool.C], LEFT)
        else:
            QTest.keyClick(view, KEY.Key_C)
        hover(port, pos)
        target, local = port, pos
    assert not view.hits() and not view.slot()
    QTest.mouseClick(target, RIGHT, pos=local)
    (hit,) = view.hits()
    assert hit.role == "positive" and hit.point == (x, 3)
    assert hit.destination == ((x, 3) if branch else b)
    assert not port.grab().isNull() and s.project is before
    if mode == "drag":
        QTest.mouseRelease(target, LEFT, pos=local)
    else:
        QTest.mouseClick(port, LEFT, pos=pos)
    cap = drawing(s).parts[-1]
    assert cap.rotation == 90 and cap.anchor(True) == hit.point
    assert node(s, pin(cap.owner)) == node(s, b) is not None
    assert node(s, pin(cap.owner, True)) is None
    assert len(drawing(s).routes) == (2 if branch else 0)


@pytest.mark.parametrize("tool", [Tool.C, Tool.D])
@pytest.mark.parametrize("insert", [True, False])
def test_turn_auto_aligned_preview(
    window: MainWindow, tool: Tool, insert: bool
) -> None:
    s = window.session
    if tool is Tool.D:
        s.add_driver()
    view = window.crossover.canvas.view
    a = pin(drawing(s).parts[0].owner)
    b = pin(s.place_symbol(Tool.R, (20, 3)))
    s.connect_wire(a, b)
    before = s.project
    button, local = drag_tool(window, tool, grid(10, 3))
    slot = view.slot()
    assert slot and slot.rotation == (180 if tool is Tool.D else 0)
    QTest.mouseClick(button, RIGHT, pos=local)
    assert view.angle == 90 and view.slot() is None and not view.hits()
    if insert:
        QTest.mouseClick(button, RIGHT, pos=local)
        assert view.slot() == slot and view.angle == slot.rotation
    assert s.project is before and not view.viewport().grab().isNull()
    QTest.mouseRelease(button, LEFT, pos=local)
    part = drawing(s).parts[-1]
    if insert:
        assert part.rotation == slot.rotation
        assert node(s, a) == node(s, pin(part.owner, tool is Tool.D)) is not None
        assert node(s, b) == node(s, pin(part.owner, tool is not Tool.D)) is not None
        assert node(s, a) != node(s, b)
    else:
        assert part.rotation == 90 and node(s, a) == node(s, b) is not None
        assert node(s, pin(part.owner)) is node(s, pin(part.owner, True)) is None
        assert len(drawing(s).routes) == 1


@pytest.mark.parametrize("theme", [LIGHT, DARK])
def test_delete_and_drop_replacement(window: MainWindow, theme: Theme) -> None:
    window.apply_theme(theme)
    s = window.session
    view = window.crossover.canvas.view
    port = view.viewport()
    a = pin(s.place_symbol(Tool.R, (10, 3), 90), True)
    b = pin(s.place_symbol(Tool.R, (10, 15), 90))
    s.connect_wire(a, b)
    cap = s.place_symbol(Tool.C, (10, 9), 90, series=True)
    leads = paths(s)
    QTest.mouseClick(port, LEFT, pos=grid(10, 9))
    assert view.selected() == {cap} and not view.wires
    QTest.keyClick(view, KEY.Key_Delete)
    assert paths(s) == leads
    assert_ring(window, 10, 7)
    assert_ring(window, 10, 11)
    assert not port.grab().isNull()
    button, local = drag_tool(window, Tool.L, grid(10, 9))
    assert not view.hits()
    QTest.mouseClick(button, RIGHT, pos=local)
    assert [h.point for h in view.hits()] == [(10, 7), (10, 11)]
    assert not port.grab().isNull()
    QTest.mouseRelease(button, LEFT, pos=local)
    coil = drawing(s).parts[-1]
    assert coil.rotation == 90 and paths(s) == leads
    assert node(s, a) == node(s, pin(coil.owner)) is not None
    assert node(s, b) == node(s, pin(coil.owner, True)) is not None
    assert node(s, a) != node(s, b)
