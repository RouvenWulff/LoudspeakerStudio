"""Screen-aware list popups in Qt logical coordinates."""

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QComboBox,
    QProxyStyle,
    QStyle,
    QStyleHintReturn,
    QStyleOption,
    QWidget,
)


def popup_rect(control: QRect, available: QRect, width: int, height: int) -> QRect:
    """Prefer below, then above, using the larger side for oversized lists."""
    width = min(max(control.width(), width), available.width())
    x = max(available.left(), min(control.left(), available.right() + 1 - width))
    below = available.bottom() - control.bottom()
    above = control.top() - available.top()
    upward = below < height and above > below
    height = min(height, above if upward else below, available.height())
    y = control.top() - height if upward else control.bottom() + 1
    return QRect(
        x, max(available.top(), min(y, available.bottom() + 1 - height)), width, height
    )


def selection_rect(control: QWidget, size: QSize) -> QRect:
    """Resolve the owning screen in Qt logical units, including offset displays."""
    anchor = QRect(control.mapToGlobal(control.rect().topLeft()), control.size())
    screen = QGuiApplication.screenAt(anchor.center()) or control.screen()
    return popup_rect(anchor, screen.availableGeometry(), size.width(), size.height())


class _ListStyle(QProxyStyle):
    """Close the list synchronously even when macOS flashes menu choices."""

    def styleHint(
        self,
        hint: QStyle.StyleHint,
        option: QStyleOption | None = None,
        widget: QWidget | None = None,
        returnData: QStyleHintReturn | None = None,
    ) -> int:
        if hint in (
            QStyle.StyleHint.SH_Menu_FlashTriggeredItem,
            QStyle.StyleHint.SH_ComboBox_Popup,
        ):
            return 0
        return super().styleHint(hint, option, widget, returnData)


class Dropdown(QComboBox):
    """Start each popup at the committed choice after a cancelled navigation."""

    def __init__(self) -> None:
        super().__init__()
        style = _ListStyle()
        style.setParent(self)
        self.setStyle(style)
        self.setMaxVisibleItems(12)
        self.view().setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

    def showPopup(self) -> None:
        self.view().setCurrentIndex(self.model().index(self.currentIndex(), 0))
        super().showPopup()
        view = self.view()
        popup = view.window()
        if not view.isVisible() or popup is self.window():
            return
        popup.setGeometry(selection_rect(self, popup.size()))
        if self.currentIndex() >= 0:
            view.scrollTo(view.currentIndex())
