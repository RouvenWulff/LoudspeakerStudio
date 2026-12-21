"""Wrap the already smoke-tested portable archive on the Windows builder."""

import json
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from .installer_art import render_banner
from .package import APP, HERE, INTERNAL, ROOT, Target, digest, inventory, require

TOOLS = HERE.parent / "windows"
ICONS = HERE.parents[1] / "assets/icons"


def stage(target: Target, build: Path, work: Path) -> str:
    """Derive the installer payload solely from the verified ZIP and file icons."""
    binary = build / target.binary
    checksum = digest(binary)
    require(
        (build / (target.binary + ".sha256")).read_text().split()
        == [checksum, target.binary],
        "Wrong portable checksum",
    )
    with ZipFile(binary) as z:
        names = inventory(z)
        require(
            all(name.startswith(ROOT) for name in names)
            and {ROOT + APP + ".exe", ROOT + "app/" + APP + ".exe"} <= names,
            "Invalid application layout",
        )
        raw = z.read(INTERNAL + "build.json")
        meta = json.loads(raw)
        require(
            raw == (build / "build.json").read_bytes()
            and meta["revision"] == target.revision
            and meta["version"] == target.version,
            "Wrong application build",
        )
        for name in sorted(names):
            output = work / name
            output.parent.mkdir(parents=True, exist_ok=True)
            with z.open(name) as src, output.open("xb") as dst:
                shutil.copyfileobj(src, dst)

    payload = work / APP
    icons = payload / "FileIcons"
    icons.mkdir()
    for ext in ("LSS", "LSSD", "LSSL"):
        shutil.copyfile(ICONS / "files" / (ext + ".ico"), icons / (ext + ".ico"))
    shutil.copyfile(ICONS / "app.ico", work / "app.ico")
    for script in ("setup", "wizard", "redist", "prerequisites", "runtime-flow"):
        shutil.copyfile(TOOLS / f"{script}.iss", work / f"{script}.iss")
    render_banner(ICONS.parent, work / "banner.bmp")
    manifest = work / "payload.sha256"
    files = sorted(p for p in payload.rglob("*") if p.is_file())
    for path in files:
        relative = path.relative_to(payload).as_posix()
        require(
            len(relative) < 240 and not set(relative).intersection("*?{}"),
            f"Unsafe extraction pattern {relative}",
        )
    manifest.write_text(
        "".join(f"{digest(p)}  {p.relative_to(payload).as_posix()}\n" for p in files),
        encoding="utf-8-sig",
        newline="\n",
    )
    return digest(manifest)


def main() -> None:
    require(sys.platform == "win32", "Windows builder required")
    version = tomllib.loads(Path("pyproject.toml").read_text("utf-8"))["project"][
        "version"
    ]
    target = Target(os.environ["GITHUB_SHA"], version)
    build = Path("dist/alpha").resolve()
    compiler = Path(sys.argv[1]).resolve(strict=True)
    with TemporaryDirectory() as folder:
        work = Path(folder)
        manifest = stage(target, build, work)
        shutil.copyfile("redist-check.exe", work / "redist-check.exe")
        size = sum(p.stat().st_size for p in (work / APP).rglob("*") if p.is_file())
        subprocess.run(
            [
                str(compiler),
                "/O" + str(build),
                "/F" + Path(target.setup).stem,
                "/DDisplay=" + target.display,
                "/DNumeric=" + version.replace("a", "."),
                "/DInventory=" + manifest,
                "/DPayloadSize=" + str(size),
                "setup.iss",
            ],
            cwd=work,
            check=True,
        )
    setup = build / target.setup
    checksum = digest(setup)
    (build / (target.setup + ".sha256")).write_text(
        f"{checksum}  {target.setup}\n", encoding="ascii"
    )
    (build / "installer.json").write_bytes(
        target.receipt(
            (build / "build.json").read_bytes(), digest(build / target.binary), checksum
        )
    )


if __name__ == "__main__":
    main()
