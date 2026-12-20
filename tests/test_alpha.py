"""Alpha identity, privacy boundary and release entry point contracts."""

import json
import logging
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

from PySide6.QtGui import QAction, QDesktopServices
from pytestqt.qtbot import QtBot
from test_component_properties import show

from loudspeakerstudio import diagnostics as diag
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.ui import support
from loudspeakerstudio.ui.about import AboutDialog


def test_build_identity(tmp_path: Path, qtbot: QtBot) -> None:
    assert diag.VERSION == "0.1.0a1" and diag.DISPLAY_VERSION == "0.1.0 Alpha 1"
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


def test_windows_resources_and_archive_filter(tmp_path: Path) -> None:
    import ast
    import runpy
    import struct
    from zipfile import ZipFile

    import pytest
    from PySide6.QtGui import QImage

    root = Path(__file__).resolve().parents[1]
    build = runpy.run_path(str(root / "tools/windows/windows_bundle.py"))
    name, resource = build["identity"]()
    assert name == "LoudspeakerStudio-0.1.0-alpha.1-Windows-x64"
    assert "filevers=(0, 1, 0, 1)" in resource and diag.DISPLAY_VERSION in resource
    # Check the constructor contract even where PyInstaller cannot run.
    call = ast.parse(resource, mode="eval").body
    assert isinstance(call, ast.Call)
    assert {arg.arg for arg in call.keywords} == {"ffi", "kids"}
    ico = build["icon"](root / "assets/logo.png")
    assert struct.unpack_from("<HHH", ico) == (0, 1, 7)
    for i, size in enumerate((16, 24, 32, 48, 64, 128, 256)):
        length, offset = struct.unpack_from("<II", ico, 6 + i * 16 + 8)
        image = QImage.fromData(ico[offset : offset + length])
        assert image.width() == image.height() == size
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
    subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            """
import sys
from pathlib import Path
sys._MEIPASS=str(Path.cwd())
from loudspeakerstudio.ui.appearance import LOGO
assert LOGO==Path.cwd()/"assets"/"logo.png"
""",
        ],
        cwd=tmp_path,
        check=True,
        timeout=20,
    )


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
