"""Resolution-independent schematic navigation, independent of the project."""

from math import ceil, floor, isfinite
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
    QResizeEvent,
    QTransform,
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

    def start_layout(self, source: QPointF | None = None) -> None:
        """Fix the upper and left scroll limits in scene units for this layout."""
        self.resetTransform()
        bounds = self.scene().itemsBoundingRect()
        # Geometry never depends on splitter size. Keep legacy negative
        # coordinates reachable without centering a completed drawing.
        origin = (
            source - QPointF(3 * GRID, 5 * GRID) if source is not None else QPointF()
        )
        left, top = floor(origin.x()), floor(origin.y())
        if not bounds.isEmpty():
            left = min(left, floor(bounds.left() - GRID))
            top = min(top, floor(bounds.top() - GRID))
        self.setSceneRect(left, top, _FAR_EDGE - left, _FAR_EDGE - top)
        self._anchor(QPointF(left, top) if source is None else origin)

    def _anchor(self, point: QPointF) -> None:
        target = self.transform().map(point)
        corner = self.transform().map(self.sceneRect().topLeft())
        self.horizontalScrollBar().setValue(max(ceil(corner.x()), round(target.x())))
        self.verticalScrollBar().setValue(max(ceil(corner.y()), round(target.y())))

    def view_state(self) -> str:
        """Store logical scene coordinates independent of display density."""
        point = self.mapToScene(QPoint())
        return f"{point.x()} {point.y()} {self.transform().m11()}"

    def restore_view(self, state: str) -> None:
        """Ignore invalid local preferences, keeping the initial view."""
        try:
            x, y, scale = map(float, state.split())
        except ValueError:
            return
        if not all(isfinite(n) for n in (x, y, scale)) or not 0.25 <= scale <= 5:
            return
        if max(abs(x), abs(y)) > _FAR_EDGE:
            return
        self.setTransform(QTransform.fromScale(scale, scale))
        self._anchor(QPointF(x, y))

    def resizeEvent(self, event: QResizeEvent) -> None:
        # Qt can perform additional layout passes on show, split or screen
        # change. Retain the current logical corner, including any later pan.
        point = self.mapToScene(QPoint())
        super().resizeEvent(event)
        self._anchor(point)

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

    def step_selected(self, steps: int) -> bool:
        """Editors may consume physical detents for a single eligible part."""
        return False

    def wheelEvent(self, event: QWheelEvent) -> None:
        event.accept()
        if self._gesture or monotonic() < self._pinch_until or self._drag is not None:
            return
        pixels, angle = event.pixelDelta(), event.angleDelta()
        mods = event.modifiers()
        # Qt maps Command to ControlModifier on macOS. A trackpad can
        # report both deltas, including a coincidental 120 angle.
        if (
            event.phase() != Qt.ScrollPhase.NoScrollPhase
            or event.device().type() == QInputDevice.DeviceType.TouchPad
        ):
            self._pan(pixels if not pixels.isNull() else angle)
            return
        if mods == Qt.KeyboardModifier.ControlModifier and angle.y():
            self.zoom(
                event.position().toPoint(), 1.2 ** max(-5, min(5, angle.y() / 120))
            )
            return
        if mods == Qt.KeyboardModifier.ShiftModifier:
            delta = pixels if not pixels.isNull() else angle
            self._pan(QPoint(delta.x() or delta.y(), 0))
            return
        if mods != Qt.KeyboardModifier.NoModifier:
            return
        # A conventional mouse can include estimated pixels on Cocoa.
        # Reject fractional detents, diagonal input and synthesized events.
        detent = (
            angle.y()
            and angle.y() % 120 == 0
            and not angle.x()
            and not pixels.x()
            and event.device().type() == QInputDevice.DeviceType.Mouse
            and event.source() == Qt.MouseEventSource.MouseEventNotSynthesized
        )
        if (
            detent
            and not self._space
            and not event.buttons()
            and self.step_selected(angle.y() // 120)
        ):
            return
        self._pan(pixels if not pixels.isNull() else angle)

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
