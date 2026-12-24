"""Local appearance, system notifications and scientific identity regressions."""

import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication, QFileDialog
from pytestqt.qtbot import QtBot
from test_component_properties import show
from test_delay_ui import drain, plot
from test_error_presentation import unreliable
from test_live_spatial import AX, FRONT, changed, edit, fixture, sample, system
from test_measurement_workspace import _data, _dialog, _start

from loudspeakerstudio.application import simulation
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import DriverElement
from loudspeakerstudio.ui.about import AboutDialog
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.curve_styles import SPATIAL, angular, driver, driver_ranks
from loudspeakerstudio.ui.diagram_layout import Kind, Position
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.preferences import Appearance

KEY = "appearance/preference"
Scheme = Qt.ColorScheme


@pytest.mark.parametrize("invalid", [None, "", 42, False, "future", ["light", "dark"]])
@pytest.mark.parametrize(
    "scheme,expected",
    [(Scheme.Unknown, DARK), (Scheme.Dark, DARK), (Scheme.Light, LIGHT)],
)
def test_before_first_show(
    qtbot: QtBot, tmp_path: Path, invalid: object, scheme: Scheme, expected: Theme
) -> None:
    store = QSettings(str(tmp_path / "local.ini"), QSettings.Format.IniFormat)
    if invalid is not None:
        store.setValue(KEY, invalid)
    with patch.object(QApplication.styleHints(), "colorScheme", return_value=scheme):
        w = MainWindow()
        qtbot.addWidget(w)
        assert not w.isVisible()
        assert w.appearance is Appearance.SYSTEM and w.system_action.isChecked()
        assert w.diagrams.theme == w.drivers.measurements.theme == expected
        assert QApplication.palette().window().color() == QColor(expected.background)
        assert store.value(KEY) == invalid
        assert [a.text() for a in w.appearance_menu.actions()] == [
            "System Default",
            "Light",
            "Dark",
        ]


def test_system_notifications_overrides_and_recursion(qtbot: QtBot) -> None:
    hints = QApplication.styleHints()
    with patch.object(hints, "colorScheme", return_value=Scheme.Dark) as system_scheme:
        w = show(qtbot, ProjectSession())
        store = w.files.settings
        with patch.object(
            w.diagrams, "apply_theme", wraps=w.diagrams.apply_theme
        ) as repaint:
            system_scheme.return_value = Scheme.Light
            hints.colorSchemeChanged.emit(Scheme.Light)
            hints.colorSchemeChanged.emit(Scheme.Light)
            qtbot.waitUntil(lambda: w.diagrams.theme == LIGHT)
            QApplication.processEvents()
            repaint.assert_called_once_with(LIGHT)
            assert w.system_action.isChecked() and not store.contains(KEY)
            w.light_action.trigger()
            assert w.light_action.isChecked() and store.value(KEY) == "light"
            system_scheme.return_value = Scheme.Dark
            hints.colorSchemeChanged.emit(Scheme.Dark)
            QApplication.processEvents()
            repaint.assert_called_once_with(LIGHT)
            w.system_action.trigger()
            assert w.diagrams.theme == DARK and w.system_action.isChecked()
            assert store.value(KEY) == "system"
            system_scheme.return_value = Scheme.Light
            hints.colorSchemeChanged.emit(Scheme.Light)
            qtbot.waitUntil(lambda: w.diagrams.theme == LIGHT)
            assert store.value(KEY) == "system" and w.system_action.isChecked()
            assert repaint.call_count == 3
            w.dark_action.trigger()
            hints.colorSchemeChanged.emit(Scheme.Light)
            QApplication.processEvents()
            assert w.dark_action.isChecked() and w.diagrams.theme == DARK
            assert store.value(KEY) == "dark"
            assert repaint.call_count == 4


@pytest.mark.parametrize("scheme", [Scheme.Dark, Scheme.Light])
def test_toolbar_and_scientific_isolation(
    qtbot: QtBot, scheme: Scheme, tmp_path: Path
) -> None:
    s = ProjectSession(fixture(2, FRONT))
    path = tmp_path / "test.lss"
    s.save(path)
    original = path.read_bytes()
    with patch.object(QApplication.styleHints(), "colorScheme", return_value=scheme):
        w = show(qtbot, s)
        drain(qtbot, w)
        current = s.simulation.current
        snapshot = w.results.snapshot
        project = s.project
        geometry = w.splitter.sizes()
        initial = w.diagrams.theme
        with (
            patch.object(simulation, "solve_network") as solve,
            patch.object(simulation, "coherent_sum") as add,
            patch.object(s.simulation, "refresh") as refresh,
            patch.object(w.results.live, "submit") as submit,
        ):
            for i in range(4):
                dark = (initial == LIGHT) == (i % 2 == 0)
                name = "dark" if dark else "light"
                icon = w.theme_action.icon().cacheKey()
                w.theme_action.trigger()
                QApplication.processEvents()
                assert w.theme_action.icon().cacheKey() != icon
                assert w.files.settings.value(KEY) == name
                assert w.diagrams.theme == (DARK if dark else LIGHT)
                assert [
                    a.text().lower()
                    for a in w.appearance_menu.actions()
                    if a.isChecked()
                ] == [name]
                button = w.toolbar.widgetForAction(w.theme_action)
                assert (
                    button
                    and button.accessibleName()
                    == button.toolTip()
                    == w.theme_action.text()
                )
                assert ("light" if dark else "dark") in button.toolTip()
            for mock in (solve, add, refresh, submit):
                mock.assert_not_called()
        assert w.splitter.sizes() == geometry
        assert s.project is project and not s.modified and path.read_bytes() == original
        assert s.simulation.current is current and w.results.snapshot is snapshot
        w.drivers_button.click()
        w.workspace.click()
        s.duplicate_version()
        s.activate_version(project.active_version.version_id)
        s.new_project()
        assert s.open_project(path)
        w.reset_diagrams.trigger()
        assert w.diagrams.theme == initial
        assert w.close()
        again = show(qtbot, ProjectSession())
        assert again.diagrams.theme == initial and not again.system_action.isChecked()


def test_independent_processes(tmp_path: Path) -> None:
    code = """
import sys
from pathlib import Path
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication
from loudspeakerstudio.ui import project_actions
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.appearance import LIGHT,DARK
p=Path("isolated.ini")
if sys.argv[1]=="first":assert not p.exists()
project_actions.QSettings=lambda *_:QSettings(str(p), QSettings.Format.IniFormat)
app=QApplication([])
w=MainWindow()
if sys.argv[1]=="first":
    assert w.system_action.isChecked()
    w.light_action.trigger()
elif sys.argv[1]=="light":
    assert w.light_action.isChecked() and w.diagrams.theme==LIGHT
    w.dark_action.trigger()
else:
    assert w.dark_action.isChecked() and w.diagrams.theme==DARK
w.files.settings.sync()
assert w.close()
"""
    for mode in ("first", "light", "dark"):
        subprocess.run(
            [sys.executable, "-I", "-W", "error", "-c", code, mode],
            cwd=tmp_path,
            check=True,
            timeout=30,
        )


def test_open_dialogs(qtbot: QtBot, tmp_path: Path) -> None:
    w = show(qtbot, ProjectSession())
    w.apply_theme(DARK)
    # An empty slot imports immediately. Review an existing 0° measurement.
    _start(w, full=True)
    path = _data(tmp_path, "a_0.frd")
    with patch.object(QFileDialog, "getOpenFileNames", return_value=([str(path)], "")):
        w.drivers.measurements.pages[0].buttons["files"].click()
    dialog = _dialog(w)
    w.apply_theme(LIGHT)
    assert dialog.theme == LIGHT and LIGHT.background in dialog.styleSheet()
    dialog.reject()
    w._about()
    about = w.findChild(AboutDialog)
    assert about
    w.apply_theme(DARK)
    assert about.palette().window().color() == QColor(DARK.background)
    assert DARK.accent in about.close_button.styleSheet()
    about.reject()


@pytest.mark.parametrize(
    "theme,inks,axis",
    [
        (LIGHT, "202832 245BCD C45100 008354 7741BC BC3044 827200", "202832"),
        (DARK, "E8EDF2 669DFF FFAB52 52CE96 B397F5 F27B82 D9C85C", "F0F3F6"),
    ],
)
@pytest.mark.usefixtures("six_diagrams")
def test_palette_and_multiple_plots(
    qtbot: QtBot, theme: Theme, inks: str, axis: str
) -> None:
    p = system(*[[sample(AX, i, 5 * i)] for i in range(8)])
    parts = simulation.elements(p)
    p = edit(
        p,
        *(replace(c, reference=f"D{i + 1}") for i, c in enumerate(parts)),
        *(
            c
            for c in p.active_version.circuit.components
            if not isinstance(c, DriverElement)
        ),
    )
    w = show(qtbot, ProjectSession(p))
    w.apply_theme(theme)
    delay = plot(w, Position.BOTTOM_LEFT)
    delay.show_all()
    w.diagrams.select(Position.BOTTOM_RIGHT, Kind.SPL)
    drain(qtbot, w)
    colors = [QColor("#" + v) for v in inks.split()]
    assert [driver(i, theme) for i in range(6)] == colors[1:]
    assert len({driver(i, theme).name() for i in range(12)}) == 12
    assert angular(0, theme) == QColor("#" + axis)
    assert QColor(SPATIAL["On Axis"][int(theme == DARK)]) == QColor("#" + axis)
    for panel in [w.diagrams.response, w.diagrams.phase, delay, w.diagrams.panels[-1]]:
        assert len(panel.curves) == 9
        for c, (line, _), series in zip(
            panel.curves, panel.layers, panel.inspection.series, strict=True
        ):
            rank = 0 if c.total else int(c.name.split(" · ")[0][1:])
            ink = colors[rank] if rank <= 6 else driver(rank - 1, theme)
            assert c.color(theme) == line.opts["pen"].color() == series.color == ink
    impedance = w.diagrams.impedance
    impedance.inspection.extrema.setChecked(True)
    assert len(impedance.inspection.overlay.extrema) == 2
    assert all(v[-1] == colors[1] for v in impedance.inspection.overlay.extrema)
    assert impedance.layers[0][0].opts["pen"].color() == colors[1]
    assert impedance.layers[0][1] is not None
    assert impedance.layers[0][1].opts["pen"].style() == Qt.PenStyle.DashLine


def test_measurement_colors(qtbot: QtBot) -> None:
    w = show(qtbot, ProjectSession())
    _start(w, full=True)
    area = w.drivers.measurements
    for theme, amber in [(LIGHT, "#AC5500"), (DARK, "#FFC260")]:
        w.apply_theme(theme)
        area.tabs.setCurrentIndex(0)
        assert area.impedance.inspection.series[0].color == driver(0, theme)
        assert {s.color.name() for s in area.response.inspection.series} == {
            amber.lower(),
            *(angular(a, theme, inventory=True).name() for a in [-2, 10, 100]),
        }
        area.tabs.setCurrentIndex(3)
        assert [s.color for s in area.response.inspection.series] == [
            angular(5, theme, inventory=True),
            driver(1, theme),
        ]


@pytest.mark.parametrize(
    "references", [("D1", "D2"), ("Woofer", "D2"), ("D1", "Tweeter"), ("LF", "HF")]
)
def test_two_way_symbol_colors_after_renaming(
    qtbot: QtBot, tmp_path: Path, references: tuple[str, str]
) -> None:
    s = ProjectSession(fixture(2, FRONT[:7]))
    a, b = simulation.elements(s.project)
    s.edit_component(b.component_id, "reference", "D2")
    s.edit_component(a.component_id, "reference", "D1")
    w = show(qtbot, s)
    w.apply_theme(DARK)
    expected = {a.component_id: "#669dff", b.component_id: "#ffab52"}

    def check_colors() -> None:
        drain(qtbot, w)
        assert {
            key: curve.color(DARK).name()
            for key, curve in w.results.curves.items()
            if key is not None
        } == expected

    check_colors()
    assert a.driver_id is not None
    s.rename_driver(a.driver_id, "Shared recording")
    s.assign_driver(b.component_id, a.driver_id)
    check_colors()
    original = s.project.active_version.version_id
    s.duplicate_version()
    duplicate = s.project.active_version.version_id
    for key, reference in zip(expected, references, strict=True):
        s.edit_component(key, "reference", reference)
    for version in (original, duplicate):
        s.activate_version(version)
        check_colors()
    path = tmp_path / "renamed.lss"
    s.save(path)
    s.new_project()
    assert s.open_project(path)
    parts = simulation.elements(s.project)
    assert tuple(c.reference for c in parts) == references
    assert {c.driver_id for c in parts} == {a.driver_id}
    check_colors()


def test_identity_and_inactive_reactivation(qtbot: QtBot, tmp_path: Path) -> None:
    p = fixture(2, FRONT[:7])
    s = ProjectSession(p)
    w = show(qtbot, s)
    w.apply_theme(DARK)
    a, b = simulation.elements(p)
    ranks = w.results.ranks.copy()
    assert ranks[a.component_id] != ranks[b.component_id]
    repeated = replace(b, driver_id=a.driver_id)
    assert driver_ranks((repeated, a), ranks) == ranks
    inserted = replace(DriverElement(reference="D4"), driver_id=a.driver_id)
    assert driver_ranks((inserted, a), ranks)[a.component_id] == ranks[a.component_id]
    original = w.diagrams.response
    w.results.spl_menus[Position.TOP_LEFT]._toggle(b.component_id, False)
    w.diagrams.select(Position.TOP_LEFT, Kind.IMPEDANCE)
    w.apply_theme(LIGHT)
    assert not original.curves and original.inspection.cache.image.isNull()
    w.diagrams.select(Position.TOP_LEFT, Kind.SPL)
    assert original is w.diagrams.response and original.theme == LIGHT
    assert len(original.curves) == 2
    disconnected = edit(
        p,
        *(
            replace(c, negative_node_id=None) if c.component_id == b.component_id else c
            for c in p.active_version.circuit.components
        ),
    )
    for q in (changed(p, 0.0015), disconnected, unreliable(p), p):
        s._apply(q)
        drain(qtbot, w)
        assert w.results.ranks == ranks
        if q is disconnected:
            assert a.component_id in w.results.curves
            assert b.component_id not in w.results.curves
    assert original.curves[0].color(LIGHT) == driver(ranks[a.component_id], LIGHT)
    s.duplicate_version()
    assert w.results.ranks == ranks
    path = tmp_path / "reopen.lss"
    s.save(path)
    s.new_project()
    assert s.open_project(path)
    assert w.results.ranks == ranks and w.diagrams.theme == LIGHT
    assert w.files.settings.value(KEY) == "light"
    w.reset_diagrams.trigger()
    assert w.files.settings.value(KEY) == "light"
