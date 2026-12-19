"""Display-only identities, dwell ownership and schematic selection."""

from dataclasses import replace
from unittest.mock import patch

import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication, QDialog, QToolButton
from pytestqt.qtbot import QtBot
from test_component_properties import show
from test_curve_highlight import flat, move, point
from test_live_spatial import AA, BOTH, FRONT, ON, H, V, fixture
from test_native_corrections import settle
from test_spatial_workspace import ready
from test_workspace_refinements import sweep

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.dev_schematic import example
from loudspeakerstudio.simulation.partial import HORIZONTAL_DI
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.curve_styles import SPATIAL, angular, driver
from loudspeakerstudio.ui.diagram_layout import Kind, Position
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.preferences import Side
from loudspeakerstudio.ui.result_plots import ResultDiagram
from loudspeakerstudio.ui.spatial_details import INDEX, METRICS

pytestmark = pytest.mark.usefixtures("six_diagrams")


@pytest.fixture
def workspace(qtbot: QtBot) -> MainWindow:
    w = show(qtbot, sweep())
    ready(qtbot, w)
    w.resize(1440, 900)
    settle()
    return w


def traces(w: MainWindow) -> ResultDiagram:
    d = w.diagrams.response
    d.apply_view(replace(d.state, magnitude=(60, 110)))
    d.display([flat("LF · Woofer", 80), flat("Sum", 95, total=True)], "dB rel.")
    settle()
    return d


def luminance(color: QColor) -> float:
    return sum(
        weight * (((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92)
        for v, weight in zip(
            (color.redF(), color.greenF(), color.blueF()),
            (0.2126, 0.7152, 0.0722),
            strict=True,
        )
    )


@pytest.mark.parametrize("theme", [LIGHT, DARK])
def test_palette_and_contrast(theme: Theme) -> None:
    assert set(SPATIAL) == set(METRICS)
    colors = [QColor(pair[int(theme == DARK)]) for pair in SPATIAL.values()]
    assert len({c.name() for c in colors}) == len(METRICS)
    assert all(a != b for a, b in SPATIAL.values())
    canvas = luminance(QColor(theme.canvas))
    for c in (
        colors
        + [driver(i, theme) for i in range(10)]
        + [angular(i, theme) for i in range(0, 181, 5)]
    ):
        lum = luminance(c)
        assert (max(lum, canvas) + 0.05) / (min(lum, canvas) + 0.05) >= 4
    for a in range(0, 91, 15):
        assert angular(a, theme) == angular(-a, theme)


def test_same_palette_in_other_shells_and_after_filtering(qtbot: QtBot) -> None:
    w = show(qtbot, ProjectSession(fixture(2, FRONT[:7])))
    snap = ready(qtbot, w)
    w.diagrams.select(Position.TOP_LEFT, Kind.SPINORAMA)
    a, b = w.results.spin_menus.values()
    for menu in (a, b):
        menu.hidden.clear()
        menu._selection_changed()
    for theme in (LIGHT, DARK):
        w.apply_theme(theme)
        for panel in (a.panel, b.panel):
            for c, item in zip(panel.curves, panel.traces, strict=True):
                ink = item.opts["pen"]
                assert ink.color() == QColor(SPATIAL[c.metric][int(theme == DARK)])
                assert ink.style() == (
                    Qt.PenStyle.DashLine if c.metric in INDEX else Qt.PenStyle.SolidLine
                )
                assert (
                    ink.widthF()
                    == (1.8 if c.metric == ON else 1.4 if c.metric in INDEX else 1.3)
                    * panel.devicePixelRatioF()
                )
            assert a.available[AA].color(theme) != b.available[HORIZONTAL_DI].color(
                theme
            )
        a.hidden = {ON, AA}
        a._selection_changed()
        assert len(a.panel.curves) == len(b.panel.curves) - 2
        for c, item in zip(a.panel.curves, a.panel.traces, strict=True):
            assert item.opts["pen"].color() == b.available[c.metric].color(theme)
        a.hidden.clear()
        a._selection_changed()
    assert w.results.snapshot is snap and not w.session.modified


@pytest.mark.parametrize("theme", [LIGHT, DARK])
def test_dwell_uses_one_hit_and_cached_pixels(
    workspace: MainWindow, qtbot: QtBot, theme: Theme
) -> None:
    w = workspace
    w.apply_theme(theme)
    d = traces(w)
    info = d.inspection
    overlay = info.overlay
    w.diagrams.grab()
    # Drain deferred widget cleanup and queued startup work before timing
    # the first real pointer event. processEvents alone misses deferred deletes.
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    qtbot.wait(1)
    keys = [p.cache.image.cacheKey() for p in info.group]
    project = w.session.project
    snap = w.results.snapshot
    pos = point(d, 3, 80)
    with (
        patch.object(w.results.live, "submit") as submit,
        patch("loudspeakerstudio.application.simulation.solve_network") as solve,
        patch("loudspeakerstudio.application.simulation.coherent_sum") as add,
        patch.object(overlay.highlight, "pick", wraps=overlay.highlight.pick) as pick,
    ):
        move(d, pos)
        assert overlay.highlight.current is d.layers[0][0]
        timer = info._dwell
        assert timer.isActive() and timer.interval() == 550 and timer.isSingleShot()
        identity = timer.timerId()
        qtbot.wait(170)
        move(d, pos + QPointF(2, 1))
        settle()
        assert len(overlay.text) == 0 and timer.timerId() == identity
        qtbot.waitUntil(lambda: bool(overlay.text), timeout=1200)
        assert pick.call_count == 2
        assert overlay.text == "LF · Woofer" and overlay.hz is None
        assert overlay.tip_color == d.curves[0].color(theme)
        assert not timer.isActive()
        d.grab()
        assert not overlay.panel.isEmpty() and overlay.rect().contains(
            overlay.panel.toAlignedRect()
        )
        move(d, point(d, 4.2, 80))
        settle()
        assert overlay.text == "LF · Woofer"
        move(d, point(d, 3, 95))
        settle()
        assert timer.isActive() and not overlay.text
        assert overlay.highlight.current is d.layers[1][0]
        move(d, point(d, 3, 70))
        settle()
        assert not timer.isActive() and overlay.highlight.current is None
        assert [p.cache.image.cacheKey() for p in info.group] == keys
        submit.assert_not_called()
        solve.assert_not_called()
        add.assert_not_called()
    assert w.session.project is project and w.results.snapshot is snap


def test_crossings_and_cursor_precedence(workspace: MainWindow, qtbot: QtBot) -> None:
    d = traces(workspace)
    d.display([flat("First", 80), flat("Second", 81)], "dB rel.")
    info = d.inspection
    h = info.overlay.highlight
    for level in [80, 81] * 12:
        move(d, point(d, 3, level))
        settle()
        assert h.current is d.layers[level - 80][0]
        assert not info.overlay.text
    move(d, point(d, 3, 80.49))
    settle()
    assert h.current is d.layers[1][0]
    info.cursor.trigger()
    assert not info._dwell.isActive()
    qtbot.wait(600)
    assert info.overlay.hz and "Hz" in info.overlay.text
    assert all(p.overlay.hz == info.overlay.hz for p in info.group)
    info.cursor.trigger()
    assert info._dwell.isActive()
    d.display([flat("First", 80)], "dB rel.")
    move(d, point(d, 3, 80))
    settle()
    assert h.current is d.layers[0][0] and not info._dwell.isActive()


@pytest.mark.parametrize(
    "event",
    [
        "leave",
        "hide",
        "deactivate",
        "menu",
        "title",
        "theme",
        "publish",
        "pause",
        "version",
        "project",
        "replace",
        "axes",
    ],
)
def test_cancel_pending_or_visible(workspace: MainWindow, event: str) -> None:
    w = workspace
    d = traces(w)
    info = d.inspection
    move(d, point(d, 3, 80))
    settle()
    assert info._dwell.isActive()
    if event in ("leave", "menu", "theme", "publish", "pause", "axes"):
        info._dwell.stop()
        info._identify()
        assert info.overlay.text
    match event:
        case "leave":
            QApplication.sendEvent(d.plot.viewport(), QEvent(QEvent.Type.Leave))
        case "hide":
            d.hide()
        case "deactivate":
            QApplication.sendEvent(w, QEvent(QEvent.Type.WindowDeactivate))
        case "menu":
            d.controls.menu.aboutToShow.emit()
        case "title":
            d.selector.title.choices.aboutToShow.emit()
        case "theme":
            w.apply_theme(LIGHT)
        case "publish":
            d.display([flat("Different", 80)], "dB rel.")
        case "pause":
            info.pause()
        case "version":
            w.session.duplicate_version()
        case "project":
            w.session.new_project()
        case "replace":
            w.diagrams.select(Position.TOP_LEFT, Kind.HORIZONTAL)
        case "axes":
            d.apply_view(replace(d.state, frequency=(300, 3500)))
            assert all(p.state.frequency == (300, 3500) for p in w.diagrams.panels)
    settle()
    assert not info._dwell.isActive() and not info.overlay.text
    assert info.overlay.highlight.current is None


def test_deletion_owns_timer(qtbot: QtBot) -> None:
    d = ResultDiagram("SPL", "dB SPL", (60, 110, 5))
    d.resize(460, 300)
    d.apply_theme(DARK)
    d.show()
    d.display([flat("First", 80), flat("Second", 90)], "dB SPL")
    settle()
    move(d, point(d, 3, 80))
    timer = d.inspection._dwell
    assert timer.isActive()
    with qtbot.waitSignal(timer.destroyed):
        d.deleteLater()


def test_real_angular_and_spatial_labels(qtbot: QtBot) -> None:
    w = show(qtbot, ProjectSession(fixture(2, FRONT)))
    ready(qtbot, w)
    w.results.preferences.set_spatial(BOTH)
    ready(qtbot, w)
    for plane, prefix in [(H, "Horizontal"), (V, "Vertical")]:
        w.results.preferences.set_side(plane, Side.BOTH)
        panel = w.results.angular_panels[plane]
        for angle, label in [(15, "+15°"), (-15, "−15° · Mirrored")]:
            c = w.results.angle_menus[plane].available[angle]
            assert (
                panel.identification(panel.curves.index(c), c.name)
                == prefix + " · " + label
            )
            assert c.dashed == (angle < 0)
    menu = w.results.spin_menu
    menu.hidden.clear()
    menu._selection_changed()
    for metric in (AA, "Estimated Sound Power", "Estimated SPDI"):
        c = menu.available[metric]
        assert menu.panel.identification(menu.panel.curves.index(c), c.name) == (
            AA + " (AAEA)" if metric == AA else metric
        )
    for p in [w.diagrams.response, w.diagrams.phase]:
        for i, c in enumerate(p.curves):
            expected = "Sum" if c.total else c.name
            assert p.identification(i, c.name) == expected
            if not c.total:
                assert any(d.name in c.name for d in w.session.project.drivers)


def test_header_menus_and_theme(workspace: MainWindow) -> None:
    w = workspace
    panel = w.diagrams.power
    assert set(panel.selector.findChildren(QToolButton)) == {
        panel.title,
        panel.selector.curves,
        panel.controls.minus,
        panel.controls.plus,
    }
    for theme in (DARK, LIGHT):
        w.apply_theme(theme)
        assert panel.settings_action.text() == "Spatial Calculation Settings…"
        assert panel.settings_action in panel.controls.menu.actions()
    panel.settings_action.trigger()
    dialog = w.diagrams.power.findChild(QDialog)
    assert dialog and dialog.isVisible()
    dialog.reject()
    for p in w.diagrams.panels:
        actions = [a for a in p.controls.menu.actions() if a.isVisible()]
        assert actions[2].isSeparator()
        assert actions[actions.index(p.link_frequency) - 1].isSeparator()
        assert not actions[0].isSeparator() and not actions[-1].isSeparator()
        assert all(
            not (a.isSeparator() and b.isSeparator())
            for a, b in zip(actions, actions[1:], strict=False)
        )


@pytest.mark.parametrize("theme,color", [(LIGHT, "#0055D4"), (DARK, "#65CCE3")])
def test_rotated_schematic_and_labels(qtbot: QtBot, theme: Theme, color: str) -> None:
    p = example()
    s = ProjectSession(p.activate_version(p.crossover_versions.versions[1].version_id))
    w = show(qtbot, s)
    w.apply_theme(theme)
    canvas = w.crossover.canvas
    initial = s.project, s.simulation.current
    assert len(canvas.symbols) == 24
    for symbol in canvas.symbols.values():
        bounds = symbol.boundingRect(), symbol.shape(), symbol.pos(), symbol.path()
        labels = [caption.brush().color() for caption, _ in symbol.captions]
        if symbol.label != "Ground":
            assert labels
        symbol.setSelected(True)
        assert symbol.isSelected()
        assert all(
            caption.brush().color() == QColor(color) for caption, _ in symbol.captions
        )
        assert (
            symbol.boundingRect(),
            symbol.shape(),
            symbol.pos(),
            symbol.path(),
        ) == bounds
        symbol.setSelected(False)
        assert [caption.brush().color() for caption, _ in symbol.captions] == labels
    assert s.project is initial[0] and s.simulation.current is initial[1]
    assert not s.modified


def test_cache_refresh_and_retained_hit(workspace: MainWindow) -> None:
    w = workspace
    d = traces(w)
    info = d.inspection
    pos = point(d, 3, 80)
    keys = []
    for theme in (LIGHT, DARK):
        w.apply_theme(theme)
        settle()
        move(d, pos)
        settle()
        d.grab()
        item = d.layers[0][0]
        ink = item.opts["pen"].color()
        assert ink == d.curves[0].color(theme) == info.series[0].color
        keys.append(
            (
                info.cache.image.cacheKey(),
                info.overlay.highlight._images[item].cacheKey(),
            )
        )
        assert info._dwell.isActive()
    assert all(before != after for before, after in zip(*keys, strict=True))
    info._dwell.stop()
    info._identify()
    assert info.overlay.tip_color == ink
    d.display([d.curves[-1]], "dB rel.")
    assert not info.overlay.text and info.overlay.highlight.current is None


def test_spatial_menu_sections(workspace: MainWindow) -> None:
    menu = workspace.results.spin_menu
    menu._populate()
    entries = menu.button.menu().actions()
    assert not entries[0].isSeparator() and not entries[-1].isSeparator()
    assert all(
        not (a.isSeparator() and b.isSeparator())
        for a, b in zip(entries, entries[1:], strict=False)
    )
