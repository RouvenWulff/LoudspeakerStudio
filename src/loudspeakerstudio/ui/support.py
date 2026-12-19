"""User-controlled access to local diagnostic information."""

from pathlib import Path

from PySide6.QtCore import QStandardPaths, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QMessageBox, QWidget

from loudspeakerstudio import diagnostics


def directory() -> Path:
    local = QStandardPaths.writableLocation(
        QStandardPaths.StandardLocation.AppLocalDataLocation
    )
    if not local:
        raise OSError("Application storage unavailable")
    return Path(local) / "Diagnostics"


def show_folder(parent: QWidget) -> None:
    try:
        path = directory()
        path.mkdir(parents=True, exist_ok=True)
        if QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            return
    except OSError:
        QMessageBox.warning(
            parent, "Diagnostics", "Local diagnostic folder unavailable."
        )
        return
    QMessageBox.warning(parent, "Diagnostics", f"Could not open {path}")


def copy_system_info() -> None:
    QApplication.clipboard().setText(
        f"LoudspeakerStudio {diagnostics.DISPLAY_VERSION}\n{diagnostics.system_info()}"
    )
