"""Separate trace inspection, persistent focus and schematic selection."""

from dataclasses import replace
from math import log10
from pathlib import Path
from threading import Event
from unittest.mock import patch
from uuid import UUID

import numpy as np
from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QSettings, Qt
from PySide6.QtGui import QImage, QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget
from pytestqt.qtbot import QtBot
from shiboken6.Shiboken import isValid
from test_curve_highlight import flat, move, point
from test_wheel_frames import drain, wired

from loudspeakerstudio.application import simulation
from loudspeakerstudio.application.tolerance import Analysis
from loudspeakerstudio.ui.arrangements import Arrangement
from loudspeakerstudio.ui.diagram_layout import Kind, Position
from loudspeakerstudio.ui.diagram_workspace import DiagramWorkspace
from loudspeakerstudio.ui.export_chart import capture
from loudspeakerstudio.ui.graphics_export import Composition, Graphic
from loudspeakerstudio.ui.result_plots import SensitivityDiagram
from loudspeakerstudio.ui.tolerance_menu import Options


def hover(widget: QWidget, position: QPoint) -> None:
    # At 2x a maximized chart can extend beyond the offscreen virtual
    # desktop. Deliver the logical widget position without moving the OS cursor.
    event = QMouseEvent(
        QEvent.Type.MouseMove,
        QPointF(position),
        QPointF(widget.mapToGlobal(position)),
        Qt.MouseButton.NoButton,
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
    )
    QApplication.sendEvent(widget, event)


def test_preview_click_and_schematic_selection_preserve_trials(qtbot: QtBot) -> None:
    w = wired(qtbot)
    w.resize(1480, 1000)
    w.diagrams.arrange(Arrangement.TWO)
    pos = Position.TOP_RIGHT
    w.diagrams.select(pos, Kind.SENSITIVITY)
    plot = w.diagrams.plots[pos]
    assert isinstance(plot, SensitivityDiagram)
    legend = plot.plot_legend
    canvas = w.crossover.canvas
    s = w.session
    first = next(iter(canvas.view.selected()))
    second = next(
        c.component_id
        for c in s.project.active_version.circuit.components
        if c.reference == "C"
    )
    for uid in (first, second):
        s.edit_component(uid, "tolerance_percent", "10")
    t = w.results.tolerances
    t.configure(Options(monte=True, worst=True, samples=100))
    drain(qtbot, w)
    qtbot.waitUntil(lambda: len(legend.cells) == 2)
    assert plot.focus == first
    saved = t.data
    assert saved.samples and saved.worst and saved.rows
    before = s.project
    revision = s.history.revision
    undo = len(s.history.past)
    prefs = {key: t.store.value(key) for key in t.store.allKeys()}

    def graphic() -> QImage:
        chart = capture(plot, "Tolerance Analysis", plot.theme, {0})
        art = Composition(Graphic(plot.theme, (chart,), width=960), before, None)
        return QImage.fromData(art.encode(False))

    def selected() -> list[UUID]:
        return [
            k.component.uid
            for k in legend.items
            if k.component and k.component.selected
        ]

    cells = {
        row.uid: cell.rect
        for cell in legend.cells
        if (row := cell.key.samples[0].component)
    }
    target = cells[second].center()
    left = Qt.MouseButton.LeftButton
    with (
        patch.object(Analysis, "monte_carlo", side_effect=AssertionError) as draws,
        patch.object(Analysis, "worst_case", side_effect=AssertionError) as search,
        patch.object(Analysis, "sensitivity", side_effect=AssertionError) as rank,
        patch.object(t.jobs, "request", side_effect=AssertionError) as jobs,
        patch.object(simulation, "solve_grid", side_effect=AssertionError) as network,
        patch.object(
            simulation, "coherent_sum", side_effect=AssertionError
        ) as acoustic,
    ):
        original = graphic()
        assert not original.isNull()
        for _ in range(10):
            for rect in cells.values():
                hover(legend, rect.center())
                assert plot.focus == first and selected() == [first]
        assert not plot.inspection._dwell.isActive()
        assert [c.rect for c in legend.cells] == list(cells.values())
        assert canvas.view.selected() == {first} and plot.focus == first
        assert w.crossover.properties.owner == first
        assert graphic() == original
        QApplication.sendEvent(legend, QEvent(QEvent.Type.Leave))
        assert plot.focus == first and selected() == [first]
        assert t.data.samples is saved.samples and t.data.worst is saved.worst
        assert prefs == {key: t.store.value(key) for key in t.store.allKeys()}
        QTest.mouseClick(legend, left, pos=target)
        drain(qtbot, w)
        assert canvas.view.selected() == {second} and plot.focus == second
        assert w.crossover.properties.owner == second
        assert graphic() != original
        viewport = plot.plot.viewport()
        overlay = plot.inspection.overlay

        def check(uid: UUID | None) -> None:
            assert plot.focus == uid
            assert selected() == ([uid] if uid else [])
            assert plot.shade.isVisible() == bool(uid)
            assert len(overlay.annotations) == int(bool(uid))
            if uid:
                assert canvas.view.selected() == {uid}
                assert w.crossover.properties.owner == uid
                assert overlay.annotations[0].series == next(
                    c.name for c in plot.curves if c.path == uid
                )
            else:
                assert all(
                    item.opts["pen"].color().alpha() == 255 for item in plot.traces
                )

        for uid in (first, second) * 4:
            QTest.mouseClick(legend, left, pos=cells[uid].center())
            check(uid)
        QTest.mouseClick(legend, left, pos=target)
        check(None)
        canvas._selection_summary()
        t.refresh()
        drain(qtbot, w)
        check(None)
        assert (
            canvas.view.selected() == {second}
            and w.crossover.properties.owner == second
        )
        canvas.view.zoom_to_fit()

        def symbol(uid: UUID) -> None:
            where = canvas.view.mapFromScene(canvas.symbols[uid].pos())
            QTest.mouseClick(canvas.view.viewport(), left, pos=where)
            check(uid)

        symbol(second)
        symbol(first)
        trace = next(c for c in plot.curves if c.path == second)
        hit = point(plot, log10(trace.peak_hz), trace.peak).toPoint()
        blank = point(plot, 3.2, plot.state.magnitude[1] * 0.95).toPoint()
        assert plot._component_at(QPointF(hit)) == second
        assert plot._component_at(QPointF(blank)) is None
        QTest.mouseClick(viewport, left, pos=hit)
        check(second)
        QTest.mouseClick(viewport, left, pos=hit)
        check(None)
        assert canvas.view.selected() == {second}
        QTest.mouseClick(viewport, left, pos=hit)
        check(second)
        QTest.mousePress(viewport, left, pos=hit)
        QTest.mouseMove(viewport, blank)
        QTest.mouseRelease(viewport, left, pos=hit)
        check(second)
        QTest.mouseClick(viewport, left, pos=blank)
        check(None)
        assert canvas.view.selected() == {second}
        QTest.mouseClick(legend, left, pos=target)
        check(second)
        canvas.view.clear_selection()
        drain(qtbot, w)
        assert plot.focus is None and selected() == []
        canvas.symbols[first].setSelected(True)
        drain(qtbot, w)
        assert plot.focus == first and selected() == [first]
        assert t.data.samples is saved.samples and t.data.worst is saved.worst
        assert s.project is before and s.history.revision == revision
        assert len(s.history.past) == undo
        for method in (draws, search, rank, jobs, network, acoustic):
            method.assert_not_called()
    s.new_project()
    w.close()


def test_legend_outlives_view_during_deferred_close(
    qtbot: QtBot, tmp_path: Path
) -> None:
    pos = Position.TOP_LEFT
    workspace = DiagramWorkspace(
        QSettings(str(tmp_path / "close.ini"), QSettings.Format.IniFormat), single=pos
    )
    qtbot.addWidget(workspace)
    workspace.select(pos, Kind.SENSITIVITY)
    plot = workspace.plots[pos]
    assert isinstance(plot, SensitivityDiagram)
    legend = plot.plot_legend
    viewport = plot.plot.viewport()
    # Reproduce the teardown order without destroying a live scene's own view.
    retired = type(plot.view)()
    retired.deleteLater()
    QApplication.sendPostedEvents(retired, QEvent.Type.DeferredDelete)
    assert not isValid(retired)
    with patch.object(legend, "bounds", wraps=legend.bounds) as bounds:
        legend.eventFilter(viewport, QEvent(QEvent.Type.FontChange))
        bounds.assert_called_once()
        with patch.object(plot, "view", retired):
            for kind in (QEvent.Type.FontChange, QEvent.Type.Resize, QEvent.Type.Show):
                assert not legend.eventFilter(viewport, QEvent(kind))
            bounds.assert_called_once()


def test_immediate_trace_hover_and_stable_overlaps(
    qtbot: QtBot, tmp_path: Path
) -> None:
    pos = Position.TOP_LEFT
    d = DiagramWorkspace(
        QSettings(str(tmp_path / "hover.ini"), QSettings.Format.IniFormat), single=pos
    )
    qtbot.addWidget(d)
    d.resize(950, 480)
    d.select(pos, Kind.SENSITIVITY)
    d.show()
    plot = d.plots[pos]
    assert isinstance(plot, SensitivityDiagram)
    a, b = UUID(int=1), UUID(int=2)
    curves = [
        replace(
            flat("A", 0.3), path=a, peak=0.3, peak_hz=20, tolerance=True, emphasis=True
        ),
        replace(flat("B", 0.6), path=b, peak=0.6, peak_hz=20, tolerance=True, rank=1),
        replace(flat("C", 0.3), path=UUID(int=3), tolerance=True, rank=2),
    ]
    plot.fit_levels(curves)
    plot.display(curves, "", "dB")
    legend = plot.plot_legend
    qtbot.waitUntil(legend.isVisible)
    info = plot.inspection
    if info.cursor.isChecked():
        info.cursor.trigger()
    assert plot.focus == a
    highlight = info.overlay.highlight
    with (
        patch.object(plot, "display", side_effect=AssertionError),
        patch.object(plot, "style_curves", side_effect=AssertionError),
    ):
        move(plot, point(plot, 3.1, 0.6))
        assert highlight.current is plot.traces[1]
        assert plot.focus == a and info.overlay.annotations[0].series == "A"
        qtbot.waitUntil(lambda: bool(info.overlay.text))
        assert plot.focus == a and "B" in info.overlay.text
        move(plot, point(plot, 3.1, 0.3))
        qtbot.waitUntil(lambda: highlight.current is plot.traces[0])
        assert plot.focus == a
        QApplication.sendEvent(plot.plot.viewport(), QEvent(QEvent.Type.Leave))
        assert highlight.current is None and not info._dwell.isActive()
    info.cursor.trigger()
    move(plot, point(plot, 3.0, 0.6))
    qtbot.waitUntil(lambda: bool(info.overlay.text))
    assert "B" in info.overlay.text and plot.focus == a
    with patch.object(legend, "bounds", return_value=QRect(0, 0, 185, 90)):
        legend.fit()
        assert not legend.cells
        QTest.mouseClick(legend, Qt.MouseButton.LeftButton)
        qtbot.waitUntil(legend.details.isVisible)
        listing = legend.listing
        hover(listing.viewport(), listing.visualItemRect(listing.item(0)).center())
        assert plot.focus == a and not info._dwell.isActive()
        assert legend.details.isVisible() and plot.focus == a
        legend.details.hide()
        assert plot.focus == a


def test_focus_during_worker_and_endpoint_reuse(qtbot: QtBot) -> None:
    w = wired(qtbot)
    w.resize(1480, 1000)
    w.diagrams.arrange(Arrangement.TWO)
    pos = Position.TOP_RIGHT
    w.diagrams.select(pos, Kind.SENSITIVITY)
    t = w.results.tolerances
    canvas = w.crossover.canvas
    first = next(iter(canvas.view.selected()))
    second = next(
        c.component_id
        for c in w.session.project.active_version.circuit.components
        if c.reference == "C"
    )
    for uid in (first, second):
        w.session.edit_component(uid, "tolerance_percent", "10")
    t.configure(Options(selected=True))
    drain(qtbot, w)
    plot = w.diagrams.plots[pos]
    assert isinstance(plot, SensitivityDiagram)
    legend = plot.plot_legend
    rows = t.data.rows
    initial = t.data.edges
    assert plot.focus == first and rows and initial

    def click(uid: UUID) -> None:
        cell = next(
            c
            for c in legend.cells
            if (k := c.key.samples[0].component) and k.uid == uid
        )
        QTest.mouseClick(legend, Qt.MouseButton.LeftButton, pos=cell.rect.center())

    entered, release = Event(), Event()
    original = Analysis.worst_case

    def paused(analysis: Analysis) -> object:
        entered.set()
        assert release.wait(10)
        return original(analysis)

    with (
        patch.object(
            Analysis, "worst_case", autospec=True, side_effect=paused
        ) as searches,
        patch.object(
            Analysis, "endpoints", autospec=True, side_effect=Analysis.endpoints
        ) as endpoints,
        patch.object(Analysis, "sensitivity", side_effect=AssertionError) as rankings,
    ):
        try:
            t.configure(Options(selected=True, worst=True))
            qtbot.waitUntil(entered.is_set)
            running = t.jobs.running
            assert running
            for uid in (second, first, second):
                click(uid)
                assert plot.focus == uid and w.crossover.properties.owner == uid
                assert t.jobs.running is running and not running.cancelled.is_set()
            click(second)
            assert plot.focus is None and t.selected == second
        finally:
            release.set()
        drain(qtbot, w)
        assert t.data.worst and t.data.rows is rows
        assert plot.focus is None and not plot.shade.isVisible()
        assert not plot.inspection.overlay.annotations
        assert t.data.edges and t.data.edges is not initial
        count = endpoints.call_count
        assert count == 1
        for uid in (first, second) * 3:
            click(uid)
            assert plot.focus == uid and t.data.edges is t.data.endpoints[uid]
        click(second)
        w.diagrams.select(pos, Kind.PHASE)
        drain(qtbot, w)
        w.diagrams.select(pos, Kind.SENSITIVITY)
        drain(qtbot, w)
        panel = w.diagrams.plots[pos]
        assert isinstance(panel, SensitivityDiagram) and panel.focus is None
        assert endpoints.call_count == count and searches.call_count == 1
        rankings.assert_not_called()
    w.session.new_project()
    w.close()


def test_crossing_traces_and_drag_do_not_switch_focus(
    qtbot: QtBot, tmp_path: Path
) -> None:
    pos = Position.TOP_LEFT
    d = DiagramWorkspace(
        QSettings(str(tmp_path / "cross.ini"), QSettings.Format.IniFormat), single=pos
    )
    qtbot.addWidget(d)
    d.resize(950, 480)
    d.select(pos, Kind.SENSITIVITY)
    d.show()
    plot = d.plots[pos]
    assert isinstance(plot, SensitivityDiagram)
    curves = [
        replace(
            flat(name, 0.3),
            hz=np.array([100.0, 10000.0]),
            magnitude=np.array(values),
            rank=i,
            path=UUID(int=i + 1),
            tolerance=True,
            peak=max(values),
            peak_hz=100.0,
        )
        for i, (name, values) in enumerate(
            (("A", [0.1, 0.5]), ("B", [0.5, 0.1]), ("C", [0.5001, 0.1001]))
        )
    ]
    plot.fit_levels(curves)
    plot.display(curves, "", "dB")
    qtbot.waitUntil(plot.plot_legend.isVisible)
    info = plot.inspection
    info.enable(False)
    h = info.overlay.highlight
    cross = point(plot, 3, 0.3)
    assert h.pick(cross) is plot.traces[0]
    for x in (2.5, 3.5):
        assert h.pick(point(plot, x, 0.5 - 0.2 * (x - 2))) is plot.traces[1]
    near = point(plot, 2.5, 0.4)
    move(plot, near)
    assert h.current is plot.traces[1]
    for offset in (-0.35, 0.35, -0.3, 0.3):
        assert h.pick(near + QPointF(0, offset)) is plot.traces[1]
    hits: list[UUID | None] = []
    plot.component_clicked.connect(hits.append)
    left = Qt.MouseButton.LeftButton
    vp = plot.plot.viewport()
    location = point(plot, 3.5, 0.4).toPoint()
    QTest.mousePress(vp, left, pos=location)
    plot.display(
        [replace(c, path=UUID(int=i + 11)) for i, c in enumerate(curves)], "", "dB"
    )
    QTest.mouseRelease(vp, left, pos=location)
    assert not hits
    QTest.mouseClick(vp, left, pos=location)
    assert hits == [UUID(int=11)]
    QTest.mouseClick(vp, left, Qt.KeyboardModifier.MetaModifier, pos=location)
    assert hits == [UUID(int=11)]
