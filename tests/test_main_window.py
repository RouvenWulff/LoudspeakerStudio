"""Exercise the desktop shell using Qt's offscreen platform and real actions."""

import os
import subprocess
import sys
from collections.abc import Iterator
from math import log10
from pathlib import Path

import pytest
from PySide6.QtCore import QRect, QSize, Qt, QUrl
from PySide6.QtGui import (
    QAction,
    QDesktopServices,
    QPalette,
    QPixmap,
    QTextDocumentFragment,
)
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QInputDialog, QLabel, QMenu, QMessageBox
from pytestqt.qtbot import QtBot

from loudspeakerstudio.models import Project
from loudspeakerstudio.ui.about import AboutDialog
from loudspeakerstudio.ui.appearance import (
    APP_ICONS,
    BRAND_COLOR,
    DARK,
    LIGHT,
    LOGO,
    Theme,
    application_icon,
)
from loudspeakerstudio.ui.dropdown import popup_rect
from loudspeakerstudio.ui.main_window import MainWindow


@pytest.fixture
def window(qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> Iterator[MainWindow]:
    # Never enter a modal loop, even if a test fails with a modified project.
    monkeypatch.setattr(
        QMessageBox, "exec", lambda self: int(QMessageBox.StandardButton.Cancel)
    )
    monkeypatch.setattr(QInputDialog, "getText", lambda *args, **kwargs: ("", False))
    monkeypatch.setattr(
        QMessageBox, "warning", lambda *args: pytest.fail("Unexpected warning")
    )
    previous = QApplication.palette()
    widget = MainWindow()
    qtbot.addWidget(widget, before_close_func=lambda _: widget.session.new_project())
    widget.resize(1200, 780)
    widget.show()
    QApplication.processEvents()
    widget.workspace.click()
    QApplication.processEvents()
    try:
        yield widget
    finally:
        QApplication.setPalette(previous)


def _action(window: MainWindow, title: str) -> QAction:
    (action,) = [a for a in window.findChildren(QAction) if a.text() == title]
    return action


def _answer(monkeypatch: pytest.MonkeyPatch, text: str) -> None:
    monkeypatch.setattr(QInputDialog, "getText", lambda *args, **kwargs: (text, True))


def _confirm(
    monkeypatch: pytest.MonkeyPatch, answer: QMessageBox.StandardButton
) -> None:
    def respond(dialog: QMessageBox) -> int:
        if dialog.text().startswith("Save changes"):
            assert dialog.button(QMessageBox.StandardButton.Save)
            assert "lost" in dialog.informativeText()
        else:
            assert "can undo this deletion" in dialog.informativeText()
        assert dialog.defaultButton() == dialog.button(
            QMessageBox.StandardButton.Cancel
        )
        assert dialog.button(answer) is not None
        return int(answer)

    monkeypatch.setattr(QMessageBox, "exec", respond)


def test_importing_entry_point_does_not_start_application(tmp_path: Path) -> None:
    program = """
from PySide6.QtWidgets import QApplication
import loudspeakerstudio.__main__
import loudspeakerstudio.ui.main_window
assert QApplication.instance() is None
"""
    subprocess.run(
        [sys.executable, "-I", "-c", program], check=True, cwd=tmp_path, timeout=30
    )


def test_launch_from_another_directory_and_exit_cleanly(tmp_path: Path) -> None:
    # Drive the real entry point in a separate event loop with a hard timeout.
    program = """
import runpy
from importlib.metadata import version
from PySide6.QtCore import QSettings, QTimer
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication
from pathlib import Path
from loudspeakerstudio.ui import project_actions, recovery
from loudspeakerstudio.ui import support
support.directory = lambda: Path.cwd() / 'Diagnostics'
recovery.directory = lambda: Path.cwd() / "Recovery"
project_actions.QSettings = lambda *_: QSettings("ui.ini", QSettings.Format.IniFormat)
app = QApplication([])
def verify():
    from loudspeakerstudio.ui.about import AboutDialog
    from loudspeakerstudio.ui.main_window import MainWindow
    window, = [w for w in app.topLevelWidgets() if isinstance(w, MainWindow)]
    assert window.isVisible() and not window.logo.isNull()
    assert window.recovery.root == Path.cwd() / "Recovery"
    assert app.applicationName() == "LoudspeakerStudio"
    assert app.applicationDisplayName() == "LoudspeakerStudio"
    assert app.organizationName() == "LoudspeakerStudio"
    assert app.applicationVersion() == version("loudspeakerstudio")
    from loudspeakerstudio.ui.appearance import application_icon
    assert not app.windowIcon().isNull()
    assert app.windowIcon().cacheKey() == application_icon().cacheKey()
    assert window.windowIcon().cacheKey() == app.windowIcon().cacheKey()
    about, = [a for a in window.findChildren(QAction)
              if a.menuRole() == QAction.MenuRole.AboutRole]
    about.trigger()
    dialog = window.findChild(AboutDialog)
    assert dialog.isVisible()
    assert dialog.windowIcon().cacheKey() == app.windowIcon().cacheKey()
    assert app.applicationVersion() in dialog.version.text()
    assert ("Development Build" in dialog.version.text()) == (
        ".dev" in app.applicationVersion()
    )
    dialog.close()
    assert window.close()
    print("Closed cleanly")
QTimer.singleShot(100, verify)
QTimer.singleShot(10000, lambda: app.exit(1))
runpy.run_module("loudspeakerstudio", run_name="__main__")
"""
    result = subprocess.run(
        [sys.executable, "-I", "-W", "error", "-c", program],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
        env={**os.environ, "QT_QPA_PLATFORM": "offscreen"},
    )
    assert "Closed cleanly" in result.stdout


def test_application_icon_sizes_and_scaling(window: MainWindow) -> None:
    icon = application_icon()
    assert not icon.isNull()
    assert window.windowIcon().cacheKey() == icon.cacheKey()
    assert {s.toTuple() for s in icon.availableSizes()} == {(n, n) for n in APP_ICONS}
    for size, path in APP_ICONS.items():
        pixmap = icon.pixmap(QSize(size, size), 1.0)
        assert pixmap.toImage() == QPixmap(str(path)).toImage()
    for scale in (1.0, 1.25, 1.5, 2.0):
        pixmap = icon.pixmap(QSize(16, 16), scale)
        assert pixmap.devicePixelRatio() == scale
        assert pixmap.width() == pixmap.height() == 16 * scale


def test_initial_window_and_close(window: MainWindow) -> None:
    project = window.session.project
    assert isinstance(project, Project)
    assert project.name == "Untitled"
    assert project.drivers == ()
    circuit = project.active_version.circuit
    (source,) = circuit.components
    assert source.reference == "V1" and source.positive_node_id is None
    assert source.negative_node_id == circuit.ground_node_id is not None
    assert window.crossover.versions.currentText() == "Version 1"
    assert window.crossover.versions.currentData() == project.active_version.version_id
    assert window.windowTitle() == (
        "Untitled[*] — LoudspeakerStudio – Loudspeaker Engineering Software"
    )
    assert not window.windowIcon().isNull()
    assert not window.isWindowModified()
    assert not window.delete_action.isEnabled()
    assert window.close()
    assert not window.isVisible()


def test_header_fits_with_long_project_name(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    _answer(monkeypatch, "Long project name " * 10)
    window.rename_action.trigger()
    for size in (window.size(), window.minimumSize()):
        window.resize(size)
        QApplication.processEvents()
        text = QTextDocumentFragment.fromHtml(window.brand.text()).toPlainText()
        assert text == "LoudspeakerStudio"
        assert window.brand.isVisible()
        assert window.brand.width() >= window.brand.sizeHint().width()
        edit = window.toolbar.widgetForAction(window.rename_action)
        controls = [
            window.brand,
            window.project_name,
            edit,
            window.drivers_button,
            window.workspace,
        ]
        assert all(control.isVisible() for control in controls)
        positions = [control.x() for control in controls]
        assert positions == sorted(set(positions))
        assert window.project_name.accessibleName() == window.session.project.name
        assert window.project_name.text().endswith("…")
        assert window.toolbar.widgetForAction(window.theme_action).isVisible()


def _open_about(window: MainWindow) -> AboutDialog:
    _action(window, "About LoudspeakerStudio").trigger()
    dialog = window.findChild(AboutDialog)
    assert dialog is not None and dialog.isVisible() and dialog.isModal()
    return dialog


def test_about_uses_approved_logo(window: MainWindow) -> None:
    assert LOGO == Path(__file__).resolve().parents[1] / "assets" / "logo.png"
    assert window.logo.toImage() == QPixmap(str(LOGO)).toImage()
    dialog = _open_about(window)
    assert dialog.logo.accessibleName() == (
        "LoudspeakerStudio – Loudspeaker Engineering Software"
    )
    logo = dialog.logo.pixmap()
    assert not logo.isNull()
    expected_height = logo.width() * window.logo.height() / window.logo.width()
    assert logo.height() == pytest.approx(expected_height, abs=1)
    dialog.close()


def test_diagram_axes_menu(window: MainWindow) -> None:
    (view,) = [a.menu() for a in window.menuBar().actions() if a.text() == "&View"]
    assert isinstance(view, QMenu)
    menu = window.axis_menu
    assert menu.menuAction() in view.actions()
    assert menu.menuAction().text() == "Diagram Axes"
    axes = window.diagrams.axes
    assert menu.actions() == [axes.level_enabled, axes.frequency_enabled]
    assert [a.text() for a in menu.actions()] == [
        "Synchronize SPL Axes",
        "Synchronize Frequency Axes",
    ]
    assert all(a.isCheckable() and a.isChecked() for a in menu.actions())
    menu.popup(window.pos())
    menu.setActiveAction(axes.level_enabled)
    QTest.keyClick(menu, Qt.Key.Key_Down)
    assert menu.activeAction() == axes.frequency_enabled
    QTest.keyClick(menu, Qt.Key.Key_Return)
    assert not axes.frequency_enabled.isChecked()
    assert axes.level_enabled.isChecked()


def test_about_menu_role_and_content(window: MainWindow) -> None:
    # Check Qt's menu model. Native macOS menu titles depend on the host bundle.
    action = _action(window, "About LoudspeakerStudio")
    assert action.menuRole() == QAction.MenuRole.AboutRole
    assert any(
        isinstance(menu := item.menu(), QMenu) and action in menu.actions()
        for item in window.menuBar().actions()
    )
    dialog = _open_about(window)
    assert dialog.windowTitle() == "About LoudspeakerStudio"
    labels = [label.text() for label in dialog.findChildren(QLabel)]
    assert (
        "An open-source loudspeaker engineering and simulation environment." in labels
    )
    assert "GNU General Public License v3.0" in labels
    assert all("Loudspeaker Engineering Software" not in label for label in labels)
    dialog.close()


@pytest.mark.parametrize("theme", [DARK, LIGHT])
def test_about_follows_theme(window: MainWindow, theme: Theme) -> None:
    window.apply_theme(theme)
    dialog = _open_about(window)
    assert dialog.palette().window().color().name().upper() == theme.background
    assert dialog.palette().windowText().color().name().upper() == theme.text
    assert DARK.canvas in dialog.logo.styleSheet()
    assert theme.accent in dialog.close_button.styleSheet()
    assert theme.accent_hover in dialog.close_button.styleSheet()
    dialog.close()


def test_about_allows_wrapped_text_to_grow(window: MainWindow) -> None:
    dialog = _open_about(window)
    font = dialog.font()
    font.setPointSizeF(font.pointSizeF() * 1.6)
    dialog.setFont(font)
    QApplication.processEvents()
    for label in dialog.findChildren(QLabel):
        if label.wordWrap():
            assert label.height() >= label.heightForWidth(label.width())
    dialog.close()


@pytest.mark.parametrize("keyboard", [True, False])
def test_about_repository_requires_activation(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch, keyboard: bool
) -> None:
    opened: list[QUrl] = []

    def record(url: QUrl) -> bool:
        opened.append(url)
        return True

    monkeypatch.setattr(QDesktopServices, "openUrl", record)
    dialog = _open_about(window)
    QApplication.processEvents()
    link = dialog.repository
    assert QTextDocumentFragment.fromHtml(link.text()).toPlainText() == (
        "GitHub Repository"
    )
    assert not link.openExternalLinks()
    QTest.keyClick(dialog.close_button, Qt.Key.Key_Tab)
    assert link.hasFocus()
    assert not opened
    if keyboard:
        QTest.keyClick(link, Qt.Key.Key_Return)
    else:
        QTest.mouseClick(link, Qt.MouseButton.LeftButton)
    assert opened == [QUrl("https://github.com/RouvenWulff/LoudspeakerStudio")]
    assert dialog.isVisible()
    QTest.keyClick(link, Qt.Key.Key_Tab)
    assert dialog.close_button.hasFocus()
    QTest.keyClick(dialog.close_button, Qt.Key.Key_Return)
    assert not dialog.isVisible()
    assert len(opened) == 1


def test_about_reports_browser_failure(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    messages: list[str] = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: False)
    monkeypatch.setattr(
        QMessageBox, "warning", lambda parent, title, text: messages.append(text)
    )
    dialog = _open_about(window)
    QApplication.processEvents()
    assert not messages
    QTest.mouseClick(dialog.repository, Qt.MouseButton.LeftButton)
    (message,) = messages
    assert "https://github.com/RouvenWulff/LoudspeakerStudio" in message
    assert dialog.isVisible()
    dialog.close()


@pytest.mark.parametrize("modified", [False, True])
def test_about_close_preserves_project(window: MainWindow, modified: bool) -> None:
    if modified:
        _action(window, "Duplicate Version").trigger()
    project = window.session.project
    active = project.active_version.version_id
    dialog = _open_about(window)
    if modified:
        QTest.keyClick(dialog, Qt.Key.Key_Escape)
    else:
        QTest.mouseClick(dialog.close_button, Qt.MouseButton.LeftButton)
    assert not dialog.isVisible()
    assert window.session.project is project
    assert window.crossover.versions.currentData() == active
    assert window.session.modified is modified
    assert window.isWindowModified() is modified


def test_brand_and_interaction_colors(window: MainWindow) -> None:
    assert BRAND_COLOR == "#B30505"
    for theme, accent, hover in (
        (DARK, "#E34B4B", "#F06464"),
        (LIGHT, "#B30505", "#D10B0B"),
    ):
        window.apply_theme(theme)
        assert theme.accent == accent
        assert theme.accent_hover == hover
        palette = QApplication.palette()
        assert palette.color(QPalette.ColorRole.Accent).name().upper() == accent
        assert accent in window.workspace.styleSheet()
        assert theme.wordmark in window.brand.text()


def test_splitter_properties_and_explicit_reset(window: MainWindow) -> None:
    split = window.splitter
    assert split.orientation() == Qt.Orientation.Horizontal
    assert split.widget(0) is window.crossover
    assert split.widget(1) is window.diagrams
    assert split.sizes()[0] / sum(split.sizes()) == pytest.approx(0.4, abs=0.03)
    assert window.crossover.properties.isVisible()
    window.crossover.toggle.click()
    assert not window.crossover.properties.isVisible()
    assert not window.properties_action.isChecked()
    split.setSizes([600, 600])
    window.resize(1300, 800)
    QApplication.processEvents()
    assert split.sizes()[0] / sum(split.sizes()) == pytest.approx(0.5, abs=0.04)
    _action(window, "Reset Workspace Layout").trigger()
    assert window.crossover.properties.isVisible()
    assert split.sizes()[0] / sum(split.sizes()) == pytest.approx(0.4, abs=0.03)
    assert not window.session.modified


@pytest.mark.usefixtures("six_diagrams")
def test_six_empty_log_frequency_plots(window: MainWindow) -> None:
    panels = window.diagrams.panels
    # The visible text may be abbreviated to fit the persistent controls.
    assert [p.selector.title.full_title for p in panels] == [
        "SPL",
        "Acoustic Phase",
        "Impedance",
        "Spinorama",
        "Horizontal Directivity",
        "Vertical Directivity",
    ]
    assert [p.unit.text() for p in panels] == [
        "dB",
        "°",
        "Ω",
        "dB",
        "dB",
        "dB",
    ]
    for panel in panels:
        assert panel.isVisible() and panel.empty.isVisible()
        assert panel.title.text() and panel.title.isVisible()
        assert panel.empty.text() == "Open terminal"
        assert not panel.plot.getPlotItem().listDataItems()
        assert panel.frequency.logMode
        assert panel.plot.viewRange()[0] == pytest.approx(
            [log10(20), log10(20000)], abs=1e-10
        )
        assert not panel.plot.isInteractive()
        assert not any(panel.plot.getViewBox().state["mouseEnabled"])


def test_rename_cancel_invalid_and_new_project(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = window.session.project
    window.rename_action.trigger()
    assert window.session.project is original
    assert not window.session.modified
    warnings: list[str] = []
    monkeypatch.setattr(
        QMessageBox, "warning", lambda parent, title, text: warnings.append(text)
    )
    _answer(monkeypatch, "   ")
    _action(window, "Rename Version…").trigger()
    assert warnings and "name" in warnings[0]
    assert window.session.project is original
    assert not window.session.modified
    _answer(monkeypatch, "Studio")
    window.rename_action.trigger()
    edited = window.session.project
    assert edited.name == "Studio" and edited.project_id == original.project_id
    assert window.project_name.text() == "Studio"
    assert window.isWindowModified()
    _confirm(monkeypatch, QMessageBox.StandardButton.Cancel)
    window.new_action.trigger()
    assert window.session.project is edited
    assert not window.close()
    assert window.isVisible()
    _confirm(monkeypatch, QMessageBox.StandardButton.Discard)
    window.new_action.trigger()
    assert window.session.project.project_id != edited.project_id
    assert window.session.project.name == "Untitled"
    assert not window.session.modified
    assert not window.isWindowModified()


def test_version_actions_and_duplicate_names(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    combo = window.crossover.versions
    first = combo.currentData()
    _action(window, "Create Version").trigger()
    second = combo.currentData()
    assert first != second and combo.currentText() == "Version 2"
    assert window.delete_action.isEnabled()
    assert window.isWindowModified()
    _answer(monkeypatch, "Version 1")
    _action(window, "Rename Version…").trigger()
    assert combo.itemText(0) != combo.itemText(1)
    assert [v.name for v in window.session.project.crossover_versions.versions] == [
        "Version 1",
        "Version 1",
    ]
    assert combo.currentData() == second
    combo.setCurrentIndex(0)
    assert window.session.project.active_version.version_id == first
    combo.setCurrentIndex(1)
    assert window.session.project.active_version.version_id == second
    before = window.session.project
    _confirm(monkeypatch, QMessageBox.StandardButton.Cancel)
    window.delete_action.trigger()
    assert window.session.project is before
    _confirm(monkeypatch, QMessageBox.StandardButton.Yes)
    window.delete_action.trigger()
    assert combo.count() == 1 and combo.currentData() == first
    assert not window.delete_action.isEnabled()
    _action(window, "Duplicate Version").trigger()
    assert combo.currentText() == "Version 3"
    assert combo.currentData() == window.session.project.active_version.version_id
    assert combo.currentData() not in (first, second)
    assert "Version 3" in window.active.text()


def test_quit_requires_explicit_discard(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    _action(window, "Create Version").trigger()
    _confirm(monkeypatch, QMessageBox.StandardButton.Cancel)
    _action(window, "Quit").trigger()
    assert window.isVisible() and window.session.modified
    _confirm(monkeypatch, QMessageBox.StandardButton.Discard)
    _action(window, "Quit").trigger()
    assert not window.isVisible()


def test_theme_changes_preserve_session_and_split(window: MainWindow) -> None:
    original = window.session.project
    window.light_action.trigger()
    assert window.session.project is original and not window.session.modified
    _action(window, "Duplicate Version").trigger()
    project = window.session.project
    window.splitter.setSizes([570, 630])
    sizes = window.splitter.sizes()
    plots = [panel.plot for panel in window.diagrams.panels]
    backgrounds = [plot.backgroundBrush().color() for plot in plots]
    window.theme_action.trigger()
    QApplication.processEvents()
    assert window.dark_action.isChecked()
    assert window.splitter.sizes() == sizes
    assert window.session.project is project
    assert window.crossover.versions.currentData() == project.active_version.version_id
    for plot, previous in zip(plots, backgrounds, strict=True):
        assert plot.isVisible()
        assert plot.backgroundBrush().color() != previous
        assert plot.getPlotItem().listDataItems() == []
    window.light_action.trigger()
    assert [plot.backgroundBrush().color() for plot in plots] == backgrounds


def test_vertical_split_and_keyboard_collapse(window: MainWindow) -> None:
    left = window.crossover
    split = left.splitter
    assert split.orientation() == Qt.Orientation.Vertical
    assert split.widget(0) is left.canvas
    assert split.widget(1) is left.panel
    assert left.properties.isVisible() and left.toggle.isChecked()
    assert split.sizes()[1] == pytest.approx(left.default_height(), abs=2)
    horizontal = window.splitter.sizes()
    height = sum(split.sizes())
    split.setSizes([round(height * 0.4), round(height * 0.6)])
    before = split.sizes()
    assert before[0] / sum(before) == pytest.approx(0.4, abs=0.03)
    QTest.keyClick(left.toggle, Qt.Key.Key_Space)
    QApplication.processEvents()
    assert left.toggle.isVisible() and not left.properties.isVisible()
    assert split.sizes()[0] > before[0]
    assert not split.handle(1).isEnabled()
    assert not window.properties_action.isChecked()
    window.properties_action.trigger()
    QApplication.processEvents()
    assert left.properties.isVisible() and split.handle(1).isEnabled()
    assert split.sizes() == pytest.approx(before, abs=2)
    assert window.splitter.sizes() == horizontal
    assert not window.session.modified


def test_resize_while_collapsed_preserves_expanded_height(
    window: MainWindow,
) -> None:
    left = window.crossover
    left.splitter.setSizes([480, 230])
    expanded = left.splitter.sizes()[1]
    window.properties_action.trigger()
    window.resize(980, 620)
    window.light_action.trigger()
    QApplication.processEvents()
    assert not left.properties_area.isVisible()
    assert left.toggle.isVisible() and not left.toggle.isChecked()
    assert left.splitter.sizes()[1] == left.toggle.height()
    left.toggle.click()
    QApplication.processEvents()
    sizes = left.splitter.sizes()
    assert sizes[1] == pytest.approx(expanded, abs=2)
    window.resize(1250, 900)
    QApplication.processEvents()
    sizes = left.splitter.sizes()
    assert sizes[1] == pytest.approx(expanded, abs=2)


def test_both_splits_survive_theme_change_and_reset_together(
    window: MainWindow,
) -> None:
    _action(window, "Duplicate Version").trigger()
    project = window.session.project
    left = window.crossover
    window.splitter.setSizes([500, 500])
    left.splitter.setSizes([410, 590])
    horizontal = window.splitter.sizes()
    vertical = left.splitter.sizes()
    for change in (window.light_action, window.dark_action):
        change.trigger()
        QApplication.processEvents()
        assert window.splitter.sizes() == horizontal
        assert left.splitter.sizes() == vertical
        assert left.properties.isVisible()
    left.toggle.click()
    window.theme_action.trigger()
    QApplication.processEvents()
    assert window.splitter.sizes() == horizontal
    assert not left.properties.isVisible()
    _action(window, "Reset Workspace Layout").trigger()
    QApplication.processEvents()
    assert left.properties.isVisible() and window.properties_action.isChecked()
    sizes = window.splitter.sizes()
    assert sizes[0] / sum(sizes) == pytest.approx(0.4, abs=0.03)
    assert left.splitter.sizes()[1] == pytest.approx(left.default_height(), abs=2)
    assert window.session.project is project
    assert window.session.modified
    assert left.versions.currentData() == project.active_version.version_id


@pytest.mark.usefixtures("six_diagrams")
def test_grid_coordinates_and_empty_plots_survive_resizing(window: MainWindow) -> None:
    # Each path consists of independent line segments in ViewBox coordinates.
    scales = {
        "SPL": range(60, 111, 5),
        "Spinorama": range(60, 111, 5),
        "Impedance": range(0, 41, 5),
        "Acoustic Phase": range(-180, 181, 45),
        "Horizontal Directivity": range(60, 111, 5),
        "Vertical Directivity": range(60, 111, 5),
    }
    for small in (False, True):
        if small:
            window.resize(window.minimumSize())
            window.light_action.trigger()
            QApplication.processEvents()
        for panel in window.diagrams.panels:
            expected = scales[panel.accessibleName()]
            assert panel.frequency.logMode
            assert panel.plot.viewRange()[0] == pytest.approx(
                [log10(20), log10(20000)], abs=1e-10
            )
            if expected:
                assert panel.plot.viewRange()[1] == pytest.approx(
                    [expected[0], expected[-1]], abs=1e-10
                )
            assert (
                panel.empty.isVisible() and not panel.plot.getPlotItem().listDataItems()
            )
            assert panel.major_grid.pen().color() != panel.minor_grid.pen().color()
            for grid in (panel.major_grid, panel.minor_grid):
                path = grid.path()
                horizontal = []
                vertical = []
                for i in range(0, path.elementCount(), 2):
                    a, b = path.elementAt(i), path.elementAt(i + 1)
                    if a.x == b.x:
                        vertical.append(10**a.x)
                    else:
                        assert a.y == b.y
                        horizontal.append(a.y)
                if grid is panel.major_grid:
                    assert horizontal == list(expected)
                    assert vertical == pytest.approx(
                        [20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000],
                        rel=1e-12,
                    )
                else:
                    assert horizontal == [
                        value + expected.step / 2 for value in expected[:-1]
                    ]
                    assert vertical == pytest.approx(
                        [
                            30,
                            40,
                            60,
                            70,
                            80,
                            90,
                            300,
                            400,
                            600,
                            700,
                            800,
                            900,
                            3000,
                            4000,
                            6000,
                            7000,
                            8000,
                            9000,
                        ],
                        rel=1e-12,
                    )


def test_dropdown_geometry_on_offset_screen() -> None:
    screen = QRect(-1500, -120, 1400, 900)
    for y in (-50, 650):
        control = QRect(-300, y, 150, 28)
        menu = popup_rect(control, screen, 400, 250)
        assert screen.contains(menu)
        if y < 0:
            assert menu.top() == control.bottom() + 1
        else:
            assert menu.bottom() == control.top() - 1
        large = popup_rect(control, screen, 2000, 2000)
        assert screen.contains(large) and not control.intersects(large)


def test_dropdown_lifecycle(window: MainWindow, qtbot: QtBot) -> None:
    def check_focus() -> None:
        assert window.focusWidget() is combo
        if QApplication.platformName() == "offscreen":
            # The offscreen backend can leave no active window after popup dismissal.
            window.activateWindow()
        qtbot.waitUntil(combo.hasFocus)

    for _ in range(16):
        _action(window, "Create Version").trigger()
    for combo in (window.crossover.versions, window.drivers.editor.classification):
        if combo is window.drivers.editor.classification:
            window.drivers_button.click()
            window.drivers.buttons["new"].click()
        QApplication.processEvents()
        before = window.session.project
        index = combo.currentIndex()
        combo.setFocus()
        check_focus()
        combo.showPopup()
        qtbot.waitUntil(combo.view().isVisible)
        view = combo.view()
        popup = view.window()
        rect = QRect(combo.mapToGlobal(combo.rect().topLeft()), combo.size())
        screen = combo.screen().availableGeometry()
        assert screen.contains(popup.geometry())
        if screen.bottom() - rect.bottom() >= popup.height():
            assert popup.y() == rect.bottom() + 1
        if combo.count() > combo.maxVisibleItems():
            assert view.verticalScrollBar().maximum() > 0
            assert view.visualRect(view.currentIndex()).intersects(
                view.viewport().rect()
            )
        QTest.keyClick(view, Qt.Key.Key_Home)
        QTest.keyClick(view, Qt.Key.Key_Escape)
        assert not view.isVisible() and combo.currentIndex() == index
        check_focus()
        assert window.session.project is before
        combo.showPopup()
        QTest.keyClick(view, Qt.Key.Key_Home)
        QTest.keyClick(view, Qt.Key.Key_Return)
        assert not view.isVisible() and combo.currentIndex() == 0
        check_focus()
