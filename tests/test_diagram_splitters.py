"""Drags, startup migration and local layout ownership in actual Qt windows."""

import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import QPoint, QSettings, Qt
from PySide6.QtTest import QTest
from pytestqt.qtbot import QtBot
from test_component_properties import show
from test_diagram_workspace import flush
from test_flexible_layouts import window
from test_measurement_cursor import check_pixels, move

from loudspeakerstudio.application import simulation
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.ui.arrangements import LAYOUT_KEY, Arrangement
from loudspeakerstudio.ui.diagram_grid import PROPORTIONS, Separator
from loudspeakerstudio.ui.diagram_layout import Kind, Position, assignment

LEFT = Qt.MouseButton.LeftButton
FIRST, SECOND, THIRD, FOURTH, FIFTH, LAST = Position
EXPECTED = [
    Kind.SPL,
    Kind.HORIZONTAL,
    Kind.IMPEDANCE,
    Kind.PHASE,
    Kind.SPINORAMA,
    Kind.HORIZONTAL_SONOGRAM,
]


def drag(handle: Separator, delta: int) -> None:
    start = handle.rect().center()
    if handle.columns:
        # Row handles own the intersections.
        start.setY(50)
    parent = handle.parentWidget()
    assert parent and parent.childAt(handle.mapToParent(start)) is handle
    end = start + (QPoint(delta, 0) if handle.columns else QPoint(0, delta))
    target = handle.mapToGlobal(end)
    QTest.mousePress(handle, LEFT, pos=start)
    QTest.mouseMove(handle, end)
    QTest.mouseRelease(handle, LEFT, pos=handle.mapFromGlobal(target))
    flush()


def test_fresh_layout_and_reset_scope(qtbot: QtBot) -> None:
    w = window(qtbot)
    d = w.diagrams
    assert d.arrangement == Arrangement.ONE_TWO
    assert list(d.kinds.values()) == EXPECTED
    assert list(d.plots) == [FIRST, SECOND, THIRD]
    assert w.layout_picker.buttons[Arrangement.ONE_TWO].isChecked()
    assert len(d._shells) == 3
    assert d.response.y() == 0 and d.response.width() == d.width()
    assert d.horizontal.x() == 0 and d.impedance.x() > 0
    assert d.response.height() / (d.height() - 1) == pytest.approx(0.6, abs=0.003)
    assert abs(d.horizontal.width() - d.impedance.width()) <= 1
    w.resize(1580, 1000)
    flush()
    d.select(LAST, Kind.DELAY)
    drag(d.grid.columns, 75)
    d.arrange(Arrangement.FOUR)
    drag(d.grid.rows[0], -75)
    settings = d.store
    saved = {
        k: settings.value(k) for k in settings.allKeys() if k.startswith(PROPORTIONS)
    }
    assert len(saved) == 2
    w.drivers_button.click()
    w.workspace.click()
    flush()
    w._reset_layout()
    flush()
    assert w.diagrams.arrangement == Arrangement.FOUR
    assert all(settings.value(k) == v for k, v in saved.items())
    w.theme_action.trigger()
    settings.setValue("schematic/movementMode", "disconnect")
    d.response.link_frequency.trigger()
    kinds = d.kinds.copy()
    d.toggle_maximum(THIRD)
    retained = {
        k: settings.value(k)
        for k in settings.allKeys()
        if not k.startswith(f"{PROPORTIONS}/FOUR/")
    }
    w.reset_diagrams.trigger()
    flush()
    assert not d.maximum and w.diagrams.arrangement == Arrangement.FOUR
    assert d.kinds == kinds and d.kinds[LAST] == Kind.DELAY
    assert {k: settings.value(k) for k in settings.allKeys()} == retained
    assert not d.response.link_frequency.isChecked()
    assert abs(d.response.height() - d.impedance.height()) <= 1
    d.arrange(Arrangement.ONE_TWO)
    flush()
    assert d.horizontal.width() > d.impedance.width()
    assert not w.session.modified


@pytest.mark.parametrize("layout", list(Arrangement))
def test_boundary_alignment_and_adjacent_drags(
    qtbot: QtBot, layout: Arrangement
) -> None:
    w = show(qtbot, ProjectSession())
    w.resize(1640, 1050)
    d = w.diagrams
    d.arrange(layout)
    flush()
    g = d.grid
    panels = d.plots.copy()
    rows = [h for h in g.rows if h.isVisible()]
    assert len(rows) == len(layout.rows) - 1
    split = [r for r, (n, _) in enumerate(layout.rows) if n == 2]
    assert g.columns.isVisible() == bool(split)
    if split:
        assert g.columns.y() == g.cellRect(split[0], 0).top()
        assert g.columns.geometry().bottom() == g.cellRect(split[-1], 0).bottom()
        assert g.columns.cursor().shape() == Qt.CursorShape.SplitHCursor
        for row_handle in rows:
            crossing = row_handle.geometry().intersected(g.columns.geometry())
            if not crossing.isEmpty():
                assert d.childAt(crossing.center()) is row_handle
        before = g.sizes(True)
        drag(g.columns, 90)
        assert g.sizes(True) == [before[0] + 90, before[1] - 90]
    for i, handle in enumerate(rows):
        assert handle.cursor().shape() == Qt.CursorShape.SplitVCursor
        before = g.sizes(False)
        drag(handle, 42)
        before[i] += 42
        before[i + 1] -= 42
        assert g.sizes(False) == before
    for pos, (row, col, span) in layout.cells(None).items():
        panel = panels[pos]
        assert panel.y() == g.cellRect(row, 0).top()
        assert panel.width() == (g.sizes(True)[col] if span == 1 else d.width())
        if col:
            assert panel.x() == g.columns.geometry().center().x() + 1
    assert d.plots == panels
    d.store.sync()
    other = show(qtbot, ProjectSession())
    other.resize(w.size())
    flush()
    restored = other.diagrams
    assert restored.arrangement == layout and restored.maximum is None
    assert other.layout_picker.buttons[layout].isChecked()
    assert layout.value in other.layout_action.toolTip()
    assert restored.grid.sizes(False) == pytest.approx(g.sizes(False), abs=1)
    if split:
        assert restored.grid.sizes(True) == pytest.approx(g.sizes(True), abs=1)


@pytest.mark.parametrize("layout", list(Arrangement))
def test_reset_only_selected_proportions(qtbot: QtBot, layout: Arrangement) -> None:
    w = show(qtbot, ProjectSession())
    w.resize(1640, 1050)
    d = w.diagrams
    d.select(FIRST, Kind.HORIZONTAL_SONOGRAM)
    d.select(LAST, Kind.DELAY)
    d.arrange(layout)
    flush()
    g = d.grid
    kinds, plots = d.kinds.copy(), d.plots.copy()
    original = {pos: p.geometry() for pos, p in plots.items()}
    for handle in [*g.rows, g.columns]:
        if handle.isVisible():
            before = g.sizes(handle.columns)
            drag(handle, 60)
            assert g.sizes(handle.columns) != before
    if layout == Arrangement.ONE_FOUR:
        d.toggle_maximum(THIRD)
        flush()
        assert d.maximum == THIRD
    w.reset_diagrams.trigger()
    flush()
    assert d.arrangement == layout and d.maximum is None
    assert w.layout_picker.buttons[layout].isChecked()
    assert d.kinds == kinds and d.plots == plots
    assert {pos: p.geometry() for pos, p in d.plots.items()} == original
    assert not w.session.modified


def test_drag_cursor_and_maximum(qtbot: QtBot) -> None:
    w = window(qtbot)
    w.resize(1580, 1030)
    flush()
    d = w.diagrams
    g = d.grid
    snap = w.results.snapshot
    project, current = w.session.project, w.session.simulation.current
    initial = g.sizes(False)
    with (
        patch.object(w.results.live, "submit") as submit,
        patch.object(simulation, "solve_network") as solve,
        patch.object(simulation, "coherent_sum") as add,
        patch.object(w.results.model, "refresh") as refresh,
    ):
        with patch.object(d, "_transition", wraps=d._transition) as transition:
            drag(g.rows[0], 95)
            drag(g.columns, 95)
            transition.assert_not_called()
        heights, widths = g.sizes(False), g.sizes(True)
        d.response.inspection.cursor.trigger()
        for maximum in (True, False):
            QTest.mouseDClick(d.response.header, LEFT, pos=QPoint(1, 10))
            flush()
            assert bool(d.maximum) == maximum
            assert g.columns.isVisible() != maximum
            move(d.response, 3, sum(d.response.state.ordinate) / 2)
            flush()
            for p in d.panels:
                overlay = p.inspection.overlay
                assert overlay.geometry() == p.plot.geometry()
                assert overlay.hz and abs(overlay.hz - 1000) < 15
            check_pixels(d.response)
        assert g.sizes(False) == heights and g.sizes(True) == widths
        assert d.horizontal.frequency_ticks == d.impedance.frequency_ticks
        w.resize(w.minimumSize())
        flush()
        assert w.size().toTuple() == (820, 600)
        assert all(p.plot.width() >= 180 and p.plot.height() >= 90 for p in d.panels)
        w.resize(1580, 1030)
        flush()
        assert g.sizes(False) == heights and g.sizes(True) == widths
        for handle in (g.rows[0], g.columns):
            saved = {k: d.store.value(k) for k in d.store.allKeys()}
            before = g.sizes(handle.columns)
            point = handle.rect().center()
            assert d.childAt(handle.mapToParent(point)) is handle
            QTest.mouseDClick(handle, LEFT, pos=point)
            QTest.mouseRelease(handle, LEFT, pos=point)
            flush()
            assert d.maximum is None and d.arrangement == Arrangement.ONE_TWO
            assert g.sizes(handle.columns) == before
            assert {k: d.store.value(k) for k in d.store.allKeys()} == saved
            drag(handle, -30)
            assert g.sizes(handle.columns) == [before[0] - 30, before[1] + 30]
        w.reset_diagrams.trigger()
        flush()
        assert g.sizes(False) == initial
        assert abs(d.horizontal.width() - d.impedance.width()) <= 1
        for mock in (solve, add, submit, refresh):
            mock.assert_not_called()
    assert w.results.snapshot is snap and w.session.simulation.current is current
    assert w.session.project is project and not w.session.modified


@pytest.mark.parametrize("value", [None, "obsolete", ["GRID"], 12])
def test_broken_settings(qtbot: QtBot, tmp_path: Path, value: object) -> None:
    store = QSettings(str(tmp_path / "local.ini"), QSettings.Format.IniFormat)
    if value is not None:
        store.setValue(LAYOUT_KEY, value)
    store.setValue(assignment(SECOND), ["bad"])
    store.setValue(f"{PROPORTIONS}/ONE_TWO/rows", "-1 10001")
    store.setValue(f"{PROPORTIONS}/ONE_TWO/columns", "nan inf")
    store.sync()
    d = show(qtbot, ProjectSession()).diagrams
    assert d.arrangement == Arrangement.ONE_TWO and list(d.kinds.values()) == EXPECTED
    assert d.response.height() / (d.height() - 1) == pytest.approx(0.6, abs=0.003)
    assert abs(d.horizontal.width() - d.impedance.width()) <= 1


@pytest.mark.parametrize("explicit", [True, False])
def test_sparse_historical_profile(
    qtbot: QtBot, tmp_path: Path, explicit: bool
) -> None:
    store = QSettings(str(tmp_path / "local.ini"), QSettings.Format.IniFormat)
    if explicit:
        store.setValue(assignment(LAST), Kind.DELAY.value)
    else:
        store.setValue("directivity/HORIZONTAL", "Both")
    store.sync()
    d = show(qtbot, ProjectSession()).diagrams
    assert d.arrangement == Arrangement.GRID
    assert list(d.kinds.values()) == [
        Kind.SPL,
        Kind.PHASE,
        Kind.IMPEDANCE,
        Kind.SPINORAMA,
        Kind.HORIZONTAL,
        Kind.DELAY if explicit else Kind.VERTICAL,
    ]
    d.arrange(Arrangement.TWO)
    d.store.sync()
    other = show(qtbot, ProjectSession()).diagrams
    assert other.arrangement == Arrangement.TWO and other.kinds == d.kinds
    other.arrange(Arrangement.GRID)
    assert list(other.plots) == list(Position)


def test_real_restarts(tmp_path: Path) -> None:
    """Only the isolated QSettings file is shared by the three processes."""
    program = """
import sys
from PySide6.QtCore import QSettings, QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from loudspeakerstudio.ui import project_actions
from loudspeakerstudio.ui.arrangements import Arrangement
from loudspeakerstudio.ui.diagram_layout import Position, Kind
from loudspeakerstudio.ui.main_window import MainWindow

app = QApplication([])
path, stage = sys.argv[1:]
project_actions.QSettings = lambda *_: QSettings(path, QSettings.Format.IniFormat)
w = MainWindow()
d = w.diagrams
g = d.grid
expected = {"single": Arrangement.SINGLE, "reset": Arrangement.FOUR}.get(
    stage, Arrangement.ONE_TWO
)
assert d.arrangement == expected and not d.maximum
assert w.layout_picker.buttons[expected].isChecked()
assert expected.value in w.layout_action.toolTip()
w.resize(1740 if stage=="write" else 1560, 1000)
w.show()
w.workspace.click()
def settle():
    for _ in range(4):
        app.processEvents()
settle()

def set_ratio(h, value):
    a,b = g.sizes(h.columns)
    delta = round((a+b)*value)-a
    start = h.rect().center()
    end = start + (QPoint(delta,0) if h.columns else QPoint(0,delta))
    QTest.mousePress(h,Qt.MouseButton.LeftButton,pos=start)
    QTest.mouseRelease(h,Qt.MouseButton.LeftButton,pos=end)
    settle()

for layout, height, width in [(Arrangement.ONE_TWO,.70,.60),(Arrangement.FOUR,.45,.38)]:
    d.arrange(layout)
    settle()
    if layout==Arrangement.FOUR and stage in ("reset", "single"):
        height = width = .5
    if stage=="write":
        set_ratio(g.rows[0],height)
        set_ratio(g.columns,width)
    for columns, value in [(False,height),(True,width)]:
        sizes=g.sizes(columns)
        assert abs(sizes[0]/sum(sizes)-value)<.003,(layout, sizes, value)
if stage=="write":
    d.select(Position.BOTTOM_RIGHT,Kind.DELAY)
    d.arrange(Arrangement.ONE_TWO)
    d.toggle_maximum(Position.TOP_RIGHT)
    assert d.maximum==Position.TOP_RIGHT
else:
    assert d.kinds[Position.BOTTOM_RIGHT]==Kind.DELAY
    if stage=="read":
        d.toggle_maximum(Position.MIDDLE_LEFT)
        w.reset_diagrams.trigger()
        settle()
        assert d.maximum is None and d.arrangement==Arrangement.FOUR
    else:
        d.arrange(Arrangement.SINGLE)
assert w.close()
d.store.sync()
"""
    for stage, scale in [
        ("write", "1"),
        ("read", "2"),
        ("reset", "1"),
        ("single", "1"),
    ]:
        subprocess.run(
            [
                sys.executable,
                "-I",
                "-W",
                "error",
                "-c",
                program,
                str(tmp_path / "local.ini"),
                stage,
            ],
            cwd=tmp_path,
            check=True,
            timeout=45,
            env={
                **os.environ,
                "QT_QPA_PLATFORM": "offscreen",
                "QT_SCALE_FACTOR": scale,
            },
        )


def test_extreme_drags_and_temporary_constraints(qtbot: QtBot) -> None:
    w = window(qtbot)
    w.resize(1700, 1050)
    d = w.diagrams
    d.arrange(Arrangement.GRID)
    flush()
    g = d.grid
    drag(g.columns, 2000)
    drag(g.rows[1], 2000)
    drag(g.rows[0], -2000)
    widths, heights = g.sizes(True), g.sizes(False)
    assert widths[0] > widths[1] and heights[1] > max(heights[0], heights[2])
    for width, height in [(820, 600), (1700, 1050)]:
        w.resize(width, height)
        flush()
        assert w.size().toTuple() == (width, height)
        for panel in d.panels:
            assert panel.plot.width() >= 180 and panel.plot.height() >= 90
            assert panel.header.width() == panel.width()
    assert g.sizes(True) == widths and g.sizes(False) == heights
    d.arrange(Arrangement.TWO)
    d.arrange(Arrangement.GRID)
    flush()
    assert g.sizes(True) == pytest.approx(widths, abs=1)
    assert g.sizes(False) == pytest.approx(heights, abs=1)
