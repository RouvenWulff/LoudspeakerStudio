"""Application identity and license information for the About dialog."""

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QFocusEvent, QMouseEvent, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLayout,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio import diagnostics

from .appearance import APP_NAME, DARK, PRODUCT, Theme, title_font

_REPOSITORY = "https://github.com/RouvenWulff/LoudspeakerStudio"


class _RepositoryLink(QLabel):
    """Make the single link activatable with one Tab followed by Return."""

    _TEXT = "GitHub Repository"

    def __init__(self) -> None:
        super().__init__()
        self.setTextInteractionFlags(
            Qt.TextInteractionFlag.LinksAccessibleByMouse
            | Qt.TextInteractionFlag.LinksAccessibleByKeyboard
        )
        self.linkActivated.connect(self._open_repository)

    def apply_theme(self, theme: Theme) -> None:
        self.setText(
            f'<a href="{_REPOSITORY}" style="color: {theme.wordmark}">{self._TEXT}</a>'
        )
        self.setStyleSheet(
            "QLabel {border: 1px solid transparent; padding: 3px 0;}"
            f"QLabel:focus {{border-color: {theme.accent};}}"
        )

    def focusInEvent(self, event: QFocusEvent) -> None:
        super().focusInEvent(event)
        if event.reason() in (
            Qt.FocusReason.TabFocusReason,
            Qt.FocusReason.BacktabFocusReason,
        ):
            self.setSelection(0, len(self._TEXT))

    def mousePressEvent(self, event: QMouseEvent) -> None:
        # A click on a keyboard selection would otherwise only clear it.
        self.setSelection(0, 0)
        super().mousePressEvent(event)

    def _open_repository(self, url: str) -> None:
        if not QDesktopServices.openUrl(QUrl(url)):
            QMessageBox.warning(self, self._TEXT, f"Could not open {url}")


class AboutDialog(QDialog):
    """Present build details without accessing the project session."""

    def __init__(self, parent: QWidget, logo: QPixmap, theme: Theme) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"About {APP_NAME}")
        layout = QVBoxLayout(self)
        layout.setSizeConstraint(QLayout.SizeConstraint.SetFixedSize)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        width = min(400, parent.screen().availableGeometry().width() - 32)
        ratio = parent.devicePixelRatioF()
        artwork = logo.scaledToWidth(
            round(width * ratio), Qt.TransformationMode.SmoothTransformation
        )
        artwork.setDevicePixelRatio(ratio)
        self.logo = QLabel()
        self.logo.setAccessibleName(PRODUCT)
        self.logo.setPixmap(artwork)
        self.logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.logo.setStyleSheet(f"background: {DARK.canvas}")
        layout.addWidget(self.logo)

        body = QVBoxLayout()
        body.setContentsMargins(20, 16, 20, 16)
        body.setSpacing(8)
        layout.addLayout(body)
        self.version = QLabel(
            f"Version {diagnostics.DISPLAY_VERSION} ({diagnostics.VERSION})"
        )
        self.technical = QLabel(diagnostics.system_info())
        self.technical.setTextFormat(Qt.TextFormat.PlainText)
        self.version.setFont(title_font())
        description = QLabel(
            "An open-source loudspeaker engineering and simulation environment."
        )
        license_label = QLabel("GNU General Public License v3.0")
        for label in (self.version, self.technical, description, license_label):
            label.setWordWrap(True)
            label.setMaximumWidth(width - 2 * body.contentsMargins().left())
            body.addWidget(label)

        footer = QHBoxLayout()
        body.addSpacing(6)
        body.addLayout(footer)
        self.repository = _RepositoryLink()
        footer.addWidget(self.repository)
        footer.addStretch()
        self.close_button = QPushButton("Close")
        self.close_button.setDefault(True)
        self.close_button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.close_button.clicked.connect(self.accept)
        footer.addWidget(self.close_button)
        self.close_button.setFocus()
        self.apply_theme(theme)

    def apply_theme(self, theme: Theme) -> None:
        self.setPalette(theme.palette())
        self.repository.apply_theme(theme)
        self.close_button.setStyleSheet(
            f"QPushButton {{color: {theme.text}; background: {theme.header};"
            f"border: 1px solid {theme.accent}; padding: 6px 22px;"
            "border-radius: 4px;}"
            f"QPushButton:focus {{background: {theme.hover};"
            f"border: 2px solid {theme.accent_hover}; padding: 5px 21px;}}"
            f"QPushButton:hover {{background: {theme.hover};"
            f"border-color: {theme.accent_hover};}}"
            f"QPushButton:pressed {{background: {theme.border};}}"
        )
