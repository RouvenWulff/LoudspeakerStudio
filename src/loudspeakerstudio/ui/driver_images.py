"""Bounded raster decoding and the approved local classification artwork."""

from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QImage, QImageReader, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from loudspeakerstudio.models.drivers import PASSIVE_RADIATOR, is_radiator
from loudspeakerstudio.models.specifications import MAX_PHOTO

from .appearance import ASSETS

FILES = {
    "Tweeter": "Tweeter.svg",
    "Midrange": "Midrange.svg",
    "Midwoofer": "Midwoofer.svg",
    "Woofer": "Woofer.svg",
    "Subwoofer": "Subwoofer.svg",
    "Full Range": "Full-Range.svg",
    "Coaxial": "Coaxial.svg",
    PASSIVE_RADIATOR: "Passive-Radiator.svg",
    "": "Unclassified.svg",
}
ICONS = {key: ASSETS / "icons" / "drivers" / name for key, name in FILES.items()}


def load_photo(path: Path) -> bytes:
    with path.open("rb") as stream:
        raw = stream.read(MAX_PHOTO + 1)
    decode_photo(raw, 256)
    return raw


def decode_photo(raw: bytes, edge: int) -> QImage:
    """Read one bounded frame. Never send imported vectors to an SVG renderer."""
    if not 0 < len(raw) <= MAX_PHOTO:
        raise ValueError("Choose a photograph up to 8 MiB.")
    buf = QBuffer()
    buf.setData(raw)
    buf.open(QIODevice.OpenModeFlag.ReadOnly)
    reader = QImageReader(buf)
    reader.setAutoTransform(True)
    if bytes(reader.format().data()).lower() not in (
        b"png",
        b"jpeg",
        b"webp",
        b"bmp",
        b"gif",
        b"tiff",
        b"heic",
        b"avif",
    ):
        raise ValueError("Choose a supported raster photograph, e.g. PNG or JPEG.")
    size = reader.size()
    if (
        size.isEmpty()
        or max(size.width(), size.height()) > 10000
        or size.width() * size.height() > 16000000
    ):
        raise ValueError("Invalid image dimensions or more than 16 megapixels.")
    if max(size.width(), size.height()) > edge:
        reader.setScaledSize(
            size.scaled(edge, edge, Qt.AspectRatioMode.KeepAspectRatio)
        )
    image = reader.read()
    if image.isNull():
        raise ValueError("Cannot decode photograph.")
    return image


def thumbnail(raw: bytes) -> bytes:
    from .export_output import png

    return png(decode_photo(raw, 96))


def picture(
    category: str | None, raw: bytes | None, edge: int, ratio: float
) -> QPixmap:
    """Request device-resolution art. Missing photos fall back to local icons."""
    pixels = round(edge * ratio)
    if raw:
        try:
            pix = QPixmap.fromImage(decode_photo(raw, pixels))
            pix.setDevicePixelRatio(ratio)
            return pix
        except ValueError:
            # Projects can arrive from a platform with a different Qt codec set.
            pass
    if is_radiator(category):
        category = PASSIVE_RADIATOR
    renderer = QSvgRenderer(str(ICONS.get(category or "", ICONS[""])))
    pix = QPixmap(pixels, pixels)
    pix.fill(Qt.GlobalColor.transparent)
    with QPainter(pix) as painter:
        if renderer.isValid():
            renderer.render(painter)
        else:
            painter.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, "?")
    pix.setDevicePixelRatio(ratio)
    return pix
