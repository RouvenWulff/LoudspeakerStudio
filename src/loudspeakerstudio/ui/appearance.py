"""Application colors and compact toolbar symbols for the engineering workspace."""

from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Final

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QIcon,
    QPainter,
    QPalette,
    QPixmap,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication

from loudspeakerstudio.diagnostics import bundle

ASSETS = (bundle() or Path(__file__).resolve().parents[3]) / "assets"
LOGO = ASSETS / "logo.png"
APP_ICONS = {
    size: ASSETS / "icons" / f"app-{size}.png"
    for size in (16, 24, 32, 48, 64, 128, 256, 1024)
}
APP_NAME = "LoudspeakerStudio"
PRODUCT = f"{APP_NAME} – Loudspeaker Engineering Software"
BRAND_COLOR: Final = "#B30505"
_DARK_ACCENT_HOVER = "#F06464"
ICON_SIZE = 18
HANDLE_WIDTH = 6


@cache
def application_icon() -> QIcon:
    """Share the approved size-specific artwork after QApplication starts."""
    icon = QIcon()
    for size, path in APP_ICONS.items():
        if not path.is_file():
            raise RuntimeError(f"Missing {APP_NAME} application icon: {path}")
        icon.addFile(str(path), QSize(size, size))
    return icon


def title_font(*, brand: bool = False) -> QFont:
    """Keep the system face and distinguish panel titles from branding."""
    font = QApplication.font()
    font.setBold(True)
    if brand:
        font.setPointSizeF(font.pointSizeF() + 2)
    return font


def secondary_font() -> QFont:
    """Use the compact driver detail size without changing the system face."""
    font = QApplication.font()
    if font.pointSizeF() > 0:
        font.setPointSizeF(max(1, font.pointSizeF() - 1))
    elif font.pixelSize() > 0:
        font.setPixelSize(max(1, font.pixelSize() - 1))
    return font


def header_height() -> int:
    """Size the version controls and panel headers for the current system font."""
    return max(28, QFontMetrics(title_font()).height() + 10)


@dataclass(frozen=True)
class Theme:
    """Shared colors for Qt, the schematic canvas and PyQtGraph."""

    background: str
    canvas: str
    header: str
    border: str
    major: str
    minor: str
    text: str
    muted: str
    wordmark: str
    accent: str
    accent_hover: str
    hover: str
    disabled: str
    dots: str
    open_pin: str
    symbol_accent: str

    def palette(self) -> QPalette:
        """Supply consistent foreground and background pairs for Fusion controls."""
        palette = QPalette()
        role = QPalette.ColorRole
        for key, color in {
            role.Window: self.background,
            role.WindowText: self.text,
            role.Base: self.canvas,
            role.AlternateBase: self.header,
            role.Text: self.text,
            role.Button: self.header,
            role.ButtonText: self.text,
            role.Light: self.header,
            role.Midlight: self.border,
            role.Mid: self.border,
            role.Dark: self.border,
            role.Shadow: self.border,
            role.ToolTipBase: self.header,
            role.ToolTipText: self.text,
            role.Highlight: self.hover,
            role.HighlightedText: self.text,
            role.Accent: self.accent,
            role.Link: self.accent,
            role.PlaceholderText: self.muted,
        }.items():
            palette.setColor(key, QColor(color))
        for key in (role.WindowText, role.Text, role.ButtonText):
            palette.setColor(QPalette.ColorGroup.Disabled, key, QColor(self.disabled))
        return palette

    def button_style(self) -> str:
        """Scoped styles for the small action buttons in the workspace."""
        return (
            "QToolButton {background: transparent; border: 1px solid transparent;}"
            f"QToolButton:hover:enabled {{background: {self.hover};}}"
            f"QToolButton:pressed {{background: {self.border};}}"
            f"QToolButton:focus {{border-color: {self.accent};}}"
            f"QToolButton:focus:hover {{border-color: {self.accent_hover};}}"
        )


DARK = Theme(
    background="#1C2128",
    canvas="#151A20",
    header="#242A32",
    border="#303842",
    major="#343D47",
    minor="#252C34",
    text="#E4E8ED",
    muted="#9DAAB8",
    wordmark=_DARK_ACCENT_HOVER,
    accent="#E34B4B",
    accent_hover=_DARK_ACCENT_HOVER,
    hover="#3A4654",
    disabled="#707E8F",
    dots="#475463",
    open_pin="#E8A94F",
    symbol_accent="#65CCE3",
)
LIGHT = Theme(
    background="#E9EDF1",
    canvas="#FFFFFF",
    header="#F0F2F5",
    border="#CDD4DC",
    major="#D2D8DF",
    minor="#EDF0F3",
    text="#25313D",
    muted="#647487",
    wordmark=BRAND_COLOR,
    accent=BRAND_COLOR,
    accent_hover="#D10B0B",
    hover="#D7E0EA",
    disabled="#8592A0",
    dots="#ADB9C6",
    open_pin="#A15A06",
    symbol_accent="#0055D4",
)

# Original line symbols in a common 24-unit view box.
_SYMBOLS = {
    "cabinet": "M5 2h14v20H5z M16 9a4 4 0 1 1-8 0a4 4 0 1 1 8 0 "
    "M14 17a2 2 0 1 1-4 0a2 2 0 1 1 4 0",
    "cabinet-driver": "M2 3v18 M3 5l11 4v6L3 19 M14 8h6v8h-6 M8 4h3 M9.5 2.5v3",
    "cabinet-radiator": "M21 12a9 9 0 1 1-18 0a9 9 0 1 1 18 0 "
    "M18 12a6 6 0 1 1-12 0a6 6 0 1 1 12 0 M9 12h6",
    "window-brace": "M2 3h20v18H2z M6 7h12v10H6z",
    "shelf-brace": "M2 3h20v18H2z M5 7h5v10H5z M14 7h5v10h-5z",
    "cross-brace": "M10 2h4v8h8v4h-8v8h-4v-8H2v-4h8z",
    "t-brace": "M2 3h20v4h-8v14h-4V7H2z",
    "maximize": "M3 9V3h6 M15 3h6v6 M21 15v6h-6 M9 21H3v-6",
    "restore-drawing": "M4 20V8h12v12z M8 8V4h12v12h-4",
    "bar-brace": "M2 5v14 M22 5v14 M2 10h20v4H2z",
    "cabinet-inner": "M3 2h18v20H3z M3 6h11v9H3 M7 10.5h4 M9 8.5v4",
    "cabinet-fit": "M3 9V3h6 M15 3h6v6 M21 15v6h-6 M9 21H3v-6 M8 8h8v8H8z",
    "linked": "M9 15l6-6 M10 7l2-2a5 5 0 0 1 7 7l-2 2 M14 17l-2 2a5 5 0 0 1 -7 -7l2-2",
    "unlinked": "M12 5a5 5 0 0 1 7 7l-1 1 M12 19a5 5 0 0 1 -7 -7l1-1 M4 4l16 16",
    "library": "M3 4h4v16H3z M9 4h4v16H9z M15 5l4-1 3 15-4 1z",
    "store": "M4 3h13l3 3v15H4z M8 3v7h8V3 M8 21v-7h8v7",
    "export": "M4 14v6h16v-6 M12 16V3 M7 8l5-5 5 5",
    "layout": "M3 4h18v16H3zM3 11h18M11 11v9",
    "round-port": "M21 12a9 9 0 1 1-18 0a9 9 0 1 1 18 0"
    "M18 12a6 6 0 1 1-12 0a6 6 0 1 1 12 0",
    "slot-port": "M2 5h20v14H2z M5 8h14v8H5z",
    "horizontal-partition": "M4 2h16v20H4z M4 10h16M4 14h16",
    "vertical-partition": "M2 4h20v16H2z M10 4v16M14 4v16",
    "compare": "M4 5h16M4 12h16M4 19h16M8 3v4M16 10v4M10 17v4",
    "reference": "M2 14C8 14 6 3 12 9S18 12 22 5M2 19C8 19 6 8 12 14S18 17 22 10",
    "restore": "M4 5v6h6M4 11a8 8 0 1 1 2 7",
    "clear": "M5 5l14 14M19 5L5 19",
    "files": "M14 3H5v18h14V8z M14 3v5h5 M12 10v8 M9 15l3 3 3-3",
    "folder": "M3 19V5h7l2 3h9v11z M3 10h18",
    "down": "M6 9l6 6 6-6",
    "right": "M9 6l6 6-6 6",
    "quick": "M13 2L3 14h7l-2 8 9-12h-6z M18 14v8 M14 18h8",
    "new": "M5 12h14M12 5v14",
    "duplicate": "M8 8h12v13H8z M15 5V3H3v13h2",
    "rename": "M4 16L16 4l4 4L8 20l-5 1z M13 7l4 4",
    "delete": "M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7M14 10v7",
    "project": "M14 3H5v18h14V8z M14 3v5h5M9 14h6M12 11v6",
    "light": "M16 12a4 4 0 1 1-8 0a4 4 0 1 1 8 0M12 2v2M12 20v2M2 12h2"
    "M20 12h2M5 5l1.5 1.5M17.5 17.5L19 19M5 19l1.5-1.5M17.5 6.5L19 5",
    "dark": "M21 14A9 9 0 0 1 10 3a9 9 0 1 0 11 11Z",
}


def system_theme() -> Theme:
    """Read the platform hint independently of our palette. Unknown keeps dark."""
    scheme = QApplication.styleHints().colorScheme()
    return LIGHT if scheme == Qt.ColorScheme.Light else DARK


def symbol(name: str, theme: Theme) -> QIcon:
    """Render a small scalable line drawing in enabled and disabled colors."""
    icon = QIcon()
    for mode, color in (
        (QIcon.Mode.Normal, theme.text),
        (QIcon.Mode.Disabled, theme.disabled),
    ):
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
            f'<path d="{_SYMBOLS[name]}" stroke="{color}" stroke-width="1.8" '
            'stroke-linecap="round" stroke-linejoin="round" fill="none"/></svg>'
        )
        pixmap = QPixmap(48, 48)
        pixmap.fill(Qt.GlobalColor.transparent)
        with QPainter(pixmap) as painter:
            QSvgRenderer(svg.encode()).render(painter)
        icon.addPixmap(pixmap, mode)
    return icon
