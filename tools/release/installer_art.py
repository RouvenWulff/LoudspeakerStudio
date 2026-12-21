"""Render installer-only branding without changing the portable payload."""

from pathlib import Path

from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer


def render_banner(assets: Path, output: Path) -> None:
    """Prepare supersampled, version-independent artwork for Inno's runtime canvas."""
    art = QSvgRenderer(str(assets / "installer/banner.svg"))
    logo = QImage(str(assets / "logo.png"))
    if not art.isValid() or (logo.width(), logo.height()) != (1800, 580):
        raise ValueError("Check installer artwork and wordmark bounds")

    image = QImage(2160, 416, QImage.Format.Format_RGB32)
    image.fill(QColor("#101a26"))
    with QPainter(image) as painter:
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        art.render(painter)
        # Keep the original letter shapes and spacing. Tint only their alpha masks.
        for left, right, color in ((350, 1092, "#f7f9fd"), (1092, 1456, "#ff1c31")):
            letters = logo.copy(left, 290, right - left, 100)
            with QPainter(letters) as tint:
                tint.setCompositionMode(
                    QPainter.CompositionMode.CompositionMode_SourceIn
                )
                tint.fillRect(letters.rect(), QColor(color))
            painter.drawImage(
                QRectF(84 + (left - 350) * 0.76, 80, letters.width() * 0.76, 76),
                letters,
            )
    if not image.save(str(output)):
        raise OSError(f"Cannot write setup banner to {output}")
