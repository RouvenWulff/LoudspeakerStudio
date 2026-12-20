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
    with pytest.raises(ValueError, match="five assets"):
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
