"""Explicit external viewing of optional driver sources."""

from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QResizeEvent
from PySide6.QtWidgets import (
    QFileDialog,
    QGridLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QSizePolicy,
    QToolButton,
    QWidget,
)

from loudspeakerstudio.models.specifications import Specifications
from loudspeakerstudio.persistence import PersistenceError
from loudspeakerstudio.persistence.datasheets import Datasheet
from loudspeakerstudio.persistence.library import Attachment, Entry, Library

from .appearance import Theme, header_height, symbol


def supported_url(text: str) -> bool:
    url = QUrl(text, QUrl.ParsingMode.StrictMode)
    return (
        url.isValid()
        and url.scheme() in ("https", "http")
        and bool(url.host())
        and not url.userInfo()
        and not any(ch.isspace() or ch == "\\" for ch in text)
    )


class Sources(QWidget):
    """Keep edits pending until the parent record is saved."""

    edited = Signal()

    def __init__(self, store: Library) -> None:
        super().__init__()
        self.store = store
        self.entry: Entry | None = None
        self.change: Attachment | Datasheet | None = Attachment.KEEP
        self.name = ""
        self.copies: list[Path] = []
        self.viewer: TemporaryDirectory[str] | None = None
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setColumnStretch(1, 1)
        self.grid.addWidget(QLabel("Datasheet PDF"), 0, 0)
        self.filename = QLabel()
        self.filename.setTextFormat(Qt.TextFormat.PlainText)
        self.filename.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
        )
        self.grid.addWidget(self.filename, 0, 1)
        self.attach = self._button("Attach PDF", 0, 2)
        self.attach.clicked.connect(self._choose)
        self.open_pdf = self._button("Open PDF", 0, 3)
        self.open_pdf.clicked.connect(self._open)
        self.remove = self._button("Remove PDF", 0, 4)
        self.remove.clicked.connect(self._remove)
        self.url = QLineEdit()
        self.url.setMaxLength(2**31 - 1)
        self.url.setAccessibleName("Datasheet URL")
        self.url.setMinimumHeight(header_height())
        self.url.setPlaceholderText("https://")
        self.grid.addWidget(QLabel("Datasheet URL"), 1, 0)
        self.grid.addWidget(self.url, 1, 1, 1, 3)
        self.browse = self._button("Open datasheet URL", 1, 4)
        self.browse.clicked.connect(self._browse)
        self.url.textChanged.connect(self._enable)
        self.url.textEdited.connect(self.edited)
        self.reference = QLineEdit()
        self.reference.setReadOnly(True)
        self.reference.setMaxLength(2**31 - 1)
        self.reference.setAccessibleName("Existing reference")
        self.caption = QLabel("Existing reference")
        self.grid.addWidget(self.caption, 2, 0)
        self.grid.addWidget(self.reference, 2, 1, 1, 4)

    def _button(self, title: str, row: int, col: int) -> QToolButton:
        b = QToolButton()
        b.setToolTip(title)
        b.setAccessibleName(title)
        b.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        b.setFixedSize(header_height(), header_height())
        self.grid.addWidget(b, row, col)
        return b

    def apply_theme(self, theme: Theme) -> None:
        for button, key in (
            (self.attach, "files"),
            (self.open_pdf, "folder"),
            (self.browse, "export"),
            (self.remove, "delete"),
        ):
            button.setIcon(symbol(key, theme))

    def load(self, s: Specifications, entry: Entry | None) -> None:
        self.entry = entry
        self.change = Attachment.KEEP
        legacy_url = not s.datasheet_url and supported_url(s.datasheet)
        self.url.setText(s.datasheet if legacy_url else s.datasheet_url)
        self.url.setCursorPosition(0)
        self.reference.setText("" if legacy_url else s.datasheet)
        self.reference.setCursorPosition(0)
        for w in (self.caption, self.reference):
            w.setVisible(bool(self.reference.text()))
        self._enable()
        self._show_name(entry.filename if entry else None)

    def references(self) -> tuple[str, str]:
        legacy = self.reference.text()
        text = self.url.text()
        if text and not supported_url(text):
            raise ValueError("Enter a complete HTTP or HTTPS datasheet URL.")
        return (legacy, text) if legacy else (text, "")

    def _enable(self) -> None:
        self.browse.setEnabled(supported_url(self.url.text()))

    def _browse(self) -> None:
        text = self.url.text()
        if supported_url(text) and not QDesktopServices.openUrl(
            QUrl(text, QUrl.ParsingMode.StrictMode)
        ):
            QMessageBox.warning(self, "Datasheet", "Could not open the web browser.")

    def _show_name(self, name: str | None) -> None:
        self.name = name or ""
        self.filename.setToolTip(escape(self.name))
        self._elide()
        self.open_pdf.setEnabled(bool(name))
        self.remove.setEnabled(bool(name))
        title = "Replace PDF" if name else "Attach PDF"
        self.attach.setToolTip(title)
        self.attach.setAccessibleName(title)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._elide()

    def _elide(self) -> None:
        self.filename.setText(
            self.fontMetrics().elidedText(
                self.name or "No attachment",
                Qt.TextElideMode.ElideMiddle,
                max(1, self.filename.width() - 4),
            )
        )

    def _choose(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose Datasheet", "", "PDF (*.pdf)"
        )
        if path:
            try:
                pdf = Datasheet.read(Path(path))
            except (OSError, ValueError) as exc:
                QMessageBox.warning(self, "Datasheet", escape(str(exc)))
                return
            self.change = pdf
            self._show_name(pdf.name)
            self.edited.emit()

    def _remove(self) -> None:
        button = QMessageBox.StandardButton
        if (
            QMessageBox.question(
                self,
                "Remove PDF",
                "Remove the attached PDF when you save this driver?",
                button.Yes | button.Cancel,
                button.Cancel,
            )
            == button.Yes
        ):
            self.change = None
            self._show_name(None)
            self.edited.emit()

    def _open(self) -> None:
        try:
            pdf = self.change
            if pdf is Attachment.KEEP and self.entry:
                pdf = self.store.attachment(self.entry)
            if not isinstance(pdf, Datasheet):
                raise ValueError("No PDF is available.")
            if not self.viewer:
                viewer = self.viewer = TemporaryDirectory(
                    prefix="lss-pdf-", ignore_cleanup_errors=True
                )
                self.destroyed.connect(lambda: viewer.cleanup())
            # Never use an imported filename as a path or a shell argument.
            path = Path(self.viewer.name) / (pdf.digest + ".pdf")
            if not path.exists():
                if len(self.copies) >= 8:
                    self.copies[0].unlink(missing_ok=True)
                    self.copies.pop(0)
                with path.open("xb") as stream:
                    stream.write(pdf.data)
                self.copies.append(path)
            elif (
                path.is_symlink()
                or path.stat().st_size != len(pdf.data)
                or path.read_bytes() != pdf.data
            ):
                raise ValueError("The temporary copy changed. Reopen the application.")
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
                raise ValueError("Could not open the default PDF viewer.")
        except (ValueError, OSError, PersistenceError) as exc:
            QMessageBox.warning(self, "Datasheet", str(exc))
