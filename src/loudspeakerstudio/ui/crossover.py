"""Crossover selection and the empty schematic and properties surfaces."""

from html import escape

from PySide6.QtCore import QSignalBlocker, QSize, Qt
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.models import CrossoverVersions

from .appearance import (
    DARK,
    HANDLE_WIDTH,
    ICON_SIZE,
    Theme,
    header_height,
    symbol,
    title_font,
)
from .dropdown import Dropdown

_DEFAULT_CANVAS_FRACTION = 0.65
_MIN_PROPERTIES_HEIGHT = 96


class _VersionSelector(Dropdown):
    """Keep the native combo interaction and draw a theme-aware disclosure mark."""

    def __init__(self) -> None:
        super().__init__()
        self.indicator = QIcon()

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        with QPainter(self) as painter:
            mode = QIcon.Mode.Normal if self.isEnabled() else QIcon.Mode.Disabled
            self.indicator.paint(
                painter,
                self.width() - 22,
                (self.height() - 16) // 2,
                16,
                16,
                Qt.AlignmentFlag.AlignCenter,
                mode,
            )


class SchematicCanvas(QWidget):
    """Display a neutral drafting grid without drawing a circuit."""

    def __init__(self) -> None:
        super().__init__()
        self.theme = DARK
        self.setAccessibleName("Schematic")
        layout = QVBoxLayout(self)
        layout.addStretch()
        self.message = QLabel("Empty schematic")
        self.message.setFont(title_font())
        self.hint = QLabel("Graphical editing is not available yet.")
        self.hint.setWordWrap(True)
        for label in (self.message, self.hint):
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(label)
        layout.addStretch()

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw a sparse grid in logical pixels so it follows Qt display scaling."""
        with QPainter(self) as painter:
            painter.fillRect(event.rect(), QColor(self.theme.canvas))
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            pen = QPen(QColor(self.theme.dots))
            pen.setWidthF(1.7)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            step = 20
            for x in range(10, self.width(), step):
                for y in range(10, self.height(), step):
                    painter.drawPoint(x, y)
            # Keep the text clear of dots even when the hint wraps.
            for label in (self.message, self.hint):
                bounds = label.geometry()
                width = label.fontMetrics().horizontalAdvance(label.text()) + 12
                bounds.setWidth(min(width, bounds.width()))
                bounds.moveCenter(label.geometry().center())
                painter.fillRect(bounds, QColor(self.theme.canvas))

    def apply_theme(self, theme: Theme) -> None:
        """Refresh canvas colors."""
        self.theme = theme
        self.hint.setStyleSheet(f"color: {theme.muted}")
        self.update()


class CrossoverWorkspace(QWidget):
    """Present versions by UUID and reuse the menu actions in the toolbar."""

    def __init__(self, actions: list[QAction], properties_action: QAction) -> None:
        super().__init__()
        self.theme = DARK
        self._canvas_fraction = _DEFAULT_CANVAS_FRACTION
        self.setMinimumWidth(280)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.controls = QWidget()
        bar = QHBoxLayout(self.controls)
        bar.setContentsMargins(8, 5, 6, 5)
        bar.setSpacing(2)
        self.versions = _VersionSelector()
        self.versions.setFixedHeight(header_height())
        self.versions.setAccessibleName("Active crossover version")
        self.versions.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.versions.setMinimumContentsLength(8)
        self.versions.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed
        )
        bar.addWidget(self.versions, 1)
        for action in actions:
            button = QToolButton()
            button.setDefaultAction(action)
            button.setAutoRaise(True)
            button.setIconSize(QSize(ICON_SIZE, ICON_SIZE))
            button.setFixedSize(header_height(), header_height())
            button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            button.setToolTip(action.text().rstrip("…"))
            button.setAccessibleName(action.text())
            bar.addWidget(button)
        layout.addWidget(self.controls)
        self.splitter = QSplitter(Qt.Orientation.Vertical)
        self.splitter.setHandleWidth(HANDLE_WIDTH)
        self.splitter.setChildrenCollapsible(False)
        layout.addWidget(self.splitter, 1)
        self.canvas = SchematicCanvas()
        self.canvas.setMinimumHeight(140)
        self.splitter.addWidget(self.canvas)

        self.panel = QWidget()
        self._expanded_maximum = self.panel.maximumHeight()
        panel_layout = QVBoxLayout(self.panel)
        panel_layout.setContentsMargins(0, 0, 0, 0)
        panel_layout.setSpacing(0)
        self.toggle = QPushButton(properties_action.text())
        self.toggle.setCheckable(True)
        self.toggle.setFont(title_font())
        self.toggle.setFixedHeight(header_height())
        self.toggle.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.toggle.toggled.connect(properties_action.setChecked)
        panel_layout.addWidget(self.toggle)
        self.properties_area = QScrollArea()
        self.properties_area.setWidgetResizable(True)
        self.properties_area.setFrameShape(QFrame.Shape.NoFrame)
        self.properties = QLabel("No component selected")
        self.properties.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.properties_area.setWidget(self.properties)
        panel_layout.addWidget(self.properties_area, 1)
        self.splitter.addWidget(self.panel)
        properties_action.toggled.connect(self._show_properties)
        self._show_properties(properties_action.isChecked())

    def _resize_panes(self) -> None:
        height = self.splitter.height() - self.splitter.handleWidth()
        top = round(self._canvas_fraction * height)
        self.splitter.setSizes([top, height - top])

    def reset_split(self) -> None:
        """Restore the initial proportion after the expanded layout is ready."""
        self._canvas_fraction = _DEFAULT_CANVAS_FRACTION
        self._resize_panes()

    def _show_properties(self, visible: bool) -> None:
        self.toggle.setChecked(visible)
        self.toggle.setIcon(symbol("down" if visible else "right", self.theme))
        self.toggle.setToolTip(
            "Collapse component properties"
            if visible
            else "Expand component properties"
        )
        handle = self.splitter.handle(1)
        handle.setEnabled(visible)
        handle.setCursor(
            Qt.CursorShape.SplitVCursor if visible else Qt.CursorShape.ArrowCursor
        )
        if visible:
            self.panel.setMaximumHeight(self._expanded_maximum)
            self.panel.setMinimumHeight(_MIN_PROPERTIES_HEIGHT)
            self.properties_area.show()
            self._resize_panes()
        else:
            top, bottom = self.splitter.sizes()
            if top + bottom:
                self._canvas_fraction = top / (top + bottom)
            self.properties_area.hide()
            self.panel.setFixedHeight(self.toggle.height())
            self.splitter.setSizes([self.splitter.height(), self.toggle.height()])

    def show_versions(self, collection: CrossoverVersions) -> None:
        """Disambiguate repeated names using the model's assigned numbers."""
        names = {v.name for v in collection.versions}
        show_numbers = len(names) != len(collection.versions)
        with QSignalBlocker(self.versions):
            self.versions.clear()
            for index, version in enumerate(collection.versions):
                name = version.name
                if show_numbers:
                    name = f"#{version.number}  ·  {name}"
                self.versions.addItem(name, version.version_id)
                if version.version_id == collection.active_version_id:
                    self.versions.setCurrentIndex(index)
        self.versions.setToolTip(
            f"<p>Active crossover version: {escape(self.versions.currentText())}</p>"
        )
        self.canvas.message.setText(
            "Empty schematic"
            if not collection.active_version.circuit.components
            else "Schematic view unavailable"
        )

    def apply_theme(self, theme: Theme) -> None:
        """Match both empty states to the selected palette."""
        self.theme = theme
        self.controls.setStyleSheet(theme.button_style())
        self.versions.indicator = symbol("down", theme)
        self.versions.setStyleSheet(
            f"QComboBox {{background: {theme.canvas}; color: {theme.text};"
            f"border: 1px solid {theme.border}; padding: 0 7px;}}"
            "QComboBox::drop-down {width: 22px; border: none;}"
            "QComboBox::down-arrow {image: none; width: 0; height: 0;}"
            f"QComboBox:hover:enabled {{border-color: {theme.accent_hover};}}"
            f"QComboBox:focus:enabled {{border-color: {theme.accent};}}"
            f"QComboBox:disabled {{color: {theme.disabled};}}"
        )
        self.toggle.setIcon(
            symbol("down" if self.toggle.isChecked() else "right", theme)
        )
        self.toggle.setStyleSheet(
            f"QPushButton {{text-align: left; background: {theme.header};"
            f"color: {theme.text}; padding-left: 6px; border: 1px solid transparent;"
            f"border-bottom-color: {theme.border};}}"
            f"QPushButton:hover {{background: {theme.hover};}}"
            f"QPushButton:pressed {{background: {theme.border};}}"
            f"QPushButton:focus {{border-color: {theme.accent};}}"
            f"QPushButton:focus:hover {{border-color: {theme.accent_hover};}}"
        )
        self.canvas.apply_theme(theme)
        self.properties.setStyleSheet(
            f"color: {theme.muted}; background: {theme.canvas}"
        )
