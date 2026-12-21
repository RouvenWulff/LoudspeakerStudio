"""Rendered foreground colors through the actual editor viewport."""

from unittest.mock import patch

import pytest
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QGraphicsView, QRubberBand
from pytestqt.qtbot import QtBot
from test_wire_moves import series_pair
from test_wire_moves_ui import ink
from test_wiring import drawing
from test_wiring_ui import KEY, LEFT, SHIFT, hover

from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.schematic import SchematicCanvas, scene_point


def rgb(color: QColor) -> tuple[int, int, int]:
    return color.red(), color.green(), color.blue()


@pytest.mark.parametrize("zoom", [0.5, 1.0, 2.0])
@pytest.mark.parametrize("reverse,additive", [(False, False), (True, True)])
def test_marquee_and_live_route(
    qtbot: QtBot, zoom: float, reverse: bool, additive: bool
) -> None:
    s, c, r = series_pair(5)
    extra = s.place_symbol(Tool.L, (6, 10))
    s.connect_wire((6, 3), (6, 7), open_end=True)
    canvas = SchematicCanvas()
    qtbot.addWidget(canvas)
    v = canvas.view
    v.session = s
    canvas.resize(960, 490)
    canvas.display(s.project)
    canvas.show()
    port = v.viewport()

    def pt(x: int, y: int) -> QPoint:
        return v.mapFromScene(scene_point((x, y)))

    v.start_layout()
    v.zoom(pt(1, 1), zoom)
    assert v.dragMode() == QGraphicsView.DragMode.NoDrag
    assert not v.findChildren(QRubberBand)
    project = s.project
    with patch.object(s.simulation, "refresh") as refresh:
        for theme, color in ((LIGHT, "#0055D4"), (DARK, "#65CCE3")):
            canvas.apply_theme(theme)
            v.clear_selection()
            for xy in ((6, 3), (10, 3)):
                hover(port, pt(*xy))
                assert ink(canvas, pt(*xy), color)
            canvas_rgb = rgb(QColor(theme.canvas))
            accent = rgb(QColor(color))

            # At 1x antialiasing can spread the entire stroke over two rows.
            def matches(rgb: tuple[int, ...]) -> bool:
                opacity = (rgb[0] - canvas_rgb[0]) / (accent[0] - canvas_rgb[0])
                return opacity > 0.65 and all(
                    abs(c - (a * opacity + b * (1 - opacity))) < 4
                    for a, b, c in zip(accent, canvas_rgb, rgb, strict=True)
                )

            QTest.mouseClick(port, LEFT, pos=pt(6, 3))
            # Leave the branch on its free side before crossing the bus.
            QTest.mouseClick(port, LEFT, pos=pt(6, 1))
            QTest.mouseClick(port, LEFT, pos=pt(7, 6))
            hover(port, pt(19, 3))
            assert v.start and v.via
            assert ink(canvas, pt(19, 3), color)
            route = port.grab(
                QRect(pt(12, 6) - QPoint(6, 3), pt(12, 6) + QPoint(16, 3))
            ).toImage()
            assert any(
                matches(rgb(route.pixelColor(x, y)))
                for x in range(route.width())
                for y in range(route.height())
            )
            QTest.keyClick(v, KEY.Key_Escape)
            canvas.symbols[extra].setSelected(True)
            a, b = pt(8, 1), pt(25, 8)
            box = QRect(a, b)
            if reverse:
                a, b = b, a
            mods = SHIFT if additive else Qt.KeyboardModifier.NoModifier
            QTest.mousePress(port, LEFT, mods, a)
            hover(port, b)
            assert v.marquee is not None and v.additive == additive
            assert not v.findChildren(QRubberBand)
            # Sample blank pixels and the dashed bottom edge in device pixels.
            image = port.grab(box.adjusted(-3, -3, 3, 3)).toImage()
            ratio = image.devicePixelRatio()
            expected = tuple(
                round((30 * x + 225 * y) / 255)
                for x, y in zip(accent, canvas_rgb, strict=True)
            )
            bottom = round((box.height() + 2) * ratio)
            pixels = [
                rgb(image.pixelColor(x, y))
                for y in range(bottom - 2, bottom + 2)
                for x in range(10, image.width() - 10)
            ]
            assert any(
                all(abs(u - v) <= 1 for u, v in zip(px, expected, strict=True))
                for px in pixels
            )

            assert any(map(matches, pixels))
            QTest.mouseRelease(port, LEFT, mods, b)
            assert {c, r}.issubset(v.selected()) and (extra in v.selected()) == additive
            assert drawing(s).routes[1].route_id in v.wires
            previous = v.selected(), v.wires.copy()
            QTest.mousePress(port, LEFT, pos=pt(24, 9))
            hover(port, pt(17, 11))
            QTest.keyClick(v, KEY.Key_Escape)
            QTest.mouseRelease(port, LEFT, pos=pt(17, 11))
            assert v.marquee is None and (v.selected(), v.wires) == previous
        refresh.assert_not_called()
    assert s.project is project
