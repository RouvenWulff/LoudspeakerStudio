"""One global deviation marker shared by the live chart and document renderer."""

from collections.abc import Callable

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen

from .appearance import Theme


def wash(color: QColor) -> QColor:
    ink = QColor(color)
    ink.setAlpha(31)
    return ink


def label_rect(
    point: QPointF,
    area: QRectF,
    text: str,
    font: QFont,
    legend: QRectF,
    blocked: Callable[[QRectF], bool],
) -> QRectF:
    """Prefer nearby clear positions. Never use space reserved for the legend."""
    title, detail = text.split("\n")
    bold = QFont(font)
    bold.setBold(True)
    head, body = QFontMetricsF(bold), QFontMetricsF(font)
    width = max(head.horizontalAdvance(title), body.horizontalAdvance(detail)) + 18
    height = 2 * max(head.height(), body.height()) + 6
    box = area.adjusted(3, 3, -3, -3)
    if body.horizontalAdvance(detail) + 18 > box.width() or height > box.height():
        return QRectF()
    width = min(width, box.width())

    def candidates(pos: float, length: float, low: float, high: float) -> set[float]:
        # Try intermediate gaps too. A small peak in a dense cluster near zero
        # should not need a leader all the way to the top of the diagram.
        gaps = (10, height, 2 * height, 3 * height, 4 * height)
        return {
            min(high - length, max(low, value))
            for value in (
                *(pos - length - gap for gap in gaps),
                *(pos + gap for gap in gaps),
                pos - length / 2,
                low,
                high - length,
            )
        }

    # The closest side at either edge points into the plot. Near a corner,
    # try both adjacent sides and their diagonal before more distant options.
    xs = candidates(point.x(), width, box.left(), box.right())
    ys = candidates(point.y(), height, box.top(), box.bottom())
    options: list[tuple[float, QRectF]] = []
    obstacle = legend.adjusted(-3, -3, 3, 3) if not legend.isEmpty() else legend
    for x in xs:
        for y in ys:
            r = QRectF(x, y, width, height)
            if r.intersects(obstacle) or r.adjusted(-6, -6, 6, 6).contains(point):
                continue
            nearest = QPointF(
                max(r.left(), min(point.x(), r.right())),
                max(r.top(), min(point.y(), r.bottom())),
            )
            distance = (point - nearest).manhattanLength()
            if (
                QRectF(point, nearest)
                .normalized()
                .adjusted(-1, -1, 1, 1)
                .intersects(obstacle)
            ):
                distance += 150
            options.append((distance, r))
    if not options:
        return QRectF()
    options.sort(key=lambda item: (item[0], item[1].y(), item[1].x()))
    for _, rect in options:
        if not blocked(rect):
            return rect
    return options[0][1]


def caption(p: QPainter, rect: QRectF, text: str, color: QColor, theme: Theme) -> None:
    if rect.isEmpty():
        return
    p.save()
    p.setBrush(QColor(theme.header))
    p.setPen(QPen(QColor(theme.border), 1))
    p.drawRoundedRect(rect, 4, 4)
    p.fillRect(QRectF(rect.x() + 4, rect.y() + 3, 3, rect.height() - 6), color)
    p.setPen(QColor(theme.text))
    row = rect.adjusted(11, 3, -5, -3)
    row.setHeight(row.height() / 2)
    font = p.font()
    for i, line in enumerate(text.splitlines()):
        font.setBold(i == 0)
        p.setFont(font)
        if i == 0:
            line = p.fontMetrics().elidedText(
                line, Qt.TextElideMode.ElideRight, int(row.width())
            )
        p.drawText(
            row, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, line
        )
        row.translate(0, row.height())
    p.restore()
