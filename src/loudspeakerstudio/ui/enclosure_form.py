"""Common columns across the independently collapsible enclosure editors."""

from decimal import Decimal, localcontext

from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QSpinBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .appearance import secondary_font, title_font
from .driver_assignment import Choice

SECTION_SPACING = 6


def hint_label(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("driverHint")
    label.setWordWrap(True)
    label.setFont(secondary_font())
    return label


def section_toggle(name: str) -> QToolButton:
    button = QToolButton()
    button.setText(name)
    button.setFont(title_font())
    button.setCheckable(True)
    button.setArrowType(Qt.ArrowType.RightArrow)
    button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
    button.toggled.connect(
        lambda on: button.setArrowType(
            Qt.ArrowType.DownArrow if on else Qt.ArrowType.RightArrow
        )
    )
    return button


def collapsible_section(
    layout: QVBoxLayout, name: str
) -> tuple[QToolButton, QVBoxLayout]:
    button = section_toggle(name)
    layout.addWidget(button)
    panel = QWidget()
    form = QVBoxLayout(panel)
    form.setSpacing(SECTION_SPACING)
    form.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(panel)
    panel.hide()
    button.toggled.connect(panel.setVisible)
    return button, form


def number(value: Decimal | float, places: int) -> str:
    """Fixed engineering precision, retaining tiny non-zero quantities."""
    n = Decimal(str(value))
    rounded = f"{n:.{places}f}"
    return f"{n:.2e}" if n and not Decimal(rounded) else rounded


def detail(value: Decimal | float) -> str:
    """Extra digits for inspection, never a source for the next edit."""
    n = Decimal(str(value))
    with localcontext(prec=12):
        return (
            format(n.normalize(), "f")
            if -8 <= n.adjusted() <= 10
            else str(n.normalize())
        )


def volume_number(m3: Decimal, *, full: bool = False, places: int = 1) -> str:
    value = m3.scaleb(3)
    return detail(value) if full else number(value, places)


def litres(m3: Decimal | None, *, full: bool = False, places: int = 1) -> str:
    return "—" if m3 is None else volume_number(m3, full=full, places=places) + " L"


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


def choice_row(caption: str, editor: Choice | QSpinBox) -> QHBoxLayout:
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
    editor: QLineEdit | QSpinBox | QDoubleSpinBox | QLabel | Choice,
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
        if not isinstance(editor, Choice):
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
