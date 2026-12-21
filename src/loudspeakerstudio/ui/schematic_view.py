"""Resolution-independent schematic navigation, independent of the project."""

from bisect import bisect_left, bisect_right
from math import ceil, floor, inf, isfinite, nextafter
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

from loudspeakerstudio.models.schematic import DEFAULT_SOURCE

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
        self._last_fit: tuple[QRectF, QRect, QTransform] | None = None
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
        # Do not scroll away the new source's extra row of label clearance.
        origin = QPointF()
        if source is not None and source != QPointF(*DEFAULT_SOURCE) * GRID:
            origin = source - QPointF(3 * GRID, 5 * GRID)
        left, top = floor(origin.x()), floor(origin.y())
        if not bounds.isEmpty():
            left = min(left, floor(bounds.left() - GRID))
            top = min(top, floor(bounds.top() - GRID))
        self.setSceneRect(left, top, _FAR_EDGE - left, _FAR_EDGE - top)
        if source is None:
            # Start on the first whole pixel inside the drawing. A previous
            # view at the same scale can still have a fractional translation.
            self.setTransform(QTransform.fromScale(DEFAULT_SCALE, DEFAULT_SCALE))
            self.horizontalScrollBar().setValue(ceil(left * DEFAULT_SCALE))
            self.verticalScrollBar().setValue(ceil(top * DEFAULT_SCALE))
        else:
            self._anchor(origin)

    def _anchor(
        self,
        point: QPointF,
        position: QPointF | None = None,
        *,
        allow_margin: bool = False,
        translation: QPointF | None = None,
    ) -> None:
        scale = self.transform().m11()
        target = (
            (point - (position or QPointF()) / scale) * scale
            if translation is None
            else translation
        )
        area = self.sceneRect()
        if allow_margin:
            # Previously saved views may extend above or left of the layout.
            area.setLeft(min(area.left(), target.x() / scale))
            area.setTop(min(area.top(), target.y() / scale))
            self.setSceneRect(area)

        # Qt can classify a near-unit scale as a translation and invert
        # it without scaling. Use the same classification at the boundary.
        unit = QTransform(scale, 0, 0, scale, 0, 0).isIdentity()

        def limit(edge: float) -> float:
            # mapToScene inverts the fractional translation separately from
            # the integer scrollbar. Both it and the combined viewport
            # transform must round inside the editable area.
            value = edge * scale
            if unit:
                return max(edge, value)
            inverse = 1 / scale
            while True:
                scroll = QPointF(value, 0).toPoint().x()
                residual = scroll - value
                mapped = scroll * inverse - residual * inverse
                if mapped >= edge and value * inverse >= edge:
                    return value
                value = nextafter(value, inf)

        target.setX(max(limit(area.left()), target.x()))
        target.setY(max(limit(area.top()), target.y()))
        # Qt scrollbars store integers. Keep the fractional remainder in
        # the absolute transform so the next zoom reads the actual anchor.
        scroll = target.toPoint()
        residual = QPointF(scroll) - target
        transform = QTransform(scale, 0, 0, scale, residual.x(), residual.y())
        if self.transform() != transform:
            self.setTransform(transform)
        self.horizontalScrollBar().setValue(scroll.x())
        self.verticalScrollBar().setValue(scroll.y())

    def view_state(self) -> str:
        """Store logical scene coordinates independent of display density."""
        matrix = self.viewportTransform()
        scale = matrix.m11()
        # Save the exact logical pixel offsets. Dividing by the scale
        # and multiplying on restore loses a bit at some zoom levels.
        return f"offset {-matrix.dx()} {-matrix.dy()} {scale}"

    def restore_view(self, state: str) -> None:
        """Ignore invalid local preferences, keeping the initial view."""
        try:
            offset = state.startswith("offset ")
            x, y, scale = map(float, state.removeprefix("offset ").split())
        except ValueError:
            return
        if not all(isfinite(n) for n in (x, y, scale)) or scale <= 0:
            return
        translation = None
        if offset:
            if not MIN_SCALE <= scale <= MAX_SCALE:
                return
            translation = QPointF(x, y)
            x, y = x / scale, y / scale
        if max(abs(x), abs(y)) > _FAR_EDGE:
            return
        # Preferences store absolute transforms, including pre-7.4-G scales.
        self._set_scale(scale)
        self._anchor(QPointF(x, y), allow_margin=True, translation=translation)

    def resizeEvent(self, event: QResizeEvent) -> None:
        # Qt can perform additional layout passes on show, split or screen
        # change. Retain the current logical corner, including any later pan.
        matrix = self.viewportTransform()
        super().resizeEvent(event)
        if self.viewportTransform() != matrix:
            self._anchor(matrix.inverted()[0].map(QPointF()))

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
        """Keep the scene point under the cursor within scroll limits."""
        self._zoom_at(QPointF(position), self.transform().m11() * factor)

    def zoom_center(self, scale: float) -> None:
        self._zoom_at(QRectF(self.viewport().rect()).center(), scale)

    def fit_content(self, bounds: QRectF) -> None:
        """Fit the reachable edges while keeping the top-left scene point."""
        viewport = self.viewport().rect()
        if bounds.isEmpty() or viewport.isEmpty():
            return
        if self._last_fit == (bounds, viewport, self.viewportTransform()):
            return
        anchor = self.mapToScene(QPoint())
        # Scaling about this corner cannot reveal content above or to its left.
        width = bounds.right() - anchor.x()
        height = bounds.bottom() - anchor.y()
        scale = DEFAULT_SCALE
        if width > 0:
            scale = min(scale, 0.95 * viewport.width() / width)
        if height > 0:
            scale = min(scale, 0.95 * viewport.height() / height)
        if self.transform().m11() != max(MIN_SCALE, scale):
            self._set_scale(scale)
            self._anchor(anchor)
        # Reuse an identical fit without another transform round trip.
        self._last_fit = (QRectF(bounds), viewport, self.viewportTransform())

    def _pan(self, delta: QPoint) -> None:
        # At a limit the old fractional remainder may prevent reaching
        # the edge with an integer scrollbar change alone.
        x, y = self.horizontalScrollBar(), self.verticalScrollBar()
        target = QPoint(x.value(), y.value()) - delta
        corner = self.transform().map(self.sceneRect().topLeft())
        if target.x() < corner.x() or target.y() < corner.y():
            self._anchor(
                self.mapToScene(QPoint()) - QPointF(delta) / self.transform().m11()
            )
        else:
            x.setValue(target.x())
            y.setValue(target.y())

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
