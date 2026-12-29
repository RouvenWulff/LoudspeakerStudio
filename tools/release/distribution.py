"""Index already delivered Windows bundles locally. Never publish or delete builds."""

import argparse
import json
import os
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from uuid import uuid4
from zipfile import ZipFile

from .package import INTERNAL, Target, digest, inventory, member, require
from .pipeline import REPO, Record, check_run

LATEST = "00 - Latest Build"
RELEASES = "01 - Releases"
TESTS = "02 - Test Builds"
EVIDENCE = "03 - Verification"
INFO = "Build-Info.txt"


@dataclass(frozen=True)
class Build:
    """Identity of a verified artifact, independent of its download time."""

    revision: str
    version: str
    run: str
    artifact: int
    created: datetime
    description: str
    published: bool
    hashes: dict[str, str]

    @property
    def title(self) -> str:
        require(re.fullmatch(r"\d+\.\d+\.\d+a\d+", self.version), "Bad version")
        require(
            re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _-]{0,79}", self.description)
            and self.description == self.description.strip(),
            "Use a short description without path separators",
        )
        require(self.created.tzinfo is not None, "Missing artifact time zone")
        if self.published:
            return self.version.replace("a", " Alpha ")
        local = self.created.astimezone()
        alpha = self.version.split("a")[1]
        return f"{local:%Y-%m-%d - %H%M} - Alpha {alpha} - {self.description}"

    def report(self, status: str) -> str:
        """Keep the original manifests and sidecars separate from this summary."""
        publication = "Public release" if self.published else "Internal test"
        return "\n".join(
            [
                self.title,
                f"Application version: {self.version}",
                f"Build time (artifact created): {self.created.isoformat()}",
                f"Local time: {self.created.astimezone():%Y-%m-%d %H:%M:%S %Z}",
                f"Description: {self.description}",
                f"Git commit: {self.revision}",
                f"GitHub Actions run and attempt: {self.run}",
                f"Windows artifact ID: {self.artifact}",
                f"Publication: {publication}",
                f"Verification: {status}",
                "",
                "SHA-256",
                *(f"{h}  {n}" for n, h in sorted(self.hashes.items())),
                "",
            ]
        )


def _artifact(evidence: Path, response: Record, prefix: str, archive: Path) -> Record:
    records = json.loads((evidence / "artifacts.json").read_bytes())["artifacts"]
    name = f"{prefix}-{response['id']}-{response['run_attempt']}"
    matching = [a for a in records if a["name"] == name]
    require(len(matching) == 1, f"Missing or ambiguous {prefix} artifact")
    artifact: Record = matching[0]
    origin = artifact["workflow_run"]
    require(
        origin["head_sha"] == response["head_sha"]
        and origin["head_branch"] == "main"
        and origin["id"] == response["id"]
        and origin["repository_id"]
        == origin["head_repository_id"]
        == response["repository"]["id"]
        and isinstance(artifact["id"], int)
        and artifact["id"] > 0,
        "Artifact does not belong to this build",
    )
    require(
        archive.stat().st_size == artifact["size_in_bytes"]
        and "sha256:" + digest(archive) == artifact["digest"],
        f"{prefix} artifact checksum mismatch",
    )
    return artifact


def _hashes(package: Path) -> dict[str, str]:
    files = [p for p in package.iterdir() if p.name != ".DS_Store"]
    require(all(p.is_file() and not p.is_symlink() for p in files), "Unexpected entry")
    return {p.name: digest(p) for p in files}


def _check_manifest(bundle: Path, hashes: dict[str, str]) -> None:
    """Check optional bundle-relative evidence without following outside paths."""
    manifest = bundle / "Verification/SHA256SUMS"
    if not manifest.exists():
        return
    expected = {"Ready-for-Testing/" + n: h for n, h in hashes.items()}
    seen: set[str] = set()
    for row in manifest.read_text(encoding="utf-8").splitlines():
        checksum, _, name = row.partition("  ")
        path = bundle / name
        require(
            name not in seen
            and not Path(name).anchor
            and ".." not in Path(name).parts
            and path.resolve(strict=True).is_relative_to(bundle.resolve())
            and path.is_file()
            and (expected.get(name) or digest(path)) == checksum,
            f"Invalid manifest entry {name}",
        )
        seen.add(name)
    require(expected.keys() <= seen, "Incomplete package manifest")


def verify(
    bundle: Path, description: str, published: bool, rehearsal: Path | None = None
) -> Build:
    """Recheck a current-revision handoff against the saved GitHub responses."""
    package = bundle / "Ready-for-Testing"
    evidence = bundle / "Verification"
    for folder in (package, evidence):
        require(folder.is_dir() and not folder.is_symlink(), "Invalid bundle")
    require(
        all(not p.is_symlink() for p in bundle.rglob("*")), "Unexpected bundle link"
    )
    raw = (evidence / "build.json").read_bytes()
    meta = json.loads(raw)
    target = Target(meta["revision"], meta["version"])
    run, attempt = meta["run"].split(".")
    require(re.fullmatch(r"[1-9]\d*", run), "Invalid run")
    response = json.loads((evidence / "run.json").read_bytes())
    require(not (published and rehearsal), "Conflicting delivery modes")
    workflow = "release" if published or rehearsal else "windows-alpha"
    check_run(response, target, workflow, "workflow_dispatch")
    require(
        response["repository"]["full_name"] == REPO
        and str(response["id"]) == run
        and str(response["run_attempt"]) == attempt,
        "Mismatched run or attempt",
    )
    archive = evidence / "windows-alpha-build.zip"
    artifact = _artifact(evidence, response, "windows-alpha-build", archive)
    hashes = _hashes(package)
    _check_manifest(bundle, hashes)
    with ZipFile(archive) as z:
        require(inventory(z) == target.windows_files, "Invalid Windows artifact")
        require(
            target.windows_files - {"build.json", "installer.json"} <= hashes.keys(),
            "Incomplete Windows package",
        )
        for name in target.windows_files:
            if workflow == "release" and name.endswith(".sha256"):
                # Windows emits CRLF. Assembly recreates the sidecar on Linux.
                # Independently bind each exact representation to the payload.
                payload = name.removesuffix(".sha256")
                line = f"{hashes[payload]}  {payload}".encode("ascii")
                require(
                    z.read(name) == line + b"\r\n"
                    and (package / name).read_bytes() == line + b"\n",
                    f"Changed file {name}",
                )
                continue
            expected = (
                digest(evidence / name) if name.endswith(".json") else hashes[name]
            )
            require(member(z, name) == expected, f"Changed file {name}")
    if workflow == "windows-alpha":
        expected_files = target.windows_files - {"build.json", "installer.json"}
        require(
            hashes.keys() == expected_files | {"ABNAHME-DE.md", "README-DE.md"},
            "Incomplete or unexpected acceptance files",
        )
        for name in (target.binary, target.setup):
            require(
                (package / (name + ".sha256")).read_text().split()
                == [hashes[name], name],
                f"Wrong checksum for {name}",
            )
        require(
            target.receipt(raw, hashes[target.binary], hashes[target.setup])
            == (evidence / "installer.json").read_bytes(),
            "Wrong installer receipt",
        )
        embedded, _ = target.windows(package / target.binary, run)
        require(embedded == raw, "Wrong embedded build")
    else:
        verified = target.verify(package, run, complete=published)
        if published:
            for arch, image in target.macs.items():
                prefix = "mac-" + arch
                path = evidence / (prefix + ".zip")
                _artifact(evidence, response, prefix, path)
                with ZipFile(path) as mac:
                    sidecar = image + ".sha256"
                    require(
                        inventory(mac) == {image, sidecar, "verification.json"}
                        and member(mac, image) == hashes[image]
                        and member(mac, sidecar) == hashes[sidecar],
                        "Changed macOS image",
                    )
                    target.mac_receipt(
                        arch,
                        meta["run"],
                        mac.read("verification.json"),
                        hashes[image],
                        mac.read(sidecar),
                    )
        with ZipFile(package / target.binary) as z:
            require(z.read(INTERNAL + "build.json") == raw, "Wrong embedded build")
        if rehearsal:
            _artifact(evidence, response, "verified", rehearsal)
            with ZipFile(rehearsal) as z:
                require(
                    inventory(z) == target.files
                    and all(member(z, n) == hashes[n] for n in target.files),
                    "Rehearsal assets changed",
                )
        else:
            release = json.loads((evidence / "release.json").read_bytes())
            assets = {
                a["name"]: (a["size"], a["digest"])
                for a in release["assets"]
                if a["state"] == "uploaded"
            }
            require(
                release["draft"] is False
                and release["prerelease"] is True
                and release["published_at"]
                and release["html_url"]
                == f"https://github.com/{REPO}/releases/tag/{target.tag}"
                and release["tag_name"] == target.tag
                and release["target_commitish"] == target.revision
                and len(assets) == len(release["assets"])
                and assets == verified,
                "Public assets do not match the verified release",
            )
    return Build(
        target.revision,
        target.version,
        meta["run"],
        artifact["id"],
        datetime.fromisoformat(artifact["created_at"]),
        description,
        published,
        hashes,
    )


def _order(folder: Path) -> tuple[datetime, int]:
    text = (folder / INFO).read_text(encoding="utf-8")
    fields = dict(line.split(": ", 1) for line in text.splitlines() if ": " in line)
    created = datetime.fromisoformat(fields["Build time (artifact created)"])
    require(created.tzinfo is not None, "Ambiguous build time")
    return created, int(fields["Windows artifact ID"])


def acceptance_builds(root: Path) -> list[Path]:
    """Newest first. Never infer age from a directory's modification time."""
    folders = [
        p
        for p in (root / TESTS).iterdir()
        if not p.name.startswith(".") and not p.is_symlink() and (p / INFO).is_file()
    ]
    return sorted(folders, key=_order, reverse=True)


def link(path: Path, target: Path) -> None:
    """Use a relative directory link so a complete archive can be relocated."""
    path.symlink_to(os.path.relpath(target, path.parent), target_is_directory=True)


def _switch_latest(temporary: Path, latest: Path) -> None:
    """Windows cannot replace an existing directory link with MoveFileEx."""
    if os.name != "nt" or not latest.is_symlink():
        temporary.replace(latest)
        return
    previous = latest.with_name(f".previous-{uuid4().hex}")
    latest.rename(previous)
    try:
        temporary.rename(latest)
    except OSError:
        previous.rename(latest)
        raise
    previous.unlink()


def index(
    root: Path, bundle: Path, build: Build, status: str, *, latest_release: bool = False
) -> Path:
    """Register a verified bundle without moving the acceptance package."""
    for category in (RELEASES, TESTS, EVIDENCE):
        directory = root / category
        require(not directory.is_symlink(), "Unexpected category link")
        directory.mkdir(exist_ok=True)
    package = (bundle / "Ready-for-Testing").resolve(strict=True)
    evidence = (bundle / "Verification").resolve(strict=True)
    require(
        package.is_relative_to(root) and evidence.is_relative_to(root), "Outside root"
    )
    require(
        build.hashes and build.hashes == _hashes(package),
        "Package changed after verification",
    )
    folder = root / (RELEASES if build.published else TESTS) / build.title
    report = build.report(status)
    require(not folder.is_symlink(), "Unexpected build link")
    latest = root / LATEST
    update = not build.published or latest_release
    if update:
        prior = acceptance_builds(root)
        releases = [
            p
            for p in (root / RELEASES).iterdir()
            if not p.is_symlink() and (p / INFO).is_file()
        ]
        require(not latest.exists() or latest.is_symlink(), "Latest is not a link")
        if latest.is_symlink():
            current = next(
                (
                    p
                    for p in prior + releases
                    if (p / "Package").exists() and latest.samefile(p / "Package")
                ),
                None,
            )
            require(current is not None, "Latest points to an unmanaged package")
            assert current is not None
            update = (build.created, build.artifact) >= _order(current)
        if prior:
            update = update and (build.created, build.artifact) >= _order(prior[0])
    if not build.published:
        require(
            all(
                p == folder
                or (
                    _order(p)[1] != build.artifact
                    and not (p / "Package").samefile(package)
                )
                for p in prior
            ),
            "Already indexed under another name",
        )
    if folder.exists():
        require(
            (folder / INFO).read_text(encoding="utf-8") == report
            and (folder / "Package").samefile(package)
            and (folder / "Verification").samefile(evidence),
            "Conflicting build name",
        )
    else:
        staging = folder.with_name(f".incoming-{uuid4().hex}")
        staging.mkdir()
        link(staging / "Package", package)
        link(staging / "Verification", evidence)
        (staging / INFO).write_text(report, encoding="utf-8")
        staging.rename(folder)
    if update:
        if not latest.is_symlink() or not latest.samefile(package):
            temporary = root / f".latest-{uuid4().hex}"
            link(temporary, package)
            _switch_latest(temporary, latest)
    return folder


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path, help="A direct child of 03 - Verification")
    parser.add_argument("description")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--published", action="store_true")
    mode.add_argument("--rehearsal-archive", type=Path)
    parser.add_argument(
        "--latest-release",
        action="store_true",
        help="Also point Latest at this verified public release if current",
    )
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    if args.latest_release and not args.published:
        parser.error("--latest-release requires --published")
    bundle = args.bundle.absolute()
    require(bundle.parent.name == EVIDENCE, "Expected a staged verification bundle")
    root = bundle.parent.parent.resolve(strict=True)
    require(bundle.resolve(strict=True).is_relative_to(root), "Outside root")
    build = verify(bundle, args.description, args.published, args.rehearsal_archive)
    status = (
        "Verified public assets"
        if args.published
        else "Verified Windows artifact. Native acceptance separate."
    )
    print(build.report(status))
    if args.apply:
        print(index(root, bundle, build, status, latest_release=args.latest_release))
        for old in acceptance_builds(root)[2:]:
            print("Review for retention only:", old)


if __name__ == "__main__":
    main()
