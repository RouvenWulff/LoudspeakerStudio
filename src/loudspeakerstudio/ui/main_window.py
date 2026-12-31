"""LoudspeakerStudio's single-window desktop workspace."""

import sys
from collections.abc import Callable
from dataclasses import replace
from html import escape
from pathlib import Path
from uuid import UUID, uuid4

from PySide6.QtCore import (
    QMetaObject,
    QObject,
    QSettings,
    QSignalBlocker,
    QSize,
    Qt,
    QTimer,
    Slot,
)
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QCloseEvent,
    QKeySequence,
    QPixmap,
    QResizeEvent,
    QShowEvent,
)
from PySide6.QtWidgets import (
    QApplication,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QTabBar,
    QTextEdit,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.application.extension import target as extension_target
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import (
    Capacitor,
    DriverDefinition,
    DriverElement,
    Inductor,
    Resistor,
)
from loudspeakerstudio.models.enclosure import Principle, Role
from loudspeakerstudio.persistence import PersistenceError
from loudspeakerstudio.persistence.library import Library

from . import support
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
    application_icon,
    symbol,
    system_theme,
    title_font,
)
from .comparison_controls import ComparisonControls
from .crossover import CrossoverWorkspace
from .diagram_workspace import DiagramWorkspace
from .driver_images import thumbnail
from .driver_measurements import tab_style
from .drivers import DriversWorkspace
from .dropdown import Dropdown
from .enclosure import EnclosureWorkspace
from .layout_picker import LayoutPicker
from .library import DriverLibrary, database_path
from .measurement_dialog import MeasurementDialog
from .numeric_edit import NumericDraft
from .preferences import Appearance, restore_window, save_window
from .project_actions import ProjectActions
from .recovery import Recovery
from .results import ResultsController
from .updates import UpdateDialog
from .workspace_sizes import DriverColumns, MeasurementRows, SplitPreference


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

    def minimumSizeHint(self) -> QSize:
        return QSize(self.minimumWidth(), self.sizeHint().height())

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

    def __init__(
        self,
        session: ProjectSession | None = None,
        *,
        settings: QSettings | None = None,
        library_path: Path | None = None,
    ) -> None:
        super().__init__()
        self.session = session or ProjectSession()
        self.library_path = library_path
        self.library: DriverLibrary | None = None
        self.recovery: Recovery | None = None
        self._initial_layout = True
        self._ref: object = None
        self.logo = QPixmap(str(LOGO))
        if self.logo.isNull():
            raise RuntimeError(f"Unable to load {APP_NAME} logo from {LOGO}")
        self.setWindowIcon(application_icon())
        self._menus(settings)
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
        for editor in self.crossover.properties.findChildren(NumericDraft):
            editor.history_changed.connect(self._edit_actions)
        self.diagrams = DiagramWorkspace(self.files.settings)
        self.diagrams.axes.add_menu(self.axis_menu)
        self.layout_picker = LayoutPicker(self.diagrams, self.layout_action)
        self.layout_entry = self.toolbar.insertWidget(
            self.new_entry, self.layout_picker
        )
        self.group_separator = self.toolbar.insertSeparator(self.new_entry)
        self.splitter.addWidget(self.crossover)
        self.splitter.addWidget(self.diagrams)
        self.pages = QStackedWidget()
        self.pages.addWidget(self.splitter)
        self.drivers = DriversWorkspace(self.session)
        self.drivers.from_library.clicked.connect(self._library)
        self.drivers.to_library.clicked.connect(self._save_to_library)
        settings = self.files.settings
        self.drivers.measurements.response.remember_spl(
            settings, "measurements/project/spl"
        )
        self.crossover_width = SplitPreference(
            self.splitter, settings, "crossover", (40, 60)
        )
        self.driver_columns = DriverColumns(self.drivers, settings)
        self.measurement_rows = MeasurementRows(
            self.drivers.measurements.splitter, settings
        )
        self.results = ResultsController(
            self.session,
            self.diagrams,
            self.crossover,
            self.drivers.measurements,
            settings,
        )
        self.compare_controls = ComparisonControls(self)
        self.compare_entry = self.toolbar.insertWidget(
            self.layout_entry, self.compare_controls
        )
        self.session.confirm_clear = self._confirm_clear
        self._source_ids: tuple[object, ...] = ()
        self._sync_library_sources()
        self.session.on_change = self._refresh
        app = QApplication.instance()
        assert isinstance(app, QApplication)
        self._focus_connection = app.focusChanged.connect(self._focus_changed)
        self.drivers.editor.rejected.connect(
            lambda message: self.statusBar().showMessage(message, 8000)
        )
        self.pages.addWidget(self.drivers)
        self.enclosure = EnclosureWorkspace(self.session, settings)
        self.crossover.properties.extension.navigate.connect(self._open_extension)
        self.pages.addWidget(self.enclosure)
        for plots in self.enclosure.pages:
            plots.layout_changed.connect(self.layout_picker.sync)
        self.enclosure.library_path = self.library_path
        self.enclosure.library_saved.connect(self._refresh_library)
        self.enclosure.selection_changed.connect(self._workspace_status)
        self._project_target: UUID | None = None
        self.enclosure.tabs.currentChanged.connect(
            lambda: self._diagram_context(self.pages.currentWidget())
        )
        self.enclosure.library_requested.connect(self._choose_for_chamber)
        self.enclosure.parameters_requested.connect(self._driver_parameters)
        self.enclosure.history_changed.connect(self._edit_actions)
        self._library_target: tuple[UUID, UUID, Role, bool] | None = None
        self._crossover_initialized = False
        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.driver_tabs = QTabBar()
        self.driver_tabs.setDocumentMode(True)
        self.driver_tabs.setDrawBase(False)
        self.driver_tabs.setExpanding(False)
        self.driver_tabs.addTab("Project Drivers")
        self.driver_tabs.addTab("Driver Library")
        self.driver_tabs.currentChanged.connect(self._driver_tab)
        self.driver_tabs.hide()
        layout.addWidget(self.driver_tabs)
        layout.addWidget(self.pages, 1)
        self.setCentralWidget(central)

        self.state = QLabel()
        self.active = _text_label()
        self.counts = QLabel()
        self.statusBar().addWidget(self.state)
        self.statusBar().addWidget(self.active, 1)
        self.assignment_warning = QToolButton()
        self.assignment_warning.setText("Review assignments…")
        self.assignment_warning.clicked.connect(self._review_assignments)
        self.statusBar().addPermanentWidget(self.assignment_warning)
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

    def export_graphics(self, source: QWidget | None = None) -> None:
        """Use the invoking view, or the full crossover options from File."""
        from .graphics_dialog import GraphicsDialog

        GraphicsDialog(self, source).open()

    def export_bill(self) -> None:
        """Use the active crossover of this window's session."""
        from .bom_dialog import BillDialog

        BillDialog(self).open()

    def _menus(self, settings: QSettings | None) -> None:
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
            self, self.session, self.recent_menu, self._finish_edits, settings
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
        self.graphics_action = self._action(
            "Export Graphics…", lambda: self.export_graphics()
        )
        self.bom_action = self._action("Export Bill of Materials…", self.export_bill)
        file.addActions([self.graphics_action, self.bom_action])
        file.addSeparator()
        quit_action = self._action("Quit", self.close)
        quit_action.setMenuRole(QAction.MenuRole.QuitRole)
        quit_action.setShortcut(QKeySequence.StandardKey.Quit)
        file.addAction(quit_action)

        edit = self.menuBar().addMenu("&Edit")
        self.undo_action = self._action("Undo", lambda: self._history(False))
        self.redo_action = self._action("Redo", lambda: self._history(True))
        self.undo_action.setShortcuts(QKeySequence.StandardKey.Undo)
        redo = QKeySequence.keyBindings(QKeySequence.StandardKey.Redo)
        for shortcut in (
            ("Ctrl+Shift+Z",)
            if sys.platform == "darwin"
            else ("Ctrl+Shift+Z", "Ctrl+Y")
        ):
            if QKeySequence(shortcut) not in redo:
                redo.append(QKeySequence(shortcut))
        self.redo_action.setShortcuts(redo)
        edit.addActions([self.undo_action, self.redo_action])
        view = self.menuBar().addMenu("&View")
        self.properties_action = QAction("Component Properties", self)
        self.properties_action.setCheckable(True)
        self.properties_action.setChecked(True)
        view.addAction(self.properties_action)
        view.addAction(self._action("Reset Workspace Layout", self._reset_layout))
        self.layout_action = view.addAction("Diagram Layout")
        self.reset_diagrams = self._action(
            "Reset Diagram Layout", lambda: self.layout_picker.diagrams.reset_layout()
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
        help_menu = self.menuBar().addMenu("&Help")
        help_menu.addAction(about)
        help_menu.addAction(
            self._action("Check for Updates…", lambda: UpdateDialog(self).open())
        )
        help_menu.addAction(
            self._action("Copy System Information", support.copy_system_info)
        )
        help_menu.addAction(
            self._action("Open Diagnostics Folder", lambda: support.show_folder(self))
        )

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
        self.brand.setContentsMargins(5, 0, 6, 0)
        self.brand.setFont(title_font(brand=True))
        bar.addWidget(self.brand)
        bar.addSeparator()
        self.project_name = _ProjectName()
        self.project_name.setTextFormat(Qt.TextFormat.PlainText)
        self.project_name.setContentsMargins(5, 0, 2, 0)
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
        self.enclosure_button = QToolButton()
        self.enclosure_button.clicked.connect(lambda: self._navigate(self.enclosure))
        for button, label in (
            (self.drivers_button, "Drivers"),
            (self.enclosure_button, "Enclosure"),
            (self.workspace, "Crossover"),
        ):
            button.setText(label)
            button.setCheckable(True)
            button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            button.setFont(title_font())
            bar.addWidget(button)
        self.workspace.setChecked(True)
        self.workspace.clicked.connect(lambda: self._navigate(self.splitter))
        self.drivers_button.clicked.connect(
            lambda: self._driver_tab(self.driver_tabs.currentIndex())
        )
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        bar.addWidget(spacer)
        new = QToolButton()
        self.new_button = new
        new.setAccessibleName("New Project")
        new.setDefaultAction(self.new_action)
        new.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        new.setAutoRaise(True)
        self.new_entry: QAction = bar.addWidget(new)
        self.theme_action = self._action("Switch theme", self._toggle_theme)
        bar.addAction(self.theme_action)

    def _confirm_clear(self) -> bool:
        button = QMessageBox.StandardButton
        return (
            QMessageBox.question(
                self,
                "Reference active",
                "Continue and remove the temporary reference? "
                "Switching versions keeps your current edits.",
                button.Yes | button.Cancel,
                button.Cancel,
            )
            == button.Yes
        )

    def _focus_changed(self, previous: QWidget | None, current: QWidget | None) -> None:
        self.session.end_gesture()
        self._edit_actions()

    def _local_history(self) -> bool:
        focus = QApplication.focusWidget()
        if isinstance(focus, NumericDraft):
            return not focus.project_history
        return isinstance(focus, (QLineEdit, QTextEdit, QPlainTextEdit))

    def _edit_actions(self) -> None:
        local = self._local_history() or (
            self.library is not None and self.pages.currentWidget() is self.library
        )
        history = self.session.history
        for action, label, entries in (
            (self.undo_action, "Undo", history.past),
            (self.redo_action, "Redo", history.future),
        ):
            action.setText(label + " " + entries[-1].label if entries else label)
            action.setEnabled(bool(entries) and not local)

    def _history(self, redo: bool) -> None:
        if self._local_history():
            return
        self.crossover.canvas.view.cancel()
        selected = self.drivers.editor.driver_id
        self.session.undo(redo)
        self.drivers.refresh(selected)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if hasattr(self, "compare_controls"):
            self._fit_toolbar()

    def _navigation_style(self, *, force: bool = False) -> None:
        compact = self.width() < max(960, self.fontMetrics().height() * 60)
        if not force and getattr(self, "_compact_header", None) == compact:
            return
        self._compact_header = compact
        theme = self._theme
        gap, pad = (1, 2) if compact else (3, 7)
        self.project_name.setMinimumWidth(
            self.fontMetrics().height() * (2 if compact else 4)
        )
        self.toolbar.setStyleSheet(
            f"QToolBar {{background: {theme.background}; border: 0;"
            f"border-bottom: 1px solid {theme.border}; padding:2px;spacing:{gap}px;}}"
            f"QToolBar::separator {{background: {theme.border}; width: 1px;"
            "margin: 6px 3px;}" + theme.button_style()
        )
        for button in (self.workspace, self.drivers_button, self.enclosure_button):
            button.setStyleSheet(
                f"QToolButton {{padding: 6px {pad}px;"
                "border-bottom: 2px solid transparent;}"
                f"QToolButton:checked {{background: {theme.header};"
                f"border-bottom-color: {theme.accent};}}"
            )

    def _fit_toolbar(self) -> None:
        if hasattr(self, "_theme"):
            self._navigation_style()
        style = Qt.ToolButtonStyle
        controls = self.compare_controls.buttons
        buttons = [self.new_button, self.layout_picker, *controls]
        fixed = 0
        for action in self.toolbar.actions():
            w = self.toolbar.widgetForAction(action)
            if (
                action.isVisible()
                and w
                and w
                not in [
                    self.compare_controls,
                    self.project_name,
                    *buttons,
                ]
            ):
                fixed += w.sizeHint().width()
        free = self.width() - fixed - self.project_name.minimumWidth() - 90
        # Reserve both reference commands even when only Set Reference is shown.
        free -= sum(
            max(32, b.iconSize().width() + 16) for b in buttons if b is not controls[1]
        )
        for group in (
            [controls[0]],
            controls[1:],
            [self.layout_picker],
            [self.new_button],
        ):
            cost = sum(
                b.fontMetrics().horizontalAdvance(b.text()) + 8
                for b in group
                if b is not controls[1]
            )
            show = cost <= free
            if show:
                free -= cost
            for b in group:
                b.setToolButtonStyle(
                    style.ToolButtonTextBesideIcon if show else style.ToolButtonIconOnly
                )

    def showEvent(self, event: QShowEvent) -> None:
        """Allocate the initial split once, after Qt has laid out the window."""
        super().showEvent(event)
        if self._initial_layout:
            self._initial_layout = False
            QTimer.singleShot(0, self, self._initial_split)

    def _initial_split(self) -> None:
        if self.pages.currentWidget() is self.splitter:
            self._crossover_initialized = True
            self._restore_split()

    def _restore_split(self) -> None:
        self.crossover_width.restore()
        self.crossover.restore_split()

    def _driver_tab(self, index: int) -> None:
        if index == 1:
            self._library()
        else:
            self._navigate(self.drivers)

    def _refresh_library(self) -> None:
        if self.library and not self.library.dirty:
            self.library.reload(self.library.entry.id if self.library.entry else None)

    def _library(self) -> None:
        """Open the per-user database only on explicit demand."""
        self._finish_edits()
        if self.library is None:
            try:
                store = Library(self.library_path or database_path(), thumbnail)
                self.library = DriverLibrary(
                    store,
                    self._theme,
                    project_available=True,
                    columns=self.driver_columns,
                )
            except PersistenceError as exc:
                with QSignalBlocker(self.driver_tabs):
                    self.driver_tabs.setCurrentIndex(0)
                QMessageBox.warning(self, "Driver Library", str(exc))
                return
            self.library.measurements.response.remember_spl(
                self.files.settings, "measurements/library/spl"
            )
            self.library.compare.response.remember_spl(
                self.files.settings, "measurements/comparison/spl"
            )
            self.measurement_rows.share(self.library.measurements.splitter)
            self.library.requested.connect(self._from_library)
            self.pages.addWidget(self.library)
            if store.last_backup:
                QMessageBox.information(
                    self,
                    "Driver Library",
                    f"Your library was upgraded. Recovery backup:\n{store.last_backup}",
                )
        self._navigate(self.library)

    def import_document(self, path: Path) -> None:
        """Use the ordinary import safeguards for an explicitly opened document."""
        whole = path.suffix.lower() == ".lssl"
        if not whole:
            button = QMessageBox.StandardButton
            if (
                QMessageBox.question(
                    self,
                    "Import Driver",
                    f"<p>Add “{escape(path.name)}” to your personal library?</p>",
                    button.Yes | button.Cancel,
                    button.Cancel,
                )
                != button.Yes
            ):
                return
        self._library()
        if self.library is not None:
            self.library.exchange(True, whole, selected=path)

    def _driver_parameters(self, uid: UUID) -> None:
        self._navigate(self.drivers)
        self.drivers.refresh(uid)
        self.drivers.editor.mounting.setChecked(True)
        field = self.drivers.editor.fields.get("diameter_m")
        if field:
            self.drivers.editor.ensureWidgetVisible(field)
            field.setFocus()

    def _choose_for_chamber(self, role: Role, back: bool = False) -> None:
        project = self.session.project
        chamber = project.enclosures.chamber
        if chamber is None or (
            role == Role.RADIATOR
            and chamber.principle != Principle.PASSIVE
            and not self.enclosure.components.tools.choosing
        ):
            return
        self._library()
        if self.library and self.pages.currentWidget() is self.library:
            self._library_target = project.project_id, chamber.id, role, back
            variant = project.enclosures.variant
            assert variant
            self.library.set_assignment_role(role, variant.name)

    def _choose_project_driver(self) -> None:
        self._library()
        if self.library and self.pages.currentWidget() is self.library:
            self._project_target = self.session.project.project_id
            self.library.set_assignment_role(Role.DRIVER, "Project")
            self.library.add.setText("Add to Project")

    def _sync_library_sources(self) -> None:
        """Keep local provenance across reopen without changing portable files."""
        project = self.session.project
        ids = tuple((d.driver_id, d.definition.definition_id) for d in project.drivers)
        key = (self.session.simulation, project.project_id, ids)
        if key == self._source_ids:
            return
        self._source_ids = key
        sources = self.session.library_sources
        settings = self.files.settings
        for uid, definition in ids:
            path = f"librarySources/{project.project_id}/{uid}/{definition}"
            if uid in sources:
                if settings.value(path) != str(sources[uid]):
                    settings.setValue(path, str(sources[uid]))
            elif settings.contains(path):
                try:
                    sources[uid] = UUID(str(settings.value(path)))
                except ValueError:
                    settings.remove(path)

    def _from_library(self, definition: DriverDefinition) -> None:
        target = self._project_target, self._library_target
        if target == (None, None):
            entry = self.library.entry if self.library else None
            try:
                uid = self.session.add_from_library(
                    definition,
                    source_key=entry.key
                    if entry and entry.id == definition.definition_id
                    else None,
                )
            except ValueError as exc:
                QMessageBox.warning(self, "Driver Library", str(exc))
                return
            self.drivers.refresh(uid)
            self._navigate(self.drivers)
            return
        project = self.session.project
        matches = [
            d
            for d in project.drivers
            if d.definition.passive == definition.passive
            and self.session.library_sources.get(d.driver_id)
            == definition.definition_id
        ]
        if len(matches) < 2:
            self._use_library_driver(
                definition, matches[0].driver_id if matches else None
            )
            return
        library = self.library
        if library is None:
            return
        menu = QMenu(library.add)
        menu.setObjectName("chooseProjectCopy")
        menu.addSection("Use project driver")
        for i, driver in enumerate(matches, 1):
            action = menu.addAction(f"{i} · {driver.name.replace('&', '&&')}")
            action.setData(driver.driver_id)

        def choose(action: QAction) -> None:
            if (
                self.pages.currentWidget() is library
                and project is self.session.project
                and target == (self._project_target, self._library_target)
                and library.draft.definition_id == definition.definition_id
            ):
                self._use_library_driver(definition, action.data())

        menu.triggered.connect(choose)
        menu.aboutToHide.connect(menu.deleteLater)
        menu.popup(library.add.mapToGlobal(library.add.rect().bottomLeft()))

    def _use_library_driver(
        self, definition: DriverDefinition, existing: UUID | None
    ) -> None:
        if self._project_target is not None:
            if (
                definition.passive
                or self._project_target != self.session.project.project_id
            ):
                QMessageBox.warning(
                    self, "Driver Library", "Select an active driver for this project."
                )
                return
            try:
                uid = existing or self.session.add_from_library(definition)
            except ValueError as exc:
                QMessageBox.warning(self, "Driver Library", str(exc))
                return
            self._navigate(self.enclosure)
            self.enclosure.select_driver(uid)
            return
        if self._library_target is not None:
            project_id, chamber_id, role, back = self._library_target
            project = self.session.project
            chamber = project.enclosures.chamber
            if (
                project.project_id != project_id
                or chamber is None
                or chamber.id != chamber_id
            ):
                QMessageBox.warning(
                    self, "Driver Library", "Select the target enclosure again."
                )
                return
            if Role.for_classification(definition.classification) != role:
                return
            if existing:
                if not self.enclosure.assign_existing(existing, role, back=back):
                    return
            elif not self.enclosure.create_copy(
                definition, role, "Add from Library", from_library=True, back=back
            ):
                return
            self.drivers.refresh(self.drivers.editor.driver_id)
            self._navigate(self.enclosure)
            return

    def _save_to_library(self) -> None:
        editor = self.drivers.editor
        editor.finish()
        uid = editor.driver_id
        if uid is None:
            return
        d = self.session.project.get_driver(uid).definition
        self._library()
        if self.library and self.library.approve():
            exported = replace(d, definition_id=uuid4())
            self.library.append(exported)
            if self.library.draft.definition_id == exported.definition_id:
                self.session.library_sources.setdefault(uid, exported.definition_id)
                self._source_ids = ()
                self._sync_library_sources()

    def _diagram_context(self, page: QWidget | None) -> None:
        simulation = page is self.enclosure
        charts = simulation or page is self.splitter
        target = self.enclosure.graphs if simulation else self.diagrams
        if self.layout_picker.diagrams is not target:
            self.layout_picker.popup.close()
            self.layout_picker.diagrams = target
            self.layout_picker.sync()
        self.group_separator.setVisible(charts)
        self.layout_entry.setVisible(charts)
        self.compare_entry.setVisible(page is self.splitter)
        self.layout_action.setEnabled(charts)
        self.reset_diagrams.setEnabled(True)
        self.axis_menu.setEnabled(page is not self.enclosure)
        self._fit_toolbar()

    def _open_extension(self) -> None:
        editor = self.crossover.properties.extension
        link = editor.link
        designs = self.session.project.enclosures
        variant = next((v for v in designs.variants if v.id == link.design), None)
        chamber = extension_target(self.session.project, link)
        if variant and (chamber or not variant.chambers):
            self.session.select_enclosure(variant.id)
            if chamber:
                self.session.select_enclosure(chamber.id, chamber=True)
        if variant:
            self.enclosure.tabs.setCurrentIndex(0 if variant.acoustic else 1)
        self._navigate(self.enclosure)
        if chamber and chamber.drivers:
            driver = chamber.drivers[0].driver_id
            assert link.design
            self.enclosure.selection.last[driver] = link.design
            self.enclosure.select_driver(driver)

    def _navigate(self, page: QWidget) -> None:
        if (
            self.library
            and self.pages.currentWidget() is self.library
            and page is not self.library
            and not self.library.approve()
        ):
            with QSignalBlocker(self.driver_tabs):
                self.driver_tabs.setCurrentIndex(1)
            self.workspace.setChecked(False)
            self.enclosure_button.setChecked(False)
            self.drivers_button.setChecked(True)
            return
        if self.library and page is not self.library:
            self._project_target = None
            self._library_target = None
            self.library.set_assignment_role(None)
        drivers = page is self.drivers or page is self.library
        self.driver_tabs.setVisible(drivers)
        if drivers:
            with QSignalBlocker(self.driver_tabs):
                self.driver_tabs.setCurrentIndex(int(page is self.library))
        self._finish_edits()
        self.results.set_active(page is self.splitter, retain=page is self.enclosure)
        first = page is self.splitter and not self._crossover_initialized
        self.workspace.setChecked(page is self.splitter)
        self.drivers_button.setChecked(drivers)
        self.enclosure_button.setChecked(page is self.enclosure)
        self._diagram_context(page)
        self.properties_action.setEnabled(page is self.splitter)
        if page is self.drivers:
            self.drivers.refresh(self.drivers.editor.driver_id)
            self.pages.setCurrentWidget(page)
        else:
            self.pages.setCurrentWidget(page)
            if page is self.splitter:
                self.crossover.canvas.view.setFocus()
            if first:
                self._crossover_initialized = True
                self._restore_split()

        if page is self.enclosure:
            self.enclosure.refresh()
            self.enclosure.panes.restore()
            if self.enclosure.tabs.currentIndex() == 2:
                self.enclosure.resonances.browser.tree.setFocus()
            elif self.enclosure.create_button.isVisible():
                self.enclosure.create_button.setFocus()
            else:
                (
                    self.enclosure.design_box
                    if self.enclosure.tabs.currentIndex()
                    else self.enclosure.browser.tree
                ).setFocus()
        self._workspace_status()
        self._edit_actions()

    def _reset_layout(self) -> None:
        if self.pages.currentWidget() is self.enclosure:
            self.enclosure.panes.reset()
            return
        if self.library and self.pages.currentWidget() is self.library:
            self.library.reset_layout()
            self.measurement_rows.reset()
            return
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
        self.driver_tabs.setStyleSheet(
            tab_style(theme) + f"QTabBar {{background:{theme.header}}}"
        )
        for action, name in zip(
            self.version_actions, ("new", "duplicate", "rename", "delete"), strict=True
        ):
            action.setIcon(symbol(name, theme))
        self.brand.setText(
            f'Loudspeaker<span style="color:{theme.wordmark}">Studio</span>'
        )
        self._navigation_style(force=True)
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
        self.compare_controls.sync(theme)
        self._fit_toolbar()
        self.drivers.apply_theme(theme)
        self.enclosure.apply_theme(theme)
        if self.library:
            self.library.apply_theme(theme)
        for dropdown in self.findChildren(Dropdown):
            dropdown.apply_theme(theme)
        for about in self.findChildren(AboutDialog):
            about.apply_theme(theme)
        for importer in self.findChildren(MeasurementDialog):
            importer.apply_theme(theme)

    def _finish_edits(self) -> None:
        self.enclosure.finish()
        self.drivers.editor.finish()
        self.crossover.properties.finish()
        self.crossover.sensitivity.finish()

    def _review_assignments(self) -> None:
        issues = self.session.project.assignment_conflicts
        dialog = QMessageBox(self)
        dialog.setWindowTitle("Incompatible assignments")
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setText(
            "Passive radiators cannot be electrically driven. "
            "Saved assignments are unchanged."
        )
        dialog.setInformativeText(
            "Reassign the listed symbols in Crossover or correct the "
            "classification in Project Drivers. "
            "Clear unused polarity entries there after reassignment. "
            "Unassign mismatched enclosure instances "
            "and add them again. Select Passive Radiator to see inactive instances.\n\n"
            + "\n".join(i.label for i in issues)
        )
        dialog.exec()
        dialog.deleteLater()

    def _refresh(self) -> None:
        self._sync_library_sources()
        project = self.session.project
        self.assignment_warning.setVisible(bool(project.assignment_conflicts))
        if self.results.model is not self.session.simulation:
            self.enclosure.refresh(allow_selection=False)
            self.drivers.refresh()
            self.drivers.measurements.tabs.setCurrentIndex(0)
            self._navigate(self.splitter if self.session.path else self.drivers)
        elif (
            self.pages.currentWidget() is self.splitter
            and self.drivers.list.count() != len(project.drivers)
        ):
            self.drivers.refresh()
        elif (target := self.drivers.measurements.pages[0].target) is not None:
            current_driver = next(
                (d for d in project.drivers if d.driver_id == target.driver.driver_id),
                None,
            )
            if (
                current_driver is not None
                and current_driver.settings.horizontal_symmetry
                != target.driver.settings.horizontal_symmetry
            ):
                self.drivers.measurements.show_driver(current_driver)
        if self.pages.currentWidget() is self.enclosure:
            self.enclosure.refresh()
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
        if (
            self.crossover.canvas.view.stepping
            or self.crossover.properties.extension.dragging
        ):
            self.results.step()
        else:
            self.results.refresh()
        self._edit_actions()
        if self._ref is not self.session.reference:
            self._fit_toolbar()
            self._ref = self.session.reference
            props = self.crossover.properties
            props.show_selection(props.summary.text())
        self.compare_controls.sync(self._theme)
        if self.recovery:
            self.recovery.changed()
        self.delete_action.setEnabled(len(project.crossover_versions.versions) > 1)
        self.state.setText(
            "Unsaved changes"
            if self.session.modified
            else "Saved"
            if path
            else "New project"
        )
        self._workspace_status()

    def _workspace_status(self) -> None:
        project = self.session.project
        if self.pages.currentWidget() is self.enclosure:
            designs = project.enclosures
            variant = (
                designs.variant
                if designs.variant in self.enclosure.selection.variants
                else None
            )
            title = self.enclosure.design_box.currentText() if variant else ""
            if self.enclosure.tabs.currentIndex() == 2:
                variant = self.session.project.enclosures.variant
                title = variant.name if variant else ""
            title = self.active.fontMetrics().elidedText(
                title, Qt.TextElideMode.ElideRight, 260
            )
            if self.enclosure.tabs.currentIndex() == 0 and (
                not variant or not variant.acoustic
            ):
                variant = None
                title = ""
            self.active.setText(f"  ·  {title}" if title else "")
            self.counts.setText(
                f"Designs  {len(designs.variants)}     ·     "
                f"Drivers  {variant.active_count if variant else 0}"
            )
            return
        selected = self.crossover.versions.currentText()
        self.active.setText(
            ("  ·  Reference active" if self.session.reference else "")
            + f"  ·  {selected}"
        )
        # Count placements in the complete design, including disconnected parts.
        parts = project.active_version.circuit.components
        drivers = sum(isinstance(c, DriverElement) for c in parts)
        passives = sum(isinstance(c, (Resistor, Capacitor, Inductor)) for c in parts)
        self.counts.setText(f"Drivers  {drivers}     ·     Components  {passives}")

    def _edit(self, operation: Callable[[], None]) -> None:
        try:
            operation()
        except (ValueError, KeyError) as error:
            self.crossover.show_versions(self.session.project.crossover_versions)
            QMessageBox.warning(self, "Change rejected", str(error))

    def _activate(self, index: int) -> None:
        if index >= 0:
            version_id = self.crossover.versions.itemData(index)
            self._edit(lambda: self.session.activate_version(version_id))
            # Successful edits refresh through ProjectSession.on_change. Cancelling
            # reference removal leaves only the tentative combo selection to undo.
            if version_id != self.session.project.active_version.version_id:
                self.crossover.show_versions(self.session.project.crossover_versions)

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
        box.setInformativeText("You can undo this deletion during this session.")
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
        if self.library and not self.library.approve():
            event.ignore()
            return
        if self.files.approve():
            self.crossover.canvas.remember_view()
            save_window(self, self.files.settings)
            if self.recovery:
                self.recovery.close()
            self.session.confirm_clear = None
            self._ref = None
            self.session.reference = None
            self.session.comparisons = ()
            QObject.disconnect(self._focus_connection)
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
