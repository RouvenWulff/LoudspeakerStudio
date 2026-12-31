"""Shared Qt input and range editor for magnitude/phase diagrams."""

from collections.abc import Callable
from dataclasses import replace
from math import trunc

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import (
    QContextMenuEvent,
    QGuiApplication,
    QInputDevice,
    QKeyEvent,
    QMouseEvent,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QSpinBox,
    QToolButton,
    QWidget,
)

from loudspeakerstudio.application.driver_fields import NumericField

from .diagram_view import DiagramView
from .wheel import wheel_on_focus


class WheelSteps:
    """Consume one delta stream per gesture. Do not reverse natural scrolling."""

    def __init__(self) -> None:
        self.remainder = 0
        self.shift_range = False
        self.mode: tuple[bool, bool] | None = None
        self.last: tuple[int, int, int, bool, bool] | None = None

    def read(self, event: QWheelEvent) -> tuple[int, bool]:
        phase = event.phase()
        modifiers = event.modifiers()
        adjust_range = modifiers == Qt.KeyboardModifier.ControlModifier or (
            self.shift_range and modifiers == Qt.KeyboardModifier.ShiftModifier
        )
        if phase not in (Qt.ScrollPhase.ScrollUpdate, Qt.ScrollPhase.NoScrollPhase):
            self.remainder = 0
            self.last = None
        if phase in (Qt.ScrollPhase.ScrollMomentum, Qt.ScrollPhase.ScrollEnd) or (
            not adjust_range and modifiers != Qt.KeyboardModifier.NoModifier
        ):
            self.remainder = 0
            return 0, adjust_range
        pixel, angle = event.pixelDelta(), event.angleDelta()
        # Cocoa supplies estimated pixels even for a notched mouse. Prefer
        # its angle for phase-less wheel events, precise pixels for gestures.
        precise = not pixel.isNull() and (
            angle.isNull()
            or phase != Qt.ScrollPhase.NoScrollPhase
            or event.device().type() == QInputDevice.DeviceType.TouchPad
        )
        delta = pixel if precise else angle
        x, y = delta.x(), delta.y()
        if abs(x) >= abs(y):
            return 0, adjust_range
        key = event.timestamp(), x, y, adjust_range, precise
        if event.timestamp() and key == self.last:
            return 0, adjust_range
        self.last = key
        if self.mode != (adjust_range, precise) or self.remainder * y < 0:
            self.remainder = 0
        self.mode = adjust_range, precise
        threshold = 60 if precise else 120
        self.remainder += y
        steps = trunc(self.remainder / threshold)
        self.remainder -= steps * threshold
        return steps, adjust_range


class AxisDialog(QDialog):
    """Validate a complete draft before applying any axis change."""

    def __init__(
        self,
        parent: QWidget,
        state: DiagramView,
        apply: Callable[[DiagramView], None],
        unit: str = "dB SPL",
        *,
        upper: int | None = None,
    ) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle("Axis Settings")
        self.state = state
        self.apply_view = apply
        layout = QGridLayout(self)
        layout.addWidget(QLabel("Minimum"), 0, 1)
        layout.addWidget(QLabel("Maximum"), 0, 2)
        self.fields: list[QLineEdit] = []
        unit = "Ω" if state.impedance else unit
        rows = [
            ("Frequency (Hz)", state.frequency),
            (
                "Absolute ΔSPL (dB)"
                if state.sensitivity
                else "Delay (ms)"
                if state.delay
                else "Angle (°)"
                if state.angular
                else "Directivity index (dB)"
                if state.di_only
                else "Acoustic Phase (°)"
                if unit == "°"
                else f"Magnitude ({unit})",
                state.ordinate,
            ),
        ]
        if state.show_phase:
            rows.append(("Phase (°)", state.phase))
        for row, (label, bounds) in enumerate(rows, 1):
            layout.addWidget(QLabel(label), row, 0)
            for col, value in enumerate(bounds, 1):
                line = QLineEdit(str(value))
                line.setAccessibleName(("Minimum " if col == 1 else "Maximum ") + label)
                self.fields.append(line)
                layout.addWidget(line, row, col)
        self.upper: QSpinBox | None = None
        if upper is not None:
            self.upper = wheel_on_focus(QSpinBox())
            self.upper.setAccessibleName("Upper frequency")
            self.upper.setRange(1, 20000)
            self.upper.setValue(upper)
            self.upper.setSuffix(" Hz")
            self.upper.setToolTip(
                "Calculation ceiling for resonance groups, independent of "
                "the visible frequency range."
            )
            layout.addWidget(QLabel("Upper frequency (calculation)"), 4, 0)
            layout.addWidget(self.upper, 4, 1, 1, 2)
        self.error = QLabel()
        self.error.setWordWrap(True)
        self.error.setAccessibleName("Axis validation")
        layout.addWidget(self.error, 5, 0, 1, 3)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons, 6, 0, 1, 3)

    def accept(self) -> None:
        values = []
        try:
            for field in self.fields:
                value = NumericField(
                    "limit", field.accessibleName(), "", optional=False
                ).parse(field.text())
                assert value is not None
                values.append(value)
            phase = (
                (values[4], values[5]) if self.state.show_phase else self.state.phase
            )
            draft = replace(
                self.state.with_ordinate((values[2], values[3])),
                frequency=(values[0], values[1]),
                phase=phase,
                auto_phase=self.state.auto_phase and phase == self.state.phase,
            )
        except ValueError as exc:
            self.error.setText(str(exc))
            return
        self.apply_view(draft)
        super().accept()


class DiagramControls(QObject):
    """Intercept viewport input before the graphics scene can zoom or show menus."""

    def __init__(
        self,
        plot: QWidget,
        viewport: QWidget,
        adjust: Callable[[int, bool], None],
        settings: Callable[[], None],
        reset: Callable[[], None],
        toggle: Callable[[bool], None] | None,
        unit: str,
        increment: int,
    ) -> None:
        super().__init__(plot)
        self.viewport = viewport
        self.adjust = adjust
        self.wheel = WheelSteps()
        self.menu = QMenu(plot)
        self.menu.addAction("Axis Settings…").triggered.connect(settings)
        self.menu.addAction("Reset View").triggered.connect(reset)
        self.menu.addSeparator()
        if toggle is not None:
            self.phase = self.menu.addAction("Show Phase")
            self.phase.setCheckable(True)
            self.phase.triggered.connect(toggle)
        self.increment = increment
        self.minus = self._button("−", "Decrease", -1, unit)
        self.plus = self._button("+", "Increase", 1, unit)
        plot.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        plot.installEventFilter(self)
        viewport.installEventFilter(self)

    def _button(self, text: str, verb: str, step: int, unit: str) -> QToolButton:
        button = QToolButton()
        button.setText(text)
        quantity = {"Ω": "impedance", "°": "phase", "dB": "level"}.get(unit, "SPL")
        description = f"{verb} upper {quantity} limit by {self.increment} {unit}"
        if unit == "ms":
            description = f"{verb} upper delay limit by one scale step"
        button.setToolTip(description)
        button.setAccessibleName(description)
        button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        button.clicked.connect(lambda: self.adjust(step, True))
        return button

    def sync(self, state: DiagramView) -> None:
        self.minus.setEnabled(state.adjusted(-1, True) is not None)
        self.plus.setEnabled(state.adjusted(1, True) is not None)
        if hasattr(self, "phase"):
            self.phase.setChecked(state.show_phase)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if isinstance(event, QWheelEvent):
            steps, adjust_range = self.wheel.read(event)
            event.accept()
            if steps:
                self.adjust(steps, adjust_range)
            return True
        if isinstance(event, QContextMenuEvent):
            pos = (
                None
                if event.reason() == QContextMenuEvent.Reason.Keyboard
                else event.globalPos()
            )
        elif (
            isinstance(event, QKeyEvent)
            and event.type() == QEvent.Type.KeyPress
            and (
                event.key() == Qt.Key.Key_Menu
                or (
                    event.key() == Qt.Key.Key_F10
                    and event.modifiers() == Qt.KeyboardModifier.ShiftModifier
                )
            )
        ):
            pos = None
        elif isinstance(event, QMouseEvent) and (
            event.button() == Qt.MouseButton.RightButton
            or (
                QGuiApplication.platformName() == "cocoa"
                and event.button() == Qt.MouseButton.LeftButton
                and event.modifiers() == Qt.KeyboardModifier.MetaModifier
            )
        ):
            if event.type() == QEvent.Type.MouseButtonPress:
                event.accept()
                return True
            if event.type() != QEvent.Type.MouseButtonRelease:
                return False
            pos = event.globalPosition().toPoint()
        else:
            return False
        event.accept()
        if not self.menu.isVisible():
            self.menu.popup(
                pos
                if pos is not None
                else self.viewport.mapToGlobal(self.viewport.rect().center())
            )
        return True
