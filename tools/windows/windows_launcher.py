"""Build the independent x64 entry point with the Windows SDK and inspect its PE."""

import os
import re
import struct
import subprocess
from importlib import import_module
from pathlib import Path

HERE = Path(__file__).resolve().parent
SYSTEM = {
    "kernel32.dll",
    "gdi32.dll",
    "user32.dll",
    "version.dll",
    "advapi32.dll",
    "comctl32.dll",
    "shell32.dll",
}


def resources(version: str) -> str:
    fields = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)a(\d+)", version)
    if not fields:
        raise ValueError(version)
    numbers = ",".join(fields.groups())
    display = version.replace("a", " Alpha ")
    return f'''#include <windows.h>
1 ICON "app.ico"
101 BITMAP "startup.bmp"
1 VERSIONINFO
FILEVERSION {numbers}
PRODUCTVERSION {numbers}
FILEFLAGS VS_FF_PRERELEASE
FILEOS VOS_NT_WINDOWS32
FILETYPE VFT_APP
BEGIN
 BLOCK "StringFileInfo"
 BEGIN
  BLOCK "040904B0"
  BEGIN
   VALUE "ProductName", "LoudspeakerStudio"
   VALUE "CompanyName", "RouvenWulff"
   VALUE "FileDescription", "LoudspeakerStudio {display}"
   VALUE "FileVersion", "{display}"
   VALUE "ProductVersion", "{display}"
   VALUE "InternalName", "LoudspeakerStudio"
   VALUE "OriginalFilename", "LoudspeakerStudio.exe"
  END
 END
 BLOCK "VarFileInfo"
 BEGIN
  VALUE "Translation", 1033, 1200
 END
END
'''


def verify_icon_group(
    group: bytes, images: dict[int, bytes], expected: dict[int, bytes]
) -> None:
    """Resolve Windows GRPICONDIRENTRY resource IDs and compare exact PNG bytes."""
    if group[:6] != struct.pack("<HHH", 0, 1, len(expected)):
        raise RuntimeError("Unexpected executable icon group")
    found: dict[int, bytes] = {}
    for i in range(len(expected)):
        width, height, length, resource_id = struct.unpack_from(
            "<BB6xIH", group, 6 + 14 * i
        )
        image = images.get(resource_id)
        if width != height or image is None or len(image) != length:
            raise RuntimeError("Invalid executable icon entry")
        found[width or 256] = image
    if found != expected:
        raise RuntimeError("Executable artwork differs from approved PNGs")


def verify_executable_icon(target: Path, expected: dict[int, bytes]) -> None:
    """Inspect RT_GROUP_ICON and RT_ICON in the actual extracted executable."""
    with import_module("pefile").PE(str(target), fast_load=True) as pe:
        pe.parse_data_directories(directories=[2])
        icons: dict[int, bytes] = {}
        groups: list[bytes] = []
        for kind in pe.DIRECTORY_ENTRY_RESOURCE.entries:
            if kind.id not in (3, 14):
                continue
            for entry in kind.directory.entries:
                for language in entry.directory.entries:
                    info = language.data.struct
                    data = pe.get_data(info.OffsetToData, info.Size)
                    if kind.id == 14:
                        groups.append(data)
                    else:
                        icons[entry.id] = data
        if not groups:
            raise RuntimeError(f"Missing icon group in {target.name}")
        for group in groups:
            verify_icon_group(group, icons, expected)


def inspect_launcher(target: Path) -> None:
    with import_module("pefile").PE(str(target), fast_load=True) as pe:
        pe.parse_data_directories(directories=[1, 2, 13])
        deps = {
            entry.dll.decode("ascii").lower()
            for table in ("DIRECTORY_ENTRY_IMPORT", "DIRECTORY_ENTRY_DELAY_IMPORT")
            for entry in getattr(pe, table, [])
        }
        print("Native launcher direct and delayed imports", sorted(deps))
        if (
            pe.FILE_HEADER.Machine != 0x8664
            or pe.OPTIONAL_HEADER.Subsystem != 2
            or not deps
            or deps - SYSTEM
            or not pe.VS_FIXEDFILEINFO
            or not {2, 14, 16, 24}
            <= {e.id for e in pe.DIRECTORY_ENTRY_RESOURCE.entries}
        ):
            raise RuntimeError("Unexpected native launcher dependencies or resources")


def build_launcher(work: Path, target: Path, version: str, names: list[str]) -> None:
    from PySide6.QtGui import QGuiApplication
    from splash_art import render
    from windows_runtime import VC

    if not {"msvcp140.dll", "vcruntime140.dll"} <= set(names) or not all(
        VC.fullmatch(n) for n in names
    ):
        raise ValueError(names)
    app = QGuiApplication.instance() or QGuiApplication(["launcher-art"])
    if not app or not render(HERE.parents[1] / "assets", version).save(
        str(work / "startup.bmp")
    ):
        raise RuntimeError("Cannot render launcher artwork")
    entries = ", ".join(f'L"{n}"' for n in names)
    (work / "required.h").write_text(
        f"static LPCWSTR const required[] = {{{entries}}};\n", encoding="ascii"
    )
    (work / "start.rc").write_text(resources(version), encoding="ascii")
    if toolchain := os.environ.get("LSS_WINDOWS_LLVM"):
        llvm_launcher(Path(toolchain), work, target)
        inspect_launcher(target)
        return
    subprocess.run(["rc.exe", "/nologo", "start.rc"], cwd=work, check=True)
    subprocess.run(
        [
            "cl.exe",
            "/nologo",
            "/W4",
            "/WX",
            "/O1",
            "/GS-",
            "/Zl",
            "/I.",
            str(HERE / "start.c"),
            "start.res",
            "/link",
            "/NODEFAULTLIB",
            "/ENTRY:start",
            "/MACHINE:X64",
            "/SUBSYSTEM:WINDOWS",
            "/DYNAMICBASE",
            "/NXCOMPAT",
            "/MANIFEST:EMBED",
            "/OUT:" + str(target),
            *(name.replace(".dll", ".lib") for name in sorted(SYSTEM)),
        ],
        cwd=work,
        check=True,
    )
    inspect_launcher(target)


def llvm_launcher(bin_dir: Path, work: Path, target: Path) -> None:
    """Build the same CRT-free entry point on a guest without global MSVC."""
    (work / "app.manifest").write_text(
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0">'
        '<trustInfo xmlns="urn:schemas-microsoft-com:asm.v3"><security>'
        '<requestedPrivileges><requestedExecutionLevel level="asInvoker" '
        'uiAccess="false"/></requestedPrivileges></security></trustInfo>'
        '<dependency><dependentAssembly><assemblyIdentity type="win32" '
        'name="Microsoft.Windows.Common-Controls" version="6.0.0.0" '
        'processorArchitecture="amd64" publicKeyToken="6595b64144ccf1df" '
        'language="*"/></dependentAssembly></dependency></assembly>',
        encoding="ascii",
    )
    with (work / "start.rc").open("a", encoding="ascii") as resource:
        print('1 24 "app.manifest"', file=resource)
    prefix = "x86_64-w64-mingw32-"
    subprocess.run(
        [bin_dir / (prefix + "windres.exe"), "start.rc", "-O", "coff", "-o", "start.o"],
        cwd=work,
        check=True,
    )
    subprocess.run(
        [
            bin_dir / (prefix + "clang.exe"),
            "-Wall",
            "-Wextra",
            "-Werror",
            "-Os",
            "-I.",
            "-ffreestanding",
            "-nostdlib",
            "-mwindows",
            "-Wl,--entry,start,--dynamicbase,--nxcompat",
            HERE / "start.c",
            "start.o",
            *("-l" + name[:-4] for name in sorted(SYSTEM)),
            "-o",
            target,
        ],
        cwd=work,
        check=True,
    )
