"""Pack approved RGBA artwork directly into Windows document icons."""

import struct
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

from loudspeakerstudio.ui.export_output import png

ROOT = Path(__file__).resolve().parents[2] / "assets/icons/files"
SIZES = (16, 24, 32, 48, 64, 128, 256)


def frame(kind: str, size: int) -> bytes:
    if size in (16, 24, 32, 256):
        return (ROOT / f"{kind}{size}.png").read_bytes()
    source = QImage(str(ROOT / f"{kind}256.png"))
    image = source.scaled(
        size,
        size,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    return png(image)


def icon(kind: str) -> bytes:
    directory = bytearray(struct.pack("<HHH", 0, 1, len(SIZES)))
    images = bytearray()
    for size in SIZES:
        data = frame(kind, size)
        offset = 6 + 16 * len(SIZES) + len(images)
        directory.extend(
            struct.pack(
                "<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset
            )
        )
        images.extend(data)
    return bytes(directory + images)


if __name__ == "__main__":
    for kind in ("LSS", "LSSD", "LSSL"):
        (ROOT / f"{kind}.ico").write_bytes(icon(kind))
