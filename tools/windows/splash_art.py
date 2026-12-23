"""Generate the native launcher's bitmap from the original installer letterforms."""

from pathlib import Path

from PySide6.QtCore import QRectF
from PySide6.QtGui import (
    QColor,
    QFont,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)


def render(assets: Path, version: str) -> QImage:
    """Illustrative curves, independent of simulation results."""
    scale = 3
    image = QImage(540 * scale, 260 * scale, QImage.Format.Format_RGB32)
    image.fill(QColor("#151A20"))
    with QPainter(image) as p:
        p.scale(scale, scale)
        p.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
        )
        glow = QLinearGradient(0, 0, 490, 300)
        glow.setColorAt(0, QColor("#242A32"))
        glow.setColorAt(1, QColor("#101820"))
        p.fillRect(0, 0, 540, 260, glow)
        p.setPen(QPen(QColor(160, 188, 216, 25), 0.6))
        for y in range(16, 229, 24):
            p.drawLine(0, y, 540, y)
        for x in range(0, 541, 180):
            for i in [0, 54, 86, 108, 126, 140, 152, 163, 172]:
                p.drawLine(x + i, 0, x + i, 226)
        for path, color in [
            (
                (0, 139, 145, 139, 212, 137, 261, 155, 314, 174, 312, 211, 400, 234),
                "#597882",
            ),
            (
                (105, 237, 189, 234, 222, 159, 316, 152, 397, 143, 468, 144, 540, 140),
                "#515F70",
            ),
            (
                (0, 209, 111, 205, 88, 122, 193, 138, 276, 150, 279, 120, 366, 132),
                "#C04D57",
            ),
        ]:
            a = QPainterPath()
            a.moveTo(*path[:2])
            a.cubicTo(*path[2:8])
            a.cubicTo(*path[8:])
            if path[0:2] == (0, 209):
                a.cubicTo(433, 143, 457, 108, 552, 144)
            p.setPen(QPen(QColor(color), 1.25))
            p.drawPath(a)
        fade = QLinearGradient(0, 0, 0, 253)
        for stop, alpha in ((0, 110), (0.28, 240), (0.56, 40), (0.9, 200), (1, 255)):
            fade.setColorAt(stop, QColor(28, 33, 40, alpha))
        p.fillRect(0, 0, 540, 260, fade)
        logo = QImage(str(assets / "logo.png"))
        if logo.width() != 1800 or logo.height() != 580:
            raise ValueError("Check original logo bounds")
        width = 384
        x = (540 - width) // 2
        for left, right, color in ((350, 1092, "#f7f9fd"), (1092, 1456, "#ff1c31")):
            letters = logo.copy(left, 290, right - left, 100)
            with QPainter(letters) as tint:
                tint.setCompositionMode(
                    QPainter.CompositionMode.CompositionMode_SourceIn
                )
                tint.fillRect(letters.rect(), QColor(color))
            p.drawImage(
                QRectF(
                    x + (left - 350) * width / 1106,
                    63,
                    letters.width() * width / 1106,
                    100 * width / 1106,
                ),
                letters,
            )
        font = QFont("Segoe UI")
        font.setPixelSize(13)
        p.setFont(font)
        p.setPen(QColor("#B4C0CD"))
        p.drawText(26, 236, version.replace("a", " Alpha "))
    return image
