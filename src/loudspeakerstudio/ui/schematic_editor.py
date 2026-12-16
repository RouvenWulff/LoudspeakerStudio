"""One-shot placement and symbol manipulation on the navigable canvas."""

from math import ceil
from typing import TYPE_CHECKING
from uuid import UUID

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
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
    QTransform,
    QWheelEvent,
)
from PySide6.QtWidgets import QApplication, QHBoxLayout, QMenu, QToolButton, QWidget

from loudspeakerstudio.application.schematic import Tool, default_angle, toggle_angle
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models.schematic import Point

from .appearance import Theme
from .schematic_symbols import GRID, SymbolItem, symbol_path
from .schematic_view import SchematicView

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

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.press = event.position().toPoint()
            self.dragged = False
        super().mousePressEvent(event)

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


class ComponentBar(QWidget):
    """Five keyboard-accessible insertion tools drawn from the scene paths."""

    def __init__(self, view: "EditorView") -> None:
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(8, 0, 6, 3)
        row.setSpacing(2)
        self.buttons: dict[Tool, QToolButton] = {}
        for tool, name in zip(
            Tool, ("Resistor", "Inductor", "Capacitor", "Ground", "Driver"), strict=True
        ):
            button = _PlacementButton(view, tool)
            button.setAccessibleName(name)
            button.setToolTip(f"{name} ({tool.name})")
            button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            button.setIconSize(QSize(32, 22))
            button.setFixedSize(40, 28)
            button.setCheckable(True)
            row.addWidget(button)
            self.buttons[tool] = button
        row.addStretch()
        view.active.connect(self._check)

    def _check(self, key: str) -> None:
        for tool, button in self.buttons.items():
            button.setChecked(tool.name == key)

    def apply_theme(self, theme: Theme) -> None:
        self.setStyleSheet(
            theme.button_style() + f"QToolButton:checked {{background: {theme.hover};"
            f"border-bottom: 2px solid {theme.accent};}}"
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


class EditorView(SchematicView):
    """Keep transient artwork outside the project and even outside scene items."""

    active = Signal(str)
    rejected = Signal(str)

    def __init__(self, canvas: "SchematicCanvas") -> None:
        super().__init__()
        self.canvas = canvas
        self.session: ProjectSession | None = None
        self.tool: Tool | None = None
        self.from_drag = False
        self.angle = 0
        self.origin = QPointF()
        self.pointer = QPoint()
        self.moving: UUID | None = None
        self.press = QPoint()
        self.offset = QPointF()
        self.dragging = False
        self.menu = QMenu(self)

    def begin(self, tool: Tool, *, from_drag: bool = False) -> None:
        """Replace a pending preview without allocating a component."""
        self.cancel()
        self.setFocus()
        self.pointer = self.viewport().mapFromGlobal(QCursor.pos())
        self.tool = tool
        self.from_drag = from_drag
        self.angle = default_angle(tool.value)
        self.active.emit(tool.name)
        self.viewport().update()

    def cancel(self) -> None:
        self.tool = None
        self.from_drag = False
        self.angle = 0
        self.moving = None
        self.dragging = False
        self.active.emit("")
        self.viewport().update()

    def start_layout(self, source: QPointF | None = None) -> None:
        super().start_layout(source)
        # Reaching overhanging labels must not let successive placements
        # push the original drawing boundary indefinitely to the upper left.
        self.origin = self.sceneRect().topLeft()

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
        path: QPainterPath
        if self.tool and self.viewport().rect().contains(self.pointer):
            path = QTransform().rotate(self.angle).map(symbol_path(self.tool.value))
        elif self.dragging and self.moving:
            path = self.canvas.symbols[self.moving].path()
        else:
            return
        x, y = self._grid()
        painter.save()
        painter.translate(x * GRID, y * GRID)
        painter.setPen(QPen(QColor(self.theme.accent_hover), 2.1))
        painter.drawPath(path)
        painter.restore()

    def place(self) -> None:
        """Confirm the current snapped preview through one session edit."""
        if self.tool is None or self.session is None:
            return
        try:
            uid = self.session.place_symbol(self.tool, self._grid(), self.angle)
        except ValueError as exc:
            self.rejected.emit(str(exc))
            return
        self.cancel()
        self.scene().clearSelection()
        self.canvas.symbols[uid].setSelected(True)

    def _selected(self) -> UUID | None:
        return next(
            (uid for uid, item in self.canvas.symbols.items() if item.isSelected()),
            None,
        )

    def _select(self, pos: QPoint) -> UUID | None:
        self.scene().clearSelection()
        for item in self.items(pos):
            if isinstance(item, SymbolItem):
                uid = UUID(str(item.data(0)))
                # Leave exact lead ends available for direct wiring.
                if any(
                    t.owner == uid
                    and (self.mapFromScene(p) - pos).manhattanLength()
                    <= min(6, 12 * self.transform().m11())
                    for t, p in self.canvas.targets.items()
                ):
                    return None
                item.setSelected(True)
                return uid
        return None

    def _edit(
        self, uid: UUID, *, delete: bool = False, point: Point | None = None
    ) -> None:
        if self.session is None or uid not in self.canvas.symbols:
            return
        try:
            if delete:
                if not self.canvas.symbols[uid].protected:
                    self.session.delete_symbol(uid)
            else:
                self.session.transform_symbol(uid, point)
        except ValueError as exc:
            self.rejected.emit(str(exc))

    def _menu(self, uid: UUID, pos: QPoint) -> None:
        self.menu.clear()
        self.menu.addAction("Rotate 90°", lambda: self._edit(uid))
        if not self.canvas.symbols[uid].protected:
            self.menu.addAction("Delete", lambda: self._edit(uid, delete=True))
        self.menu.popup(self.viewport().mapToGlobal(pos))

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:
        # Mouse secondary presses are handled once, including preview rotation.
        if event.reason() == QContextMenuEvent.Reason.Keyboard and not self.tool:
            uid = self._selected()
            if uid:
                self._menu(uid, self.mapFromScene(self.canvas.symbols[uid].pos()))
        event.accept()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        if key == Qt.Key.Key_Space and self.moving:
            self.cancel()
        if key == Qt.Key.Key_Escape:
            self.cancel()
            return
        if self.from_drag:
            return
        if self._drag is None and not self._space and not self.moving:
            uid = self._selected()
            if (
                uid
                and not self.tool
                and (
                    key == Qt.Key.Key_Menu
                    or (
                        key == Qt.Key.Key_F10
                        and event.modifiers() == Qt.KeyboardModifier.ShiftModifier
                    )
                )
            ):
                self._menu(uid, self.mapFromScene(self.canvas.symbols[uid].pos()))
                return
            if event.modifiers() == Qt.KeyboardModifier.NoModifier:
                for tool in Tool:
                    if key == ord(tool.name):
                        if not event.isAutoRepeat():
                            self.begin(tool)
                        return
                if (
                    uid
                    and not self.tool
                    and key in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace)
                ):
                    if not event.isAutoRepeat():
                        self._edit(uid, delete=True)
                    return
        super().keyPressEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        button = event.button()
        self.pointer = event.position().toPoint()
        if (
            self._drag is not None
            or self._space
            or button == Qt.MouseButton.MiddleButton
        ):
            if self.moving:
                self.cancel()
            super().mousePressEvent(event)
            return
        if self._gesture or self.moving:
            return
        if self.tool:
            if button == Qt.MouseButton.RightButton:
                self.angle = toggle_angle(self.tool.value, self.angle)
                self.viewport().update()
            elif button == Qt.MouseButton.LeftButton:
                self.place()
            return
        if button not in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton):
            return
        selected = self._select(self.pointer)
        if selected:
            if button == Qt.MouseButton.RightButton:
                self._menu(selected, self.pointer)
            else:
                self.moving = selected
                self.press = self.pointer
                self.offset = (
                    self.mapToScene(self.press) - self.canvas.symbols[selected].pos()
                )

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        # Keep rapid secondary clicks in the same quarter-turn workflow.
        self.mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        self.pointer = event.position().toPoint()
        if self.moving:
            if (
                self.pointer - self.press
            ).manhattanLength() >= QApplication.startDragDistance():
                self.dragging = True
        else:
            super().mouseMoveEvent(event)
        if self.tool or self.moving:
            self.viewport().update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self.moving and event.button() == Qt.MouseButton.LeftButton:
            self.pointer = event.position().toPoint()
            uid, point, commit = self.moving, self._grid(), self.dragging
            self.cancel()
            if commit and self.viewport().rect().contains(self.pointer):
                self._edit(uid, point=point)
        else:
            super().mouseReleaseEvent(event)

    def wheelEvent(self, event: QWheelEvent) -> None:
        if self.moving:
            self.cancel()
        self.pointer = event.position().toPoint()
        super().wheelEvent(event)
        if self.tool:
            self.viewport().update()

    def viewportEvent(self, event: QEvent) -> bool:
        if isinstance(event, QNativeGestureEvent) and self.moving:
            self.cancel()
        if event.type() == QEvent.Type.Leave and self.tool:
            self.pointer = QPoint(-1, -1)
            self.viewport().update()
        return super().viewportEvent(event)

    def focusOutEvent(self, event: QFocusEvent) -> None:
        self.cancel()
        super().focusOutEvent(event)
