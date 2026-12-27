"""Exercise actual mouse sequences, selection boundaries and transient modes."""

from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import QPoint, QSize, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QGraphicsEllipseItem
from test_schematic_contacts import endpoint, paths
from test_wiring import drawing, node, pin
from test_wiring_ui import ALT, KEY, LEFT, RIGHT, SHIFT, hover
from test_wiring_ui import window as window

from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.models.schematic import Target
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.schematic import scene_point
from loudspeakerstudio.ui.schematic_preview import Preview


def grid(x: int, y: int) -> QPoint:
    return QPoint(15 * x, 15 * y)


def dots(window: MainWindow) -> tuple[int, int]:
    v = window.crossover.canvas.view
    markers = [i for i in v.scene().items() if isinstance(i, QGraphicsEllipseItem)]
    return (
        sum(i.pen().color() == QColor(v.theme.open_pin) for i in markers),
        sum(i.rect().width() > 5 for i in markers),
    )


@pytest.mark.parametrize("mode", ["button", "key", "drop", "move"])
@pytest.mark.parametrize("tool", [Tool.C, Tool.G])
@pytest.mark.parametrize("offset", [0, 6])
def test_direct_preview(window: MainWindow, mode: str, tool: Tool, offset: int) -> None:
    s = window.session
    v = window.crossover.canvas.view
    port = v.viewport()
    a = pin(drawing(s).parts[0].owner)
    b = pin(s.place_symbol(Tool.D, (19, 5)))
    s.connect_wire(a, b)
    # Default horizontal C touches the vertical lead. Ground taps the horizontal.
    if tool is Tool.C:
        s.connect_wire((8, 3), (8, 10), open_end=True)
    target = grid(10, 7) if tool is Tool.C else grid(11, 3)
    target += QPoint(offset, -offset)
    start = grid(15, 9)
    button = v.canvas.tools.buttons[tool]
    local = button.mapFromGlobal(port.mapToGlobal(target))
    if mode == "move":
        v.canvas.tools.modes[False].click()
        s.place_symbol(tool, (15, 9))
    before = s.project
    for cancel in (True, False):
        if mode == "drop":
            QTest.mousePress(button, LEFT)
            QTest.mouseMove(button, local)
        elif mode == "move":
            QTest.mousePress(
                port, LEFT, pos=start + (QPoint(0, 10) if tool is Tool.G else QPoint())
            )
            QTest.mouseMove(
                port, target + (QPoint(0, 10) if tool is Tool.G else QPoint())
            )
        else:
            if mode == "button":
                QTest.mouseClick(button, LEFT)
            else:
                QTest.keyClick(v, Qt.Key(ord(tool.name)))
            hover(port, target)
        assert v.slot() is None and len(v.hits()) == 1
        assert v.hits()[0].point == ((8, 7) if tool is Tool.C else (11, 3))
        assert not port.grab().isNull() and s.project is before
        if cancel:
            QTest.keyClick(v, KEY.Key_Escape)
        if mode == "drop":
            QTest.mouseRelease(button, LEFT, pos=local)
        elif mode == "move":
            QTest.mouseRelease(
                port, LEFT, pos=target + (QPoint(0, 10) if tool is Tool.G else QPoint())
            )
        elif not cancel:
            QTest.mouseClick(port, LEFT, pos=target)
        if cancel:
            assert s.project is before and not v.start and not v.tool
    assert node(s, a) == node(s, b) is not None
    if tool is Tool.C:
        c = drawing(s).parts[-1].owner
        assert node(s, pin(c)) == node(s, a) and node(s, pin(c, True)) is None
        assert dots(window) == (3, 2)
    else:
        assert node(s, a) == s.project.active_version.circuit.ground_node_id
        assert dots(window) == (1, 1)


@pytest.mark.parametrize("theme", [LIGHT, DARK])
def test_double_click_sequence(
    window: MainWindow, theme: Theme, tmp_path: Path
) -> None:
    window.apply_theme(theme)
    s = window.session
    v = window.crossover.canvas.view
    port = v.viewport()
    a = pin(drawing(s).parts[0].owner)

    def click(x: int, y: int) -> None:
        QTest.mouseClick(port, LEFT, pos=v.mapFromScene(scene_point((x, y))))

    def double(x: int, y: int) -> None:
        click(x, y)
        QTest.mouseDClick(port, LEFT, pos=v.mapFromScene(scene_point((x, y))))

    before = s.project
    click(3, 3)
    click(8, 3)
    assert v.via == ((8, 3),) and s.project is before
    double(8, 7)
    assert not v.start and not v.via
    assert paths(s) == [((3, 3), (8, 3), (8, 7))] and dots(window) == (1, 0)
    s.save(tmp_path / "free.lss")
    s.open_project(tmp_path / "free.lss")
    assert dots(window) == (1, 0)
    click(8, 7)
    assert v.start == endpoint(s, (8, 7))
    double(14, 7)
    assert paths(s) == [((3, 3), (8, 3), (8, 7), (14, 7))]
    assert dots(window) == (1, 0)
    b = pin(s.place_symbol(Tool.R, (20, 7)))
    click(18, 7)
    double(16, 7)
    assert dots(window) == (3, 0)
    click(16, 7)
    double(14, 7)
    assert not v.start and node(s, a) == node(s, b) is not None
    assert not drawing(s).junctions and dots(window) == (1, 0)
    click(6, 3)
    assert v.wire_id and not v.start
    before = s.project
    for cancel in (True, False):
        double(6, 3)
        assert v.start == (6, 3) and not v.wires
        hover(port, v.mapFromScene(scene_point((6, 9))))
        assert not port.grab().isNull() and s.project is before
        if cancel:
            QTest.keyClick(v, KEY.Key_Escape)
            assert not v.start and s.project is before
        else:
            double(6, 9)
    assert dots(window) == (2, 1)
    click(6, 6)
    assert v.wire_id
    QTest.keyClick(v, KEY.Key_Delete)
    assert dots(window) == (1, 0) and not drawing(s).junctions
    assert node(s, a) == node(s, b) is not None
    assert len(paths(s)) == 1 and len(paths(s)[0]) == 4


def test_crossing_and_double_destination(window: MainWindow) -> None:
    s = window.session
    v = window.crossover.canvas.view
    port = v.viewport()
    a = pin(drawing(s).parts[0].owner)
    s.connect_wire(a, (17, 3), open_end=True)
    b = pin(s.place_symbol(Tool.C, (10, 10), 90))
    s.connect_wire(b, (10, 1), open_end=True)
    before = s.project
    QTest.mouseDClick(port, LEFT, pos=grid(10, 3))
    assert not v.start and dots(window) == (3, 0) and s.project is before
    s.delete_wire(drawing(s).routes[-1].route_id)
    QTest.mouseClick(port, LEFT, pos=grid(10, 8))
    QTest.mouseClick(port, LEFT, pos=grid(10, 3))
    QTest.mouseDClick(port, LEFT, pos=grid(10, 3))
    assert not v.start and node(s, b) == node(s, a)
    assert dots(window) == (2, 1)
    QTest.mouseClick(port, LEFT, pos=grid(10, 3))
    assert v.start == endpoint(s, (10, 3))
    QTest.mouseDClick(port, LEFT, pos=grid(10, 1))
    assert dots(window) == (3, 1)
    assert not port.grab().isNull()


@pytest.mark.parametrize("theme", [LIGHT, DARK])
@pytest.mark.parametrize("scale", [0.5, 1.0, 2.0])
def test_enclose_wires(window: MainWindow, scale: float, theme: Theme) -> None:
    window.apply_theme(theme)
    s = window.session
    v = window.crossover.canvas.view
    port = v.viewport()
    a = pin(drawing(s).parts[0].owner)
    r = s.place_symbol(Tool.R, (10, 3))
    s.connect_wire(a, pin(r))
    s.connect_wire(pin(r, True), (15, 6), open_end=True)
    first, second = drawing(s).routes
    original = s.project
    v.zoom(grid(9, 4), scale)
    v.centerOn(scene_point((9, 4)))

    def rect(x: int, y: int, u: int, w: int, add: bool = False) -> None:
        start = v.mapFromScene(scene_point((x, y)))
        end = v.mapFromScene(scene_point((u, w)))
        mods = SHIFT if add else Qt.KeyboardModifier.NoModifier
        QTest.mousePress(port, LEFT, mods, start)
        QTest.mouseMove(port, end)
        assert v.marquee is not None and not port.grab().isNull()
        QTest.mouseRelease(port, LEFT, mods, end)

    rect(2, 2, 9, 4)
    assert not v.selected() and v.wires == {first.route_id}
    rect(7, 2, 14, 5, True)
    assert v.selected() == {r} and v.wires == {first.route_id}
    assert window.crossover.properties.text() == "1 symbol · 1 wire"
    rect(11, 2, 16, 7, True)
    assert v.wires == {first.route_id, second.route_id} and s.project is original
    assert window.crossover.properties.text() == "1 symbol · 2 wires"
    QTest.keyClick(v, KEY.Key_Backspace)
    assert not v.wires and not v.selected() and not drawing(s).routes
    assert node(s, a) is None and dots(window) == (1, 0)


@pytest.mark.parametrize("method", ["delete", "backspace", "menu"])
def test_bulk_removal(window: MainWindow, method: str) -> None:
    s = window.session
    v = window.crossover.canvas.view
    port = v.viewport()
    a = pin(drawing(s).parts[0].owner)
    g = drawing(s).grounds[0].owner
    r = s.place_symbol(Tool.R, (10, 3))
    c = s.place_symbol(Tool.C, (17, 3))
    s.connect_wire(a, pin(r))
    s.connect_wire(pin(r, True), pin(c))
    QTest.mousePress(port, LEFT, pos=grid(1, 1))
    QTest.mouseMove(port, grid(21, 11))
    QTest.mouseRelease(port, LEFT, pos=grid(21, 11))
    assert v.selected() == {a.owner, r, c, g} and len(v.wires) == 2
    if method == "menu":
        QTest.mouseClick(port, RIGHT, pos=grid(10, 3))
        fit, nav, action, divider, graphic, bill = v.menu.actions()
        assert divider.isSeparator() and [graphic.text(), bill.text()] == [
            "Export Graphics…",
            "Export Bill of Materials…",
        ]
        assert fit.text() == "Zoom to Fit" and nav.isSeparator()
        assert action.text() == "Delete"
        v.menu.close()
        action.trigger()
    else:
        QTest.keyClick(v, KEY.Key_Delete if method == "delete" else KEY.Key_Backspace)
    assert set(v.canvas.symbols) == {a.owner, g}
    assert not drawing(s).routes and node(s, a) is None
    assert node(s, pin(a.owner, True)) == node(s, Target(g, "ground")) is not None


@pytest.mark.parametrize("mixed", [False, True])
def test_mode_override_and_wire_selection(window: MainWindow, mixed: bool) -> None:
    s = window.session
    v = window.crossover.canvas.view
    port = v.viewport()
    a = pin(drawing(s).parts[0].owner)
    b = pin(s.place_symbol(Tool.R, (15, 3)))
    s.connect_wire(a, b)
    original = s.project
    result = s.simulation.current
    QTest.mouseClick(v.canvas.tools.modes[True], LEFT)
    QTest.mouseClick(port, LEFT, pos=grid(8, 3))
    if mixed:
        QTest.mouseClick(port, LEFT, SHIFT, grid(15, 3))
    assert (
        v.disconnect_mode and s.project is original and s.simulation.current is result
    )
    for y, mods in ((3, ALT), (5, Qt.KeyboardModifier.NoModifier)):
        QTest.mousePress(port, LEFT, mods, grid(8, y))
        QTest.mouseMove(port, grid(8, y + 2))
        assert v.dragging and v.detaching == (y == 5) and not port.grab().isNull()
        QTest.mouseRelease(port, LEFT, mods, grid(8, y + 2))
        assert v.disconnect_mode and v.canvas.tools.modes[True].isChecked()
        if y == 3:
            assert s.project.active_version.circuit is original.active_version.circuit
    assert node(s, a) is None and (node(s, b) is not None) == mixed
    assert len(drawing(s).junctions) == 2 - int(mixed)
    QTest.mouseClick(v.canvas.tools.modes[False], LEFT)
    assert not v.disconnect_mode


def markers_at(window: MainWindow, x: int, y: int) -> list[QGraphicsEllipseItem]:
    return [
        item
        for item in window.crossover.canvas.view.scene().items()
        if isinstance(item, QGraphicsEllipseItem) and item.pos() == scene_point((x, y))
    ]


def assert_ring(window: MainWindow, x: int, y: int) -> None:
    (marker,) = markers_at(window, x, y)
    theme = window.crossover.canvas.view.theme
    assert marker.pen().color() == QColor(theme.open_pin)
    assert marker.brush().color() == QColor(theme.canvas)


@pytest.mark.parametrize("theme", [DARK, LIGHT])
def test_snapped_capacitor_and_ground(window: MainWindow, theme: Theme) -> None:
    window.apply_theme(theme)
    s = window.session
    v = window.crossover.canvas.view
    port = v.viewport()
    a = pin(drawing(s).parts[0].owner)
    driver = s.place_symbol(Tool.D, (17, 5))
    s.connect_wire(a, pin(driver))
    s.connect_wire(pin(driver, True), (5, 11), ((17, 11),), open_end=True)
    reference = s.project.active_version.circuit.ground_node_id
    before = s.project
    pos = grid(10, 5) + QPoint(-6, 7)
    QTest.keyClick(v, KEY.Key_C)
    QTest.mouseClick(port, RIGHT, pos=pos)
    hover(port, pos)
    (hit,) = v.hits()
    assert v.slot() is None and hit.point == hit.destination == (10, 3)
    assert s.project is before and not port.grab().isNull()
    QTest.mouseClick(port, LEFT, pos=pos)
    cap = drawing(s).parts[-1]
    assert cap.rotation == 90 and cap.anchor(True) == hit.point
    assert node(s, a) == node(s, pin(driver)) == node(s, pin(cap.owner)) is not None
    assert node(s, pin(cap.owner, True)) is None
    assert_ring(window, 10, 7)
    QTest.mouseClick(v.canvas.tools.buttons[Tool.G], LEFT)
    pos = grid(12, 11) + QPoint(7, -6)
    hover(port, pos)
    (hit,) = v.hits()
    assert hit.point == hit.destination == (12, 11)
    assert not port.grab().isNull()
    QTest.mouseClick(port, LEFT, pos=pos)
    g = drawing(s).grounds[-1]
    assert g.position == hit.point
    assert node(s, pin(driver, True)) == reference != node(s, a)
    for x, y in ((10, 3), (12, 11)):
        (marker,) = markers_at(window, x, y)
        assert marker.pen().color() == QColor(theme.text) and marker.rect().width() > 5
    s.move_symbols({g.owner}, (-2, 2), disconnect=True)
    assert_ring(window, 10, 13)
    assert not markers_at(window, 12, 11)
    assert node(s, Target(g.owner, "ground")) == reference
    assert node(s, pin(driver, True)) != reference
    assert not markers_at(window, 3, 7)


@pytest.mark.parametrize("theme", [DARK, LIGHT])
def test_independent_ground_rings(
    window: MainWindow, theme: Theme, tmp_path: Path
) -> None:
    window.apply_theme(theme)
    s = window.session
    source = drawing(s).parts[0].owner
    default = drawing(s).grounds[0].owner
    assert not markers_at(window, 3, 7)
    reference = node(s, pin(source, True))
    assert reference == node(s, Target(default, "ground")) is not None
    circuit = s.project.active_version.circuit
    first = s.place_symbol(Tool.G, (8, 9))
    second = s.place_symbol(Tool.G, (15, 9))
    assert s.project.active_version.circuit is circuit
    assert_ring(window, 8, 9)
    assert_ring(window, 15, 9)
    terminal = Target(first, "ground")
    other = Target(second, "ground")
    assert node(s, terminal) == node(s, other) == reference
    part = s.place_symbol(Tool.C, (8, 3), 90)
    s.connect_wire(pin(part, True), terminal)
    (dot,) = markers_at(window, 8, 9)
    assert dot.brush().color() == QColor(theme.text) and dot.rect().width() < 4
    assert_ring(window, 15, 9)
    assert node(s, pin(part, True)) == reference
    path = tmp_path / "grounds.lss"
    s.save(path)
    s.open_project(path)
    assert not markers_at(window, 3, 7)
    assert_ring(window, 15, 9)
    s.delete_wire(drawing(s).routes[0].route_id)
    assert_ring(window, 8, 9)
    assert node(s, pin(part, True)) is None
    assert (
        node(s, terminal) == node(s, other) == node(s, pin(source, True)) == reference
    )
    s.move_symbols({default}, (2, 3))
    assert_ring(window, 5, 10)
    assert node(s, pin(source, True)) == node(s, Target(default, "ground")) == reference


@pytest.mark.parametrize("target", ["pin", "free", "junction"])
def test_offset_at_contact(window: MainWindow, target: str) -> None:
    s = window.session
    v = window.crossover.canvas.view
    port = v.viewport()
    a = pin(drawing(s).parts[0].owner)
    if target == "pin":
        dest = pin(s.place_symbol(Tool.R, (12, 3)))
    else:
        s.connect_wire(a, (10 if target == "free" else 16, 3), open_end=True)
        if target == "junction":
            s.connect_wire((10, 3), (10, 1), open_end=True)
        dest = endpoint(s, (10, 3))
    v.zoom(grid(10, 4), 2.5)
    v.centerOn(scene_point((10, 5)))
    pos = v.mapFromScene(scene_point((10, 5))) + QPoint(15, 14)
    QTest.keyClick(v, KEY.Key_C)
    QTest.mouseClick(port, RIGHT, pos=pos)
    hover(port, pos)
    (hit,) = v.hits()
    assert hit.destination == dest and hit.point == (10, 3)
    old = drawing(s).routes
    QTest.mouseClick(port, LEFT, pos=pos)
    cap = drawing(s).parts[-1]
    assert cap.anchor(True) == hit.point
    assert node(s, pin(cap.owner)) == node(s, dest) is not None
    assert drawing(s).routes == old
    (dot,) = markers_at(window, 10, 3)
    assert dot.brush().color() == QColor(v.theme.text)
    QTest.keyClick(v, KEY.Key_G)
    pos = v.mapFromScene(scene_point((10, 7))) + QPoint(-13, 10)
    hover(port, pos)
    (hit,) = v.hits()
    assert hit.destination == pin(cap.owner, True)
    QTest.mouseClick(port, LEFT, pos=pos)
    (dot,) = markers_at(window, 10, 7)
    assert dot.brush().color() == QColor(v.theme.text)
    assert (
        node(s, pin(cap.owner, True)) == s.project.active_version.circuit.ground_node_id
    )
    assert drawing(s).routes == old


@pytest.mark.parametrize("crossing", [False, True])
def test_no_connection_from_body_or_crossing(
    window: MainWindow, crossing: bool
) -> None:
    s = window.session
    v = window.crossover.canvas.view
    port = v.viewport()
    a = pin(drawing(s).parts[0].owner)
    s.connect_wire(a, (17, 3), open_end=True)
    if crossing:
        b = pin(s.place_symbol(Tool.R, (10, 10), 90))
        s.connect_wire(b, (10, 1), open_end=True)
        assert node(s, a) != node(s, b)
        # One lead would land exactly on the crossing.
        pos = grid(8, 3) + QPoint(6, 6)
    else:
        # The body overlaps a standalone symbol. Neither lead touches a pin.
        s.place_symbol(Tool.R, (10, 7), 90)
        pos = grid(10, 7) + QPoint(-7, 6)
    old = drawing(s)
    QTest.keyClick(v, KEY.Key_C)
    hover(port, pos)
    assert not v.hits() and not v.slot()
    QTest.mouseClick(port, LEFT, pos=pos)
    part = drawing(s).parts[-1]
    assert node(s, pin(part.owner)) is node(s, pin(part.owner, True)) is None
    assert drawing(s).routes == old.routes and drawing(s).junctions == old.junctions


@pytest.mark.parametrize("theme", [LIGHT, DARK])
@pytest.mark.parametrize("option", [False, True])
def test_return_to_open_ends(
    window: MainWindow, theme: Theme, option: bool, tmp_path: Path
) -> None:
    window.apply_theme(theme)
    s = window.session
    v = window.crossover.canvas.view
    port = v.viewport()
    a = pin(drawing(s).parts[0].owner)
    b = pin(s.place_symbol(Tool.D, (17, 5)))
    s.connect_wire(a, b)
    uid = s.place_symbol(Tool.R, (10, 3), series=True)
    original = s.project.active_version.circuit
    geometry = paths(s)
    mods = ALT if option else Qt.KeyboardModifier.NoModifier
    QTest.mouseClick(v.canvas.tools.modes[not option], LEFT)
    QTest.mousePress(port, LEFT, mods, grid(10, 3))
    QTest.mouseMove(port, grid(10, 9))
    QTest.mouseRelease(port, LEFT, mods, grid(10, 9))
    assert node(s, pin(uid)) is node(s, pin(uid, True)) is None
    assert paths(s) == geometry
    for x in (8, 12):
        assert_ring(window, x, 3)
        assert_ring(window, x, 9)
    s.save(tmp_path / "detached.lss")
    detached = s.project
    result = s.simulation.current
    # Grab off centre and release near the edge of the snapped cell.
    start = grid(10, 9) + QPoint(-4, 1)
    end = grid(10, 3) + QPoint(2, 7)
    for cancel in (True, False):
        QTest.mousePress(port, LEFT, mods, start)
        QTest.mouseMove(port, end)
        assert v.detaching and v._grid() == (10, 3)
        with patch.object(
            Preview, "ring", autospec=True, side_effect=Preview.ring
        ) as ring:
            assert not port.grab().isNull()
            assert {(8, 3), (12, 3)} <= {call.args[1] for call in ring.call_args_list}
        assert (
            s.project is detached and not s.modified and s.simulation.current is result
        )
        if cancel:
            QTest.keyClick(v, KEY.Key_Escape)
        QTest.mouseRelease(port, LEFT, mods, end)
        if cancel:
            assert s.project is detached and not s.modified
    assert s.modified and paths(s) == geometry
    assert s.project.active_version.circuit == original
    assert node(s, pin(uid)) == node(s, a) != node(s, b) == node(s, pin(uid, True))
    assert dots(window) == (1, 0)
    assert v.canvas.tools.modes[not option].isChecked()


def test_cancel_relocation_from_connected_pins(window: MainWindow) -> None:
    s = window.session
    v = window.crossover.canvas.view
    port = v.viewport()
    a = pin(drawing(s).parts[0].owner)
    b = pin(s.place_symbol(Tool.D, (17, 5)))
    s.connect_wire(a, b)
    uid = s.place_symbol(Tool.C, (10, 3), series=True)
    left = pin(s.place_symbol(Tool.L, (6, 10)), True)
    right = pin(s.place_symbol(Tool.R, (14, 10)))
    before = s.project
    result = s.simulation.current
    QTest.mouseClick(v.canvas.tools.modes[True], LEFT)
    end = grid(10, 10) + QPoint(-6, 7)
    for cancel in (True, False):
        QTest.mousePress(port, LEFT, pos=grid(10, 3))
        QTest.mouseMove(port, end)
        with patch.object(
            Preview, "ring", autospec=True, side_effect=Preview.ring
        ) as ring:
            assert not port.grab().isNull()
            assert {(8, 3), (12, 3), (8, 10), (12, 10)} <= {
                call.args[1] for call in ring.call_args_list
            }
        assert s.project is before and s.simulation.current is result
        if cancel:
            QTest.keyClick(v, KEY.Key_Escape)
        QTest.mouseRelease(port, LEFT, pos=end)
        if cancel:
            assert s.project is before and not drawing(s).junctions
            assert (
                node(s, pin(uid)) == node(s, a) != node(s, b) == node(s, pin(uid, True))
            )
    assert (
        node(s, pin(uid)) == node(s, left) != node(s, right) == node(s, pin(uid, True))
    )
    assert None not in {node(s, left), node(s, right)}
    assert_ring(window, 8, 3)
    assert_ring(window, 12, 3)


@pytest.mark.parametrize("theme", [LIGHT, DARK])
def test_right_aligned_movement_switch(window: MainWindow, theme: Theme) -> None:
    window.apply_theme(theme)
    canvas = window.crossover.canvas
    bar = canvas.tools
    layout = bar.layout()
    assert layout is not None
    keep, cut = bar.modes.values()
    before = window.session.project
    result = window.session.simulation.current
    gaps = []
    for extra in (0, 600):
        window.resize(window.minimumWidth() + extra, window.minimumHeight())
        QApplication.processEvents()
        assert bar.height() == 31
        assert list(bar.buttons) == [Tool.R, Tool.L, Tool.C, Tool.G, Tool.D]
        assert bar.buttons[Tool.R].x() == layout.contentsMargins().left()
        gap = keep.x() - bar.buttons[Tool.D].geometry().right() - 1
        gaps.append(gap)
        assert gap >= 6 and 0 <= cut.x() - keep.geometry().right() - 1 <= 3
        assert (
            bar.rect().right() - cut.geometry().right()
            == layout.contentsMargins().right()
        )
        for button in (keep, cut):
            assert button.iconSize() == QSize(16, 16)
            assert button.width() >= 28 and button.height() >= 28
            assert button.isVisible() and bar.rect().contains(button.geometry())
            assert "Alt/Option" in button.toolTip()
        assert cut.isChecked() and not keep.isChecked()
        for button in (keep, keep, cut):
            QTest.mouseClick(button, LEFT)
            assert button.isChecked() and keep.isChecked() != cut.isChecked()
            assert canvas.view.disconnect_mode == cut.isChecked()
        assert not bar.grab().isNull()
    assert gaps[1] > gaps[0]
    assert window.session.project is before and not window.session.modified
    assert window.session.simulation.current is result
