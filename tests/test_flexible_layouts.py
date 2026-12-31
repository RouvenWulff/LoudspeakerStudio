"""Session geometry, input and ownership in the Crossover diagram workspace."""

from dataclasses import replace
from threading import Event
from unittest.mock import patch

import numpy as np
import pytest
from numpy.typing import NDArray
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QFont
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from test_component_properties import show
from test_diagram_workspace import flush
from test_error_presentation import unreliable
from test_live_presentation import delayed
from test_live_spatial import FRONT, changed, fixture, toleranced
from test_measurement_cursor import move
from test_sonogram_ui import drain, plot

from loudspeakerstudio.application import simulation
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.simulation.partial import AVAILABLE_DI
from loudspeakerstudio.ui import sonogram_jobs
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.arrangements import Arrangement
from loudspeakerstudio.ui.delay_diagram import DelayDiagram
from loudspeakerstudio.ui.diagram_layout import (
    LEGACY_DEFAULTS,
    Kind,
    Position,
)
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.preferences import Side
from loudspeakerstudio.ui.sonogram import SonogramDiagram
from loudspeakerstudio.ui.sonogram_raster import Grids, Key, Raster, prepare

pytestmark = pytest.mark.usefixtures("six_diagrams")

SLOTS = list(Position)
FIRST, SECOND, THIRD, FOURTH, FIFTH, LAST = SLOTS
LAYOUTS = list(Arrangement)
# Expected row membership and height percentages, independent of the model.
ROWS = [
    ((2, 2, 2), (1 / 3, 1 / 3, 1 / 3)),
    ((2, 2), (0.5, 0.5)),
    ((1, 2, 2), (0.4, 0.3, 0.3)),
    ((1, 2), (0.6, 0.4)),
    ((2, 1), (0.4, 0.6)),
    ((1, 1, 1), (1 / 3, 1 / 3, 1 / 3)),
    ((1, 1), (0.5, 0.5)),
    ((1,), (1.0,)),
]


def window(qtbot: QtBot) -> MainWindow:
    w = show(qtbot, ProjectSession(fixture(2, FRONT)))
    drain(qtbot, w)
    return w


@pytest.mark.parametrize("large", [False, True])
def test_rows_and_controls(qtbot: QtBot, large: bool) -> None:
    original = QApplication.font()
    if large:
        font = QFont(original)
        font.setPointSizeF(original.pointSizeF() * 1.25)
        QApplication.setFont(font)
    try:
        w = window(qtbot)
        d = w.diagrams
        if not large:
            assert w.minimumWidth() == 820 and w.minimumHeight() == 600
        for width, height, editor, theme in [
            (820, 600, 400, LIGHT),
            (1440, 900, 340, DARK),
            (1920, 1200, 1150, LIGHT),
        ]:
            w.apply_theme(theme)
            w.resize(width, height)
            w.splitter.setSizes([editor, width - editor])
            flush()
            assert (
                w.layout_picker.isVisible()
                and w.toolbar.widgetForAction(w.theme_action).isVisible()
            )
            assert w.crossover.canvas.isVisible() and w.crossover.properties.isVisible()
            for layout, (counts, fractions) in zip(LAYOUTS, ROWS, strict=True):
                d.arrange(layout)
                flush()
                assert (
                    list(d.plots) == SLOTS[: sum(counts)] and d.kinds == LEGACY_DEFAULTS
                )
                assert d.arrangement == layout and d.grid.count() == sum(counts)
                y = 0
                panels = iter(d.panels)
                for count, fraction in zip(counts, fractions, strict=True):
                    x = 0
                    for _ in range(count):
                        p = next(panels)
                        assert p.isVisible() and (p.x(), p.y()) == (x, y)
                        assert abs(p.width() - d.width() / count) <= 1
                        assert (
                            abs(p.height() - (d.height() - len(counts) + 1) * fraction)
                            <= 2
                        )
                        assert p.header.width() == p.width() and p.header.y() == 0
                        assert p.header.height() >= 28
                        assert p.plot.geometry().bottom() < p.height()
                        assert p.plot.width() >= 180 and p.plot.height() >= 90
                        assert p.frequency.labels[0][1] == "20 Hz"
                        assert p.inspection.overlay.geometry() == p.plot.geometry()
                        if b := p.selector.curves:
                            assert p.title.geometry().right() < b.x()
                            assert b.geometry().right() < p.unit.x()
                        assert p.unit.geometry().right() < p.controls.minus.x()
                        x = p.geometry().right() + 2
                    assert x == d.width() + 1
                    y = p.geometry().bottom() + 2
                assert y == d.height() + 1
                if layout == Arrangement.SINGLE:
                    chart = d.response.plot.geometry()
                    assert abs(chart.width() - chart.height() * 4 / 3) <= 1
                    assert abs(chart.center().x() - d.rect().center().x()) <= 1
                    assert (
                        abs(
                            chart.top()
                            - p.header.height()
                            - (p.height() - chart.bottom() - 1)
                        )
                        <= 1
                    )
                    assert (
                        chart.width() == d.width()
                        or chart.height() == p.height() - p.header.height()
                    )
    finally:
        QApplication.setFont(original)


def test_graphical_picker_and_navigation(qtbot: QtBot) -> None:
    w = window(qtbot)
    d = w.diagrams
    b = w.layout_picker
    actions = w.toolbar.actions()
    start = actions.index(w.compare_entry)
    assert actions[start : start + 4] == [
        w.compare_entry,
        w.layout_entry,
        w.group_separator,
        w.new_entry,
    ]
    assert w.group_separator.isSeparator() and not actions[start - 1].isSeparator()
    assert w.layout_action.text() == "Diagram Layout"
    assert list(b.buttons) == LAYOUTS and len(LAYOUTS) == 8
    for theme in (LIGHT, DARK):
        w.apply_theme(theme)
        w.layout_action.trigger()
        flush()
        assert b.popup.isVisible()
        icons = []
        for i, (layout, button) in enumerate(b.buttons.items()):
            assert button.accessibleName() and button.text() == layout.value
            assert button.isChecked() == (layout == d.arrangement)
            assert button.isVisible() and b.popup.rect().contains(button.geometry())
            assert button.x() == list(b.buttons.values())[i % 4].x()
            assert button.y() == list(b.buttons.values())[4 * (i // 4)].y()
            image = button.icon().pixmap(button.iconSize()).toImage()
            assert not image.isNull() and image not in icons
            icons.append(image)
        assert b.popup.focusWidget() is b.buttons[d.arrangement]
        QTest.keyClick(b.buttons[d.arrangement], Qt.Key.Key_Down)
        assert b.popup.focusWidget() is b.buttons[Arrangement.TWO_ONE]
        QTest.keyClick(b.buttons[Arrangement.TWO_ONE], Qt.Key.Key_Escape)
        flush()
        assert not b.popup.isVisible() and d.arrangement == Arrangement.GRID
        assert w.focusWidget() is b
    QTest.keyClick(b, Qt.Key.Key_Return)
    QTest.keyClick(b.buttons[Arrangement.GRID], Qt.Key.Key_Right)
    assert b.popup.focusWidget() is b.buttons[Arrangement.FOUR]
    QTest.keyClick(b.buttons[Arrangement.FOUR], Qt.Key.Key_Enter)
    assert d.arrangement == Arrangement.FOUR
    for layout in LAYOUTS:
        b.click()
        QTest.mouseClick(b.buttons[layout], Qt.MouseButton.LeftButton)
        flush()
        assert not b.popup.isVisible() and d.arrangement == layout
        assert [k for k, v in b.buttons.items() if v.isChecked()] == [layout]
        assert layout.value in b.accessibleName()
        assert w.layout_action.icon().cacheKey() == b.icon().cacheKey()
        with patch.object(d, "_transition") as update:
            w.layout_action.trigger()
            b.buttons[layout].click()
            update.assert_not_called()
    w.drivers_button.click()
    flush()
    assert not b.isVisible() and not w.layout_action.isEnabled()
    w.workspace.click()
    flush()
    assert w.diagrams.arrangement == Arrangement.SINGLE and b.isVisible()


@pytest.mark.parametrize("slot", SLOTS)
def test_maximum_and_escape(qtbot: QtBot, slot: Position) -> None:
    w = window(qtbot)
    d = w.diagrams
    previous = d.plots.copy()
    p = previous[slot]
    before = w.session.project, w.session.modified, w.crossover.canvas.view.selected()
    QTest.mouseDClick(p.header, Qt.MouseButton.LeftButton, pos=QPoint(1, 10))
    flush()
    assert d.maximum == slot and d.plots == {slot: p}
    assert p.header.y() == 0 and p.header.width() == d.width()
    assert p.plot.width() / p.plot.height() == pytest.approx(4 / 3, abs=0.005)
    assert w.crossover.canvas.isVisible() and w.crossover.properties.isVisible()
    p.selector.title.open_choices()
    QTest.keyClick(p.selector.title.choices, Qt.Key.Key_Escape)
    assert d.maximum == slot
    QTest.keyClick(p.plot, Qt.Key.Key_Escape)
    assert d.maximum is None and d.plots == previous
    action = p.controls.menu.actions()[-1]
    assert action.text() == "Maximize Diagram"
    action.trigger()
    assert d.maximum == slot and action.text() == "Restore Diagram"
    action.trigger()
    assert d.maximum is None
    assert before == (
        w.session.project,
        w.session.modified,
        w.crossover.canvas.view.selected(),
    )


def test_plot_hit_testing_and_cursor(qtbot: QtBot) -> None:
    w = window(qtbot)
    d = w.diagrams
    p = d.response
    port = p.plot.viewport()
    info = p.inspection

    def click() -> None:
        pos = p.plot.mapFromScene(p.view.mapViewToScene(QPointF(3, 18)))
        QTest.mouseDClick(port, Qt.MouseButton.LeftButton, pos=pos)
        flush()

    QTest.mouseDClick(port, Qt.MouseButton.LeftButton, pos=QPoint(2, 2))
    QTest.mouseDClick(p.controls.minus, Qt.MouseButton.LeftButton)
    assert d.maximum is None
    p.apply_view(replace(p.state, magnitude=(-60, 20)))
    flush()
    info.cursor.setChecked(True)
    click()
    assert d.maximum is None
    info.cursor.setChecked(False)
    click()
    assert d.maximum == FIRST
    info.cursor.setChecked(True)
    move(p, 3, -10)
    flush()
    assert info.overlay.hz and abs(info.overlay.hz - 1000) < 15
    assert info.overlay.text and info.overlay.rect().contains(
        info.overlay.panel.toAlignedRect()
    )
    assert info.group == (info,)
    info.cursor.setChecked(False)
    click()
    assert d.maximum is None
    d.arrange(Arrangement.ONE_FOUR)
    flush()
    assert len(p.frequency.labels) > len(d.panels[1].frequency.labels)
    assert d.panels[1].frequency.labels == d.panels[2].frequency.labels
    info.cursor.setChecked(True)
    move(p, 3, -10)
    flush()
    assert all(i.overlay.hz == info.overlay.hz for i in info.group)
    assert info.overlay.hz
    d.toggle_maximum(FIRST)
    assert not info.overlay.text
    d.restore()
    assert all(i.cursor.isChecked() for i in info.group)


def test_hidden_choices_and_shared_ranges(qtbot: QtBot) -> None:
    w = window(qtbot)
    d = w.diagrams
    c = w.results
    d.select(SECOND, Kind.SPL)
    d.select(LAST, Kind.DELAY)
    original = d.plots.copy()
    b = d.panels[1]
    assert b.link_level
    b.link_frequency.trigger()
    b.link_level.trigger()
    b.apply_view(replace(b.state, frequency=(300, 12000), magnitude=(-45, 15)))
    independent = b.state
    z = d.impedance
    z.inspection.extrema.setChecked(True)
    z.apply_view(replace(z.state, show_phase=True))
    spin = c.spin_menu
    spin.hidden = set(spin.available) - {AVAILABLE_DI}
    spin._selection_changed()
    d.power.adjust(1, False)
    assert d.power.state.di_only
    di = d.power.state.ordinate
    m = c.direction_menus[FIFTH]
    menu = m.button.menu()
    menu.aboutToShow.emit()
    next(a for a in menu.actions() if a.text() == "Both").trigger()
    menu.aboutToShow.emit()
    next(a for a in menu.actions() if a.text() == "0°").trigger()
    delay = d.plots[LAST]
    assert isinstance(delay, DelayDiagram)
    delay.show_all()
    delay.adjust(1, False)
    limits = delay.state.magnitude
    d.arrange(Arrangement.FOUR)
    c.spl_menus[SECOND].hidden.add(None)
    c.spl_menus[SECOND]._selection_changed()
    d.arrange(Arrangement.SINGLE)
    assert len(c._active) == 1 and not c.delays.cache
    assert not m.available and not spin.available
    d.response.apply_view(replace(d.response.state, frequency=(100, 15000)))
    d.arrange(Arrangement.GRID)
    assert d.plots == original
    d.toggle_maximum(FIRST)
    a = d.response
    a.apply_view(replace(a.state, frequency=(250, 9000), magnitude=(-55, 25)))
    w.reset_diagrams.trigger()
    assert d.maximum is None and d.arrangement == Arrangement.GRID
    assert d.plots == original and b.state == independent
    assert None in c.spl_menus[SECOND].hidden and not c.spl_menus[FIRST].hidden
    assert not b.link_frequency.isChecked() and not b.link_level.isChecked()
    assert all(p.state.frequency == (250, 9000) for p in d.panels if p is not b)
    assert d.horizontal.state.magnitude == a.state.magnitude
    assert c.sides[FIFTH] == Side.BOTH and m.hidden == {0}
    assert d.power.state.di_only and d.power.state.ordinate == di
    assert z.state.show_phase and z.inspection.extrema.isChecked()
    assert delay.state.magnitude == limits and len(delay.curves) == 3


def test_reuse_all_shells_and_shared_results(qtbot: QtBot) -> None:
    w = show(qtbot, ProjectSession(toleranced(2)))
    drain(qtbot, w)
    d, c = w.diagrams, w.results
    initial = w.session.project, c.model.current, c.snapshot
    with (
        patch.object(simulation, "solve_network") as solve,
        patch.object(simulation, "coherent_sum") as add,
        patch.object(c.live, "submit") as submit,
        patch.object(c.model, "refresh") as refresh,
    ):
        for kind in Kind:
            for pos in Position:
                d.select(pos, kind)
            drain(qtbot, w)
            saved = d.plots.copy()
            for layout in LAYOUTS:
                d.arrange(layout)
                flush()
                for pos, p in saved.items():
                    if pos in d.plots:
                        assert d.plots[pos] is p
                        assert p.isVisible() and len(p.inspection.group) == len(d.plots)
                        if isinstance(p, SonogramDiagram):
                            assert p.field and not p.image.pixmap().isNull()
                        else:
                            assert p.curves
                    else:
                        assert p.isHidden() and not p.curves and not p.layers
                        assert (
                            not p.inspection.series
                            and p.inspection.cache.image.isNull()
                        )
                        if isinstance(p, SonogramDiagram):
                            assert p.field is None and p.image.pixmap().isNull()
                            assert p.lines.path().isEmpty()
            d.arrange(Arrangement.GRID)
            drain(qtbot, w)
            assert d.plots == saved
        assert len(d._shells) == len(c._bound) == 60
        assert initial == (w.session.project, c.model.current, c.snapshot)
        for call in (solve, add, submit, refresh):
            call.assert_not_called()


def test_maximized_live_changes_and_reset(qtbot: QtBot) -> None:
    w = window(qtbot)
    d = w.diagrams
    w.apply_theme(LIGHT)
    d.arrange(Arrangement.ONE_FOUR)
    d.toggle_maximum(FIFTH)
    a = plot(w, FIFTH)
    a.configure(
        replace(a.options, classic=True, contours=True, normalized=False), (0, 90)
    )
    drain(qtbot, w)
    assert a.field
    old = a.field
    saved = a.options
    with patch.object(w.results.maps.executor, "submit") as submit:
        d.restore()
        d.toggle_maximum(FIFTH)
        flush()
        assert a.field is old
        submit.assert_not_called()
    original = w.session.project
    with delayed() as started:
        w.session._apply(changed(original, 0.0012))
        assert started.wait(5)
        assert a.field is None
        d.restore()
        d.arrange(Arrangement.SINGLE)
        d.arrange(Arrangement.GRID)
        assert a.field is None and a.image.pixmap().isNull()
    drain(qtbot, w)
    assert a.field is not None and a.field is not old and a.options == saved
    assert a.state.magnitude == (0, 90) and not a.image.pixmap().isNull()
    d.toggle_maximum(FIFTH)
    w.session._apply(unreliable(original))
    drain(qtbot, w)
    assert a.image.pixmap().isNull()
    d.restore()
    assert not d.response.curves
    w.session._apply(original)
    drain(qtbot, w)
    assert d.response.curves and not a.image.pixmap().isNull()
    d.toggle_maximum(FIFTH)
    w._reset_layout()
    assert d.maximum == FIFTH
    d.arrange(Arrangement.TWO_ONE)
    assert not d.maximum and d.arrangement == Arrangement.TWO_ONE
    w.session.duplicate_version()
    drain(qtbot, w)
    assert d.arrangement == Arrangement.TWO_ONE
    w.session.new_project()
    drain(qtbot, w)
    assert d.arrangement == Arrangement.TWO_ONE and not d.response.curves
    kinds = d.kinds.copy()
    d.toggle_maximum(THIRD)
    w.reset_diagrams.trigger()
    assert d.maximum is None and d.arrangement == Arrangement.TWO_ONE
    assert d.kinds == kinds and len(d.plots) == 3 and w.light_action.isChecked()
    d.arrange(Arrangement.GRID)
    assert plot(w, FIFTH).options == saved


def test_retired_raster_and_close(qtbot: QtBot) -> None:
    w = window(qtbot)
    entered, release = Event(), Event()

    def hold(jobs: dict[Key, NDArray[np.uint8]], samples: Grids) -> dict[Key, Raster]:
        entered.set()
        assert release.wait(10)
        return prepare(jobs, samples)

    with patch.object(sonogram_jobs, "prepare", side_effect=hold):
        try:
            a = plot(w, SECOND)
            qtbot.waitUntil(entered.is_set)
            w.diagrams.arrange(Arrangement.SINGLE)
            assert not w.results.maps.pending and not w.results.maps.samples
        finally:
            release.set()
        drain(qtbot, w)
    assert a.field is None and a.image.pixmap().isNull()
    w.diagrams.arrange(Arrangement.FOUR)
    drain(qtbot, w)
    assert not a.image.pixmap().isNull()
    w.diagrams.toggle_maximum(SECOND)
    assert w.close()
    assert a.field is None and a.image.pixmap().isNull()
    assert w.results.maps.closed and w.results.live.closed and w.results.delays.closed


def test_persistent_layout_and_types(qtbot: QtBot) -> None:
    w = window(qtbot)
    d = w.diagrams
    d.select(SECOND, Kind.VERTICAL_SONOGRAM)
    d.arrange(Arrangement.ONE_TWO)
    d.toggle_maximum(SECOND)
    drain(qtbot, w)
    a = d.panels[0]
    assert isinstance(a, SonogramDiagram) and a.field
    bounds = a.plot.geometry().united(a.legend.geometry())
    assert bounds.width() / bounds.height() == pytest.approx(4 / 3, abs=0.005)
    a.inspection.cursor.trigger()
    move(a, 3, 15)
    flush()
    overlay = a.inspection.overlay
    assert overlay.geometry() == a.plot.geometry() and overlay.text
    assert overlay.rect().contains(overlay.panel.toAlignedRect())
    assert overlay.hz and abs(overlay.hz - 1000) < 15
    d.store.sync()
    second = window(qtbot)
    assert second.diagrams.arrangement == Arrangement.ONE_TWO
    assert second.diagrams.maximum is None
    assert second.diagrams.kinds[SECOND] == Kind.VERTICAL_SONOGRAM
    assert second.close()
    assert all(
        not p.curves and not p.inspection.series and p.inspection.cache.image.isNull()
        for p in second.diagrams.panels
    )


def test_curve_priority_and_current_measurements(qtbot: QtBot) -> None:
    w = window(qtbot)
    d = w.diagrams
    a = d.response
    original = a.curves[0]
    i = len(original.hz) // 2
    pos = a.plot.mapFromScene(
        a.view.mapViewToScene(
            QPointF(float(np.log10(original.hz[i])), float(original.magnitude[i]))
        )
    )
    assert a.inspection.overlay.highlight.pick(QPointF(pos)) is not None
    QTest.mouseDClick(a.plot.viewport(), Qt.MouseButton.LeftButton, pos=pos)
    assert not d.maximum
    d.toggle_maximum(LAST)
    w.session._apply(changed(w.session.project, 0.0012))
    drain(qtbot, w)
    assert not a.curves
    d.restore()
    assert a.curves and all(c is not original for c in a.curves)
    assert w.results.model.current.acoustic and w.results.model.current.acoustic.total
    np.testing.assert_array_equal(
        next(c for c in a.curves if c.total).magnitude,
        w.results.model.current.acoustic.total.level_db,
    )
    d.toggle_maximum(FOURTH)
    d.select(FOURTH, Kind.SPL)
    flush()
    QTest.mouseDClick(d.panels[0].header, Qt.MouseButton.LeftButton, pos=QPoint(1, 10))
    assert not d.maximum and d.kinds[FOURTH] == Kind.SPL


def test_centered_cursor_survives_plot_move(qtbot: QtBot) -> None:
    w = window(qtbot)
    w.resize(1440, 900)
    d = w.diagrams
    d.arrange(Arrangement.SINGLE)
    flush()
    a = d.response
    info = a.inspection
    info.cursor.setChecked(True)
    move(a, 3, -10)
    flush()
    first = info.overlay.hz
    assert first
    rect = a.plot.geometry()
    w.resize(1440, 1020)
    flush()
    assert a.plot.size() == rect.size() and a.plot.y() > rect.y()
    assert info.overlay.geometry() == a.plot.geometry()
    assert info.overlay.hz == first and info.overlay.text
    assert info.overlay.rect().contains(info.overlay.panel.toAlignedRect())
