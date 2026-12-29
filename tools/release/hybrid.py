"""Coordinate immutable, non-public rehearsals. Never grant publication rights."""

import argparse
import concurrent.futures
import hmac
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import hybrid_arm, hybrid_tests
from .package import LOCK, Target, digest, git, require
from .pipeline import notes

ROOT = Path(__file__).resolve().parents[2]
SPECTRA = "d8c7e5d6ef5d1a22abff29ab3e9bbbf81d639fe95b72e260fbdbd7812e6038cf"
type Record = dict[str, Any]


def checkout() -> str:
    require(
        Path.cwd().resolve() == ROOT
        and not git("status", "--porcelain", "--untracked-files=all"),
        "Use a clean project root",
    )
    return git("rev-parse", "HEAD").decode().strip()


def sign(record: Record, key: bytes) -> str:
    return hmac.digest(key, json.dumps(record, sort_keys=True).encode(), "sha256").hex()


def checked(path: Path, revision: str, key: bytes) -> Record:
    """Authenticate local receipts before trusting any paths or stage data."""
    require(
        path.resolve() == path and path.stat().st_nlink == 1, "Invalid receipt path"
    )
    data: Record = json.loads(path.read_bytes())
    signature = data.pop("signature")
    require(
        hmac.compare_digest(signature, sign(data, key))
        and data["revision"] == revision
        and data["stage"] == path.stem
        and data["files"],
        "Untrusted receipt",
    )
    for name, value in data["files"].items():
        file = path.parent / name
        require(
            file.is_file()
            and file.resolve() == file
            and file.stat().st_nlink == 1
            and file.is_relative_to(path.parent)
            and digest(file) == value,
            "Changed evidence: " + name,
        )
    return data


def mac(target: Target, folder: Path, arch: str, run: str) -> list[Path]:
    image = folder / target.macs[arch]
    sidecar = image.with_suffix(".dmg.sha256")
    proof = folder / "verification.json"
    files = [image, sidecar, proof]
    require(
        set(folder.iterdir()) == set(files) and all(f.resolve() == f for f in files),
        "Unexpected Mac files",
    )
    target.mac_receipt(
        arch, run, proof.read_bytes(), digest(image), sidecar.read_bytes()
    )
    return files


def plan(target: Target, assets: dict[str, tuple[int, str]]) -> Record:
    """Offline model of draft, exact upload inventory and promotion."""
    require(
        assets.keys() == target.public_files
        and all(
            size > 0 and re.fullmatch("sha256:[0-9a-f]{64}", sha)
            for size, sha in assets.values()
        ),
        "Incomplete draft",
    )
    return dict(
        simulation=True,
        prerelease=True,
        revision=target.revision,
        tag=target.tag,
        notes="INTERNAL SIMULATION ONLY. Review platform floors before release.\n"
        + notes(target),
        assets=assets,
        operations=[
            "create draft",
            *sorted(assets),
            "verify all hashes",
            "publish prerelease",
        ],
    )


class Campaign:
    def __init__(self, root: Path, revision: str, key: bytes):
        version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"][
            "version"
        ]
        self.target = Target(revision, version)
        self.root = root
        self.rev = revision
        self.key = key
        self.run = str(int(revision[:12], 16))
        self.win = root / "windows"
        self.intel = root / "intel"

    def stage(self, name: str, action: Callable[[], list[Path]]) -> None:
        receipt = self.root / (name + ".json")
        if receipt.exists():
            checked(receipt, self.rev, self.key)
            print("Reused", name, flush=True)
            return
        require(checkout() == self.rev, "Candidate changed")
        print("Starting", name, flush=True)
        started = time.time()
        marker = self.root / (name + ".started")
        require(
            not marker.exists(),
            "Unresolved interruption or failure. Inspect logs: " + name,
        )
        with marker.open("x") as started_file:
            started_file.write(str(started))
        files = action()
        require(
            files
            and all(
                p.resolve() == p
                and p.stat().st_nlink == 1
                and p.is_relative_to(self.root)
                for p in files
            ),
            "External stage result",
        )
        record: Record = dict(
            stage=name,
            revision=self.rev,
            started=started,
            completed=time.time(),
            files={str(f.relative_to(self.root)): digest(f) for f in files},
        )
        require(checkout() == self.rev, "Modified during stage")
        record["signature"] = sign(record, self.key)
        with receipt.open("x") as stream:
            json.dump(record, stream, sort_keys=True)
        print("Verified", name, round(time.time() - started, 1), "s", flush=True)

    def invoke(
        self, name: str, args: list[str], env: dict[str, str] | None = None
    ) -> Path:
        log = self.root / f"{name}-{time.time_ns()}.log"
        print("Log", log, flush=True)
        with log.open("xb") as f:
            subprocess.run(
                args,
                env=os.environ | {"LSS_REVISION": self.rev} | (env or {}),
                check=True,
                stdout=f,
                stderr=subprocess.STDOUT,
            )
        return log

    def quality(self) -> list[Path]:
        checks = [
            ["pip", "check"],
            ["ruff", "check", "."],
            ["ruff", "format", "--check", "."],
            ["mypy", "--strict", "src", "tests", "tools"],
        ]
        logs = [self.invoke(args[0], [sys.executable, "-m", *args]) for args in checks]
        logs.append(
            self.invoke(
                "workflows",
                [
                    os.environ.get("ACTIONLINT", "actionlint"),
                    *map(str, sorted(Path(".github/workflows").glob("*.yml"))),
                ],
            )
        )
        return logs

    def science(self) -> list[Path]:
        env = profile()
        inputs = Path(os.environ["LSS_REFERENCES"])
        out = self.root / "science"
        out.mkdir(exist_ok=True)
        scripts = inputs / "Alpha-11-Audit-E1-E2"
        require(
            digest(scripts / "legacy.py")
            == "bde93e139e7c3cdb3d8ef18de9affb460a39e4891a4c9c15ced0530b3a60a393"
            and digest(scripts / "08-Reproduction/spectra.py")
            == "5b88220d53c4d4844b080edd2421d1aab10c0a5af2f786a1f86f452c9080eb2d",
            "Review changed historical checks before execution",
        )
        self.probe()
        env.update(
            X=str(scripts / "06-Experiments"),
            M=str(out),
            A=str(inputs / "Alpha-10-Comprehensive-Audit"),
            E=os.environ["LSS_FIXTURES"],
            PYTHONPATH=str(ROOT / "tests") + os.pathsep + str(ROOT / "tools"),
        )
        log = self.invoke(
            "spectra",
            [
                os.environ["LSS_TEST_PYTHON"],
                str(scripts / "08-Reproduction/spectra.py"),
            ],
            env,
        )
        require(
            digest(out / "spectra.csv") == SPECTRA
            and "13 356 197891 OK" in log.read_text(),
            "Historical numerical change",
        )
        legacy = self.invoke(
            "legacy", [os.environ["LSS_TEST_PYTHON"], str(scripts / "legacy.py")], env
        )
        require(
            {"total 65", "additionally 17"} <= set(legacy.read_text().splitlines()),
            "Incomplete legacy project checks",
        )
        return [log, legacy, out / "spectra.csv"]

    def probe(self) -> None:
        for mode in ("-I", "-IB", "-B"):
            self.invoke(
                "guard",
                [
                    os.environ["LSS_TEST_PYTHON"],
                    mode,
                    "-c",
                    "from PySide6 import QtCore as q; import os, sys, pathlib; "
                    "sys.flags.optimize==0 or sys.exit(78); "
                    "v=q.QSettings(); root=pathlib.Path(os.environ['TMPDIR']); "
                    "q.QStandardPaths.isTestModeEnabled() and not v.fallbacksEnabled() "
                    "and v.format()==q.QSettings.Format.IniFormat "
                    "and pathlib.Path(v.fileName()).resolve().is_relative_to(root) "
                    "or sys.exit(78)",
                ],
                profile(),
            )

    def intel_tests(self) -> list[Path]:
        self.probe()
        collected = self.invoke(
            "collection",
            [
                os.environ["LSS_TEST_PYTHON"],
                "-m",
                "pytest",
                "--collect-only",
                "-q",
                "tests",
            ],
            profile(),
        )
        expected = [
            line
            for line in collected.read_text().splitlines()
            if line.startswith("tests/") and "::" in line
        ]
        log = self.invoke(
            "intel",
            [
                os.environ["LSS_TEST_PYTHON"],
                "-m",
                "tools.release.hybrid_tests",
                "intel",
                str(self.intel),
            ],
            profile(),
        )
        actual = hybrid_tests.check(
            json.loads((self.intel / "tests.json").read_bytes()), self.rev, "intel"
        )
        require(
            set(expected) == actual and len(expected) == len(actual),
            "Collection mismatch",
        )
        return [collected, log, self.intel / "tests.json"]

    def freeze(self) -> list[Path]:
        directory = self.intel / "files"
        env = {
            "EXPECTED_ARCH": "x86_64",
            "GITHUB_SHA": self.rev,
            "GITHUB_RUN_ID": self.run,
            "GITHUB_RUN_ATTEMPT": "1",
            "MAC_OUTPUT": str(directory),
        }
        env.update(native_env())
        log = self.invoke(
            "macos", [os.environ["LSS_BUILD_PYTHON"], "-m", "tools.release.macos"], env
        )
        return [log, *mac(self.target, directory, "x86_64", self.run + ".1")]

    def guest(self, stage: str) -> list[Path]:
        log = self.invoke(
            "guest-" + stage,
            [
                sys.executable,
                "-m",
                "tools.release.hybrid_windows",
                stage,
                str(self.win),
            ],
        )
        if stage == "validate":
            return [log, self.win / "tests.json"]
        return [
            log,
            self.win / f"windows-{stage}.json",
            *sorted((self.win / "files").iterdir()),
        ]

    def companion(self) -> list[Path]:
        cache = Path(os.environ["LSS_SOURCE_CACHE"])
        require(
            not cache.exists() or digest(cache) == LOCK["sha256"],
            "Do not overwrite a changed source cache",
        )
        out = self.root / "companion"
        with tempfile.TemporaryDirectory(dir=self.root) as scratch:
            tmp = Path(scratch) / "assets"
            self.target.prepare(self.win / "files", tmp, cache, self.run)
            self.target.verify(tmp, self.run)
            tmp.rename(out)
        return list(out.iterdir())

    def local(self, build: bool) -> None:
        self.stage("quality", self.quality)
        self.stage("science", self.science)
        self.stage("intel-tests", self.intel_tests)
        if build:
            self.stage("intel-build", self.freeze)

    def windows(self, build: bool, verify: bool) -> None:
        self.stage("windows-tests", lambda: self.guest("validate"))
        if build:
            self.stage("windows-build", lambda: self.guest("build"))
            self.stage("source", self.companion)
        if verify:
            self.stage("windows-lifecycle", lambda: self.guest("verify"))

    def arm(self) -> bool:
        proof = self.root / "arm-native.json"
        if proof.exists():
            checked(proof, self.rev, self.key)
            return True
        run = hybrid_arm.collect(self.target, self.root)
        if not run:
            return False
        out = self.root / "arm"
        self.stage(
            "arm-native",
            lambda: [
                out / "artifact.json",
                out / "tests.json",
                self.root / "arm.zip",
                *mac(self.target, out / "files", "arm64", run),
            ],
        )
        return True

    def assemble(self) -> list[Path]:
        lanes = {"intel": self.intel, "windows": self.win, "arm": self.root / "arm"}
        nodes = [
            hybrid_tests.check(
                json.loads((p / "tests.json").read_bytes()), self.rev, lane
            )
            for lane, p in lanes.items()
        ]
        require(nodes[0] == nodes[1] == nodes[2], "Different platform collections")
        dest = self.root / "rehearsal-only"
        with tempfile.TemporaryDirectory(dir=self.root) as scratch:
            tmp = Path(scratch) / "candidate"
            shutil.copytree(self.root / "companion", tmp)
            for lane, arch in [("intel", "x86_64"), ("arm", "arm64")]:
                for suffix in ("", ".sha256"):
                    file = self.target.macs[arch] + suffix
                    shutil.copyfile(lanes[lane] / "files" / file, tmp / file)
            assets = self.target.verify(tmp, self.run, complete=True)
            plan(self.target, assets)
            tmp.rename(dest)
        return list(dest.iterdir())

    def finish(self, simulate: bool) -> None:
        for name in (
            "quality",
            "science",
            "intel-tests",
            "intel-build",
            "arm-native",
            "windows-tests",
            "windows-build",
            "source",
            "windows-lifecycle",
        ):
            checked(self.root / (name + ".json"), self.rev, self.key)
        self.stage("assembly", self.assemble)
        if simulate:
            assets = self.target.verify(
                self.root / "rehearsal-only", self.run, complete=True
            )
            data = json.dumps(plan(self.target, assets), indent=2, sort_keys=True)
            out = self.root / "simulated-draft.json"
            if out.exists():
                require(out.read_text() == data, "Simulation modified")
            else:
                with out.open("x") as stream:
                    stream.write(data)


def native_env() -> dict[str, str]:
    return {
        key: os.environ["LSS_" + key]
        for key in ("DYLD_FRAMEWORK_PATH", "DYLD_LIBRARY_PATH", "SSL_CERT_FILE")
        if "LSS_" + key in os.environ
    }


def profile() -> dict[str, str]:
    """The test-only interpreter must also install the isolated-child guard."""
    base = Path(os.environ["LSS_PROFILE"])
    require(
        base.is_absolute()
        and base.resolve() == base
        and base.stat().st_uid == os.getuid()
        and not base.stat().st_mode & 0o077,
        "Unsafe profile root",
    )
    env = {
        "S": str(ROOT),
        "PYTHONOPTIMIZE": "0",
        "PYTEST_PLUGINS": "",
        "PYTHONPATH": "",
        "PYTHONDONTWRITEBYTECODE": "1",
        "QT_QPA_PLATFORM": "offscreen",
        "PYTEST_ADDOPTS": f"-o cache_dir={base}/pytest",
    }
    for key, folder in dict(
        HOME="home",
        TMPDIR="tmp",
        CFFIXED_USER_HOME="home",
        XDG_CONFIG_HOME="home/config",
        XDG_DATA_HOME="home/data",
        XDG_CACHE_HOME="home/cache",
    ).items():
        path = base / folder
        require(path.resolve() == path and path.is_dir(), "Missing isolated folder")
        env[key] = str(path)
    return env | native_env()


def main() -> None:

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        choices=(
            "preflight",
            "validate",
            "build",
            "verify",
            "rehearsal",
            "publish",
            "resume",
            "status",
        ),
    )
    parser.add_argument("root", type=Path)
    parser.add_argument("--simulate", action="store_true")
    parser.add_argument(
        "--lane", choices=("intel", "windows", "arm", "all"), default="all"
    )
    args = parser.parse_args()
    require(
        args.action != "publish" or args.simulate,
        "Only offline simulation is available",
    )
    import fcntl

    rev = checkout()
    root = args.root / rev
    require(
        root.is_absolute() and root.resolve() == root and not root.is_relative_to(ROOT),
        "Use isolated external storage",
    )
    os.umask(0o077)
    root.mkdir(exist_ok=True, parents=True)
    require(
        args.root.stat().st_uid == os.getuid()
        and not args.root.stat().st_mode & 0o077
        and root.stat().st_uid == os.getuid()
        and not root.stat().st_mode & 0o077,
        "Private output required",
    )
    require(not any(p.is_symlink() for p in root.rglob("*")), "Aliased evidence")
    with (root / ".lock").open("a") as lock:
        if args.action != "status":
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        secret = args.root / ".local-key"
        if not secret.exists():
            require(not any(root.glob("*.json")), "Missing original trust key")
            with secret.open("xb") as f:
                f.write(secrets.token_bytes(32))
        require(
            secret.resolve() == secret
            and secret.stat().st_uid == os.getuid()
            and not secret.stat().st_mode & 0o077
            and secret.stat().st_nlink == 1
            and secret.stat().st_size == 32,
            "Unprotected key",
        )
        c = Campaign(root, rev, secret.read_bytes())
        if args.action == "status":
            for marker in sorted(root.glob("*.started")):
                proof = marker.with_suffix(".json")
                if proof.exists():
                    print(checked(proof, rev, c.key)["stage"], "verified")
                else:
                    print(marker.stem, "incomplete, review log")
            return
        if args.action == "preflight":
            print(rev, c.target.version, root)
            profile()
            for key in (
                "LSS_TEST_PYTHON",
                "LSS_BUILD_PYTHON",
                "LSS_REFERENCES",
                "LSS_SOURCE_CACHE",
                "LSS_FIXTURES",
            ):
                require(Path(os.environ[key]).exists(), "Missing " + key)
            return
        if args.action in ("verify", "publish"):
            require(args.lane == "all", "Verify the joint evidence")
            c.finish(args.simulate)
            return
        if (
            args.lane in ("arm", "all")
            and args.action != "resume"
            and not (root / "arm-native.json").exists()
        ):
            hybrid_arm.dispatch(c.target, root)
        errors = []
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            jobs = []
            if args.lane in ("windows", "all"):
                jobs.append(
                    pool.submit(
                        c.windows,
                        args.action != "validate",
                        args.action != "validate" and args.action != "build",
                    )
                )
            if args.lane in ("intel", "all"):
                jobs.append(pool.submit(c.local, args.action != "validate"))
            for job in concurrent.futures.as_completed(jobs):
                if job.exception():
                    errors.append(str(job.exception()))
        if args.lane in ("arm", "all"):
            if not c.arm():
                errors.append("ARM pending, resume later")
        require(not errors, " | ".join(errors))
        if args.lane == "all" and args.action not in ("build", "validate"):
            c.finish(args.simulate)


if __name__ == "__main__":
    main()
