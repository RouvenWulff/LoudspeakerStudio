"""Crossover diagram lifetime, ownership and local preference contracts."""

import subprocess
import sys
from pathlib import Path
from threading import Event
from unittest.mock import patch

import numpy as np
import pytest
from PySide6.QtCore import QEvent, QSettings, Qt
from PySide6.QtGui import QFont
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QToolButton
from pytestqt.qtbot import QtBot
from test_component_properties import show
from test_curve_highlight import move, point
from test_live_spatial import AA, BOTH, EST, FRONT, H, fixture, toleranced
from test_native_corrections import settle
from test_sonogram_ui import drain as drain_sonograms
from test_spatial_workspace import contents, ready
from test_workspace_refinements import sweep

from loudspeakerstudio.application import simulation as app
from loudspeakerstudio.application.live import Publication, Request
from loudspeakerstudio.application.project_files import save_project
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.diagram_layout import (
    LEGACY_DEFAULTS,
    Kind,
    Position,
    Presentation,
    assignment,
)
from loudspeakerstudio.ui.diagram_workspace import PLOTS, DiagramWorkspace
from loudspeakerstudio.ui.inspection_overlay import number
from loudspeakerstudio.ui.preferences import Side
from loudspeakerstudio.ui.result_plots import SolvedDiagram, SpinoramaDiagram
from loudspeakerstudio.ui.sonogram import SonogramDiagram

pytestmark = pytest.mark.usefixtures("six_diagrams")

LEFT = Position.TOP_LEFT
RIGHT = Position.TOP_RIGHT


def flush() -> None:
    settle()
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


@pytest.mark.parametrize("kind", list(Kind))
def test_all_positions_and_identical_plots(
    qtbot: QtBot, kind: Kind, tmp_path: Path
) -> None:
    s = ProjectSession(toleranced(2) if kind == Kind.SENSITIVITY else fixture(2, FRONT))
    p = s.project
    w = show(qtbot, s)
    d = w.diagrams
    c = w.results
    snap = ready(qtbot, w)
    assert d.kinds == LEGACY_DEFAULTS
    before = tmp_path / "before.lss"
    after = tmp_path / "after.lss"
    save_project(before, p, s.simulation)
    current = s.simulation.current
    with (
        patch.object(c.live, "submit") as submit,
        patch.object(app, "solve_network") as solve,
        patch.object(app, "coherent_sum") as add,
        patch.object(c.model, "refresh") as refresh,
    ):
        for i, pos in enumerate(Position):
            previous = d.plots.copy()
            d.select(pos, kind)
            panel = d.plots[pos]
            if kind == Kind.SENSITIVITY:
                qtbot.waitUntil(lambda: not c.tolerances.busy)
            assert panel.accessibleName() == PLOTS[kind][0]
            assert all(d.plots[k] is old for k, old in previous.items() if k != pos)
            cell = d.grid.itemAtPosition(*divmod(i, 2))
            assert cell and cell.widget() is panel
            if isinstance(panel, SonogramDiagram):
                assert panel.field and 15 in panel.field.rows
            else:
                assert panel.curves
            d.select(pos, kind)
            assert panel is d.plots[pos]
        flush()
        assert sum(p.isVisible() for p in d.findChildren(SolvedDiagram)) == 6
        if kind in (Kind.HORIZONTAL_SONOGRAM, Kind.VERTICAL_SONOGRAM):
            # Wait for the full resize and raster queue, as in the sonogram tests.
            drain_sonograms(qtbot, w)
            images = [p.image for p in d.panels if isinstance(p, SonogramDiagram)]
            assert len(set(images)) == 6 and all(
                not image.pixmap().isNull() for image in images
            )
        else:
            assert len({p.layers[0][0] for p in d.panels}) == 6
        assert len({p.inspection.cache for p in d.panels}) == 6
        for panel in d.panels:
            assert len(panel.inspection.group) == 6
            assert {i.diagram for i in panel.inspection.group} == set(d.panels)
            if isinstance(panel, SonogramDiagram):
                first = d.panels[0]
                assert isinstance(first, SonogramDiagram) and panel.field is first.field
                assert panel.image.pixmap().toImage() == first.image.pixmap().toImage()
            else:
                np.testing.assert_array_equal(
                    panel.curves[0].magnitude, d.panels[0].curves[0].magnitude
                )
        w.reset_diagrams.trigger()
        flush()
        assert d.kinds == dict.fromkeys(Position, kind)
        submit.assert_not_called()
        solve.assert_not_called()
        add.assert_not_called()
        refresh.assert_not_called()
    assert c.snapshot is snap and s.simulation.current is current
    save_project(after, s.project, s.simulation)
    assert contents(before) == contents(after)
    assert s.project is p and not s.modified


def test_title_menu_keyboard_and_mouse(qtbot: QtBot) -> None:
    w = show(qtbot, sweep())
    ready(qtbot, w)
    d = w.diagrams
    original = d.response
    button = original.selector.title
    assert (
        button.accessibleName() and button.focusPolicy() == Qt.FocusPolicy.StrongFocus
    )
    menu = button.choices
    QTest.mouseClick(button, Qt.MouseButton.LeftButton)
    settle()
    assert menu.isVisible()
    assert [a.data() for a in menu.actions() if not a.isSeparator()] == [
        k.value for k in PLOTS
    ]
    assert [a.data() for a in menu.actions() if a.isChecked()] == [Kind.SPL.value]
    QTest.keyClick(menu, Qt.Key.Key_Escape)
    assert d.response is original
    for key in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Down):
        QTest.keyClick(button, key)
        assert menu.isVisible()
        QTest.keyClick(menu, Qt.Key.Key_Return)
        settle()
        assert d.response is original
    QTest.mouseClick(button, Qt.MouseButton.LeftButton)
    QTest.keyClick(menu, Qt.Key.Key_Down)
    QTest.keyClick(menu, Qt.Key.Key_Return)
    flush()
    assert d.kinds[LEFT] == Kind.PHASE
    assert d.plots[LEFT].curves


def test_local_visibility_axes_reset_and_restart(qtbot: QtBot) -> None:
    s = sweep()
    w = show(qtbot, s)
    ready(qtbot, w)
    d, c = w.diagrams, w.results
    d.select(RIGHT, Kind.SPL)
    key = next(iter(c.curves))
    c.spl_menus[LEFT]._toggle(key, False)
    assert len(d.plots[LEFT].curves) + 1 == len(d.plots[RIGHT].curves)
    level = d.plots[LEFT].link_level
    assert level and level.isChecked()
    level.trigger()
    d.plots[LEFT].adjust(1, False)
    view = d.plots[LEFT].state
    assert view != d.plots[RIGHT].state
    d.select(LEFT, Kind.IMPEDANCE)
    z = d.plots[LEFT]
    z.controls.phase.trigger()
    assert z.inspection.extrema.isChecked()
    z.inspection.extrema.trigger()
    assert z.state.show_phase and not z.inspection.extrema.isChecked()
    assert not d.plots[Position.MIDDLE_LEFT].state.show_phase
    assert d.plots[Position.MIDDLE_LEFT].inspection.extrema.isChecked()
    d.select(LEFT, Kind.SPL)
    assert d.plots[LEFT].state == view and key in c.spl_menus[LEFT].hidden
    d.select(LEFT, Kind.IMPEDANCE)
    assert (
        d.plots[LEFT].state.show_phase
        and not d.plots[LEFT].inspection.extrema.isChecked()
    )
    d.store.sync()
    restored = show(qtbot, ProjectSession(s.project))
    ready(qtbot, restored)
    layout = restored.diagrams
    assert layout.kinds == d.kinds
    assert layout.plots[LEFT].state.show_phase
    assert not layout.plots[LEFT].inspection.extrema.isChecked()
    restored.apply_theme(LIGHT)
    restored.results.preferences.set_spatial(BOTH)
    snap = ready(qtbot, restored)
    geometry = restored.geometry()
    restored.reset_diagrams.trigger()
    flush()
    assert layout.kinds == d.kinds
    assert layout.plots[LEFT].state.show_phase
    assert not layout.plots[LEFT].inspection.extrema.isChecked()
    layout.select(LEFT, Kind.SPL)
    assert layout.response.state == view
    assert key in restored.results.spl_menus[LEFT].hidden
    assert restored.results.preferences.spatial == BOTH
    assert restored.results.snapshot is snap and layout.theme == LIGHT
    assert restored.geometry() == geometry and not restored.session.modified
    layout.select(RIGHT, Kind.SPL)
    assert key not in restored.results.spl_menus[RIGHT].hidden


@pytest.mark.parametrize("shared", [False, True])
def test_legacy_impedance_choices(qtbot: QtBot, tmp_path: Path, shared: bool) -> None:
    store = QSettings(str(tmp_path / "local.ini"), QSettings.Format.IniFormat)
    store.setValue("diagrams/impedanceExtrema", shared)
    store.sync()
    w = show(qtbot, ProjectSession())
    assert w.drivers.measurements.impedance.inspection.extrema.isChecked() == shared
    assert w.diagrams.impedance.inspection.extrema.isChecked() == shared
    w.diagrams.select(LEFT, Kind.IMPEDANCE)
    assert w.diagrams.plots[LEFT].inspection.extrema.isChecked()
    original = w.diagrams.plots[Position.MIDDLE_LEFT]
    w.drivers.measurements.impedance.inspection.extrema.trigger()
    original.inspection.extrema.trigger()
    store.sync()
    assert store.value("diagrams/impedanceExtrema", type=bool) == shared
    restored = show(qtbot, ProjectSession())
    assert (
        restored.drivers.measurements.impedance.inspection.extrema.isChecked() != shared
    )
    assert (
        restored.diagrams.plots[Position.MIDDLE_LEFT].inspection.extrema.isChecked()
        != shared
    )
    assert restored.diagrams.plots[LEFT].inspection.extrema.isChecked()
    assert not restored.session.modified


def test_migration_malformed_and_duplicate_selections(
    qtbot: QtBot, tmp_path: Path
) -> None:
    store = QSettings(str(tmp_path / "local.ini"), QSettings.Format.IniFormat)
    store.setValue("directivity/HORIZONTAL", Side.BOTH.value)
    store.setValue("spinorama/hidden", [AA])
    store.setValue("diagrams/impedanceExtrema", True)
    store.setValue(assignment(LEFT), "unavailable")
    store.setValue(assignment(RIGHT), [32, 45])
    prefs = Presentation(store, LEFT, Kind.SPL)
    store.setValue(prefs.prefix + "hidden", ["bad UUID", 12])
    store.setValue(prefs.prefix + "view", '{"magnitude":[9,-3]}')
    store.setValue(assignment(Position.MIDDLE_LEFT), Kind.IMPEDANCE.value)
    store.sync()
    w = show(qtbot, sweep())
    ready(qtbot, w)
    c = w.results
    d = w.diagrams
    assert d.kinds == LEGACY_DEFAULTS and d.response.state == d.response.defaults
    assert not c.spl_menus[LEFT].hidden
    assert d.impedance.inspection.extrema.isChecked()
    assert c.preferences.sides[H] == Side.BOTH
    assert AA in c.spin_menu.hidden
    d.select(RIGHT, Kind.SPINORAMA)
    assert AA not in c.spin_menus[RIGHT].hidden
    d.select(LEFT, Kind.HORIZONTAL)
    assert c.sides[LEFT] == Side.POSITIVE
    original = Position.BOTTOM_LEFT
    assert c.sides[original] == Side.BOTH
    menu = c.direction_menus[LEFT].button.menu()
    menu.aboutToShow.emit()
    next(a for a in menu.actions() if a.text() == "Negative").trigger()
    assert c.sides[LEFT] == Side.NEGATIVE and c.sides[original] == Side.BOTH
    assert set(c.direction_menus[LEFT].available) == {-30, 0}
    c.direction_menus[LEFT]._toggle(0, False)
    d.select(LEFT, Kind.VERTICAL)
    d.select(LEFT, Kind.HORIZONTAL)
    flush()
    assert c.sides[LEFT] == Side.NEGATIVE and c.sides[original] == Side.BOTH
    assert [x.angle for x in d.plots[LEFT].curves] == [-30]
    assert any(x.angle == 0 for x in d.plots[original].curves)
    d.store.sync()
    restored = show(qtbot, sweep())
    ready(qtbot, restored)
    assert restored.results.sides == c.sides
    assert restored.results.direction_menus[LEFT].hidden == {0.0}
    assert AA not in restored.results.spin_menus[RIGHT].hidden
    assert AA in restored.results.spin_menus[Position.MIDDLE_RIGHT].hidden


def test_retired_plots_release_input_caches_and_actions(qtbot: QtBot) -> None:
    w = show(qtbot, sweep())
    ready(qtbot, w)
    d = w.diagrams
    info = d.response.inspection
    info.cursor.trigger()
    d.grab()
    assert not info.cache.image.isNull()
    move(d.response, point(d.response, 3, 80))
    move(d.response, point(d.response, 3.3, 82))
    old_action = info.diagram.selector.title.choices.actions()[1]
    d.select(LEFT, Kind.SPINORAMA)
    assert info.cache.image.isNull() and info.anchor is None
    assert info.group == (info,) and info._pending is None
    old_action.trigger()
    assert d.kinds[LEFT] == Kind.SPINORAMA
    flush()
    assert all(
        p.inspection.cursor.isChecked() and not p.inspection.overlay.text
        for p in d.panels
    )
    shells: dict[Kind, SolvedDiagram] = {}
    for i in range(24):
        kind = list(Kind)[i % 6]
        d.select(LEFT, kind)
        flush()
        assert shells.setdefault(kind, d.plots[LEFT]) is d.plots[LEFT]
        assert len(d.findChildren(SolvedDiagram)) <= 11
        for plot in d.findChildren(SolvedDiagram):
            if not plot.isVisible():
                assert (
                    not plot.curves and not plot.layers and not plot.inspection.series
                )
                assert plot.inspection.cache.image.isNull()
                assert plot.inspection.group == (plot.inspection,)
    d.select(LEFT, Kind.SPL)
    spl = w.results.spl_menus[LEFT]
    menu = spl.button.menu()
    with patch.object(spl, "_display", wraps=spl._display) as display:
        menu.aboutToShow.emit()
        next(a for a in menu.actions() if a.isCheckable()).trigger()
        display.assert_called_once_with()
    assert len(shells) == 6
    assert sum(p.isVisible() for p in d.findChildren(SolvedDiagram)) == 6
    assert all(len(p.inspection.group) == 6 for p in d.panels)


def test_workspace_deletes_all_visited_panels(
    qapp: QApplication, tmp_path: Path
) -> None:
    store = QSettings(str(tmp_path / "local.ini"), QSettings.Format.IniFormat)
    d = DiagramWorkspace(store)
    for pos in Position:
        for kind in Kind:
            d.select(pos, kind)
    plots = d.findChildren(SolvedDiagram)
    assert len(plots) == len(Position) * len(Kind)
    released = set[int]()
    for index, plot in enumerate(plots):
        plot.destroyed.connect(lambda obj=None, i=index: released.add(i))
    d.deleteLater()
    flush()
    assert released == set(range(len(plots)))


def test_late_worker_cannot_update_replaced_diagrams(
    qtbot: QtBot, tmp_path: Path
) -> None:
    s = ProjectSession(fixture(1, FRONT))
    new = fixture(3, FRONT)
    path = tmp_path / "target.lss"
    save_project(path, new)
    original = Request.calculate
    entered, release = Event(), Event()
    jobs = []

    def hold(job: Request) -> Publication:
        jobs.append(job)
        entered.set()
        assert release.wait(20)
        return original(job)

    with patch.object(Request, "calculate", hold):
        try:
            w = show(qtbot, s)
            d = w.diagrams
            assert entered.wait(5)
            for pos in Position:
                d.select(pos, Kind.HORIZONTAL)
                d.select(pos, Kind.SPINORAMA)
            s.duplicate_version()
            s.open_project(path)
            s.duplicate_version()
            s.activate_version(new.active_version.version_id)
            w.results.preferences.set_spatial(BOTH)
            flush()
            assert len(jobs) == 1 and w.results.busy
            assert all(not panel.curves for panel in d.panels)
        finally:
            release.set()
        snap = ready(qtbot, w)
        assert len(jobs) == 2 and snap.project_id == new.project_id
        assert snap.version_id == new.active_version.version_id
        assert snap.settings == BOTH
        assert (
            len(
                {
                    panel.settings_action
                    for panel in d.panels
                    if isinstance(panel, SpinoramaDiagram)
                }
            )
            == 6
        )
        for menu in w.results.spin_menus.values():
            assert EST in menu.available
            np.testing.assert_array_equal(
                menu.available[AA].magnitude, snap.quality[AA].curve.level_db
            )
        assert (
            len({id(menu.available[AA]) for menu in w.results.spin_menus.values()}) == 1
        )


@pytest.mark.parametrize("theme", [LIGHT, DARK])
def test_duplicate_cursor_data_and_cache(qtbot: QtBot, theme: Theme) -> None:
    s = ProjectSession(fixture(2, FRONT))
    w = show(qtbot, s)
    w.apply_theme(theme)
    w.results.preferences.set_spatial(BOTH)
    snap = ready(qtbot, w)
    d = w.diagrams
    d.select(LEFT, Kind.SPINORAMA)
    for pos, menu in w.results.spin_menus.items():
        name = "Estimated SPDI" if pos == LEFT else AA
        for k in menu.available:
            menu._toggle(k, k == name)
    flush()
    p = d.plots[LEFT]
    info = p.inspection
    other = d.plots[Position.MIDDLE_RIGHT]
    assert p.curves[0].index and not other.curves[0].index
    assert not p.plot.getAxis("right").isVisible()
    w.diagrams.grab()
    keys = [i.cache.image.cacheKey() for i in info.group]
    series = info.series[0]
    j = len(series.hz) // 2
    x = float(np.log10(series.hz[j]))
    y = float(series.values[j])
    move(p, point(p, x, y))
    settle()
    assert info.overlay.highlight.current is p.layers[0][0]
    assert other.inspection.overlay.highlight.current is None
    info.cursor.trigger()
    settle()
    db = snap.quality["Estimated SPDI"].curve.level_db
    assert db is not None and number(float(db[j])) + " dB" in info.overlay.text
    assert all(i.overlay.hz == info.overlay.hz for i in info.group)
    assert info.overlay.hz is not None and not other.inspection.overlay.text
    assert keys == [i.cache.image.cacheKey() for i in info.group]
    d.select(LEFT, Kind.IMPEDANCE)
    flush()
    z = d.plots[LEFT].inspection
    z.inspect(3, 8)
    assert "System" in z.overlay.text and "Ω" in z.overlay.text
    d.select(LEFT, Kind.SPINORAMA)
    flush()
    assert [c.name for c in d.plots[LEFT].curves] == ["SPDI (Estimated)"]
    assert other.curves[0].name == AA


@pytest.mark.parametrize("factor", [1.0, 1.25])
def test_header_bounds_and_control_alignment(qtbot: QtBot, factor: float) -> None:
    previous = QApplication.font()
    font = QFont(previous)
    font.setPointSizeF(previous.pointSizeF() * factor)
    QApplication.setFont(font)
    try:
        w = show(qtbot, ProjectSession(fixture(2, FRONT)))
        ready(qtbot, w)
        d = w.diagrams
        for large in (False, True):
            if large:
                w.resize(1900, 1100)
            for theme in (DARK, LIGHT):
                w.apply_theme(theme)
                flush()
                centers = []
                for p in d.panels:
                    bar = p.selector
                    controls = [
                        b for b in bar.findChildren(QToolButton) if b.isVisible()
                    ]
                    assert bar.title.text()
                    for i, b in enumerate(controls):
                        assert bar.rect().contains(b.geometry())
                        assert all(
                            not b.geometry().intersects(c.geometry())
                            for c in controls[i + 1 :]
                        )
                    if bar.curves:
                        assert bar.curves.text() == "Curves"
                        assert bar.curves.geometry().right() < p.unit.x()
                        centers.append(p.controls.plus.geometry().center().x())
                if large:
                    assert max(centers) - min(centers) <= 1
    finally:
        QApplication.setFont(previous)


def test_restart_in_separate_processes(tmp_path: Path) -> None:
    program = """
import sys
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication
from loudspeakerstudio.ui import project_actions
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.diagram_layout import Kind, Position
from loudspeakerstudio.ui.preferences import Side
app=QApplication([])
project_actions.QSettings=lambda *_:QSettings(sys.argv[1],QSettings.Format.IniFormat)
w=MainWindow()
d=w.diagrams
pos=Position.TOP_LEFT
if sys.argv[2]=="write":
    from loudspeakerstudio.ui.arrangements import Arrangement
    d.arrange(Arrangement.GRID)
    d.select(Position.BOTTOM_LEFT,Kind.HORIZONTAL)
    d.select(pos,Kind.HORIZONTAL)
    menu=w.results.direction_menus[pos].button.menu()
    menu.aboutToShow.emit()
    next(a for a in menu.actions() if a.text()==Side.BOTH.value).trigger()
    d.plots[pos].adjust(1,False)
    d.select(Position.TOP_RIGHT,Kind.SPL)
    d.store.sync()
else:
    assert d.kinds[pos]==Kind.HORIZONTAL
    assert w.results.sides[pos]==Side.BOTH
    assert w.results.sides[Position.BOTTOM_LEFT]==Side.POSITIVE
    assert d.plots[pos].state.magnitude==(65,115)
    assert d.kinds[Position.TOP_RIGHT]==Kind.SPL
    assert not w.session.modified
w.close()
"""
    for mode in ("write", "read"):
        subprocess.run(
            [
                sys.executable,
                "-W",
                "error",
                "-c",
                program,
                str(tmp_path / "prefs.ini"),
                mode,
            ],
            check=True,
        )
