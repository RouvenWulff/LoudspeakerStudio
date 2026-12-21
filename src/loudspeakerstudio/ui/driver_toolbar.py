"""Shared button geometry for the two driver lists."""

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QToolButton, QWidget

from .appearance import ICON_SIZE, header_height, title_font


def column_height() -> int:
    """Leave four logical pixels above and below the standard buttons."""
    return header_height() + 8


def column_heading(title: str) -> QLabel:
    label = QLabel(title)
    label.setObjectName("driverHeader")
    label.setFixedHeight(column_height())
    label.setFont(title_font())
    return label


class DriverToolbar(QFrame):
    """Keep the driver actions square at the current system font size."""

    MARGIN = 6
    GAP = 4
    COMPACT_GAP = 2

    def __init__(self, name: str) -> None:
        super().__init__()
        self.setObjectName("driverHeader")
        self.setAccessibleName(name)
        self.setFixedHeight(column_height())
        self.row = QHBoxLayout(self)
        self.row.setContentsMargins(self.MARGIN, 0, self.MARGIN, 0)
        self.row.setSpacing(self.COMPACT_GAP)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        # Both views must choose the same spacing, even with fewer actions.
        wide = event.size().width() >= self.library_width(self.GAP)
        gap = self.GAP if wide else self.COMPACT_GAP
        if gap != self.row.spacing():
            self.row.setSpacing(gap)

    def reserve_action(self) -> None:
        """Keep subsequent actions aligned across lists with different commands."""
        slot = QWidget()
        slot.setFixedWidth(header_height())
        self.row.addWidget(slot)

    @classmethod
    def library_width(cls, gap: int = COMPACT_GAP) -> int:
        """Reserve seven actions including two menus before the library opens."""
        return 2 * cls.MARGIN + 7 * header_height() + 6 * gap

    def add_button(self, label: str, *, menu: bool = False) -> QToolButton:
        side = header_height()
        button = QToolButton()
        button.setAccessibleName(label)
        button.setToolTip(label)
        button.setIconSize(QSize(ICON_SIZE, ICON_SIZE))
        button.setFixedSize(side, side)
        if menu:
            # Keep the corner arrow clear of the icon at compact widths.
            button.setStyleSheet(
                "QToolButton::menu-indicator {width: 7px; height: 7px;"
                " subcontrol-position: bottom right;}"
            )
        button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.row.addWidget(button)
        return button
