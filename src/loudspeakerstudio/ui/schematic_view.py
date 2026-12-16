"""Resolution-independent schematic navigation, independent of the project."""

from math import ceil, floor
from time import monotonic

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFocusEvent,
    QInputDevice,
    QKeyEvent,
    QMouseEvent,
    QNativeGestureEvent,
    QPainter,
    QPen,
    QShowEvent,
    QWheelEvent,
)
from PySide6.QtWidgets import QGraphicsScene, QGraphicsView

from .appearance import DARK, Theme
from .schematic_symbols import GRID

# Beyond every supported layout coordinate, even with a full viewport of margin.
_FAR_EDGE = 2_000_000


class SchematicView(QGraphicsView):
    """Navigate the scene without changing any saved positions."""

    def __init__(self) -> None:
        super().__init__()
        self.setScene(QGraphicsScene(self))
        self.setSceneRect(0, 0, _FAR_EDGE, _FAR_EDGE)
        self.setFrameShape(QGraphicsView.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.NoAnchor)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.NoAnchor)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setAccessibleName("Schematic")
        self.setMouseTracking(True)
        self.theme = DARK
        self._space = False
        self._drag: QPoint | None = None
        self._button = Qt.MouseButton.NoButton
        self._gesture = False
        self._pinch_until = 0.0
        self._pending_center = False

    def start_layout(self, source: QPointF | None = None) -> None:
        """Fix the upper and left scroll limits in scene units for this layout."""
        self.resetTransform()
        bounds = self.scene().itemsBoundingRect()
        self._pending_center = source is None and not self.isVisible()
        if source is not None:
            origin = source - QPointF(3 * GRID, 5 * GRID)
        elif bounds.isEmpty():
            origin = QPointF()
        else:
            origin = bounds.center() - QPointF(
                self.viewport().width() / 2, self.viewport().height() / 2
            )
        # A drawing wider or taller than its initial view may extend beyond
        # the starting corner. Leave room to inspect its outermost strokes.
        left, top = floor(origin.x()), floor(origin.y())
        if not bounds.isEmpty():
            left = min(left, floor(bounds.left() - GRID))
            top = min(top, floor(bounds.top() - GRID))
        # Qt clamps the hidden scrollbars independently at every zoom level.
        self.setSceneRect(left, top, _FAR_EDGE - left, _FAR_EDGE - top)
        self.horizontalScrollBar().setValue(floor(origin.x()))
        self.verticalScrollBar().setValue(floor(origin.y()))

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        # Only the first reveal needs the real splitter dimensions.
        if self._pending_center:
            self.start_layout()

    def apply_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.viewport().update()

    def drawBackground(self, painter: QPainter, rect: QRectF | QRect) -> None:
        painter.fillRect(rect, QColor(self.theme.canvas))
        scale = self.transform().m11()
        step = GRID
        while step * scale < 11:
            step *= 2
        pen = QPen(QColor(self.theme.dots), 1.35 / scale)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawPoints(
            [
                QPointF(x, y)
                for x in range(
                    floor(rect.left() / step) * step, int(rect.right()) + 1, step
                )
                for y in range(
                    floor(rect.top() / step) * step, int(rect.bottom()) + 1, step
                )
            ]
        )

    def zoom(self, position: QPoint, factor: float) -> None:
        """Keep the scene point under the cursor within scrollbar rounding."""
        old = self.transform().m11()
        ratio = max(0.25, min(5.0, old * factor)) / old
        anchor = self.mapToScene(position)
        self.scale(ratio, ratio)
        delta = self.mapFromScene(anchor) - position
        self._pan(-delta)

    def _pan(self, delta: QPoint) -> None:
        # Qt rounds scroll limits to the nearest pixel. Round inward for
        # negative scene coordinates at fractional zoom to avoid overscroll.
        corner = self.transform().map(self.sceneRect().topLeft())
        for bar, shift, minimum in (
            (self.horizontalScrollBar(), delta.x(), corner.x()),
            (self.verticalScrollBar(), delta.y(), corner.y()),
        ):
            bar.setValue(max(ceil(minimum), bar.value() - shift))

    def wheelEvent(self, event: QWheelEvent) -> None:
        event.accept()
        if self._gesture or monotonic() < self._pinch_until or self._drag is not None:
            return
        pixels, angle = event.pixelDelta(), event.angleDelta()
        # Some mouse drivers report both deltas for a conventional detent.
        # Treat continuous, phased or explicitly touchpad input as scrolling.
        detent = angle.y() != 0 and angle.y() % 120 == 0 and not pixels.x()
        if (
            event.phase() != Qt.ScrollPhase.NoScrollPhase
            or event.device().type() == QInputDevice.DeviceType.TouchPad
            or (not pixels.isNull() and not detent)
        ):
            self._pan(pixels if not pixels.isNull() else angle)
        elif angle.y():
            self.zoom(
                event.position().toPoint(), 1.2 ** max(-5, min(5, angle.y() / 120))
            )

    def viewportEvent(self, event: QEvent) -> bool:
        if isinstance(event, QNativeGestureEvent):
            kind = event.gestureType()
            if kind == Qt.NativeGestureType.BeginNativeGesture:
                self._gesture = True
            elif kind == Qt.NativeGestureType.EndNativeGesture:
                self._gesture = False
            elif kind == Qt.NativeGestureType.ZoomNativeGesture:
                # Cover backends sending an isolated pinch or a trailing wheel
                # event without a matching native begin/end pair.
                self._pinch_until = monotonic() + 0.05
                if self._drag is None:
                    self.zoom(event.position().toPoint(), 1 + event.value())
            else:
                return super().viewportEvent(event)
            event.accept()
            return True
        return super().viewportEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Space:
            self._space = True
            if self._drag is None:
                self.viewport().setCursor(Qt.CursorShape.OpenHandCursor)
            event.accept()
        else:
            super().keyPressEvent(event)

    def keyReleaseEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Space:
            if not event.isAutoRepeat():
                self._space = False
                if self._button != Qt.MouseButton.MiddleButton:
                    self._end_pan()
            event.accept()
        else:
            super().keyReleaseEvent(event)

    def _end_pan(self) -> None:
        self._button = Qt.MouseButton.NoButton
        self._drag = None
        if self._space:
            self.viewport().setCursor(Qt.CursorShape.OpenHandCursor)
        else:
            self.viewport().unsetCursor()

    def focusOutEvent(self, event: QFocusEvent) -> None:
        self._space = False
        self._gesture = False
        self._end_pan()
        super().focusOutEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if self._drag is not None:
            event.accept()
            return
        if event.button() == Qt.MouseButton.MiddleButton or (
            self._space and event.button() == Qt.MouseButton.LeftButton
        ):
            self._button = event.button()
            self._drag = event.position().toPoint()
            self.viewport().setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag is not None:
            current = event.position().toPoint()
            self._pan(current - self._drag)
            self._drag = current
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self._drag is not None:
            if event.button() == self._button:
                self._end_pan()
            event.accept()
        else:
            super().mouseReleaseEvent(event)
