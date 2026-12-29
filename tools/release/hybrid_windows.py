"""Send an exact Git bundle to a Windows 11 Parallels guest for isolated checks."""

import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import tomllib
import urllib.request
from pathlib import Path
from zipfile import ZipFile

from .package import LOCK, Target, digest, git, require

HERE = Path(__file__).resolve().parent
PORTABLE = {
    "git.zip": (
        "https://github.com/git-for-windows/git/releases/download/"
        "v2.56.1.windows.2/MinGit-2.56.1.2-64-bit.zip",
        "e9a9cad9be796c049d2bf709aadb728d85615011675b8e0c67548bda66f30d28",
    ),
    "llvm.zip": (
        "https://github.com/mstorsjo/llvm-mingw/releases/download/"
        "20261215/llvm-mingw-20261215-ucrt-x86_64.zip",
        "3a8a99a53ba23f48e8f9c41214e3170a97aeb1b0b7d9dd2eb4e2c514669a2797",
    ),
    "inno.exe": (LOCK["inno"]["url"], LOCK["inno"]["sha256"]),
}
SQLITE_SHA256 = "ef18d4493faf4c0d0674fe472dc8eec246f4dd22043d851997a3e3e5c868e9b5"
ALPHA12_SHA256 = "b61748ac9f7c095de84de900eac31469a964d529769362871e3ad13d8ec23375"
STAGES = ("validate", "build", "verify")


def pins(stage: str) -> dict[str, tuple[str, str]]:
    if stage != "build":
        return {"git.zip": PORTABLE["git.zip"]}
    text = (HERE.parent / "windows/redist.iss").read_text("ascii")
    (url,) = re.findall(
        r'RedistUrl "(https://download\.visualstudio\.microsoft\.com/[^"]+)"', text
    )
    (sha,) = re.findall(r'RedistHash "([a-f0-9]{64})"', text)
    return PORTABLE | {"VC_redist.x64.exe": (url, sha)}


def acquire(stage: str, scratch: Path, cache: Path) -> None:
    cache.mkdir(parents=True, exist_ok=True)
    for name, (url, sha) in pins(stage).items():
        item = cache / name
        if not item.exists():
            with tempfile.TemporaryDirectory(dir=cache) as tmp:
                temp = Path(tmp) / name
                with urllib.request.urlopen(url, timeout=120) as response:
                    require(response.url.startswith("https://"), "Insecure redirect")
                    with temp.open("xb") as stream:
                        shutil.copyfileobj(response, stream)
                require(digest(temp) == sha, f"Unexpected download for {name}")
                temp.rename(item)
        require(not item.is_symlink() and digest(item) == sha, f"Invalid {name}")
        shutil.copyfile(item, scratch / name)


def sqlite_input(scratch: Path) -> None:
    """Recover the exact pinned CPython SQLite library from verified Alpha 12."""
    default = (
        HERE.parents[2]
        / "LoudspeakerStudio-Distribution"
        / "01 - Releases"
        / "0.1.0 Alpha 12"
        / "Package"
        / "LoudspeakerStudio-0.1.0-alpha.12-Windows-x64.zip"
    )
    source = Path(os.environ.get("LSS_WINDOWS_SQLITE_SOURCE", default))
    require(digest(source) == ALPHA12_SHA256, "Unverified Windows Python archive")
    output = scratch / "sqlite3.dll"
    with ZipFile(source) as bundle, output.open("xb") as stream:
        stream.write(bundle.read("LoudspeakerStudio/app/_internal/sqlite3.dll"))
    require(digest(output) == SQLITE_SHA256, "Unexpected SQLite library")


def explorer() -> Path:
    override = os.environ.get("LSS_WINDOWS_EXPLORER")
    if override:
        choices = [Path(override)]
    else:
        choices = list(
            (Path.home() / "Applications (Parallels)").glob("*/Explorer.app")
        )
    require(len(choices) == 1 and choices[0].is_dir(), "Set LSS_WINDOWS_EXPLORER")
    return choices[0]


def run_guest(stage: str, scratch: Path, revision: str) -> None:
    """Only numeric, hexadecimal and enumerated values enter the batch command."""
    require(stage in STAGES and re.fullmatch("[0-9a-f]{40}", revision), "Bad task")
    task = scratch / "guest.py"
    task.write_bytes(git("show", revision + ":tools/release/windows_guest.py"))
    hashes = {p.name: digest(p) for p in scratch.iterdir() if p.is_file()}
    manifest = scratch / "request.json"
    manifest.write_text(json.dumps(dict(stage=stage, revision=revision, files=hashes)))
    command = scratch / "run.cmd"
    bootstrap = (
        "import sys,hashlib,pathlib; data=pathlib.Path(sys.argv[1]).read_bytes(); "
        "hashlib.sha256(data).hexdigest()=='SCRIPT' or sys.exit(71); "
        "exec(compile(data,'guest.py','exec'))"
    )
    command.write_text(
        r"""@echo off
setlocal
set "OUT=%~dp0"
set "DEV=%LOCALAPPDATA%\LoudspeakerStudioDev"
call :run >"%OUT%guest.log" 2>&1
>"%OUT%done" echo %ERRORLEVEL%
exit /b
:run
cd /d "%DEV%" || exit /b 3
"%DEV%\venv\Scripts\python.exe" -I -B -u -c "BOOT" "%OUT%guest.py" REQUEST
exit /b %ERRORLEVEL%
""".replace("BOOT", bootstrap)
        .replace("SCRIPT", hashes["guest.py"])
        .replace("REQUEST", digest(manifest)),
        encoding="ascii",
        newline="\r\n",
    )
    vm = Path(
        os.environ.get("LSS_WINDOWS_VM", Path.home() / "Parallels/Windows 11.pvm")
    )
    require(vm.is_dir(), "Missing Windows 11 VM")
    app = explorer()
    subprocess.run(["open", "-g", "-a", "Parallels Desktop", str(vm)], check=True)
    subprocess.run(["open", "-g", "-a", str(app), str(command)], check=True)
    started = time.monotonic()
    log = scratch / "guest.log"
    while True:
        marker = scratch / "done"
        if marker.is_file() and (code := marker.read_text().strip()):
            require(code == "0", f"Windows {stage} exited with {code}. See {log}")
            return
        if time.monotonic() - started > (10800 if log.exists() else 180):
            raise TimeoutError(f"Check Windows session and share. Preserve {scratch}")
        time.sleep(2)


def artifacts(root: Path, target: Target) -> dict[str, str]:
    """Recheck package contents against Git, including all six receipts."""
    files = root / "files"
    require(
        {p.name for p in files.iterdir()} == target.windows_files,
        "Incomplete Windows result",
    )
    require(
        all(p.is_file() and not p.is_symlink() for p in files.iterdir()),
        "Invalid files",
    )
    hashes = {p.name: digest(p) for p in files.iterdir()}
    run = str(int(target.revision[:12], 16))
    raw, _ = target.windows(files / target.binary, run)
    require(raw == (files / "build.json").read_bytes(), "Mismatched ZIP receipt")
    require(json.loads(raw)["run"] == run + ".1", "Unexpected local attempt")
    for name in (target.binary, target.setup):
        require(
            (files / (name + ".sha256")).read_text().split() == [hashes[name], name],
            "Invalid digest",
        )
    require(
        (files / "installer.json").read_bytes()
        == target.receipt(raw, hashes[target.binary], hashes[target.setup]),
        "Mismatched installer receipt",
    )
    return hashes


def execute(stage: str, root: Path) -> None:
    from .hybrid_tests import check

    revision = git("rev-parse", "HEAD").decode().strip()
    require(not git("status", "--porcelain"), "Dirty checkout")
    version = tomllib.loads(Path("pyproject.toml").read_text())["project"]["version"]
    target = Target(revision, version)
    require(
        root.is_absolute()
        and root.resolve() == root
        and not root.resolve().is_relative_to(HERE.parents[1]),
        "External Windows output required",
    )
    root.mkdir(exist_ok=True, parents=True)
    require(not any(p.is_symlink() for p in root.rglob("*")), "Unsafe Windows output")
    cache = Path(os.environ.get("LSS_WINDOWS_CACHE", root.parent / "windows-tools"))
    require(
        cache.is_absolute()
        and cache.resolve() == cache
        and not cache.is_relative_to(HERE.parents[1]),
        "External Windows cache required",
    )
    if stage != "validate":
        check(json.loads((root / "tests.json").read_bytes()), revision, "windows")
    if stage == "verify":
        hashes = artifacts(root, target)
        require(
            json.loads((root / "windows-build.json").read_bytes())["files"] == hashes,
            "Build changed",
        )
    work = Path(tempfile.mkdtemp(prefix=stage + "-", dir=root))
    print("Windows", stage, "log", work / "guest.log", flush=True)
    acquire(stage, work, cache)
    sqlite_input(work)
    subprocess.run(
        ["git", "bundle", "create", str(work / "source.bundle"), "HEAD"], check=True
    )
    if stage == "verify":
        for name in target.windows_files:
            shutil.copyfile(root / "files" / name, work / name)
    run_guest(stage, work, revision)
    result = work / "result"
    expected = {
        "validate": {"tests.json", "part-0.json", "part-1.json"},
        "build": {"files", "windows-build.json"},
        "verify": {"windows-verify.json"},
    }[stage]
    require(
        result.resolve() == result
        and {f.name for f in result.iterdir()} == expected
        and not any(
            p.is_symlink() or (p.is_file() and p.stat().st_nlink != 1)
            for p in result.rglob("*")
        )
        and not any((root / name).exists() for name in expected),
        "Unexpected or pre-existing Windows result",
    )
    if stage == "validate":
        check(json.loads((result / "tests.json").read_bytes()), revision, "windows")
    else:
        receipt = json.loads((result / f"windows-{stage}.json").read_bytes())
        request = json.loads((work / "request.json").read_bytes())
        require(
            receipt["revision"] == revision
            and receipt["python"] == LOCK["python"]
            and receipt["tools"] == request["files"]
            and receipt["tools"]["sqlite3.dll"] == SQLITE_SHA256
            and all(
                receipt["tools"][key] == pin for key, (_, pin) in pins(stage).items()
            )
            and set(receipt["seconds"])
            == (
                {"native", "portable", "installer"}
                if stage == "build"
                else {"lifecycle"}
            )
            and all(
                type(value) in (float, int) and 0 < value < 10800
                for value in receipt["seconds"].values()
            )
            and receipt["files"]
            == artifacts(result if stage == "build" else root, target),
            "Unbound Windows result",
        )
        if stage == "verify":
            require(receipt["lifecycle"] is True, "Missing installer lifecycle")
    require(
        git("rev-parse", "HEAD").decode().strip() == revision
        and not git("status", "--porcelain"),
        "Checkout changed",
    )
    for item in result.iterdir():
        require(not (root / item.name).exists(), "Preserve previous Windows evidence")
        target_path = root / item.name
        if item.is_dir():
            shutil.copytree(item, target_path)
        else:
            with item.open("rb") as source, target_path.open("xb") as dest:
                shutil.copyfileobj(source, dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=STAGES)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    execute(args.stage, args.out)
