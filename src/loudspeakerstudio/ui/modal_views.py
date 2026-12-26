"""Safe diagram export for enclosure pages."""

from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QMessageBox, QWidget

from .export_output import destination, png, write_output


def export_panel(panel: QWidget) -> None:
    path, _ = QFileDialog.getSaveFileName(
        panel, "Export diagram", "diagram.png", "PNG (*.png)"
    )
    if path:
        try:
            target = destination(Path(path), "png", None)
            if target.exists() and str(target) != path:
                raise ValueError("Choose the existing PNG explicitly to overwrite it.")
            write_output(target, png(panel.grab().toImage()))
        except (ValueError, OSError) as exc:
            QMessageBox.warning(panel, "Export diagram", str(exc))
