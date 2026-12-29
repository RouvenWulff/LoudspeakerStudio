"""Local distribution verification with small, offline artifact fixtures."""

import json
import sys
import tomllib
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import pytest
from release import distribution as dist
from release.package import INTERNAL, Target, digest
from release.pipeline import REPO

REV = "a" * 40
CREATED = datetime(2026, 12, 21, 12, 36, 59, tzinfo=UTC)


@pytest.fixture
def root(tmp_path: Path) -> Path:
    folder = tmp_path / "Distribution"
    folder.mkdir()
    return folder.resolve()


def sample(root: Path, day: int) -> tuple[Path, dist.Build]:
    bundle = root / dist.EVIDENCE / str(day)
    package = bundle / "Ready-for-Testing"
    package.mkdir(parents=True)
    (bundle / "Verification").mkdir()
    file = package / "file.zip"
    file.write_bytes(bytes([day]))
    return bundle, dist.Build(
        REV,
        "0.1.0a4",
        f"{day}.1",
        day,
        CREATED.replace(day=day),
        "Windows Installer",
        False,
        {file.name: digest(file)},
    )


def test_order_identity_retention_and_relocation(root: Path) -> None:
    folders = {}
    for day in (20, 21, 19):
        bundle, build = sample(root, day)
        folders[day] = dist.index(root, bundle, build, "Verified")
        assert dist.index(root, bundle, build, "Verified") == folders[day]
        assert (folders[day] / "Package").samefile(bundle / "Ready-for-Testing")
        assert (folders[day] / "Verification").samefile(bundle / "Verification")
        assert build.hashes["file.zip"] in (folders[day] / dist.INFO).read_text()
    published = replace(build, published=True)
    release = dist.index(root, bundle, published, "Published")
    assert release == root / dist.RELEASES / "0.1.0 Alpha 4"
    assert dist.acceptance_builds(root) == [folders[21], folders[20], folders[19]]
    assert folders[19].exists()
    assert not (root / dist.LATEST).readlink().is_absolute()
    moved = root.rename(root.with_name("Relocated"))
    assert (moved / dist.LATEST).samefile(
        moved / dist.EVIDENCE / "21/Ready-for-Testing"
    )
    assert (moved / dist.RELEASES / release.name / "Package/file.zip").exists()


def test_conflicts_never_replace_latest_or_user_data(root: Path) -> None:
    bundle, build = sample(root, 21)
    latest = root / dist.LATEST
    latest.write_text("Personal file")
    with pytest.raises(ValueError, match="not a link"):
        dist.index(root, bundle, build, "Verified")
    assert latest.read_text() == "Personal file"
    latest.rename(root / "personal")
    folder = dist.index(root, bundle, build, "Verified")
    with pytest.raises(ValueError, match="Conflicting"):
        dist.index(root, bundle, replace(build, run="23.1"), "Verified")
    with pytest.raises(ValueError, match="another name"):
        dist.index(root, bundle, replace(build, description="Duplicate"), "Verified")
    with pytest.raises(ValueError, match="description"):
        dist.index(root, bundle, replace(build, description="../escape"), "Verified")
    other, new = sample(root, 22)
    with pytest.raises(ValueError, match="another name"):
        dist.index(root, other, replace(new, artifact=build.artifact), "Verified")
    (other / "Ready-for-Testing/file.zip").write_bytes(b"tampered")
    with pytest.raises(ValueError, match="changed"):
        dist.index(root, other, new, "Verified")
    assert latest.samefile(folder / "Package")


def test_unmanaged_link_and_category_are_preserved(root: Path) -> None:
    bundle, build = sample(root, 21)
    personal = root.parent / "Personal"
    personal.mkdir()
    dist.link(root / dist.LATEST, personal)
    with pytest.raises(ValueError, match="unmanaged"):
        dist.index(root, bundle, build, "Verified")
    assert (root / dist.LATEST).samefile(personal)
    (root / dist.TESTS).rename(root / "Empty")
    dist.link(root / dist.TESTS, personal)
    with pytest.raises(ValueError, match="category link"):
        dist.index(root, bundle, build, "Verified")
    assert not list(personal.iterdir())


@pytest.fixture
def target(monkeypatch: pytest.MonkeyPatch) -> Target:
    project = Path("pyproject.toml").read_bytes()
    version = tomllib.loads(project.decode())["project"]["version"]
    monkeypatch.setattr(
        "release.package.git",
        lambda *a: REV.encode() if a[0] == "rev-parse" else project,
    )
    return Target(REV, version)


def stage(
    bundle: Path, t: Target, release: bool = False, *, windows_eol: bytes = b"\r\n"
) -> Path:
    evidence = bundle / "Verification"
    evidence.mkdir(parents=True)
    package = bundle / "Ready-for-Testing"
    package.mkdir()
    raw = json.dumps(dict(revision=REV, version=t.version, run="123.1")).encode()
    (evidence / "build.json").write_bytes(raw)
    with ZipFile(package / t.binary, "w") as archive:
        archive.writestr(INTERNAL + "build.json", raw)
    (package / t.setup).write_bytes(b"setup")
    (package / "README-DE.md").write_bytes(b"guide")
    receipt = t.receipt(raw, digest(package / t.binary), digest(package / t.setup))
    (evidence / "installer.json").write_bytes(receipt)
    if release:
        with ZipFile(package / t.source, "w") as archive:
            archive.writestr("build.json", raw)
            archive.writestr("installer.json", receipt)
            archive.writestr("README.md", receipt)
    else:
        (package / "ABNAHME-DE.md").write_text("Checklist")
    for n in (t.binary, t.setup, t.source):
        if (package / n).exists():
            (package / (n + ".sha256")).write_text(
                f"{digest(package / n)}  {n}\n", newline="\n" if release else None
            )
    repo = dict(id=42, full_name=REPO)
    workflow = "release" if release else "windows-alpha"
    run = dict(
        id=123,
        run_attempt=1,
        head_branch="main",
        head_sha=REV,
        head_repository=repo,
        repository=repo,
        event="workflow_dispatch",
        path=f".github/workflows/{workflow}.yml",
        conclusion="success",
    )
    (evidence / "run.json").write_text(json.dumps(run))
    records: list[dict[str, object]] = []
    for prefix, names in [
        ("windows-alpha-build", t.windows_files),
        ("verified", t.files),
    ]:
        if prefix == "verified" and not release:
            continue
        path = evidence / (prefix + ".zip")
        with ZipFile(path, "w") as z:
            for name in names:
                src = evidence if name.endswith(".json") else package
                if (
                    release
                    and prefix == "windows-alpha-build"
                    and name.endswith(".sha256")
                ):
                    z.writestr(name, (src / name).read_bytes()[:-1] + windows_eol)
                else:
                    z.write(src / name, name)
        records.append(
            dict(
                name=f"{prefix}-123-1",
                id=456 + len(records),
                created_at=CREATED.isoformat(),
                size_in_bytes=path.stat().st_size,
                digest="sha256:" + digest(path),
                workflow_run=dict(
                    head_sha=REV,
                    head_branch="main",
                    id=123,
                    repository_id=42,
                    head_repository_id=42,
                ),
            )
        )
    (evidence / "artifacts.json").write_text(json.dumps(dict(artifacts=records)))
    return evidence


def test_cli_verifies_before_switch(root: Path, target: Target) -> None:
    bundle = root / dist.EVIDENCE / REV
    evidence = stage(bundle, target)
    args = ["distribution", str(bundle), "Installer Branding"]
    raw = (evidence / "build.json").read_bytes()
    with (
        patch.object(Target, "windows", return_value=(raw, b"guide")),
        patch.object(sys, "argv", args),
    ):
        dist.main()
        assert not (root / dist.LATEST).exists()
        args.append("--apply")
        dist.main()
    package = bundle / "Ready-for-Testing"
    assert (root / dist.LATEST).samefile(package)
    (directory,) = dist.acceptance_builds(root)
    assert directory.name.startswith(CREATED.astimezone().strftime("%Y-%m-%d - %H%M"))
    assert "Windows artifact ID: 456" in (directory / dist.INFO).read_text()
    newer = root / dist.EVIDENCE / "other"
    evidence = stage(newer, target)
    (newer / "Ready-for-Testing" / target.setup).write_bytes(b"altered")
    with (
        patch.object(sys, "argv", ["distribution", str(newer), "Next", "--apply"]),
        pytest.raises(ValueError, match="Changed file"),
    ):
        dist.main()
    assert (root / dist.LATEST).samefile(package)
    assert dist.acceptance_builds(root) == [directory]


@pytest.mark.parametrize("damage", ["run", "origin", "checksum", "failure"])
def test_bad_provenance(tmp_path: Path, target: Target, damage: str) -> None:
    evidence = stage(tmp_path, target)
    run = json.loads((evidence / "run.json").read_bytes())
    if damage == "run":
        run["run_attempt"] = 2
    elif damage == "failure":
        run["conclusion"] = "failure"
    elif damage == "origin":
        run["repository"]["id"] = 1
    else:
        (evidence / "windows-alpha-build.zip").write_bytes(b"corrupt")
    (evidence / "run.json").write_text(json.dumps(run))
    with pytest.raises(ValueError):
        dist.verify(tmp_path, "Test", False)


def test_rehearsal_and_published_assets(tmp_path: Path, target: Target) -> None:
    evidence = stage(tmp_path, target, True)
    package = tmp_path / "Ready-for-Testing"
    raw = (evidence / "build.json").read_bytes()
    with patch.object(Target, "windows", return_value=(raw, b"guide")):
        trial = dist.verify(tmp_path, "Trial", False, evidence / "verified.zip")
        with pytest.raises(ValueError, match="inventory"):
            dist.verify(tmp_path, "Incomplete", True)
    listing = evidence / "artifacts.json"
    records = json.loads(listing.read_bytes())
    for i, (arch, image) in enumerate(target.macs.items()):
        (package / image).write_bytes(arch.encode())
        checksum = digest(package / image)
        side = image + ".sha256"
        (package / side).write_bytes(f"{checksum}  {image}\n".encode())
        archive = evidence / f"mac-{arch}.zip"
        with ZipFile(archive, "w") as z:
            z.write(package / image, image)
            z.write(package / side, side)
            z.writestr(
                "verification.json",
                json.dumps(
                    dict(
                        arch=arch,
                        revision=REV,
                        version=target.version,
                        run="123.1",
                        sha256=checksum,
                        minimum="15.5.0",
                        macos="15.5",
                        native_target="15.0.0",
                        native_count=216,
                        qt="6.11.3",
                        signing="ad-hoc",
                    )
                ),
            )
        records["artifacts"].append(
            dict(
                records["artifacts"][0],
                name=f"mac-{arch}-123-1",
                id=600 + i,
                size_in_bytes=archive.stat().st_size,
                digest="sha256:" + digest(archive),
            )
        )
    listing.write_text(json.dumps(records))
    assets = [
        dict(
            name=p.name,
            size=p.stat().st_size,
            digest="sha256:" + digest(p),
            state="uploaded",
        )
        for p in package.iterdir()
    ]
    release = dict(
        tag_name=target.tag,
        target_commitish=REV,
        prerelease=True,
        draft=False,
        published_at=CREATED.isoformat(),
        html_url=f"https://github.com/{REPO}/releases/tag/{target.tag}",
        assets=assets,
    )
    record = evidence / "release.json"
    record.write_text(json.dumps(release))
    with patch.object(Target, "windows", return_value=(raw, b"guide")):
        public = dist.verify(tmp_path, "Release", True)
        assert (
            public.published
            and not trial.published
            and public.hashes.items() > trial.hashes.items()
            and public.hashes.keys() == target.public_files
        )
        assets[0]["digest"] = "sha256:wrong"
        record.write_text(json.dumps(release))
        with pytest.raises(ValueError, match="Public assets"):
            dist.verify(tmp_path, "Release", True)


@pytest.mark.parametrize("suffix", [b" ", b"\nextra", b"\r\r\n"])
def test_changed_windows_sidecar_fails_before_publication_check(
    tmp_path: Path, target: Target, suffix: bytes
) -> None:
    stage(tmp_path, target, True, windows_eol=suffix)
    with pytest.raises(ValueError, match="Changed file"):
        dist.verify(tmp_path, "Release", True)


def test_original_manifest_and_local_guides(tmp_path: Path, target: Target) -> None:
    evidence = stage(tmp_path, target)
    package = tmp_path / "Ready-for-Testing"
    manifest = evidence / "SHA256SUMS"
    files = [*package.iterdir(), evidence / "build.json"]
    original = "".join(
        f"{digest(p)}  {p.relative_to(tmp_path).as_posix()}\n" for p in files
    )
    manifest.write_text(original)
    raw = (evidence / "build.json").read_bytes()
    with patch.object(Target, "windows", return_value=(raw, b"guide")):
        dist.verify(tmp_path, "Acceptance", False)
    (package / "ABNAHME-DE.md").write_text("different")
    with pytest.raises(ValueError, match="manifest entry"):
        dist.verify(tmp_path, "Acceptance", False)
    assert manifest.read_text() == original


def test_windows_directory_link_rollback(root: Path) -> None:
    old = root / "original"
    new = root / "verified"
    old.mkdir()
    new.mkdir()
    latest = root / dist.LATEST
    dist.link(latest, old)
    pending = root / ".incoming"
    with patch.object(dist, "os") as platform:
        platform.name = "nt"
        with pytest.raises(FileNotFoundError):
            dist._switch_latest(pending, latest)
        assert latest.samefile(old)
    dist.link(pending, new)
    with patch.object(dist, "os") as platform:
        platform.name = "nt"
        dist._switch_latest(pending, latest)
    assert latest.samefile(new)
    assert old.is_dir() and not list(root.glob(".previous-*"))


def test_explicit_latest_release_and_next_acceptance(root: Path) -> None:
    first, old = sample(root, 18)
    dist.index(root, first, old, "Verified")
    bundle, build = sample(root, 21)
    public = replace(build, published=True, version="0.1.0a5")
    latest = root / dist.LATEST
    folder = dist.index(root, bundle, public, "Published")
    assert latest.samefile(first / "Ready-for-Testing")
    dist.index(root, bundle, public, "Published", latest_release=True)
    assert latest.samefile(folder / "Package")
    assert len(dist.acceptance_builds(root)) == 1
    other, earlier = sample(root, 20)
    dist.index(root, other, earlier, "Verified")
    assert latest.samefile(folder / "Package")
    new, later = sample(root, 22)
    dist.index(root, new, later, "Verified")
    dist.index(root, bundle, public, "Published", latest_release=True)
    assert latest.samefile(new / "Ready-for-Testing")
