"""Shared ranges, display references and lifecycle in the actual Crossover grid."""

from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
from PySide6.QtCore import QPoint, QSettings, Qt
from PySide6.QtGui import QFont, QFontMetricsF
from pytestqt.qtbot import QtBot
from test_component_properties import show, wheel
from test_curve_highlight import flat, move, point
from test_live_presentation import SEVEN, delayed
from test_live_spatial import AX, ON, changed, fixture, sample, system
from test_measurement_cursor import check_pixels
from test_native_corrections import settle
from test_spatial_workspace import ready
from test_workspace_refinements import sweep

from loudspeakerstudio.application import simulation as sim
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.simulation import AcousticReference
from loudspeakerstudio.simulation.partial import AVAILABLE_DI
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.arrangements import Arrangement
from loudspeakerstudio.ui.diagram_controls import AxisDialog
from loudspeakerstudio.ui.diagram_layout import Kind, Position, Presentation
from loudspeakerstudio.ui.diagram_view import DiagramView
from loudspeakerstudio.ui.diagram_workspace import DiagramWorkspace
from loudspeakerstudio.ui.inspection_overlay import number
from loudspeakerstudio.ui.results import _level_group

pytestmark = pytest.mark.usefixtures("six_diagrams")

LEFT = Position.TOP_LEFT
RIGHT = Position.TOP_RIGHT
FULL = (20, 20000)
LOCAL = (275.5, 4210.5)


@pytest.mark.parametrize("frequency", [False, True])
@pytest.mark.parametrize("level", [False, True])
def test_local_links_and_rejoin(qtbot: QtBot, frequency: bool, level: bool) -> None:
    session = sweep()
    w = show(qtbot, session)
    ready(qtbot, w)
    d = w.diagrams
    d.select(RIGHT, Kind.SPL)
    a, b = d.panels[:2]
    assert b.link_frequency.isChecked() and b.link_level and b.link_level.isChecked()
    b.link_frequency.setChecked(frequency)
    b.link_level.setChecked(level)
    original = b.state
    a.apply_view(replace(a.state, frequency=LOCAL, magnitude=(65, 115)))
    assert b.state.frequency == (LOCAL if frequency else original.frequency)
    assert b.state.magnitude == ((65, 115) if level else original.magnitude)
    b.link_frequency.setChecked(False)
    b.link_level.setChecked(False)
    b.apply_view(replace(b.state, frequency=(300, 700), magnitude=(50, 85)))
    assert a.state.frequency == LOCAL and a.state.magnitude == (65, 115)
    b.link_level.trigger()
    assert b.state.frequency == (300, 700) and b.state.magnitude == (65, 115)
    b.link_frequency.trigger()
    assert b.state == a.state
    assert not session.modified


@pytest.mark.parametrize("frequency", [False, True])
@pytest.mark.parametrize("level", [False, True])
def test_global_switches(qtbot: QtBot, frequency: bool, level: bool) -> None:
    session = sweep()
    w = show(qtbot, session)
    ready(qtbot, w)
    d = w.diagrams
    d.axes.frequency_enabled.setChecked(frequency)
    d.axes.level_enabled.setChecked(level)
    d.response.apply_view(
        replace(d.response.state, frequency=LOCAL, magnitude=(65, 115))
    )
    d.store.sync()
    other = show(qtbot, ProjectSession(session.project))
    ready(qtbot, other)
    restored = other.diagrams
    assert restored.axes.frequency_enabled.isChecked() == frequency
    assert restored.axes.level_enabled.isChecked() == level
    assert restored.horizontal.state.frequency == (LOCAL if frequency else FULL)
    assert restored.horizontal.state.magnitude == ((65, 115) if level else (60, 110))
    assert restored.response.state.frequency == LOCAL
    assert restored.response.state.magnitude == (65, 115)
    assert not other.session.modified


def test_single_delivery_and_no_recalculation(qtbot: QtBot) -> None:
    s = sweep()
    w = show(qtbot, s)
    snapshot = ready(qtbot, w)
    d = w.diagrams
    original = s.project
    for pos in Position:
        d.select(pos, Kind.SPL)
    settle()
    source, *others = d.panels
    events: list[DiagramView] = []
    for p in d.panels:
        p.view_changed.connect(events.append)
    port = source.plot.viewport()
    with (
        patch.object(sim, "solve_network") as solve,
        patch.object(sim, "coherent_sum") as add,
        patch.object(w.results.live, "submit") as submit,
        patch.object(w.results.model, "refresh") as refresh,
        patch.object(
            others[0], "update_display", wraps=others[0].update_display
        ) as redraw,
    ):
        wheel(port)
        assert all(p.state.magnitude == (65, 115) for p in d.panels)
        redraw.assert_called_once()
        source.apply_view(source.state)
        redraw.assert_called_once()
        wheel(port, 120, Qt.KeyboardModifier.ShiftModifier)
        assert all(p.state.magnitude == (65, 120) for p in d.panels)
        for _ in range(3):
            wheel(port, 0, pixels=QPoint(0, -20), phase=Qt.ScrollPhase.ScrollUpdate)
        assert all(p.state.magnitude == (60, 115) for p in d.panels)
        wheel(port, 0, pixels=QPoint(0, -120), phase=Qt.ScrollPhase.ScrollMomentum)
        assert len(events) == 3 and redraw.call_count == 3
        source.controls.plus.click()
        source.controls.minus.click()
        wheel(port, 120 * 30)
        assert all(p.state.magnitude == (95, 150) for p in d.panels)
        wheel(port, -120)
        assert all(p.state.magnitude == (90, 145) for p in d.panels)
        source.settings()
        dialog = source.findChild(AxisDialog)
        assert dialog
        for field, value in zip(dialog.fields, (*LOCAL, 60, 90), strict=True):
            field.setText(str(value))
        dialog.accept()
        assert all(
            p.state.frequency == LOCAL and p.state.magnitude == (60, 90)
            for p in d.panels
        )
        source.reset()
        assert all(
            p.state.frequency == FULL and p.state.magnitude == (60, 110)
            for p in d.panels
        )
        assert redraw.call_count == len(events) == 9
        for call in (solve, add, submit, refresh):
            call.assert_not_called()
    assert w.results.snapshot is snapshot and s.project is original and not s.modified


def test_independent_quantities_and_pixels(qtbot: QtBot) -> None:
    w = show(qtbot, sweep())
    ready(qtbot, w)
    d = w.diagrams
    a, z, p = d.response, d.impedance, d.phase
    assert not z.link_level and not p.link_level
    z.toggle_phase(True)
    z.apply_view(replace(z.state, phase=(-40, 90), auto_phase=False, magnitude=(3, 19)))
    p.adjust(-1, True)
    settle()
    d.grab()
    keys = [q.inspection.cache.image.cacheKey() for q in d.panels]
    a.adjust(1, False)
    assert z.state.phase == (-40, 90) and z.state.magnitude == (3, 19)
    assert p.state.magnitude == (-180, 135)
    for i, q in enumerate(d.panels):
        if q.link_level and q.curves:
            assert q.state.magnitude == (65, 115)
            assert q.inspection.cache.image.isNull()
        else:
            assert q.inspection.cache.image.cacheKey() == keys[i]
    p.apply_view(replace(p.state, frequency=LOCAL))
    assert all(q.state.frequency == LOCAL for q in d.panels)
    assert z.state.show_phase and z.state.phase == (-40, 90)
    settle()
    check_pixels(a)
    check_pixels(z)


def test_di_leaves_and_rejoins_without_reprojection_of_data(qtbot: QtBot) -> None:
    w = show(qtbot, ProjectSession(fixture(2, SEVEN)))
    ready(qtbot, w)
    d = w.diagrams
    menu = w.results.spin_menu
    panel = d.power
    assert panel.link_level
    menu.hidden = set(menu.available) - {AVAILABLE_DI}
    menu._selection_changed()
    assert panel.state.di_only and not panel.link_level.isVisible()
    panel.adjust(1, False)
    old = panel.state.magnitude
    d.response.apply_view(
        replace(d.response.state, frequency=LOCAL, magnitude=(-25, 25))
    )
    assert panel.state.frequency == LOCAL and panel.state.magnitude == old
    assert panel.state.ordinate == (-5, 25)
    curve = menu.available[AVAILABLE_DI]
    raw = curve.magnitude.copy()
    menu._toggle(ON, True)
    assert panel.link_level.isVisible() and panel.link_level.isChecked()
    assert panel.state.ordinate == (-25, 25)
    d.horizontal.adjust(1, False)
    assert panel.state.ordinate == (-20, 30)
    np.testing.assert_array_equal(panel.ordinate_values(curve), raw - 15)
    panel.inspection.cursor.trigger()
    j = int(np.searchsorted(curve.hz, 1000))
    panel.inspection.inspect(float(np.log10(curve.hz[j])), float(raw[j] - 15))
    assert number(float(raw[j])) + " dB" in panel.inspection.overlay.text
    np.testing.assert_array_equal(curve.magnitude, raw)
    menu._toggle(ON, False)
    assert (
        panel.state.ordinate == (-5, 25) and not panel.plot.getAxis("right").isVisible()
    )
    panel.reset()
    assert panel.state.ordinate == (-10, 20) and d.response.state.magnitude == (-20, 30)
    assert d.response.state.frequency == FULL


def test_detached_ranges_layout_and_restart(qtbot: QtBot) -> None:
    s = sweep()
    w = show(qtbot, s)
    ready(qtbot, w)
    d = w.diagrams
    d.select(RIGHT, Kind.SPL)
    b = d.plots[RIGHT]
    assert b.link_level
    b.link_frequency.trigger()
    b.link_level.trigger()
    b.apply_view(replace(b.state, frequency=LOCAL, magnitude=(55, 93)))
    retired = b.state
    d.reset_layout()
    assert d.plots[RIGHT] is b and b.state == retired
    assert not b.link_frequency.isChecked() and not b.link_level.isChecked()
    d.select(RIGHT, Kind.PHASE)
    d.response.adjust(1, False)
    d.impedance.apply_view(replace(d.impedance.state, frequency=(100, 8000)))
    assert b.state == retired and b.inspection.cache.image.isNull()
    d.store.sync()
    other = show(qtbot, ProjectSession(s.project))
    ready(qtbot, other)
    d = other.diagrams
    d.select(RIGHT, Kind.SPL)
    b = d.plots[RIGHT]
    assert (
        b.link_level
        and not b.link_level.isChecked()
        and not b.link_frequency.isChecked()
    )
    assert b.state == retired
    assert d.response.state.magnitude == (65, 115) and d.response.state.frequency == (
        100,
        8000,
    )
    b.reset()
    assert b.state == b.defaults and d.response.state.magnitude == (65, 115)
    b.link_level.trigger()
    assert b.state.magnitude == (65, 115) and b.state.frequency == FULL
    d.reset_layout()
    assert d.plots[RIGHT] is b and b.state.frequency == FULL
    d.select(RIGHT, Kind.PHASE)
    assert d.phase.state.frequency == (100, 8000)


def test_first_manual_legacy_view_is_migrated_once(
    qtbot: QtBot, tmp_path: Path
) -> None:
    store = QSettings(str(tmp_path / "local.ini"), QSettings.Format.IniFormat)
    Presentation(store, LEFT, Kind.SPL).save_view(
        DiagramView((51, 98), frequency=LOCAL), False
    )
    Presentation(store, Position.BOTTOM_LEFT, Kind.HORIZONTAL).save_view(
        DiagramView((44, 83), frequency=(45, 7000)), False
    )
    store.setValue("diagrams/axes/frequency", "[0, 7]")
    store.setValue("diagrams/axes/level/relative/None", "[12, 0]")
    w = show(qtbot, sweep())
    ready(qtbot, w)
    d = w.diagrams
    assert all(p.state.frequency == LOCAL for p in d.panels)
    assert all(
        p.state.magnitude == (51, 98) for p in d.panels if p.link_level and p.curves
    )
    d.horizontal.reset()
    assert d.response.state.magnitude == (60, 110)
    d.store.sync()
    w2 = show(qtbot, sweep())
    ready(qtbot, w2)
    assert w2.diagrams.response.state.magnitude == (60, 110)
    assert w2.diagrams.response.state.frequency == FULL


@pytest.mark.parametrize("theme", [DARK, LIGHT])
@pytest.mark.parametrize("factor", [1.0, 1.3])
def test_shared_ticks_across_widths_and_fonts(
    qtbot: QtBot, theme: Theme, factor: float
) -> None:
    w = show(qtbot, sweep())
    ready(qtbot, w)
    d = w.diagrams
    w.apply_theme(theme)
    f = QFont(w.font())
    f.setPointSizeF(f.pointSizeF() * factor)
    w.setFont(f)
    d.impedance.toggle_phase(True)
    sizes = []
    for width in (1600, 1160, 1159, 1160, 820, 1600):
        w.resize(width, 900)
        settle()
        labels = d.response.frequency_ticks
        assert labels and all(q.frequency_ticks == labels for q in d.panels)
        sizes.append(len(labels))
        for q in d.panels:
            assert q.frequency._tickLevels == [labels]
            metrics = QFontMetricsF(q.frequency.style["tickFont"])
            spans = q.frequency.label_spans()
            assert [text for _, _, text in spans] == [text for _, text in labels]
            assert spans[0][0] == pytest.approx(-metrics.horizontalAdvance("20") / 2)
            end = -float(q.overhang)
            for x, span, text in spans:
                assert x >= end
                assert span == pytest.approx(metrics.horizontalAdvance(text))
                end = x + span
            assert end <= q.view.width() + q.overhang
    assert sizes[1] == sizes[3] and sizes[4] < sizes[0]
    assert labels
    assert [t for _, t in labels] == [
        "20 Hz",
        "50",
        "100",
        "200",
        "500",
        "1k",
        "2k",
        "5k",
        "10k",
        "20k",
    ]
    z = d.impedance
    z.link_frequency.trigger()
    z.apply_view(replace(z.state, frequency=LOCAL))
    settle()
    assert z.frequency_ticks and z.frequency_ticks != labels
    assert all(p.frequency_ticks == labels for p in d.panels if p is not z)
    check_pixels(d.response)
    check_pixels(z)


def test_partial_band_and_narrow_views_keep_only_available_samples(
    qtbot: QtBot,
) -> None:
    w = show(qtbot, ProjectSession())
    d = w.diagrams
    a = d.response
    curve = replace(flat("Band", 86), hz=np.array([100.0, 5000.0]))
    a.display([curve], "dB rel.")
    for bounds, visible in [
        ((10, 90), False),
        ((10, 9000), True),
        ((200, 300), True),
        ((5200, 6000), False),
    ]:
        d.phase.apply_view(replace(d.phase.state, frequency=bounds))
        assert all(p.state.frequency == bounds for p in d.panels)
        assert a.layers[0][0].isVisible() == visible
        np.testing.assert_array_equal(curve.hz, [100, 5000])
        assert a.inspection.series[0].read(95, False) is None
    d.phase.apply_view(replace(d.phase.state, frequency=(200, 300)))
    a.display([replace(curve, magnitude=np.array([86.0, np.nan]))], "dB rel.")
    assert not a.layers[0][0].isVisible()
    d.phase.display([replace(curve, phase=np.array([175.0, -175.0]))], "", "°")
    assert not d.phase.traces[0].isVisible()


def test_absolute_levels_outside_view(qtbot: QtBot) -> None:
    record = sample(AX, 8, distance=1)
    w = show(qtbot, ProjectSession(system([record])))
    ready(qtbot, w)
    w.results.model.declare(
        [record], AcousticReference(calibration="absolute", voltage_rms_v=2.83)
    )
    ready(qtbot, w)
    d = w.diagrams
    assert d.response.unit.text() == "dB SPL"
    assert d.response.curves and max(d.response.curves[0].magnitude) < 60
    assert d.response.state.magnitude == (60, 110)
    assert d.horizontal.state.magnitude == (60, 110)
    assert d.horizontal.link_level
    d.horizontal.link_level.trigger()
    d.horizontal.reset()
    assert d.horizontal.state.magnitude == (60, 110)
    d.response.adjust(-1, False)
    for t in (DARK, LIGHT):
        w.apply_theme(t)
        assert d.response.state.magnitude == (55, 105)
    d.response.reset()
    assert d.response.state.magnitude == (60, 110)


def test_reference_and_calibration_boundaries(qtbot: QtBot) -> None:
    first = sample(AX, 80, distance=1)
    other = sample(AX, 81, distance=2)
    assert _level_group({False}, [first]) != _level_group({True}, [first])
    assert _level_group({False}, [first]) != _level_group({False}, [other])
    assert _level_group({False}, [first, other]) is None
    assert _level_group({True, False}, [first]) is None
    s = ProjectSession(system([first]))
    w = show(qtbot, s)
    ready(qtbot, w)
    d = w.diagrams
    d.response.adjust(1, False)
    assert d.power.state.magnitude == (65, 115)
    w.results.model.declare(
        [first], AcousticReference(calibration="absolute", voltage_rms_v=2.83)
    )
    ready(qtbot, w)
    assert d.response.unit.text() == "dB SPL"
    assert d.response.state.magnitude == (60, 110)
    d.power.adjust(-1, False)
    assert d.response.state.magnitude == (55, 105)
    w.results.model.declare([first], AcousticReference())
    ready(qtbot, w)
    assert d.response.state.magnitude == (65, 115)
    assert d.power.state.magnitude == (65, 115)


def test_navigation_during_publication_and_version_switch(qtbot: QtBot) -> None:
    p = fixture(2, SEVEN)
    session = ProjectSession(p)
    w = show(qtbot, session)
    ready(qtbot, w)
    d = w.diagrams
    with delayed() as started:
        session._apply(changed(p, 0.0012))
        assert started.wait(5)
        assert d.power.inspection.paused
        d.response.apply_view(
            replace(d.response.state, magnitude=(-15, 25), frequency=LOCAL)
        )
        assert d.power.state.frequency == LOCAL and d.power.state.magnitude == (-15, 25)
        assert not d.power.inspection.series
        session.duplicate_version()
    snap = ready(qtbot, w)
    assert snap.version_id == session.project.active_version.version_id
    assert all(q.state.frequency == LOCAL for q in d.panels)
    assert all(q.state.magnitude == (-15, 25) for q in d.panels if q.link_level)
    assert not d.power.inspection.paused


def test_active_cursor_and_detached_hover(qtbot: QtBot) -> None:
    w = show(qtbot, sweep())
    ready(qtbot, w)
    d = w.diagrams
    a = d.response
    a.inspection.cursor.trigger()
    move(a, point(a, 3, 80))
    settle()
    assert a.inspection.overlay.text
    d.horizontal.apply_view(
        replace(d.horizontal.state, frequency=(100, 10000), magnitude=(65, 115))
    )
    settle()
    hz = a.inspection.overlay.hz
    assert hz is not None and 100 <= hz <= 10000
    assert all(p.inspection.overlay.hz == hz for p in d.panels)
    check_pixels(a)
    a.inspection.cursor.trigger()
    assert a.link_level
    a.link_level.trigger()
    move(a, point(a, 3, 80))
    settle()
    assert a.inspection.overlay.highlight.current
    d.horizontal.adjust(1, False)
    assert a.inspection.overlay.highlight.current
    assert a.state.magnitude == (65, 115)
    w.drivers_button.click()
    shared = d.axes.frequency
    driver = w.drivers.measurements.response
    driver.apply_view(replace(driver.state, frequency=(90, 3000)))
    assert d.axes.frequency == shared
    assert not any(
        action.text().startswith("Link ") for action in driver.controls.menu.actions()
    )


@pytest.mark.parametrize("cycle", range(3))
def test_retired_shells_and_hidden_views(
    qtbot: QtBot, tmp_path: Path, cycle: int
) -> None:
    d = DiagramWorkspace(
        QSettings(str(tmp_path / f"shell{cycle}.ini"), QSettings.Format.IniFormat)
    )
    d.arrange(Arrangement.GRID)
    qtbot.addWidget(d)
    d.show()
    settle()
    panel = d.response
    delivered: list[DiagramView] = []
    panel.view_changed.connect(delivered.append)
    for _ in range(5):
        d.select(LEFT, Kind.PHASE)
        assert panel.isHidden()
        before = panel.state
        d.horizontal.adjust(1, False)
        assert panel.state == before
        d.select(LEFT, Kind.SPL)
        assert (
            d.response is panel
            and panel.state.magnitude == d.horizontal.state.magnitude
        )
        panel.adjust(-1, False)
    assert len(delivered) == 5
    panel.hide()
    d.phase.apply_view(replace(d.phase.state, frequency=LOCAL))
    assert panel.state.frequency == FULL
    panel.show()
    settle()
    assert panel.state.frequency == LOCAL
    assert panel.frequency_ticks == d.phase.frequency_ticks
    assert not d.axes._labels.isActive()
    d.close()


def test_density_change_does_not_capture_twice(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    from collections import Counter

    from PySide6.QtGui import QPainter

    from loudspeakerstudio.ui.plot_cache import PlotCache

    counts: Counter[PlotCache] = Counter()
    original = PlotCache.draw

    def draw(cache: PlotCache, painter: QPainter) -> None:
        if cache.image.isNull():
            counts[cache] += 1
        original(cache, painter)

    monkeypatch.setattr(PlotCache, "draw", draw)
    w = show(qtbot, sweep())
    ready(qtbot, w)
    settle()
    d = w.diagrams
    before = d.response.frequency_ticks
    counts.clear()
    w.resize(1600, 900)
    settle()
    assert before != d.response.frequency_ticks
    assert [counts[q.inspection.cache] for q in d.panels] == [1] * 6
    counts.clear()
    d.response.apply_view(d.response.state)
    settle()
    assert not counts


def test_all_hidden_and_detached_di_return(qtbot: QtBot) -> None:
    w = show(qtbot, ProjectSession(fixture(2, SEVEN)))
    ready(qtbot, w)
    menu = w.results.spin_menu
    d = w.diagrams
    panel = d.power
    assert panel.link_level
    menu.hidden = set(menu.available)
    menu._selection_changed()
    assert not panel.curves
    d.response.apply_view(replace(d.response.state, magnitude=(-30, 30)))
    assert panel.state.magnitude == (-30, 30)
    panel.link_level.trigger()
    panel.adjust(1, False)
    menu._toggle(AVAILABLE_DI, True)
    panel.adjust(1, True)
    d.response.adjust(-1, False)
    assert panel.state.di_only
    menu._toggle(ON, True)
    assert panel.state.magnitude == (-25, 35) and panel.state.directivity == (-10, 25)
    assert not panel.link_level.isChecked()
    panel.link_level.trigger()
    assert panel.state.magnitude == (-35, 25)
    assert panel.state.directivity == (-10, 25)
