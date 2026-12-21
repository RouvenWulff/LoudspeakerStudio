"""Illustrative front and axial section with independent dimension annotations."""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPaintEvent, QPen, QPolygonF, QResizeEvent
from PySide6.QtWidgets import QLineEdit, QWidget

from loudspeakerstudio.application.library_fields import MECHANICAL


class Drawing(QWidget):
    """Only the four annotations depend on the input fields."""

    def __init__(self, lines: dict[str, QLineEdit]) -> None:
        super().__init__()
        self.lines = lines
        self.setAccessibleName("Illustrative driver dimensions in millimetres")

    def stacked(self) -> bool:
        return self.width() < 2 * max(
            270,
            self.fontMetrics().horizontalAdvance("Flange thickness  1234.567 mm") + 30,
        )

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.setMinimumHeight(
            (310 if self.stacked() else 200)
            + self.fontMetrics().height() * (8 if self.stacked() else 4)
        )

    def annotation(self, index: int) -> str:
        field = MECHANICAL[index]
        raw = self.lines[field.key].text().strip()
        if len(raw) > 24:
            # Keep long decimal literals inside the label without editing the draft.
            try:
                raw = field.display(field.parse(raw))
            except ValueError:
                raw = ""
        value = f"{raw} {field.unit}" if raw else "—"
        return f"{field.label}  {value}"

    def paintEvent(self, event: QPaintEvent) -> None:
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            color = self.palette().windowText().color()
            fill = QColor(color)
            fill.setAlpha(26)
            muted = self.palette().placeholderText().color()
            point = QPointF

            def line(x: float, y: float, u: float, v: float) -> None:
                p.drawLine(point(x, y), point(u, v))

            def arrow(x: float, y: float, dx: int, dy: int) -> None:
                for side in (-2, 2):
                    line(x, y, x + dx * 6 + dy * side, y + dy * 6 + dx * side)

            stacked = self.stacked()
            width = self.width() if stacked else self.width() / 2
            line_height = self.fontMetrics().height() + 2
            margin = 30 + 2 * line_height

            def caption(x: float, y: float, index: int) -> None:
                text = self.annotation(index)
                if self.fontMetrics().horizontalAdvance(text) > width - 12:
                    text = text.replace("  ", "\n", 1)
                p.drawText(
                    QRectF(
                        x - width / 2 + 5, y - line_height, width - 10, line_height * 2
                    ),
                    Qt.AlignmentFlag.AlignCenter,
                    text,
                )

            cut, depth, thickness = 0.86, 0.42, 0.035
            sections = 2 if stacked else 1
            diameter = min(
                width - 62,
                (self.height() - sections * 2 * margin) / (1.5 if stacked else 1),
                370.0,
            )
            if diameter < 40:
                return
            cx = width / 2
            cy = self.height() / 2 - (diameter * 0.25 + margin if stacked else 0)
            r = diameter / 2
            p.setPen(QPen(color, 1.3))
            p.setBrush(fill)
            for radius in (r, r * 0.94, r * 0.82, r * 0.75, r * 0.29, r * 0.25):
                p.drawEllipse(point(cx, cy), radius, radius)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(muted, 1, Qt.PenStyle.DashLine))
            p.drawEllipse(point(cx, cy), r * cut, r * cut)
            p.setPen(QPen(color, 1))
            for index, (sign, span) in enumerate(((-1, r), (1, r * cut))):
                y = cy + sign * (r + 19)
                for side in (-1, 1):
                    edge = cx + side * span
                    line(edge, cy + sign * 3, edge, y + sign * 5)
                    arrow(edge, y, -side, 0)
                line(cx - span, y, cx + span, y)
                caption(cx, y + sign * (line_height + 8), index)

            x = cx if stacked else cx + width
            if stacked:
                cy += diameter * 0.75 + 2 * margin
            top = cy - diameter * depth / 2
            face = top + diameter * thickness
            base = face + diameter * depth
            magnet = base - diameter * 0.17
            neck = r * 0.4
            rim = r * cut
            p.setBrush(fill)
            p.setPen(QPen(color, 1.25))
            p.drawRect(QRectF(x - r, top, diameter, face - top))
            for side in (-1, 1):

                def at(dx: float, y: float) -> QPointF:
                    return point(x + side * dx, y)

                p.drawPolygon(
                    QPolygonF(
                        [
                            at(rim, face),
                            at(rim * 0.91, face),
                            at(neck * 0.74, magnet),
                            at(neck, magnet),
                            at(rim * 0.97, face + diameter * 0.04),
                        ]
                    )
                )
                p.drawLine(
                    at(r * 0.69, top), at(r * 0.17, face + (magnet - face) * 0.72)
                )
                p.drawArc(
                    QRectF(
                        x + side * r * 0.78 - r * 0.1,
                        top - r * 0.085,
                        r * 0.2,
                        r * 0.17,
                    ),
                    0,
                    180 * 16,
                )
            p.drawArc(
                QRectF(
                    x - r * 0.18,
                    face + (magnet - face) * 0.72 - r * 0.09,
                    r * 0.36,
                    r * 0.18,
                ),
                0,
                180 * 16,
            )
            for factor, y, h in (
                (0.51, magnet, 0.036),
                (0.47, magnet + 0.036 * diameter, 0.105),
                (0.42, magnet + 0.141 * diameter, 0.029),
            ):
                p.drawRect(QRectF(x - r * factor, y, diameter * factor, h * diameter))
            p.setPen(QPen(color, 1))
            right = x + r + 16
            line(x + r + 2, face, right + 6, face)
            line(x + r * 0.24, base, right + 6, base)
            line(right, face, right, base)
            arrow(right, face, 0, 1)
            arrow(right, base, 0, -1)
            line(right, base, right, base + 11)
            caption(x, base + 10 + line_height, 2)
            left = x - r - 13
            for y, side in ((top, -1), (face, 1)):
                line(left - 5, y, x - r - 1, y)
                line(left, y, left, y + side * 16)
                arrow(left, y, 0, side)
            caption(x, top - 10 - line_height, 3)
