"""Display-only picking and emphasis for the original PyQtGraph traces."""

from collections import OrderedDict
from typing import TYPE_CHECKING

import numpy as np
import pyqtgraph as pg  # type: ignore[import-untyped]
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainter, QPen, QPixmap, QTransform

from .diagram_view import Samples

if TYPE_CHECKING:
    from .interactive_diagram import InteractiveDiagram

Layer = tuple[pg.PlotDataItem, pg.PlotDataItem | None]
_RADIUS = 5.0


def _symbols(
    item: pg.PlotDataItem, transform: QTransform
) -> tuple[Samples, Samples, Samples]:
    x, y = item.getData()
    size = np.broadcast_to(item.opts["symbolSize"], x.shape)
    mask = (size > 0) & np.isfinite(y)
    return (
        x[mask] * transform.m11() + transform.dx(),
        y[mask] * transform.m22() + transform.dy(),
        size[mask],
    )


class _Segments:
    """Visible line segments in logical viewport pixels, sorted by start x."""

    def __init__(self, item: pg.PlotDataItem, transform: QTransform, bounds: QRectF):
        # Both views already supply log-transformed x and use axis-aligned scales.
        xs, ys = item.getData()
        x = xs * transform.m11() + transform.dx()
        y = ys * transform.m22() + transform.dy()
        valid = np.isfinite(x) & np.isfinite(y)
        edges = valid[:-1] & valid[1:]
        connect = item.curve.opts["connect"]
        if isinstance(connect, np.ndarray):
            edges &= connect[:-1]
        if item.opts["pen"] is None:
            edges.fill(False)
        x0, y0 = x[:-1][edges], y[:-1][edges]
        dx, dy = x[1:][edges] - x0, y[1:][edges] - y0
        # Clip the segment parameter to both axes before measuring distances.
        start = np.zeros_like(x0)
        end = np.ones_like(x0)
        for pos, delta, low, high in (
            (x0, dx, bounds.left(), bounds.right()),
            (y0, dy, bounds.top(), bounds.bottom()),
        ):
            flat = delta == 0
            end[flat & ((pos < low) | (pos > high))] = -1
            step = np.where(flat, 1, delta)
            a, b = (low - pos) / step, (high - pos) / step
            np.maximum(start, np.minimum(a, b), out=start, where=~flat)
            np.minimum(end, np.maximum(a, b), out=end, where=~flat)
        keep = start <= end
        self.x, self.y = (x0 + start * dx)[keep], (y0 + start * dy)[keep]
        self.right = (x0 + end * dx)[keep]
        self.dx, self.dy = self.right - self.x, (y0 + end * dy)[keep] - self.y
        self.length2 = self.dx**2 + self.dy**2
        self.length2[self.length2 == 0] = 1
        self.points = _symbols(item, transform) if item.scatter.isVisible() else None

    def distance2(self, x: float, y: float) -> float:
        best = float("inf")
        # Every plotted series is ordered by frequency. Only test nearby spans.
        i = self.right.searchsorted(x - _RADIUS)
        j = self.x.searchsorted(x + _RADIUS, side="right")
        if i < j:
            u, v = x - self.x[i:j], y - self.y[i:j]
            dx, dy = self.dx[i:j], self.dy[i:j]
            t = np.clip((u * dx + v * dy) / self.length2[i:j], 0, 1)
            best = float(((u - t * dx) ** 2 + (v - t * dy) ** 2).min())
        if self.points is not None:
            px, py, _ = self.points
            i = px.searchsorted(x - _RADIUS)
            j = px.searchsorted(x + _RADIUS, side="right")
            if i < j:
                best = min(best, float(((px[i:j] - x) ** 2 + (py[i:j] - y) ** 2).min()))
        return best


class CurveHighlight:
    """Share one active trace between cursor selection and independent hover."""

    def __init__(self, diagram: "InteractiveDiagram") -> None:
        self.diagram = diagram
        self.current: pg.PlotDataItem | None = None
        self.layers: tuple[Layer, ...] = ()
        self._segments: dict[pg.PlotDataItem, _Segments] = {}
        self._images: OrderedDict[pg.PlotDataItem, QPixmap] = OrderedDict()

    def invalidate(self) -> None:
        self._segments.clear()
        self._images.clear()
        self.current = None

    def restyled(self, item: pg.PlotDataItem) -> None:
        """Drop only the cached hover stroke. Picking geometry is unchanged."""
        self._images.pop(item, None)

    def _transform(self, item: pg.PlotDataItem) -> QTransform:
        transform: QTransform = item.curve.deviceTransform(
            self.diagram.plot.viewportTransform()
        )
        return transform

    def _bounds(self) -> QRectF:
        d = self.diagram
        rect: QRectF = d.plot.viewportTransform().mapRect(
            d.view.mapRectToScene(d.view.rect())
        )
        return rect

    def pick(self, point: QPointF) -> pg.PlotDataItem | None:
        bounds = self._bounds()
        if not bounds.contains(point):
            return None
        best = None
        distance = _RADIUS**2
        current = float("inf")
        for pair in self.layers:
            for item in pair:
                if item is None or not item.isVisible():
                    continue
                if item not in self._segments:
                    self._segments[item] = _Segments(
                        item, self._transform(item), bounds
                    )
                candidate = self._segments[item].distance2(point.x(), point.y())
                # Only preview a component when it is the sole trace inside
                # the pick radius. Do not alternate near a crossover or zero.
                if (
                    self.diagram.state.sensitivity
                    and best is not None
                    and candidate <= _RADIUS**2
                ):
                    return None
                if item is self.current:
                    current = candidate
                # Stable series order, then primary before secondary on exact ties.
                if candidate < distance or (best is None and candidate == distance):
                    best, distance = item, candidate
        # Resist subpixel jitter at crossings, but allow direct hits on a neighbor.
        if (
            distance > 0.01
            and current <= _RADIUS**2
            and current**0.5 < distance**0.5 + 0.5
        ):
            return self.current
        return best

    def paint(self, painter: QPainter) -> None:
        item = self.current
        if item is None or not item.isVisible():
            return
        if (
            self.diagram.state.sensitivity
            and not self.diagram.inspection.cursor.isChecked()
        ):
            # The preview already draws a full-width focused stroke.
            return
        bounds = self._bounds()
        rect = bounds.toAlignedRect()
        ratio = painter.device().devicePixelRatioF()
        image = self._images.get(item)
        if (
            image is None
            or image.devicePixelRatio() != ratio
            or image.size() != rect.size() * ratio
        ):
            image = QPixmap(rect.size() * ratio)
            image.setDevicePixelRatio(ratio)
            image.fill(Qt.GlobalColor.transparent)
            with QPainter(image) as layer:
                layer.translate(-rect.topLeft())
                layer.setClipRect(bounds)
                layer.setRenderHint(QPainter.RenderHint.Antialiasing)
                self._draw(layer, item, ratio)
            self._images[item] = image
            # Keep recent switches cheap even for densely wrapped phase paths.
            if len(self._images) > 4:
                self._images.popitem(last=False)
        self._images.move_to_end(item)
        painter.drawPixmap(rect.topLeft(), image)

    def _draw(self, painter: QPainter, item: pg.PlotDataItem, ratio: float) -> None:
        transform = self._transform(item)
        if item.opts["pen"] is not None:
            pen = QPen(item.opts["pen"])
            old = pen.widthF()
            # Cosmetic pens and emphasis both use physical pixels.
            width = old + min(1.2 * ratio, 0.75 * old)
            if pen.dashPattern():
                # Qt specifies dash lengths in units of pen width.
                pen.setDashPattern([d * old / width for d in pen.dashPattern()])
                pen.setCapStyle(Qt.PenCapStyle.FlatCap)
            pen.setWidthF(width)
            if pen.brush().style() == Qt.BrushStyle.TexturePattern:
                # The hover path is already mapped to viewport coordinates.
                brush = pen.brush()
                brush.setTransform(brush.transform() * transform)
                pen.setBrush(brush)
            painter.setPen(pen)
            painter.drawPath(transform.map(item.curve.getPath()))
        if item.scatter.isVisible():
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(item.opts["symbolBrush"])
            for x, y, size in zip(*_symbols(item, transform), strict=True):
                radius = float(size) / 2 + 0.6
                painter.drawEllipse(QPointF(x, y), radius, radius)
