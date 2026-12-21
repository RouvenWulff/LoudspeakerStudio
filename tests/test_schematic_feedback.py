"""Viewport-relative interaction feedback and rejection precedence."""

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from pytestqt.qtbot import QtBot
from test_smart_guides import show
from test_wiring import routing_session
from test_wiring_ui import RIGHT, hover

from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme


@pytest.mark.parametrize("theme", [LIGHT, DARK])
def test_feedback_anchor(qtbot: QtBot, theme: Theme) -> None:
    c = show(qtbot, routing_session())
    c.apply_theme(theme)
    v = c.view
    port = v.viewport()
    c.resize(385, 340)
    v.begin(Tool.R)
    original = port.size()
    for zoom, y in ((1.0, 60), (0.75, 210), (1.5, 200)):
        v.zoom(QPoint(50, 40), zoom)
        hover(port, QPoint(240, y))
        QTest.mouseClick(port, RIGHT, pos=QPoint(240, y))
        assert v.manual_angle
        image = port.grab().toImage()
        scale = image.devicePixelRatio()

        def background(offset: int) -> QColor:
            return image.pixelColor(
                round(8 * scale), round((port.height() - offset) * scale)
            )

        assert background(10) == QColor(theme.header)
        v.rejected.emit("Collision. " + "Choose a separate grid position. " * 3)
        image = port.grab().toImage()
        assert background(10) == background(31) == QColor(theme.header)
        assert any(
            image.pixelColor(x, y) == QColor(theme.accent_hover)
            for x in range(round(12 * scale), round(160 * scale))
            for y in range(image.height() - round(75 * scale), image.height())
        )
        assert port.size() == original
        hover(port, QPoint(270, y))
        assert not v.failure
    QTest.keyClick(v, Qt.Key.Key_Escape)
    assert not v.tool and not v.failure
