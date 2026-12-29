"""Freeze and verify a single native macOS slice on its own architecture."""

import json
import os
import platform
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
from importlib.metadata import distribution, version
from pathlib import Path

from .package import APP, LOCK, deployment_floor, digest, require

ROOT = Path(__file__).resolve().parents[2]
IDENTITY = "com.loudspeakerstudio.LoudspeakerStudio"
ARCH = {"x86_64": "Intel", "arm64": "Apple-Silicon"}


def command(*args: str | Path, cwd: Path | None = None) -> str:
    return subprocess.check_output(args, cwd=cwd, text=True).strip()


def icon(folder: Path) -> Path:
    icons = folder / "App.iconset"
    icons.mkdir()
    for size in (16, 32, 128, 256, 512):
        for factor in (1, 2):
            px = size * factor
            dest = icons / f"icon_{size}x{size}{'@2x' if factor == 2 else ''}.png"
            src = ROOT / f"assets/icons/app-{px}.png"
            if src.is_file():
                shutil.copyfile(src, dest)
            else:
                command(
                    "sips",
                    "-Z",
                    str(px),
                    ROOT / "assets/icons/app-1024.png",
                    "--out",
                    dest,
                )
    command("iconutil", "-c", "icns", icons)
    return folder / "App.icns"


def notices(folder: Path, revision: str) -> None:
    folder.mkdir()
    shutil.copyfile(ROOT / "LICENSE", folder / "LICENSE.txt")
    shutil.copyfile(ROOT / "tools/windows/LGPL-3.0.txt", folder / "LGPL-3.0.txt")
    shutil.copyfile(ROOT / "tools/macos/Notices.md", folder / "Notices.md")
    (folder / "Source.txt").write_text(
        f"{revision}\n{APP}-Sources-{revision[:12]}.zip\n"
    )
    for package in ("numpy", "scipy", "pyqtgraph", "colorama", "pyinstaller"):
        dist = distribution(package)
        found = False
        for item in dist.files or []:
            if ".dist-info/" in str(item) and re.search(
                "licen[cs]e|copying|notice", str(item), re.I
            ):
                out = folder / package / Path(*item.parts[1:])
                out.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(str(dist.locate_file(item)), out)
                found = True
        require(found, f"Missing license for {package}")
    python = Path(sys.base_prefix)
    license_file = (
        python / "LICENSE.txt"
        if (python / "LICENSE.txt").exists()
        else python / "lib/python3.13/LICENSE.txt"
    )
    require(license_file and license_file.is_file(), "Python license")
    shutil.copyfile(license_file, folder / "Python.txt")


def native_files(app: Path, arch: str) -> tuple[str, int]:
    """Require native thin Mach-O code, no external private library paths."""
    minimum = (0, 0, 0)
    count = 0
    for path in app.rglob("*"):
        if path.is_symlink():
            require(path.resolve(strict=True).is_relative_to(app), "External link")
            continue
        if not path.is_file():
            continue
        with path.open("rb") as stream:
            magic = stream.read(4)
        if magic not in (b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe", b"\xca\xfe\xba\xbf"):
            continue
        require(
            command("lipo", "-archs", path) == arch, f"Unexpected architecture: {path}"
        )
        command("codesign", "--verify", "--strict", path)
        loads = command("otool", "-l", path)
        versions = re.findall(
            r"(?:\bminos|LC_VERSION_MIN_MACOSX\s+cmdsize \d+\s+version)\s+([\d.]+)",
            loads,
        )
        require(versions, f"No deployment target: {path}")
        for value in versions:
            major, minor, patch = ([int(x) for x in value.split(".")] + [0, 0])[:3]
            minimum = max(minimum, (major, minor, patch))
        for target in re.findall(r"^\s+(?:name|path) (/.*) \(offset", loads, re.M):
            require(target.startswith(("/usr/lib/", "/System/Library/")), target)
        count += 1
    require(count > 0 and any(app.rglob("libqcocoa.dylib")), "Missing Cocoa runtime")
    return ".".join(map(str, minimum)), count


def freeze(work: Path, arch: str, revision: str, run: str) -> tuple[Path, str, int]:
    v = version(APP)
    info = work / "build.json"
    info.write_text(
        json.dumps(
            dict(
                version=v,
                revision=revision,
                run=run,
                platform="macOS",
                architecture=arch,
            )
        )
    )
    notices(work / "Licenses", revision)
    args = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--onedir",
        "--windowed",
        "--noupx",
        "--name",
        APP,
        "--target-architecture",
        arch,
        "--osx-bundle-identifier",
        IDENTITY,
        "--icon",
        str(icon(work)),
        "--paths",
        str(ROOT / "tools/windows"),
        "--add-data",
        f"{ROOT}/assets:assets",
        "--add-data",
        f"{info}:.",
        "--add-data",
        f"{work}/Licenses:Licenses",
    ]
    for package in (APP, "PySide6", "numpy", "scipy", "pyqtgraph", "colorama"):
        dist = distribution(package)
        item = next(
            f for f in dist.files or [] if str(f).endswith(".dist-info/METADATA")
        )
        args.extend(("--add-data", f"{dist.locate_file(item)}:{item.parent}"))
    for name in (
        "tkinter",
        "pytest",
        "mypy",
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineWidgets",
        "PySide6.QtWebEngineQuick",
        "PySide6.QtPdfWidgets",
        "PySide6.QtQml",
        "PySide6.QtQuick",
    ):
        args.extend(("--exclude-module", name))
    subprocess.run([*args, ROOT / "tools/macos/mac_entry.py"], cwd=work, check=True)
    app = work / "dist" / f"{APP}.app"
    main = app / "Contents/MacOS" / APP
    command("codesign", "--force", "--sign", "-", main)
    native, count = native_files(app, arch)
    minimum = deployment_floor(native, platform.mac_ver()[0])
    print("Mach-O", count, "target", native, "minimum", minimum, flush=True)
    plist = app / "Contents/Info.plist"
    data = plistlib.loads(plist.read_bytes())
    short, ordinal = v.split("a")
    data.update(
        CFBundleDisplayName=APP,
        CFBundleShortVersionString=short,
        CFBundleVersion=f"{short.split('.')[0]}.{short.split('.')[1]}.{ordinal}",
        LSMinimumSystemVersion=minimum,
        NSHighResolutionCapable=True,
        CFBundleGetInfoString=f"{APP} {short} Alpha {ordinal}",
        CFBundleDocumentTypes=[
            dict(
                CFBundleTypeName=f"{APP} {label}",
                CFBundleTypeExtensions=[suffix],
                CFBundleTypeRole="Editor",
                LSHandlerRank="Owner",
            )
            for suffix, label in (
                ("lss", "Project"),
                ("lssd", "Driver"),
                ("lssl", "Library"),
            )
        ],
    )
    plist.write_bytes(plistlib.dumps(data))
    command("codesign", "--force", "--sign", "-", app)
    command("codesign", "--verify", "--deep", "--strict", app)
    return app, native, count


def test_copy(app: Path, work: Path, arch: str, revision: str, run: str) -> None:
    """Run outside the checkout with no Python paths or developer tools."""
    require(
        command("lipo", "-archs", app / "Contents/MacOS" / APP) == arch, "Architecture"
    )
    command("codesign", "--verify", "--deep", "--strict", app)
    home = work / "profile"
    home.mkdir(exist_ok=True)
    sentinel = home / "preserved"
    if (work / "First copy.app").exists():
        require(sentinel.read_text() == revision, "Profile lost on replacement")
    else:
        sentinel.write_text(revision)
    # Hosted Intel IconServices can block Qt's widget file chooser indefinitely.
    # Require both the native desktop and a separate widget selection on Intel.
    for backend in ("cocoa", "offscreen") if arch == "x86_64" else ("cocoa",):
        print("Testing", arch, backend, flush=True)
        with tempfile.TemporaryDirectory(dir=work) as folder:
            tmp = Path(folder)
            env = dict(
                QT_QPA_PLATFORM=backend,
                HOME=str(home),
                CFFIXED_USER_HOME=str(home),
                TMPDIR=str(tmp),
                PATH="/usr/bin:/bin",
                QT_SCALE_FACTOR="2" if (work / "First copy.app").exists() else "1",
                LANG="en_US.UTF-8",
            )
            if arch == "x86_64" and os.environ.get("GITHUB_ACTIONS") == "true":
                env["LSS_INTEL_VM_SMOKE"] = "1"
            try:
                subprocess.run(
                    [app / "Contents/MacOS" / APP, "--internal-smoke-test"],
                    env=env,
                    cwd=tmp,
                    timeout=150,
                    check=True,
                )
            finally:
                if (tmp / "trace.log").exists():
                    print((tmp / "trace.log").read_text())
            record = json.loads((tmp / "smoke.json").read_bytes())
            require(
                record
                == dict(
                    platform=backend,
                    version=version(APP),
                    frozen=True,
                    build=f"macOS {arch} #{run} · {revision[:12]}",
                ),
                "Wrong packaged smoke result",
            )
            print(record, flush=True)
    command("codesign", "--verify", "--deep", "--strict", app)


def image(work: Path, app: Path, out: Path, arch: str, revision: str, run: str) -> None:
    volume = work / "volume"
    volume.mkdir()
    (volume / "Applications").symlink_to("/Applications")
    command("ditto", app, volume / app.name)
    command(
        "hdiutil",
        "create",
        "-volname",
        APP,
        "-srcfolder",
        volume,
        "-fs",
        "HFS+",
        "-format",
        "UDZO",
        out,
    )
    command("hdiutil", "verify", out)
    mount = work / "mount"
    command("hdiutil", "attach", "-readonly", "-nobrowse", "-mountpoint", mount, out)
    try:
        require(os.readlink(mount / "Applications") == "/Applications", "Drag target")
        installed = work / "Test Ü" / app.name
        installed.parent.mkdir()
        for i in range(2):
            if i:
                installed.rename(work / "First copy.app")
            command("ditto", mount / app.name, installed)
            test_copy(installed, work, arch, revision, run)
    finally:
        command("hdiutil", "detach", mount)


def main() -> None:
    arch = platform.machine()
    require(arch == os.environ["EXPECTED_ARCH"] and arch in ARCH, "Wrong runner")
    require(command("sysctl", "-in", "sysctl.proc_translated") != "1", "Rosetta")
    revision = os.environ["GITHUB_SHA"]
    require(command("git", "rev-parse", "HEAD") == revision, "Wrong checkout")
    run = os.environ["GITHUB_RUN_ID"] + "." + os.environ["GITHUB_RUN_ATTEMPT"]
    v = version(APP)
    require(platform.python_version() == LOCK["python"], "Unexpected CPython")
    for pin in LOCK["groups"]["macos-runtime"] + LOCK["groups"]["macos-build"]:
        name, expected = pin.split("==")
        require(version(name) == expected, name)
    for name in ("PySide6", "PySide6_Essentials", "PySide6_Addons", "shiboken6"):
        require(version(name) == LOCK["macos"]["bindings"], name)
    output = Path(os.environ["MAC_OUTPUT"]).resolve()
    output.mkdir()
    name = f"{APP}-{v.replace('a', '-alpha.')}-macOS-{ARCH[arch]}.dmg"
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp).resolve()
        app, native, count = freeze(work, arch, revision, run)
        image(work, app, output / name, arch, revision, run)
        minimum = plistlib.loads((app / "Contents/Info.plist").read_bytes())[
            "LSMinimumSystemVersion"
        ]
        require(
            minimum == deployment_floor(native, platform.mac_ver()[0]),
            "Invalid macOS deployment floor",
        )
        checksum = digest(output / name)
        (output / (name + ".sha256")).write_text(f"{checksum}  {name}\n")
        receipt = dict(
            revision=revision,
            version=v,
            run=run,
            arch=arch,
            minimum=minimum,
            native_target=native,
            native_count=count,
            qt=version("PySide6"),
            macos=platform.mac_ver()[0],
            sha256=checksum,
            signing="ad-hoc",
        )
        (output / "verification.json").write_text(json.dumps(receipt, sort_keys=True))
        print(receipt)


if __name__ == "__main__":
    main()
