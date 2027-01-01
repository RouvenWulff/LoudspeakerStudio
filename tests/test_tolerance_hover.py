"""Preview component influence independently of model selection and sampling."""

from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from uuid import UUID

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QSettings, Qt
from PySide6.QtGui import QImage, QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget
from pytestqt.qtbot import QtBot
from shiboken6.Shiboken import isValid
from test_curve_highlight import flat, move, point
from test_wheel_frames import drain, wired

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
    assert plot.persistent_focus == first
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
    ):
        original = graphic()
        assert not original.isNull()
        hover(legend, target)
        qtbot.waitUntil(lambda: plot.focus == second)
        assert selected() == [second]
        assert [c.rect for c in legend.cells] == list(cells.values())
        assert canvas.view.selected() == {first} and plot.persistent_focus == first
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
        canvas.view.clear_selection()
        drain(qtbot, w)
        assert plot.focus is None and selected() == []
        canvas.symbols[first].setSelected(True)
        drain(qtbot, w)
        assert plot.focus == first and selected() == [first]
        assert t.data.samples is saved.samples and t.data.worst is saved.worst
        assert s.project is before and s.history.revision == revision
        assert len(s.history.past) == undo
        for method in (draws, search, rank, jobs):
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


def test_hover_requires_unambiguous_trace_and_no_cursor(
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
    move(plot, point(plot, 3.1, 0.6))
    qtbot.waitUntil(lambda: plot.focus == b)
    assert plot.persistent_focus == a
    move(plot, point(plot, 3.1, 0.3))
    qtbot.waitUntil(lambda: plot.focus == a)
    assert info.overlay.highlight.current is None and not info._dwell.isActive()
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
        qtbot.waitUntil(lambda: plot.focus == b)
        assert legend.details.isVisible() and plot.persistent_focus == a
        legend.details.hide()
        assert plot.focus == a
