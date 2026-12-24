"""User-requested whole-library operations with modal, cancellable progress."""

from collections.abc import Callable
from threading import Event
from time import monotonic
from typing import cast

from PySide6.QtCore import QEventLoop, Qt, QThread, QTimer
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QMessageBox,
    QProgressDialog,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.persistence._library_archive import Cancelled as Cancelled
from loudspeakerstudio.persistence._library_archive import Progress


class ImportMode(QDialog):
    def __init__(self, parent: QWidget, existing: int, incoming: int) -> None:
        super().__init__(parent)
        self.setWindowTitle("Import Library")
        layout = QVBoxLayout(self)
        layout.addWidget(
            QLabel(f"Current library: {existing:,}    ·    File: {incoming:,}")
        )
        self.merge = QRadioButton("Merge")
        self.merge.setChecked(True)
        self.replace = QRadioButton("Replace")
        for button, text in (
            (
                self.merge,
                "Add drivers and keep all existing entries.\n"
                "Duplicates become independent copies.",
            ),
            (
                self.replace,
                "Replace all current entries with the imported library.\n"
                "A verified recovery backup will be created first.",
            ),
        ):
            layout.addSpacing(6)
            layout.addWidget(button)
            explanation = QLabel(text)
            explanation.setIndent(20)
            button.setAccessibleDescription(text)
            layout.addWidget(explanation)
        layout.addSpacing(8)
        controls = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        controls.accepted.connect(self.accept)
        controls.rejected.connect(self.reject)
        layout.addWidget(controls)


def confirm_replace(parent: QWidget, existing: int, incoming: int, dirty: bool) -> bool:
    box = QMessageBox(
        QMessageBox.Icon.Warning,
        "Import Library",
        "Replace the entire personal library?",
        QMessageBox.StandardButton.Cancel,
        parent,
    )
    text = (
        f"All {existing:,} existing drivers will be replaced by {incoming:,} drivers. "
        "Project copies stay unchanged. A verified backup will be saved "
        "beside the database."
    )
    if dirty:
        text += "\n\nReplacing the library will also discard your unsaved driver edits."
    box.setInformativeText(text)
    replace = box.addButton("Replace Library", QMessageBox.ButtonRole.DestructiveRole)
    box.setDefaultButton(QMessageBox.StandardButton.Cancel)
    box.setEscapeButton(QMessageBox.StandardButton.Cancel)
    box.exec()
    accepted = box.clickedButton() is replace
    box.deleteLater()
    return accepted


class _Worker(QThread):
    """The worker owns its SQLite connections and never touches a widget."""

    def __init__(self, work: Callable[[Progress], object]) -> None:
        super().__init__()
        self.work = work
        self.stop = Event()
        self.status = ("Preparing library", 0, 0)
        self.error: Exception | None = None
        self.result: object = None

    def report(self, label: str, done: int, total: int) -> None:
        if self.stop.is_set():
            raise Cancelled()
        self.status = label, done, total

    def run(self) -> None:
        try:
            self.result = self.work(self.report)
        except Exception as exc:
            self.error = exc


def run[T](
    parent: QWidget,
    work: Callable[[Progress], T],
    *,
    title: str = "Driver Library",
    label: str = "Preparing library",
    discard_on_cancel: bool = False,
) -> T:
    """Keep the caller's lifetime and block edits while the GUI processes events."""
    worker = _Worker(work)
    worker.status = (label, 0, 0)
    loop = QEventLoop()
    window = parent.window()
    progress = QProgressDialog(label, "Cancel", 0, 0, parent)
    progress.setWindowTitle(title)
    progress.setWindowModality(Qt.WindowModality.WindowModal)
    progress.setAutoReset(False)
    progress.setAutoClose(False)
    progress.setMinimumDuration(2**31 - 1)

    def cancel() -> None:
        worker.stop.set()
        window.setEnabled(False)

    progress.canceled.connect(cancel)
    started = monotonic()

    def update() -> None:
        if monotonic() - started < 0.5 or worker.stop.is_set():
            return
        if not progress.isVisible():
            # Once visible, window modality takes over from the initial lock.
            window.setEnabled(True)
            progress.show()
        label, done, total = worker.status
        progress.setLabelText(
            f"{label}…  {done:,} / {total:,}" if total else label + "…"
        )
        progress.setRange(0, total)
        progress.setValue(done)

    timer = QTimer()
    timer.timeout.connect(update)
    worker.finished.connect(loop.quit)
    window.setEnabled(False)
    try:
        worker.start()
        timer.start(80)
        loop.exec()
    finally:
        timer.stop()
        worker.wait()
        # Stop Qt’s delayed show before a nested import dialog defers deletion.
        progress.hide()
        progress.reset()
        progress.deleteLater()
        window.setEnabled(True)
    if discard_on_cancel and worker.stop.is_set():
        raise Cancelled()
    if worker.error is not None:
        raise worker.error
    return cast(T, worker.result)
