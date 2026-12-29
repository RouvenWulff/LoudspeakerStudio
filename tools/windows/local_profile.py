"""Inject disposable storage only into the explicit local packaging probes."""

from pathlib import Path
from typing import Any


def isolate(root: Path) -> None:
    from PySide6.QtCore import QSettings, QStandardPaths

    from loudspeakerstudio.ui import (
        inspection,
        library,
        project_actions,
        recovery,
        support,
    )

    def settings(*args: object) -> QSettings:
        path = root / "probe.ini"
        if path.resolve() != path or (path.exists() and path.stat().st_nlink != 1):
            raise PermissionError("Unsafe local profile")
        result = QSettings(str(path), QSettings.Format.IniFormat)
        result.setFallbacksEnabled(False)
        if Path(result.fileName()).resolve() != path:
            raise PermissionError("Invalid probe destination")
        return result

    paths: Any = QStandardPaths
    paths.setTestModeEnabled(True)
    paths.writableLocation = staticmethod(lambda location: str(root / location.name))
    for module in (project_actions, inspection):
        vars(module)["QSettings"] = settings
    for target in (support.directory(), library.database_path(), recovery.directory()):
        if not target.resolve().is_relative_to(root):
            raise PermissionError("Unprotected local profile")
    settings()
