"""SonicForge's single-window desktop workspace."""

from collections.abc import Callable
from html import escape

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QCloseEvent,
    QIcon,
    QKeySequence,
    QPixmap,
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
    QToolBar,
    QToolButton,
    QWidget,
)

from sonicforge.application.session import ProjectSession

from .appearance import (
    DARK,
    HANDLE_WIDTH,
    ICON_SIZE,
    LIGHT,
    LOGO,
    PRODUCT,
    Theme,
    symbol,
    title_font,
)
from .crossover import CrossoverWorkspace
from .diagrams import DiagramWorkspace


def _text_label() -> QLabel:
    """Let long user text shrink instead of forcing the entire window wider."""
    label = QLabel()
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    return label


class MainWindow(QMainWindow):
    """Project commands, presentation state and confirmation of destructive edits."""

    def __init__(self) -> None:
        super().__init__()
        self.session = ProjectSession()
        self._initial_layout = True
        self.logo = QPixmap(str(LOGO))
        if self.logo.isNull():
            raise RuntimeError(f"Unable to load SonicForge logo from {LOGO}")
        self.setWindowIcon(QIcon(self.logo))
        self._menus()
        self._header()
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setHandleWidth(HANDLE_WIDTH)
        self.crossover = CrossoverWorkspace(
            self.version_actions, self.properties_action
        )
        self.crossover.versions.currentIndexChanged.connect(self._activate)
        self.diagrams = DiagramWorkspace()
        self.splitter.addWidget(self.crossover)
        self.splitter.addWidget(self.diagrams)
        self.setCentralWidget(self.splitter)

        self.state = QLabel()
        self.active = _text_label()
        self.counts = QLabel()
        self.statusBar().addWidget(self.state)
        self.statusBar().addWidget(self.active, 1)
        self.statusBar().addPermanentWidget(self.counts)
        self.setMinimumSize(820, 600)
        available = self.screen().availableGeometry()
        self.resize(
            min(1560, int(available.width() * 0.92)),
            min(980, int(available.height() * 0.88)),
        )
        self.apply_theme(DARK)
        self._refresh()

    def _action(self, title: str, callback: Callable[[], object]) -> QAction:
        action = QAction(title, self)
        action.triggered.connect(callback)
        return action

    def _menus(self) -> None:
        file = self.menuBar().addMenu("&File")
        self.new_action = self._action("New Project", self._new_project)
        self.new_action.setShortcut(QKeySequence.StandardKey.New)
        self.rename_action = self._action("Rename Project…", self._rename_project)
        file.addActions([self.new_action, self.rename_action])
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
        view.addSeparator()
        themes = view.addMenu("Theme")
        group = QActionGroup(self)
        self.dark_action = self._action("Dark", lambda: self.apply_theme(DARK))
        self.light_action = self._action("Light", lambda: self.apply_theme(LIGHT))
        for action in (self.dark_action, self.light_action):
            action.setCheckable(True)
            group.addAction(action)
            themes.addAction(action)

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
        about = self._action("About SonicForge", self._about)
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
        self.brand = QLabel("SonicForge")
        self.brand.setContentsMargins(9, 0, 12, 0)
        self.brand.setFont(title_font(brand=True))
        bar.addWidget(self.brand)
        bar.addSeparator()
        self.workspace = QLabel("Crossover")
        self.workspace.setFont(title_font())
        bar.addWidget(self.workspace)
        bar.addSeparator()
        self.project_name = _text_label()
        self.project_name.setContentsMargins(10, 0, 3, 0)
        self.project_name.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred
        )
        self.project_name.setMaximumWidth(360)
        bar.addWidget(self.project_name)
        bar.addAction(self.rename_action)
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        bar.addWidget(spacer)
        bar.addSeparator()
        new = QToolButton()
        new.setDefaultAction(self.new_action)
        new.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        new.setAutoRaise(True)
        bar.addWidget(new)
        self.theme_action = self._action("Switch theme", self._toggle_theme)
        bar.addAction(self.theme_action)

    def showEvent(self, event: QShowEvent) -> None:
        """Allocate the initial split once, after Qt has laid out the window."""
        super().showEvent(event)
        if self._initial_layout:
            self._initial_layout = False
            QTimer.singleShot(0, self, self._default_split)

    def _default_split(self) -> None:
        width = self.splitter.width() - self.splitter.handleWidth()
        left = round(0.35 * width)
        self.splitter.setSizes([left, width - left])
        self.crossover.reset_split()

    def _reset_layout(self) -> None:
        self.properties_action.setChecked(True)
        self._default_split()

    def _toggle_theme(self) -> None:
        self.apply_theme(LIGHT if self.dark_action.isChecked() else DARK)

    def apply_theme(self, theme: Theme) -> None:
        """Update widgets in place without touching project data or layout."""
        QApplication.setPalette(theme.palette())
        self.dark_action.setChecked(theme == DARK)
        self.light_action.setChecked(theme == LIGHT)
        self.theme_action.setText(
            "Switch to light theme" if theme == DARK else "Switch to dark theme"
        )
        self.theme_action.setIcon(symbol("light" if theme == DARK else "dark", theme))
        self.rename_action.setIcon(symbol("rename", theme))
        self.new_action.setIcon(symbol("project", theme))
        for action, name in zip(
            self.version_actions, ("new", "duplicate", "rename", "delete"), strict=True
        ):
            action.setIcon(symbol(name, theme))
        self.brand.setText(f'Sonic<span style="color:{theme.accent}">Forge</span>')
        self.toolbar.setStyleSheet(
            f"QToolBar {{background: {theme.background}; border: 0;"
            f"border-bottom: 1px solid {theme.border}; padding: 2px; spacing: 3px;}}"
            f"QToolBar::separator {{background: {theme.border}; width: 1px;"
            "margin: 6px 3px;}" + theme.button_style()
        )
        self.workspace.setStyleSheet(
            f"padding: 6px 12px; background: {theme.header};"
            f"border-bottom: 2px solid {theme.accent}"
        )
        self.splitter.setStyleSheet(
            f"QSplitter::handle {{background: {theme.border}}}"
            f"QSplitter::handle:hover:enabled {{background: {theme.accent}}}"
        )
        self.statusBar().setStyleSheet(
            f"QStatusBar {{border-top: 1px solid {theme.border};}}"
            "QStatusBar::item {border: none;}"
        )
        self.counts.setStyleSheet(f"color: {theme.muted}; padding: 2px 6px")
        self.crossover.apply_theme(theme)
        self.diagrams.apply_theme(theme)

    def _refresh(self) -> None:
        project = self.session.project
        version = project.active_version
        self.setWindowTitle(f"{project.name}[*] — {PRODUCT}")
        self.setWindowModified(self.session.modified)
        self.project_name.setText(project.name)
        self.project_name.setToolTip(f"<p>{escape(project.name)}</p>")
        self.crossover.show_versions(project.crossover_versions)
        self.delete_action.setEnabled(len(project.crossover_versions.versions) > 1)
        self.state.setText(
            "Unsaved changes" if self.session.modified else "Session only"
        )
        selected = self.crossover.versions.currentText()
        self.active.setText(f"  ·  Saving unavailable     |     {selected}")
        self.counts.setText(
            f"Drivers  {len(project.drivers)}     ·     "
            f"Components  {len(version.circuit.components)}"
        )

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
        box.setInformativeText(
            "Project saving is not available yet. This action cannot be undone."
        )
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

    def _can_discard(self) -> bool:
        return not self.session.modified or self._confirm(
            "Unsaved Changes",
            f"Discard changes to “{self.session.project.name}”?",
            QMessageBox.StandardButton.Discard,
        )

    def _new_project(self) -> None:
        if self._can_discard():
            self._edit(self.session.new_project)

    def closeEvent(self, event: QCloseEvent) -> None:
        """Protect unsaved edits for window close and Quit alike."""
        if self._can_discard():
            event.accept()
        else:
            event.ignore()

    def _about(self) -> None:
        box = QMessageBox(self)
        box.setWindowTitle("About SonicForge")
        ratio = self.devicePixelRatioF()
        logo = self.logo.scaledToWidth(
            round(240 * ratio), Qt.TransformationMode.SmoothTransformation
        )
        logo.setDevicePixelRatio(ratio)
        box.setIconPixmap(logo)
        box.setText(PRODUCT)
        box.setInformativeText(
            "Development build\n\nProjects exist only in memory. Saving, "
            "schematic editing and simulation are not available yet."
        )
        box.exec()
        box.deleteLater()
