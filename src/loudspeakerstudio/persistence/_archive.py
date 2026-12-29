"""Bounded ZIP storage, strict JSON and atomic installation for native files."""

import json
import math
import os
import re
import struct
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any, BinaryIO, cast
from uuid import UUID
from zipfile import ZIP_STORED, BadZipFile, ZipFile

type Object = dict[str, Any]
MIB = 1024**2
MAX_FILE = 256 * MIB
MAX_ENTRY = 64 * MIB
MAX_JSON = 8 * MIB
MAX_ENTRIES = 8192
MAX_SEQUENCE = 8192
_MEMBER = re.compile(
    r"(manifest|project|references|drivers)\.json|samples/[0-9]+\.f64|"
    r"(sources|photos)/[0-9]+\.bin|datasheets/[0-9]+\.pdf"
)


class PersistenceError(Exception):
    """Stable category and optional member name for application diagnostics."""

    def __init__(self, code: str, message: str, entry: str | None = None) -> None:
        self.code = code
        self.entry = entry
        super().__init__(f"{entry}: {message}" if entry else message)


def check(
    valid: bool, message: str, code: str = "invalid_data", entry: str | None = None
) -> None:
    if not valid:
        raise PersistenceError(code, message, entry)


def uid(value: Any) -> UUID:
    check(isinstance(value, str), "Expected UUID text")
    return UUID(value)


def fields(value: Any, names: str) -> Object:
    check(
        isinstance(value, dict) and set(value) == set(names.split()),
        f"Expected exactly these fields: {names}",
    )
    return cast(Object, value)


def sequence(value: Any, limit: int = MAX_SEQUENCE) -> list[Any]:
    check(isinstance(value, list), "Expected a list")
    check(len(value) <= limit, "Too many items", "limit")
    return cast(list[Any], value)


def boolean(value: Any) -> bool:
    check(type(value) is bool, "Expected a boolean")
    return cast(bool, value)


def scalar(value: Any) -> float:
    check(
        type(value) in (float, int) and math.isfinite(value) and float(value) == value,
        "Expected a finite float64 number",
    )
    return float(value)


def _unique(pairs: list[tuple[str, Any]]) -> Object:
    obj = dict(pairs)
    check(len(obj) == len(pairs), "Duplicate JSON key", "json")
    return obj


def _float(token: str) -> float:
    value = float(token)
    if not math.isfinite(value) or (
        value == 0 and any(c in "123456789" for c in token.lower().split("e")[0])
    ):
        raise ValueError("Invalid or out-of-range JSON number")
    return value


def encode(data: Object) -> bytes:
    return json.dumps(
        data, allow_nan=False, ensure_ascii=False, separators=(",", ":")
    ).encode()


def check_json_limits(raw: bytes, name: str) -> None:
    check(len(raw) <= MAX_JSON, "JSON too large", "limit", name)
    check(
        raw.count(b",") + raw.count(b"[") + raw.count(b"{") <= 250000,
        "JSON too complex",
        "limit",
        name,
    )


def decode(raw: bytes, name: str) -> Object:
    check_json_limits(raw, name)
    try:
        data = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_unique,
            parse_float=_float,
            parse_constant=_float,
        )
        check(isinstance(data, dict), "Expected a JSON object", "json", name)
        # Reject unpaired surrogate escapes even in otherwise valid JSON.
        encode(data)
        return cast(Object, data)
    except (ValueError, RecursionError) as exc:
        raise PersistenceError("json", "Invalid UTF-8 JSON", name) from exc


class Archive:
    """Each payload has a single owner and can be consumed only once."""

    def __init__(self, z: ZipFile) -> None:
        self.z = z
        self.remaining = set(z.namelist())
        self.size = 0

    def put_samples(self, name: str, size: int, pack: Callable[[], bytes]) -> str:
        return self.put(name, pack())

    def put(self, name: str, data: bytes) -> str:
        self.size += len(data)
        check(
            len(data) <= MAX_ENTRY
            and self.size <= MAX_FILE
            and len(self.z.filelist) < MAX_ENTRIES,
            "Archive resource limit exceeded",
            "limit",
            name,
        )
        self.z.writestr(name, data)
        return sha256(data).hexdigest()

    def read(self, name: str, digest: str | None = None) -> bytes:
        check(name in self.remaining, "Missing or reused member", "missing", name)
        self.remaining.remove(name)
        info = self.z.getinfo(name)
        if name.endswith(".pdf"):
            from .datasheets import MAX_PDF

            check(info.file_size <= MAX_PDF, "PDF too large", "limit", name)
        if name.endswith(".json"):
            check(info.file_size <= MAX_JSON, "JSON too large", "limit", name)
        data = self.z.read(info)
        check(len(data) == info.file_size, "Truncated member", "corrupt", name)
        if name != "manifest.json":
            check(
                sha256(data).hexdigest() == digest,
                "Checksum mismatch",
                "integrity",
                name,
            )
        return data


def _preflight(stream: BinaryIO) -> int:
    # Bound the central directory before zipfile builds its entry list.
    size = stream.seek(0, os.SEEK_END)
    check(
        22 <= size <= MAX_FILE,
        "Invalid project file size",
        "limit" if size > MAX_FILE else "archive",
    )
    stream.seek(-22, os.SEEK_END)
    magic, disk, start, count, total, length, offset, comment = struct.unpack(
        "<4s4H2IH", stream.read(22)
    )
    check(
        magic == b"PK\x05\x06"
        and not (disk or start or comment)
        and count == total
        and offset + length == size - 22,
        "Expected a single complete ZIP archive",
        "archive",
    )
    check(
        total <= MAX_ENTRIES and length <= MIB, "ZIP directory exceeds limits", "limit"
    )
    # The native format uses only plain local entries, never a ZIP64 locator.
    if size >= 42:
        stream.seek(-42, os.SEEK_END)
        check(stream.read(4) != b"PK\x06\x07", "ZIP64 is unsupported", "archive")
    return int(total)


@contextmanager
def reading(path: Path | bytes) -> Iterator[Archive]:
    with _opening(path) as archive:
        yield archive
        check(not archive.remaining, "Unreferenced archive members", "archive")


def manifest_only(path: Path) -> Object:
    """Inspect an overwrite destination without decoding its measurements."""
    with _opening(path) as archive:
        return decode(archive.read("manifest.json"), "manifest.json")


@contextmanager
def _opening(path: Path | bytes) -> Iterator[Archive]:
    try:
        stream: BinaryIO
        with path.open("rb") if isinstance(path, Path) else BytesIO(path) as stream:
            count = _preflight(stream)
            with ZipFile(stream) as z:
                infos = z.infolist()
                check(len(infos) == count, "Invalid ZIP entry count", "archive")
                check(
                    len(set(z.namelist())) == len(infos),
                    "Duplicate ZIP member",
                    "archive",
                )
                check(
                    sum(i.file_size for i in infos) <= MAX_FILE,
                    "Project too large",
                    "limit",
                )
                for i in infos:
                    check(
                        i.orig_filename == i.filename
                        and bool(_MEMBER.fullmatch(i.filename)),
                        "Unexpected archive path",
                        "archive",
                    )
                    check(
                        i.compress_type == ZIP_STORED
                        and i.compress_size == i.file_size
                        and not i.flag_bits
                        and not i.extra,
                        "Unsupported ZIP encoding",
                        "archive",
                        i.filename,
                    )
                    check(
                        i.file_size <= MAX_ENTRY,
                        "Member too large",
                        "limit",
                        i.filename,
                    )
                yield Archive(z)
    except OSError as exc:
        raise PersistenceError("io", str(exc)) from exc
    except (
        BadZipFile,
        struct.error,
        EOFError,
        UnicodeError,
        NotImplementedError,
    ) as exc:
        raise PersistenceError("archive", f"Invalid archive: {exc}") from exc
    except (ValueError, TypeError, KeyError, OverflowError, RecursionError) as exc:
        raise PersistenceError("invalid_data", f"Invalid project: {exc}") from exc


def install(
    path: Path,
    write: Callable[[Archive], None],
    validate: Callable[[Path], object],
    *,
    large_library: bool = False,
) -> None:
    """Finish, flush, close and independently reopen before replacing the target."""
    tmp = None
    try:
        with NamedTemporaryFile(
            dir=path.parent, prefix=".lss-", delete=False
        ) as stream:
            tmp = Path(stream.name)
            with ZipFile(
                stream, "w", compression=ZIP_STORED, allowZip64=large_library
            ) as z:
                write(Archive(z))
            stream.flush()
            os.fsync(stream.fileno())
        validate(tmp)
        os.replace(tmp, path)
        tmp = None
    except OSError as exc:
        raise PersistenceError("io", str(exc)) from exc
    except (TypeError, ValueError, OverflowError, KeyError) as exc:
        raise PersistenceError("serialization", str(exc)) from exc
    finally:
        if tmp is not None:
            try:
                tmp.unlink(missing_ok=True)
            except OSError as exc:
                raise PersistenceError(
                    "cleanup", f"Could not remove temporary file: {exc}"
                ) from exc
