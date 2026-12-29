"""On-axis time curves, independent selection and lazy result ownership."""

import gc
import re
import weakref
from dataclasses import replace
from unittest.mock import patch

import numpy as np
import pytest
from PySide6.QtCore import QEvent, QLocale, Qt
from PySide6.QtWidgets import QApplication, QDialog
from pytestqt.qtbot import QtBot
from test_component_properties import show, wheel
from test_curve_highlight import move, point
from test_error_presentation import unreliable
from test_live_spatial import AX, FRONT, changed, fixture, sample, system
from test_native_corrections import settle

from loudspeakerstudio.application.delay import Source, inputs
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import AcousticMeasurement, DriverSimulationSettings
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.delay_diagram import DelayDiagram
from loudspeakerstudio.ui.diagram_layout import DEFAULTS, Kind, Position
from loudspeakerstudio.ui.main_window import MainWindow

pytestmark = pytest.mark.usefixtures("six_diagrams")


def drain(qtbot: QtBot, w: MainWindow) -> None:
    qtbot.waitUntil(
        lambda: not (w.results.busy or w.results.maps.busy),
        timeout=10000,
    )
    settle()


def plot(w: MainWindow, pos: Position = Position.TOP_LEFT) -> DelayDiagram:
    w.diagrams.select(pos, Kind.DELAY)
    panel = w.diagrams.plots[pos]
    assert isinstance(panel, DelayDiagram)
    return panel


def test_lazy_shared_curves_and_retirement(qtbot: QtBot) -> None:
    s = ProjectSession(fixture(2, FRONT[:7]))
    w = show(qtbot, s)
    drain(qtbot, w)
    delays = w.results.delays
    assert not delays.sources and not delays.cache
    with patch.object(Source, "reconstructed", side_effect=AssertionError):
        panels = [plot(w, pos) for pos in Position]
    a, b = panels[:2]
    assert list(delays.cache) == [None]
    assert all(p.curves == a.curves for p in panels)
    assert a.unit.text() == "ms" and a.state.magnitude == (-2, 8)
    with (
        patch.object(s.simulation, "refresh") as refresh,
        patch.object(w.results.live, "submit") as submit,
        patch.object(Source, "reconstructed", side_effect=AssertionError) as work,
        patch.object(
            Source, "measured", autospec=True, side_effect=Source.measured
        ) as measure,
    ):
        for p in panels:
            p.show_all()
        drain(qtbot, w)
        assert measure.call_count == 2
        assert all(p.curves == a.curves for p in panels)
        assert len(a.curves) == 3 and a.curves[0].total
        a.select(None, False)
        assert a.curves == b.curves[1:] and len(b.curves) == 3
        a.apply_view(replace(a.state, magnitude=(-0.02, 0.02), frequency=(100, 16000)))
        assert all(p.state.frequency == (100, 16000) for p in panels)
        wheel(a.plot.viewport())
        low, high = a.state.ordinate
        assert low > -0.02 and high > 0.02
        wheel(a.plot.viewport(), 120, Qt.KeyboardModifier.ShiftModifier)
        assert a.state.ordinate[0] == low and a.state.ordinate[1] > high
        assert b.state.ordinate == (-2, 8)
        assert measure.call_count == 2
        work.assert_not_called()
        refresh.assert_not_called()
        submit.assert_not_called()
    assert not s.modified
    old = weakref.ref(delays.cache[None].seconds)
    w.reset_diagrams.trigger()
    assert w.diagrams.panels == panels and delays.cache[None].seconds is old()
    for pos, kind in DEFAULTS.items():
        w.diagrams.select(pos, kind)
    drain(qtbot, w)
    gc.collect()
    assert w.diagrams.kinds == DEFAULTS and not delays.cache and old() is None
    assert all(not p.layers and p.inspection.cache.image.isNull() for p in panels)


def test_driver_menu_identity_and_restart(qtbot: QtBot) -> None:
    s = ProjectSession(fixture(2, FRONT[:7]))
    w = show(qtbot, s)
    p = plot(w)
    p.populate()
    first = next(k for k in p.labels if k is not None)
    actions = p.menu.actions()
    assert not any(a.menu() for a in actions)
    choices = [a for a in actions if a.isCheckable()]
    assert [a.text() for a in choices] == [label for label, _ in p.labels.values()]
    assert [a.isChecked() for a in choices] == [True, False, False]
    choices[1].trigger()
    p.select(None, False)
    p.apply_view(replace(p.state, magnitude=(-12, 55)))
    drain(qtbot, w)
    assert len(p.curves) == 1 and not p.curves[0].total
    assert p.curves[0].name == p.labels[first][0]
    assert p.layers[0][0].opts["pen"].style() == Qt.PenStyle.SolidLine
    p.details()
    dialog = p.findChild(QDialog, "delayDetails")
    assert dialog
    dialog.reject()
    w.files.settings.sync()
    assert w.close()
    second = show(qtbot, ProjectSession(s.project))
    assert second.diagrams.kinds[Position.TOP_LEFT] == Kind.DELAY
    p = plot(second)
    drain(qtbot, second)
    assert p.selected(first) and not p.selected(None)
    assert p.state.ordinate == (-12, 55)
    driver = second.session.project.drivers[1]
    second.session._apply(
        second.session.project.update_driver(replace(driver, name="New name"))
    )
    drain(qtbot, second)
    assert "New name" in p.curves[0].name
    second.session._apply(fixture(2, FRONT[:7]))
    drain(qtbot, second)
    assert first not in p.labels and not p.curves
    p.show_all()
    drain(qtbot, second)
    assert len(p.curves) == 3
    for theme in (DARK, LIGHT):
        second.apply_theme(theme)
        assert len({c.color(theme).name() for c in p.curves}) == 3
        assert p.zero.value() == 0
        assert p.grab().width() > 0


@pytest.mark.parametrize("scale", [1.0, 1.25])
def test_delay_cursor_and_highlight(qtbot: QtBot, scale: float) -> None:
    project = system([sample(AX)])
    project = project.set_driver_settings(
        project.drivers[0].driver_id, DriverSimulationSettings(time_offset_s=-0.0002)
    )
    w = show(qtbot, ProjectSession(project))
    size = w.minimumSize()
    a = plot(w)
    assert w.minimumSize() == size
    font = w.font()
    font.setPointSizeF(font.pointSizeF() * scale)
    w.setFont(font)
    w.resize(w.minimumSize())
    a.apply_view(replace(a.state, magnitude=(-0.5, 0.5)))
    a.show_all()
    drain(qtbot, w)
    w.diagrams.grab()
    info = a.inspection
    overlay = info.overlay
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    qtbot.wait(1)
    key = info.cache.image.cacheKey()
    with patch.object(Source, "measured") as submit:
        move(a, point(a, 3, -0.2))
        assert overlay.highlight.current in [layer[0] for layer in a.layers]
        assert info._dwell.interval() == 550
        qtbot.waitUntil(lambda: bool(overlay.text), timeout=1500)
        assert overlay.text in {c.name for c in a.curves} and "Hz" not in overlay.text
        info.cursor.setChecked(True)
        info.inspect(3, -0.2)
        assert all(d.inspection.overlay.hz == 1000 for d in w.diagrams.panels)
        assert "Hz" in overlay.text
        expected = QLocale.system().toString(-0.2, "f", 1) + " ms"
        assert expected in overlay.text.splitlines()
        a.grab()
        assert overlay.rect().contains(overlay.panel.toAlignedRect())
        assert key == info.cache.image.cacheKey()
        submit.assert_not_called()


def test_missing_phase_and_interrupted_cursor(qtbot: QtBot) -> None:
    s = ProjectSession(system([sample(AX, phase=None)]))
    w = show(qtbot, s)
    a = plot(w)
    assert not a.curves and None in a.unavailable
    a.show_all()
    drain(qtbot, w)
    assert not a.curves and len(a.unavailable) == 2
    assert not w.results.delays.cache
    assert set(a.unavailable.values()) == {"Missing phase"}
    assert "Missing phase" in a.reports[None]
    f = np.r_[np.geomspace(20, 300, 120), np.geomspace(1200, 20000, 120)]
    m = AcousticMeasurement(
        f, np.zeros_like(f), np.zeros_like(f), plane=AX.plane, angle_deg=0
    )
    s._apply(system([m]))
    drain(qtbot, w)
    assert "gap" in a.reports[None]
    assert "Reduced reliability" not in a.reports[None]
    a.inspection.cursor.setChecked(True)
    a.inspection.inspect(np.log10(600), 0)
    assert "ms" not in a.inspection.overlay.text
    assert a.inspection.overlay.dot is None


def test_failure_recovery_and_rapid_edits(qtbot: QtBot) -> None:
    p = fixture(2, FRONT[:7])
    s = ProjectSession(p)
    w = show(qtbot, s)
    a = plot(w)
    a.show_all()
    drain(qtbot, w)
    delays = w.results.delays
    a.details()
    for i in range(12):
        next_project = changed(p, 0.0013 + i * 0.00005)
        s._apply(next_project)
    drain(qtbot, w)
    reference = inputs(
        next_project, ProjectSession(next_project).simulation.refresh(next_project)
    )
    for key, curve in zip(a.labels, a.curves, strict=True):
        np.testing.assert_array_equal(
            curve.magnitude, reference[key].measured().seconds * 1000
        )
    assert not a.findChildren(QDialog, "delayDetails")
    s._apply(unreliable(p))
    assert not a.curves and a.message and not delays.cache
    drain(qtbot, w)
    assert not delays.cache and not a.curves
    s._apply(p)
    drain(qtbot, w)
    assert len(a.curves) == 3
    s.duplicate_version()
    drain(qtbot, w)
    assert a.curves and not a.inspection.paused
    s.new_project()
    drain(qtbot, w)
    assert not a.curves and not delays.cache
    assert w.close() and delays.closed


@pytest.mark.parametrize("selection", ["derived", "mixed", "hidden"])
def test_development_preferences(qtbot: QtBot, selection: str) -> None:
    s = ProjectSession(fixture(2, FRONT[:7]))
    w = show(qtbot, s)
    a = plot(w)
    driver = next(path for path in a.labels if path)
    a.link_frequency.setChecked(False)
    a.apply_view(replace(a.state, magnitude=(-0.03, 0.07)))
    tokens = {"system/GROUP"}
    if selection != "hidden":
        tokens.update({"system/MINIMUM", f"{driver}/EXCESS", "bad/GROUP"})
    if selection == "mixed":
        tokens.add(f"{driver}/GROUP")
    a.preferences.save_hidden(tokens)
    w.files.settings.sync()
    assert w.close()
    second = show(qtbot, ProjectSession(s.project))
    b = plot(second)
    drain(qtbot, second)
    assert b.preferences.names() == tokens
    assert not b.link_frequency.isChecked()
    assert b.state.ordinate == (-0.03, 0.07)
    assert b.selected(None) == (selection == "derived")
    assert b.selected(driver) == (selection == "mixed")
    assert len(b.curves) == int(selection != "hidden")
    b.populate()
    for text in [*(a.text() for a in b.menu.actions()), *b.reports.values()]:
        assert not re.search(r"\b(minimum|excess|tails?)\b", text.lower())
    assert not second.session.modified
