"""Opaque PDF attachments. Only validate the envelope, never interpret content."""

import re
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path

MAX_PDF = 16 * 1024**2


def validate_filename(name: str) -> None:
    if (
        not isinstance(name, str)
        or not 4 < len(name) <= 255
        or not name.lower().endswith(".pdf")
        or re.search(r"[/\\:\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]", name)
    ):
        raise ValueError("Choose a PDF with a plain filename.")


@dataclass(frozen=True, slots=True)
class Datasheet:
    name: str
    data: bytes = field(repr=False)

    def __post_init__(self) -> None:
        validate_filename(self.name)
        raw = self.data
        if not isinstance(raw, bytes) or len(raw) > MAX_PDF:
            raise ValueError("Choose a PDF up to 16 MiB.")
        end = re.search(rb"startxref\s+([0-9]{1,10})\s+%%EOF\s*\Z", raw[-4096:])
        if not re.match(rb"%PDF-(?:1\.[0-7]|2\.0)[\r\n]", raw) or not end:
            raise ValueError("Missing or invalid PDF header or trailer.")
        offset = int(end[1])
        block = raw[offset : offset + 4096]
        table = re.match(rb"xref\s+\d+\s+\d+\s+\d{10}\s+\d{5}\s+[nf]", block)
        stream = re.match(rb"\d+\s+\d+\s+obj\s*<<", block)
        if not (
            0 < offset < len(raw)
            and b"endobj" in raw
            and re.search(rb"/Root\s+\d+\s+\d+\s+R\b", raw)
            and (
                (table and raw.find(b"trailer", offset) >= 0)
                or (stream and re.search(rb"/Type\s*/XRef\b", block))
            )
        ):
            raise ValueError("Missing or invalid PDF cross-reference.")

    @property
    def digest(self) -> str:
        return sha256(self.data).hexdigest()

    @classmethod
    def read(cls, path: Path) -> "Datasheet":
        validate_filename(path.name)
        with path.open("rb") as file:
            return cls(path.name, file.read(MAX_PDF + 1))
