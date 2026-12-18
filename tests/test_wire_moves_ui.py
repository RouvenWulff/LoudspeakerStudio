"""Wire, junction and passive gesture regressions using real viewport events."""

from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import QEvent, QPoint, QRect
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from test_component_properties import show
from test_schematic_contacts import endpoint, paths
from test_wire_moves import series_pair
from test_wiring import drawing, node, pin
from test_wiring_ui import KEY, LEFT, hover

from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.schematic import SchematicCanvas, scene_point


def ink(canvas: SchematicCanvas, at: QPoint, color: str) -> bool:
    port = canvas.view.viewport()
    image = port.grab(QRect(at.x() - 10, at.y() - 10, 21, 21)).toImage()
    return any(
        image.pixelColor(x, y) == QColor(color)
        for x in range(image.width())
        for y in range(image.height())
    )


@pytest.mark.parametrize("zoom", [0.5, 1.0, 2.0])
@pytest.mark.parametrize("theme,accent", [(LIGHT, "#0055D4"), (DARK, "#65CCE3")])
def test_route_hover(qtbot: QtBot, theme: Theme, accent: str, zoom: float) -> None:
    s, c, _ = series_pair(5)
    s.connect_wire((6, 3), (6, 9), open_end=True)
    s.connect_wire((7, 5), (7, 9), open_start=True, open_end=True)
    w = show(qtbot, ProjectSession(s.project))
    w.resize(1440, 1100)
    QApplication.processEvents()
    w.apply_theme(theme)
    canvas = w.crossover.canvas
    v = canvas.view
    port = v.viewport()
    v.zoom(v.mapFromScene(scene_point((6, 3))), zoom)

    def pt(x: int, y: int) -> QPoint:
        return v.mapFromScene(scene_point((x, y)))

    def check(i: int, color: str, width: float) -> None:
        pen = canvas.lines[drawing(s).routes[i].route_id].pen()
        assert pen.color() == QColor(color)
        assert pen.widthF() == width

    project = w.session.project
    result = w.session.simulation.current
    count = len(v.scene().items())
    with patch.object(w.results, "refresh") as refresh:
        for _ in range(5):
            hover(port, pt(6, 7))
            check(3, accent, 1.8)
            check(0, theme.text, 1.3)
            hover(port, pt(7, 7))
            check(3, theme.text, 1.3)
            check(4, accent, 1.8)
        QTest.mouseClick(port, LEFT, pos=pt(6, 7))
        assert v.wires == {drawing(s).routes[3].route_id}
        hover(port, pt(7, 7))
        check(3, accent, 2.5)
        check(4, accent, 1.8)
        QApplication.sendEvent(port, QEvent(QEvent.Type.Leave))
        check(3, accent, 2.5)
        check(4, theme.text, 1.3)
        v.clear_selection()
        dot = pt(6, 3)
        hover(port, dot)
        assert v.hover == endpoint(s, (6, 3)) and ink(canvas, dot, accent)
        hover(port, pt(1, 1))
        assert v.hover is None and not ink(canvas, dot, accent)
        hover(port, pt(10, 3))
        assert v.hover == pin(c)
        assert all(
            item.brush().color() == QColor(normal)
            for item, normal in canvas.symbols[c].captions
        )
        QTest.mouseClick(port, LEFT, pos=pt(10, 3))
        assert v.start == pin(c) and not v.wires
        hover(port, pt(6, 7))
        assert v.hover is None and v.destination()[1] == (6, 7)
        check(3, theme.text, 1.3)
        QTest.keyClick(v, KEY.Key_Escape)
        assert port.rect().contains(pt(6, 9))
        hover(port, pt(6, 9))
        assert v.hover == endpoint(s, (6, 9))
        if zoom >= 1:
            assert ink(canvas, pt(6, 9), theme.open_pin)
        refresh.assert_not_called()
    assert w.session.project is project and not w.session.modified
    assert w.session.simulation.current is result and len(v.scene().items()) == count


def test_theme_switch_and_ambiguous_crossing(qtbot: QtBot) -> None:
    s, _, _ = series_pair(5)
    s.connect_wire((6, 3), (6, 12), open_end=True)
    s.connect_wire((3, 8), (10, 8), open_start=True, open_end=True)
    symbol = s.place_symbol(Tool.L, (6, 6), 90)
    w = show(qtbot, s)
    canvas = w.crossover.canvas
    v = canvas.view
    port = v.viewport()

    def pt(x: int, y: int) -> QPoint:
        return v.mapFromScene(scene_point((x, y)))

    hover(port, pt(6, 6))
    assert v.hover is canvas.symbols[symbol]
    QTest.mouseClick(port, LEFT, pos=pt(6, 6))
    assert v.selected() == {symbol} and not v.wires
    hover(port, pt(6, 8))
    assert v.hover is None
    with qtbot.waitSignal(v.rejected):
        QTest.mouseClick(port, LEFT, pos=pt(6, 8))
    assert not v.wires and v.start is None
    QTest.mouseClick(port, LEFT, pos=pt(6, 10))
    for theme in (LIGHT, DARK, LIGHT):
        hover(port, pt(6, 3))
        w.apply_theme(theme)
        assert ink(canvas, pt(6, 3), theme.symbol_accent)
        assert canvas.lines[drawing(s).routes[3].route_id].pen().color() == QColor(
            theme.symbol_accent
        )
        hover(port, pt(4, 8))
        assert canvas.lines[drawing(s).routes[4].route_id].pen().color() == QColor(
            theme.symbol_accent
        )
    QTest.mouseClick(port, LEFT, pos=pt(6, 3))
    hover(port, pt(6, 8))
    with pytest.raises(ValueError):
        v.destination()
    assert v.start == endpoint(s, (6, 3)) and not port.grab().isNull()


@pytest.mark.parametrize("action", ["commit", "reject", "cancel", "return"])
def test_drag_lifecycle(qtbot: QtBot, tmp_path: Path, action: str) -> None:
    s, c, r = series_pair()
    if action == "reject":
        s.connect_wire((14, 1), (14, 7), open_start=True, open_end=True)
    s.save(tmp_path / "drag.lss")
    w = show(qtbot, s)
    canvas = w.crossover.canvas
    v = canvas.view
    v.set_mode(True)
    port = v.viewport()
    original = s.project
    result = s.simulation.current
    start = v.mapFromScene(scene_point((12, 3)))
    end = v.mapFromScene(scene_point((13, 3)))
    with patch.object(w.results, "refresh", wraps=w.results.refresh) as refresh:
        QTest.mousePress(port, LEFT, pos=start)
        QTest.mouseMove(port, end)
        assert v.dragging and not port.grab().isNull()
        assert s.project is original and not s.modified
        if action == "cancel":
            QTest.keyClick(v, KEY.Key_Escape)
        if action == "return":
            QTest.mouseMove(port, start)
            end = start
        if action == "reject":
            with qtbot.waitSignal(v.rejected):
                QTest.mouseRelease(port, LEFT, pos=end)
        else:
            QTest.mouseRelease(port, LEFT, pos=end)
        if action == "commit":
            assert s.modified and paths(s) == [((3, 3), (10, 3))]
            assert node(s, pin(c, True)) == node(s, pin(r)) is not None
            refresh.assert_called_once()
        else:
            assert (
                s.project is original
                and not s.modified
                and s.simulation.current is result
            )
            refresh.assert_not_called()
