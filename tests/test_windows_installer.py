"""Cross-platform checks of packaging inputs. Native tests run on Windows only."""

import json
import re
import struct
import tomllib
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import pytest
from PySide6.QtGui import QImage
from PySide6.QtSvg import QSvgRenderer
from release.installed_check import import_caption
from release.installer import ICONS, TOOLS, stage
from release.package import APP, INTERNAL, LOCK, ROOT, Target, digest

SCRIPT = (TOOLS / "setup.iss").read_text()
WORKFLOW = (TOOLS.parents[1] / ".github/workflows/windows-alpha.yml").read_text()


@pytest.mark.parametrize(
    ("extension", "kind", "label"),
    [
        ("lss", "Project", "Project"),
        ("lssd", "Driver", "Driver"),
        ("lssl", "Library", "Driver Library"),
    ],
)
def test_file_types(extension: str, kind: str, label: str) -> None:
    name = extension.upper()
    assert (
        f'#define Kind "{kind}"\n#define Label "{label}"\n'
        f'#define Icon "{name}"\n#define Ext "{extension}"' in SCRIPT
    )
    assert f"RemoveDocument('{extension}', '{kind}', '{label}', '{name}')" in SCRIPT
    assert r"Software\Classes\.{#Ext}\OpenWithProgids" in SCRIPT
    assert '"""' + '{#Launcher}"" ""%1"""' in SCRIPT
    assert "UserChoice" not in SCRIPT and "HKLM" not in SCRIPT
    assert "Command <> Exe" in SCRIPT and "Value = Expected" in SCRIPT
    assert "uninsdeletekey;" not in SCRIPT
    folder = ICONS / "files"
    ico = (folder / f"{name}.ico").read_bytes()
    assert struct.unpack_from("<HHH", ico) == (0, 1, 7)
    offset = 6 + 7 * 16
    for i, size in enumerate((16, 24, 32, 48, 64, 128, 256)):
        entry = struct.unpack_from("<BBBBHHII", ico, 6 + i * 16)
        assert entry[:6] == (size % 256, size % 256, 0, 0, 1, 32)
        length, start = entry[6:]
        assert start == offset
        offset += length
        png = ico[start:offset]
        im = QImage.fromData(png)
        assert im.width() == im.height() == size and im.hasAlphaChannel()
        assert im.pixelColor(0, 0).alpha() == 0
        assert im.pixelColor(size // 2, size // 2).alpha() > 230
        if size in (16, 24, 32, 256):
            assert (folder / f"{name}{size}.png").read_bytes() == png
            svg = QSvgRenderer(str(folder / f"{name}{size}.svg"))
            assert svg.isValid() and svg.defaultSize().width() == size
    assert offset == len(ico)


def test_native_import_captions() -> None:
    for title in ("Import Driver", "Import Library"):
        assert import_caption(title, title)
        assert import_caption(f"{title} - LoudspeakerStudio", title)
        assert import_caption(f"{title} – LoudspeakerStudio", title)
        assert not import_caption(f"{title} failed", title)
        assert not import_caption(f"{title}.lss — LoudspeakerStudio", title)
    assert not import_caption("Import Library", "Import Driver")


def test_upgrade_and_uninstall_boundaries() -> None:
    for directive in (
        "AppId=LoudspeakerStudio.Windows.x64",
        "PrivilegesRequired=lowest",
        "ArchitecturesAllowed=x64os",
        "SetupIconFile=app.ico",
        "CloseApplications=no",
        "RestartApplications=no",
        "skipifsilent",
        r"DefaultDirName={localappdata}\Programs\LoudspeakerStudio",
        r"AppMutex=Global\LoudspeakerStudio.Running",
        "ComparePackedVersion(OldVersion, NewVersion) > 0",
        "not DirExists(Folder(Current))",
        "AfterInstall: VerifyPayload",
        "BeforeInstall: RequireVerified",
        "CurStep = ssPostInstall",
        "Retire(Previous, PreviousHash)",
        "Retire(Current, '{#Inventory}')",
        "PlainPath(Parent)",
        "if Remove and Safe then begin",
        "if not DeleteFile(Name) then continue",
        "GetSHA256OfFile(Manifest)",
        "GetSHA256OfFile(Name)",
    ):
        assert directive in SCRIPT
    assert not re.search(
        r"DelTree|\[(Uninstall|Install)Delete\]|\.sqlite3|UserChoice", SCRIPT, re.I
    )
    launcher = (TOOLS / "start.c").read_text()
    for name in ("Running", "Maintenance"):
        assert (
            "LoudspeakerStudio." + name in SCRIPT
            and "LoudspeakerStudio." + name in launcher
        )
    assert "GetCommandLineW()" in launcher
    assert "--internal-setup-check" in SCRIPT and "--internal-setup-check" in launcher
    assert "verify-install.ps1" in WORKFLOW


def test_compiler_provenance() -> None:
    pin = LOCK["inno"]
    assert pin["url"].endswith("/is-7_1_1/innosetup-7.1.1-x64.exe")
    assert re.fullmatch("[a-f0-9]{64}", pin["sha256"])
    assert pin["publisher"] == "Pyrsys B.V."
    for guard in ("Get-AuthenticodeSignature", "$pin.sha256", "$pin.publisher"):
        assert WORKFLOW.index(guard) < WORKFLOW.index("Start-Process")
    assert WORKFLOW.count("windows_bundle.py") == 1
    assert WORKFLOW.index("windows_bundle.py") < WORKFLOW.index(
        "tools.release.installer"
    )


def test_stage_exact_payload(tmp_path: Path) -> None:
    revision = "1" * 40
    project = Path("pyproject.toml").read_bytes()
    version = tomllib.loads(project.decode())["project"]["version"]
    with patch("release.package.git", side_effect=[revision.encode(), project]):
        t = Target(revision, version)
    raw = json.dumps(dict(revision=revision, version=version)).encode()
    (tmp_path / "build.json").write_bytes(raw)
    inputs = {
        ROOT + APP + ".exe": b"outer",
        ROOT + "app/" + APP + ".exe": b"inner",
        INTERNAL + "build.json": raw,
        ROOT + "licenses/example.txt": b"notice",
    }
    binary = tmp_path / t.binary
    with ZipFile(binary, "w") as z:
        for name, data in inputs.items():
            z.writestr(name, data)

    def checksum() -> None:
        (tmp_path / (t.binary + ".sha256")).write_text(
            f"{digest(binary)}  {t.binary}\n"
        )

    checksum()
    work = tmp_path / "Setup Ü"
    work.mkdir()
    manifest = stage(t, tmp_path, work)
    listing = work / "payload.sha256"
    assert digest(listing) == manifest
    assert (work / "app.ico").read_bytes() == (ICONS / "app.ico").read_bytes()
    for name, data in inputs.items():
        assert (work / name).read_bytes() == data
    hashes = {
        line[66:]: line[:64] for line in listing.read_text("utf-8-sig").splitlines()
    }
    assert hashes.keys() == {n.removeprefix(ROOT) for n in inputs} | {
        "FileIcons/LSS.ico",
        "FileIcons/LSSD.ico",
        "FileIcons/LSSL.ico",
    }
    for path, expected in hashes.items():
        assert digest(work / APP / path) == expected
    with ZipFile(binary, "a") as z:
        z.writestr("../escape", b"bad")
    with pytest.raises(ValueError, match="checksum"):
        stage(t, tmp_path, work)
    checksum()
    with pytest.raises(ValueError, match="Unsafe ZIP"):
        stage(t, tmp_path, work)
