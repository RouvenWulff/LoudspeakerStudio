"""Per-instance local recovery, enabled only by the desktop entry point."""

import logging
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import uuid4

from PySide6.QtCore import QLockFile, QStandardPaths, Qt, QTimer
from PySide6.QtWidgets import QMessageBox

from loudspeakerstudio.application.project_files import PersistenceError
from loudspeakerstudio.application.recovery import Journal, Point
from loudspeakerstudio.application.session import ProjectSession

if TYPE_CHECKING:
    from .main_window import MainWindow


def directory() -> Path:
    local = QStandardPaths.writableLocation(
        QStandardPaths.StandardLocation.AppLocalDataLocation
    )
    if not local:
        raise OSError("Application storage unavailable")
    return Path(local) / "Recovery"


class Recovery:
    """Hold the claim through recovery and release it only after save or discard."""

    def __init__(self, window: "MainWindow", root: Path) -> None:
        self.window = window
        self.session: ProjectSession = window.session
        self.root = root
        self.executor = ThreadPoolExecutor(1, thread_name_prefix="recovery")
        self.job: Future[None] | None = None
        self.journal: Journal | None = None
        self.claim: QLockFile | None = None
        self.history = self.session.history
        self.original = self.session.path
        self.written = -1
        self.timer = QTimer(window)
        self.timer.timeout.connect(self.tick)
        self.timer.start(60000)
        self.poll = QTimer(window)
        self.poll.timeout.connect(self._finish)
        self.poll.setInterval(250)

    def _warn(self) -> None:
        self.window.statusBar().showMessage(
            "Local recovery failed. Save As now and check disk space and permissions.",
            30000,
        )

    def _claim(self, path: Path) -> bool:
        lock = QLockFile(str(path) + ".lock")
        lock.setStaleLockTime(0)
        if not lock.tryLock(0):
            if lock.error() != QLockFile.LockError.LockFailedError:
                raise OSError("Cannot lock local recovery")
            return False
        self.claim = lock
        self.journal = Journal(path)
        return True

    def _release(self, remove: bool = False) -> None:
        try:
            if self.journal and remove:
                self.journal.retire()
        except OSError:
            self._warn()
        finally:
            if self.claim:
                self.claim.unlock()
            self.journal = None
            self.claim = None
            self.written = -1

    def startup(self) -> None:
        try:
            if not self.root.exists():
                return
            paths = sorted(self.root.glob("session-*"))
        except OSError:
            self._warn()
            return
        for path in paths:
            if path.is_symlink() or not path.is_dir():
                continue
            try:
                if not self._claim(path):
                    continue
                assert self.journal
                point = self.journal.latest()
                action = self._offer(point) if point else "skip"
                if point and action == "recover":
                    # Install before connecting ordinary replacement cleanup.
                    self.session.recover(
                        point.state,
                        geometry_original=point.original if point.migrated else None,
                    )
                    self.history = self.session.history
                    self.written = self.history.revision
                    self.original = point.original
                    return
                if point and action == "open" and point.original:
                    self.session.open_project(point.original)
                    self._release()
                    return
                self._release(action == "discard")
            except (OSError, ValueError, PersistenceError):
                self._release()
                QMessageBox.warning(
                    self.window,
                    "Project Recovery",
                    "Could not open project. Recovery files have been kept.",
                )

    def _offer(self, point: Point) -> str:
        box = QMessageBox(self.window)
        box.setWindowTitle("Project Recovery")
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText("Recover unsaved project?")
        box.setInformativeText(
            "LoudspeakerStudio detected unsaved changes from a previous session.\n\n"
            + point.state.project.name
            + "\n"
            + (str(point.original) + "\n" if point.original else "")
            + point.timestamp.astimezone().strftime("%x %X")
        )
        role = QMessageBox.ButtonRole
        recover = box.addButton("Recover Project", role.AcceptRole)
        saved = (
            box.addButton("Open Saved Version", role.ActionRole)
            if point.original
            else None
        )
        discard = box.addButton("Discard Recovery", role.DestructiveRole)
        box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(recover)
        box.exec()
        clicked = box.clickedButton()
        box.deleteLater()
        if clicked is recover:
            return "recover"
        if saved and clicked is saved:
            return "open"
        return "discard" if clicked is discard else "skip"

    def changed(self) -> None:
        if self.history is not self.session.history or not self.session.modified:
            self._release(True)
            self.history = self.session.history
            self.original = self.session.path

    def tick(self) -> None:
        self.changed()
        if (
            not self.session.modified
            or self.written == self.history.revision
            or self.job
        ):
            return
        try:
            if not self.journal:
                self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
                if not self._claim(self.root / ("session-" + uuid4().hex)):
                    raise OSError("Cannot start recovery")
            journal = self.journal
            assert journal
            self.pending = journal, self.history.revision
            self.job = self.executor.submit(
                journal.write,
                self.session.state(),
                self.session.geometry_original or self.original,
                migrated=self.session.geometry_original is not None,
            )
            self.poll.start()
        except OSError:
            self._warn()

    def _finish(self) -> None:
        if self.job and self.job.done():
            self.poll.stop()
            job, self.job = self.job, None
            journal, revision = self.pending
            try:
                job.result()
            except Exception:
                logging.exception("Recovery write failed")
                if journal is self.journal:
                    self._warn()
            else:
                if journal is self.journal:
                    self.written = revision

    def close(self) -> None:
        self.timer.stop()
        self.poll.stop()
        self._release(True)
        self.executor.shutdown(wait=False, cancel_futures=True)
