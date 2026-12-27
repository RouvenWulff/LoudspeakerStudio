"""Offscreen interaction through the actual workspace, including keyboard focus."""

from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit, QToolButton
from pytestqt.qtbot import QtBot
from test_wiring import routing_session

from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.main_window import MainWindow

LEFT = Qt.MouseButton.LeftButton
RIGHT = Qt.MouseButton.RightButton
KEY = Qt.Key


@pytest.fixture
def window(qtbot: QtBot) -> MainWindow:
    session = routing_session()
    session.add_driver()
    w = MainWindow(ProjectSession(session.project))
    qtbot.addWidget(w, before_close_func=lambda _: w.session.new_project())
    w.resize(w.minimumSize())
    w.show()
    w.workspace.click()
    QApplication.processEvents()
    return w


@pytest.mark.parametrize("theme", [LIGHT, DARK])
def test_toolbar(window: MainWindow, theme: Theme) -> None:
    window.apply_theme(theme)
    canvas = window.crossover.canvas
    buttons = canvas.tools.buttons
    view = canvas.view
    assert len(canvas.tools.findChildren(QToolButton)) == 12
    assert (
        canvas.tools.guides.isChecked()
        and canvas.tools.guides.toolTip() == "Smart-Guides"
    )
    assert canvas.tools.rect().contains(canvas.tools.guides.geometry())
    assert [b.accessibleName() for b in canvas.tools.modes.values()] == [
        "Keep connections",
        "Disconnect on move",
    ]
    for detach, b in canvas.tools.modes.items():
        assert b.isChecked() == detach
        assert b.isVisible() and not b.icon().isNull()
        assert canvas.tools.rect().contains(b.geometry())
        assert b.accessibleName() in b.toolTip()
    assert [b.accessibleName() for b in buttons.values()] == [
        "Resistor",
        "Inductor",
        "Capacitor",
        "Ground",
        "Driver",
    ]
    assert view.transform().m11() == 0.9
    for i, (tool, button) in enumerate(buttons.items()):
        assert button.isVisible() and not button.icon().isNull()
        assert canvas.tools.rect().contains(button.geometry())
        assert button.toolTip() == f"{button.accessibleName()} ({tool.name})"
        QTest.mouseClick(button, LEFT)
        assert view.tool == tool and button.isChecked()
        pos = QPoint(115 + 60 * i, 105)
        QTest.mouseMove(view.viewport(), pos)
        assert not canvas.grab().isNull()
        QTest.mouseClick(view.viewport(), LEFT, pos=pos)
        assert view.tool is None and not button.isChecked()
        assert len(canvas.symbols) == 3 + i


@pytest.mark.parametrize("tool", list(Tool))
def test_shortcuts(window: MainWindow, tool: Tool) -> None:
    canvas = window.crossover.canvas
    view = canvas.view
    port = view.viewport()
    QTest.keyClick(view, KEY.Key_V)
    assert view.tool is None
    QTest.keyClick(view, KEY(ord(tool.name)))
    assert view.tool == tool
    pos = view.mapFromScene(157, 122)
    QTest.mouseClick(port, RIGHT, pos=pos)
    first, second = (90, 180) if tool is Tool.D else (0, 90)
    assert view.angle == second and not window.session.modified
    QTest.mouseClick(port, RIGHT, pos=pos)
    assert view.angle == first
    QTest.mouseClick(port, RIGHT, pos=pos)
    assert view.angle == second
    QTest.mouseClick(port, LEFT, pos=pos)
    layout = window.session.project.active_version.layout
    assert layout and window.session.modified
    part = (layout.grounds if tool is Tool.G else layout.parts)[-1]
    assert part.position == (10, 8) and part.rotation == second
    assert canvas.symbols[part.owner].isSelected()
    assert window.crossover.properties.text().startswith(
        "Ground" if tool is Tool.G else tool.name + "1"
    )
    QTest.mouseClick(port, LEFT, pos=QPoint(210, 160))
    assert view.tool is None and len(canvas.symbols) == 3


def test_preview_isolation(window: MainWindow, tmp_path: Path) -> None:
    view = window.crossover.canvas.view
    s = window.session
    p, result = s.project, s.simulation.current
    QTest.keyClick(view, KEY.Key_R)
    QTest.mouseClick(view.viewport(), RIGHT, pos=QPoint(145, 130))
    QTest.keyClick(view, KEY.Key_C)
    assert view.tool is Tool.C and view.angle == 0
    file = tmp_path / "pending.lss"
    s.save(file)
    restored = ProjectSession()
    restored.open_project(file)
    assert restored.project == p
    QTest.keyClick(view, KEY.Key_Escape)
    assert view.tool is None and not s.modified
    assert s.project is p and s.simulation.current is result
    QTest.keyClick(view, KEY.Key_D)
    s.create_version()
    assert view.tool is None


def test_drag_rotate_delete(window: MainWindow) -> None:
    s = window.session
    canvas = window.crossover.canvas
    view = canvas.view
    port = view.viewport()
    owner = s.place_symbol(Tool.R, (11, 7))
    p = s.project
    result = s.simulation.current
    start = view.mapFromScene(176, 106)
    QTest.mousePress(port, LEFT, pos=start)
    QTest.mouseMove(port, start + QPoint(21, 8))
    QTest.mouseMove(port, view.mapFromScene(220, 140))
    assert view.dragging and s.project is p
    QTest.mouseRelease(port, LEFT, pos=view.mapFromScene(220, 140))
    layout = s.project.active_version.layout
    assert layout and layout.parts[-1].position == (14, 9)
    QTest.mouseClick(port, RIGHT, pos=view.mapFromScene(210, 135))
    fit, nav, rotate, split, *states, separator, delete, divider, graphic, bill = (
        view.menu.actions()
    )
    assert divider.isSeparator() and [graphic.text(), bill.text()] == [
        "Export Graphics…",
        "Export Bill of Materials…",
    ]
    assert split.isSeparator()
    assert [a.text() for a in states] == ["Active", "Bypassed", "Open Circuit"]
    assert all(a.isCheckable() and not a.menu() for a in states)
    assert [a.isChecked() for a in states] == [True, False, False]
    assert fit.text() == "Zoom to Fit" and nav.isSeparator()
    assert separator.isSeparator()
    assert delete.text() == "Delete"
    view.menu.close()
    rotate.trigger()
    layout = s.project.active_version.layout
    assert layout and layout.parts[-1].rotation == 90
    assert result is s.simulation.current
    QTest.keyClick(view, KEY.Key_Delete)
    assert owner not in canvas.symbols
    g = s.place_symbol(Tool.G, (10, 6))
    QTest.mouseClick(port, LEFT, pos=view.mapFromScene(150, 100))
    QTest.keyClick(view, KEY.Key_Backspace)
    assert g not in canvas.symbols


def test_protected_source(window: MainWindow) -> None:
    view = window.crossover.canvas.view
    port = view.viewport()
    QTest.mouseClick(port, LEFT, pos=view.mapFromScene(45, 75))
    for key in (KEY.Key_Delete, KEY.Key_Backspace):
        QTest.keyClick(view, key)
    assert not window.session.modified
    QTest.keyClick(view, KEY.Key_F10, Qt.KeyboardModifier.ShiftModifier)
    fit, nav, rotate, divider, graphic, bill = view.menu.actions()
    assert divider.isSeparator() and [graphic.text(), bill.text()] == [
        "Export Graphics…",
        "Export Bill of Materials…",
    ]
    assert fit.text() == "Zoom to Fit" and nav.isSeparator()
    assert "Rotate" in rotate.text()
    view.menu.close()
    rotate.trigger()
    layout = window.session.project.active_version.layout
    assert layout and layout.parts[0].rotation == 180
    assert layout.grounds[0].position == (1, 5)


def test_navigation_and_input(window: MainWindow) -> None:
    view = window.crossover.canvas.view
    port = view.viewport()
    QTest.keyClick(view, KEY.Key_L)
    QTest.keyPress(view, KEY.Key_Space)
    QTest.mousePress(port, LEFT, pos=view.mapFromScene(45, 75))
    QTest.mouseMove(port, QPoint(20, 40))
    QTest.mouseRelease(port, LEFT, pos=QPoint(20, 40))
    QTest.keyRelease(view, KEY.Key_Space)
    assert view.tool is Tool.L and not window.session.modified
    assert not view.scene().selectedItems()
    window.drivers_button.click()
    QApplication.processEvents()
    field = QLineEdit(window.drivers)
    field.show()
    field.setFocus()
    QTest.keyClicks(field, "rlcdgv")
    QTest.keyClick(field, KEY.Key_Backspace)
    assert field.text() == "rlcdg"
    assert view.tool is None and not window.session.modified


def test_drag_source_once_and_abort(window: MainWindow) -> None:
    view = window.crossover.canvas.view
    port = view.viewport()
    s = window.session
    first = s.project
    result = s.simulation.current
    calls = []

    def changed() -> None:
        calls.append(s.project)
        window._refresh()

    s.on_change = changed
    start = view.mapFromScene(45, 75)
    for abort in (True, False):
        QTest.mousePress(port, LEFT, pos=start)
        QTest.mouseMove(port, QPoint(68, 85))
        QTest.mouseMove(port, view.mapFromScene(105, 120))
        assert not calls and s.project is first
        if abort:
            QTest.keyClick(view, KEY.Key_Escape)
        QTest.mouseRelease(port, LEFT, pos=view.mapFromScene(105, 120))
        if abort:
            assert not calls and not s.modified
    layout = s.project.active_version.layout
    assert layout and layout.parts[0].position == (7, 8)
    assert layout.grounds[0].position == (7, 10)
    assert calls == [s.project] and s.simulation.current is result


def test_edge_placement_and_terminal(window: MainWindow) -> None:
    canvas = window.crossover.canvas
    view = canvas.view
    port = view.viewport()
    QTest.mouseClick(port, LEFT, pos=view.mapFromScene(45, 45))
    assert not view.scene().selectedItems()
    QTest.keyClick(view, KEY.Key_R)
    QTest.mouseClick(port, LEFT, pos=QPoint(2, 2))
    bounds = view.scene().itemsBoundingRect()
    assert view.sceneRect().contains(bounds)
    assert view.mapFromScene(0, 0) == QPoint(0, 0)
    QTest.mouseClick(port, RIGHT, pos=QPoint(10, 2))
    fit, nav, _, split, *states, separator, delete, divider, graphic, bill = (
        view.menu.actions()
    )
    assert divider.isSeparator() and [graphic.text(), bill.text()] == [
        "Export Graphics…",
        "Export Bill of Materials…",
    ]
    assert split.isSeparator()
    assert [a.text() for a in states] == ["Active", "Bypassed", "Open Circuit"]
    assert all(a.isCheckable() and not a.menu() for a in states)
    assert [a.isChecked() for a in states] == [True, False, False]
    assert fit.text() == "Zoom to Fit" and nav.isSeparator()
    assert separator.isSeparator()
    view.menu.close()
    delete.trigger()
    assert len(canvas.symbols) == 2


def test_right_facing_driver(window: MainWindow) -> None:
    canvas = window.crossover.canvas
    view = canvas.view
    button = canvas.tools.buttons[Tool.D]
    icon = button.icon().pixmap(button.iconSize()).toImage()
    pixels = [
        (x, y)
        for x in range(icon.width())
        for y in range(icon.height())
        if icon.pixelColor(x, y).alpha() > 64
    ]
    xs, ys = zip(*pixels, strict=True)
    # The toolbar omits long vertical leads and fills the available width.
    assert max(xs) - min(xs) >= icon.width() * 0.65
    assert max(ys) - min(ys) >= icon.height() * 0.75
    assert sum(x == max(xs) for x in xs) > sum(x == min(xs) for x in xs)
    QTest.mouseClick(button, LEFT)
    assert view.angle == 90
    pos = view.mapFromScene(180, 120)
    QTest.mouseMove(view.viewport(), pos)
    QTest.mouseClick(view.viewport(), LEFT, pos=pos)
    v = window.session.project.active_version
    assert v.layout
    driver = v.layout.parts[-1]
    assert driver.anchor(True) == (12, 6) and driver.anchor(False) == (12, 10)
    path = canvas.symbols[driver.owner].path()
    # The cone rim is a vertical line on the right of the voice coil.
    assert path.boundingRect().right() > 15 and path.boundingRect().left() > -10
    for expected in [180, 90, 180, 90]:
        QTest.mouseClick(view.viewport(), RIGHT, pos=pos)
        rotate = view.menu.actions()[2]
        view.menu.close()
        rotate.trigger()
        current = window.session.project.active_version
        assert current.layout and current.layout.parts[-1].rotation == expected
        assert current.circuit is v.circuit


@pytest.mark.parametrize("theme", [DARK, LIGHT])
@pytest.mark.parametrize("tool", [Tool.R, Tool.L, Tool.C])
def test_series_label(window: MainWindow, theme: Theme, tool: Tool) -> None:
    from dataclasses import replace

    from loudspeakerstudio.models import CircuitNode

    s = ProjectSession()
    uid = s.place_symbol(tool, (5, 4))
    v = s.project.active_version
    assert v.layout
    source, series = v.circuit.components
    node = CircuitNode()
    circuit = replace(
        v.circuit,
        nodes=(*v.circuit.nodes, node),
        components=(
            replace(source, positive_node_id=node.node_id),
            replace(series, positive_node_id=node.node_id),
        ),
    )
    p = s.project.update_version(replace(v, circuit=circuit))
    canvas = window.crossover.canvas
    window.apply_theme(theme)
    canvas.display(p)
    assert v.layout.parts[0].anchor(True) == v.layout.parts[1].anchor(True)
    item = canvas.symbols[source.component_id]
    label = item.voltage.sceneBoundingRect()
    ground = canvas.symbols[v.layout.grounds[0].owner].sceneBoundingRect()
    assert label.center().x() == pytest.approx(45)
    assert label.top() >= ground.bottom() + 5
    assert (
        canvas.view.viewport()
        .rect()
        .contains(canvas.view.mapFromScene(label).boundingRect())
    )
    for caption in canvas.symbols[uid].childItems():
        assert not caption.sceneBoundingRect().intersects(label)
        assert (
            canvas.view.viewport()
            .rect()
            .contains(
                canvas.view.mapFromScene(caption.sceneBoundingRect()).boundingRect()
            )
        )


def test_rotated_and_detached_ground(window: MainWindow) -> None:
    canvas = window.crossover.canvas
    s = window.session
    layout = s.project.active_version.layout
    assert layout
    source = layout.parts[0].owner
    ground = layout.grounds[0].owner
    for _ in range(2):
        s.transform_symbol(source)
        item = canvas.symbols[source]
        label = item.voltage.sceneBoundingRect()
        assert label.top() > item.sceneBoundingRect().bottom()
        assert label.top() > canvas.symbols[ground].sceneBoundingRect().bottom()
    s.transform_symbol(ground, (18, 15))
    detached = canvas.symbols[source].voltage.sceneBoundingRect()
    assert detached.top() < label.top() and detached.center().x() == label.center().x()
    s.transform_symbol(ground, (12, 10))
    assert canvas.symbols[source].voltage.sceneBoundingRect() == detached


def test_legacy_short_ground_return(window: MainWindow) -> None:
    from dataclasses import replace

    from loudspeakerstudio.models.schematic import Route, Target

    canvas = window.crossover.canvas
    s = window.session
    layout = s.project.active_version.layout
    assert layout
    source = layout.parts[0].owner
    ground = replace(layout.grounds[0], position=(3, 8))
    route = Route(Target(ground.owner, "ground"), Target(source, "negative"))
    s.set_layout(replace(layout, grounds=(ground,), routes=(route,)))
    label = canvas.symbols[source].voltage.sceneBoundingRect()
    assert label.top() > canvas.symbols[ground.owner].sceneBoundingRect().bottom()
    assert label.center().x() == pytest.approx(45)


@pytest.mark.parametrize("tool", list(Tool))
def test_toolbar_drop(window: MainWindow, tool: Tool, tmp_path: Path) -> None:
    canvas = window.crossover.canvas
    view = canvas.view
    button = canvas.tools.buttons[tool]
    s = window.session
    before = s.project
    result = s.simulation.current
    edits = []

    def changed() -> None:
        edits.append(s.project)
        window._refresh()

    s.on_change = changed
    clicks = []
    button.clicked.connect(lambda: clicks.append(True))
    target = view.mapFromScene(156, 124)
    local = button.mapFromGlobal(view.viewport().mapToGlobal(target))
    QTest.mousePress(button, LEFT)
    QTest.mouseMove(button, local)
    assert view.tool is tool and view.from_drag
    assert view.pointer == target and view._grid() == (10, 8)
    angle = 90 if tool is Tool.D else 0
    assert view.angle == angle and button.isChecked()
    assert s.project is before and not s.modified and not edits
    assert s.simulation.current is result
    QTest.mouseRelease(button, LEFT, pos=local)
    assert not clicks and edits == [s.project] and s.modified
    assert view.tool is None and not button.isChecked()
    assert len(canvas.symbols) == 3
    layout = s.project.active_version.layout
    assert layout
    placement = (layout.grounds if tool is Tool.G else layout.parts)[-1]
    assert placement.position == (10, 8) and placement.rotation == angle
    assert canvas.symbols[placement.owner].isSelected()
    if tool is not Tool.G:
        part = s.project.active_version.circuit.components[-1]
        assert isinstance(part, tool.value)
        assert part.positive_node_id is part.negative_node_id is None
    QTest.mouseClick(view.viewport(), LEFT, pos=QPoint(225, 155))
    assert len(edits) == 1
    path = tmp_path / "dropped.lss"
    s.save(path)
    restored = ProjectSession()
    restored.open_project(path)
    assert restored.project == s.project


def test_toolbar_threshold(window: MainWindow) -> None:
    canvas = window.crossover.canvas
    view = canvas.view
    button = canvas.tools.buttons[Tool.C]
    start = button.rect().center()
    threshold = QApplication.startDragDistance()
    QTest.mousePress(button, LEFT, pos=start)
    QTest.mouseMove(button, start + QPoint(threshold - 1, 0))
    assert not view.from_drag and view.tool is None
    QTest.mouseRelease(button, LEFT, pos=start)
    assert view.tool == Tool.C and not view.from_drag
    QTest.keyClick(view, KEY.Key_Escape)
    QTest.mousePress(button, LEFT, pos=start)
    QTest.mouseMove(button, start + QPoint(threshold, 0))
    assert view.from_drag
    QTest.mouseMove(button, start)
    QTest.mouseRelease(button, LEFT, pos=start)
    assert view.tool is None and not window.session.modified


@pytest.mark.parametrize("mode", ["outside", "escape", "invalid"])
def test_cancel_drop(window: MainWindow, mode: str) -> None:
    canvas = window.crossover.canvas
    view = canvas.view
    button = canvas.tools.buttons[Tool.D]
    s = window.session
    before = s.project
    result = s.simulation.current
    if mode == "invalid":
        view.horizontalScrollBar().setValue(1_500_000)
    pos = button.mapFromGlobal(view.viewport().mapToGlobal(QPoint(135, 104)))
    QTest.mousePress(button, LEFT)
    QTest.mouseMove(button, pos)
    assert view.tool == Tool.D
    if mode == "escape":
        QTest.keyClick(view, KEY.Key_Escape)
        QTest.mouseMove(button, pos + QPoint(10, 10))
        assert view.tool is None
    elif mode == "outside":
        pos = QPoint(100, 5)
    QTest.mouseRelease(button, LEFT, pos=pos)
    assert view.tool is None and not button.isChecked()
    assert not s.modified and s.project is before and result is s.simulation.current
    if mode == "invalid":
        assert "grid point" in window.statusBar().currentMessage()


@pytest.mark.parametrize("x", [-12, -10, -9])
def test_zoomed_drop_respects_clearance(qtbot: QtBot, x: int) -> None:
    from loudspeakerstudio.dev_schematic import example
    from loudspeakerstudio.ui.schematic import scene_point

    s = ProjectSession(example())
    w = MainWindow(s)
    qtbot.addWidget(w, before_close_func=lambda _: s.new_project())
    w.show()
    w.workspace.click()
    QApplication.processEvents()
    canvas = w.crossover.canvas
    view = canvas.view
    before = s.project.active_version
    assert before.layout
    button = canvas.tools.buttons[Tool.R]
    # The source wire runs from (-16, -6) to (-8, -6).
    pos = view.mapFromScene(scene_point((-12, -6)))
    view.zoom(pos, 0.75)
    view.centerOn(scene_point((-12, -6)))
    # Four pixels of offset still snap onto the wire. At -10 the right pin
    # lands on the junction. At -9 the junction would be inside the body.
    target = view.mapFromScene(scene_point((x, -6))) + QPoint(2, 4)
    local = button.mapFromGlobal(view.viewport().mapToGlobal(target))
    QTest.mousePress(button, LEFT)
    QTest.mouseMove(button, local)
    assert view._grid() == (x, -6)
    slot = view.slot()
    assert (slot is not None) == (x in (-12, -10))
    assert not view.hits() and s.project.active_version is before
    QTest.mouseRelease(button, LEFT, pos=local)
    after = s.project.active_version
    assert after.layout and after.layout.parts[-1].position == (x, -6)
    if slot:
        placed = after.layout.parts[-1]
        assert (placed.anchor(True), placed.anchor(False)) == (slot.first, slot.last)
        assert len(after.layout.routes) == len(before.layout.routes) + int(x == -12)
        part = after.circuit.components[-1]
        assert None not in (part.positive_node_id, part.negative_node_id)
        assert part.positive_node_id != part.negative_node_id
        if x == -10:
            assert after.layout.routes[1:] == before.layout.routes[1:]
            assert after.layout.junctions[0].node == part.negative_node_id
            assert after.layout.routes[0].end.owner == placed.owner
        return
    assert after.layout.routes == before.layout.routes
    assert after.layout.junctions == before.layout.junctions
    assert after.circuit.nodes == before.circuit.nodes
    part = after.circuit.components[-1]
    assert part.positive_node_id is part.negative_node_id is None
