"""Explicit project and circuit confirmations for the current session."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QWidget,
)

from loudspeakerstudio.application.simulation import Confirmation


def _text(value: str) -> QLabel:
    label = QLabel(value)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    return label


def _buttons(dialog: QDialog) -> QDialogButtonBox:
    buttons = QDialogButtonBox(
        QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
    )
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    return buttons


class ReferencesDialog(QDialog):
    """Confirm project references once. Keep circuit-specific decisions separate."""

    def __init__(
        self,
        parent: QWidget,
        description: str,
        previous: Confirmation,
        count: int,
        unspecified_phase: bool,
        repeated: bool,
        reduction: tuple[float, float] | None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("References")
        form = QFormLayout(self)
        form.addRow(_text(f"Current project · {count} acoustic recordings"))
        self.compatible = QCheckBox("Confirm compatible measurement references")
        self.compatible.setChecked(previous.compatible)
        self.compatible.setEnabled(bool(count))
        form.addRow(self.compatible)
        note = (
            "The recordings share compatible excitation, level and time references. "
            "Relative results use imported levels and filter gain."
        )
        if unspecified_phase:
            note += (
                " For unspecified phase formats, I confirm that phase changes "
                "by less than 180° between adjacent samples."
            )
        self.compatible.setAccessibleDescription(note)
        form.addRow(_text(note))
        if repeated or reduction:
            form.addRow(_text(description))
        self.repeated = QCheckBox("Repeated assignments are distinct radiators")
        self.reduced = QCheckBox("Use reduced range")
        if reduction:
            self.reduced.setText(f"Use {reduction[0]:g} – {reduction[1]:g} Hz")
        for box, enabled, checked in (
            (self.repeated, repeated, previous.repeated),
            (self.reduced, bool(reduction), previous.reduced),
        ):
            box.setChecked(enabled and checked)
            form.addRow(box)
            box.setVisible(enabled)
        form.addRow(_buttons(self))

    def confirmation(self) -> Confirmation:
        return Confirmation(
            self.compatible.isChecked(),
            self.repeated.isChecked(),
            self.reduced.isChecked(),
        )
