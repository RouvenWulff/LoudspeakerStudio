"""Exercise editor gestures through Qt, including transient foreground feedback."""

from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QGraphicsEllipseItem, QWidget
from pytestqt.qtbot import QtBot
from test_wiring import drawing, node, pin, routed_network, routing_session

from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models.schematic import Target
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.schematic import scene_point

LEFT = Qt.MouseButton.LeftButton
RIGHT = Qt.MouseButton.RightButton
SHIFT = Qt.KeyboardModifier.ShiftModifier
ALT = Qt.KeyboardModifier.AltModifier
KEY = Qt.Key


def hover(port: QWidget, point: QPoint) -> None:
    """Deliver button-free motion independently of offscreen window stacking."""
    event = QMouseEvent(
        QEvent.Type.MouseMove,
        QPointF(point),
        QPointF(port.mapToGlobal(point)),
        Qt.MouseButton.NoButton,
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
    )
    QApplication.sendEvent(port, event)


@pytest.fixture
def window(qtbot: QtBot) -> MainWindow:
    w = MainWindow(routing_session())
    qtbot.addWidget(w, before_close_func=lambda _: w.session.new_project())
    w.resize(w.minimumSize())
    w.show()
    w.workspace.click()
    QApplication.processEvents()
    # Exercise the original pixel hit boundaries at 15 pixels per grid step.
    w.crossover.canvas.view.restore_view("0 0 1")
    return w


@pytest.mark.parametrize("theme", [DARK, LIGHT])
def test_wiring_feedback(window: MainWindow, theme: Theme, tmp_path: Path) -> None:
    window.apply_theme(theme)
    s = window.session
    v = window.crossover.canvas.view
    port = v.viewport()
    a = pin(drawing(s).parts[0].owner)
    b = pin(s.place_symbol(Tool.R, (14, 6)))
    path = tmp_path / "pending.lss"
    s.save(path)
    original = s.project
    result = s.simulation.current

    def rings() -> int:
        return sum(
            isinstance(i, QGraphicsEllipseItem)
            and i.pen().color() == QColor(theme.open_pin)
            for i in v.scene().items()
        )

    assert rings() == 3
    for cancel in (True, False):
        QTest.mouseClick(port, LEFT, pos=QPoint(49, 46))
        assert v.start == a and v.tool is None and not v.selected()
        QTest.mouseClick(port, LEFT, pos=QPoint(105, 60))
        assert v.via == ((7, 3), (7, 4))
        hover(port, QPoint(180, 90))
        assert v.pointer == QPoint(180, 90)
        assert v.destination() == ((12, 6), b)
        assert not port.grab().isNull()
        assert (
            s.project is original and s.simulation.current is result and not s.modified
        )
        if cancel:
            s.save(path)
            restored = ProjectSession()
            restored.open_project(path)
            assert restored.project == original
            QTest.keyClick(v, KEY.Key_Escape)
            assert not v.via and not v.start and not s.modified
        else:
            QTest.mouseClick(port, LEFT, pos=QPoint(180, 90))
    assert node(s, a) == node(s, b) is not None
    assert drawing(s).routes[0].bends == ((7, 3), (7, 4), (12, 4))
    assert rings() == 1 and v.start is None and s.modified
    assert s.simulation.current is not result
    QTest.mouseClick(port, LEFT, pos=QPoint(135, 60))
    assert v.wire_id == drawing(s).routes[0].route_id
    assert not port.grab().isNull()
    QTest.keyClick(v, KEY.Key_F10, SHIFT)
    assert [action.text() for action in v.menu.actions()] == [
        "Zoom to Fit",
        "",
        "Delete wire",
        "",
        "Export Graphics…",
        "Export Bill of Materials…",
    ]
    v.menu.close()
    QTest.keyClick(v, KEY.Key_Backspace)
    assert not drawing(s).routes and rings() == 3 and node(s, a) is node(s, b) is None


def test_branch_and_junction(window: MainWindow) -> None:
    s = window.session
    v = window.crossover.canvas.view
    port = v.viewport()
    a = pin(drawing(s).parts[0].owner)
    b = pin(s.place_symbol(Tool.R, (16, 3)))
    c = pin(s.place_symbol(Tool.C, (9, 10), 90))
    d = pin(s.place_symbol(Tool.L, (15, 9)))
    s.connect_wire(a, b)
    for pos in [(9, 8), (9, 3)]:
        QTest.mouseClick(port, LEFT, pos=QPoint(*pos) * 15)
    j = Target(drawing(s).junctions[0].owner, "junction")
    assert node(s, c) == node(s, a) == node(s, j) is not None
    QTest.mouseClick(port, LEFT, pos=QPoint(135, 45))
    assert v.start == j
    QTest.mouseClick(port, LEFT, pos=QPoint(135, 15))
    QTest.mouseClick(port, LEFT, pos=QPoint(195, 135))
    assert node(s, d) == node(s, a)
    QTest.mouseClick(port, RIGHT, pos=QPoint(195, 90))
    action = v.menu.actions()[2]
    assert action.text() == "Delete wire"
    v.menu.close()
    action.trigger()
    assert node(s, d) is None and node(s, b) == node(s, c)
    QTest.mouseClick(port, LEFT, pos=QPoint(45, 45))
    assert v.start == a
    s.duplicate_version()
    assert v.start is None and not v.via


@pytest.mark.parametrize("mode", ["button", "key", "drop", "move"])
@pytest.mark.parametrize("offset", [0, 7])
def test_insert(window: MainWindow, mode: str, offset: int) -> None:
    s = window.session
    v = window.crossover.canvas.view
    port = v.viewport()
    a = pin(drawing(s).parts[0].owner)
    b = pin(s.place_symbol(Tool.R, (16, 3)))
    s.connect_wire(a, b)
    button = v.canvas.tools.buttons[Tool.C]
    if mode == "move":
        v.canvas.tools.modes[False].click()
        s.place_symbol(Tool.C, (9, 8))
    old = s.project
    result = s.simulation.current
    target = QPoint(135 + offset, 45 + offset)
    local = button.mapFromGlobal(port.mapToGlobal(target))
    changes = []

    def changed() -> None:
        changes.append(s.project)
        window._refresh()

    s.on_change = changed
    for abort in (True, False):
        if mode == "button":
            QTest.mouseClick(button, LEFT)
        elif mode == "key":
            QTest.keyClick(v, KEY.Key_C)
        elif mode == "drop":
            QTest.mousePress(button, LEFT)
        else:
            QTest.mousePress(port, LEFT, pos=QPoint(135, 120))
        if mode == "drop":
            QTest.mouseMove(button, local)
        else:
            motion = QTest.mouseMove if mode == "move" else hover
            motion(port, QPoint(60, 45))
            assert v.pointer == QPoint(60, 45)
            assert v.slot() is None
            assert not port.grab().isNull()
            motion(port, target)
            assert v.pointer == target
        slot = v.slot()
        assert slot and (slot.first, slot.last) == ((7, 3), (11, 3))
        assert not port.grab().isNull()
        assert s.project is old and not changes and s.simulation.current is result
        if abort:
            QTest.keyClick(v, KEY.Key_Escape)
        if mode == "drop":
            QTest.mouseRelease(button, LEFT, pos=local)
        elif mode == "move":
            QTest.mouseRelease(port, LEFT, pos=target)
        elif not abort:
            QTest.mouseClick(port, LEFT, pos=target)
        if abort:
            assert s.project is old and not changes
    assert changes == [s.project] and len(drawing(s).routes) == 2
    placed = drawing(s).parts[-1]
    assert (placed.anchor(True), placed.anchor(False)) == ((7, 3), (11, 3))
    assert node(s, pin(placed.owner)) == node(s, a) is not None
    assert node(s, pin(placed.owner, True)) == node(s, b) is not None
    assert node(s, a) != node(s, b)
    assert s.simulation.current is not result and not v.dragging and not v.tool


@pytest.mark.parametrize("zoom", [0.5, 1.0, 2.0, 5.0, 0.25])
@pytest.mark.parametrize("reverse", [False, True])
def test_marquee(window: MainWindow, zoom: float, reverse: bool) -> None:
    s = window.session
    v = window.crossover.canvas.view
    port = v.viewport()
    a = s.place_symbol(Tool.R, (9, 6))
    b = s.place_symbol(Tool.L, (9, 11))
    v.zoom(QPoint(135, 90), zoom)
    v.centerOn(scene_point((9, 6)))
    p = s.project
    result = s.simulation.current
    start = v.mapFromScene(scene_point((6, 5)))
    end = v.mapFromScene(scene_point((12, 7)))
    if reverse:
        start, end = end, start
    QTest.mousePress(port, LEFT, pos=start)
    QTest.mouseMove(port, end)
    assert v.marquee is not None and not port.grab().isNull()
    QTest.mouseRelease(port, LEFT, pos=end)
    assert v.selected() == {a}
    v.centerOn(scene_point((9, 11)))
    start = v.mapFromScene(scene_point((6, 9)))
    end = v.mapFromScene(scene_point((12, 13)))
    QTest.mousePress(port, LEFT, SHIFT, start)
    QTest.mouseMove(port, end)
    QTest.mouseRelease(port, LEFT, SHIFT, end)
    assert v.selected() == {a, b} and window.crossover.properties.text() == "2 selected"
    QTest.mouseClick(port, LEFT, SHIFT, v.mapFromScene(scene_point((9, 11))))
    assert v.selected() == {a}
    QTest.keyClick(v, KEY.Key_Escape)
    assert not v.selected() and s.project is p and s.simulation.current is result


@pytest.mark.parametrize("mode", ["normal", "option", "toolbar"])
def test_drag_group(window: MainWindow, mode: str) -> None:
    window.crossover.canvas.tools.modes[False].click()
    s = window.session
    v = window.crossover.canvas.view
    port = v.viewport()
    a = pin(drawing(s).parts[0].owner)
    r = s.place_symbol(Tool.R, (9, 3))
    c = s.place_symbol(Tool.C, (15, 6), 90)
    s.connect_wire(a, pin(r))
    s.connect_wire(pin(r, True), pin(c))
    start = QPoint(135, 45)
    end = QPoint(150, 90)
    QTest.mouseClick(port, LEFT, pos=start)
    QTest.mouseClick(port, LEFT, SHIFT, QPoint(225, 90))
    assert v.selected() == {r, c}
    old = s.project
    result = s.simulation.current
    mods = ALT if mode == "option" else Qt.KeyboardModifier.NoModifier
    for cancel in (True, False):
        if mode == "toolbar":
            QTest.mouseClick(port, RIGHT, pos=start)
            fit, nav, action, divider, graphic, bill = v.menu.actions()
            assert divider.isSeparator() and [graphic.text(), bill.text()] == [
                "Export Graphics…",
                "Export Bill of Materials…",
            ]
            assert fit.text() == "Zoom to Fit" and nav.isSeparator()
            assert action.text() == "Delete"
            # Offscreen window activation is queued when a popup closes.
            v.menu.close()
            QApplication.processEvents()
            window.activateWindow()
            QApplication.processEvents()
            QTest.mouseClick(v.canvas.tools.modes[True], LEFT)
        QTest.mousePress(port, LEFT, mods, start)
        QTest.mouseMove(port, end)
        assert v.pointer == end
        assert v.dragging and v.detaching == (mode != "normal")
        assert not port.grab().isNull()
        assert s.project is old and s.simulation.current is result
        if cancel:
            QTest.keyClick(v, KEY.Key_Escape)
        QTest.mouseRelease(port, LEFT, mods, end)
        if cancel:
            assert s.project is old and v.selected() == {r, c}
    assert [i.position for i in drawing(s).parts[1:]] == [(10, 6), (16, 9)]
    assert node(s, pin(r, True)) == node(s, pin(c)) is not None
    if mode == "normal":
        assert s.project.active_version.circuit is old.active_version.circuit
        assert s.simulation.current is result
    else:
        assert node(s, a) is not None and node(s, pin(r)) is None
        (free,) = drawing(s).junctions
        assert free.position == (7, 3) and free.node == node(s, a)
        assert drawing(s).routes[0].end == Target(free.owner, "junction")
        # Both ends of the detached group were already on an open spur.
        assert s.simulation.current is result
        assert set(result.inactive) == {r, c}
    QTest.mouseClick(port, LEFT, pos=QPoint(80, 125))
    assert not v.selected()


def test_ambiguous_pin_and_navigation(window: MainWindow) -> None:
    s = window.session
    v = window.crossover.canvas.view
    port = v.viewport()
    s.place_symbol(Tool.R, (9, 3))
    s.place_symbol(Tool.L, (13, 3))
    QTest.mouseClick(port, LEFT, pos=QPoint(165, 45))
    assert not v.start and "Overlapping" in window.statusBar().currentMessage()
    QTest.mouseClick(port, RIGHT, pos=QPoint(135, 45))
    assert v.menu.actions()[2].text() == "Rotate"
    v.menu.close()
    p = s.project
    QTest.mouseClick(port, LEFT, pos=QPoint(45, 45))
    QTest.keyPress(v, KEY.Key_Space)
    QTest.mousePress(port, LEFT, pos=QPoint(120, 90))
    QTest.mouseMove(port, QPoint(85, 65))
    QTest.mouseRelease(port, LEFT, pos=QPoint(85, 65))
    QTest.keyRelease(v, KEY.Key_Space)
    assert v.start and not v.via and s.project is p
    QTest.keyClick(v, KEY.Key_R)
    assert v.start is None and v.tool == Tool.R and s.project is p


@pytest.mark.parametrize("ways", [2, 3])
@pytest.mark.parametrize("theme", [LIGHT, DARK])
def test_render_network(qtbot: QtBot, ways: int, theme: Theme) -> None:
    s, _ = routed_network(ways)
    w = MainWindow(s)
    qtbot.addWidget(w, before_close_func=lambda _: s.new_project())
    w.apply_theme(theme)
    w.resize(w.minimumSize())
    w.show()
    w.workspace.click()
    QApplication.processEvents()
    v = w.crossover.canvas.view
    v.zoom(QPoint(0, 0), 0.4)
    v.centerOn(scene_point((14, 16)))
    assert not v.viewport().grab().isNull()
    assert len(v.canvas.targets) == 2 * len(
        s.project.active_version.circuit.components
    ) + ways + 1 + (ways - 1)


def test_crossing_and_wire_delete(window: MainWindow) -> None:
    s = window.session
    v = window.crossover.canvas.view
    port = v.viewport()
    a = pin(drawing(s).parts[0].owner)
    b = pin(s.place_symbol(Tool.C, (17, 3)))
    top = pin(s.place_symbol(Tool.R, (9, 0), 90), True)
    bottom = pin(s.place_symbol(Tool.L, (9, 10), 90))
    s.connect_wire(a, b)
    s.connect_wire(top, bottom)
    p = s.project
    QTest.mouseClick(port, LEFT, pos=QPoint(135, 45))
    assert not v.start and not v.wire_id and not drawing(s).junctions
    assert "crossing" in window.statusBar().currentMessage()
    assert not port.grab().isNull() and s.project is p
    QTest.mouseClick(port, LEFT, pos=QPoint(135, 90))
    QTest.keyClick(v, KEY.Key_Delete)
    assert node(s, a) == node(s, b) is not None
    assert node(s, top) is node(s, bottom) is None


def test_ground_label_and_modifier_switch(window: MainWindow) -> None:
    window.crossover.canvas.tools.modes[False].click()
    s = window.session
    v = window.crossover.canvas.view
    port = v.viewport()
    source = drawing(s).parts[0].owner
    ground = drawing(s).grounds[0].owner
    s.transform_symbol(ground, (3, 9))
    s.connect_wire(pin(source, True), Target(ground, "ground"))
    label = v.canvas.symbols[source].voltage.sceneBoundingRect()
    assert label.top() > v.canvas.symbols[ground].sceneBoundingRect().bottom()
    p = s.project
    QTest.mousePress(port, LEFT, pos=QPoint(45, 75))
    QTest.mouseMove(port, QPoint(115, 75))
    assert v.dragging and not v.detaching
    QTest.keyPress(v, KEY.Key_Alt)
    assert v.detaching and not port.grab().isNull()
    QTest.keyRelease(v, KEY.Key_Alt)
    assert not v.detaching and s.project is p
    QTest.keyClick(v, KEY.Key_Escape)
    QTest.mouseRelease(port, LEFT, pos=QPoint(115, 75))
    assert s.project is p


def test_zoomed_drop_on_clear_span(qtbot: QtBot) -> None:
    from loudspeakerstudio.dev_schematic import example

    s = ProjectSession(example())
    w = MainWindow(s)
    qtbot.addWidget(w, before_close_func=lambda _: s.new_project())
    w.show()
    w.workspace.click()
    QApplication.processEvents()
    v = w.crossover.canvas.view
    button = v.canvas.tools.buttons[Tool.R]
    point = scene_point((-12, -6))
    v.zoom(v.mapFromScene(point), 0.75)
    v.centerOn(point)
    target = v.mapFromScene(point) + QPoint(2, 1)
    local = button.mapFromGlobal(v.viewport().mapToGlobal(target))
    old = drawing(s)
    QTest.mousePress(button, LEFT)
    QTest.mouseMove(button, local)
    assert v.slot() and drawing(s) is old
    QTest.mouseRelease(button, LEFT, pos=local)
    new = drawing(s)
    assert new.parts[-1].position == (-12, -6)
    assert len(new.routes) == len(old.routes) + 1
    assert [j.owner for j in new.junctions] == [j.owner for j in old.junctions]
    r = new.parts[-1].owner
    assert node(s, pin(r)) != node(s, pin(r, True))
    assert node(s, pin(r)) == node(s, old.routes[0].start)
    assert node(s, pin(r, True)) == node(s, old.routes[0].end)
