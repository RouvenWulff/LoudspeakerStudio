"""Component endpoint presentation and editable sensitivity ranking."""

from pathlib import Path
from uuid import UUID

import numpy as np
import pytest
from PySide6.QtCore import QSettings
from PySide6.QtGui import QAction
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QTableWidgetItem
from pytestqt.qtbot import QtBot
from test_component_properties import enter, show
from test_results_workspace import confirm
from test_wiring import routed_network
from test_wiring_ui import KEY, LEFT

from loudspeakerstudio import models as m
from loudspeakerstudio.application.component_fields import component, tolerance_values
from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.tolerance import SensitivityRow
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.crossover import CrossoverWorkspace
from loudspeakerstudio.ui.curve_styles import driver
from loudspeakerstudio.ui.diagram_layout import Kind, Position
from loudspeakerstudio.ui.numeric_edit import NumericDraft
from loudspeakerstudio.ui.sensitivity_table import SensitivityTable


@pytest.mark.parametrize(
    ("part", "expected"),
    [
        (
            m.Inductor(reference="Lm", inductance_h=0.00033, tolerance_percent=5),
            ("0.3135", "0.3465", "mH"),
        ),
        (
            m.Capacitor(reference="C", capacitance_f=22e-6, tolerance_percent=10),
            ("19.8", "24.2", "µF"),
        ),
        (
            m.Resistor(reference="R", resistance_ohm=8, tolerance_percent=0),
            ("8", "8", "Ω"),
        ),
    ],
)
def test_engineering_endpoints(
    part: m.Resistor | m.Inductor | m.Capacitor, expected: tuple[str, str, str]
) -> None:
    assert tolerance_values(part) == expected


def test_endpoint_updates_and_switching(qtbot: QtBot) -> None:
    s = ProjectSession()
    uid = s.place_symbol(Tool.L, (10, 6))
    window = show(qtbot, s)
    left = window.crossover
    left.canvas.symbols[uid].setSelected(True)
    props = left.properties
    enter(props.nominal, "0.33")
    props.tolerance.activated.emit(props.tolerance.findText("±5%"))
    assert props.limits.isVisible()
    assert props.limits.text().replace(",", ".") == "0.3135 – 0.3465 mH"
    props.tolerance.activated.emit(0)
    assert not props.limits.isVisible()
    props.tolerance.activated.emit(props.tolerance.count() - 1)
    enter(props.custom, "0")
    assert props.limits.isVisible()
    assert props.limits.text().replace(",", ".") == "0.33 – 0.33 mH"
    before = left.splitter.sizes()
    requests = []
    panel = left.sensitivity
    panel.requested.connect(lambda: requests.append(panel.enabled_for_analysis()))
    left.sensitivity_tab.click()
    QApplication.processEvents()
    assert panel.isVisible() and not left.properties.isVisible()
    assert left.splitter.sizes() == before
    left.toggle.click()
    assert not panel.isVisible() and not left.properties_area.isVisible()
    left.sensitivity_tab.click()
    assert panel.isVisible() and not left.properties_area.isVisible()
    left.properties_tab.click()
    assert left.properties.isVisible() and not panel.isVisible()
    assert requests == [True, False, True, False]


def _cell(panel: SensitivityTable, row: int, col: int) -> QTableWidgetItem:
    item = panel.table.item(row, col)
    assert item is not None
    return item


def _workspace(
    qtbot: QtBot, tmp_path: Path, theme: Theme = DARK
) -> tuple[CrossoverWorkspace, ProjectSession, UUID, UUID]:
    session = ProjectSession()
    coil = session.place_symbol(Tool.L, (10, 6))
    cap = session.place_symbol(Tool.C, (24, 6))
    session.edit_component(cap, "tolerance_percent", "5")
    session.place_symbol(Tool.R, (38, 6))
    action = QAction("Component Properties")
    action.setCheckable(True)
    action.setChecked(True)
    store = QSettings(str(tmp_path / "table.ini"), QSettings.Format.IniFormat)
    left = CrossoverWorkspace([], action, session, store)
    action.setParent(left)
    qtbot.addWidget(left)
    left.canvas.display(session.project)
    left.apply_theme(theme)
    left.resize(490, 730)
    left.show_sensitivity()
    left.show()
    left.restore_split()
    QApplication.processEvents()
    return left, session, coil, cap


def _result(s: ProjectSession, uid: UUID, rank: int, peak: float) -> SensitivityRow:
    part = component(s.project.active_version, uid)
    assert isinstance(part, (m.Inductor, m.Capacitor))
    return SensitivityRow(
        uid,
        part.reference,
        float(part.tolerance_percent or 0),
        rank,
        np.array([0.0, peak]),
        peak,
        2400.0,
    )


@pytest.mark.parametrize("theme", [LIGHT, DARK])
def test_rank_color_order_and_selection(
    qtbot: QtBot, tmp_path: Path, theme: Theme
) -> None:
    left, s, coil, cap = _workspace(qtbot, tmp_path, theme)
    panel = left.sensitivity
    panel.set_results((_result(s, coil, 0, 0.5), _result(s, cap, 1, 1)), "")
    table = panel.table
    QApplication.processEvents()
    assert table.rowCount() == 3
    assert (
        _cell(panel, 0, 0).text() == component(s.project.active_version, cap).reference
    )
    assert _cell(panel, 1, 2).text() == "0.5 dB"
    assert _cell(panel, 0, 3).text() == "2.4 kHz"
    assert _cell(panel, 2, 1).text() == "Not specified"
    assert _cell(panel, 2, 2).text() == "—"
    image = table.viewport().grab().toImage()
    scale = image.devicePixelRatio()
    for i, rank in enumerate((1, 0)):
        rect = table.visualItemRect(_cell(panel, i, 2))
        color = image.pixelColor(
            round((rect.left() + 8) * scale), round((rect.bottom() - 3) * scale)
        )
        assert color == driver(rank, theme)
    QTest.mouseClick(
        table.viewport(), LEFT, pos=table.visualItemRect(_cell(panel, 1, 0)).center()
    )
    assert left.canvas.view.selected() == {coil}
    left.canvas.view.clear_selection()
    left.canvas.symbols[cap].setSelected(True)
    assert table.currentRow() == 0
    assert table.item(0, 0) in table.selectedItems()
    panel.set_results((_result(s, coil, 0, 1.25), _result(s, cap, 1, 1)), "")
    assert table.currentRow() == 1 and left.canvas.view.selected() == {cap}


def _editor(panel: SensitivityTable, row: int) -> NumericDraft:
    table = panel.table
    table.setCurrentCell(row, 1)
    table.setFocus()
    QTest.keyClick(table, KEY.Key_F2)
    QApplication.processEvents()
    return next(e for e in table.findChildren(NumericDraft) if e.isVisible())


def test_custom_edit_deferred_sort_undo_and_version(
    qtbot: QtBot, tmp_path: Path
) -> None:
    left, s, coil, cap = _workspace(qtbot, tmp_path)
    panel = left.sensitivity
    panel.set_results((_result(s, coil, 0, 3), _result(s, cap, 1, 1)), "")
    before = component(s.project.active_version, coil)
    assert isinstance(before, m.Inductor)
    editor = _editor(panel, 0)
    enter(editor, "1,25", confirm=False)
    panel.set_results((_result(s, coil, 0, 0.5), _result(s, cap, 1, 1)), "")
    assert _cell(panel, 0, 0).text() == before.reference
    assert editor.isVisible() and editor.text() == "1,25"
    panel.finish()
    QApplication.processEvents()
    after = component(s.project.active_version, coil)
    assert isinstance(after, m.Inductor) and after.tolerance_percent == 1.25
    assert after.dcr_ohm == before.dcr_ohm
    assert _cell(panel, 1, 0).text() == before.reference
    s.undo()
    assert component(s.project.active_version, coil) == before
    s.redo()
    assert component(s.project.active_version, coil) == after
    editor = _editor(panel, 1)
    enter(editor, "98", confirm=False)
    s.duplicate_version()
    new = s.project
    panel.set_results((), "No calculation")
    panel.finish()
    assert s.project is new


def test_preset_edit_and_invalid_input(qtbot: QtBot, tmp_path: Path) -> None:
    left, s, coil, _ = _workspace(qtbot, tmp_path)
    panel = left.sensitivity
    table = panel.table
    rect = table.visualItemRect(_cell(panel, 0, 1))
    QTest.mouseClick(table.viewport(), LEFT, pos=rect.center())
    assert panel.menu.isVisible()
    actions = {a.text(): a for a in panel.menu.actions()}
    assert "±3%" in actions
    panel.menu.setActiveAction(actions["±1%"])
    QTest.keyClick(panel.menu, KEY.Key_Return)
    QApplication.processEvents()
    part = component(s.project.active_version, coil)
    assert isinstance(part, m.Inductor) and part.tolerance_percent == 1
    assert left.canvas.view.selected() == {coil}
    editor = _editor(panel, 0)
    before = s.project
    with qtbot.waitSignal(left.canvas.view.rejected):
        enter(editor, "100")
        QApplication.processEvents()
    assert s.project is before


def test_custom_menu_zero_and_unset(qtbot: QtBot, tmp_path: Path) -> None:
    left, session, _, _ = _workspace(qtbot, tmp_path)
    left.resize(280, 540)
    panel = left.sensitivity
    panel.set_results((), "No calculation available for the incomplete circuit.")
    table = panel.table
    QApplication.processEvents()
    assert left.width() == 280
    item = _cell(panel, 2, 1)
    table.scrollToItem(item)
    QTest.mouseClick(table.viewport(), LEFT, pos=table.visualItemRect(item).center())
    QApplication.processEvents()
    assert panel.menu.isVisible()
    assert table.currentRow() == 2
    assert "±3%" not in [a.text() for a in panel.menu.actions()]
    custom = panel.menu.actions()[-1]
    assert custom.data() is None
    panel.menu.setActiveAction(custom)
    with qtbot.waitSignal(panel.menu.triggered, timeout=1000):
        QTest.keyClick(panel.menu, KEY.Key_Return)
    qtbot.waitUntil(
        lambda: any(e.isVisible() for e in table.findChildren(NumericDraft)),
        timeout=1500,
    )
    editor = next(e for e in table.findChildren(NumericDraft) if e.isVisible())
    enter(editor, "0")
    qtbot.waitUntil(lambda: _cell(panel, 2, 1).text() == "±0%")
    (uid,) = left.canvas.view.selected()
    part = component(session.project.active_version, uid)
    assert isinstance(part, m.Resistor) and part.tolerance_percent == 0
    enter(_editor(panel, 2), "")
    qtbot.waitUntil(lambda: _cell(panel, 2, 1).text() == "Not specified")
    part = component(session.project.active_version, uid)
    assert isinstance(part, m.Resistor) and part.tolerance_percent is None


def test_table_schedules_without_plot_and_highlights_curve(qtbot: QtBot) -> None:
    session, _ = routed_network(2)
    window = show(qtbot, session)
    confirm(window)
    left = window.crossover
    panel = left.sensitivity
    coil = next(
        p
        for p in session.project.active_version.circuit.components
        if isinstance(p, m.Inductor)
    )
    session.edit_component(coil.component_id, "tolerance_percent", "5")
    left.show_sensitivity()
    qtbot.waitUntil(lambda: not window.results.busy, timeout=10000)
    assert _cell(panel, 0, 0).text() == coil.reference
    assert _cell(panel, 0, 1).text() == "±5%"
    peak = _cell(panel, 0, 2).text()
    assert peak.endswith(" dB")
    nominal = window.results.model.current.acoustic
    enter(_editor(panel, 0), "1")
    QApplication.processEvents()
    qtbot.waitUntil(lambda: not window.results.busy, timeout=10000)
    assert window.results.model.current.acoustic is nominal
    assert _cell(panel, 0, 1).text() == "±1%"
    assert _cell(panel, 0, 2).text() != peak
    assert _cell(panel, 0, 2).text().endswith(" dB")
    window.diagrams.select(Position.TOP_LEFT, Kind.SENSITIVITY)
    plot = window.diagrams.plots[Position.TOP_LEFT]
    qtbot.waitUntil(
        lambda: any(c.path == coil.component_id and c.emphasis for c in plot.curves),
        timeout=10000,
    )
    left.canvas.view.clear_selection()
    qtbot.waitUntil(lambda: not any(c.emphasis for c in plot.curves))
    assert panel.table.currentRow() == -1
