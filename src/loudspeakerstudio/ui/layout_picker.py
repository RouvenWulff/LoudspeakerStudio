"""Graphical Crossover layout choices shared by the toolbar and View menu."""

from functools import partial

from PySide6.QtCore import QEvent, QObject, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QAction, QColor, QIcon, QKeyEvent, QPainter, QPixmap
from PySide6.QtWidgets import QFrame, QGridLayout, QToolButton

from .appearance import Theme
from .arrangements import Arrangement
from .diagram_workspace import DiagramWorkspace
from .dropdown import popup_rect


def miniature(layout: Arrangement, size: QSize, color: str) -> QIcon:
    """Draw the same weighted rows as the live grid at standard and high DPI."""
    icon = QIcon()
    for scale in (1, 2, 3):
        image = QPixmap(size * scale)
        image.setDevicePixelRatio(scale)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(color))
        gap = max(1, size.width() // 20)
        unit = (size.height() + gap) / sum(weight for _, weight in layout.rows)
        y = 0.0
        for count, weight in layout.rows:
            width = (size.width() + gap) / count
            for column in range(count):
                painter.drawRect(
                    QRectF(column * width, y, width - gap, weight * unit - gap)
                )
            y += weight * unit
        painter.end()
        icon.addPixmap(image)
    return icon


class LayoutPicker(QToolButton):
    """Use one non-blocking popup, keeping focus separate from the active choice."""

    def __init__(self, diagrams: DiagramWorkspace, action: QAction) -> None:
        super().__init__()
        self.diagrams = diagrams
        self.action = action
        self.setText("Layout ▾")
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAutoRaise(True)
        self.setIconSize(QSize(24, 18))
        self.popup = QFrame(self, Qt.WindowType.Popup)
        self.popup.setObjectName("layoutChoices")
        self.popup.setAccessibleName("Diagram Layout")
        self.popup.setAttribute(Qt.WidgetAttribute.WA_NoMouseReplay)
        grid = QGridLayout(self.popup)
        grid.setContentsMargins(8, 8, 8, 8)
        grid.setSpacing(4)
        self.buttons: dict[Arrangement, QToolButton] = {}
        for i, layout in enumerate(Arrangement):
            button = QToolButton()
            button.setText(layout.value)
            count = len(layout.cells(None))
            button.setAccessibleName(
                f"Layout {layout.value}, {count} diagram{'s' if count != 1 else ''}"
            )
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            button.setIconSize(QSize(64, 48))
            button.setCheckable(True)
            button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            button.installEventFilter(self)
            button.clicked.connect(partial(self._choose, layout))
            self.buttons[layout] = button
            grid.addWidget(button, *divmod(i, 4))
        self.clicked.connect(self.open_choices)
        action.triggered.connect(self.open_choices)
        diagrams.layout_changed.connect(self.sync)

    def apply_theme(self, theme: Theme) -> None:
        self.popup.setStyleSheet(
            f"#layoutChoices {{background: {theme.background};"
            f" border: 1px solid {theme.border};}}"
            f"QToolButton {{color: {theme.text};background: {theme.canvas};"
            "padding: 8px;"
            f"border: 2px solid transparent; border-radius: 5px;}}"
            f"QToolButton:checked {{background: {theme.header};"
            f"border-color: {theme.accent};}}"
            f"QToolButton:hover {{background: {theme.hover};}}"
            f"QToolButton:focus {{border: 2px dashed {theme.text};}}"
            f"QToolButton:checked:focus {{border: 2px dashed {theme.accent};}}"
        )
        self.theme = theme
        self.sync()

    def sync(self) -> None:
        current = self.diagrams.arrangement
        name = "Diagram Layout · " + current.value
        self.setAccessibleName(name)
        self.setToolTip(name)
        self.action.setToolTip(name)
        self.setIcon(miniature(current, self.iconSize(), self.theme.text))
        self.action.setIcon(self.icon())
        for layout, button in self.buttons.items():
            button.setChecked(layout == current)
            ink = self.theme.accent if layout == current else self.theme.text
            button.setIcon(miniature(layout, button.iconSize(), ink))

    def open_choices(self) -> None:
        if self.popup.isVisible():
            self.popup.close()
            return
        self.popup.ensurePolished()
        hint = self.popup.sizeHint()
        rect = QRect(self.mapToGlobal(self.rect().topLeft()), self.size())
        self.popup.setGeometry(
            popup_rect(
                rect, self.screen().availableGeometry(), hint.width(), hint.height()
            )
        )
        self.popup.show()
        self.buttons[self.diagrams.arrangement].setFocus(
            Qt.FocusReason.PopupFocusReason
        )

    def _choose(self, layout: Arrangement) -> None:
        self.buttons[layout].setChecked(True)
        self.popup.close()
        self.diagrams.arrange(layout)
        self.setFocus(Qt.FocusReason.PopupFocusReason)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape and self.diagrams.maximum:
            self.diagrams.restore()
        elif event.key() in (Qt.Key.Key_Down, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.open_choices()
        else:
            super().keyPressEvent(event)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() != QEvent.Type.KeyPress or not isinstance(event, QKeyEvent):
            return False
        key = event.key()
        if key == Qt.Key.Key_Escape:
            self.popup.close()
            self.setFocus(Qt.FocusReason.PopupFocusReason)
            return True
        buttons = list(self.buttons.values())
        if not isinstance(watched, QToolButton) or watched not in buttons:
            return False
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            watched.click()
            return True
        offsets: dict[int, int] = {
            Qt.Key.Key_Left: -1,
            Qt.Key.Key_Right: 1,
            Qt.Key.Key_Up: -4,
            Qt.Key.Key_Down: 4,
        }
        if key in offsets:
            buttons[(buttons.index(watched) + offsets[key]) % len(buttons)].setFocus()
            return True
        return False
