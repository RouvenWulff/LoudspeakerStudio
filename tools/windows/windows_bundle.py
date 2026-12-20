"""Build on Windows x64 and verify the actual ZIP from a separate location."""

import hashlib
import json
import os
import platform
import re
import shutil
import struct
import subprocess
import sys
import tomllib
from importlib.metadata import distribution, version
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QImage, QImageWriter, QPainter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
APP = "LoudspeakerStudio"
VERSION = version(APP)
RUNTIME = (APP, "PySide6", "numpy", "scipy", "pyqtgraph", "colorama")
TOOLS = ("pyinstaller", "pyinstaller-hooks-contrib")
SIZES = (16, 24, 32, 48, 64, 128, 256)


def icon(logo: Path) -> bytes:
    """PNG-backed ICO entries. Center the unmodified wordmark at each size."""
    source = QImage(str(logo))
    if source.isNull():
        raise ValueError("Missing artwork")
    header = struct.pack("<HHH", 0, 1, len(SIZES))
    data = bytearray()
    for size in SIZES:
        image = QImage(size, size, QImage.Format.Format_ARGB32)
        image.fill(Qt.GlobalColor.transparent)
        scaled = source.scaledToWidth(size, Qt.TransformationMode.SmoothTransformation)
        with QPainter(image) as painter:
            painter.drawImage(0, (size - scaled.height()) // 2, scaled)
        buffer = QBuffer()
        if not buffer.open(QIODevice.OpenModeFlag.WriteOnly) or not QImageWriter(
            buffer, b"png"
        ).write(image):
            raise OSError("ICO encoding failed")
        png = bytes(buffer.data().data())
        header += struct.pack(
            "<BBBBHHII",
            size % 256,
            size % 256,
            0,
            0,
            1,
            32,
            len(png),
            6 + 16 * len(SIZES) + len(data),
        )
        data.extend(png)
    return header + data


def identity() -> tuple[str, str]:
    """Derive both Windows resource and archive naming from project metadata."""
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)a(\d+)", VERSION)
    if not match:
        raise ValueError("Expected an Alpha version")
    numbers = tuple(map(int, match.groups()))
    base, alpha = VERSION.split("a")
    display = f"{base} Alpha {alpha}"
    resource = f"""VSVersionInfo(
 ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}, mask=63,
 flags=2, OS=0x40004, fileType=1, subtype=0, date=(0,0)),
 kids=[StringFileInfo([StringTable('040904B0', [
 StringStruct('ProductName','{APP}'),
 StringStruct('FileDescription','{APP} {display}'),
 StringStruct('FileVersion','{display}'),
 StringStruct('ProductVersion','{display}'),
 StringStruct('InternalName','{APP}'),
 StringStruct('OriginalFilename','{APP}.exe')])]),
 VarFileInfo([VarStruct('Translation',[1033,1200])])])"""
    return f"{APP}-{base}-alpha.{alpha}-Windows-x64", resource


def notices(folder: Path) -> None:
    shutil.copyfile(ROOT / "LICENSE", folder / "LICENSE.txt")
    shutil.copyfile(HERE / "THIRD-PARTY.md", folder / "THIRD-PARTY.md")
    shutil.copyfile(ROOT / "docs/windows-alpha-de.md", folder / "README-DE.md")
    licenses = folder / "licenses"
    licenses.mkdir()
    shutil.copyfile(HERE / "LGPL-3.0.txt", licenses / "LGPL-3.0.txt")
    shutil.copyfile(Path(sys.base_prefix) / "LICENSE.txt", licenses / "Python.txt")
    for package in ("numpy", "scipy", "pyqtgraph", "colorama", "pyinstaller"):
        dist = distribution(package)
        found = False
        for item in dist.files or []:
            if ".dist-info/" not in str(item) or not re.search(
                r"licen[cs]e|copying|notice", str(item), re.I
            ):
                continue
            target = licenses / package / Path(*item.parts[1:])
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(str(dist.locate_file(item)), target)
            found = True
        if not found:
            raise RuntimeError(f"No license for {package}")


def runtime_metadata(internal: Path) -> None:
    """Replace installation records only inside the temporary frozen copy."""
    for name in RUNTIME:
        dist = distribution(name)
        metadata = next(
            f for f in dist.files or [] if str(f).endswith(".dist-info/METADATA")
        )
        target = internal / str(metadata)
        target.parent.mkdir(parents=True, exist_ok=True)
        # Automatic metadata collection can include the original installer
        # records and build paths. Preserve licenses and runtime entry points.
        for record in ("direct_url.json", "RECORD", "INSTALLER", "REQUESTED", "WHEEL"):
            (target.parent / record).unlink(missing_ok=True)
        shutil.copyfile(str(dist.locate_file(metadata)), target)
    # The pyqtgraph hook collects static type stubs alongside its runtime data.
    for stub in (internal / "pyqtgraph" / "Qt").rglob("*.pyi"):
        stub.unlink()


def freeze(work: Path, info: Path) -> Path:
    from windows_launcher import build_launcher
    from windows_runtime import prepare

    logo = ROOT / "assets/logo.png"
    ico = work / "logo.ico"
    ico.write_bytes(icon(logo))
    resource = work / "version.txt"
    resource.write_text(identity()[1], encoding="utf-8")
    args = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--onedir",
        "--windowed",
        "--noupx",
        "--name",
        APP,
        "--contents-directory",
        "_internal",
        "--icon",
        str(ico),
        "--version-file",
        str(resource),
        "--add-data",
        f"{logo}:assets",
        "--add-data",
        f"{info}:.",
        "--paths",
        str(ROOT / "src"),
        "--distpath",
        str(work / "dist"),
        "--workpath",
        str(work / "work"),
        "--specpath",
        str(work),
    ]
    for name in (
        "pytest",
        "mypy",
        "tkinter",
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineWidgets",
        "PySide6.QtWebEngineQuick",
        "PySide6.QtPdfWidgets",
        "PySide6.QtQml",
        "PySide6.QtQuick",
    ):
        args.extend(("--exclude-module", name))
    subprocess.run([*args, str(HERE / "launcher.py")], cwd=ROOT, check=True)
    folder = work / "dist" / APP
    internal = folder / "_internal"
    runtime_metadata(internal)
    required = prepare(internal, Path(os.environ["SystemRoot"]) / "System32")
    for library in ("qwindows.dll", "Qt6Core.dll", "Qt6Pdf.dll"):
        if not any(internal.rglob(library)):
            raise RuntimeError(f"Missing Qt runtime library {library}")
    outer = work / APP
    outer.mkdir()
    folder.rename(outer / "app")
    folder = outer
    build_launcher(work, folder / f"{APP}.exe", VERSION, required)
    notices(folder)
    revision = json.loads(info.read_bytes())["revision"]
    (folder / "SOURCE-CODE.txt").write_text(
        f"{APP} {VERSION}   {revision}\n"
        f"https://github.com/RouvenWulff/LoudspeakerStudio/tree/{revision}\n"
        f"Download LoudspeakerStudio-Sources-{revision[:12]}.zip next to this ZIP.\n"
        "It includes the application, build scripts, dependency sources and notices.\n"
        "Keep both downloads available together at no additional charge.\n"
        "See THIRD-PARTY.md for license terms and library replacement.\n",
        encoding="utf-8",
    )
    return folder


def archive(folder: Path, path: Path) -> None:
    with ZipFile(path, "x", compression=ZIP_DEFLATED) as z:
        for file in sorted(folder.rglob("*")):
            relative = file.relative_to(folder.parent)
            if (
                file.is_symlink()
                or file.suffix.lower()
                in {
                    ".pyi",
                    ".lss",
                    ".zma",
                    ".frd",
                    ".log",
                    ".key",
                    ".pem",
                    ".ini",
                    ".pfx",
                    ".git",
                }
                or file.name.lower()
                in {"direct_url.json", ".env", ".git", "recovery", "anti.dot"}
            ):
                raise ValueError(f"Unintended file {relative}")
            if file.is_file():
                z.write(file, relative.as_posix())


def verify(path: Path, build: str) -> None:
    with TemporaryDirectory(prefix="Alpha Ü ") as tmp:
        clean = Path(tmp)
        with ZipFile(path) as z:
            z.extractall(clean)
        runtime = clean / APP
        exe = runtime / f"{APP}.exe"
        system = Path(os.environ["SystemRoot"])
        env = {
            k: os.environ[k]
            for k in (
                "SystemRoot",
                "WINDIR",
                "TEMP",
                "TMP",
                "USERPROFILE",
                "LOCALAPPDATA",
                "APPDATA",
                "COMSPEC",
            )
            if k in os.environ
        }
        env.update(PATH=f"{system / 'System32'};{system}", QT_QPA_PLATFORM="windows")
        env["LSS_BUILD_TEST"] = "1"
        if os.environ.get("GITHUB_ACTIONS") == "true":
            env["LSS_RUNNER_CLIPBOARD_TEST"] = "1"
        # No Python, Qt, repository or build-tool paths in the child environment.
        try:
            subprocess.run(
                [str(exe), "--internal-smoke-test"],
                env=env,
                cwd=clean,
                check=True,
                timeout=120,
            )
        except subprocess.SubprocessError:
            trace = clean / "smoke-trace.txt"
            if trace.exists():
                print(trace.read_text(encoding="utf-8", errors="replace")[-8000:])
            else:
                print("Smoke launcher did not create its trace")
            raise
        actual = json.loads((clean / "smoke.json").read_text(encoding="utf-8"))
        if actual != {
            "version": VERSION,
            "platform": "windows",
            "build": build,
            "frozen": True,
        }:
            raise RuntimeError(f"Unexpected smoke result {actual}")
        subprocess.run(
            [str(exe), "--internal-visible-test"],
            env=env,
            cwd=clean,
            check=True,
            timeout=90,
        )
        result = (clean / "visible.txt").read_text(encoding="ascii")
        if result != "windows: shown, diagrams, navigation, closed":
            raise RuntimeError("Visible desktop startup incomplete")
        print(result)


def main() -> None:
    if (
        sys.platform != "win32"
        or platform.machine().lower() != "amd64"
        or struct.calcsize("P") != 8
        or sys.version_info[:2] != (3, 13)
    ):
        raise SystemExit("Native Windows x64 with CPython 3.13 required")
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    run = f"{os.environ['GITHUB_RUN_ID']}.{os.environ['GITHUB_RUN_ATTEMPT']}"
    if revision != os.environ["GITHUB_SHA"] or VERSION != project["project"]["version"]:
        raise RuntimeError("Incorrect checkout or installed version")
    out = ROOT / "dist" / "alpha"
    out.mkdir(parents=True, exist_ok=False)
    info = out / "build.json"
    packages = (
        *RUNTIME,
        *TOOLS,
        "shiboken6",
        "PySide6_Essentials",
        "PySide6_Addons",
        "PySide6_Pdf",
    )
    data = {
        "version": VERSION,
        "run": run,
        "revision": revision,
        "python": platform.python_version(),
        "runner": os.environ.get("ImageVersion"),
        "signed": False,
        "packages": {name: version(name) for name in packages},
    }
    info.write_text(json.dumps(data, indent=2), encoding="utf-8")
    with TemporaryDirectory() as tmp:
        folder = freeze(Path(tmp), info)
        zip_path = out / (identity()[0] + ".zip")
        archive(folder, zip_path)
    verify(zip_path, f"Windows x64 #{run} · {revision[:12]}")
    with zip_path.open("rb") as stream:
        checksum = hashlib.file_digest(stream, "sha256").hexdigest()
    (out / (zip_path.name + ".sha256")).write_text(
        f"{checksum}  {zip_path.name}\n", encoding="ascii"
    )
    print(f"Verified extracted Windows application {zip_path.name} {checksum}")


if __name__ == "__main__":
    main()
