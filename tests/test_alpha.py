"""Alpha identity, privacy boundary and release entry point contracts."""

import json
import logging
import os
import shutil
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

from PySide6.QtGui import QAction, QDesktopServices
from pytestqt.qtbot import QtBot
from test_component_properties import show

from loudspeakerstudio import diagnostics as diag
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.ui import support
from loudspeakerstudio.ui.about import AboutDialog
from loudspeakerstudio.ui.appearance import APP_ICONS, LOGO
from loudspeakerstudio.ui.driver_images import ICONS


def test_build_identity(tmp_path: Path, qtbot: QtBot) -> None:
    assert diag.VERSION == "0.1.0a12" and diag.DISPLAY_VERSION == "0.1.0 Alpha 12"
    assert diag.build_id() == "Development"
    w = show(qtbot, ProjectSession())
    with patch.object(sys, "_MEIPASS", str(tmp_path), create=True):
        assert diag.build_id() == "Unknown package"
        data = {"version": diag.VERSION, "revision": "a" * 40, "run": "1337.1"}
        metadata = tmp_path / "build.json"
        metadata.write_text(json.dumps(data))
        about = AboutDialog(w, w.logo, w._theme)
        assert diag.DISPLAY_VERSION in about.version.text()
        assert "Windows x64 #1337.1 · aaaaaaaaaaaa" in about.technical.text()
        assert "PySide6" in about.technical.text()
        with (
            patch.object(support, "directory", return_value=tmp_path),
            patch.object(QDesktopServices, "openUrl", return_value=True) as open_url,
        ):
            action = next(
                a
                for a in w.findChildren(QAction)
                if a.text() == "Open Diagnostics Folder"
            )
            action.trigger()
            assert Path(open_url.call_args.args[0].toLocalFile()) == tmp_path
        metadata.write_text('{"run": "secret"}')
        assert diag.build_id() == "Unknown package"


def test_privacy_rotation_and_write_failure(tmp_path: Path) -> None:
    target = tmp_path / diag.LOG_NAME
    log = diag.ErrorLog(target)
    log.maxBytes = 750
    logger = logging.Logger("isolated")
    logger.addHandler(log)
    logger.warning("no disk activity")
    assert not target.exists()
    for _ in range(12):
        try:
            ProjectSession().save()
        except ValueError:
            logger.exception("secret %s", tmp_path)
    log.close()
    assert not log.failed and len(list(tmp_path.iterdir())) == 3
    for path in tmp_path.iterdir():
        data = path.read_text(encoding="utf-8")
        assert "secret" not in data and str(tmp_path) not in data
        assert "Choose a project" not in data
        assert "ValueError" in data and "session.save:" in data and diag.VERSION in data
    blocked = diag.ErrorLog(target / "invalid")
    logger.handlers = [blocked]
    logger.error("private")
    assert blocked.failed
    blocked.close()


def test_source_smoke(tmp_path: Path) -> None:
    entry = Path(__file__).resolve().parents[1] / "tools/windows/launcher.py"
    subprocess.run(
        [sys.executable, str(entry), "--internal-smoke-test"],
        env={**os.environ, "QT_QPA_PLATFORM": "offscreen"},
        cwd=tmp_path,
        check=True,
        timeout=75,
    )
    data = json.loads((tmp_path / "smoke.json").read_text())
    assert data == {
        "version": diag.VERSION,
        "build": "Development",
        "platform": "offscreen",
        "frozen": False,
    }


def test_smoke_failure_without_console(tmp_path: Path) -> None:
    import runpy
    from types import ModuleType

    import pytest

    entry = Path(__file__).resolve().parents[1] / "tools/windows/launcher.py"
    launch = runpy.run_path(str(entry))["smoke_test"]
    with (
        pytest.MonkeyPatch.context() as environment,
        patch.dict(sys.modules, {"smoke": ModuleType("smoke")}),
    ):
        environment.chdir(tmp_path)
        assert launch() == 1
    assert "ImportError" in (tmp_path / "smoke-trace.txt").read_text(encoding="utf-8")
    assert not (tmp_path / "smoke.json").exists()


def test_uncaught_error_without_console(tmp_path: Path) -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            """
from loudspeakerstudio.diagnostics import install
from loudspeakerstudio.application.session import ProjectSession
from pathlib import Path
install(Path.cwd())
ProjectSession().save()
""",
        ],
        cwd=tmp_path,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=20,
    )
    assert result.returncode != 0
    data = (tmp_path / diag.LOG_NAME).read_text(encoding="utf-8")
    assert "session.save:" in data and "ValueError" in data


def test_approved_artwork() -> None:
    from PySide6.QtGui import QImage
    from PySide6.QtSvg import QSvgRenderer

    root = Path(__file__).resolve().parents[1] / "assets"
    sizes = (16, 24, 32, 48, 64, 128, 256, 1024)
    assert LOGO == root / "logo.png"
    assert sha256(LOGO.read_bytes()).hexdigest() == (
        "c36be74aba02267e9cb95a1131bfea3b4111d154ccc8982d4e2e1e1309c48aaf"
    )
    icons = root / "icons"
    assert APP_ICONS == {n: icons / f"app-{n}.png" for n in sizes}
    for name in ("app.svg", "app-mini.svg"):
        assert QSvgRenderer(str(icons / name)).isValid()
    # Protect the separately drawn miniature against accidental downsampling.
    assert sha256(APP_ICONS[16].read_bytes()).hexdigest() == (
        "0efa7243df03cb576b094d8298bc0609f7086557c69a09c2c20be1c3fd9b60b4"
    )
    for n, path in APP_ICONS.items():
        image = QImage(str(path))
        assert not image.isNull() and image.width() == image.height() == n
        assert image.hasAlphaChannel() and image.pixelColor(0, 0).alpha() == 0
        assert image.pixelColor(n // 2, n // 2).alpha() == 255


def test_windows_resources_and_archive_filter(tmp_path: Path) -> None:
    import ast
    import hashlib
    import runpy
    from zipfile import ZipFile

    import pytest

    root = Path(__file__).resolve().parents[1]
    build = runpy.run_path(str(root / "tools/windows/windows_bundle.py"))
    # Exact member hash of the independently verified Windows Alpha 12 ZIP.
    license_text = (root / "tools/windows/LGPL-3.0.txt").read_bytes()
    lf = license_text.replace(b"\r\n", b"\n")
    for checkout in (lf, lf.replace(b"\n", b"\r\n")):
        packaged = build["windows_lgpl"](checkout)
        assert hashlib.sha256(packaged).hexdigest() == (
            "ea7d049c7705dc13afc202dd18e1827f3484f8212fd3fa7b82fc4a0c363432c9"
        )
        assert packaged.replace(b"\r\n", b"\n") == lf
    name, resource = build["identity"]()
    assert name == "LoudspeakerStudio-0.1.0-alpha.12-Windows-x64"
    assert "filevers=(0, 1, 0, 12)" in resource and diag.DISPLAY_VERSION in resource
    launcher = runpy.run_path(str(root / "tools/windows/windows_launcher.py"))
    native = launcher["resources"](diag.VERSION)
    assert "FILEVERSION 0,1,0,12" in native and "PRODUCTVERSION 0,1,0,12" in native
    assert diag.DISPLAY_VERSION in native
    # Check the constructor contract even where PyInstaller cannot run.
    call = ast.parse(resource, mode="eval").body
    assert isinstance(call, ast.Call)
    assert {arg.arg for arg in call.keywords} == {"ffi", "kids"}
    folder = tmp_path / "LoudspeakerStudio"
    folder.mkdir()
    (folder / "README-DE.md").write_text("Alpha")
    target = tmp_path / "test.zip"
    build["archive"](folder, target)
    with ZipFile(target) as z:
        assert z.namelist() == ["LoudspeakerStudio/README-DE.md"]
    (folder / "private.LSS").touch()
    with pytest.raises(ValueError, match="Unintended file"):
        build["archive"](folder, tmp_path / "rejected.zip")


def test_windows_icon_resources(tmp_path: Path) -> None:
    import runpy
    import struct

    import pytest
    from PySide6.QtGui import QImage

    root = Path(__file__).resolve().parents[1]
    build = runpy.run_path(str(root / "tools/windows/windows_bundle.py"))
    launcher = runpy.run_path(str(root / "tools/windows/windows_launcher.py"))
    args = build["artwork_arguments"](tmp_path)
    assert args[:2] == ["--icon", str(tmp_path / "app.ico")]
    assert '1 ICON "app.ico"' in launcher["resources"](diag.VERSION)
    assert args[2::2] == ["--add-data"] * 18
    assert set(args[3::2]) == {
        f"{LOGO}:assets",
        *(f"{p}:assets/icons" for p in APP_ICONS.values()),
        *(f"{p}:assets/icons/drivers" for p in ICONS.values()),
    }
    ico = (tmp_path / "app.ico").read_bytes()
    assert ico == (root / "assets/icons/app.ico").read_bytes()
    group = bytearray(ico[:6])
    images: dict[int, bytes] = {}
    expected: dict[int, bytes] = {}
    assert struct.unpack_from("<HHH", ico) == (0, 1, 7)
    for i, size in enumerate((16, 24, 32, 48, 64, 128, 256)):
        entry = 6 + i * 16
        length, offset = struct.unpack_from("<II", ico, entry + 8)
        assert ico[entry : entry + 2] == bytes([size % 256] * 2)
        png = ico[offset : offset + length]
        assert png == APP_ICONS[size].read_bytes()
        image = QImage.fromData(png)
        assert image.width() == image.height() == size
        # A PE group points to resource IDs instead of ICO byte offsets.
        resource_id = 20 - i
        group.extend(ico[entry : entry + 12] + struct.pack("<H", resource_id))
        images[resource_id] = png
        expected[size] = png
    launcher["verify_icon_group"](bytes(group), images, expected)
    with pytest.raises(RuntimeError, match="artwork"):
        launcher["verify_icon_group"](
            bytes(group), images, expected | {16: expected[32]}
        )


def test_frozen_installation_records(tmp_path: Path) -> None:
    import runpy
    from importlib.metadata import distribution, version

    import pytest

    root = Path(__file__).resolve().parents[1]
    build = runpy.run_path(str(root / "tools/windows/windows_bundle.py"))
    folder = tmp_path / "LoudspeakerStudio"
    internal = folder / "_internal"
    dist = distribution(build["APP"])
    metadata = next(
        f for f in dist.files or [] if str(f).endswith(".dist-info/METADATA")
    )
    target = internal / metadata
    target.parent.mkdir(parents=True)
    records = [target.parent / name for name in ("direct_url.json", "RECORD")]
    for record in records:
        record.write_text("build-only", encoding="utf-8")
    with pytest.raises(ValueError, match="direct_url.json"):
        build["archive"](folder, tmp_path / "unsafe.zip")
    stub = internal / "pyqtgraph" / "Qt" / "QtCore" / "__init__.pyi"
    stub.parent.mkdir(parents=True)
    stub.touch()
    package = internal / f"numpy-{version('numpy')}.dist-info"
    package.mkdir()
    installer = package / "RECORD"
    installer.touch()
    notice = package / "LICENSE.txt"
    notice.touch()
    build["runtime_metadata"](internal)
    assert not stub.exists() and not installer.exists() and notice.exists()
    assert not any(record.exists() for record in records)
    assert target.read_bytes() == Path(str(dist.locate_file(metadata))).read_bytes()
    build["archive"](folder, tmp_path / "safe.zip")


def test_frozen_logo_resolution(tmp_path: Path) -> None:
    runtime = tmp_path / "Alpha Ü"
    assets = runtime / "app" / "_internal" / "assets"
    (assets / "icons").mkdir(parents=True)
    shutil.copyfile(LOGO, assets / LOGO.name)
    for path in APP_ICONS.values():
        shutil.copyfile(path, assets / "icons" / path.name)
    subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            """
import sys
from pathlib import Path
root = Path(sys.argv[1])
sys._MEIPASS = str(root)
from loudspeakerstudio.__main__ import application
from loudspeakerstudio.ui.appearance import APP_ICONS, LOGO, application_icon
assert LOGO == root / "assets" / "logo.png"
app = application()
assert app.windowIcon().cacheKey() == application_icon().cacheKey()
for n, path in APP_ICONS.items():
    assert path == root / "assets" / "icons" / f"app-{n}.png"
    assert not app.windowIcon().pixmap(n).isNull()
""",
            str(assets.parent),
        ],
        cwd=tmp_path,
        check=True,
        timeout=20,
    )


def test_windows_package_artwork(tmp_path: Path) -> None:
    import runpy

    import pytest

    tools = Path(__file__).resolve().parents[1] / "tools/windows"
    build = runpy.run_path(str(tools / "windows_bundle.py"))
    root = tmp_path / "app" / "_internal"
    for src in (LOGO, *APP_ICONS.values(), *ICONS.values()):
        dst = root / src.relative_to(tools.parents[1])
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
    with (
        patch.object(sys, "path", [str(tools), *sys.path]),
        patch("windows_launcher.verify_executable_icon") as verify,
    ):
        build["verify_artwork"](tmp_path)
        assert [call.args[0] for call in verify.call_args_list] == [
            tmp_path / "LoudspeakerStudio.exe",
            tmp_path / "app/LoudspeakerStudio.exe",
        ]
        for call in verify.call_args_list:
            assert call.args[1] == {
                n: path.read_bytes() for n, path in APP_ICONS.items() if n <= 256
            }
        shutil.copyfile(LOGO, root / "assets/icons/app-16.png")
        with pytest.raises(RuntimeError, match="app-16.png"):
            build["verify_artwork"](tmp_path)


def test_windows_desktop_runtime(tmp_path: Path) -> None:
    import runpy

    import pytest

    root = Path(__file__).resolve().parents[1]
    runtime = runpy.run_path(str(root / "tools/windows/windows_runtime.py"))
    excluded = runtime["excluded"]
    for path in (
        "PySide6/Qt6VirtualKeyboard.dll",
        "PySide6/plugins/platforminputcontexts/qtvirtualkeyboardplugin.dll",
        "PySide6/Qt6Quick.dll",
        "PySide6/Qt6Qml.dll",
        "PySide6/translations/qt_help_de.qm",
        "PySide6/opengl32sw.dll",
        "PySide6/plugins/tls/qopensslbackend.dll",
        "libssl-3-x64.dll",
        "ucrtbase.dll",
        "api-ms-win-crt-math-l1-1-0.dll",
        "VCRUNTIME140_1.dll",
        "shiboken6/MSVCP140.dll",
        "PySide6/concrt140.dll",
        "PySide6/msvcp140_codecvt_ids.dll",
        "MSVCP140_ATOMIC_WAIT.dll",
        "numpy.libs/" + runtime["PRIVATE_CRT"].decode(),
        "pyqtgraph/colors/maps/PAL-relaxed.hex",
    ):
        assert excluded(path), path
    for path in (
        "PySide6/plugins/platforms/qwindows.dll",
        "PySide6/plugins/platforminputcontexts/other.dll",
        "PySide6/plugins/tls/qschannelbackend.dll",
        "PySide6/Qt6Pdf.dll",
        "PySide6/Qt6OpenGL.dll",
        "PySide6/translations/qtbase_de.qm",
        "libcrypto-3.dll",
        "libssl-3.dll",
        "pyqtgraph/colors/maps/turbo.csv",
    ):
        assert not excluded(path), path
    binary = tmp_path / "unknown.pyd"
    binary.write_bytes(b"unexpected")
    with pytest.raises(ValueError, match="Unreviewed"):
        runtime["use_system_crt"](
            binary, next(iter(runtime["NUMPY_EXTENSIONS"].values()))
        )
    assert binary.read_bytes() == b"unexpected"
