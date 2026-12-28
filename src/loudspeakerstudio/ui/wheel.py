"""Wheel routing shared by Qt parameter controls in scrollable forms."""

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QFocusEvent, QKeyEvent
from PySide6.QtWidgets import QAbstractSpinBox, QComboBox


class _WheelGuard(QObject):
    """Only explicit field activation may turn scrolling into an edit."""

    armed = False
    owner: object = None

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        kind = event.type()
        if kind == QEvent.Type.FocusIn and isinstance(event, QFocusEvent):
            if event.reason() != Qt.FocusReason.PopupFocusReason:
                self.armed = event.reason() in (
                    Qt.FocusReason.MouseFocusReason,
                    Qt.FocusReason.TabFocusReason,
                    Qt.FocusReason.BacktabFocusReason,
                )
        elif kind == QEvent.Type.MouseButtonPress:
            self.armed = True
        elif kind == QEvent.Type.KeyPress and isinstance(event, QKeyEvent):
            if (event.text() and event.text().isprintable()) or event.key() in (
                Qt.Key.Key_Up,
                Qt.Key.Key_Down,
                Qt.Key.Key_PageUp,
                Qt.Key.Key_PageDown,
            ):
                self.armed = True
        elif kind == QEvent.Type.Hide:
            self.armed = False
        elif kind == QEvent.Type.Wheel:
            field = self.parent()
            if isinstance(field, (QComboBox, QAbstractSpinBox)) and not (
                self.armed and field.hasFocus() and field.isActiveWindow()
            ):
                event.ignore()
                return True
        return False


def wheel_on_focus[T: QAbstractSpinBox | QComboBox](control: T) -> T:
    """Let ignored events propagate to the containing parameter page."""
    control.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    guard = _WheelGuard(control)
    control.installEventFilter(guard)
    if isinstance(control, QAbstractSpinBox):
        control.lineEdit().installEventFilter(guard)
    return control


def bind_wheel(control: QAbstractSpinBox | QComboBox, owner: object) -> None:
    """A deliberate edit belongs to one object, even if Qt reuses its widget."""
    guard = control.findChild(_WheelGuard)
    if guard and guard.owner != owner:
        guard.owner = owner
        guard.armed = False
