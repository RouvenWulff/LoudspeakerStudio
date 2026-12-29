"""Spinorama coordinates, local preferences and the live Curves lifecycle."""

import gc
import weakref
from dataclasses import replace
from unittest.mock import patch

import numpy as np
import pytest
from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QApplication, QMenu
from pytestqt.qtbot import QtBot
from test_component_properties import show
from test_curve_highlight import flat, move, point
from test_live_presentation import SEVEN, delayed
from test_live_spatial import AA, ALL, AX, ON, changed, fixture
from test_measurement_cursor import check_pixels
from test_native_corrections import settle
from test_spatial_workspace import ready

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.simulation.partial import AVAILABLE_DI
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.diagram_controls import AxisDialog
from loudspeakerstudio.ui.diagram_layout import Kind, Position
from loudspeakerstudio.ui.inspection_overlay import number
from loudspeakerstudio.ui.result_plots import Curve, SpinoramaDiagram
from loudspeakerstudio.ui.spatial_details import INDEX

pytestmark = pytest.mark.usefixtures("six_diagrams")


class Monitor(QObject):
    def __init__(self) -> None:
        super().__init__()
        self.transitions: list[QEvent.Type] = []

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() in (
            QEvent.Type.EnabledChange,
            QEvent.Type.Resize,
            QEvent.Type.Move,
            QEvent.Type.Hide,
            QEvent.Type.Show,
            QEvent.Type.StyleChange,
        ):
            self.transitions.append(event.type())
        return False


@pytest.mark.parametrize("full", [False, True])
def test_stable_buttons_and_actions(qtbot: QtBot, full: bool) -> None:
    p = fixture(3, ALL if full else SEVEN)
    session = ProjectSession(p)
    w = show(qtbot, session)
    ready(qtbot, w)
    w.diagrams.select(Position.MIDDLE_LEFT, Kind.SPINORAMA)
    observer = Monitor()
    buttons = [
        panel.selector.curves
        for panel in w.diagrams.panels
        if panel.selector.curves is not None
    ]
    assert len(buttons) == 6
    for button in buttons:
        button.menu().aboutToShow.emit()
    settle()
    identities = [
        (b.menu(), b.menu().actions(), b.geometry(), b.text()) for b in buttons
    ]
    for b in buttons:
        b.installEventFilter(observer)
    with delayed() as entered:
        for i in range(3):
            session._apply(changed(p, 0.0013 + 0.0001 * i))
            assert entered.wait(5)
            settle()
            assert all(b.isVisible() and b.isEnabled() for b in buttons)
    ready(qtbot, w)
    settle()
    assert not observer.transitions
    assert [p.selector.curves for p in w.diagrams.panels] == buttons
    assert [
        (b.menu(), b.menu().actions(), b.geometry(), b.text()) for b in buttons
    ] == identities


@pytest.mark.parametrize("hidden", [False, True])
def test_pending_preferences_and_current_diagnostics(
    qtbot: QtBot, hidden: bool
) -> None:
    p = fixture(2, SEVEN)
    s = ProjectSession(p)
    w = show(qtbot, s)
    ready(qtbot, w)
    menu = w.results.spin_menu
    panel = menu.panel
    if hidden:
        for key in menu.available:
            menu._toggle(key, False)
        assert not panel.curves
    assert not s.modified
    old = panel.curves
    with delayed():
        s._apply(changed(p, 0.0017))
        assert not menu.available and not menu.problems
        assert menu.button.isVisible() and menu.button.isEnabled()
        popup = menu.button.menu()
        popup.aboutToShow.emit()
        actions = popup.actions()
        assert "next result" in actions[0].text()
        assert all(
            "details" not in a.text().lower() and "Unavailable" not in a.text()
            for a in actions
        )
        next(a for a in actions if a.text() == ON).trigger()
        assert panel.curves is old and not panel.inspection.series
    ready(qtbot, w)
    assert (ON in menu.hidden) != hidden
    assert any(q.name == ON for q in panel.curves) == hidden
    s._apply(fixture(1, [AX]))
    ready(qtbot, w)
    assert AVAILABLE_DI not in menu.available
    menu._populate()
    assert any(a.text() == "Unavailable" for a in popup.actions())
    assert all(a.text() != AVAILABLE_DI for a in popup.actions())
    s.new_project()
    # New projects can return to the project page. Check the header itself.
    assert not menu.button.isHidden() and not menu.button.isEnabled()
    assert not menu.available and not popup.actions()


def test_unavailable_actions_expire_on_plot_switch(qtbot: QtBot) -> None:
    w = show(qtbot, ProjectSession(fixture(1, [AX])))
    ready(qtbot, w)
    pos, picker = next(iter(w.results.spin_menus.items()))
    picker._populate()
    popup = picker.button.menu()
    child = next(a.menu() for a in popup.actions() if a.text() == "Unavailable")
    assert isinstance(child, QMenu)
    actions = [weakref.ref(a) for a in child.actions()]
    assert actions
    del child
    w.diagrams.select(pos, Kind.SPL)
    ready(qtbot, w)
    w.diagrams.select(pos, Kind.SPINORAMA)
    ready(qtbot, w)
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    gc.collect()
    assert all(ref() is None for ref in actions)


def plot(qtbot: QtBot) -> SpinoramaDiagram:
    d = SpinoramaDiagram("Spinorama", "dB", (60, 110, 5))
    qtbot.addWidget(d)
    d.resize(580, 310)
    d.show()
    return d


@pytest.mark.parametrize("name", sorted(INDEX))
def test_equal_db_projection_and_translation(qtbot: QtBot, name: str) -> None:
    d = plot(qtbot)
    raw = np.array([-5.0, 0.0, 5.0, 10.0, 15.0])
    hz = np.geomspace(20, 20000, len(raw))
    index = Curve(name, hz, raw, np.empty(0), dashed=True, index=True)
    d.display([flat(ON, 93), index], "", "dB SPL")
    settle()
    expected = np.array([60.0, 65.0, 70.0, 75.0, 80.0])
    np.testing.assert_array_equal(d.ordinate_values(index), expected)
    original = point(d, 3, 70).y()
    d.adjust(1, False)
    settle()
    np.testing.assert_array_equal(d.ordinate_values(index), expected + 5)
    assert point(d, 3, 75).y() == pytest.approx(original, abs=1e-8, rel=0)
    d.apply_view(replace(d.state, magnitude=(40, 140)))
    np.testing.assert_array_equal(d.ordinate_values(index), 50 + raw)
    assert not d.plot.getAxis("right").isVisible()
    np.testing.assert_array_equal(index.magnitude, [-5, 0, 5, 10, 15])


@pytest.mark.parametrize("theme", [DARK, LIGHT])
@pytest.mark.parametrize("di_only", [True, False])
def test_di_picking_and_raw_tip(qtbot: QtBot, theme: Theme, di_only: bool) -> None:
    d = plot(qtbot)
    d.apply_theme(theme)
    hz = np.asarray([20.0, 1000.0, 20000.0])
    curve = Curve(
        AVAILABLE_DI,
        hz,
        np.asarray([-2.0, 5.0, 8.0]),
        np.empty(0),
        index=True,
        dashed=True,
    )
    d.display([curve] if di_only else [curve, flat(ON, 95)], "", "dB rel.")
    settle()
    info = d.inspection
    y = 5 if di_only else 70
    assert d.state.di_only == di_only
    assert d.unit.text() == ("DI (dB)" if di_only else "dB rel.")
    move(d, point(d, 3, y))
    settle()
    assert info.overlay.highlight.current is d.traces[0]
    assert not info.overlay.text
    info.cursor.setChecked(True)
    d.resize(450, 270)
    settle()
    move(d, point(d, 3, y))
    settle()
    assert info.overlay.hz == 1000
    assert info.overlay.dot and info.overlay.dot[0] == y
    assert AVAILABLE_DI in info.overlay.text
    assert info.overlay.text.splitlines()[-1] == number(5) + " dB"
    assert info.overlay.panel.isValid()
    check_pixels(d)
    info.inspect(float(np.log10(np.sqrt(hz[0] * hz[1]))), y - 3.5)
    assert info.overlay.text.splitlines()[-1] == number(1.5) + " dB"


def test_clip_crossing_without_clamping_or_filling_gaps(qtbot: QtBot) -> None:
    d = plot(qtbot)
    index = replace(flat("SPDI", 0), index=True, magnitude=np.array([-1000.0, 1000.0]))
    d.display([flat("Level", 10), index], "", "dB")
    d.apply_view(replace(d.state, magnitude=(60, 61)))
    assert d.traces[1].isVisible()
    np.testing.assert_allclose(
        d.ordinate_values(index), [-939.9, 1060.1], rtol=0, atol=1e-12
    )
    d.apply_view(replace(d.state, frequency=(20, 30)))
    assert not d.traces[1].isVisible()
    gap = replace(
        index,
        hz=np.array([20.0, 50.0, 20000.0]),
        magnitude=np.array([-10.0, np.nan, 20.0]),
    )
    d.display([gap], "", "dB SPL")
    d.apply_view(replace(d.state, directivity=(-2, 2), frequency=(20, 20000)))
    assert not d.traces[0].isVisible() and d.empty.text() == "Outside view"


def test_axis_persistence_and_independent_instances(qtbot: QtBot) -> None:
    session = ProjectSession(fixture(2, SEVEN))
    w = show(qtbot, session)
    snapshot = ready(qtbot, w)
    c = w.results
    pos = Position.MIDDLE_LEFT
    with patch.object(c.live, "submit") as submit:
        w.diagrams.select(pos, Kind.SPINORAMA)
        m = c.spin_menus[pos]
        d = m.panel
        other = c.spin_menus[Position.MIDDLE_RIGHT].panel
        d.apply_view(replace(d.state, magnitude=(60, 110)))
        for k in m.available:
            m._toggle(k, k == AVAILABLE_DI)
        assert d.state.di_only and d.state.ordinate == (-10, 20)
        assert not other.state.di_only
        d.settings()
        dialog = d.findChild(AxisDialog)
        assert dialog and len(dialog.fields) == 4
        assert "Directivity index" in dialog.fields[2].accessibleName()
        dialog.fields[2].setText("-7")
        dialog.fields[3].setText("13")
        dialog.accept()
        d.adjust(1, False)
        assert d.state.ordinate == (-2, 18)
        m._toggle(ON, True)
        assert d.state.ordinate == (60, 110) and not d.state.di_only
        m._toggle(ON, False)
        assert d.state.ordinate == (-2, 18)
        assert other.state.directivity == (-10, 20)
        w.diagrams.select(pos, Kind.SPL)
        w.diagrams.select(pos, Kind.SPINORAMA)
        assert d.state.di_only and d.state.ordinate == (-2, 18)
        submit.assert_not_called()
        assert not session.modified and c.snapshot is snapshot
    restored = show(qtbot, ProjectSession(session.project))
    ready(qtbot, restored)
    resumed = restored.results.spin_menus[pos]
    assert resumed.panel.state.di_only and resumed.panel.state.ordinate == (-2, 18)
    resumed.panel.reset()
    assert resumed.panel.state.ordinate == (-10, 20)
    resumed._toggle(ON, True)
    assert resumed.panel.state.ordinate == (60, 110)


@pytest.mark.parametrize("theme", [DARK, LIGHT])
def test_aaea_color_style_and_hover(qtbot: QtBot, theme: Theme) -> None:
    w = show(qtbot, ProjectSession(fixture(2, SEVEN)))
    ready(qtbot, w)
    w.apply_theme(theme)
    menu = w.results.spin_menu
    panel = menu.panel
    for key in menu.available:
        menu._toggle(key, key == AA)
    settle()
    aa = menu.available[AA]
    line = panel.traces[0]
    pen = line.opts["pen"]
    assert pen.style() == Qt.PenStyle.SolidLine and pen.color() == aa.color(theme)
    assert not aa.total and menu.available[ON].total
    j = 200
    move(panel, point(panel, float(np.log10(aa.hz[j])), float(aa.magnitude[j])))
    settle()
    assert panel.inspection.overlay.highlight.current is line
    check_pixels(panel)


def test_retention_and_selection_while_pending(qtbot: QtBot) -> None:
    p = fixture(2, SEVEN)
    s = ProjectSession(p)
    w = show(qtbot, s)
    ready(qtbot, w)
    menu = w.results.spin_menu
    panel = menu.panel
    for k in menu.available:
        menu._toggle(k, k == AVAILABLE_DI)
    old = panel.state
    with delayed():
        s._apply(changed(p, 0.002))
        assert panel.retained_generation is not None
        assert panel.state == old and old.di_only and not panel.inspection.series
        menu._populate()
        next(a for a in menu.button.menu().actions() if a.text() == ON).trigger()
        panel.adjust(1, True)
        assert panel.state.di_only and not panel.inspection.series
        assert panel.state.magnitude == old.magnitude
    ready(qtbot, w)
    assert not panel.state.di_only and panel.state.magnitude == old.magnitude
    assert panel.state.directivity == (-10, 25)
