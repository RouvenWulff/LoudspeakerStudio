"""Experimental rendering for solved charts, selected before the first show."""

import logging
import os
from collections.abc import Iterable
from functools import cache

from PySide6.QtGui import QGuiApplication, QOpenGLContext, QSurfaceFormat
from PySide6.QtWidgets import QGraphicsItem, QGraphicsView


@cache
def _context_available() -> bool:
    # A probe per process avoids installing unusable viewports when the
    # platform plugin exists but the driver cannot supply an OpenGL context.
    context = QOpenGLContext()
    context.setFormat(QSurfaceFormat.defaultFormat())
    return context.create() and context.isValid()


def install_viewport(plot: QGraphicsView, axes: Iterable[QGraphicsItem]) -> bool:
    """Keep overlays and labels rasterized while Qt draws paths into an FBO.

    Call before any event filters bind to the viewport. The scene keeps its
    ordinary QPainter paths, cosmetic pens, phase breaks and stacking order.
    Avoid PyQtGraph's experimental GL line strips, which change stroke styles.
    """
    if os.environ.get("LSS_CHART_RENDERER") != "opengl":
        return False
    if QGuiApplication.platformName() not in {"cocoa", "windows", "xcb", "wayland"}:
        return False
    try:
        from PySide6.QtOpenGLWidgets import QOpenGLWidget
    except ImportError:
        logging.getLogger(__name__).warning(
            "Qt OpenGL widgets unavailable", exc_info=True
        )
        return False
    if not _context_available():
        logging.getLogger(__name__).warning("No OpenGL context, using raster charts")
        return False

    viewport = QOpenGLWidget()
    surface = QSurfaceFormat.defaultFormat()
    surface.setSamples(4)
    surface.setStencilBufferSize(8)
    viewport.setFormat(surface)
    plot.setViewport(viewport)
    # The GL framebuffer can be discarded between paints. Clear it with the
    # scene brush directly instead of uploading a cached background pixmap.
    plot.setCacheMode(QGraphicsView.CacheModeFlag.CacheNone)
    plot.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
    for axis in axes:
        axis.setCacheMode(QGraphicsItem.CacheMode.DeviceCoordinateCache)
    return True
