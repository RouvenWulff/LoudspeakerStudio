"""Build the independent x64 entry point with the Windows SDK and inspect its PE."""

import re
import subprocess
from importlib import import_module
from pathlib import Path

HERE = Path(__file__).resolve().parent
SYSTEM = {
    "kernel32.dll",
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
1 ICON "logo.ico"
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
            or not {14, 16, 24} <= {e.id for e in pe.DIRECTORY_ENTRY_RESOURCE.entries}
        ):
            raise RuntimeError("Unexpected native launcher dependencies or resources")


def build_launcher(work: Path, target: Path, version: str, names: list[str]) -> None:
    from windows_runtime import VC

    if not {"msvcp140.dll", "vcruntime140.dll"} <= set(names) or not all(
        VC.fullmatch(n) for n in names
    ):
        raise ValueError(names)
    entries = ", ".join(f'L"{n}"' for n in names)
    (work / "required.h").write_text(
        f"static LPCWSTR const required[] = {{{entries}}};\n", encoding="ascii"
    )
    (work / "start.rc").write_text(resources(version), encoding="ascii")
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
