"""Resolution-independent schematic navigation, independent of the project."""

from bisect import bisect_left, bisect_right
from math import ceil, floor, isfinite
from time import monotonic

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, Qt, Signal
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
DEFAULT_SCALE = 0.90
ZOOM_LEVELS: tuple[int, ...] = (
    *range(25, 50, 5),
    *range(50, 150, 10),
    *range(150, 200, 25),
    *range(200, 501, 50),
)
MIN_SCALE = DEFAULT_SCALE * ZOOM_LEVELS[0] / 100
MAX_SCALE = DEFAULT_SCALE * ZOOM_LEVELS[-1] / 100


def zoom_percent(scale: float) -> int:
    """Use the same whole percentage for display, stepping and button limits."""
    return round(scale / DEFAULT_SCALE * 100)


def stepped_scale(scale: float, steps: int) -> float:
    """Skip the displayed level even if a continuous gesture stopped just short."""
    percent = zoom_percent(scale)
    if steps > 0 and percent < ZOOM_LEVELS[-1]:
        index = bisect_right(ZOOM_LEVELS, percent) + steps - 1
    elif steps < 0 and percent > ZOOM_LEVELS[0]:
        index = bisect_left(ZOOM_LEVELS, percent) + steps
    else:
        return scale
    level = ZOOM_LEVELS[max(0, min(index, len(ZOOM_LEVELS) - 1))]
    return DEFAULT_SCALE * level / 100


class SchematicView(QGraphicsView):
    """Navigate the scene without changing any saved positions."""

    scale_changed = Signal(float)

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
        self._set_scale(DEFAULT_SCALE)

    def start_layout(self, source: QPointF | None = None) -> None:
        """Fix the upper and left scroll limits in scene units for this layout."""
        self._set_scale(DEFAULT_SCALE)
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

    def _anchor(
        self,
        point: QPointF,
        position: QPointF | None = None,
        *,
        allow_margin: bool = False,
    ) -> None:
        target = (self.transform().map(point) - (position or QPointF())).toPoint()
        area = self.sceneRect()
        corner = self.transform().map(area.topLeft())
        if allow_margin and (target.x() < corner.x() or target.y() < corner.y()):
            # A centered view can extend above or left of the editable origin.
            # Half a device-independent pixel keeps inward rounding stable
            # after saving and restoring a fractional transform.
            scale = self.transform().m11()
            if target.x() < corner.x():
                area.setLeft((target.x() - 0.5) / scale)
            if target.y() < corner.y():
                area.setTop((target.y() - 0.5) / scale)
            self.setSceneRect(area)
            corner = self.transform().map(area.topLeft())
        self.horizontalScrollBar().setValue(max(ceil(corner.x()), target.x()))
        self.verticalScrollBar().setValue(max(ceil(corner.y()), target.y()))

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
        if not all(isfinite(n) for n in (x, y, scale)) or scale <= 0:
            return
        if max(abs(x), abs(y)) > _FAR_EDGE:
            return
        # Preferences store absolute transforms, including pre-7.4-G scales.
        self._set_scale(scale)
        self._anchor(QPointF(x, y), allow_margin=True)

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

    def _set_scale(self, scale: float) -> None:
        scale = max(MIN_SCALE, min(MAX_SCALE, scale))
        if self.transform().m11() != scale:
            self.setTransform(QTransform.fromScale(scale, scale))
            self.scale_changed.emit(scale)

    def _zoom_at(self, position: QPointF, scale: float) -> None:
        anchor = self.viewportTransform().inverted()[0].map(position)
        self._set_scale(scale)
        self._anchor(anchor, position)

    def zoom(self, position: QPoint, factor: float) -> None:
        """Keep the scene point under the cursor within scrollbar rounding."""
        self._zoom_at(QPointF(position), self.transform().m11() * factor)

    def zoom_center(self, scale: float) -> None:
        self._zoom_at(QRectF(self.viewport().rect()).center(), scale)

    def fit_content(self, bounds: QRectF) -> None:
        """Center once, leaving 5% on each side of the limiting dimension."""
        viewport = QRectF(self.viewport().rect())
        if bounds.isEmpty() or viewport.isEmpty():
            return
        scale = min(
            DEFAULT_SCALE,
            0.9 * viewport.width() / bounds.width(),
            0.9 * viewport.height() / bounds.height(),
        )
        self._set_scale(scale)
        self._anchor(bounds.center(), viewport.center(), allow_margin=True)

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
            # Honor batched detents and the existing five-detent event cap.
            count = max(1, min(5, abs(angle.y()) // 120))
            steps = count if angle.y() > 0 else -count
            self._zoom_at(
                event.position(), stepped_scale(self.transform().m11(), steps)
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
