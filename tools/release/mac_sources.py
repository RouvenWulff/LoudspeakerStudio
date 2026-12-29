"""Preserve Mac Qt sources and notices alongside the Windows dependency set."""

import hashlib
import json
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

NOTICE = re.compile(
    r"(^|/)(licenses/[^/]+|licen[cs]e|copying|copyright|notice|qt_attribution\.json)"
    r"([.\-_][^/]*)?$",
    re.IGNORECASE,
)


def source(cache: Path, name: str, origin: dict[str, str]) -> Path:
    """Download only missing source tarballs, never overwrite mismatched inputs."""
    url = origin["url"]
    if (
        not re.fullmatch(r"[a-z-]+-everywhere-src-[\d.]+\.tar\.xz", name)
        or not url.startswith("https://download.qt.io/")
        or not url.endswith("/" + name)
    ):
        raise ValueError(f"Unexpected macOS source URL for {name}")
    file = cache / name
    if file.is_symlink():
        raise ValueError(f"Unexpected source link: {name}")
    if not file.exists():
        cache.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=cache) as tmp:
            new = Path(tmp) / name
            subprocess.run(
                ["curl", "-fsSL", "--proto", "=https", "--retry", "3", "-o", new, url],
                check=True,
            )
            check(new, origin["sha256"])
            file.hardlink_to(new)
    else:
        check(file, origin["sha256"])
    return file


def check(path: Path, expected: str) -> None:
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(f"Invalid macOS source digest: {path.name}")


def notices(path: Path) -> bytes:
    """Read bundled notices without extracting any upstream paths or links."""
    result = bytearray()
    with tarfile.open(path, "r:xz") as tar:
        for entry in tar:
            if entry.isfile() and NOTICE.search(entry.name):
                item = tar.extractfile(entry)
                if item is None:
                    raise ValueError(f"Unreadable notice: {entry.name}")
                with item:
                    result.extend(f"\n--- {entry.name} ---\n".encode())
                    result.extend(item.read())
    if not result:
        raise ValueError(f"Missing macOS notices: {path.name}")
    return bytes(result)


def cached_notices(path: Path, expected: str) -> bytes:
    """Cache generated notices only when their independently pinned digest agrees."""
    existing = path.with_suffix(".notices")
    if existing.is_symlink():
        raise ValueError(f"Unexpected notice link: {path.name}")
    if not existing.exists():
        with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
            new = Path(tmp) / existing.name
            new.write_bytes(notices(path))
            check(new, expected)
            existing.hardlink_to(new)
    text = existing.read_bytes()
    if hashlib.sha256(text).hexdigest() != expected:
        raise ValueError(f"Invalid macOS notices: {path.name}")
    return text


def append_sources(
    archive: ZipFile,
    hashes: dict[str, str],
    cache: Path,
    pins: dict[str, dict[str, str]],
) -> None:
    """Add the independently pinned Apple dependency set to the source ZIP."""
    folder = Path(os.environ.get("LSS_MAC_SOURCE_CACHE", cache / "macos-6.11.3"))
    index = "macOS/UPSTREAM.json"
    payload = json.dumps(pins, sort_keys=True, indent=2).encode()
    archive.writestr(ZipInfo(index), payload)
    hashes[index] = hashlib.sha256(payload).hexdigest()
    for name, origin in sorted(pins.items()):
        path = source(folder, name, origin)
        member = f"macOS/{name}"
        with (
            path.open("rb") as src,
            archive.open(ZipInfo(member), "w", force_zip64=True) as dst,
        ):
            shutil.copyfileobj(src, dst, 1024 * 1024)
        hashes[member] = origin["sha256"]
        text = cached_notices(path, origin["notices_sha256"])
        key = f"macOS/Notices/{name.split('-everywhere')[0]}.txt"
        archive.writestr(ZipInfo(key), text, compress_type=ZIP_DEFLATED)
        hashes[key] = hashlib.sha256(text).hexdigest()
