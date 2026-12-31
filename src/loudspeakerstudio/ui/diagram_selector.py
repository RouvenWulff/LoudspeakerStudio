"""Compact keyboard-accessible title and primary controls for a result plot."""

from PySide6.QtCore import QEvent, QPoint, QRect, QSize, Qt
from PySide6.QtGui import (
    QIcon,
    QKeyEvent,
    QPainter,
    QPaintEvent,
    QPolygon,
    QResizeEvent,
)
from PySide6.QtWidgets import QFrame, QLabel, QMenu, QToolButton, QWidget

from .appearance import Theme, title_font
from .dropdown import selection_rect


class DropdownButton(QToolButton):
    """Keep title and workspace arrows identical, including compact buttons."""

    def sizeHint(self) -> QSize:
        size = super().sizeHint()
        if not self.icon().isNull():
            text = self.toolButtonStyle() != Qt.ToolButtonStyle.ToolButtonIconOnly
            size.setWidth(
                self.iconSize().width()
                + 20
                + (5 + self.fontMetrics().horizontalAdvance(self.text()) if text else 0)
            )
        return size

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        if self.isEnabled() and (self.underMouse() or self.isDown()):
            painter.fillRect(self.rect(), self.palette().highlight())
        if self.hasFocus():
            painter.setPen(self.palette().accent().color())
            painter.drawRect(self.rect().adjusted(0, 0, -1, -1))
        painter.setPen(self.palette().buttonText().color())
        left = 2
        if not self.icon().isNull():
            size = self.iconSize()
            mode = QIcon.Mode.Normal if self.isEnabled() else QIcon.Mode.Disabled
            self.icon().paint(
                painter,
                QRect(
                    5, (self.height() - size.height()) // 2, size.width(), size.height()
                ),
                Qt.AlignmentFlag.AlignCenter,
                mode,
            )
            left = size.width() + 10
            if self.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonIconOnly:
                left = self.width()
        painter.drawText(
            self.rect().adjusted(left, 0, -10, 0),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            self.text() if left < self.width() else "",
        )
        x, y = self.width() - 7, self.height() // 2
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(self.palette().buttonText())
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPolygon(
            QPolygon([QPoint(x - 4, y - 2), QPoint(x + 4, y - 2), QPoint(x, y + 2)])
        )
        painter.end()


class DiagramTitle(DropdownButton):
    """Use a non-blocking popup so selecting a type can retire its own header."""

    def __init__(self, title: str, parent: QWidget) -> None:
        super().__init__(parent)
        self.full_title = title
        self.setText(title)
        self.setFont(title_font())
        self.setAccessibleName("Choose diagram type · " + title)
        self.setToolTip(title + " · Choose diagram type")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.choices = QMenu(self)
        self.clicked.connect(self.open_choices)

    def open_choices(self) -> None:
        if self.choices.isEmpty():
            return
        rect = selection_rect(self, self.choices.sizeHint())
        self.choices.setMaximumHeight(rect.height())
        self.choices.popup(rect.topLeft())
        current = next(a for a in self.choices.actions() if a.isChecked())
        self.choices.setActiveAction(current)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key.Key_Down, Qt.Key.Key_Enter, Qt.Key.Key_Return):
            self.open_choices()
            event.accept()
        else:
            super().keyPressEvent(event)

    def fit(self, left: int, width: int) -> None:
        title = self.full_title
        short = {
            "Horizontal Directivity": ("H Directivity", "H Dir.", "H"),
            "Vertical Directivity": ("V Directivity", "V Dir.", "V"),
            "Horizontal Sonogram": ("H Sonogram", "H Sono.", "H"),
            "Vertical Sonogram": ("V Sonogram", "V Sono.", "V"),
            "Acoustic Phase": ("Phase",),
            "Spinorama": ("Spin.",),
            "Group Delay": ("Delay", "GD"),
            "Sensitivity Analysis": ("Sensitivity", "Sens.", "Δ"),
            "Impedance": ("Imp.",),
        }
        fm = self.fontMetrics()
        padding = 14 if width < 60 else 17
        for text in (title, *short.get(title, ())):
            if fm.horizontalAdvance(text) + padding <= width:
                break
        else:
            text = fm.elidedText(
                title, Qt.TextElideMode.ElideRight, max(0, width - padding)
            )
        self.setText(text)
        parent = self.parentWidget()
        assert parent
        self.setGeometry(
            left,
            1,
            min(width, fm.horizontalAdvance(text) + padding),
            parent.height() - 2,
        )


class DiagramHeader(QFrame):
    """Common scientific header metrics and controls for both workspaces."""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("diagramHeader")
        self.scale: tuple[QToolButton, ...] = ()
        self.action: QToolButton | None = None
        self._measure_controls()

    def install_scale(self, minus: QToolButton, plus: QToolButton) -> None:
        self.scale = minus, plus
        for button, name in zip(self.scale, ("lowerLimit", "raiseLimit"), strict=True):
            button.setParent(self)
            button.setObjectName(name)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._measure_controls()

    def install_action(self, button: QToolButton) -> None:
        self.action = button
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._measure_controls()
        if self.scale:
            QWidget.setTabOrder(button, self.scale[0])
            QWidget.setTabOrder(*self.scale)

    def _measure_controls(self) -> None:
        font = self.font()
        font.setBold(False)
        fm = self.fontMetrics()
        self.step_size = max(24, fm.height() + 6)
        self.setFixedHeight(self.step_size + 4)
        if self.action:
            self.action.setFont(font)
            self.action.setFixedHeight(max(22, fm.height() + 6))
        font.setPixelSize(fm.height())
        for button in self.scale:
            button.setFont(font)
            button.setFixedSize(self.step_size, self.step_size)

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.FontChange and hasattr(self, "scale"):
            self._measure_controls()

    def apply_theme(self, theme: Theme) -> None:
        self.setStyleSheet(
            f"#diagramHeader {{background: {theme.header};"
            f" border-bottom: 1px solid {theme.border};}}"
            f"QToolButton {{color: {theme.text}; background: {theme.background};"
            f" border: 1px solid {theme.border}; border-radius: 4px; padding: 0;}}"
            "#lowerLimit {border-top-right-radius: 0; border-bottom-right-radius: 0;}"
            "#raiseLimit {border-top-left-radius: 0; border-bottom-left-radius: 0;"
            " border-left-width: 0;}"
            f"QToolButton:hover {{background: {theme.hover};"
            f" border-color: {theme.muted};}}"
            f"QToolButton:pressed {{background: {theme.border};}}"
            f"QToolButton:disabled {{color: {theme.disabled};"
            f" background: {theme.header};}}"
            f"QToolButton:focus {{border: 2px solid {theme.accent};}}"
            f"#raiseLimit:focus {{border-left-width: 2px;}}"
            "QToolButton::menu-indicator {image: none;}"
        )


class SelectorBar(DiagramHeader):
    """Center Curves across the whole header, constrained by title and unit."""

    def __init__(self, title: str, unit: str) -> None:
        super().__init__()
        self.tolerances: QToolButton | None = None
        self.title = DiagramTitle(title, self)
        self.unit = QLabel(unit, self)
        self.unit.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self._level = unit.startswith("dB")
        self._measure()

    @property
    def curves(self) -> QToolButton | None:
        return self.action

    def install_scale(self, minus: QToolButton, plus: QToolButton) -> None:
        super().install_scale(minus, plus)
        self._measure()

    def fixed_axis(self) -> None:
        self.scale = ()
        self._measure()

    def install(self, curves: QToolButton) -> None:
        curves.setObjectName("curvePicker")
        curves.setParent(self)
        QWidget.setTabOrder(self.title, curves)
        self.install_action(curves)
        self.arrange()

    def install_tolerances(self, button: QToolButton) -> None:
        """Share the Curves row, including narrow layouts and keyboard order."""
        assert self.curves
        self.tolerances = button
        button.setParent(self)
        button.setObjectName("tolerancePicker")
        button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setAccessibleName("Tolerances")
        QWidget.setTabOrder(self.curves, button)
        if self.scale:
            QWidget.setTabOrder(button, self.scale[0])
        self._measure()
        button.show()

    def _measure(self) -> None:
        fm = self.fontMetrics()
        if self.tolerances and self.curves:
            self.tolerances.setFont(self.curves.font())
            self.tolerances.setFixedHeight(self.curves.height())
        self._text_width = fm.horizontalAdvance("Curves")
        # A reference change must not move controls during live updates.
        units: tuple[str, ...]
        if self._level:
            units = (
                ("dB SPL", "dB rel.", "DI (dB)")
                if self.scale
                else ("dB re 0°", "dB SPL", "dB rel.")
            )
        else:
            units = (self.unit.text(),)
        self._unit_width = max(fm.horizontalAdvance(u) for u in units) + 1
        self.arrange()

    def minimum_column(self) -> int:
        """Leave room for a compact title even in the narrowest split."""
        return (
            self.title.fontMetrics().horizontalAdvance("H Dir.")
            + 17
            + self._text_width
            + 16
            + self.fontMetrics().horizontalAdvance("dB SPL")
            + 1
            + 2 * self.step_size
            + 15
        )

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.FontChange and hasattr(self, "_level"):
            font = self.font()
            font.setBold(True)
            self.title.setFont(font)
            self._measure()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.arrange()

    def arrange(self) -> None:
        """Keep the two targets adjacent and the unit immediately to their left."""
        compact = self.width() < self.minimum_column() + 100
        margin, gap, padding = (3, 3, 8) if compact else (6, 6, 14)
        right = self.width() - margin
        for button in reversed(self.scale):
            right -= button.width()
            button.move(right, (self.height() - button.height()) // 2)
        if self.scale:
            right -= gap
        right -= self._unit_width
        self.unit.setGeometry(right, 2, self._unit_width, self.height() - 4)
        end = right - gap
        curves = self.curves
        if curves:
            width = max(curves.sizeHint().width(), self._text_width + padding)
            extra = 0
            if tolerance := self.tolerances:
                space = (
                    end
                    - margin
                    - self.title.fontMetrics().horizontalAdvance("SPL")
                    - 17
                    - width
                    - 2 * gap
                )
                for text in ("Tolerances", "Tol.", "±"):
                    tolerance.setText(text)
                    extra = max(
                        tolerance.sizeHint().width(),
                        tolerance.fontMetrics().horizontalAdvance(text) + 16,
                    )
                    if extra <= space:
                        break
                extra += gap
            end -= width + gap + extra
        self.title.fit(margin, max(0, end - margin))
        if curves:
            ideal = (self.width() - width - extra) // 2
            start = self.title.geometry().right() + 1 + gap
            x = min(right - gap - width - extra, max(ideal, start))
            if self.tolerances:
                self.tolerances.setGeometry(
                    x + width + gap,
                    (self.height() - self.tolerances.height()) // 2,
                    extra - gap,
                    self.tolerances.height(),
                )
            curves.setGeometry(
                x, (self.height() - curves.height()) // 2, width, curves.height()
            )
