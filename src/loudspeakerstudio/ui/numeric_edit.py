"""Local keyboard and wheel gestures for confirmed physical values."""

from fractions import Fraction

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import (
    QContextMenuEvent,
    QFocusEvent,
    QInputDevice,
    QKeyEvent,
    QKeySequence,
    QMouseEvent,
    QWheelEvent,
)
from PySide6.QtWidgets import QApplication, QLineEdit, QMenu

_MOD = Qt.KeyboardModifier
_PHASE = Qt.ScrollPhase
_PIXELS_PER_STEP = 20
_ANGLE_UNITS_PER_STEP = 120


class NumericDraft(QLineEdit):
    """Treat the native undo records since the last binding or commit as one draft."""

    history_changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.project_history = False
        self.textEdited.connect(self.local_history)

    def local_history(self) -> None:
        if self.project_history:
            self.project_history = False
            self.history_changed.emit()

    def confirmed(self) -> None:
        if self.hasFocus():
            self.project_history = True
            self.history_changed.emit()

    def end_draft(self) -> None:
        """Clear Qt's edit stack even if formatting leaves the same string."""
        self.local_history()
        if self.isUndoAvailable() or self.isRedoAvailable():
            pos = self.cursorPosition()
            start, end = self.selectionStart(), self.selectionEnd()
            self.setText(self.text())
            if start >= 0:
                anchor = end if pos == start else start
                self.setSelection(anchor, pos - anchor)
            else:
                self.setCursorPosition(pos)
        self.setModified(False)

    def undo(self) -> None:
        while self.isUndoAvailable() and not self.isReadOnly():
            super().undo()

    def redo(self) -> None:
        while self.isRedoAvailable() and not self.isReadOnly():
            super().redo()

    def event(self, event: QEvent) -> bool:
        if event.type() == QEvent.Type.FocusOut:
            self.local_history()
        if isinstance(event, QKeyEvent) and event.type() in (
            QEvent.Type.ShortcutOverride,
            QEvent.Type.KeyPress,
        ):
            undo = event.matches(QKeySequence.StandardKey.Undo)
            redo = event.matches(QKeySequence.StandardKey.Redo) or (
                event.key() == Qt.Key.Key_Z
                and event.modifiers() == (_MOD.ControlModifier | _MOD.ShiftModifier)
            )
            if undo or redo:
                if self.project_history:
                    event.ignore()
                    return False
                event.accept()
                if event.type() == QEvent.Type.KeyPress:
                    if undo:
                        self.undo()
                    else:
                        self.redo()
                return True
        return super().event(event)

    def createStandardContextMenu(self) -> QMenu:
        menu = super().createStandardContextMenu()
        for action in menu.actions():
            command = {"edit-undo": self.undo, "edit-redo": self.redo}.get(
                action.objectName()
            )
            if command is not None:
                action.triggered.disconnect()
                action.triggered.connect(command)
        return menu

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:
        menu = self.createStandardContextMenu()
        menu.setParent(self, menu.windowFlags())
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        menu.popup(event.globalPos())


class NumericEdit(NumericDraft):
    """Emit signed steps and the Shift flag. The owner defines their units."""

    boundary = Signal(bool)
    stepped = Signal(int, bool)

    def __init__(self) -> None:
        super().__init__()
        self._armed = False
        self.reset_motion()
        self.textEdited.connect(self.reset_motion)

    def reset_motion(self) -> None:
        """A phased stream must begin here, even if Qt redirects later updates."""
        if getattr(self, "_gesture", False):
            self.boundary.emit(False)
        self._gesture = False
        self._remainder = Fraction()
        self._coarse = False

    def disarm(self) -> None:
        """Called on rebinding even when the editor retains keyboard focus."""
        self._armed = False
        self.reset_motion()

    def event(self, event: QEvent) -> bool:
        if event.type() in (
            QEvent.Type.FocusOut,
            QEvent.Type.Hide,
            QEvent.Type.WindowDeactivate,
            QEvent.Type.WindowBlocked,
            QEvent.Type.ContextMenu,
            QEvent.Type.EnabledChange,
            QEvent.Type.ReadOnlyChange,
        ):
            self.disarm()
        elif event.type() == QEvent.Type.Leave:
            self.reset_motion()
        return super().event(event)

    def focusInEvent(self, event: QFocusEvent) -> None:
        self.disarm()
        self._armed = event.reason() in (
            Qt.FocusReason.TabFocusReason,
            Qt.FocusReason.BacktabFocusReason,
        )
        super().focusInEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        super().mousePressEvent(event)
        self.reset_motion()
        if event.button() == Qt.MouseButton.LeftButton:
            self._armed = self.hasFocus() and not self.isReadOnly()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Shift:
            # Changing step size does not end a continuous trackpad gesture.
            self._remainder = Fraction()
        else:
            self.reset_motion()
        if (
            event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down)
            and event.modifiers() in (_MOD.NoModifier, _MOD.ShiftModifier)
            and not self.isReadOnly()
            and not self.isModified()
        ):
            self.stepped.emit(
                1 if event.key() == Qt.Key.Key_Up else -1,
                event.modifiers() == _MOD.ShiftModifier,
            )
            event.accept()
            return
        super().keyPressEvent(event)

    def wheelEvent(self, event: QWheelEvent) -> None:
        if (
            not self._armed
            or not self.hasFocus()
            or not self.isActiveWindow()
            or not self.isVisible()
            or self.isReadOnly()
            or not self.visibleRegion().contains(event.position().toPoint())
            or QApplication.activePopupWidget() is not None
            or event.buttons()
            or event.modifiers() not in (_MOD.NoModifier, _MOD.ShiftModifier)
        ):
            self.reset_motion()
            event.ignore()
            return
        event.accept()
        phase = event.phase()
        if self.isModified() or phase in (_PHASE.ScrollMomentum, _PHASE.ScrollEnd):
            self.reset_motion()
            return
        if phase == _PHASE.ScrollBegin:
            self.reset_motion()
            self._gesture = True
            self.boundary.emit(True)
        elif phase == _PHASE.ScrollUpdate and not self._gesture:
            return

        coarse = event.modifiers() == _MOD.ShiftModifier
        if self._coarse != coarse:
            self._remainder = Fraction()
            self._coarse = coarse

        # Prefer the trackpad's displacement. An unphased mouse can also
        # report estimated pixels alongside its physical wheel detents.
        pixel, angle = event.pixelDelta(), event.angleDelta()
        precise = not pixel.isNull() and (
            angle.isNull()
            or phase != _PHASE.NoScrollPhase
            or event.device().type() == QInputDevice.DeviceType.TouchPad
        )
        motion = pixel if precise else angle
        delta = motion.y()
        if abs(motion.x()) > abs(delta):
            # Some platforms redirect Shift + vertical wheel to the x axis.
            if not coarse:
                return
            delta = motion.x()
        if not delta:
            return

        if phase == _PHASE.NoScrollPhase and self._gesture:
            self.reset_motion()
            self._coarse = coarse
        # Store exact fractions of a step. An occasional angle-only update
        # can then contribute without discarding earlier pixel movement.
        if self._remainder * delta < 0:
            self._remainder = Fraction()
        threshold = _PIXELS_PER_STEP if precise else _ANGLE_UNITS_PER_STEP
        self._remainder += Fraction(delta, threshold)
        count = int(self._remainder)
        if count:
            self._remainder -= count
            self.stepped.emit(count, coarse)
