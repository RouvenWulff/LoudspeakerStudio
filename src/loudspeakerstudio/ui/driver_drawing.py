"""Illustrative front and axial section with independent dimension annotations."""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPaintEvent, QPen, QPolygonF
from PySide6.QtWidgets import QLineEdit, QWidget

from loudspeakerstudio.application.library_fields import MECHANICAL


class Drawing(QWidget):
    """Use one pixel scale. Limit extreme proportions to keep labels legible."""

    def __init__(self, lines: dict[str, QLineEdit]) -> None:
        super().__init__()
        self.lines = lines
        self.setMinimumHeight(270)
        self.setMaximumHeight(484)
        self.setAccessibleName("Illustrative driver dimensions in millimetres")

    def proportions(self) -> tuple[float, float, float]:
        def ratio(index: int, default: float, low: float, high: float) -> float:
            try:
                base = MECHANICAL[0].parse(self.lines["diameter_m"].text())
                f = MECHANICAL[index]
                value = f.parse(self.lines[f.key].text())
                if base and base > 0 and value and value > 0:
                    return min(high, max(low, value / base))
            except ValueError:
                # The form reports incomplete and invalid edits separately.
                return default
            return default

        return (
            ratio(1, 0.86, 0.54, 0.96),
            ratio(2, 0.42, 0.28, 0.68),
            ratio(3, 0.035, 0.02, 0.09),
        )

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

            def caption(x: float, y: float, text: str, width: int) -> None:
                clean = p.fontMetrics().elidedText(
                    text, Qt.TextElideMode.ElideRight, width
                )
                p.drawText(
                    QRectF(x - width / 2, y - 11, width, 22),
                    Qt.AlignmentFlag.AlignCenter,
                    clean,
                )

            def dim(key: str) -> str:
                raw = self.lines[key].text().strip()
                return raw + " mm" if raw else "—"

            cut, depth, thickness = self.proportions()
            diameter = min(self.width() / 2 - 72, self.height() - 106, 370.0)
            if diameter < 40:
                return
            cx = self.width() * 0.25 - 6
            cy = self.height() / 2
            r = diameter / 2
            p.setPen(QPen(color, 1.3))
            p.setBrush(fill)
            for radius in (r, r * 0.94, r * 0.82, r * 0.75, r * 0.29, r * 0.25):
                p.drawEllipse(point(cx, cy), radius, radius)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(muted, 1, Qt.PenStyle.DashLine))
            p.drawEllipse(point(cx, cy), r * cut, r * cut)
            p.setPen(QPen(color, 1))
            for sign, width, key, text in (
                (-1, r, "diameter_m", "Outer"),
                (1, r * cut, "cutout_m", "Cutout"),
            ):
                y = cy + sign * (r + 19)
                for side in (-1, 1):
                    edge = cx + side * width
                    line(edge, cy + sign * 3, edge, y + sign * 5)
                    arrow(edge, y, -side, 0)
                line(cx - width, y, cx + width, y)
                caption(
                    cx, y + sign * 16, text + " Ø " + dim(key), int(self.width() * 0.45)
                )

            x = self.width() * 0.75 - 8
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
            caption(x, base + 22, "Depth " + dim("depth_m"), int(self.width() * 0.44))
            left = x - r - 13
            for y, side in ((top, -1), (face, 1)):
                line(left - 5, y, x - r - 1, y)
                line(left, y, left, y + side * 16)
                arrow(left, y, 0, side)
            caption(x, top - 28, "Flange " + dim("flange_m"), int(self.width() * 0.44))
