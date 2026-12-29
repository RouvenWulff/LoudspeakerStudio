"""Loaded by a .pth in the private Windows test venv, including -I children."""

import os
import sys
import tempfile
from pathlib import Path
from typing import Any


def safe(name: str | Path, root: Path | None = None) -> Path:
    base = root or Path(os.environ["LSS_WINDOWS_ROOT"])
    target = Path(name).resolve()
    if not target.is_relative_to(base) or target == base:
        raise PermissionError("Test destination outside the private root")
    if target.is_file() and target.stat().st_nlink != 1:
        raise PermissionError("Aliased test file")
    return target


def audit(event: str, args: tuple[Any, ...], root: Path | None = None) -> None:
    if event == "sqlite3.connect" and args[0] != ":memory:":
        uri = os.fsdecode(args[0])
        if uri.startswith("file:"):
            address, _, options = uri.partition("?")
            if options not in ("mode=rwc", "mode=rw", "mode=ro"):
                raise PermissionError("Unrecognised SQLite mode")
            safe(Path.from_uri(address), root)
        else:
            safe(uri, root)
    if (
        event == "open"
        and isinstance(args[0], (str, bytes))
        and args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC)
    ):
        name = os.fsdecode(args[0])
        # Windows logging.FileHandler makes the NUL device path absolute.
        if Path(name) not in {Path(os.devnull), Path(os.path.abspath(os.devnull))}:
            safe(name, root)


def activate() -> None:
    """Check active source and all writable defaults before starting Qt."""
    from importlib.util import find_spec

    base = Path(os.environ["LSS_WINDOWS_ROOT"])
    expected = base / "s/src/loudspeakerstudio/__init__.py"
    spec = find_spec("loudspeakerstudio")
    if not spec or not spec.origin or Path(spec.origin).resolve() != expected:
        raise RuntimeError("Incorrect editable checkout")
    for key in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP"):
        safe(os.environ[key])
    sys.addaudithook(lambda event, args: audit(event, args, base))
    from importlib.machinery import PathFinder

    # Simulation-only child processes must remain free of Qt.
    class Guard:
        def find_spec(self, name: str, path: Any, target: Any = None) -> Any:
            if name != "PySide6.QtCore":
                return None
            spec: Any = PathFinder.find_spec(name, path)
            load = spec.loader.exec_module

            def setup(module: Any) -> None:
                load(module)
                configure(module)

            spec.loader.exec_module = setup
            return spec

    sys.meta_path.insert(0, Guard())


def configure(QtCore: Any) -> None:
    root = safe(tempfile.mkdtemp())
    paths: Any = QtCore.QStandardPaths
    paths.setTestModeEnabled(True)
    safe(QtCore.QDir.tempPath())
    paths.writableLocation = staticmethod(lambda location: str(root / location.name))
    QtCore.QCoreApplication.setOrganizationName("LSS-Temporary")
    QtCore.QCoreApplication.setApplicationName("LSS-Temporary")
    settings: Any = QtCore.QSettings
    init = settings.__init__

    def isolated(self: Any, *args: Any, **kwargs: Any) -> None:
        if not args or args == ("LoudspeakerStudio", "LoudspeakerStudio"):
            args = (str(root / "test.ini"), settings.Format.IniFormat)
        if kwargs or len(args) != 2 or args[1] != settings.Format.IniFormat:
            raise PermissionError("Native registry settings disabled")
        target = safe(args[0])
        init(self, str(target), settings.Format.IniFormat)
        self.setFallbacksEnabled(False)
        if (
            Path(self.fileName()).resolve() != target
            or self.format() != settings.Format.IniFormat
        ):
            raise RuntimeError("Wrong Qt settings destination")

    settings.__init__ = isolated


def probe() -> None:
    from PySide6.QtCore import QSettings, QStandardPaths

    settings = QSettings()
    safe(settings.fileName())
    if not QStandardPaths.isTestModeEnabled() or settings.fallbacksEnabled():
        raise PermissionError("Unprotected test process")
