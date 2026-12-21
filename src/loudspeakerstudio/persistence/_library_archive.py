"""Bounded whole-library ZIP transport. Nested driver payloads keep their own limits."""

import os
import shutil
import struct
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from typing import BinaryIO
from zipfile import ZIP_STORED, BadZipFile, ZipFile

from ._archive import (
    MAX_FILE,
    MIB,
    Archive,
    PersistenceError,
    check,
    decode,
    encode,
    fields,
    install,
    sequence,
)
from .datasheets import Datasheet

LIBRARY = "LoudspeakerStudio Library"
LIMIT = 10_000
BLOCK = 500
MAX_LIBRARY = 64 * 1024 * MIB
MAX_MEMBERS = 2 * LIMIT + LIMIT // BLOCK + 1
type Progress = Callable[[str, int, int], None]
type Payload = tuple[bytes, Datasheet | None]


class Cancelled(PersistenceError):
    def __init__(self) -> None:
        super().__init__("cancelled", "Library operation cancelled.")


def quiet(label: str, done: int, total: int) -> None:
    """Synchronous callers need no progress display."""


def space(folder: Path, needed: int) -> None:
    free = shutil.disk_usage(folder).free
    check(
        free >= needed,
        f"Insufficient space in {folder}. Free at least "
        f"{(needed - free + MIB - 1) // MIB} more MiB and retry.",
        "space",
    )


def _preflight(stream: BinaryIO) -> int:
    """Bound zipfile's directory allocation, including ZIP64 offsets above 2 GiB."""
    size = stream.seek(0, os.SEEK_END)
    check(
        22 <= size <= MAX_LIBRARY, "Expected a complete library up to 64 GiB.", "limit"
    )
    end = size - 22
    stream.seek(end)
    magic, disk, start, n, total, length, offset, comment = struct.unpack(
        "<4s4H2IH", stream.read(22)
    )
    check(
        magic == b"PK\x05\x06" and not (disk or start or comment) and n == total,
        "Expected one complete library ZIP without comments.",
    )
    if end >= 20:
        stream.seek(end - 20)
        locator, part, location, disks = struct.unpack("<4sIQI", stream.read(20))
        if locator == b"PK\x06\x07":
            check(
                location + 76 == end and part == 0 and disks == 1,
                "Invalid ZIP64 locator.",
            )
            end = location
            stream.seek(end)
            sig, length64, _, _, disk, start, count, actual, length, offset = (
                struct.unpack("<4sQ2H2I4Q", stream.read(56))
            )
            check(
                sig == b"PK\x06\x06"
                and length64 == 44
                and not (disk or start)
                and count == actual == total,
                "Invalid ZIP64 directory.",
            )
    check(
        0 < total <= MAX_MEMBERS and length <= 2 * MIB and offset + length == end,
        "Invalid or oversized library directory.",
        "limit",
    )
    return int(total)


@contextmanager
def archive(path: Path | bytes) -> Iterator[tuple[Archive, int, list[str]]]:
    try:
        stream: BinaryIO
        with path.open("rb") if isinstance(path, Path) else BytesIO(path) as stream:
            count = _preflight(stream)
            with ZipFile(stream) as z:
                check(
                    len(z.filelist) == len(z.NameToInfo) == count,
                    "Invalid or duplicate library members.",
                )
                for item in z.infolist():
                    # Each member is small. Only its starting offset may need ZIP64.
                    extra = item.extra
                    check(
                        item.filename == item.orig_filename
                        and not item.flag_bits
                        and not item.comment
                        and item.compress_type == ZIP_STORED
                        and item.file_size == item.compress_size <= MAX_FILE
                        and (
                            not extra
                            or extra == struct.pack("<HHQ", 1, 8, item.header_offset)
                        ),
                        "Unsupported library member or encoding.",
                    )
                a = Archive(z)
                manifest = decode(a.read("manifest.json"), "manifest.json")
                check(manifest.get("format") == LIBRARY, "Expected a complete library.")
                version = manifest.get("schema")
                check(
                    type(version) is int and version in (1, 2, 3),
                    "Unsupported library version. Try a newer LoudspeakerStudio.",
                )
                if version == 3:
                    fields(manifest, "format schema count blocks")
                    n = manifest["count"]
                    check(
                        type(n) is int and 0 <= n <= LIMIT,
                        "Library exceeds 10,000 drivers.",
                    )
                    blocks = sequence(manifest["blocks"], LIMIT // BLOCK)
                    check(
                        len(blocks) == (n + BLOCK - 1) // BLOCK,
                        "Incomplete library inventory.",
                    )
                    yield a, n, blocks
                    check(not a.remaining, "Unreferenced library members.")
                else:
                    # Legacy records are opened through the original, stricter reader.
                    yield a, -1, []
    except (
        OSError,
        ValueError,
        BadZipFile,
        NotImplementedError,
        EOFError,
        struct.error,
        OverflowError,
        KeyError,
    ) as exc:
        raise PersistenceError("archive", f"Cannot read library: {exc}") from exc


def payloads(
    a: Archive, count: int, blocks: list[str], progress: Progress
) -> Iterator[Payload]:
    for group, digest in enumerate(blocks):
        name = f"index/{group}.json"
        data = fields(decode(a.read(name, digest), name), "drivers")
        rows = sequence(data["drivers"], BLOCK)
        check(len(rows) == min(BLOCK, count - group * BLOCK), "Missing driver records.")
        for local, value in enumerate(rows):
            i = group * BLOCK + local
            progress("Checking drivers", i, count)
            row = fields(value, "sha256 pdf")
            raw = a.read(f"drivers/{i}.lssd", row["sha256"])
            pdf = None
            if row["pdf"] is not None:
                descriptor = fields(row["pdf"], "name sha256")
                pdf = Datasheet(
                    descriptor["name"],
                    a.read(f"datasheets/{i}.pdf", descriptor["sha256"]),
                )
            yield raw, pdf


def write_library(
    path: Path,
    count: int,
    size: int,
    items: Iterable[Payload],
    verify: Callable[[Path], None],
    progress: Progress,
) -> None:
    """Store the verified SQLite payloads directly, with bounded blocks of hashes."""
    estimate = size + 4096 * (count + 1)
    check(
        count <= LIMIT and estimate <= MAX_LIBRARY,
        "Library exceeds 10,000 drivers or 64 GiB.",
        "limit",
    )
    space(path.parent, estimate)

    def write(a: Archive) -> None:
        groups: list[str] = []
        rows = []
        written = 0
        for i, (raw, pdf) in enumerate(items):
            progress("Exporting drivers", i, count)
            a.z.writestr(f"drivers/{i}.lssd", raw)
            if pdf:
                a.z.writestr(f"datasheets/{i}.pdf", pdf.data)
            rows.append(
                {
                    "sha256": sha256(raw).hexdigest(),
                    "pdf": {"name": pdf.name, "sha256": pdf.digest} if pdf else None,
                }
            )
            written += 1
            if len(rows) == BLOCK or written == count:
                index = encode({"drivers": rows})
                a.z.writestr(f"index/{len(groups)}.json", index)
                groups.append(sha256(index).hexdigest())
                rows.clear()
        check(written == count, "Incomplete library export.")
        a.z.writestr(
            "manifest.json",
            encode({"format": LIBRARY, "schema": 3, "count": count, "blocks": groups}),
        )

    install(path, write, verify, large_library=True)
