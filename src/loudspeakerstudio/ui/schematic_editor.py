"""Route pin clicks, group gestures and one-shot placement on the canvas."""

from functools import partial
from math import ceil
from typing import TYPE_CHECKING
from uuid import UUID

from PySide6.QtCore import (
    QEvent,
    QPoint,
    QPointF,
    QRect,
    QRectF,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QActionGroup,
    QColor,
    QContextMenuEvent,
    QCursor,
    QFocusEvent,
    QIcon,
    QKeyEvent,
    QMouseEvent,
    QNativeGestureEvent,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QResizeEvent,
    QStaticText,
    QTextOption,
    QTransform,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QHBoxLayout,
    QLineEdit,
    QMenu,
    QSizePolicy,
    QToolButton,
    QWidget,
)

from loudspeakerstudio import models as m
from loudspeakerstudio.application import component_fields, wiring
from loudspeakerstudio.application.schematic import (
    Tool,
    default_angle,
    series_slot,
    toggle_angle,
)
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models.schematic import Point, Target

from .appearance import Theme
from .driver_assignment import AssignmentDialog
from .schematic_preview import Preview, scene_point
from .schematic_symbols import GRID, SymbolItem, symbol_path
from .schematic_view import (
    DEFAULT_SCALE,
    ZOOM_LEVELS,
    SchematicView,
    stepped_scale,
    zoom_percent,
)

if TYPE_CHECKING:
    from .schematic import SchematicCanvas


def _toolbar_path(tool: Tool) -> QPainterPath:
    if tool is not Tool.D:
        return (
            QTransform().rotate(default_angle(tool.value)).map(symbol_path(tool.value))
        )
    # Omit leads and polarity at toolbar scale. The full cone faces right.
    path = QPainterPath()
    path.addRect(0, 4.5, 8, 9)
    path.moveTo(8, 5)
    path.lineTo(22, 0)
    path.lineTo(22, 18)
    path.lineTo(8, 13)
    return path


class _PlacementButton(QToolButton):
    """Keep Qt's implicit mouse grab until release, even outside the button."""

    def __init__(self, view: "EditorView", tool: Tool) -> None:
        super().__init__()
        self.view = view
        self.tool = tool
        self.press: QPoint | None = None
        self.dragged = False
        self.clicked.connect(lambda: view.begin(tool))

    def sizeHint(self) -> QSize:
        return QSize(36, 28)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        width = min(32, self.width() - 4)
        self.setIconSize(QSize(width, round(width * 22 / 32)))

    def mousePressEvent(self, event: QMouseEvent) -> None:
        # The toolbar button owns the mouse grab, including secondary clicks.
        if self.dragged and event.button() == Qt.MouseButton.RightButton:
            if self.view.from_drag:
                self._track(event)
                self.view.rotate_preview()
            event.accept()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self.press = event.position().toPoint()
            self.dragged = False
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if self.dragged and event.button() == Qt.MouseButton.RightButton:
            self.mousePressEvent(event)
            return
        super().mouseDoubleClickEvent(event)

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:
        if self.dragged:
            event.accept()
            return
        super().contextMenuEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self.press is None or not event.buttons() & Qt.MouseButton.LeftButton:
            super().mouseMoveEvent(event)
            return
        pos = event.position().toPoint()
        if not self.dragged:
            if (pos - self.press).manhattanLength() < QApplication.startDragDistance():
                super().mouseMoveEvent(event)
                return
            self.dragged = True
            self.setDown(False)
            self.view.begin(self.tool, from_drag=True)
        if self.view.from_drag:
            self._track(event)

    def _track(self, event: QMouseEvent) -> None:
        viewport = self.view.viewport()
        self.view.pointer = viewport.mapFromGlobal(event.globalPosition().toPoint())
        viewport.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self.dragged and event.button() == Qt.MouseButton.RightButton:
            event.accept()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self.press = None
            if self.dragged:
                # Consume the release even if Escape already cancelled the preview.
                self.dragged = False
                if self.view.from_drag:
                    self._track(event)
                    if self.view.viewport().rect().contains(self.view.pointer):
                        self.view.place()
                    if self.view.from_drag:
                        self.view.cancel()
                return
        super().mouseReleaseEvent(event)


class _ZoomButton(QToolButton):
    """Match the movement buttons when there is room on the row."""

    def sizeHint(self) -> QSize:
        return QSize(28, 28)


class ComponentBar(QWidget):
    """Insertion, navigation and movement controls on one responsive row."""

    @staticmethod
    def _size(button: QToolButton, width: int = 28) -> None:
        button.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        button.setFixedHeight(28)
        button.setMinimumWidth(16)
        button.setMaximumWidth(width)

    def __init__(self, view: "EditorView") -> None:
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(4, 0, 4, 3)
        row.setSpacing(0)
        self.buttons: dict[Tool, QToolButton] = {}
        for tool, name in zip(
            Tool, ("Resistor", "Inductor", "Capacitor", "Ground", "Driver"), strict=True
        ):
            button = _PlacementButton(view, tool)
            button.setAccessibleName(name)
            button.setToolTip(f"{name} ({tool.name})")
            button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            self._size(button, 36)
            button.setCheckable(True)
            row.addWidget(button)
            self.buttons[tool] = button
        row.addStretch(1)
        self.zoom_out = _ZoomButton()
        self.percentage = QToolButton()
        self.zoom_in = _ZoomButton()
        self.fit = _ZoomButton()
        for control, text, tip in (
            (self.zoom_out, "−", "Zoom Out"),
            (self.percentage, "100%", "Reset Zoom to 100%"),
            (self.zoom_in, "+", "Zoom In"),
            (self.fit, "", "Zoom to Fit (F)"),
        ):
            self._size(control)
            control.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            control.setText(text)
            control.setToolTip(tip)
            control.setAccessibleName(tip)
            row.addWidget(control)
        metrics = self.percentage.fontMetrics()
        digits = max(metrics.horizontalAdvance(str(i)) for i in range(10))
        self.percentage.setFixedWidth(3 * digits + metrics.horizontalAdvance("%") + 6)
        self.fit.setIconSize(QSize(16, 16))
        self.zoom_out.clicked.connect(lambda: view.toolbar_zoom(-1))
        self.zoom_in.clicked.connect(lambda: view.toolbar_zoom(1))
        self.percentage.clicked.connect(view.reset_zoom)
        self.fit.clicked.connect(view.zoom_to_fit)
        view.scale_changed.connect(self._show_scale)
        self._show_scale(view.transform().m11())
        row.addSpacing(4)
        self.guides = QToolButton()
        self.guides.setCheckable(True)
        self.guides.setChecked(True)
        self.guides.setAccessibleName("Smart-Guides")
        self.guides.setToolTip("Smart-Guides")
        self.guides.setFixedSize(24, 28)
        self.guides.setIconSize(QSize(18, 18))
        self.guides.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        row.addWidget(self.guides)
        self.modes: dict[bool, QToolButton] = {}
        group = QButtonGroup(self)
        for detach, label in (
            (False, "Keep connections"),
            (True, "Disconnect on move"),
        ):
            mode = QToolButton()
            mode.setObjectName("movementMode")
            mode.setFixedSize(28, 28)
            mode.setIconSize(QSize(16, 16))
            mode.setCheckable(True)
            mode.setAccessibleName(label)
            mode.setToolTip(label + " · Alt/Option temporarily reverses the mode")
            group.addButton(mode)
            self.modes[detach] = mode
            row.addWidget(mode)
        self.modes[view.disconnect_mode].setChecked(True)
        self.modes[True].toggled.connect(view.set_mode)
        view.active.connect(self._check)

    def _show_scale(self, scale: float) -> None:
        percent = zoom_percent(scale)
        label = f"{percent}%"
        if self.percentage.text() != label:
            self.percentage.setText(label)
        self.zoom_out.setEnabled(percent > ZOOM_LEVELS[0])
        self.zoom_in.setEnabled(percent < ZOOM_LEVELS[-1])

    def _check(self, key: str) -> None:
        for tool, button in self.buttons.items():
            button.setChecked(tool.name == key)

    def apply_theme(self, theme: Theme) -> None:
        self.setStyleSheet(
            theme.button_style() + f"QToolButton:checked {{background: {theme.hover};"
            f"border-bottom: 2px solid {theme.symbol_accent};}}"
            f"QToolButton#movementMode:checked {{background: {theme.hover};"
            f"border-bottom: 1px solid {theme.symbol_accent};}}"
        )
        for tool, button in self.buttons.items():
            path = _toolbar_path(tool)
            bounds = path.boundingRect()
            icon = QPixmap(96, 66)
            icon.setDevicePixelRatio(3)
            icon.fill(Qt.GlobalColor.transparent)
            with QPainter(icon) as painter:
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                painter.translate(16, 11)
                scale = min(30 / bounds.width(), 18 / bounds.height())
                painter.scale(scale, scale)
                painter.translate(-bounds.center())
                painter.setPen(QPen(QColor(theme.text), 1.6 / scale))
                painter.drawPath(path)
            button.setIcon(QIcon(icon))
        fit = QPixmap(48, 48)
        fit.setDevicePixelRatio(3)
        fit.fill(Qt.GlobalColor.transparent)
        with QPainter(fit) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.translate(8, 8)
            painter.setPen(QPen(QColor(theme.text), 1.4))
            painter.drawRect(QRectF(-3.5, -2.5, 7, 5))
            for _ in range(4):
                painter.drawLine(-6, -6, -3, -6)
                painter.drawLine(-6, -6, -6, -3)
                painter.rotate(90)
        self.fit.setIcon(QIcon(fit))
        mark = QPixmap(54, 54)
        mark.setDevicePixelRatio(3)
        mark.fill(Qt.GlobalColor.transparent)
        with QPainter(mark) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(QPen(QColor(theme.symbol_accent), 1.3, Qt.PenStyle.DashLine))
            painter.drawLine(1, 11, 17, 11)
            painter.drawLine(7, 1, 7, 17)
            painter.setPen(QPen(QColor(theme.text), 1.4))
            painter.setBrush(QColor(theme.header))
            painter.drawEllipse(QPointF(7, 11), 2.6, 2.6)
        self.guides.setIcon(QIcon(mark))
        for broken, mode in self.modes.items():
            pix = QPixmap(66, 66)
            pix.setDevicePixelRatio(3)
            pix.fill(Qt.GlobalColor.transparent)
            with QPainter(pix) as painter:
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                painter.translate(11, 11)
                painter.rotate(-38)
                pen = QPen(QColor(theme.text), 1.8)
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                painter.setPen(pen)
                for side in (-1, 1):
                    painter.save()
                    painter.scale(side, 1)
                    path = QPainterPath(QPointF(3, -3))
                    path.lineTo(7, -3)
                    path.arcTo(QRectF(4, -3, 6, 6), 90, -180)
                    path.lineTo(3, 3)
                    painter.drawPath(path)
                    painter.restore()
                if broken:
                    painter.drawLine(1, -6, -1, -3)
                    painter.drawLine(1, 3, -1, 6)
                else:
                    painter.drawLine(-5, 0, 5, 0)
            mode.setIcon(QIcon(pix))


class EditorView(SchematicView):
    """Keep transient artwork outside the project and even outside scene items."""

    active = Signal(str)
    rejected = Signal(str)

    def __init__(self, canvas: "SchematicCanvas") -> None:
        super().__init__()
        self.canvas = canvas
        self.failure = ""
        self.feedback_key: tuple[object, ...] = ()
        self.feedback = QStaticText()
        self.feedback.setTextFormat(Qt.TextFormat.PlainText)
        option = QTextOption()
        option.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        self.feedback.setTextOption(option)
        self._expiry = QTimer(self)
        self._expiry.setSingleShot(True)
        self._expiry.timeout.connect(self._clear_failure)
        self.rejected.connect(self._failure)
        self.session: ProjectSession | None = None
        self.stepping = False
        self.series = "E12"
        self.tool: Tool | None = None
        self.from_drag = False
        self.angle = 0
        self.manual_angle = False
        self.origin = QPointF()
        self.pointer = QPoint()
        self.moving: UUID | None = None
        self.press = QPoint()
        self.offset = QPointF()
        self.dragging = False
        self.menu = QMenu(self)
        self.state_group = QActionGroup(self.menu)
        self.wires: set[UUID] = set()
        self.completed_click: QPoint | None = None
        self.before_waypoint: tuple[QPoint, tuple[Point, ...]] | None = None
        self.disconnect_mode = True
        self.start: Target | Point | None = None
        self.open_start = False
        self.offered: wiring.Completion | None = None
        self.hover: Target | SymbolItem | UUID | None = None
        self.via: tuple[Point, ...] = ()
        self.marquee: QPointF | None = None
        self.additive = False
        self.detaching = False

    @property
    def wire_id(self) -> UUID | None:
        return next(iter(self.wires)) if len(self.wires) == 1 else None

    def _failure(self, message: str) -> None:
        self.offered = None
        self.failure = message
        self._expiry.start(8000)
        self.viewport().update()

    def _clear_failure(self) -> None:
        if self.failure:
            self.failure = ""
            self._expiry.stop()
            self.viewport().update()

    def set_mode(self, disconnect: bool) -> None:
        self.disconnect_mode = disconnect
        self.setFocus()

    def origin_point(self) -> Point:
        assert self.start is not None
        return (
            self.start
            if isinstance(self.start, tuple)
            else self.canvas.anchors[self.start][0]
        )

    def begin(self, tool: Tool, *, from_drag: bool = False) -> None:
        """Replace a pending preview without allocating a component."""
        self.cancel()
        self.setFocus()
        self.pointer = self.viewport().mapFromGlobal(QCursor.pos())
        self.wires.clear()
        self.canvas._selection()
        self.tool = tool
        self.from_drag = from_drag
        self.angle = default_angle(tool.value)
        self.active.emit(tool.name)
        self.viewport().update()

    def cancel(self) -> None:
        self._clear_failure()
        self.start = None
        self.offered = None
        self.open_start = False
        self._set_hover(None)
        self.marquee = None
        self.detaching = False
        self.via = ()
        self.before_waypoint = None
        self.tool = None
        self.from_drag = False
        self.angle = 0
        self.manual_angle = False
        self.moving = None
        self.dragging = False
        self.active.emit("")
        self.viewport().update()

    def start_layout(self, source: QPointF | None = None) -> None:
        super().start_layout(source)
        # Reaching overhanging labels must not let successive placements
        # push the original drawing boundary indefinitely to the upper left.
        self.origin = self.sceneRect().topLeft()

    def _navigation_ready(self) -> bool:
        return not (
            self.tool
            or self.start
            or self.moving
            or self.marquee is not None
            or self._drag is not None
            or self._space
            or self._gesture
        )

    def toolbar_zoom(self, steps: int) -> None:
        if self._navigation_ready():
            self._set_hover(None)
            self.zoom_center(stepped_scale(self.transform().m11(), steps))

    def reset_zoom(self) -> None:
        if self._navigation_ready():
            self._set_hover(None)
            if self.transform().m11() != DEFAULT_SCALE:
                anchor = self.viewportTransform().inverted()[0].map(QPointF())
                self._set_scale(DEFAULT_SCALE)
                self._anchor(anchor, allow_margin=True)

    def zoom_to_fit(self) -> None:
        if self._navigation_ready():
            self._set_hover(None)
            self.fit_content(self.canvas.content_bounds())

    def _grid(self) -> Point:
        p = (
            self.mapToScene(self.pointer) - self.offset
            if self.moving
            else self.mapToScene(self.pointer)
        )
        return (
            max(ceil(self.origin.x() / GRID), round(p.x() / GRID)),
            max(ceil(self.origin.y() / GRID), round(p.y() / GRID)),
        )

    def drawForeground(self, painter: QPainter, rect: QRectF | QRect) -> None:
        painter.save()
        try:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            Preview(self, painter).draw()
        finally:
            painter.restore()

    def selected(self) -> set[UUID]:
        return {uid for uid, item in self.canvas.symbols.items() if item.isSelected()}

    def clear_selection(self) -> None:
        self.wires.clear()
        self.canvas._selection()
        self.scene().clearSelection()
        self.viewport().update()

    def moving_kind(self) -> type[m.Component] | None:
        if self.session:
            for c in self.session.project.active_version.circuit.components:
                if c.component_id == self.moving:
                    return type(c)
        return None

    def delta(self) -> Point:
        assert self.moving is not None
        if self.moving in self.wires:
            shift = self.mapToScene(self.pointer) - self.mapToScene(self.press)
            return round(shift.x() / GRID), round(shift.y() / GRID)
        x, y = self._grid()
        p = self.canvas.symbols[self.moving].pos()
        return x - round(p.x() / GRID), y - round(p.y() / GRID)

    def _single_drag(self) -> bool:
        return bool(
            self.moving
            and not self.wires
            and len(self.selected()) == 1
            and self.delta() != (0, 0)
        )

    def moving_angle(self) -> int:
        return next(
            p.rotation
            for p in (*self.canvas.layout_data.parts, *self.canvas.layout_data.grounds)
            if p.owner == self.moving
        )

    def hits(self) -> tuple[wiring.Attachment, ...]:
        """Resolve the same snapped terminal positions for preview and release."""
        # A detached drag resolves contacts inside move(), after the cut.
        if not self.session or self.detaching:
            return ()
        if self.tool:
            ground, angle = self.tool == Tool.G, self.angle
        elif self._single_drag() and self.moving_kind() is not m.ACVoltageSource:
            ground, angle = self.moving_kind() is None, self.moving_angle()
        else:
            return ()
        point = self._grid()
        if max(map(abs, point)) > 90_000:
            return ()
        return wiring.attachments(
            self.session.project.active_version,
            point,
            angle,
            ground,
            self.moving,
        )

    def slot(self) -> wiring.Insertion | None:
        """Resolve a clear series span using the snapped placement and orientation."""
        if not self.session or self.detaching:
            return None
        if self.tool:
            kind, angle = self.tool.value, self.angle
        elif self._single_drag():
            kind = self.moving_kind()
            angle = self.moving_angle()
        else:
            return None
        slot = series_slot(
            self.session.project.active_version, kind, self._grid(), angle, self.moving
        )
        if self.tool and self.manual_angle and slot and slot.rotation != angle:
            return None
        return slot

    def rotate_preview(self) -> None:
        """Turn the displayed orientation, including an auto-aligned series preview."""
        if self.tool is None:
            return
        slot = self.slot()
        self.angle = toggle_angle(
            self.tool.value, slot.rotation if slot else self.angle
        )
        self.manual_angle = True
        self.viewport().update()

    def place(self) -> None:
        """Click, keyboard and drag placement share this one transaction."""
        if self.tool is None or self.session is None:
            return
        # Modal focus changes clear the transient preview. Retain its exact
        # placement and reject a stale choice if the document has changed.
        tool, point, angle = self.tool, self._grid(), self.angle
        series, direct = self.slot() is not None, bool(self.hits())
        project = self.session.project
        driver_id = None
        create = False
        if tool is Tool.D:
            if proposed := component_fields.proposal(project):
                driver_id = proposed.driver_id
            else:
                dialog = AssignmentDialog(self, project)
                try:
                    if not dialog.exec() or self.session.project is not project:
                        self.cancel()
                        return
                    driver_id = dialog.driver_id
                    create = driver_id is None
                finally:
                    dialog.deleteLater()
        try:
            uid = self.session.place_symbol(
                tool,
                point,
                angle,
                series=series,
                direct=direct,
                driver_id=driver_id,
                create_driver=create,
            )
        except ValueError as exc:
            self.rejected.emit(str(exc))
            return
        self.cancel()
        self.clear_selection()
        self.canvas.symbols[uid].setSelected(True)

    def _pin(self) -> Target | None:
        distances = {}
        scale = self.transform().m11()
        for t in self.canvas.targets_at(self.pointer):
            d = (
                self.mapFromScene(self.canvas.targets[t]) - self.pointer
            ).manhattanLength()
            radius = 6 if t.role == "ground" else 10
            if d <= min(radius, (8 if t.role == "ground" else 14) * scale):
                distances[t] = d
        if not distances:
            return None
        nearest = [t for t, d in distances.items() if d == min(distances.values())]
        # Refuse a pin or junction sitting on a different conductor.
        p = self.canvas.anchors[nearest[0]][0]
        if any(
            r.start not in nearest and r.end not in nearest
            for r, _ in self.canvas.grid.hits(p)
        ):
            raise ValueError("Overlapping connections. Choose a separate point.")
        if len(nearest) > 1:
            if (
                len({self.canvas.anchors[t] for t in nearest}) == 1
                and self.canvas.anchors[nearest[0]][1] is not None
            ):
                return next((t for t in nearest if t.role == "junction"), nearest[0])
            raise ValueError("Overlapping connections. Choose a separate point.")
        return nearest[0]

    def _wire(self, point: Point) -> UUID | None:
        hits = self.canvas.grid.hits(point)
        if len(hits) > 1:
            raise ValueError("Choose one wire away from the crossing.")
        if hits:
            route, i = hits[0]
            a, b = wiring.points(route, self.canvas.anchors)[i : i + 2]
            gap = self.mapFromScene(scene_point(point)) - self.pointer
            if abs(gap.x() if a[0] == b[0] else gap.y()) <= 5:
                return route.route_id
        return None

    def destination(self) -> tuple[Point, Target | Point | None]:
        pin = self._pin()
        if pin:
            return self.canvas.anchors[pin][0], pin
        p = self.canvas.snapped(self.pointer)
        return p, p if self._wire(p) else None

    def suggestion(self, path: tuple[Point, ...]) -> wiring.Completion | None:
        """Only offer an unobstructed view of an actual, validated target."""
        if (
            self.start is None
            or not self.session
            or self.failure
            or not self.canvas.is_current(self.session.project)
            or not self.canvas.tools.guides.isChecked()
            or self._space
            or self._gesture
            or self._drag is not None
            or not self.viewport().rect().contains(self.pointer)
        ):
            return None
        offer = wiring.completion(
            self.canvas.grid, self.start, path, open_start=self.open_start
        )
        if offer and self.viewport().rect().contains(
            self.mapFromScene(self.canvas.targets[offer.end])
        ):
            return offer
        return None

    def _complete(self) -> None:
        """Never substitute a new suggestion for the one the user saw."""
        shown = self.offered
        if not shown or not self.session or not self.start:
            return
        self.offered = None
        self.viewport().update()
        try:
            point, end = self.destination()
            if end is not None:
                return
            path = wiring.orthogonal((self.origin_point(), *self.via, point))
            if self.suggestion(path) != shown:
                return
            self.session.connect_wire(
                shown.start, shown.end, shown.via, open_start=shown.open_start
            )
        except ValueError as exc:
            self.rejected.emit(str(exc))
            return
        self.cancel()

    def _route(self) -> None:
        assert self.start is not None
        if not self.session:
            return
        point, end = self.destination()
        if end is None:
            path = wiring.orthogonal((self.origin_point(), *self.via, point))
            self.before_waypoint = self.pointer, self.via
            self.offered = None
            self.via = path[1:]
        else:
            self.session.connect_wire(
                self.start, end, self.via, open_start=self.open_start
            )
            self.cancel()

    def _delete(self) -> None:
        if not self.session:
            return
        selection = self.selected()
        try:
            if selection or self.wires:
                self.session.delete_selection(selection, self.wires)
        except ValueError as exc:
            self.rejected.emit(str(exc))

    def _rotate(self, uid: UUID) -> None:
        if self.session:
            try:
                self.session.transform_symbol(uid)
            except ValueError as exc:
                self.rejected.emit(str(exc))

    def _move_start(self, uid: UUID, modifiers: Qt.KeyboardModifier) -> None:
        self.moving = uid
        self.press = self.pointer
        self.offset = (
            QPointF()
            if uid in self.wires
            else self.mapToScene(self.press) - self.canvas.symbols[uid].pos()
        )
        self.detaching = self.disconnect_mode ^ bool(
            modifiers & Qt.KeyboardModifier.AltModifier
        )
        self.setFocus()
        self.viewport().update()

    def _finish_move(self) -> None:
        try:
            if (
                self.session
                and self.dragging
                and self.viewport().rect().contains(self.pointer)
            ):
                self.session.move_symbols(
                    self.selected(),
                    self.delta(),
                    disconnect=self.detaching,
                    wire_ids=self.wires,
                    direct=bool(self.hits()),
                    series=self.slot() is not None,
                )
        except ValueError as exc:
            self.cancel()
            self.rejected.emit(str(exc))
            return
        self.cancel()

    def _invert(self, uid: UUID) -> None:
        if self.session is None:
            return
        version = self.session.project.active_version
        part = component_fields.component(version, uid)
        if isinstance(part, m.DriverElement):
            normal = version.element_polarity(part) is m.Polarity.NORMAL
            self.session.set_component_polarity(
                uid, m.Polarity.INVERTED if normal else m.Polarity.NORMAL
            )

    def _menu(self, uid: UUID | None, pos: QPoint) -> None:
        self.menu.clear()
        selected = self.selected()
        self.menu.addAction("Zoom to Fit", self.zoom_to_fit)
        if self.wires or uid:
            self.menu.addSeparator()
        if self.wires:
            self.menu.addAction(
                "Delete wire" if not selected and len(self.wires) == 1 else "Delete",
                self._delete,
            )
        elif uid:
            if len(selected) == 1:
                self.menu.addAction("Rotate", lambda: self._rotate(uid))
                if self.session:
                    v = self.session.project.active_version
                    part = next(
                        (p for p in v.circuit.components if p.component_id == uid), None
                    )
                    if isinstance(part, (m.Resistor, m.Inductor, m.Capacitor)):
                        self.menu.addSeparator()
                        for state in m.ComponentState:
                            entry = self.menu.addAction(state.value)
                            self.state_group.addAction(entry)
                            entry.setCheckable(True)
                            entry.setChecked(part.state is state)
                            entry.triggered.connect(
                                partial(self.session.set_component_state, uid, state)
                            )
                    driver = next(
                        (
                            c
                            for c in v.circuit.components
                            if c.component_id == uid and isinstance(c, m.DriverElement)
                        ),
                        None,
                    )
                    if driver:
                        action = self.menu.addAction(
                            "Invert", lambda: self._invert(uid)
                        )
                        action.setCheckable(True)
                        action.setChecked(
                            v.element_polarity(driver) is m.Polarity.INVERTED
                        )
            if any(not self.canvas.symbols[t].protected for t in selected):
                if len(selected) == 1:
                    self.menu.addSeparator()
                self.menu.addAction("Delete", self._delete)
        self.menu.popup(self.viewport().mapToGlobal(pos))

    def _keyboard_menu(self) -> None:
        if self.tool or self.start or self.moving or self.marquee is not None:
            return
        uid = next(iter(self.selected()), None)
        self._menu(
            uid,
            self.mapFromScene(self.canvas.symbols[uid].pos()) if uid else self.pointer,
        )

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:
        if event.reason() == QContextMenuEvent.Reason.Keyboard:
            self._keyboard_menu()
        event.accept()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        if key == Qt.Key.Key_Escape:
            if not (self.tool or self.moving or self.start or self.marquee is not None):
                self.clear_selection()
            self.cancel()
            return
        if self.from_drag:
            return
        if self.start and key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if not event.isAutoRepeat() and event.modifiers() in (
                Qt.KeyboardModifier.NoModifier,
                Qt.KeyboardModifier.KeypadModifier,
            ):
                self._complete()
            return
        if key == Qt.Key.Key_Space:
            self._set_hover(None)
            if self.moving or self.marquee is not None:
                self.cancel()
        if key == Qt.Key.Key_Alt and self.moving:
            self.detaching = not self.disconnect_mode
            self.viewport().update()
            return
        if self.hasFocus() and not event.isAutoRepeat():
            if (
                key == Qt.Key.Key_F
                and event.modifiers() == Qt.KeyboardModifier.NoModifier
            ):
                self.zoom_to_fit()
                return
            if (
                key == Qt.Key.Key_0
                and event.modifiers() == Qt.KeyboardModifier.ControlModifier
            ):
                self.reset_zoom()
                return
        if self._drag is None and not self._space:
            if key == Qt.Key.Key_Menu or (
                key == Qt.Key.Key_F10
                and event.modifiers() == Qt.KeyboardModifier.ShiftModifier
            ):
                self._keyboard_menu()
                return
            if event.modifiers() == Qt.KeyboardModifier.NoModifier:
                for tool in Tool:
                    if key == ord(tool.name):
                        if not event.isAutoRepeat():
                            self.begin(tool)
                        return
                if key in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
                    if not (
                        event.isAutoRepeat()
                        or self.tool
                        or self.moving
                        or self.start
                        or self.marquee is not None
                    ):
                        self._delete()
                    return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Alt and self.moving:
            self.detaching = self.disconnect_mode
            self.viewport().update()
        super().keyReleaseEvent(event)

    def rectangle(self) -> QRectF:
        assert self.marquee is not None
        return QRectF(self.marquee, self.mapToScene(self.pointer)).normalized()

    def _hit(self, right: bool = False) -> Target | SymbolItem | UUID | None:
        """Use one priority order for idle feedback and primary clicks."""
        if not right and (pin := self._pin()):
            return pin
        for item in self.items(self.pointer):
            if isinstance(item, SymbolItem):
                return item
        return self._wire(self.canvas.snapped(self.pointer))

    def _set_hover(self, hit: Target | SymbolItem | UUID | None) -> None:
        previous = self.hover
        if hit == previous:
            return
        self.hover = hit
        for obj in (previous, hit):
            if isinstance(obj, UUID):
                self.canvas.style_wire(obj)
            elif isinstance(obj, SymbolItem):
                obj.set_hovered(obj is hit)
            elif isinstance(obj, Target):
                point = self.mapFromScene(self.canvas.targets[obj])
                # Include the cosmetic minimum at low zoom and the scaled ring.
                radius = ceil(max(8, 6 * self.transform().m11()))
                self.viewport().update(
                    QRect(point, QSize(1, 1)).adjusted(-radius, -radius, radius, radius)
                )

    def refresh_hover(self) -> None:
        try:
            self._set_hover(self._hit())
        except ValueError:
            # A click reports the ambiguity. Do not suggest a single target.
            self._set_hover(None)

    def _press(self, event: QMouseEvent) -> None:
        right = event.button() == Qt.MouseButton.RightButton
        if self.moving or self.marquee is not None:
            return
        if self.tool:
            if right:
                self.rotate_preview()
            else:
                self.place()
            return
        if self.start:
            if right:
                self._complete()
            else:
                self._route()
            return
        hit = self._hit(right)
        if isinstance(hit, Target):
            self.clear_selection()
            self.start = hit
            return
        shift = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        if isinstance(hit, SymbolItem):
            uid = UUID(str(hit.data(0)))
            if shift and not right:
                hit.setSelected(not hit.isSelected())
                return
            if not hit.isSelected():
                self.clear_selection()
                hit.setSelected(True)
            if right:
                self._menu(uid, self.pointer)
            else:
                self._move_start(uid, event.modifiers())
            return
        if hit:
            wire = hit
            if shift and not right:
                self.wires.symmetric_difference_update({wire})
            else:
                if wire not in self.wires:
                    self.clear_selection()
                    self.wires.add(wire)
                if right:
                    self._menu(None, self.pointer)
                else:
                    self._move_start(wire, event.modifiers())
            self.canvas._selection()
        elif right:
            self._menu(None, self.pointer)
        else:
            self.marquee = self.mapToScene(self.pointer)
            self.additive = shift

    def mousePressEvent(self, event: QMouseEvent) -> None:
        self._clear_failure()
        self.pointer = event.position().toPoint()
        if (
            self._drag is not None
            or self._space
            or event.button() == Qt.MouseButton.MiddleButton
        ):
            if self.moving or self.marquee is not None:
                self.cancel()
            self._set_hover(None)
            super().mousePressEvent(event)
            return
        if self.from_drag:
            if event.button() == Qt.MouseButton.RightButton:
                self.rotate_preview()
            return
        if self._gesture or event.button() not in (
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.RightButton,
        ):
            return
        self._set_hover(None)
        try:
            completing = self.tool is not None or self.start is not None
            self.completed_click = None
            self.before_waypoint = None
            self._press(event)
            if completing and self.tool is None and self.start is None:
                self.completed_click = self.pointer
        except ValueError as exc:
            self.rejected.emit(str(exc))
        self.viewport().update()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.RightButton:
            self.mousePressEvent(event)
            return
        if (
            event.button() != Qt.MouseButton.LeftButton
            or self._space
            or self._drag is not None
            or self._gesture
            or self.tool
            or self.moving
            or self.marquee is not None
        ):
            return
        self.pointer = event.position().toPoint()
        self._set_hover(None)
        try:
            # The first press of a native double-click may already have
            # committed a tap or placement. Never restart on that same click.
            if (
                self.completed_click is not None
                and (self.completed_click - self.pointer).manhattanLength()
                <= QApplication.styleHints().mouseDoubleClickDistance()
            ):
                self.completed_click = None
                return
            point, end = self.destination()
            if end is None:
                # A miss just outside a pin's hit radius can still snap to
                # that occupied grid point, especially when zoomed in.
                if not wiring.empty_point(
                    self.canvas.layout_data, self.canvas.anchors, point
                ) or any(
                    isinstance(i, SymbolItem) or isinstance(i.parentItem(), SymbolItem)
                    for i in self.items(self.pointer)
                ):
                    raise ValueError("Choose an empty grid point.")
            if self.start is not None:
                if end is None and self.session:
                    # Qt delivers a first press before the double-click. It
                    # may snap across a grid boundary from the second press.
                    via = self.via
                    if self.before_waypoint:
                        first, previous = self.before_waypoint
                        if (
                            (first - self.pointer).manhattanLength()
                            <= QApplication.styleHints().mouseDoubleClickDistance()
                        ):
                            via = previous
                    self.session.connect_wire(
                        self.start,
                        point,
                        via,
                        open_start=self.open_start,
                        open_end=True,
                    )
                    self.cancel()
                    self.completed_click = self.pointer
            elif self.session and (end is None or isinstance(end, tuple)):
                self.clear_selection()
                self.open_start = end is None
                self.start = point
        except ValueError as exc:
            self.rejected.emit(str(exc))
        self.viewport().update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        self._clear_failure()
        if (
            self.offered
            and self.canvas.snapped(event.position().toPoint()) != self.offered.via[-1]
        ):
            self.offered = None
        self.pointer = event.position().toPoint()
        if self.moving:
            if event.modifiers() & Qt.KeyboardModifier.AltModifier:
                self.detaching = not self.disconnect_mode
            if (
                self.pointer - self.press
            ).manhattanLength() >= QApplication.startDragDistance():
                self.dragging = True
        elif self.marquee is None:
            super().mouseMoveEvent(event)
            if not (self.start or self.tool or self._drag or self._space):
                self.refresh_hover()
                return
        self.viewport().update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self.pointer = event.position().toPoint()
        if event.button() == Qt.MouseButton.LeftButton and self._drag is None:
            if self.moving:
                self._finish_move()
            elif self.marquee is not None:
                rect = self.rectangle()
                if not self.additive:
                    self.clear_selection()
                for route in self.canvas.layout_data.routes:
                    if all(
                        rect.contains(scene_point(p))
                        for p in wiring.points(route, self.canvas.anchors)
                    ):
                        self.wires.add(route.route_id)
                self.canvas._selection()
                for item in self.canvas.symbols.values():
                    if rect.contains(item.sceneBoundingRect()):
                        item.setSelected(True)
                self.cancel()
            return
        super().mouseReleaseEvent(event)

    def step_selected(self, steps: int) -> bool:
        if (
            self.session is None
            or self.tool
            or self.start
            or self.moving
            or self.dragging
            or self.marquee is not None
            or self.wires
        ):
            return False
        focused = QApplication.focusWidget()
        if isinstance(focused, QLineEdit) and focused.isModified():
            return False
        owners = self.selected()
        if len(owners) != 1:
            return False
        owner = next(iter(owners))
        version = self.session.project.active_version
        if not any(
            c.component_id == owner and isinstance(c, component_fields.PASSIVES)
            for c in version.circuit.components
        ):
            return False
        try:
            self.stepping = True
            self.session.step_component(owner, self.series, steps)
        except ValueError as exc:
            self.rejected.emit(str(exc))
        finally:
            self.stepping = False
        return True

    def wheelEvent(self, event: QWheelEvent) -> None:
        if self.moving or self.marquee is not None:
            event.accept()
            return
        self._set_hover(None)
        self.pointer = event.position().toPoint()
        super().wheelEvent(event)
        self.viewport().update()

    def viewportEvent(self, event: QEvent) -> bool:
        if isinstance(event, QNativeGestureEvent) and (
            self.moving or self.marquee is not None or self.from_drag
        ):
            event.accept()
            return True
        if event.type() == QEvent.Type.Leave:
            self._set_hover(None)
            if self.tool or self.start:
                self.offered = None
                self.pointer = QPoint(-1, -1)
            self.viewport().update()
        return super().viewportEvent(event)

    def focusOutEvent(self, event: QFocusEvent) -> None:
        self.cancel()
        super().focusOutEvent(event)
