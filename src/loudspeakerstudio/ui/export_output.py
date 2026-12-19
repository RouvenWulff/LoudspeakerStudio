"""Checked, atomic output and vector PDF pages shared by both exporters."""

import re
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QMarginsF, QPointF, QRectF, QSaveFile
from PySide6.QtGui import (
    QColor,
    QFontMetricsF,
    QImage,
    QImageWriter,
    QPageLayout,
    QPageSize,
    QPainter,
    QPdfWriter,
)

from .appearance import Theme, title_font

PAPERS = {
    "A4": QPageSize.PageSizeId.A4,
    "US Letter": QPageSize.PageSizeId.Letter,
    "A3": QPageSize.PageSizeId.A3,
}


def page(paper: str, landscape: bool) -> QPageLayout:
    orientation = QPageLayout.Orientation
    return QPageLayout(
        QPageSize(PAPERS[paper]),
        orientation.Landscape if landscape else orientation.Portrait,
        QMarginsF(24, 24, 24, 24),
    )


def pdf(layout: QPageLayout, draw: Callable[[QPainter, QPdfWriter], None]) -> bytes:
    buffer = QBuffer()
    if not buffer.open(QIODevice.OpenModeFlag.WriteOnly):
        raise OSError(buffer.errorString())
    writer = QPdfWriter(buffer)
    writer.setResolution(96)
    if not writer.setPageLayout(layout):
        raise ValueError("Invalid page layout")
    painter = QPainter()
    if not painter.begin(writer):
        raise OSError("Cannot start PDF")
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        draw(painter, writer)
    finally:
        ok = painter.end()
    content = bytes(buffer.data().data())
    if not ok or not content.rstrip().endswith(b"%%EOF"):
        raise OSError("Incomplete PDF")
    return content


def png(image: QImage) -> bytes:
    buffer = QBuffer()
    if not buffer.open(QIODevice.OpenModeFlag.WriteOnly) or not QImageWriter(
        buffer, b"png"
    ).write(image):
        raise OSError("Cannot encode PNG")
    return bytes(buffer.data().data())


def suggestion(name: str, number: int, content: str, fmt: str) -> str:
    clean = re.sub(r'[\x00-\x1f<>:"/\\|?*\s]+', "_", name).strip(" ._") or "Untitled"
    clean = clean.encode()[:140].decode(errors="ignore")
    return f"{clean}_V{number}_{content.replace(' ', '_')}.{fmt.lower()}"


def destination(path: Path, fmt: str, project: Path | None) -> Path:
    suffix = "." + fmt.lower()
    if not path.suffix:
        path = path.with_suffix(suffix)
    if (
        path.suffix.lower() != suffix
        or path.is_symlink()
        or not path.parent.is_dir()
        or re.search(r'[\x00-\x1f<>:"/\\|?*]', path.name)
        or path.exists()
        and not path.is_file()
        or project
        and (
            path.resolve() == project.resolve()
            or project.exists()
            and path.exists()
            and path.samefile(project)
        )
    ):
        raise ValueError(f"Choose a regular {suffix} file in an existing folder.")
    if path.exists():
        with path.open("rb") as stream:
            if stream.read(4) == b"PK\x03\x04":
                raise ValueError(
                    "Choose a destination outside existing project archives."
                )
    return path


def write_output(path: Path, data: bytes) -> None:
    if not data:
        raise ValueError("No export data")
    file = QSaveFile(str(path))
    file.setDirectWriteFallback(False)
    if not file.open(QIODevice.OpenModeFlag.WriteOnly):
        raise OSError(file.errorString())
    if file.write(data) != len(data):
        file.cancelWriting()
        raise OSError(file.errorString())
    if not file.commit():
        raise OSError(file.errorString())


def wrap(text: str, width: float, fm: QFontMetricsF) -> list[str]:
    """Wrap words where possible and split an overlong designation as needed."""
    lines = []
    for paragraph in text.split("\n"):
        line = ""
        for char in paragraph:
            if line and fm.horizontalAdvance(line + char) > width:
                split = line.rfind(" ") + 1 or len(line)
                lines.append(line[:split])
                line = line[split:]
                if line and fm.horizontalAdvance(line + char) > width:
                    lines.append(line)
                    line = ""
            line += char
        lines.append(line)
    return lines


def wordmark(p: QPainter, theme: Theme, box: QRectF) -> None:
    """Right-align the application's two runs of vector text."""
    p.save()
    font = title_font(brand=True)
    font.setPixelSize(round(box.height() * 0.70))
    p.setFont(font)
    fm = QFontMetricsF(font)
    first = "Loudspeaker"
    second = "Studio"
    x = box.right() - fm.horizontalAdvance(first) - fm.horizontalAdvance(second)
    y = box.center().y() + (fm.ascent() - fm.descent()) / 2
    p.setPen(QColor(theme.text))
    p.drawText(QPointF(x, y), first)
    p.setPen(QColor(theme.wordmark))
    p.drawText(QPointF(x + fm.horizontalAdvance(first), y), second)
    p.restore()
