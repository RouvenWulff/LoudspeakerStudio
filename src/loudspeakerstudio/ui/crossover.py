"""Crossover selection and the schematic and properties surfaces."""

from html import escape

from PySide6.QtCore import QSettings, QSignalBlocker, QSize, Qt
from PySide6.QtGui import QAction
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
from .sensitivity_table import SensitivityTable

_PANEL_HEIGHT = "schematic/propertiesHeight"
_MIN_PROPERTIES_HEIGHT = 96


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
        self.versions = Dropdown()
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
        tabs = QHBoxLayout()
        tabs.setSpacing(0)
        self.toggle = QPushButton()
        self.toggle.setAccessibleName(properties_action.text())
        self.toggle.setFixedWidth(header_height())
        self.toggle.setCheckable(True)
        self.toggle.setFont(title_font())
        self.toggle.setFixedHeight(header_height())
        self.toggle.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.toggle.toggled.connect(properties_action.setChecked)
        tabs.addWidget(self.toggle)
        self.properties_tab = QPushButton("Properties")
        self.sensitivity_tab = QPushButton("Sensitivity")
        for page in (self.properties_tab, self.sensitivity_tab):
            page.setCheckable(True)
            page.setAutoExclusive(True)
            page.setFont(title_font())
            page.setFixedHeight(header_height())
            page.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            tabs.addWidget(page, 1)
        self.properties_tab.setChecked(True)
        self.properties_tab.clicked.connect(self.show_properties)
        self.sensitivity_tab.clicked.connect(self.show_sensitivity)
        panel_layout.addLayout(tabs)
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
        self.sensitivity = SensitivityTable(self.canvas, session)
        panel_layout.addWidget(self.sensitivity, 1)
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
        """Reserve seven normal rows, including coil construction, at any font."""
        p = self.properties
        row = max(p.nominal.sizeHint().height(), p.plus.height())
        form = 4 * row + 3 * p.tolerance.sizeHint().height()
        margins = p.grid.contentsMargins()
        return (
            self.toggle.height()
            + form
            + margins.top()
            + margins.bottom()
            + 6 * p.grid.verticalSpacing()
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
        self.show_properties()
        self.restore_split()

    def show_sensitivity(self) -> None:
        self.sensitivity_tab.setChecked(True)
        self._switch_page()

    def show_properties(self) -> None:
        self.properties_tab.setChecked(True)
        self._switch_page()

    def _switch_page(self) -> None:
        if self.toggle.isChecked():
            self._sync_page()
        else:
            self.toggle.setChecked(True)

    def _sync_page(self) -> None:
        expanded = self.toggle.isChecked()
        analysis = expanded and self.sensitivity_tab.isChecked()
        self.properties_area.setVisible(expanded and not analysis)
        self.sensitivity.setVisible(analysis)
        self.sensitivity.activate(analysis)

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
            self._sync_page()
            self.restore_split()
        else:
            if self.panel.isVisible() and self._height is None:
                self._height = self.splitter.sizes()[1]
            self._sync_page()
            self.panel.setFixedHeight(self.toggle.height())
            self.splitter.setSizes([self.splitter.height(), self.toggle.height()])

    def show_versions(self, collection: CrossoverVersions) -> None:
        """Disambiguate repeated names using the model's assigned numbers."""
        signature = tuple((v.version_id, v.name, v.number) for v in collection.versions)
        if (
            getattr(self, "_version_rows", None) == signature
            and self.versions.currentData() == collection.active_version_id
        ):
            self._version_tooltip()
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
        self._version_tooltip()

    def _version_tooltip(self) -> None:
        self.versions.setToolTip(
            f"<p>Active crossover version: {escape(self.versions.currentText())}</p>"
        )

    def apply_theme(self, theme: Theme) -> None:
        """Match both panes to the selected palette."""
        self.theme = theme
        self.controls.setStyleSheet(theme.button_style())
        self.toggle.setIcon(
            symbol("down" if self.toggle.isChecked() else "right", theme)
        )
        style = (
            f"QPushButton {{background: {theme.header};"
            f"color: {theme.text}; border: 1px solid transparent;"
            f"border-bottom-color: {theme.border};}}"
            f"QPushButton:hover {{background: {theme.hover};}}"
            f"QPushButton:pressed {{background: {theme.border};}}"
            f"QPushButton:focus {{border-color: {theme.accent};}}"
            f"QPushButton:focus:hover {{border-color: {theme.accent_hover};}}"
        )
        self.toggle.setStyleSheet(style)
        for page in (self.properties_tab, self.sensitivity_tab):
            page.setStyleSheet(
                style
                + f"QPushButton:checked {{border-bottom: 2px solid {theme.accent};}}"
            )
        self.sensitivity.apply_theme(theme)
        self.canvas.apply_theme(theme)
        self.properties.apply_theme(theme)
