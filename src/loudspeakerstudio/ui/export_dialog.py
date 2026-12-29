"""Common local export controls and the only path from preview to disk."""

import os
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QRect, QSize, Qt, QTimer, Slot
from PySide6.QtGui import QColor, QImage, QPainter, QPaintEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.models import Project

from .comparison import version_label
from .dropdown import Dropdown
from .export_output import destination, suggestion, write_output

if TYPE_CHECKING:
    from .main_window import MainWindow


class SizeError(ValueError):
    """Keep the previous preview while the user corrects dimensions."""


class Waiting(Exception):
    """The preview timer can retry once the current publication finishes."""


class Preview(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.image = QImage()
        self.checker = False
        self.setMinimumSize(250, 160)
        self.setAccessibleName("Output preview")

    def paintEvent(self, event: QPaintEvent) -> None:
        with QPainter(self) as p:
            p.fillRect(self.rect(), self.palette().mid())
            if self.image.isNull():
                return
            rect = QRect()
            rect.setSize(
                self.image.size().scaled(
                    self.size() - QSize(12, 12), Qt.AspectRatioMode.KeepAspectRatio
                )
            )
            rect.moveCenter(self.rect().center())
            if self.checker:
                p.setClipRect(rect)
                p.fillRect(rect, QColor("#fafafa"))
                for i, y in enumerate(range(rect.top(), rect.bottom() + 1, 10)):
                    for x in range(rect.left() + 10 * (i % 2), rect.right() + 1, 20):
                        p.fillRect(x, y, 10, 10, QColor("#d4d4d4"))
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.drawImage(rect, self.image)


class ExportDialog(QDialog):
    def __init__(self, shell: "MainWindow", title: str, key: str) -> None:
        super().__init__(shell)
        self.shell = shell
        self.project = shell.session.project
        self.store = shell.files.settings
        self.prefix = "export/" + key + "/"
        self.defaults: dict[QWidget, int] = {}
        self.resetting = False
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.refresh)
        self.revision = 0
        self.setWindowTitle(title)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.resize(1020, 660)
        layout = QVBoxLayout(self)
        body = QHBoxLayout()
        layout.addLayout(body, 1)
        self.settings_area = QScrollArea()
        self.settings_area.setWidgetResizable(True)
        self.settings_area.setMinimumWidth(
            max(
                290,
                self.fontMetrics().horizontalAdvance(
                    "Include Bypassed and Open Components"
                )
                + 64,
            )
        )
        settings = QWidget()
        self.form = QFormLayout(settings)
        self.form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self.form.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow
        )
        self.settings_area.setWidget(settings)
        body.addWidget(self.settings_area)
        self.side = QVBoxLayout()
        body.addLayout(self.side, 1)
        self.preview = Preview()
        self.csv = QPlainTextEdit()
        self.csv.setReadOnly(True)
        self.csv.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.csv.hide()
        self.side.addWidget(self.preview, 1)
        self.side.addWidget(self.csv, 1)
        self.info = QLabel()
        self.info.setTextFormat(Qt.TextFormat.PlainText)
        self.info.setWordWrap(True)
        self.side.addWidget(self.info)
        self.filename = QLineEdit()
        self.filename.setReadOnly(True)
        self.filename.setAccessibleName("Suggested filename")
        self.side.addWidget(self.filename)
        buttons = QDialogButtonBox()
        layout.addWidget(buttons)
        role = QDialogButtonBox.ButtonRole
        buttons.addButton("Reset", role.ResetRole).clicked.connect(self.reset)
        self.expand = buttons.addButton("Expand Preview", role.ActionRole)
        self.expand.setCheckable(True)
        self.expand.toggled.connect(self._expand_preview)
        buttons.addButton("Cancel", role.RejectRole).clicked.connect(self._cancel)
        self.export = buttons.addButton("Export…", role.AcceptRole)
        self.export.clicked.connect(self.save)
        self.export.setDefault(True)
        self.export.setEnabled(False)
        self.version: QComboBox
        self.format: QComboBox

    # Use receiver slots here and for the graphics legend. Repeatedly
    # connecting bound Qt methods retained binding allocations after close.
    @Slot(bool)
    def _expand_preview(self, full: bool) -> None:
        self.settings_area.setHidden(full)
        self.expand.setText("Show Settings" if full else "Expand Preview")

    @Slot()
    def _cancel(self) -> None:
        self.reject()

    def versions(self) -> None:
        versions = self.project.crossover_versions.versions
        self.active = next(
            i
            for i, v in enumerate(versions)
            if v.version_id == self.project.active_version.version_id
        )
        self.version = self.combo(
            "Version",
            [version_label(self.project, v.version_id) for v in versions],
            self.active,
        )

    def selected(self) -> Project:
        v = self.project.crossover_versions.versions[self.version.currentIndex()]
        return self.project.activate_version(v.version_id)

    def preference(self, key: str, legacy: str) -> object:
        path = self.prefix + key
        if self.store.contains(path):
            return self.store.value(path)
        return self.store.value(self.prefix + legacy)

    def remember(self, key: str, value: str | int | bool) -> None:
        if not self.resetting:
            self.store.setValue(self.prefix + key, value)

    def combo(
        self,
        title: str,
        items: Sequence[str],
        default: int = 0,
        *,
        key: str = "",
        ids: Sequence[str] = (),
    ) -> QComboBox:
        button = Dropdown()
        button.addItems(items)
        button.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        button.setMinimumContentsLength(12)
        self.form.addRow(title, button)
        self.defaults[button] = default
        if key:
            assert len(ids) == len(items)
            raw = self.preference(key, title)
            if isinstance(raw, str):
                if raw in ids:
                    default = ids.index(raw)
                elif raw in items:
                    default = items.index(raw)
        button.setCurrentIndex(default)
        if key:
            button.currentIndexChanged.connect(
                lambda index: self.remember(key, ids[index]) if index >= 0 else None
            )
        button.currentIndexChanged.connect(self.schedule)
        return button

    def check(self, title: str, default: bool = False, *, key: str) -> QCheckBox:
        button = QCheckBox(title)
        self.defaults[button] = int(default)
        raw = self.preference(key, title)
        if isinstance(raw, bool):
            default = raw
        elif raw in ("true", "false"):
            default = raw == "true"
        button.setChecked(default)
        self.form.addRow(button)
        button.toggled.connect(lambda checked: self.remember(key, checked))
        button.toggled.connect(self.schedule)
        return button

    def initial_path(self) -> str:
        raw = self.store.value(self.prefix + "directory")
        if isinstance(raw, str) and raw and "\x00" not in raw:
            directory = Path(raw)
            try:
                if (
                    directory.is_absolute()
                    and directory.is_dir()
                    and os.access(directory, os.W_OK | os.X_OK)
                ):
                    return str(directory / self.filename.text())
            except OSError:
                # Removable volumes may disappear between exports.
                return self.filename.text()
        return self.filename.text()

    def reset(self) -> None:
        self.resetting = True
        self.store.remove(self.prefix.rstrip("/"))
        for control, value in self.defaults.items():
            if isinstance(control, QComboBox):
                control.setCurrentIndex(value)
            elif isinstance(control, QCheckBox):
                control.setChecked(bool(value))
            elif isinstance(control, QSpinBox):
                control.setValue(value)
        self.resetting = False
        self.schedule()

    def schedule(self) -> None:
        self.revision += 1
        self.export.setEnabled(False)
        self.info.setText("Updating preview…")
        self.timer.start(85)

    def suggest(self, project: Project, content: str) -> None:
        self.filename.setText(
            suggestion(
                project.name,
                project.active_version.number,
                content,
                self.format.currentText(),
            )
        )

    def render_preview(self) -> None:
        raise NotImplementedError

    def encode(self) -> bytes:
        raise NotImplementedError

    def current(self) -> None:
        if self.project is not self.shell.session.project:
            raise ValueError("The project changed. Reopen Export.")

    def refresh(self) -> None:
        self.timer.stop()
        try:
            self.current()
            self.render_preview()
        except (SizeError, MemoryError) as error:
            self.info.setText(
                str(error) or "Insufficient memory. Reduce the image width."
            )
            self.export.setEnabled(False)
        except Waiting:
            self.timer.start(45)
        except (
            ValueError,
            RuntimeError,
            ArithmeticError,
            OSError,
        ) as error:
            self.info.setText(str(error) or "Rendering failed")
            self.preview.image = QImage()
            self.csv.clear()
            self.preview.update()
            self.export.setEnabled(False)
        else:
            self.preview.update()
            self.export.setEnabled(True)

    def save(self) -> None:
        fmt = self.format.currentText()
        name, _ = QFileDialog.getSaveFileName(
            self,
            self.windowTitle(),
            self.initial_path(),
            f"{fmt} (*.{fmt.lower()})",
            options=QFileDialog.Option.DontConfirmOverwrite,
        )
        if not name:
            return
        try:
            path = destination(Path(name), fmt, self.shell.session.path)
            existing = path.stat() if path.exists() else None
            if (
                existing is not None
                and QMessageBox.question(
                    self,
                    "Replace file?",
                    "Replace the existing export?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                != QMessageBox.StandardButton.Yes
            ):
                return
            self.current()
            data = self.encode()
            if path.is_symlink() or existing != (
                path.stat() if path.exists() else None
            ):
                raise OSError("The destination changed. Choose it again.")
            write_output(path, data)
        except (
            ValueError,
            OSError,
            RuntimeError,
            MemoryError,
            ArithmeticError,
            Waiting,
        ) as error:
            QMessageBox.warning(
                self,
                "Export failed",
                str(error) or "Results are unavailable. Try again.",
            )
            return
        self.remember("directory", str(path.absolute().parent))
        self.accept()
