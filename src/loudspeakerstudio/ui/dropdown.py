"""Screen-aware list popups in Qt logical coordinates."""

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import (
    QGuiApplication,
    QIcon,
    QPainter,
    QPaintEvent,
    QPalette,
)
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QProxyStyle,
    QStyle,
    QStyleHintReturn,
    QStyleOption,
    QWidget,
)

from .appearance import DARK, LIGHT, Theme, symbol
from .wheel import wheel_on_focus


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

    def __init__(self, *, fit_choices: bool = False) -> None:
        super().__init__()
        wheel_on_focus(self)
        self.fit_choices = fit_choices
        style = _ListStyle()
        style.setParent(self)
        self.setStyle(style)
        self.setMaxVisibleItems(12)
        self.view().setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        base = QApplication.palette().color(QPalette.ColorRole.Base)
        self.apply_theme(DARK if base.lightness() < 128 else LIGHT)

    def apply_theme(self, theme: Theme) -> None:
        """Share the version selector's disclosure mark, including on macOS."""
        self.indicator = symbol("down", theme)
        self.setStyleSheet(
            f"QComboBox {{background: {theme.canvas}; color: {theme.text};"
            f"border: 1px solid {theme.border}; padding: 2px 6px; border-radius: 2px;}}"
            "QComboBox::drop-down {width: 22px; border: none;}"
            "QComboBox::down-arrow {image: none; width: 0; height: 0;}"
            f"QComboBox:hover:enabled {{border-color: {theme.accent_hover};}}"
            f"QComboBox:focus:enabled {{border-color: {theme.accent};}}"
            f"QComboBox:disabled {{color: {theme.disabled};}}"
            f"QComboBox QAbstractItemView {{background: {theme.canvas};"
            f"color: {theme.text}; border: 1px solid {theme.border};"
            f"selection-background-color: {theme.hover};"
            f"selection-color: {theme.text};}}"
        )

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        with QPainter(self) as painter:
            mode = QIcon.Mode.Normal if self.isEnabled() else QIcon.Mode.Disabled
            self.indicator.paint(
                painter,
                self.width() - 22,
                (self.height() - 16) // 2,
                16,
                16,
                Qt.AlignmentFlag.AlignCenter,
                mode,
            )

    def showPopup(self) -> None:
        self.view().setCurrentIndex(self.model().index(self.currentIndex(), 0))
        super().showPopup()
        view = self.view()
        popup = view.window()
        if not view.isVisible() or popup is self.window():
            return
        size = popup.size()
        if self.fit_choices:
            extra = popup.width() - view.viewport().width()
            size.setWidth(max(size.width(), view.sizeHintForColumn(0) + extra))
        popup.setGeometry(selection_rect(self, size))
        if self.currentIndex() >= 0:
            view.scrollTo(view.currentIndex())
