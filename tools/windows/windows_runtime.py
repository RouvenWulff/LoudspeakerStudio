"""Limit the temporary Windows bundle to desktop components and audit native imports."""

import hashlib
import re
import struct
from importlib import import_module
from pathlib import Path

# Only these unsigned extensions in the pinned NumPy win_amd64 wheel use
# delvewheel's private name for the Microsoft C++ standard library.
NUMPY_EXTENSIONS = {
    "numpy/_core/_multiarray_umath.cp313-win_amd64.pyd": (
        "805826b69bb6ed2cf56487c71da572e79767eec7ea97703bc2f00e376bfdd532"
    ),
    "numpy/fft/_pocketfft_umath.cp313-win_amd64.pyd": (
        "eb8401b7f314533b756c2603f6aad74e7378e4fcfa5c63b44e9b0b57687e4c61"
    ),
}
PRIVATE_CRT = b"msvcp140-a4c2229bdc2a2a630acdc095b4d86008.dll"
VC = re.compile(
    r"(?:msvcp|vcruntime|concrt)140(?:_\d{1,3}|_codecvt_ids|_atomic_wait)?\.dll"
)

# PyInstaller collects whole Qt plugin categories. Only the virtual keyboard
# pulls in Quick and QML. Native Windows text input is part of qwindows.
OPTIONAL_QT = {
    "qt6virtualkeyboard.dll",
    "qt6quick.dll",
    "qt6qml.dll",
    "qt6qmlmeta.dll",
    "qt6qmlmodels.dll",
    "qt6qmlworkerscript.dll",
    "plugins/platforminputcontexts/qtvirtualkeyboardplugin.dll",
    # Raster widgets and QPainter, no software OpenGL context or Qt Help.
    "opengl32sw.dll",
    # Windows provides Schannel. Keep CPython's own OpenSSL pair.
    "plugins/tls/qopensslbackend.dll",
}


def excluded(relative: str) -> bool:
    """Match reviewed paths inside _internal, never delete from installed wheels."""
    path = relative.lower()
    name = path.rsplit("/", 1)[-1]
    if VC.fullmatch(name) or name == PRIVATE_CRT.decode():
        return True
    if "/" not in path:
        return path in {"ucrtbase.dll", "libcrypto-3-x64.dll", "libssl-3-x64.dll"} or (
            path.startswith("api-ms-win-") and path.endswith(".dll")
        )
    if path.startswith("pyside6/"):
        qt = path.removeprefix("pyside6/")
        return qt in OPTIONAL_QT or qt.startswith(
            (
                "translations/qt_help_",
                "translations/qtvirtualkeyboard_",
                "plugins/virtualkeyboard/",
            )
        )
    # The only palette loaded by name is Turbo. Preserve the upstream notices.
    return (
        path.startswith("pyqtgraph/colors/maps/")
        and name.endswith((".hex", ".csv"))
        and name != "turbo.csv"
    )


def use_system_crt(file: Path, expected: str) -> None:
    """Restore the standard DLL import and PE checksum without changing any code."""
    data = file.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"Unreviewed NumPy binary {file.name}")
    pefile = import_module("pefile")
    with pefile.PE(data=data, fast_load=True) as pe:
        pe.parse_data_directories(directories=[1])
        if (
            pe.OPTIONAL_HEADER.DATA_DIRECTORY[4].Size
            or pe.FILE_HEADER.Machine != 0x8664
        ):
            raise ValueError("Expected an unsigned x64 NumPy extension")
        (entry,) = [e for e in pe.DIRECTORY_ENTRY_IMPORT if e.dll == PRIVATE_CRT]
        offset = pe.get_offset_from_rva(entry.struct.Name)
        checksum = pe.OPTIONAL_HEADER.get_field_absolute_offset("CheckSum")
    if data[offset : offset + len(PRIVATE_CRT)] != PRIVATE_CRT:
        raise ValueError("Unexpected DLL import")
    output = bytearray(data)
    output[offset : offset + len(PRIVATE_CRT)] = b"msvcp140.dll".ljust(
        len(PRIVATE_CRT), b"\0"
    )
    with pefile.PE(data=bytes(output), fast_load=True) as updated:
        struct.pack_into("<I", output, checksum, updated.generate_checksum())
    file.write_bytes(output)


def prepare(internal: Path, system: Path) -> list[str]:
    """Check all normal and delayed native dependencies after filtering."""
    pefile = import_module("pefile")
    policy = Path(__file__).with_name("runtime_policy.h").read_text()
    floor_text = re.findall(r'#define MINIMUM_TEXT L"([\d.]+)"', policy)
    (minimum,) = floor_text
    floor = tuple(map(int, minimum.split(".")))
    baseline: dict[str, set[bytes | int]] = {}

    for path, digest in NUMPY_EXTENSIONS.items():
        use_system_crt(internal / path, digest)
    for file in sorted(internal.rglob("*")):
        relative = file.relative_to(internal).as_posix()
        if file.is_file() and excluded(relative):
            if file.suffix.lower() == ".dll":
                if (
                    VC.fullmatch(file.name.lower())
                    or file.name.lower() == PRIVATE_CRT.decode()
                ):
                    with pefile.PE(str(file), fast_load=True) as pe:
                        pe.parse_data_directories(directories=[0, 2])
                        info = pe.VS_FIXEDFILEINFO[0]
                        release = (
                            info.FileVersionMS >> 16,
                            info.FileVersionMS & 65535,
                            info.FileVersionLS >> 16,
                        )
                        print("Input VC", relative, release)
                        # The pinned Qt wheel supplies a complete reference set.
                        # Read exports before removing the bundled runtime DLLs.
                        if relative.lower().startswith("pyside6/") and release == floor:
                            symbols = pe.DIRECTORY_ENTRY_EXPORT.symbols
                            baseline[file.name.lower()] = {
                                s.name for s in symbols if s.name
                            } | {s.ordinal for s in symbols}
                        if release > (14, 51, 36247):
                            raise RuntimeError("Review runtime floor for newer inputs")
                print(
                    "Excluded", relative, hashlib.sha256(file.read_bytes()).hexdigest()
                )
            file.unlink()

    binaries = [
        f
        for f in internal.parent.rglob("*")
        if f.suffix.lower() in {".dll", ".pyd", ".exe"}
    ]
    packaged = {f.name.lower() for f in binaries}
    runtime: dict[str, set[bytes | int]] = {}
    for binary in binaries:
        with pefile.PE(str(binary), fast_load=True) as pe:
            pe.parse_data_directories(directories=[1, 13])
            for table in ("DIRECTORY_ENTRY_IMPORT", "DIRECTORY_ENTRY_DELAY_IMPORT"):
                for entry in getattr(pe, table, []):
                    name = entry.dll.decode("ascii").lower()
                    if name in packaged or name.startswith(("api-ms-", "ext-ms-")):
                        continue
                    if not (system / name).is_file():
                        raise RuntimeError(
                            f"Unresolved dependency {binary.name} -> {name}"
                        )
                    if VC.fullmatch(name):
                        linker = (
                            pe.OPTIONAL_HEADER.MajorLinkerVersion,
                            pe.OPTIONAL_HEADER.MinorLinkerVersion,
                        )
                        if linker > floor[:2]:
                            raise RuntimeError(f"Review VC toolset {binary} {linker}")
                        runtime.setdefault(name, set()).update(
                            i.name or i.ordinal for i in entry.imports
                        )
    for name, imports in sorted(runtime.items()):
        if name not in baseline or imports - baseline[name]:
            raise RuntimeError(f"Missing exports in {minimum} reference {name}")
        print("Verified VC floor", minimum, name, len(imports), "imports")
        with pefile.PE(str(system / name), fast_load=True) as pe:
            pe.parse_data_directories(directories=[0, 2])
            symbols = pe.DIRECTORY_ENTRY_EXPORT.symbols
            exports = {s.name for s in symbols} | {s.ordinal for s in symbols}
            if imports - exports:
                raise RuntimeError(f"Incomplete system runtime {name}")
            info = pe.VS_FIXEDFILEINFO[0]
            print(
                "System VC",
                name,
                info.FileVersionMS >> 16,
                info.FileVersionMS & 65535,
                info.FileVersionLS >> 16,
                len(imports),
                "imports verified",
            )
    return sorted(runtime)
