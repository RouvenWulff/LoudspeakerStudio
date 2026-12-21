"""Smart-Guides are ephemeral, indexed independently from wire decisions."""

from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import QPoint, QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from test_wire_contacts import grid, parallel
from test_wire_moves_ui import ink
from test_wiring import drawing, node, pin, routing_session
from test_wiring_ui import LEFT, hover

from loudspeakerstudio.application import wiring
from loudspeakerstudio.application.contacts import degrees
from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models.schematic import Point
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.schematic import SchematicCanvas, scene_point


def show(
    qtbot: QtBot, s: ProjectSession, settings: QSettings | None = None
) -> SchematicCanvas:
    c = SchematicCanvas(settings)
    qtbot.addWidget(c)
    c.resize(1000, 540)
    c.view.session = s
    s.on_change = lambda: c.display(s.project)
    c.display(s.project)
    c.show()
    c.view.restore_view("0 0 1")
    QApplication.processEvents()
    return c


def test_nearest_and_exclusions() -> None:
    s = routing_session()
    a = s.place_symbol(Tool.C, (13, 5), 90)
    b = s.place_symbol(Tool.D, (22, 5), 90)
    c = s.place_symbol(Tool.G, (30, 3))
    s.place_symbol(Tool.G, (17, 14))
    g = grid(s)
    p = (17, 3)
    assert set(g.aligned([p], set())) == {(p, (13, 3)), (p, (22, 3)), (p, (17, 14))}
    assert set(g.aligned([p], {a, b, c})) == {(p, (3, 3)), (p, (17, 14))}
    assert g.aligned([(43, 3), (39, 3)], set()) == (((39, 3), (30, 3)),)
    assert not g.aligned([(18, 4)], set())
    assert len(g.aligned([(x, 3) for x in range(31)], set())) <= 12


@pytest.mark.parametrize("theme", [LIGHT, DARK])
@pytest.mark.parametrize("zoom", [0.5, 1.0, 2.0])
def test_preview_and_cancel(qtbot: QtBot, theme: Theme, zoom: float) -> None:
    source, start, targets = parallel()
    s = ProjectSession(source.project)
    c = show(qtbot, s)
    c.apply_theme(theme)
    v = c.view
    v.zoom(v.mapFromScene(scene_point((2, 2))), zoom)
    port = v.viewport()

    def pt(p: Point) -> QPoint:
        return v.mapFromScene(scene_point(p))

    origin = pt((6, 3))
    finish = pt((28, 3))
    old = s.project
    count = len(v.scene().items())
    with patch.object(s.simulation, "refresh") as refresh:
        for enabled in (True, False):
            c.tools.guides.setChecked(enabled)
            QTest.mouseClick(port, LEFT, pos=origin)
            hover(port, finish)
            assert v.start == start
            with patch.object(c.grid, "aligned", wraps=c.grid.aligned) as align:
                assert not port.grab().isNull()
                assert align.called == enabled
            for t in targets:
                assert ink(c, pt(c.anchors[t][0]), theme.symbol_accent)
            QTest.keyClick(v, Qt.Key.Key_Escape)
            assert not v.start and len(v.scene().items()) == count
            assert not s.modified and not s.history.past and s.project is old
        refresh.assert_not_called()
    QTest.mouseClick(port, LEFT, pos=origin)
    QTest.mouseClick(port, LEFT, pos=finish)
    assert not v.start and len(s.history.past) == 1
    assert len({node(s, t) for t in targets}) == 1
    assert all(degrees(c.layout_data, c.anchors)[t] == 3 for t in targets[:-1])
    s.undo()
    assert s.project == old and not s.modified
    s.redo()
    assert len(drawing(s).routes) == 4


def test_preferences_and_moving(qtbot: QtBot, tmp_path: Path) -> None:
    settings = QSettings(str(tmp_path / "local.ini"), QSettings.Format.IniFormat)
    initial = routing_session()
    uid = initial.place_symbol(Tool.D, (14, 9), 90, create_driver=True)
    s = ProjectSession(initial.project)
    c = show(qtbot, s, settings)
    v = c.view
    port = v.viewport()
    key = "schematic/smartGuides"
    assert not settings.contains(key) and c.tools.guides.isChecked()
    c.tools.modes[False].click()
    c.tools.guides.click()
    assert not v.disconnect_mode and not c.tools.guides.isChecked()
    settings.sync()
    other = show(qtbot, ProjectSession(s.project), settings)
    assert not other.tools.guides.isChecked() and not other.view.disconnect_mode
    c.tools.guides.click()
    old = s.project
    count = len(v.scene().items())
    with patch.object(s.simulation, "refresh") as refresh:
        QTest.mousePress(port, LEFT, pos=v.mapFromScene(scene_point((14, 9))))
        hover(port, v.mapFromScene(scene_point((18, 5))))
        assert v.dragging and v.moving == uid
        with patch.object(c.grid, "aligned", wraps=c.grid.aligned) as align:
            port.grab()
            assert align.called and uid in align.call_args.args[1]
        QTest.keyClick(v, Qt.Key.Key_Escape)
        QTest.mouseRelease(port, LEFT, pos=v.mapFromScene(scene_point((18, 5))))
        assert s.project is old and not v.dragging
        assert not s.modified and len(v.scene().items()) == count
        refresh.assert_not_called()


@pytest.mark.parametrize("tool", [Tool.R, Tool.D, Tool.G])
def test_placement_rotation_and_pixels(qtbot: QtBot, tool: Tool) -> None:
    s = routing_session()
    c = show(qtbot, s)
    v = c.view
    port = v.viewport()
    v.begin(tool)
    if tool is Tool.R:
        v.rotate_preview()
    aligned = (36, 3 if tool == Tool.G else 5)
    hover(port, v.mapFromScene(scene_point(aligned)))
    image = port.grab().toImage()
    with patch.object(c.grid, "aligned", wraps=c.grid.aligned) as align:
        port.grab()
        assert (36, 3) in align.call_args.args[0]
    c.tools.guides.setChecked(False)
    plain = port.grab().toImage()
    assert image != plain
    hover(port, v.mapFromScene(scene_point((36, aligned[1] + 1))))
    without = port.grab().toImage()
    c.tools.guides.setChecked(True)
    assert port.grab().toImage() == without
    v.cancel()
    with patch.object(c.grid, "aligned") as align:
        port.grab()
        align.assert_not_called()
    assert not s.modified


def test_invalid_preview_and_refresh(qtbot: QtBot) -> None:
    s = routing_session()
    c = show(qtbot, s)
    v = c.view
    port = v.viewport()
    before = s.project
    start = pin(drawing(s).parts[0].owner)
    v.start = start
    point = v.mapFromScene(scene_point((3, 7)))
    hover(port, point)
    assert ink(c, point, c.theme.accent)
    with qtbot.waitSignal(v.rejected):
        QTest.mouseClick(port, LEFT, pos=point)
    assert s.project is before
    v.cancel()
    uid = s.place_symbol(Tool.C, (12, 10))
    assert (10, 10) in c.grid.at
    s.move_symbols({uid}, (1, 0))
    assert (10, 10) not in c.grid.at and (11, 10) in c.grid.at
    s.transform_symbol(uid)
    assert (11, 10) not in c.grid.at and (13, 8) in c.grid.at
    s.undo()
    s.duplicate_version()
    s.delete_symbol(uid)
    assert (11, 10) not in c.grid.at
    s.undo()
    assert (11, 10) in c.grid.at
    assert wiring.wire_plan(c.grid, start, pin(uid), ()).intermediate == ()


def test_group_preview_excludes_all_moving_symbols(qtbot: QtBot) -> None:
    initial = routing_session()
    a = initial.place_symbol(Tool.C, (12, 9))
    b = initial.place_symbol(Tool.R, (20, 9))
    s = ProjectSession(initial.project)
    c = show(qtbot, s)
    v = c.view
    port = v.viewport()
    for uid in (a, b):
        c.symbols[uid].setSelected(True)
    pos = v.mapFromScene(scene_point((12, 3)))
    QTest.mousePress(port, LEFT, pos=v.mapFromScene(scene_point((12, 9))))
    hover(port, pos)
    with patch.object(c.grid, "aligned", wraps=c.grid.aligned) as align:
        port.grab()
        positions, excluded = align.call_args.args
        assert excluded == {a, b}
        assert set(positions) == {(10, 3), (14, 3), (18, 3), (22, 3)}
        assert c.grid.aligned(positions, excluded) == (((10, 3), (3, 3)),)
    QTest.mouseRelease(port, LEFT, pos=pos)
    assert not v.dragging and len(s.history.past) == 1
    with patch.object(c.grid, "aligned") as align:
        port.grab()
        align.assert_not_called()
