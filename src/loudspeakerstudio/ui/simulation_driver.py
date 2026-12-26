"""Compact driver identity with a read-only view of the project snapshot."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.application.driver_fields import PARAMETERS, display_fields
from loudspeakerstudio.models import ProjectDriver

from .appearance import Theme, symbol, title_font
from .driver_images import picture
from .enclosure_form import section_toggle


class DriverCard(QWidget):
    def __init__(self) -> None:
        super().__init__()
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        heading = QHBoxLayout()
        column.addLayout(heading)
        caption = QLabel("Driver")
        caption.setObjectName("driverSection")
        caption.setFont(title_font())
        heading.addWidget(caption, 1)
        self.change = QToolButton()
        self.change.setText("Change…")
        self.change.setAccessibleName("Change Driver")
        self.change.setAutoRaise(True)
        heading.addWidget(self.change)
        identity = QHBoxLayout()
        column.addLayout(identity)
        self.photo = QLabel()
        identity.addWidget(self.photo)
        self.info = QLabel()
        self.info.setWordWrap(True)
        self.info.setTextFormat(Qt.TextFormat.PlainText)
        self.info.setMinimumWidth(1)
        identity.addWidget(self.info, 1)
        bar = QHBoxLayout()
        column.addLayout(bar)
        self.expand = section_toggle("Thiele-Small Parameters")
        bar.addWidget(self.expand, 1)
        self.pencil = QToolButton()
        self.pencil.setAutoRaise(True)
        self.pencil.setAccessibleName("Edit Library Driver")
        self.pencil.setToolTip(
            "Edit the saved library driver and update linked project drivers"
        )
        bar.addWidget(self.pencil)
        self.panel = QWidget()
        column.addWidget(self.panel)
        self.panel.hide()
        self.expand.toggled.connect(self.panel.setVisible)
        grid = QGridLayout(self.panel)
        grid.setContentsMargins(0, 0, 0, 0)
        self.rows = {}
        for i, field in enumerate(PARAMETERS):
            key = QLabel(field.label)
            value = QLabel()
            value.setAlignment(Qt.AlignmentFlag.AlignRight)
            grid.addWidget(key, i, 0)
            grid.addWidget(value, i, 1)
            self.rows[field.key] = key, value
        self.empty = QLabel("No Thiele-Small data")
        grid.addWidget(self.empty, len(PARAMETERS), 0, 1, 2)

    def apply_theme(self, theme: Theme) -> None:
        self.pencil.setIcon(symbol("rename", theme))

    def bind(self, item: ProjectDriver) -> None:
        d = item.definition
        specs = d.specifications
        self.photo.setPixmap(
            picture(d.classification, specs.photo, 44, self.devicePixelRatioF())
        )
        name = " ".join(filter(None, (d.manufacturer, d.model))) or item.name
        info = d.classification or "Active driver"
        if specs.nominal_ohm:
            info += f" · {specs.nominal_ohm:g} Ω"
        self.info.setText(name + "\n" + info)
        self.info.setToolTip(name)
        values = display_fields(item)
        empty = True
        for field in PARAMETERS:
            value = values[field.key]
            key, label = self.rows[field.key]
            label.setVisible(bool(value))
            key.setVisible(bool(value))
            if value:
                label.setText(f"{value} {field.unit}")
                empty = False
        self.empty.setVisible(empty)
