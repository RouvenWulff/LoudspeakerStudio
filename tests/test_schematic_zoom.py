"""One schematic transform for toolbar, shortcuts, saved views and gestures."""

from math import inf, nextafter
from unittest.mock import patch

import pytest
from PySide6.QtCore import QPoint, QPointF, QRectF, Qt
from PySide6.QtGui import QNativeGestureEvent, QPointingDevice
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QGraphicsSimpleTextItem
from pytestqt.qtbot import QtBot
from test_component_properties import show, wheel
from test_wiring import drawing
from test_wiring_ui import KEY, LEFT, RIGHT, SHIFT, hover

from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.dev_schematic import example
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.schematic import SchematicCanvas, scene_point

CTRL = Qt.KeyboardModifier.ControlModifier


@pytest.fixture
def window(qtbot: QtBot) -> MainWindow:
    return show(qtbot, ProjectSession())


def anchored(canvas: SchematicCanvas, corner: QPointF) -> None:
    v = canvas.view
    delta = v.viewportTransform().map(corner)
    assert abs(delta.x()) <= 1 and abs(delta.y()) <= 1
    occupied = v.viewportTransform().mapRect(canvas.content_bounds())
    scale = v.transform().m11()
    assert 0.225 <= scale <= 0.9
    gap = min(
        0.95 * v.viewport().width() - occupied.right(),
        0.95 * v.viewport().height() - occupied.bottom(),
    )
    if scale > 0.225:
        assert gap >= -1
    if 0.225 < scale < 0.9:
        assert abs(gap) <= 1


@pytest.mark.parametrize("theme", [LIGHT, DARK])
def test_toolbar_geometry_and_limits(window: MainWindow, theme: Theme) -> None:
    window.apply_theme(theme)
    line = window.fontMetrics().height()
    assert window.minimumWidth() == max(820, 46 * line)
    assert window.minimumHeight() == max(600, 35 * line)
    window.splitter.setSizes([280, 1000])
    QApplication.processEvents()
    c = window.crossover.canvas
    v, bar = c.view, c.tools
    group = [bar.zoom_out, bar.percentage, bar.zoom_in, bar.fit]
    assert [b.toolTip() for b in group] == [
        "Zoom Out",
        "Reset Zoom to 100%",
        "Zoom In",
        "Zoom to Fit (F)",
    ]
    assert bar.width() == 280 and bar.height() == 31
    assert not bar.fit.icon().isNull()
    controls = [*bar.buttons.values(), *group, bar.guides, *bar.modes.values()]
    positions = [b.geometry() for b in controls]
    assert all(b.isVisible() and bar.rect().contains(b.geometry()) for b in controls)
    assert all(
        a.right() < b.left() for a, b in zip(positions, positions[1:], strict=False)
    )
    assert v.transform().m11() == v.transform().m22() == 0.90
    assert bar.percentage.text() == "100%"
    for button, limit, label in [
        (bar.zoom_out, 0.225, "25%"),
        (bar.zoom_in, 4.5, "500%"),
    ]:
        for _ in range(40):
            QTest.mouseClick(button, LEFT)
            assert bar.percentage.text() == f"{v.transform().m11() / 0.9:.0%}"
        assert not button.isEnabled() and v.transform().m11() == limit
        assert bar.percentage.text() == label
        assert [b.geometry() for b in controls] == positions
        assert not bar.grab().isNull()
        QTest.mouseClick(bar.percentage, LEFT)
        assert v.transform().m11() == 0.9 and bar.percentage.text() == "100%"
        assert bar.zoom_in.isEnabled() and bar.zoom_out.isEnabled()


def test_center_and_repeated_zoom(window: MainWindow) -> None:
    c = window.crossover.canvas
    v, bar = c.view, c.tools
    v._pan(QPoint(-420, -300))
    center = QRectF(v.viewport().rect()).center()
    anchor = v.viewportTransform().inverted()[0].map(center)
    for _ in range(100):
        bar.zoom_in.click()
        assert bar.percentage.text() == "110%"
        assert v.transform().m11() == pytest.approx(0.99)
        assert (v.viewportTransform().map(anchor) - center).manhattanLength() <= 1.001
        bar.zoom_out.click()
    assert v.transform().m11() == 0.9
    assert (v.viewportTransform().map(anchor) - center).manhattanLength() <= 1.001
    bar.zoom_out.click()
    assert v.transform().m11() == pytest.approx(0.81)
    assert bar.percentage.text() == "90%"
    v.setFocus()
    corner = v.mapToScene(QPoint())
    QTest.keyClick(v, KEY.Key_0, CTRL)
    assert v.transform().m11() == 0.9
    assert v.viewportTransform().map(corner).manhattanLength() <= 1.001
    after = v.viewportTransform()
    for _ in range(10):
        bar.percentage.click()
        assert v.viewportTransform() == after


def test_gestures_and_version_state(window: MainWindow) -> None:
    c = window.crossover.canvas
    v, bar = c.view, c.tools
    v.restore_view("70 35 1")
    assert bar.percentage.text() == "111%" and v.transform().m11() == 1
    wheel(v.viewport(), mods=CTRL)
    assert bar.percentage.text() == "120%"
    pos = QPoint(58, 78)
    pinch = QNativeGestureEvent(
        Qt.NativeGestureType.ZoomNativeGesture,
        QPointingDevice.primaryPointingDevice(),
        2,
        pos,
        pos,
        v.viewport().mapToGlobal(pos),
        0.36,
        QPointF(),
    )
    QApplication.sendEvent(v.viewport(), pinch)
    assert bar.percentage.text() == "163%"
    assert v.transform().m11() == pytest.approx(1.08 * 1.36)
    first = window.session.project.active_version
    state = v.viewportTransform()
    window.session.create_version()
    assert bar.percentage.text() == "100%"
    second = window.session.project.active_version
    corner = v.mapToScene(QPoint())
    bar.fit.click()
    fitted = v.viewportTransform()
    assert v.mapToScene(QPoint()) == corner
    window.session.activate_version(first.version_id)
    assert v.viewportTransform() == state and bar.percentage.text() == "163%"
    window.session.activate_version(second.version_id)
    assert v.viewportTransform() == fitted and bar.percentage.text() == "100%"


@pytest.mark.parametrize("method", ["toolbar", "key", "menu"])
def test_small_fit_no_edit(window: MainWindow, method: str) -> None:
    c = window.crossover.canvas
    v, bar = c.view, c.tools
    bar.modes[True].click()
    s = window.session
    project, result = s.project, s.simulation.current
    uid = drawing(s).parts[0].owner
    c.symbols[uid].setSelected(True)
    v.setFocus()
    origin = v.origin
    with (
        patch.object(s.simulation, "refresh") as solve,
        patch.object(window.results, "refresh") as refresh,
        patch.object(window.results.live, "submit") as submit,
    ):
        bar.zoom_in.click()
        wheel(v.viewport(), pixels=QPoint(-20, -10), phase=Qt.ScrollPhase.ScrollUpdate)
        corner = v.mapToScene(QPoint())
        if method == "menu":
            QTest.mouseClick(v.viewport(), RIGHT, pos=QPoint(190, 100))
            assert [a.text() for a in v.menu.actions()] == [
                "Zoom to Fit",
                "",
                "Export Graphics…",
                "Export Bill of Materials…",
            ]
            action = v.menu.actions()[0]
            QTest.mouseClick(v.menu, LEFT, pos=v.menu.actionGeometry(action).center())
        elif method == "key":
            QTest.keyClick(v, KEY.Key_F)
        else:
            QTest.mouseClick(bar.fit, LEFT)
        QApplication.processEvents()
        anchored(c, corner)
        assert v.transform().m11() == 0.9 and v.origin == origin
        bar.zoom_in.click()
        bar.percentage.click()
        assert v.selected() == {uid} and v.disconnect_mode
        assert (
            s.project is project and not s.modified and s.simulation.current is result
        )
        solve.assert_not_called()
        refresh.assert_not_called()
        submit.assert_not_called()


@pytest.mark.parametrize("theme", [LIGHT, DARK])
@pytest.mark.parametrize("size", [(286, 355), (320, 360), (650, 255), (900, 705)])
def test_fit_persistent_content(
    qtbot: QtBot, theme: Theme, size: tuple[int, int]
) -> None:
    c = SchematicCanvas()
    qtbot.addWidget(c)
    c.apply_theme(theme)
    c.resize(*size)
    s = ProjectSession(example())
    s.rename_driver(s.project.drivers[0].driver_id, "Long driver description " * 4)
    s.place_symbol(Tool.C, (-24, 9))
    c.display(s.project)
    c.show()
    QApplication.processEvents()
    v = c.view
    bounds = c.content_bounds()
    assert bounds.left() < -24 * 15 and bounds.top() < 0
    assert any("Long driver" in item.value for item in c.symbols.values())
    for item in v.scene().items():
        assert bounds.contains(item.sceneBoundingRect())
    # Hover, selection and unrelated temporary scene items must have no effect.
    route = next(iter(c.lines))
    v._set_hover(route)
    v.wires.add(route)
    c.style_wire(route)
    v.scene().addRect(6000, -5000, 350, 450)
    assert c.content_bounds() == bounds
    corner = v.mapToScene(QPoint())
    v.zoom_to_fit()
    anchored(c, corner)
    state = v.viewportTransform()
    assert not v.viewport().grab().isNull()
    v.zoom_to_fit()
    assert v.viewportTransform() == state
    saved = v.view_state()
    c.display(s.project, reset=True)
    v.restore_view(saved)
    assert v.viewportTransform() == state


@pytest.mark.parametrize("x", [45, 500])
def test_wire_bends_and_minimum(qtbot: QtBot, x: int) -> None:
    s = ProjectSession()
    s.connect_wire((7, 4), (12, 10), ((x, 4), (x, 10)), open_start=True, open_end=True)
    c = SchematicCanvas()
    qtbot.addWidget(c)
    c.resize(365, 320)
    c.display(s.project)
    c.show()
    QApplication.processEvents()
    assert c.content_bounds().right() > x * 15
    corner = c.view.mapToScene(QPoint())
    c.tools.fit.click()
    anchored(c, corner)
    if x == 500:
        assert c.view.transform().m11() == 0.225 and not c.tools.zoom_out.isEnabled()


def test_empty_canvas(qtbot: QtBot) -> None:
    c = SchematicCanvas()
    qtbot.addWidget(c)
    c.show()
    c.view.restore_view("15 20 1.4")
    before = c.view.viewportTransform()
    c.tools.fit.click()
    assert c.view.viewportTransform() == before and c.tools.percentage.text() == "156%"


@pytest.mark.parametrize("expanded", [False, True])
def test_fit_once_at_current_height(window: MainWindow, expanded: bool) -> None:
    area = window.crossover
    c = area.canvas
    s = window.session
    uid = s.place_symbol(Tool.L, (10, 32))
    if area.toggle.isChecked() != expanded:
        area.toggle.click()
    QApplication.processEvents()
    corner = c.view.mapToScene(QPoint())
    c.tools.fit.click()
    v = c.view
    anchored(c, corner)
    state = v.viewportTransform()
    height = v.viewport().height()
    area.toggle.click()
    QApplication.processEvents()
    assert v.viewport().height() != height and v.viewportTransform() == state
    window.resize(window.width() + 180, window.height() + 160)
    s.move_symbols({uid}, (8, 3))
    s.place_symbol(Tool.R, (55, 15))
    s.delete_selection({uid}, set())
    QApplication.processEvents()
    assert v.viewportTransform() == state


@pytest.mark.parametrize(
    "tool,key,label", [(Tool.L, "dcr_ohm", "DCR"), (Tool.C, "esr_ohm", "ESR")]
)
def test_loss_field_and_caption_extent(
    window: MainWindow, tool: Tool, key: str, label: str
) -> None:
    s = window.session
    uid = s.place_symbol(tool, (12, 6), 90)
    s.edit_component(uid, key, "0.335")
    c = window.crossover.canvas
    symbol = c.symbols[uid]
    symbol.setSelected(True)
    loss = window.crossover.properties.loss
    assert loss.isVisible() and loss.text().replace(",", ".") == "0.335"
    # Loss values currently live in Properties. Exercise an extra persistent
    # caption through the same bounds calculation as the existing labels.
    extra = QGraphicsSimpleTextItem(f"{label} 0.335 Ω", symbol)
    extra.setPos(100, 0)
    symbol.captions.append((extra, c.theme.muted))
    corner = c.view.mapToScene(QPoint())
    c.tools.fit.click()
    anchored(c, corner)
    assert c.content_bounds().right() == extra.sceneBoundingRect().right()
    assert loss.text().replace(",", ".") == "0.335"


def test_shortcuts_leave_drafts_alone(window: MainWindow) -> None:
    c = window.crossover.canvas
    v = c.view
    c.symbols[drawing(window.session).parts[0].owner].setSelected(True)
    c.tools.zoom_in.click()
    state = v.viewportTransform()
    n = window.crossover.properties.nominal
    QTest.mouseClick(n, LEFT)
    n.selectAll()
    QTest.keyClicks(n, "4.5f")
    QTest.keyClick(n, KEY.Key_0, CTRL)
    assert v.viewportTransform() == state and n.isModified()
    QTest.mouseClick(c.tools.zoom_in, LEFT)
    assert n.hasFocus() and n.isModified() and not window.session.modified
    QTest.keyClick(n, KEY.Key_Escape)
    window.project_name.setFocus()
    state = v.viewportTransform()
    QTest.keyClicks(window.project_name, "f")
    QTest.keyClick(window.project_name, KEY.Key_0, CTRL)
    assert state == v.viewportTransform()
    QTest.keyClick(window.project_name, KEY.Key_Escape)


@pytest.mark.parametrize("mode", ["place", "wire", "drag", "marquee"])
def test_defer_during_edit(window: MainWindow, mode: str) -> None:
    c = window.crossover.canvas
    v = c.view
    v.setFocus()
    c.tools.zoom_in.click()
    port = v.viewport()
    end = QPoint(160, 115)
    if mode == "place":
        QTest.keyClick(v, KEY.Key_R)
    elif mode == "wire":
        QTest.mouseClick(port, LEFT, pos=v.mapFromScene(45, 60))
    else:
        pos = v.mapFromScene(45, 90) if mode == "drag" else QPoint(115, 82)
        QTest.mousePress(port, LEFT, pos=pos)
        QTest.mouseMove(port, end)
    active = (v.tool, v.start, v.moving, v.marquee)
    assert any(item is not None for item in active)
    state = v.viewportTransform()
    if mode in ("marquee", "drag"):
        pinch = QNativeGestureEvent(
            Qt.NativeGestureType.ZoomNativeGesture,
            QPointingDevice.primaryPointingDevice(),
            2,
            end,
            end,
            port.mapToGlobal(end),
            0.25,
            QPointF(),
        )
        QApplication.sendEvent(port, pinch)
    QTest.keyClick(v, KEY.Key_F)
    QTest.keyClick(v, KEY.Key_0, CTRL)
    for button in (c.tools.fit, c.tools.percentage, c.tools.zoom_out):
        QTest.mouseClick(button, LEFT)
    assert active == (v.tool, v.start, v.moving, v.marquee)
    assert state == v.viewportTransform()
    QTest.keyClick(v, KEY.Key_Escape)
    if mode in ("marquee", "drag"):
        QTest.mouseRelease(port, LEFT, pos=end)
    assert not window.session.modified and v._navigation_ready()


@pytest.mark.parametrize("scale", [0.72, 0.9, 1.35])
def test_grid_wiring_and_group_drag(window: MainWindow, scale: float) -> None:
    c = window.crossover.canvas
    v = c.view
    port = v.viewport()
    v.zoom(QPoint(), scale / 0.9)
    s = window.session

    def at(x: int, y: int) -> QPoint:
        return v.mapFromScene(scene_point((x, y)))

    for tool, x in [(Tool.R, 6), (Tool.C, 12)]:
        QTest.keyClick(v, KEY(ord(tool.name)))
        pos = at(x, 6) + QPoint(2, -2)
        assert c.snapped(pos) == (x, 6)
        QTest.mouseClick(port, LEFT, pos=pos)
        assert drawing(s).parts[-1].position == (x, 6)
    r, cap = drawing(s).parts[-2:]
    QTest.mouseClick(port, LEFT, pos=at(8, 6))
    QTest.mouseClick(port, LEFT, pos=at(10, 6))
    assert len(drawing(s).routes) == 1
    hover(port, at(6, 6))
    assert v.hover == c.symbols[r.owner]
    QTest.mouseClick(port, LEFT, pos=at(6, 6))
    QTest.mouseClick(port, LEFT, SHIFT, pos=at(12, 6))
    assert v.selected() == {r.owner, cap.owner}
    circuit = s.project.active_version.circuit
    QTest.mousePress(port, LEFT, pos=at(6, 6))
    QTest.mouseMove(port, at(7, 8))
    QTest.mouseRelease(port, LEFT, pos=at(7, 8))
    assert [p.position for p in drawing(s).parts[-2:]] == [(7, 8), (13, 8)]
    assert s.project.active_version.circuit == circuit
    assert drawing(s).routes[0].start.owner == r.owner


@pytest.mark.parametrize("use_wheel", [False, True])
def test_every_approved_transition(window: MainWindow, use_wheel: bool) -> None:
    c = window.crossover.canvas
    v, bar = c.view, c.tools
    s = window.session
    uid = s.place_symbol(Tool.R, (10, 5))
    c.symbols[uid].setSelected(True)
    project = s.project
    expected = [
        25,
        30,
        35,
        40,
        45,
        50,
        60,
        70,
        80,
        90,
        100,
        110,
        120,
        130,
        140,
        150,
        175,
        200,
        250,
        300,
        350,
        400,
        450,
        500,
    ]
    v.restore_view("0 0 0.225")
    with (
        patch.object(s.simulation, "refresh") as solve,
        patch.object(window.results.live, "submit") as submit,
    ):
        for direction in (1, -1):
            levels = expected[::direction]
            button = bar.zoom_in if direction > 0 else bar.zoom_out
            for level in levels[1:]:
                assert button.isEnabled()
                if use_wheel:
                    wheel(v.viewport(), 120 * direction, CTRL)
                else:
                    QTest.mouseClick(button, LEFT)
                assert v.transform().m11() == pytest.approx(level * 0.009)
                assert bar.percentage.text() == f"{level}%"
                if level == 100:
                    assert v.transform().m11() == 0.9
            assert not button.isEnabled()
        assert s.project is project and v.selected() == {uid}
        solve.assert_not_called()
        submit.assert_not_called()
    if use_wheel:
        wheel(v.viewport(), 360, CTRL)
        assert bar.percentage.text() == "40%"
        wheel(v.viewport(), -240, CTRL)
        assert bar.percentage.text() == "30%"
        wheel(v.viewport(), 120)
        assert s.project is not project and bar.percentage.text() == "30%"


@pytest.mark.parametrize(
    "percent,lower,higher",
    [
        (73, 70, 80),
        (111, 110, 120),
        (163, 150, 175),
        (285, 250, 300),
        (99.6, 90, 110),
        (100.4, 90, 110),
        (99.4, 90, 100),
        (100.6, 100, 110),
    ],
)
def test_step_from_continuous_value(
    qtbot: QtBot, percent: float, lower: int, higher: int
) -> None:
    c = SchematicCanvas()
    qtbot.addWidget(c)
    c.show()
    QApplication.processEvents()
    for button, expected in ((c.tools.zoom_out, lower), (c.tools.zoom_in, higher)):
        scale = 0.9 * percent / 100
        c.view.restore_view(f"20 60 {scale}")
        assert c.view.transform().m11() == scale
        button.click()
        assert c.tools.percentage.text() == f"{expected}%"


def test_limits_restore_and_roundoff(window: MainWindow) -> None:
    c = window.crossover.canvas
    v, bar = c.view, c.tools
    for saved, scale in [(0.2, 0.225), (0.25, 0.25), (1.0, 1.0), (5.0, 4.5)]:
        v.restore_view(f"80 120 {saved}")
        assert v.transform().m11() == scale
        assert v.mapToScene(QPoint()) == QPointF(80, 120)
        assert bar.zoom_out.isEnabled() == (scale > 0.225)
        assert bar.zoom_in.isEnabled() == (scale < 4.5)
    for direction in (-inf, inf):
        for button, label in ((bar.zoom_out, "140%"), (bar.zoom_in, "175%")):
            v.restore_view(f"0 0 {nextafter(1.35, direction)}")
            assert bar.percentage.text() == "150%"
            button.click()
            assert bar.percentage.text() == label
    for scale, button in (
        (nextafter(0.225, inf), bar.zoom_out),
        (nextafter(4.5, -inf), bar.zoom_in),
    ):
        v.restore_view(f"0 0 {scale}")
        assert not button.isEnabled() and v.transform().m11() == scale
        wheel(v.viewport(), -120 if button is bar.zoom_out else 120, CTRL)
        assert v.transform().m11() == scale


def test_continuous_fit_then_discrete_step(window: MainWindow) -> None:
    c = window.crossover.canvas
    v = c.view
    for button, label in [(c.tools.zoom_in, "80%"), (c.tools.zoom_out, "70%")]:
        origin = v.mapToScene(QPoint())
        bounds = QRectF(origin.x(), origin.y(), 0.95 * v.viewport().width() / 0.657, 50)
        v.fit_content(bounds)
        assert v.transform().m11() == pytest.approx(0.657)
        assert c.tools.percentage.text() == "73%"
        button.click()
        assert c.tools.percentage.text() == label


def test_fit_panned_past_origin(window: MainWindow) -> None:
    canvas = window.crossover.canvas
    v = canvas.view
    window.session.place_symbol(Tool.C, (42, 22))
    previous = window.session.project
    v._pan(QPoint(-93, -111))
    corner = v.mapToScene(QPoint())
    scene = v.sceneRect()
    bounds = canvas.content_bounds()
    assert bounds.left() < corner.x() and bounds.top() < corner.y()
    v.zoom_to_fit()
    anchored(canvas, corner)
    transform = v.viewportTransform()
    for _ in range(10):
        v.zoom_to_fit()
        assert transform == v.viewportTransform()
    assert scene == v.sceneRect() and bounds == canvas.content_bounds()
    assert window.session.project is previous


def test_exact_repeated_view_restore(window: MainWindow) -> None:
    from loudspeakerstudio.ui.schematic_view import DEFAULT_SCALE, ZOOM_LEVELS

    v = window.crossover.canvas.view
    assert len(ZOOM_LEVELS) == 24 and DEFAULT_SCALE == 0.9
    for level in ZOOM_LEVELS:
        v.zoom_center(DEFAULT_SCALE * level / 100)
        v._pan(QPoint(-17, -31))
        expected = v.viewportTransform()
        for _ in range(3):
            saved = v.view_state()
            v.zoom_center(DEFAULT_SCALE)
            v.restore_view(saved)
            assert v.viewportTransform() == expected
