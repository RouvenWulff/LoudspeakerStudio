"""Graphic proportions and editable PNG dimensions."""

import re

from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtGui import QKeyEvent, QWheelEvent
from PySide6.QtWidgets import QComboBox, QCompleter, QLineEdit

from .dropdown import Dropdown
from .export_dialog import SizeError

WIDTHS = (800, 1024, 1200, 1280, 1600, 1920, 2560, 3840, 4800)
DEFAULT_WIDTH = 1200
RATIOS = ("Automatic", "1:1", "4:3", "3:2", "16:10", "16:9", "2:1", "21:9", "Custom")
MAX_HEIGHT = 24000
MAX_PIXELS = 60_000_000


def parse_proportion(value: object) -> tuple[int, int]:
    match = re.fullmatch(r"([0-9]{1,6})\s*:\s*([0-9]{1,6})", str(value).strip())
    if not match or not int(match[1]) or not int(match[2]):
        raise SizeError("Enter positive whole numbers for Width : Height, such as 3:2.")
    w, h = int(match[1]), int(match[2])
    if w > 6 * h or h > 4 * w:
        raise SizeError("Choose a less extreme PDF proportion (1:4 to 6:1).")
    return w, h


def check_pixels(width: int, height: int) -> None:
    if not 0 < height <= MAX_HEIGHT or width * height > MAX_PIXELS:
        raise SizeError(
            f"{width} × {height} px exceeds the PNG limit (60 MP or "
            "24,000 px tall). Reduce width or height."
        )


def custom_pixels(width: int, value: object) -> tuple[int, int]:
    match = re.fullmatch(r"([0-9]{1,5})(?:\s*px)?", str(value).strip())
    if not match or not int(match[1]):
        raise SizeError("Enter a positive whole PNG height up to 24,000 px.")
    height = int(match[1])
    check_pixels(width, height)
    if 6 * height < width:
        raise SizeError(
            "Too little height for the graphic. Increase height or reduce width."
        )
    return width, height


class Dimension(QLineEdit):
    """Return confirms a draft without invoking the dialog's Export action."""

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.editingFinished.emit()
            event.accept()
            return
        super().keyPressEvent(event)


def parse_width(value: object) -> int:
    if isinstance(value, (int, str)):
        match = re.fullmatch(r"([0-9]{1,4})(?:\s*px)?", str(value).strip())
        if match and 400 <= int(match[1]) <= 8192:
            return int(match[1])
    raise SizeError("Enter a whole PNG width from 400 to 8192 px.")


class Width(Dropdown):
    confirmed = Signal()

    def __init__(self, stored: object) -> None:
        super().__init__()
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        editor = self.lineEdit()
        assert editor is not None
        self.editor = editor
        editor.installEventFilter(self)
        self.setCompleter(QCompleter([], self))
        self.addItems([f"{w} px" for w in WIDTHS])
        try:
            self.initial = parse_width(stored)
        except SizeError:
            self.initial = DEFAULT_WIDTH
        self.select_width(self.initial)
        editor.editingFinished.connect(self.confirm)
        self.activated.connect(self.confirm)

    def select_width(self, value: int) -> None:
        text = f"{value} px"
        self.setCurrentIndex(self.findText(text))
        self.setEditText(text)

    def confirm(self) -> None:
        try:
            value = parse_width(self.currentText())
        except SizeError:
            self.confirmed.emit()
            return
        self.select_width(value)
        self.confirmed.emit()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        # Return confirms the width, never the dialog's default Export action.
        if (
            event.type() == QEvent.Type.KeyPress
            and isinstance(event, QKeyEvent)
            and watched is self.editor
            and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
            and not self.view().isVisible()
        ):
            self.confirm()
            event.accept()
            return True
        return super().eventFilter(watched, event)

    def wheelEvent(self, event: QWheelEvent) -> None:
        event.ignore()
