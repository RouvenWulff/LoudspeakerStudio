"""Common columns across the independently collapsible enclosure editors."""

from decimal import Decimal, localcontext

from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QSpinBox,
    QWidget,
)

from .driver_assignment import Choice


def volume_number(m3: Decimal, *, full: bool = False) -> str:
    """Format litres without truncating manual inputs or coupled solutions."""
    with localcontext(prec=max(64, len(m3.as_tuple().digits))):
        value = m3.scaleb(3)
        if full:
            normalized = value.normalize()
            return (
                format(normalized, "f")
                if -10 <= normalized.adjusted() <= 12
                else str(normalized)
            )
        return f"{value:.2f}"


def litres(m3: Decimal | None, *, full: bool = False) -> str:
    return "—" if m3 is None else volume_number(m3, full=full) + " L"


class ParameterForm(QWidget):
    """Measure all parameter captions together and wrap in compact panes."""

    def event(self, event: QEvent) -> bool:
        if event.type() in (
            QEvent.Type.LayoutRequest,
            QEvent.Type.Resize,
            QEvent.Type.Show,
        ):
            labels = self.findChildren(QLabel, "enclosureParameter")
            width = max(
                (
                    label.fontMetrics().horizontalAdvance(label.text())
                    for label in labels
                ),
                default=0,
            )
            # Leave space for the current choice and its disclosure indicator.
            width = min(width + 2, max(90, self.width() - 166))
            for label in labels:
                if label.minimumWidth() != width:
                    label.setFixedWidth(width)
        return super().event(event)


def choice_row(caption: str, editor: Choice) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(10)
    label = QLabel(caption)
    label.setObjectName("enclosureParameter")
    label.setWordWrap(True)
    label.setBuddy(editor)
    row.addWidget(label)
    row.addWidget(editor, 1)
    return row


def numeric_row(
    grid: QGridLayout,
    row: int,
    caption: str,
    editor: QLineEdit | QSpinBox | QLabel,
    suffix: str = "",
) -> None:
    title = QLabel(caption)
    title.setTextFormat(Qt.TextFormat.PlainText)
    title.setWordWrap(True)
    if isinstance(editor, QLabel):
        editor.setAccessibleName(caption)
        editor.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    else:
        title.setBuddy(editor)
        editor.setAlignment(Qt.AlignmentFlag.AlignRight)
    editor.setFixedWidth(110)
    unit = QLabel(suffix)
    unit.setObjectName("driverUnit")
    unit.setFixedWidth(unit.fontMetrics().horizontalAdvance("mm") + 2)
    grid.setColumnStretch(0, 1)
    grid.setHorizontalSpacing(6)
    grid.setVerticalSpacing(4)
    grid.addWidget(title, row, 0)
    grid.addWidget(editor, row, 1)
    grid.addWidget(unit, row, 2)
