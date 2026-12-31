"""Test the raster default and the optional native chart surface."""

import os

import numpy as np
import pyqtgraph as pg  # type: ignore[import-untyped]
import pytest
from PySide6.QtCore import QPointF
from PySide6.QtGui import QGuiApplication, QImage, QPaintEngine, QPainter
from PySide6.QtWidgets import QGraphicsItem, QGraphicsView, QWidget
from pytestqt.qtbot import QtBot

from loudspeakerstudio.ui import chart_renderer
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.result_plots import Curve, ResultDiagram


@pytest.mark.parametrize("renderer", ["raster", "opengl"])
def test_raster_fallback(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, renderer: str
) -> None:
    monkeypatch.setenv("LSS_CHART_RENDERER", renderer)
    monkeypatch.setattr(chart_renderer, "_context_available", lambda: False)
    panel = ResultDiagram("SPL", "dB SPL", (60, 110, 5))
    qtbot.addWidget(panel)
    assert not panel.gpu_viewport
    assert type(panel.plot.viewport()) is QWidget
    assert panel.plot.graphicsEffect() is panel.inspection.cache
    assert panel.frequency.cacheMode() == QGraphicsItem.CacheMode.NoCache


def _blue(image: QImage, center: QPointF) -> bool:
    scale = image.devicePixelRatio()
    x, y = round(center.x() * scale), round(center.y() * scale)
    for row in range(y - 3, y + 4):
        color = image.pixelColor(x, row)
        if color.blue() - color.red() > 55:
            return True
    return False


def test_chart_frame(qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> None:
    """With a native platform and explicit opt-in, require a real GL paint."""
    native_gl = os.getenv("LSS_CHART_RENDERER") == "opengl" and (
        QGuiApplication.platformName() in {"cocoa", "windows", "xcb", "wayland"}
    )
    engines: set[QPaintEngine.Type] = set()
    paint = pg.PlotCurveItem.paint

    def observe(item: object, painter: QPainter, *args: object) -> None:
        engines.add(painter.paintEngine().type())
        paint(item, painter, *args)

    monkeypatch.setattr(pg.PlotCurveItem, "paint", observe)
    panel = ResultDiagram("SPL", "dB SPL", (60, 110, 5))
    qtbot.addWidget(panel)
    assert panel.gpu_viewport == native_gl
    viewport = panel.plot.viewport()
    if native_gl:
        assert panel.plot.graphicsEffect() is None
        assert (
            panel.frequency.cacheMode() == QGraphicsItem.CacheMode.DeviceCoordinateCache
        )
        mode = QGraphicsView.ViewportUpdateMode.FullViewportUpdate
        assert panel.plot.viewportUpdateMode() == mode
    hz = np.array([100.0, 500.0, 1000.0, 2000.0, 5000.0])
    for theme, level, width in ((DARK, 81, 580), (LIGHT, 94, 700)):
        engines.clear()
        panel.apply_theme(theme)
        panel.resize(width, 310)
        values = np.array([level, level, -np.inf, level, level])
        panel.display([Curve("Driver", hz, values, np.zeros(5))], "dB SPL")
        panel.show()
        qtbot.waitUntil(lambda: bool(engines))
        if native_gl:
            assert viewport.isValid()
            assert engines == {QPaintEngine.Type.OpenGL2}
            image = viewport.grabFramebuffer()
        else:
            assert engines == {QPaintEngine.Type.Raster}
            image = panel.inspection.cache.image.toImage()
        assert not image.isNull()
        for x, ink in ((2.3, True), (3.0, False), (3.5, True)):
            point = panel.view.mapViewToScene(QPointF(x, level))
            assert _blue(image, point) == ink
