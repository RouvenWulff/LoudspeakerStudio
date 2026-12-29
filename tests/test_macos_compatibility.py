"""Audit-H deployment and source-companion gates."""

import hashlib
import io
import json
import tarfile
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import pytest
from release.mac_sources import append_sources, notices, source
from release.macos import native_files
from release.package import LOCK, deployment_floor, member


def test_mac_minimum_tracks_native_inputs_and_test_platform() -> None:
    assert deployment_floor("15.0.0", "15.5") == "15.5.0"
    assert deployment_floor("15.0.0", "15.7.2") == "15.7.2"
    assert deployment_floor("15.0.0", "26.0") == "26.0.0"
    for native, host in (
        ("15.0.0", "14.4"),
        ("15.0.0", ""),
        ("15.0.0", "15.7b2"),
        ("26.0.0", "26.0"),
        ("14.4.0", "15.5"),
    ):
        with pytest.raises(ValueError):
            deployment_floor(native, host)


def test_native_floor_is_highest_target_not_sdk_or_wheel_tag(tmp_path: Path) -> None:
    for name in ("libqcocoa.dylib", "QtCore.abi3.so"):
        (tmp_path / name).write_bytes(b"\xcf\xfa\xed\xfe")
    loads = {
        "libqcocoa.dylib": "LC_VERSION_MIN_MACOSX\n cmdsize 16\nversion 14.4\nsdk 26.0",
        "QtCore.abi3.so": "cmd LC_BUILD_VERSION\n minos 15.0\n sdk 26.2",
    }

    def inspect(tool: str, *args: str | Path) -> str:
        if tool == "lipo":
            return "x86_64"
        return "" if tool == "codesign" else loads[Path(args[-1]).name]

    with patch("release.macos.command", side_effect=inspect):
        assert native_files(tmp_path, "x86_64") == ("15.0.0", 2)
        with pytest.raises(ValueError, match="architecture"):
            native_files(tmp_path, "arm64")
        loads["QtCore.abi3.so"] = "cmd LC_BUILD_VERSION\n sdk 26.2"
        with pytest.raises(ValueError, match="deployment target"):
            native_files(tmp_path, "x86_64")


def test_mac_dependency_archive_is_pinned_and_nonextracting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LSS_MAC_SOURCE_CACHE", str(tmp_path))
    name = "qtsvg-everywhere-src-6.11.3.tar.xz"
    item = tmp_path / name
    with tarfile.open(item, "w:xz") as tar:
        for path in ("module/LICENSES/example.txt", "../NOTICE"):
            info = tarfile.TarInfo(path)
            info.size = 4
            tar.addfile(info, io.BytesIO(b"read"))
    url = LOCK["macos"]["sources"][name]["url"]
    pin = dict(
        url=url,
        sha256=hashlib.sha256(item.read_bytes()).hexdigest(),
        notices_sha256=hashlib.sha256(notices(item)).hexdigest(),
    )
    hashes: dict[str, str] = {}
    out = tmp_path / "source.zip"
    with ZipFile(out, "w") as archive:
        append_sources(archive, hashes, tmp_path, {name: pin})
    with ZipFile(out) as archive:
        assert json.loads(archive.read("macOS/UPSTREAM.json")) == {name: pin}
        assert archive.read("macOS/" + name) == item.read_bytes()
        assert b"example.txt ---\nread" in archive.read("macOS/Notices/qtsvg.txt")
        assert hashes == {n: member(archive, n) for n in archive.namelist()}
    assert not (tmp_path.parent / "NOTICE").exists()
    item.with_suffix(".notices").write_bytes(b"changed")
    with ZipFile(out, "w") as archive, pytest.raises(ValueError, match="notices"):
        append_sources(archive, {}, tmp_path, {name: pin})
    item.write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="source digest"):
        source(tmp_path, name, pin)
    assert item.read_bytes() == b"corrupt"
    with pytest.raises(ValueError, match="source URL"):
        source(tmp_path, "../" + name, pin)
    with tarfile.open(item, "w:xz"):
        pass
    with pytest.raises(ValueError, match="Missing macOS notices"):
        notices(item)
