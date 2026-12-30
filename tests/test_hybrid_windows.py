"""Fail-closed boundaries for the local Windows builder."""

import json
import os
import re
import shutil
import tomllib
from pathlib import Path
from unittest.mock import patch

import pytest
from release import hybrid_tests as suite
from release import hybrid_windows as host
from release import windows_guard as guard
from release import windows_guest as guest


def test_cache_pins_and_wheels(tmp_path: Path) -> None:
    inputs = host.pins("build")
    assert set(inputs) == {"inno.exe", "git.zip", "llvm.zip", "VC_redist.x64.exe"}
    assert all(
        url.startswith("https://") and re.fullmatch("[a-f0-9]{64}", sha)
        for url, sha in inputs.values()
    )
    (tmp_path / "git.zip").write_bytes(b"partial")
    with pytest.raises(ValueError, match="Invalid git"):
        host.acquire("validate", tmp_path / "share", tmp_path)
    pins = json.loads((host.HERE / "windows-wheels.json").read_bytes())
    wheels = {name.split("-")[0].lower(): name.split("-")[1] for name in pins}
    assert len(wheels) == len(pins)
    groups = tomllib.loads(Path("pyproject.toml").read_text())["dependency-groups"]
    for group in ("dev", "runtime", "windows-build"):
        for package in groups[group]:
            if isinstance(package, str):
                key, value = package.split("==")
                assert wheels[key.replace("-", "_").lower()] == value
    assert wheels["pip"] == "26.3.1"
    assert all(re.fullmatch("[a-f0-9]{64}", sha) for sha in pins.values())


def test_untrusted_windows_request_rejected(tmp_path: Path) -> None:
    for stage, revision in [
        ("publish", "1" * 40),
        ("build", "1" * 39),
        ("build", "x" * 40),
    ]:
        with pytest.raises(ValueError, match="Bad task"):
            host.run_guest(stage, tmp_path, revision)
        assert not list(tmp_path.iterdir())


def test_isolated_profile_required() -> None:
    env = dict(
        LSS_DISPOSABLE_VM="installer-lifecycle",
        USERNAME="LSSReleaseTest",
        USERPROFILE=r"C:\Users\LSSReleaseTest",
    )
    with patch.object(shutil, "which", return_value="pwsh.exe"):
        assert guest.disposable(env)
        for key in env:
            assert not guest.disposable(env | {key: "other"})
    with patch.object(shutil, "which", return_value=None):
        assert not guest.disposable(env)


def test_profile_guard(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    other = tmp_path / "personal"
    other.write_text("unchanged")
    root = tmp_path / "isolated"
    root.mkdir()
    monkeypatch.setenv("LSS_WINDOWS_ROOT", str(root))
    guard.audit("open", (os.path.abspath(os.devnull), "w", os.O_WRONLY))
    guard.audit("sqlite3.connect", ((root / "test.db").as_uri() + "?mode=rwc",))
    with pytest.raises(PermissionError):
        guard.audit("open", (str(other), "w", os.O_WRONLY))
    with pytest.raises(PermissionError):
        guard.audit("sqlite3.connect", (other.as_uri() + "?mode=rw",))
    with pytest.raises(PermissionError):
        guard.audit("sqlite3.connect", ((root / "test.db").as_uri() + "?bad",))
    assert other.read_text() == "unchanged"


@pytest.mark.parametrize("number", [0, 1])
def test_private_batch_temp_path(
    tmp_path: Path, number: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LSS_WINDOWS_ROOT", str(tmp_path))
    result = tmp_path / "result"
    batch = tmp_path / f"p{number}"
    before = os.environ.get("PYTEST_ADDOPTS")
    assert suite._temporary_args("windows", result, number) == [f"--basetemp={batch}"]
    assert os.environ.get("PYTEST_ADDOPTS") == before
    with pytest.raises(ValueError, match="Unsafe guest"):
        suite._temporary_args("windows", tmp_path, number)
    batch.mkdir()
    existing = batch / "protected"
    existing.write_bytes(b"retain")
    with pytest.raises(ValueError, match="Unsafe guest"):
        suite._temporary_args("windows", result, number)
    assert existing.read_bytes() == b"retain"
