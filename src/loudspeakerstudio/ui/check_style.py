"""Shared Fusion check indicators for controls and item delegates."""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainter, QPen
from PySide6.QtWidgets import QProxyStyle, QStyle, QStyleOption, QWidget


class CheckStyle(QProxyStyle):
    def __init__(self) -> None:
        super().__init__("Fusion")

    def drawPrimitive(
        self,
        element: QStyle.PrimitiveElement,
        option: QStyleOption,
        painter: QPainter,
        widget: QWidget | None = None,
    ) -> None:
        primitive = QStyle.PrimitiveElement
        if element not in (
            primitive.PE_IndicatorCheckBox,
            primitive.PE_IndicatorItemViewItemCheck,
        ):
            super().drawPrimitive(element, option, painter, widget)
            return
        flags = QStyle.StateFlag
        state = option.state
        palette = option.palette
        r = QRectF(option.rect)
        size = min(r.width(), r.height())
        box = QRectF(0, 0, size - 3, size - 3)
        box.moveCenter(r.center())
        on = bool(state & (flags.State_On | flags.State_NoChange))
        ink = palette.text().color()
        base = palette.base().color()
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not state & flags.State_Enabled:
            painter.setOpacity(0.52)
        elif state & (flags.State_HasFocus | flags.State_MouseOver):
            painter.setPen(QPen(palette.highlight().color(), 2))
            painter.drawRoundedRect(box.adjusted(-1, -1, 1, 1), 3, 3)
        painter.setBrush(ink if on else base)
        painter.setPen(QPen(ink, 1.5))
        painter.drawRoundedRect(box, 2, 2)
        if on:
            pen = QPen(base, 1.8)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            p = box.center()
            if state & flags.State_NoChange:
                painter.drawLine(p - QPointF(3, 0), p + QPointF(3, 0))
            else:
                painter.drawLine(p + QPointF(-3, 0), p + QPointF(-1, 2))
                painter.drawLine(p + QPointF(-1, 2), p + QPointF(3, -2.5))
        painter.restore()
