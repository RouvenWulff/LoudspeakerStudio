"""Cross the scientific, worker, project and diagram boundaries together."""

import json
import subprocess
import sys
from dataclasses import replace
from itertools import product
from pathlib import Path
from threading import Event, get_ident
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np
import pytest
from PySide6.QtCore import QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QTextBrowser
from pytestqt.qtbot import QtBot
from test_component_properties import show
from test_live_spatial import (
    AA,
    ALL,
    AX,
    BOTH,
    EST,
    FRONT,
    ON,
    SP,
    H,
    V,
    changed,
    data,
    fixture,
    sample,
    system,
)
from test_native_corrections import settle

from loudspeakerstudio.application import simulation as app
from loudspeakerstudio.application.live import Publication, Request
from loudspeakerstudio.application.project_files import save_project
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.spatial import SpatialSettings, SpatialSnapshot
from loudspeakerstudio.models import Polarity
from loudspeakerstudio.simulation import solve_network
from loudspeakerstudio.simulation.spatial import Direction
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.inspection_overlay import _place, number
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.preferences import Side, visible_rect
from loudspeakerstudio.ui.spatial_details import describe

pytestmark = pytest.mark.usefixtures("six_diagrams")


def ready(qtbot: QtBot, w: MainWindow) -> SpatialSnapshot:
    qtbot.waitUntil(lambda: not w.results.busy, timeout=10000)
    snap = w.results.snapshot
    assert snap is not None
    return snap


def contents(path: Path) -> dict[str, bytes]:
    with ZipFile(path) as archive:
        return {k: archive.read(k) for k in archive.namelist()}


def test_local_choices_and_unchanged_project(qtbot: QtBot, tmp_path: Path) -> None:
    p = fixture(2, FRONT)
    s = ProjectSession(p)
    w = show(qtbot, s)
    c = w.results
    pref = c.preferences
    initial = ready(qtbot, w)
    assert pref.spatial == initial.settings == SpatialSettings()
    assert pref.sides == {H: Side.POSITIVE, V: Side.POSITIVE}
    for plane in (H, V):
        menu = c.angle_menus[plane].button.menu()
        menu.aboutToShow.emit()
        assert [
            a.text() for a in menu.actions() if a.isChecked() and a.actionGroup()
        ] == ["Positive"]
        pref.set_side(plane, Side.BOTH)
    original = c.model.current
    path = tmp_path / "test.lss"
    save_project(path, p, c.model)
    before = contents(path)
    assert json.loads(before["manifest.json"])["schema"] == 3
    with patch.object(app, "solve_network", wraps=solve_network) as solve:
        w.diagrams.power.settings_action.trigger()
        dialog = w.diagrams.power.findChild(QDialog)
        assert (
            dialog and dialog.isVisible() and len(dialog.findChildren(QCheckBox)) == 3
        )
        dialog.reject()
        assert c.snapshot is initial and not c.busy
        for h, v, e in product((False, True), repeat=3):
            config = SpatialSettings(horizontal=h, vertical=v, estimate_rear=e)
            pref.set_spatial(config)
            snap = ready(qtbot, w)
            assert snap.settings == config
            assert snap.quality[EST].available == (h and v and e)
            assert (-15 in c.angle_menus[H].available) == h
            assert (-15 in c.angle_menus[V].available) == v
            assert c.model.current is original and s.project is p and not s.modified
        solve.assert_not_called()
    save_project(path, s.project, c.model)
    assert before == contents(path)
    pref.set_side(V, Side.NEGATIVE)
    w.apply_theme(LIGHT)
    w.drivers_button.click()
    w.workspace.click()
    s.duplicate_version()
    assert ready(qtbot, w).version_id != p.active_version.version_id
    s.activate_version(p.active_version.version_id)
    assert ready(qtbot, w).settings == BOTH
    s.new_project()
    assert c.snapshot is None and not c.busy
    assert s.open_project(path)
    assert ready(qtbot, w).settings == BOTH and pref.sides[V] == Side.NEGATIVE
    assert not s.modified and contents(path) == before


def test_restart_and_corrupt_preferences(tmp_path: Path) -> None:
    script = """
from PySide6.QtCore import QSettings
from loudspeakerstudio.ui.preferences import Preferences,Side,MeasurementPlane
from loudspeakerstudio.application.spatial import SpatialSettings
import sys
store=QSettings(sys.argv[1],QSettings.Format.IniFormat)
p=Preferences(store,lambda:None,lambda plane:None)
h=MeasurementPlane.HORIZONTAL
v=MeasurementPlane.VERTICAL
from loudspeakerstudio.ui.spatial_details import AAEA
if sys.argv[2]=="write":
    p.set_spatial(SpatialSettings(vertical=True,estimate_rear=True))
    assert p.sides[h]==p.sides[v]==Side.POSITIVE and not p.hidden_spinorama()
    p.set_side(h,Side.BOTH)
    p.set_side(v,Side.NEGATIVE)
    p.save_hidden_spinorama({AAEA})
elif sys.argv[2]=="read":
    assert p.spatial==SpatialSettings(vertical=True,estimate_rear=True)
    assert p.sides[h]==Side.BOTH and p.sides[v]==Side.NEGATIVE
    assert p.hidden_spinorama()=={AAEA}
    p.save_hidden_spinorama(set())
    store.setValue("directivity/HORIZONTAL","invalid")
    store.setValue("spatial/vertical","yes")
    store.setValue("spatial/rearE90v1",3)
else:
    assert p.spatial==SpatialSettings() and p.sides[h]==Side.POSITIVE
    assert not p.hidden_spinorama() and p.sides[v]==Side.NEGATIVE
store.sync()
"""
    for mode in ("write", "read", "recover"):
        subprocess.run(
            [
                sys.executable,
                "-W",
                "error",
                "-c",
                script,
                str(tmp_path / "local.ini"),
                mode,
            ],
            check=True,
        )


@pytest.mark.parametrize("full", [True, False])
def test_spatial_diagram_and_filters(qtbot: QtBot, full: bool) -> None:
    p = fixture(3, ALL if full else FRONT)
    s = ProjectSession(p)
    w = show(qtbot, s)
    c = w.results
    c.preferences.set_spatial(BOTH)
    snap = ready(qtbot, w)
    direct = app.WorkspaceSimulation().spatial(p, BOTH)
    panel = w.diagrams.power
    assert not panel.plot.getAxis("right").isVisible()
    assert panel.unit.text() == "dB rel."
    assert panel.view.width() == w.diagrams.vertical.view.width()
    assert AA in c.spin_menu.available and AA not in c.spin_menu.hidden
    aa = next(i for i, curve in enumerate(panel.curves) if curve.name == AA)
    assert panel.traces[aa].opts["pen"].style() == Qt.PenStyle.SolidLine
    assert (SP in c.spin_menu.available) == full
    assert (EST in c.spin_menu.available) != full
    for name, curve in c.spin_menu.available.items():
        np.testing.assert_array_equal(curve.magnitude, data(direct, name))
        np.testing.assert_array_equal(curve.hz, direct.quality[name].curve.frequency_hz)
    if not full:
        assert {"Early Reflections", "PIR", "ERDI"}.isdisjoint(c.spin_menu.available)
        assert "37/70" in describe(snap.quality[EST])
        assert "53.94%" in describe(snap.quality[EST])
        explanation = describe(snap.quality[EST])
        assert "E90" in explanation and "Unvalidated below 500 Hz" in explanation
        assert "_" not in explanation
    with patch.object(c.live, "submit") as submit:
        for theme in (DARK, LIGHT):
            w.apply_theme(theme)
            for plane in (H, V):
                c.preferences.set_side(plane, Side.BOTH)
                m = c.angle_menus[plane]
                a = 10 if full else 15
                assert len(m.available) == (36 if full else 13)
                assert m.available[-a].color(theme) == m.available[a].color(theme)
                assert m.available[-a].dashed and not m.available[a].dashed
                assert ("symmetry" in m.available[-a].origin) != full
                assert (
                    np.array_equal(m.available[a].magnitude, m.available[-a].magnitude)
                    != full
                )
                m._toggle(0, False)
                width = m.button.width()
                for side in (Side.NEGATIVE, Side.POSITIVE, Side.BOTH):
                    menu = m.button.menu()
                    menu.aboutToShow.emit()
                    action = next(x for x in menu.actions() if x.text() == side.value)
                    action.trigger()
                    assert c.preferences.sides[plane] == side
                    assert (
                        action.isChecked()
                        and m.button.text() == "Curves"
                        and m.button.width() == width
                    )
                    assert not any(curve.total for curve in m.panel.curves)
                    if side != Side.BOTH:
                        assert (a in m.available) == (side == Side.POSITIVE)
                        assert (-a in m.available) == (side == Side.NEGATIVE)
                        assert not any(curve.dashed for curve in m.panel.curves)
                m._toggle(0, True)
        c.spin_menu._populate()
        c.spin_menu.button.menu().actions()[0].trigger()
        assert any(curve.name == AA for curve in panel.curves)
        c._details()
        text = panel.findChild(QTextBrowser)
        picker = panel.findChild(QComboBox)
        assert picker
        picker.setCurrentIndex(list(snap.quality).index(SP))
        assert text and "supported weight" in text.toPlainText()
        index = next(i for i, curve in enumerate(panel.curves) if curve.index)
        width = panel.view.width()
        panel.apply_view(replace(panel.state, directivity=(-5, 15)))
        panel.adjust(1, False)
        settle()
        assert panel.view.width() == width
        info = panel.inspection
        line = info.series[index]
        f = float(line.hz[120])
        info.cursor.setChecked(True)
        info.inspect(np.log10(f), float(line.values[120]))
        assert line.name in info.overlay.text
        assert (
            number(float(panel.curves[index].magnitude[120])) + " dB"
            in info.overlay.text
        )
        assert info.overlay.highlight.current is panel.traces[index]
        assert w.diagrams.response.inspection.overlay.hz == info.overlay.hz
        panel.reset()
        assert panel.state.directivity == (-5, 15)
        submit.assert_not_called()
    assert s.project is p and not s.modified


def test_only_latest_snapshot_is_published(qtbot: QtBot, tmp_path: Path) -> None:
    p = fixture(2, FRONT)
    target = changed(fixture(3, FRONT), 0.002)
    path = tmp_path / "new.lss"
    save_project(path, target)
    s = ProjectSession(p)
    entered, release = Event(), Event()
    calls = []
    gui = get_ident()
    original = Request.calculate

    def hold(job: Request) -> Publication:
        assert get_ident() != gui
        calls.append(job)
        entered.set()
        assert release.wait(10)
        return original(job)

    with patch.object(Request, "calculate", hold):
        try:
            w = show(qtbot, s)
            assert entered.wait(5)
            c = w.results
            for i in range(10):
                s._apply(changed(p, 0.0011 + i * 0.0001))
            s.duplicate_version()
            s.activate_version(p.active_version.version_id)
            s.new_project()
            assert s.open_project(path)
            c.preferences.set_spatial(BOTH)
            assert c.busy and c.snapshot is None and not w.diagrams.power.curves
            assert len(calls) == 1 and calls[0].project is p
            assert calls[0].owner.on_reference_change is None
            assert calls[0].owner.metadata is not c.model.metadata
        finally:
            release.set()
        result = ready(qtbot, w)
        assert len(calls) == 2 and result.project_id == target.project_id
        reference = app.WorkspaceSimulation().spatial(target, BOTH)
        np.testing.assert_array_equal(data(result, EST), data(reference, EST))


def test_close_with_worker(qtbot: QtBot) -> None:
    w = show(qtbot, ProjectSession(fixture(4)))
    c = w.results
    c.preferences.set_spatial(BOTH)
    w.close()
    assert c.live.closed and not c.timer.isActive() and c.live.pending is None
    assert not c.busy and c.live.poll() is None


def test_unavailable_and_cancellation(qtbot: QtBot) -> None:
    series = [sample(d) for d in ALL]
    p = system(series, series)
    p = p.set_polarity(
        p.active_version.version_id, p.drivers[1].driver_id, Polarity.INVERTED
    )
    s = ProjectSession(p)
    w = show(qtbot, s)
    ready(qtbot, w)
    assert np.isnan(w.results.spin_menu.available["SPDI"].magnitude).all()
    assert not any(t.isVisible() for t in w.diagrams.power.traces)
    s._apply(system([sample(AX, phase=None)]))
    snap = ready(qtbot, w)
    assert ON not in w.results.spin_menu.available
    assert "phase" in describe(snap.quality[ON]).lower()
    s._apply(fixture(2, [*FRONT, Direction(H, 120)]))
    w.results.preferences.set_spatial(BOTH)
    assert not ready(qtbot, w).quality[EST].available


def test_window_restart(qtbot: QtBot) -> None:
    w = show(qtbot, ProjectSession())
    w.setGeometry(20, 25, 850, 650)
    settle()
    normal = w.geometry()
    w.showMaximized()
    settle()
    w.close()
    assert w.files.settings.value("window/normal") == normal
    # Qt Offscreen's default 800 px desktop is narrower than the window minimum.
    with patch("loudspeakerstudio.ui.preferences.QGuiApplication") as desktop:
        desktop.screens.return_value = [desktop.primaryScreen()]
        desktop.primaryScreen.return_value.availableGeometry.return_value = QRect(
            0, 0, 1440, 900
        )
        other = MainWindow()
    qtbot.addWidget(other)
    assert other.isMaximized()
    other.showNormal()
    settle()
    assert other.geometry() == normal
    assert not other.session.modified


@pytest.mark.parametrize(
    "saved",
    [
        QRect(),
        QRect(-2000, -10, 1500, 1200),
        QRect(1000, 0, 800, 600),
        QRect(30, 40, 40, 10),
    ],
)
def test_screen_recovery(saved: QRect) -> None:
    screens = [QRect(0, 45, 1440, 840), QRect(-1024, 0, 1024, 768)]
    result = visible_rect(saved, screens, QSize(820, 600))
    assert any(screen.contains(result) for screen in screens)
    assert result.width() >= 820 and result.height() >= 600


@pytest.mark.parametrize("size", [(112, 54), (58, 38), (190, 90)])
def test_monotonic_tip_with_original_horizontal_choices(size: tuple[int, int]) -> None:
    width, height = size
    bounds = QRectF(0, 0, 320, 200)
    for x in (20, 210, 310):
        for y in [*range(5, 200, 5), *range(195, 0, -5)]:
            p = QPointF(x, y)
            occupied = [QRectF(x - 7, y - 7, 14, 14), QRectF(x - 5, y - 39, 10, 10)]
            box = _place(bounds, p, width, height, occupied)
            assert bounds.contains(box)
            assert box.top() == max(0, y - height - 9)
            if x == 210 and y == 100 and size == (112, 54):
                assert box.left() == 208
            # Recorded horizontal positions from the original collision scorer.
            if y == 5 and x == 20:
                assert box.left() == 0
            if y == 5 and x == 310:
                assert box.right() == 320
            if x == 20 and y == 195:
                assert box.left() == 30
            if x == 310 and y == 195:
                assert box.right() == 300


def test_permission_and_reference_scope(qtbot: QtBot) -> None:
    from loudspeakerstudio.simulation import AcousticReference

    series = [
        sample(d, limits=(120, 8000) if d == Direction(H, 15) else (20, 20000))
        for d in FRONT
    ]
    p = system(series)
    w = show(qtbot, ProjectSession(p))
    c = w.results
    c.preferences.set_spatial(BOTH)
    assert not ready(qtbot, w).quality[EST].available
    c.model.set_decision(p, (H, 15), app.Confirmation(reduced=True))
    snap = ready(qtbot, w)
    assert snap.quality[EST].estimated
    assert tuple(c.spin_menu.available[EST].hz[[0, -1]]) == (120, 8000)
    assert tuple(c.spin_menu.available[ON].hz[[0, -1]]) == (20, 20000)
    with patch.object(app, "solve_network", wraps=solve_network) as solve:
        c.preferences.set_spatial(replace(BOTH, estimate_rear=False))
        assert not ready(qtbot, w).quality[EST].available
        solve.assert_not_called()
    w.session._apply(system([sample(AX)], [sample(AX)]))
    ready(qtbot, w)
    recording = w.session.project.drivers[0].definition.acoustic_measurements[0]
    c.model.declare(
        [recording], AcousticReference(calibration="absolute", voltage_rms_v=1)
    )
    c.preferences.set_spatial(BOTH)
    conflict = ready(qtbot, w)
    assert not conflict.quality[ON].available
    assert "Incompatible measurement references" in describe(conflict.quality[EST])
    assert c.model.current.electrical


def test_settings_dialog_and_irregular_sweep(qtbot: QtBot) -> None:
    p = system([sample(AX), sample(Direction(H, 17.5))])
    w = show(qtbot, ProjectSession(p))
    c = w.results
    ready(qtbot, w)
    w.diagrams.power.settings_action.trigger()
    dialog = w.diagrams.power.findChild(QDialog)
    assert dialog
    dialog.findChildren(QCheckBox)[0].click()
    dialog.accept()
    assert ready(qtbot, w).settings == SpatialSettings(horizontal=True)
    assert set(c.angle_menus[H].available) == {0, 17.5}
    c.preferences.set_side(H, Side.BOTH)
    assert set(c.angle_menus[H].available) == {-17.5, 0, 17.5}
    assert set(c.angle_menus[V].available) == {0}
    assert not w.session.modified


def test_index_gaps_and_reprojection(qtbot: QtBot) -> None:
    from loudspeakerstudio.ui.result_plots import Curve, SpinoramaDiagram

    panel = SpinoramaDiagram("Spinorama", "dB", (60, 110, 5))
    qtbot.addWidget(panel)
    hz = np.geomspace(20, 20000, 8)
    db = np.array([1.0, 2.0, np.nan, 3.0, 4.0, np.inf, -np.inf, 5.0])
    panel.display([Curve("SPDI", hz, db, np.empty(0), index=True)], "", "dB")
    for limits in [(-10.0, 20.0), (-2.0, 12.0)]:
        panel.apply_view(replace(panel.state, directivity=limits))
        series = panel.inspection.series[0]
        np.testing.assert_array_equal(
            panel.traces[0].curve.opts["connect"], [1, 0, 0, 1, 0, 0, 0, 0]
        )
        assert series.read(float(hz[2]), False) is None
        assert series.read(float(np.sqrt(hz[2] * hz[3])), False) is None
        for i in [0, 1, 3, 4, 7]:
            value, unit = panel.tip_value(0, float(series.values[i]))
            assert value == pytest.approx(db[i], abs=1e-12, rel=0) and unit == "dB"


def test_minimum_headers_and_large_font(qtbot: QtBot) -> None:
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication

    previous = QApplication.font()
    larger = QFont(previous)
    larger.setPointSizeF(max(previous.pointSizeF() * 1.25, 14))
    QApplication.setFont(larger)
    try:
        w = show(qtbot, ProjectSession(fixture(2, FRONT)))
        c = w.results
        ready(qtbot, w)
        for size in (w.minimumSize(), QSize(1500, 1000)):
            w.resize(size)
            settle()
            before = w.splitter.sizes()
            for theme in (DARK, LIGHT):
                w.apply_theme(theme)
                c.preferences.set_spatial(BOTH if theme == DARK else SpatialSettings())
                ready(qtbot, w)
                settle()
                assert before == w.splitter.sizes()
                for button in (
                    w.diagrams.power.selector.title,
                    c.spin_menu.button,
                    *(m.button for m in c.angle_menus.values()),
                ):
                    parent = button.parentWidget()
                    assert (
                        parent
                        and button.isVisible()
                        and parent.rect().contains(button.geometry())
                    )
                for plane, menu in c.angle_menus.items():
                    button = menu.button
                    rect = button.geometry()
                    for side in Side:
                        c.preferences.set_side(plane, side)
                        settle()
                        assert button.geometry() == rect and button.text() == "Curves"
                        assert (
                            menu.directions
                            and menu.directions.checkedAction().text() == side.value
                        )
                        assert button.sizeHint().width() <= button.width()
                        assert not rect.intersects(menu.panel.unit.geometry())
                        assert not rect.intersects(menu.panel.title.geometry())
                        label = menu.panel.title
                        assert label.width() >= label.fontMetrics().horizontalAdvance(
                            label.text()
                        )
                title = w.diagrams.power.title
                assert title.width() >= title.fontMetrics().horizontalAdvance(
                    title.text()
                )
    finally:
        QApplication.setFont(previous)


def test_horizontal_only_explanation_and_curve_choices(qtbot: QtBot) -> None:
    p = fixture(2, FRONT[:7])
    session = ProjectSession(p)
    w = show(qtbot, session)
    c = w.results
    pref = c.preferences
    panel = w.diagrams.power
    assert "Rear estimation is off" in describe(ready(qtbot, w).quality[EST])
    pref.set_spatial(BOTH)
    result = ready(qtbot, w)
    assert AA in c.spin_menu.available and EST not in c.spin_menu.available
    assert any(line.name == AA for line in panel.curves)
    assert "Missing vertical front coverage" in describe(result.quality[EST])
    assert "Missing vertical front coverage" in describe(
        result.quality["Estimated SPDI"]
    )
    assert any("Missing vertical front coverage" in x for x in c.spin_menu.problems)
    with patch.object(c.live, "submit") as submit:
        c.spin_menu._populate()
        action = next(a for a in c.spin_menu.button.menu().actions() if a.text() == AA)
        assert action.isChecked()
        action.trigger()
        assert pref.hidden_spinorama() == {AA}
        assert not any(line.name == AA for line in panel.curves)
        w.apply_theme(LIGHT)
        assert c.snapshot is result and session.project is p and not session.modified
        submit.assert_not_called()
    session.new_project()
    session._apply(p)
    assert w.pages.currentWidget() is w.drivers
    assert not c.busy and c.snapshot is None and not panel.curves
    w.workspace.click()
    ready(qtbot, w)
    assert not any(line.name == AA for line in panel.curves)
    restored = show(qtbot, ProjectSession(p))
    ready(qtbot, restored)
    menu = restored.results.spin_menu
    assert AA in menu.hidden and all(line.name != AA for line in menu.panel.curves)
    with patch.object(restored.results.live, "submit") as submit:
        menu._populate()
        menu.button.menu().actions()[0].trigger()
        assert not restored.results.preferences.hidden_spinorama()
        assert any(line.name == AA for line in menu.panel.curves)
        submit.assert_not_called()


@pytest.mark.parametrize(
    ("directions", "expected"),
    [
        ([AX, *FRONT[7:]], "Missing horizontal front coverage"),
        ([AX], "Missing horizontal and vertical front coverage"),
        (FRONT[:-1], "Incomplete vertical front coverage"),
        (FRONT[0:5] + FRONT[7:-1], "Incomplete front coverage"),
        ([*FRONT, Direction(H, 120)], "partial rear coverage"),
        (ALL, "Regular Sound Power is already available"),
    ],
)
def test_e90_explanation(directions: list[Direction], expected: str) -> None:
    snapshot = app.WorkspaceSimulation().spatial(fixture(2, directions), BOTH)
    for key in (EST, "Estimated SPDI"):
        quality = snapshot.quality[key]
        explanation = describe(quality)
        assert not quality.available and expected in explanation
        assert "_" not in explanation


def test_compact_options(qtbot: QtBot) -> None:
    from PySide6.QtWidgets import QLabel

    w = show(qtbot, ProjectSession())
    c = w.results
    with patch.object(c.live, "submit") as submit:
        w.diagrams.power.settings_action.trigger()
        dialog = w.diagrams.power.findChild(QDialog)
        assert dialog
        boxes = dialog.findChildren(QCheckBox)
        assert [box.text() for box in boxes] == [
            "Assume horizontal symmetry",
            "Assume vertical symmetry",
            "Estimate rear radiation",
        ]
        assert all(
            not box.isChecked() and box.toolTip() and box.accessibleDescription()
            for box in boxes
        )
        labels = dialog.findChildren(QLabel)
        assert (
            len(labels) == 1
            and "E90" in labels[0].text()
            and "forward-radiating" in labels[0].text()
        )
        dialog.reject()
        submit.assert_not_called()


@pytest.mark.parametrize("theme", [DARK, LIGHT])
def test_index_hover_without_right_axis(qtbot: QtBot, theme: Theme) -> None:
    from test_curve_highlight import move, point

    from loudspeakerstudio.ui.result_plots import Curve, SpinoramaDiagram

    d = SpinoramaDiagram("Spinorama", "dB", (60, 110, 5))
    qtbot.addWidget(d)
    d.resize(470, 280)
    d.show()
    d.apply_theme(theme)
    hz = np.array([20.0, 20000.0])
    db = np.array([3.0, 3.0])
    d.display(
        [Curve("SPDI", hz, db, np.empty(0), index=True, dashed=True)], "", "dB rel."
    )
    settle()
    info = d.inspection
    assert not d.plot.getAxis("right").isVisible()
    width = d.view.width()
    for limits in [(-10.0, 20.0), (-5.0, 5.0)]:
        d.apply_view(replace(d.state, directivity=limits))
        settle()
        assert d.state.di_only and d.state.ordinate == limits
        y = 3.0
        position = point(d, 3, y)
        move(d, position)
        settle()
        assert info.overlay.highlight.current is d.traces[0] and not info.overlay.text
        info.cursor.trigger()
        settle()
        assert "SPDI" in info.overlay.text and number(3) + " dB" in info.overlay.text
        assert "rel." not in info.overlay.text
        info.cursor.trigger()
        assert d.view.width() == width
    np.testing.assert_array_equal(db, [3.0, 3.0])
