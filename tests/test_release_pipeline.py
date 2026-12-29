"""Publication must fail closed even on retries and incomplete evidence."""

from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import pytest
from release import pipeline as pipe
from release.package import APP, Target, digest, reusable

REVISION = "a" * 40


@pytest.fixture
def target() -> Target:
    with patch(
        "release.package.git",
        side_effect=[REVISION.encode(), Path("pyproject.toml").read_bytes()],
    ):
        import tomllib

        return Target(
            REVISION,
            tomllib.loads(Path("pyproject.toml").read_text())["project"]["version"],
        )


def test_wrong_revision() -> None:
    with (
        patch("release.package.git", return_value=b"other"),
        pytest.raises(ValueError, match="revision"),
    ):
        Target(REVISION, "1.0.0a1")


def test_failed_or_partial_ci(target: Target) -> None:
    run = dict(
        head_sha=REVISION,
        head_branch="main",
        head_repository=dict(full_name=pipe.REPO),
        event="push",
        path=".github/workflows/ci.yml",
        status="completed",
        conclusion="failure",
        id=2,
    )
    with (
        patch.object(pipe, "api", return_value={"workflow_runs": [run]}),
        pytest.raises(ValueError, match="successful"),
    ):
        pipe.ci(target)
    run["conclusion"] = "success"
    with (
        patch.object(pipe, "api", side_effect=[{"workflow_runs": [run]}, {"jobs": []}]),
        pytest.raises(ValueError, match="partition"),
    ):
        pipe.ci(target)


def test_incomplete(target: Target, tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Windows artifact"):
        target.prepare(tmp_path, tmp_path, tmp_path, "1")
    with ZipFile(tmp_path / target.source, "w") as archive:
        archive.writestr("UPSTREAM.json", "{}")
        archive.writestr("SHA256SUMS", "")
        with pytest.raises(ValueError, match="manifest"):
            reusable(archive)
    with pytest.raises(ValueError, match="seven assets"):
        target.verify(tmp_path, "1")
    for n in target.files:
        (tmp_path / n).write_bytes(b"bad")
    with pytest.raises(ValueError, match="checksum"):
        target.verify(tmp_path, "1")
    (tmp_path / (target.binary + ".sha256")).write_text(
        f"{digest(tmp_path / target.binary)}  {target.binary}\n"
    )
    with pytest.raises(ValueError, match="checksum"):
        target.verify(tmp_path, "1")


def test_conflict_and_recovery(target: Target) -> None:
    tag = {"ref": "refs/tags/" + target.tag, "object": {"sha": REVISION}}
    asset = {
        "name": target.source,
        "size": 12,
        "digest": "sha256:abc",
        "state": "uploaded",
    }
    expected = {target.source: (12, "sha256:abc")}
    release = dict(
        prerelease=True,
        name=APP + " " + target.display,
        tag_name=target.tag,
        target_commitish=REVISION,
        body="notes",
        assets=[],
        draft=True,
    )
    with patch.object(pipe, "notes", return_value="notes"):
        with (
            patch.object(pipe, "api", side_effect=[[tag], []]),
            pytest.raises(ValueError, match="Tag"),
        ):
            pipe.existing(target, expected)
        with patch.object(pipe, "api", side_effect=[[], [release]]):
            assert pipe.existing(target, expected) is release
        release.update(draft=False)
        with (
            patch.object(pipe, "api", side_effect=[[tag], [release]]),
            pytest.raises(ValueError, match="inventory"),
        ):
            pipe.existing(target, expected)
        release.update(assets=[asset])
        with patch.object(pipe, "api", side_effect=[[tag], [release]]):
            assert pipe.existing(target, expected) is release
        asset["state"] = "starter"
        with (
            patch.object(pipe, "api", side_effect=[[tag], [release]]),
            pytest.raises(ValueError, match="incomplete"),
        ):
            pipe.existing(target, expected)
        release.update(target_commitish="b" * 40)
        with (
            patch.object(pipe, "api", side_effect=[[tag], [release]]),
            pytest.raises(ValueError, match="Conflicting"),
        ):
            pipe.existing(target, expected)


def test_installer_promotion_requires_original_pair(
    target: Target, tmp_path: Path
) -> None:
    raw = b'{"run":"12.1"}'
    guide = b"German guide"
    (tmp_path / "README-DE.md").write_bytes(guide)

    def put(name: str, data: bytes) -> str:
        path = tmp_path / name
        path.write_bytes(data)
        checksum = digest(path)
        (tmp_path / (name + ".sha256")).write_text(f"{checksum}  {name}\n")
        return checksum

    portable = put(target.binary, b"portable")
    setup = put(target.setup, b"installer")
    with ZipFile(tmp_path / target.source, "w") as z:
        z.writestr("build.json", raw)
        z.writestr("installer.json", target.receipt(raw, portable, setup))
        z.writestr("README.md", portable + " " + setup)
    put(target.source, (tmp_path / target.source).read_bytes())
    assert len(target.files) == 7 and target.setup in pipe.notes(target)
    with patch.object(target, "windows", return_value=(raw, guide)):
        assert target.verify(tmp_path, "12").keys() == target.files
        (tmp_path / target.setup).write_bytes(b"changed")
        with pytest.raises(ValueError, match="checksum"):
            target.verify(tmp_path, "12")
        put(target.setup, b"changed")
        with pytest.raises(ValueError, match="companion"):
            target.verify(tmp_path, "12")


def test_exact_additions_to_portable_inventory(target: Target, tmp_path: Path) -> None:
    from release.package import INTERNAL, LOCK, fingerprint

    art = {INTERNAL + p: Path(p).read_bytes() for p in LOCK["driver_artwork"]}
    assert len(art) == 9
    first = next(iter(art))
    for case in ("match", "missing", "changed", "extra"):
        zpath = tmp_path / (case + ".zip")
        with ZipFile(zpath, "w") as z:
            for name, data in art.items():
                if case == "missing" and name == first:
                    continue
                z.writestr(
                    name, b"changed" if case == "changed" and name == first else data
                )
            if case == "extra":
                z.writestr(INTERNAL + "assets/icons/drivers/Other.svg", b"unknown")
        reason = {"match": "native dependencies", "extra": "file inventory"}.get(
            case, "driver artwork"
        )
        with (
            patch.dict(LOCK, paths=fingerprint([])),
            pytest.raises(ValueError, match=reason),
        ):
            target.windows(zpath, "12")


def test_queue_blocks_without_cancelling_ci(target: Target) -> None:
    run = dict(status="in_progress", id=2, html_url="ci")
    job = dict(id=3, name="macOS", status="queued", conclusion=None)
    with (
        patch.object(
            pipe, "api", side_effect=[{"workflow_runs": [run]}, {"jobs": [job]}] * 2
        ) as api,
        patch("release.pipeline.time.monotonic", side_effect=[0, 0, 600]),
        patch("release.pipeline.time.sleep"),
        pytest.raises(TimeoutError, match="queued"),
    ):
        pipe.ci(target, True)
    assert all(len(call.args) == 1 and not call.kwargs for call in api.call_args_list)


@pytest.mark.parametrize("conclusion", ["failure", "cancelled", "timed_out", "skipped"])
def test_failed_job_blocks_early(target: Target, conclusion: str) -> None:
    run = dict(status="in_progress", id=2, html_url="ci")
    job = dict(id=3, name="macOS", status="completed", conclusion=conclusion)
    with (
        patch.object(
            pipe, "api", side_effect=[{"workflow_runs": [run]}, {"jobs": [job]}]
        ),
        pytest.raises(ValueError, match="blocked"),
    ):
        pipe.ci(target, True)


@pytest.mark.parametrize(
    "key",
    [
        "revision",
        "version",
        "arch",
        "run",
        "signing",
        "minimum",
        "macos",
        "native_target",
        "native_count",
        "qt",
        "sha256",
    ],
)
def test_mac_receipt(target: Target, key: str) -> None:
    import json

    arch = "arm64"
    h = "a" * 64
    side = f"{h}  {target.macs[arch]}\n".encode()
    record = dict(
        arch=arch,
        revision=target.revision,
        version=target.version,
        run="22.1",
        signing="ad-hoc",
        minimum="15.7.2",
        macos="15.7.2",
        native_target="15.0.0",
        native_count=216,
        qt="6.11.3",
        sha256=h,
    )
    target.mac_receipt(arch, "22.1", json.dumps(record).encode(), h, side)
    record[key] = "wrong"
    with pytest.raises(ValueError, match="macOS"):
        target.mac_receipt(arch, "22.1", json.dumps(record).encode(), h, side)


def test_no_windows_only_publication(target: Target) -> None:
    assert len(target.public_files) == 11
    with pytest.raises(ValueError, match="Missing platform"):
        pipe.publish(target, {name: (42, "sha256:abc") for name in target.files})


@pytest.mark.parametrize(
    ("arch", "backends"),
    [("x86_64", ["cocoa", "offscreen"]), ("arm64", ["cocoa"])],
)
@pytest.mark.parametrize("hosted", [True, False])
def test_mac_copy_requires_exact_backends(
    tmp_path: Path, arch: str, backends: list[str], hosted: bool
) -> None:
    import json

    from release import macos

    seen: list[str] = []
    actual = ""

    def launch(
        args: list[Path | str],
        *,
        env: dict[str, str],
        cwd: Path,
        timeout: int,
        check: bool,
    ) -> None:
        assert args[1] == "--internal-smoke-test" and check and timeout > 0
        assert ("LSS_INTEL_VM_SMOKE" in env) == (hosted and arch == "x86_64")
        request = env["QT_QPA_PLATFORM"]
        seen.append(request)
        assert not (cwd / "smoke.json").exists()
        (cwd / "smoke.json").write_text(
            json.dumps(
                dict(
                    version="0.1.0a12",
                    platform=actual or request,
                    frozen=True,
                    build=f"macOS {arch} #1.2 · {REVISION[:12]}",
                )
            ),
            encoding="utf-8",
        )

    with (
        patch.dict("os.environ", GITHUB_ACTIONS=str(hosted).lower()),
        patch.object(macos, "command", return_value=arch),
        patch.object(macos, "version", return_value="0.1.0a12"),
        patch("release.macos.subprocess.run", side_effect=launch),
    ):
        macos.test_copy(tmp_path / "Test.app", tmp_path, arch, REVISION, "1.2")
        assert seen == backends
        actual = "offscreen" if arch == "arm64" else "cocoa"
        with pytest.raises(ValueError, match="Wrong packaged smoke result"):
            macos.test_copy(tmp_path / "Test.app", tmp_path, arch, REVISION, "1.2")
