"""Compact keyboard-accessible title and primary controls for a result plot."""

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QKeyEvent, QPainter, QPaintEvent, QPolygon, QResizeEvent
from PySide6.QtWidgets import QMenu, QSizePolicy, QToolButton, QWidget

from .appearance import title_font


class DiagramTitle(QToolButton):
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
        self.choices.popup(self.mapToGlobal(QPoint(0, self.height())))
        current = next(a for a in self.choices.actions() if a.isChecked())
        self.choices.setActiveAction(current)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key.Key_Down, Qt.Key.Key_Enter, Qt.Key.Key_Return):
            self.open_choices()
            event.accept()
        else:
            super().keyPressEvent(event)

    def fit(self, width: int) -> None:
        title = self.full_title
        short = {
            "Horizontal Directivity": ("H Directivity", "H Dir.", "H"),
            "Vertical Directivity": ("V Directivity", "V Dir.", "V"),
            "Horizontal Sonogram": ("H Sonogram", "H Sono.", "H"),
            "Vertical Sonogram": ("V Sonogram", "V Sono.", "V"),
            "Acoustic Phase": ("Phase",),
            "Spinorama": ("Spin.",),
            "Group Delay": ("Delay", "GD"),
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
            0,
            1,
            min(width, fm.horizontalAdvance(text) + padding),
            parent.height() - 2,
        )

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        if self.underMouse() or self.isDown():
            painter.fillRect(self.rect(), self.palette().highlight())
        if self.hasFocus():
            painter.setPen(self.palette().accent().color())
            painter.drawRect(self.rect().adjusted(0, 0, -1, -1))
        painter.setPen(self.palette().buttonText().color())
        painter.drawText(
            self.rect().adjusted(2, 0, -10, 0),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            self.text(),
        )
        x, y = self.width() - 7, self.height() // 2
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(self.palette().buttonText())
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPolygon(
            QPolygon([QPoint(x - 4, y - 2), QPoint(x + 4, y - 2), QPoint(x, y + 2)])
        )
        painter.end()


class SelectorBar(QWidget):
    """Reserve the right-hand unit and axis controls in the outer layout."""

    def __init__(self, title: str) -> None:
        super().__init__()
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        self.title = DiagramTitle(title, self)
        self.curves: QToolButton | None = None
        self.option: QToolButton | None = None
        self.full_width = 0
        self.option_width = 0
        self.side = ""

    def install(self, curves: QToolButton, option: QToolButton | None = None) -> None:
        self.curves, self.option = curves, option
        curves.setParent(self)
        self.full_width = curves.sizeHint().width()
        if option:
            option.setParent(self)
            self.option_width = option.width()
        self.arrange()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.arrange()

    def arrange(self) -> None:
        width = self.width()
        if not self.curves:
            self.title.fit(width)
            return
        gap = 2
        option_width = self.option_width + gap if self.option else 0
        if self.side and self.option:
            narrow = width - option_width < 58
            self.option.setText(
                {"Positive": "+", "Negative": "−", "Both": "±"}.get(
                    self.side, self.side
                )
                if narrow
                else self.side
            )
            self.option.setFixedWidth(self.height() if narrow else self.option_width)
            option_width = self.option.width() + gap
        fm = self.title.fontMetrics()
        minimum = fm.horizontalAdvance("H Dir." if self.option else "Phase") + 20
        if self.title.full_title == "Spinorama":
            minimum = fm.horizontalAdvance("Spinorama") + 20
        compact = width < minimum + option_width + self.full_width
        self.curves.setText("☰" if compact else "Curves")
        size = self.curves.sizeHint()
        # Keep the primary control centered independently of the title.
        parent = self.parentWidget()
        assert parent
        center = parent.width() // 2 - self.x()
        x = min(
            width - size.width() - option_width,
            max(center - size.width() // 2, minimum),
        )
        self.curves.setGeometry(
            x, (self.height() - size.height()) // 2, size.width(), size.height()
        )
        limit = x - gap
        if self.option:
            h = min(self.height(), self.option.sizeHint().height())
            if self.option.minimumHeight() == self.option.maximumHeight():
                h = self.option.height()
            left = width - self.option.width()
            self.option.setGeometry(
                left, (self.height() - h) // 2, self.option.width(), h
            )
            if self.curves.isHidden():
                limit = left - gap
        self.title.fit(max(0, limit))
