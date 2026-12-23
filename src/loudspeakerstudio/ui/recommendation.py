"""An accessible popup-only marker. The selected principle keeps its name."""

from math import cos, pi, sin

from PySide6.QtCore import QModelIndex, QPersistentModelIndex, QPointF, QSize, Qt
from PySide6.QtGui import QPainter, QPolygonF
from PySide6.QtWidgets import QStyledItemDelegate, QStyleOptionViewItem

from loudspeakerstudio.application.box_alignment import Advice

from .driver_assignment import Choice
from .enclosure_selection import PRINCIPLES

type Index = QModelIndex | QPersistentModelIndex


class Recommendation(QStyledItemDelegate):
    def __init__(self, box: Choice) -> None:
        super().__init__(box)
        self.box = box
        self.advice = Advice()
        box.setItemDelegate(self)

    def bind(self, value: Advice) -> None:
        self.advice = value
        self.box.setToolTip(value.reason)
        for i, k in enumerate(PRINCIPLES):
            recommended = k in value.choices
            self.box.setItemData(
                i,
                value.reason if i < 2 else "Requires a specific passive radiator.",
                Qt.ItemDataRole.ToolTipRole,
            )
            self.box.setItemData(
                i,
                "Recommended" if recommended else "",
                Qt.ItemDataRole.AccessibleDescriptionRole,
            )

    def sizeHint(self, option: QStyleOptionViewItem, index: Index) -> QSize:
        size = super().sizeHint(option, index)
        if any(
            self.box.itemData(i, Qt.ItemDataRole.AccessibleDescriptionRole)
            == "Recommended"
            for i in range(self.box.count())
        ):
            size.setWidth(
                size.width() + option.fontMetrics.horizontalAdvance("Recommended") + 42
            )
        size.setHeight(max(size.height(), option.fontMetrics.height() + 8))
        return size

    def paint(
        self, painter: QPainter, option: QStyleOptionViewItem, index: Index
    ) -> None:
        super().paint(painter, option, index)
        if index.data(Qt.ItemDataRole.AccessibleDescriptionRole) != "Recommended":
            return
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = option.palette.text().color()
        painter.setPen(color)
        painter.setFont(option.font)
        rect = option.rect.adjusted(0, 0, -10, 0)
        painter.drawText(
            rect,
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            "Recommended",
        )
        x = rect.right() - option.fontMetrics.horizontalAdvance("Recommended") - 12
        y = rect.center().y()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        star = QPolygonF()
        for i in range(10):
            radius = (0.21 if i % 2 else 0.46) * option.fontMetrics.height()
            star.append(
                QPointF(x + radius * sin(pi * i / 5), y - radius * cos(pi * i / 5))
            )
        painter.drawPolygon(star)
        painter.restore()
