"""Crossover selection and the schematic and properties surfaces."""

from html import escape

from PySide6.QtCore import QSettings, QSignalBlocker, QSize, Qt
from PySide6.QtGui import QAction, QIcon, QPainter, QPaintEvent
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.application.session import ProjectSession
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
from .component_properties import ComponentProperties
from .dropdown import Dropdown
from .schematic import SchematicCanvas

_PANEL_HEIGHT = "schematic/propertiesHeight"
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


class CrossoverWorkspace(QWidget):
    """Present versions by UUID and reuse the menu actions in the toolbar."""

    def __init__(
        self,
        actions: list[QAction],
        properties_action: QAction,
        session: ProjectSession,
        settings: QSettings,
    ) -> None:
        super().__init__()
        self.theme = DARK
        self.settings = settings
        saved = settings.value(_PANEL_HEIGHT)
        self._height = (
            int(saved)
            if (
                isinstance(saved, (int, str))
                and str(saved).isascii()
                and str(saved).isdigit()
                and len(str(saved)) <= 5
                and int(saved) >= _MIN_PROPERTIES_HEIGHT
            )
            else None
        )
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
        self.canvas = SchematicCanvas(settings)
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
        # A click on a step button must not shift focus to its scroll area
        # and commit an unfinished field before the button handles the click.
        self.properties_area.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.properties_area.setWidgetResizable(True)
        self.properties_area.setFrameShape(QFrame.Shape.NoFrame)
        self.canvas.view.session = session
        self.properties = ComponentProperties(self.canvas, session, settings)
        self.properties_area.setWidget(self.properties)
        panel_layout.addWidget(self.properties_area, 1)
        self.splitter.addWidget(self.panel)
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 0)
        self.splitter.splitterMoved.connect(self._remember_height)
        properties_action.toggled.connect(self._show_properties)
        self._show_properties(properties_action.isChecked())

    def _remember_height(self, position: int, index: int) -> None:
        if self.toggle.isChecked():
            self._height = self.splitter.sizes()[1]
            self.settings.setValue(_PANEL_HEIGHT, self._height)

    def default_height(self) -> int:
        """Reserve five normal rows, including a custom tolerance, at any font."""
        p = self.properties
        row = max(p.nominal.sizeHint().height(), p.plus.height())
        form = 4 * row + p.tolerance.sizeHint().height()
        margins = p.grid.contentsMargins()
        return (
            self.toggle.height()
            + form
            + margins.top()
            + margins.bottom()
            + 4 * p.grid.verticalSpacing()
        )

    def restore_split(self) -> None:
        if self.toggle.isChecked():
            height = self.splitter.height() - self.splitter.handleWidth()
            bottom = self._height or self.default_height()
            self.splitter.setSizes([max(0, height - bottom), bottom])

    def reset_split(self) -> None:
        """Explicit layout reset also forgets the user's manual height."""
        self.settings.remove(_PANEL_HEIGHT)
        self._height = None
        self.restore_split()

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
            self.restore_split()
        else:
            if self.panel.isVisible() and self._height is None:
                self._height = self.splitter.sizes()[1]
            self.properties_area.hide()
            self.panel.setFixedHeight(self.toggle.height())
            self.splitter.setSizes([self.splitter.height(), self.toggle.height()])

    def show_versions(self, collection: CrossoverVersions) -> None:
        """Disambiguate repeated names using the model's assigned numbers."""
        signature = tuple((v.version_id, v.name, v.number) for v in collection.versions)
        if (
            getattr(self, "_version_rows", None) == signature
            and self.versions.currentData() == collection.active_version_id
        ):
            return
        self._version_rows = signature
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

    def apply_theme(self, theme: Theme) -> None:
        """Match both panes to the selected palette."""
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
        self.properties.apply_theme(theme)
