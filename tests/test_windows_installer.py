"""Cross-platform checks of packaging inputs. Native tests run on Windows only."""

import json
import re
import struct
import tomllib
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np
import pytest
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QImage
from PySide6.QtSvg import QSvgRenderer
from release.installed_check import import_caption
from release.installer import ICONS, TOOLS, stage
from release.installer_art import render_banner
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
        "function PrepareToInstall(var NeedsRestart: Boolean): String;",
        "if not Verified then Abort;",
        "if not Verified then DiscardStage;",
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
    for script in (
        "setup.iss",
        "wizard.iss",
        "redist.iss",
        "runtime-flow.iss",
        "prerequisites.iss",
    ):
        assert (work / script).read_bytes() == (TOOLS / script).read_bytes()
    assert QImage(str(work / "banner.bmp")).size() == QSize(2160, 416)
    wizard = (work / "wizard.iss").read_text()
    assert t.display not in wizard
    assert f"TextOut(88, 253, '{t.display}')" in wizard.replace("{#Display}", t.display)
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


def test_wizard_controls_and_silent_policy() -> None:
    """Static contracts only. Desktop focus and task execution need Windows."""
    assert "WizardStyle=modern dynamic" in SCRIPT
    for kind in ("WizardImageFile", "WizardSmallImageFile"):
        for suffix in ("", "DynamicDark"):
            assert f"\n{kind}{suffix}=\n" in SCRIPT
    assert '#include "wizard.iss"' in SCRIPT
    assert 'Source: "banner.bmp"; Flags: dontcopy' in SCRIPT
    assert "DisableDirPage=yes" in SCRIPT and "UsePreviousAppDir=no" in SCRIPT
    assert (
        r"CompareText(ExpandConstant('{app}'), ExpandConstant('{localappdata}" in SCRIPT
    )
    assert "Flags: postinstall nowait skipifsilent; Check: LaunchAfterInstall" in SCRIPT
    wizard = (TOOLS / "wizard.iss").read_text()
    # This file is included inside [Code], where comments must use Pascal syntax.
    assert not re.search(r"^[ \t]*;", wizard, re.MULTILINE)
    upgrade = wizard.split("function IsUpgrade: Boolean;", 1)[1].split("end;", 1)[0]
    assert (
        upgrade.index("Result := False;")
        < upgrade.index("Old := GetPreviousData('NumericVersion', '');")
        < upgrade.index("if Old = '' then exit;")
        < upgrade.index("StrToVersion(Old, OldVersion)")
        < upgrade.index("ComparePackedVersion(OldVersion, NewVersion) < 0")
    )
    for part in (
        "Result := PageID = wpSelectTasks;",
        "Destination.Text := WizardDirValue;",
        "Destination.ReadOnly := True;",
        "Destination.TabStop := True;",
        "Prompt.FocusControl := Destination;",
        "DesktopCheck.Checked := WizardIsTaskSelected('desktopicon');",
        "if (CurPageID = wpReady) and not WizardSilent then begin",
        "WizardSelectTasks('desktopicon')",
        "WizardSelectTasks('!desktopicon')",
        "Verified and Activated and not WizardSilent and LaunchCheck.Checked;",
    ):
        assert part in wizard
    assert "DirEdit.Text :=" not in wizard
    assert "NextButton.OnClick" not in wizard
    assert "CancelButton.OnClick" not in wizard


def test_installer_banner(tmp_path: Path) -> None:
    source = ICONS.parent / "installer/banner.svg"
    art = QSvgRenderer(str(source))
    assert art.isValid() and art.defaultSize() == QSize(1080, 208)
    assert "<text" not in source.read_text()
    output = tmp_path / "banner.bmp"
    render_banner(ICONS.parent, output)
    banner = QImage(str(output))
    assert banner.size() == QSize(2160, 416)
    # Approximate wizard widths for the four acceptance scales. Inno scales
    # dialog units from the system font, so the exact pixels vary by machine.
    for width in (715, 954, 1191, 1526):
        scaled = banner.scaledToWidth(width, Qt.TransformationMode.SmoothTransformation)
        image = scaled.convertToFormat(QImage.Format.Format_RGBA8888)
        pixels = np.frombuffer(image.constBits(), dtype=np.uint8)
        rgb = pixels.reshape(scaled.height(), width, 4)[:, :, :3]
        assert np.all(rgb[-1, :, 0] > 230) and np.all(rgb[-1, :, 1] < 40)
        # Both halves of the original wordmark, the woofer and clear space
        # for the subtitle and runtime version below the wordmark.
        h = scaled.height()
        words = rgb[h // 5 : h * 2 // 5]
        assert np.count_nonzero(words[:, : width // 4, 1] > 215) > width
        assert (
            np.count_nonzero(words[:, width // 4 : width * 43 // 100, 0] > 215)
            > width // 2
        )
        assert np.count_nonzero(rgb[: -h // 20, width * 2 // 3 :, 1] > 145) > width
        assert rgb[h // 2 : h * 4 // 5, : width // 4].max() < 65


def test_prerequisite_before_payload_and_activation() -> None:
    attempt = SCRIPT.split("function PrepareAttempt", 1)[1].split(
        "procedure ReleaseMaintenance", 1
    )[0]
    assert (
        attempt.index("SelectSlot")
        < attempt.index("EnsureRuntime")
        < attempt.index("if not StagePayload then exit")
        < attempt.index("--internal-setup-check")
        < attempt.index("Status <> 0")
        < attempt.index("Verified := True")
    )
    assert "RaiseException" not in SCRIPT
    assert "AfterInstall:" not in SCRIPT and "BeforeInstall:" not in SCRIPT
    assert "if WizardSilent or not CanRetry then exit" in SCRIPT
    assert "if not Verified then Abort" in SCRIPT
    assert "if Staging and not Activated then Retire(Current" in SCRIPT
    assert "Verified and (Previous <> '')" in SCRIPT
    assert "npbstMarquee" in SCRIPT and "Activity.Animate" in SCRIPT
    native = (TOOLS / "start.c").read_text()
    assert "BOOL unattended = probe || preflight" in native
    assert native.index("if (preflight) ExitProcess") < native.index("if (!unattended)")
    assert "if (code && !unattended)" in native
    assert "Assert-FailedStartup" in (TOOLS / "verify-install.ps1").read_text()


def test_signed_redist_boundary() -> None:
    pin = (TOOLS / "redist.iss").read_text()
    (digest_hex,) = re.findall(r'RedistHash "([a-f0-9]{64})"', pin)
    assert "https://download.visualstudio.microsoft.com/download/pr/" in pin
    assert "/" + digest_hex.upper() + "/VC_redist.x64.exe" in pin
    prerequisite = (TOOLS / "prerequisites.iss").read_text()
    assert "ShellExec" not in prerequisite
    assert " /passive /norestart" in prerequisite
    assert (
        prerequisite.index("Locked := TFileStream.Create")
        < prerequisite.index("if TrustedRuntime(Name)")
        < prerequisite.index("Result := RunRuntime")
        < prerequisite.index("Locked.Free")
    )
    verifier = (TOOLS / "redist_check.c").read_text()
    for part in (
        "WinVerifyTrust",
        "result == ERROR_SUCCESS",
        "WTHelperGetProvSignerFromChain",
        "Microsoft Corporation",
        "VC_redist.x64.exe",
        "Redistributable (x64) - 14.52.37025",
    ):
        assert part in verifier
    assert "14.52.37025.0" in prerequisite
    flow = (TOOLS / "runtime-flow.iss").read_text()
    assert (
        flow.index("Reason := ProbeRuntime")
        < flow.index("if Silent then exit")
        < flow.index("if not AcceptRuntime")
        < flow.index("if not FetchRuntime")
        < flow.index("Status := InstallComponent")
        < flow.index("if ProbeRuntime = 0")
    )
    assert "RestartPending := True" in flow and "1641, 3010" in flow
    assert "test-runtime-flow.iss" in WORKFLOW
