"""LoudspeakerStudio's single-window desktop workspace."""

from collections.abc import Callable
from html import escape

from PySide6.QtCore import QMetaObject, QObject, QSize, Qt, QTimer, Slot
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QCloseEvent,
    QIcon,
    QKeySequence,
    QPixmap,
    QResizeEvent,
    QShowEvent,
)
from PySide6.QtWidgets import (
    QApplication,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QToolBar,
    QToolButton,
    QWidget,
)

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import Capacitor, DriverElement, Inductor, Resistor

from .about import AboutDialog
from .appearance import (
    APP_NAME,
    DARK,
    HANDLE_WIDTH,
    ICON_SIZE,
    LIGHT,
    LOGO,
    PRODUCT,
    Theme,
    symbol,
    system_theme,
    title_font,
)
from .crossover import CrossoverWorkspace
from .diagram_workspace import DiagramWorkspace
from .drivers import DriversWorkspace
from .layout_picker import LayoutPicker
from .measurement_dialog import MeasurementDialog
from .preferences import Appearance, restore_window, save_window
from .project_actions import ProjectActions
from .results import ResultsController
from .workspace_sizes import SplitPreference


def _text_label() -> QLabel:
    """Let long user text shrink instead of forcing the entire window wider."""
    label = QLabel()
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    return label


class _ProjectName(QLabel):
    """Keep the full accessible project name while the toolbar shrinks."""

    def set_name(self, name: str) -> None:
        self.setAccessibleName(name)
        self.setToolTip(f"<p>{escape(name)}</p>")
        self.updateGeometry()
        self._fit()

    def sizeHint(self) -> QSize:
        size = super().sizeHint()
        size.setWidth(
            self.fontMetrics().horizontalAdvance(self.accessibleName())
            + self.contentsMargins().left()
            + self.contentsMargins().right()
        )
        return size

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._fit()

    def _fit(self) -> None:
        self.setText(
            self.fontMetrics().elidedText(
                self.accessibleName(),
                Qt.TextElideMode.ElideRight,
                self.contentsRect().width(),
            )
        )


class MainWindow(QMainWindow):
    """Project commands, presentation state and confirmation of destructive edits."""

    def __init__(self, session: ProjectSession | None = None) -> None:
        super().__init__()
        self.session = session or ProjectSession()
        self._initial_layout = True
        self.logo = QPixmap(str(LOGO))
        if self.logo.isNull():
            raise RuntimeError(f"Unable to load {APP_NAME} logo from {LOGO}")
        self.setWindowIcon(QIcon(self.logo))
        self._menus()
        self._header()
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setHandleWidth(HANDLE_WIDTH)
        self.crossover = CrossoverWorkspace(
            self.version_actions,
            self.properties_action,
            self.session,
            self.files.settings,
        )
        self.crossover.canvas.view.rejected.connect(
            lambda message: self.statusBar().showMessage(message, 8000)
        )
        self.crossover.versions.currentIndexChanged.connect(self._activate)
        self.diagrams = DiagramWorkspace(self.files.settings)
        self.diagrams.axes.add_menu(self.axis_menu)
        self.layout_picker = LayoutPicker(self.diagrams, self.layout_action)
        self.layout_entry = self.toolbar.insertWidget(
            self.new_entry, self.layout_picker
        )
        self.splitter.addWidget(self.crossover)
        self.splitter.addWidget(self.diagrams)
        self.pages = QStackedWidget()
        self.pages.addWidget(self.splitter)
        self.drivers = DriversWorkspace(self.session)
        settings = self.files.settings
        self.crossover_width = SplitPreference(
            self.splitter, settings, "crossover", (40, 60)
        )
        self.driver_columns = SplitPreference(
            self.drivers, settings, "drivers", (20, 35, 45)
        )
        self.measurement_rows = SplitPreference(
            self.drivers.measurements.splitter, settings, "measurements", (70, 30)
        )
        self.results = ResultsController(
            self.session,
            self.diagrams,
            self.crossover,
            self.drivers.measurements,
            settings,
        )
        self.session.on_change = self._refresh
        self.drivers.changed.connect(self._refresh)
        self.drivers.editor.rejected.connect(
            lambda message: self.statusBar().showMessage(message, 8000)
        )
        self.pages.addWidget(self.drivers)
        self._drivers_initialized = False
        self._crossover_initialized = False
        self.setCentralWidget(self.pages)

        self.state = QLabel()
        self.active = _text_label()
        self.counts = QLabel()
        self.statusBar().addWidget(self.state)
        self.statusBar().addWidget(self.active, 1)
        self.statusBar().addPermanentWidget(self.counts)
        # Reserve space for all three plot rows at larger system font sizes.
        line = self.fontMetrics().height()
        self.setMinimumSize(max(820, 46 * line), max(600, 35 * line))
        restore_window(self, settings)
        self.appearance = Appearance.restore(settings)
        self._theme: Theme
        self._sync_appearance()
        # Qt reports the scheme before it updates the platform palette.
        self._scheme_connection: QMetaObject.Connection | None = (
            QApplication.styleHints().colorSchemeChanged.connect(
                self._system_changed, Qt.ConnectionType.QueuedConnection
            )
        )
        self._refresh()
        if self.session.path is None and not self.session.project.drivers:
            self._navigate(self.drivers)

    def _action(self, title: str, callback: Callable[[], object]) -> QAction:
        action = QAction(title, self)
        action.triggered.connect(callback)
        return action

    def _menus(self) -> None:
        file = self.menuBar().addMenu("&File")
        self.new_action = self._action("New Project", self._new_project)
        self.new_action.setShortcut(QKeySequence.StandardKey.New)
        self.rename_action = self._action("Rename Project…", self._rename_project)
        file.addAction(self.new_action)
        self.open_action = self._action("Open Project…", lambda: self.files.open())
        self.open_action.setShortcut(QKeySequence.StandardKey.Open)
        file.addAction(self.open_action)
        self.recent_menu = file.addMenu("Open Recent")
        self.files = ProjectActions(
            self, self.session, self.recent_menu, self._finish_edits
        )
        file.addSeparator()
        self.save_action = self._action("Save Project", self.files.save)
        self.save_action.setShortcut(QKeySequence.StandardKey.Save)
        self.save_as_action = self._action(
            "Save Project As…", lambda: self.files.save(choose=True)
        )
        self.save_as_action.setShortcut(QKeySequence.StandardKey.SaveAs)
        file.addActions([self.save_action, self.save_as_action, self.rename_action])
        file.addSeparator()
        quit_action = self._action("Quit", self.close)
        quit_action.setMenuRole(QAction.MenuRole.QuitRole)
        quit_action.setShortcut(QKeySequence.StandardKey.Quit)
        file.addAction(quit_action)

        view = self.menuBar().addMenu("&View")
        self.properties_action = QAction("Component Properties", self)
        self.properties_action.setCheckable(True)
        self.properties_action.setChecked(True)
        view.addAction(self.properties_action)
        view.addAction(self._action("Reset Workspace Layout", self._reset_layout))
        self.layout_action = view.addAction("Diagram Layout")
        self.reset_diagrams = self._action(
            "Reset Diagram Layout", lambda: self.diagrams.reset_layout()
        )
        view.addAction(self.reset_diagrams)
        self.axis_menu = view.addMenu("Diagram Axes")
        view.addSeparator()
        self.appearance_menu = view.addMenu("Appearance")
        group = QActionGroup(self)
        self.system_action = self._action(
            "System Default", lambda: self._choose_appearance(Appearance.SYSTEM)
        )
        self.dark_action = self._action("Dark", lambda: self.apply_theme(DARK))
        self.light_action = self._action("Light", lambda: self.apply_theme(LIGHT))
        for action in (self.system_action, self.light_action, self.dark_action):
            action.setCheckable(True)
            group.addAction(action)
            self.appearance_menu.addAction(action)

        versions = self.menuBar().addMenu("V&ersion")
        self.delete_action = self._action("Delete Version…", self._delete)
        self.version_actions = [
            self._action(
                "Create Version", lambda: self._edit(self.session.create_version)
            ),
            self._action(
                "Duplicate Version", lambda: self._edit(self.session.duplicate_version)
            ),
            self._action("Rename Version…", self._rename_version),
            self.delete_action,
        ]
        versions.addActions(self.version_actions)
        about = self._action(f"About {APP_NAME}", self._about)
        about.setMenuRole(QAction.MenuRole.AboutRole)
        self.menuBar().addMenu("&Help").addAction(about)

    def _header(self) -> None:
        self.toolbar = QToolBar("Workspace", self)
        bar = self.toolbar
        bar.setMovable(False)
        bar.setFloatable(False)
        bar.setContextMenuPolicy(Qt.ContextMenuPolicy.PreventContextMenu)
        bar.setIconSize(QSize(ICON_SIZE, ICON_SIZE))
        self.addToolBar(bar)
        self.brand = QLabel()
        self.brand.setAccessibleName(APP_NAME)
        self.brand.setContentsMargins(9, 0, 12, 0)
        self.brand.setFont(title_font(brand=True))
        bar.addWidget(self.brand)
        bar.addSeparator()
        self.project_name = _ProjectName()
        self.project_name.setTextFormat(Qt.TextFormat.PlainText)
        self.project_name.setContentsMargins(10, 0, 3, 0)
        self.project_name.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred
        )
        # Allow long names to shrink before toolbar actions move into overflow.
        self.project_name.setMinimumWidth(self.project_name.fontMetrics().height() * 4)
        self.project_name.setMaximumWidth(360)
        bar.addWidget(self.project_name)
        bar.addAction(self.rename_action)
        bar.addSeparator()
        self.workspace = QToolButton()
        self.drivers_button = QToolButton()
        for button, label in (
            (self.drivers_button, "Drivers"),
            (self.workspace, "Crossover"),
        ):
            button.setText(label)
            button.setCheckable(True)
            button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            button.setFont(title_font())
            bar.addWidget(button)
        self.workspace.setChecked(True)
        self.workspace.clicked.connect(lambda: self._navigate(self.splitter))
        self.drivers_button.clicked.connect(lambda: self._navigate(self.drivers))
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        bar.addWidget(spacer)
        bar.addSeparator()
        new = QToolButton()
        new.setDefaultAction(self.new_action)
        new.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        new.setAutoRaise(True)
        self.new_entry: QAction = bar.addWidget(new)
        self.theme_action = self._action("Switch theme", self._toggle_theme)
        bar.addAction(self.theme_action)

    def showEvent(self, event: QShowEvent) -> None:
        """Allocate the initial split once, after Qt has laid out the window."""
        super().showEvent(event)
        if self._initial_layout:
            self._initial_layout = False
            QTimer.singleShot(0, self, self._initial_split)

    def _initial_split(self) -> None:
        if self.pages.currentWidget() is self.drivers:
            self.driver_columns.restore()
            self.measurement_rows.restore()
        else:
            self._crossover_initialized = True
            self._restore_split()

    def _restore_split(self) -> None:
        self.crossover_width.restore()
        self.crossover.restore_split()

    def _navigate(self, page: QWidget) -> None:
        self._finish_edits()
        first = page is self.splitter and not self._crossover_initialized
        self.workspace.setChecked(page is self.splitter)
        self.drivers_button.setChecked(page is self.drivers)
        self.layout_entry.setVisible(page is self.splitter)
        self.layout_action.setEnabled(page is self.splitter)
        self.properties_action.setEnabled(page is self.splitter)
        if page is self.drivers and not self._drivers_initialized:
            self.drivers.refresh()
            self.pages.setCurrentWidget(page)
            self.driver_columns.restore()
            self.measurement_rows.restore()
            self._drivers_initialized = True
        else:
            self.pages.setCurrentWidget(page)
            if page is self.splitter:
                self.crossover.canvas.view.setFocus()
            if first:
                self._crossover_initialized = True
                self._restore_split()

    def _reset_layout(self) -> None:
        if self.pages.currentWidget() is self.drivers:
            self.driver_columns.reset()
            self.measurement_rows.reset()
            return
        self.properties_action.setChecked(True)
        self.crossover.reset_split()
        self.crossover_width.reset()

    def _toggle_theme(self) -> None:
        self.apply_theme(LIGHT if self._theme == DARK else DARK)

    def apply_theme(self, theme: Theme) -> None:
        """Select an explicit theme, including from the toolbar shortcut."""
        self._choose_appearance(Appearance.LIGHT if theme == LIGHT else Appearance.DARK)

    def _choose_appearance(self, choice: Appearance) -> None:
        if self.appearance != choice:
            self.appearance = choice
            choice.save(self.files.settings)
        self._sync_appearance()

    @Slot()
    def _system_changed(self) -> None:
        if self._scheme_connection is not None and self.appearance == Appearance.SYSTEM:
            self._sync_appearance()

    def _sync_appearance(self) -> None:
        if self.appearance == Appearance.SYSTEM:
            self.system_action.setChecked(True)
            theme = system_theme()
        elif self.appearance == Appearance.LIGHT:
            self.light_action.setChecked(True)
            theme = LIGHT
        else:
            self.dark_action.setChecked(True)
            theme = DARK
        if getattr(self, "_theme", None) == theme:
            return
        self._theme = theme
        QApplication.setPalette(theme.palette())
        self.theme_action.setText(
            "Switch to light theme" if theme == DARK else "Switch to dark theme"
        )
        self.theme_action.setToolTip(self.theme_action.text())
        toggle = self.toolbar.widgetForAction(self.theme_action)
        if toggle:
            toggle.setAccessibleName(self.theme_action.text())
        self.theme_action.setIcon(symbol("light" if theme == DARK else "dark", theme))
        self.rename_action.setIcon(symbol("rename", theme))
        self.new_action.setIcon(symbol("project", theme))
        for action, name in zip(
            self.version_actions, ("new", "duplicate", "rename", "delete"), strict=True
        ):
            action.setIcon(symbol(name, theme))
        self.brand.setText(
            f'Loudspeaker<span style="color:{theme.wordmark}">Studio</span>'
        )
        self.toolbar.setStyleSheet(
            f"QToolBar {{background: {theme.background}; border: 0;"
            f"border-bottom: 1px solid {theme.border}; padding: 2px; spacing: 3px;}}"
            f"QToolBar::separator {{background: {theme.border}; width: 1px;"
            "margin: 6px 3px;}" + theme.button_style()
        )
        for button in (self.workspace, self.drivers_button):
            button.setStyleSheet(
                "QToolButton {padding: 6px 10px; border-bottom: 2px solid transparent;}"
                f"QToolButton:checked {{background: {theme.header};"
                f"border-bottom-color: {theme.accent};}}"
            )
        self.splitter.setStyleSheet(
            f"QSplitter::handle {{background: {theme.border}}}"
            f"QSplitter::handle:hover:enabled {{background: {theme.accent_hover}}}"
        )
        self.statusBar().setStyleSheet(
            f"QStatusBar {{border-top: 1px solid {theme.border};}}"
            "QStatusBar::item {border: none;}"
        )
        self.counts.setStyleSheet(f"color: {theme.muted}; padding: 2px 6px")
        self.crossover.apply_theme(theme)
        self.diagrams.apply_theme(theme)
        self.layout_picker.apply_theme(theme)
        self.drivers.apply_theme(theme)
        for about in self.findChildren(AboutDialog):
            about.apply_theme(theme)
        for importer in self.findChildren(MeasurementDialog):
            importer.apply_theme(theme)

    def _finish_edits(self) -> None:
        self.drivers.editor.finish()
        self.crossover.properties.finish()

    def _refresh(self) -> None:
        project = self.session.project
        version = project.active_version
        if self.results.model is not self.session.simulation:
            self.drivers.refresh()
            self.drivers.measurements.tabs.setCurrentIndex(0)
            self._navigate(self.splitter if self.session.path else self.drivers)
        elif (
            self.pages.currentWidget() is self.splitter
            and self.drivers.list.count() != len(project.drivers)
        ):
            self.drivers.refresh()
        path = self.session.path
        filename = f" — {path.name}" if path else ""
        self.setWindowTitle(f"{project.name}{filename}[*] — {PRODUCT}")
        self.setWindowModified(self.session.modified)
        self.project_name.set_name(project.name)
        self.crossover.show_versions(project.crossover_versions)
        self.crossover.canvas.display(
            project, reset=self.results.model is not self.session.simulation
        )
        if path is not None and not self.session.modified:
            self.crossover.canvas.capture_saved_views()
        self.results.refresh()
        self.delete_action.setEnabled(len(project.crossover_versions.versions) > 1)
        self.state.setText(
            "Unsaved changes"
            if self.session.modified
            else "Saved"
            if path
            else "New project"
        )
        selected = self.crossover.versions.currentText()
        self.active.setText(f"  ·  {selected}")
        # Count placements in the complete design, including disconnected parts.
        parts = version.circuit.components
        drivers = sum(isinstance(c, DriverElement) for c in parts)
        passives = sum(isinstance(c, (Resistor, Capacitor, Inductor)) for c in parts)
        self.counts.setText(f"Drivers  {drivers}     ·     Components  {passives}")

    def _edit(self, operation: Callable[[], None]) -> None:
        try:
            operation()
        except (ValueError, KeyError) as error:
            self._refresh()
            QMessageBox.warning(self, "Change rejected", str(error))
            return
        self._refresh()

    def _activate(self, index: int) -> None:
        if index >= 0:
            version_id = self.crossover.versions.itemData(index)
            self._edit(lambda: self.session.activate_version(version_id))

    def _rename(self, kind: str, current: str, apply: Callable[[str], None]) -> None:
        name, ok = QInputDialog.getText(
            self, f"Rename {kind}", f"{kind} name", text=current
        )
        if ok:
            self._edit(lambda: apply(name))

    def _rename_project(self) -> None:
        self._rename("Project", self.session.project.name, self.session.rename_project)

    def _rename_version(self) -> None:
        self._rename(
            "Version",
            self.session.project.active_version.name,
            self.session.rename_version,
        )

    def _confirm(
        self, title: str, text: str, button: QMessageBox.StandardButton
    ) -> bool:
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setText(text)
        box.setInformativeText("This action cannot be undone.")
        box.setStandardButtons(button | QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(QMessageBox.StandardButton.Cancel)
        confirmed = box.exec() == button
        box.deleteLater()
        return confirmed

    def _delete(self) -> None:
        active = self.session.project.active_version
        if self._confirm(
            "Delete Version",
            f"Delete “{active.name}” (#{active.number})?",
            QMessageBox.StandardButton.Yes,
        ):
            self._edit(self.session.delete_version)

    def _new_project(self) -> None:
        if self.files.approve():
            self.session.new_project()

    def closeEvent(self, event: QCloseEvent) -> None:
        """Protect unsaved edits for window close and Quit alike."""
        if self.files.approve():
            self.crossover.canvas.remember_view()
            save_window(self, self.files.settings)
            self.results.shutdown()
            if self._scheme_connection is not None:
                QObject.disconnect(self._scheme_connection)
                self._scheme_connection = None
            if self.session.on_change == self._refresh:
                self.session.on_change = None
            event.accept()
        else:
            event.ignore()

    def _about(self) -> None:
        dialog = AboutDialog(self, self.logo, self._theme)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.open()
