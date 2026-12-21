"""One anonymous GitHub request initiated by the Help menu."""

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio import diagnostics
from loudspeakerstudio.application.updates import API, available_release

_LIMIT = 2 * 1024 * 1024


class UpdateDialog(QDialog):
    """Own the request for exactly the lifetime of this manual check."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle("Check for Updates")
        layout = QVBoxLayout(self)
        self.status = QLabel("Checking GitHub for updates…")
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.notes = QPlainTextEdit()
        self.notes.setAccessibleName("Release notes")
        self.notes.setReadOnly(True)
        self.notes.hide()
        layout.addWidget(self.notes)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        self.browse = buttons.addButton(
            "Open GitHub Release", QDialogButtonBox.ButtonRole.ActionRole
        )
        self.browse.hide()
        layout.addWidget(buttons)
        self.resize(420, self.sizeHint().height())

        self.network = QNetworkAccessManager(self)
        request = QNetworkRequest(QUrl(API))
        request.setRawHeader(b"User-Agent", b"LoudspeakerStudio")
        request.setRawHeader(b"Accept", b"application/vnd.github+json")
        request.setAttribute(
            QNetworkRequest.Attribute.RedirectPolicyAttribute,
            QNetworkRequest.RedirectPolicy.ManualRedirectPolicy,
        )
        self.reply = self.network.get(request)
        self.reply.setReadBufferSize(_LIMIT + 1)
        self.reply.readyRead.connect(self._limit)
        self.reply.finished.connect(self._finished)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.reply.abort)
        self.timer.start(12000)

    def _limit(self) -> None:
        if self.reply.bytesAvailable() > _LIMIT:
            self.reply.abort()

    def _finished(self) -> None:
        self.timer.stop()
        reply = self.reply
        code = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
        if code in (403, 429):
            self.status.setText("GitHub is limiting requests. Please try again later.")
            return
        if code != 200 or reply.error() != QNetworkReply.NetworkError.NoError:
            self.status.setText(
                "Could not reach GitHub. Check your connection and try again later."
            )
            return
        try:
            release = available_release(
                bytes(reply.readAll().data()), diagnostics.VERSION
            )
        except (ValueError, RecursionError):
            self.status.setText("Could not read the GitHub release information.")
            return
        if release is None:
            self.status.setText("LoudspeakerStudio is up to date.")
            return
        self.status.setText(
            f"Installed version: {diagnostics.DISPLAY_VERSION}\n"
            f"Available version: {release.tag}"
        )
        self.notes.setPlainText(release.notes)
        self.notes.show()
        self.browse.clicked.connect(lambda: self._open(release.url))
        self.browse.show()
        self.resize(540, 410)

    def _open(self, url: str) -> None:
        if not QDesktopServices.openUrl(QUrl(url)):
            self.status.setText("Could not open the release in your browser.")
