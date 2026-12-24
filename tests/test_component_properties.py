"""Offscreen editing through the real workspace, wheel events and modal choices."""

from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
from PySide6.QtCore import QLocale, QPoint, Qt, QTimer
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit, QWidget
from pytestqt.qtbot import QtBot
from test_placement_rotation import drag_tool
from test_results_workspace import confirm
from test_schematic_gestures import grid
from test_wiring import drawing, pin, routed_network
from test_wiring_ui import KEY, LEFT, hover

from loudspeakerstudio import models as m
from loudspeakerstudio.application.component_fields import component
from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import elements
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.driver_assignment import AssignmentDialog
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.schematic_preview import Preview

MOD = Qt.KeyboardModifier


def show(qtbot: QtBot, s: ProjectSession) -> MainWindow:
    w = MainWindow(s)
    qtbot.addWidget(w, before_close_func=lambda _: s.new_project())
    w.resize(w.minimumSize())
    w.show()
    w.workspace.click()
    QApplication.processEvents()
    return w


@pytest.fixture
def window(qtbot: QtBot) -> MainWindow:
    return show(qtbot, ProjectSession())


def enter(editor: QLineEdit, text: str, *, confirm: bool = True) -> None:
    editor.setFocus()
    editor.selectAll()
    QTest.keyClick(editor, KEY.Key_Backspace)
    QTest.keyClicks(editor, text)
    if confirm:
        QTest.keyClick(editor, KEY.Key_Return)


def wheel(
    port: QWidget,
    dy: int = 120,
    mods: Qt.KeyboardModifier = MOD.NoModifier,
    pixels: QPoint = QPoint(),
    phase: Qt.ScrollPhase = Qt.ScrollPhase.NoScrollPhase,
    dx: int = 0,
) -> None:
    pos = port.rect().center()
    e = QWheelEvent(
        pos,
        port.mapToGlobal(pos),
        pixels,
        QPoint(dx, dy),
        Qt.MouseButton.NoButton,
        mods,
        phase,
        False,
    )
    QApplication.sendEvent(port, e)
    assert e.isAccepted()


@pytest.mark.parametrize("theme", [LIGHT, DARK])
@pytest.mark.parametrize("tool", [Tool.R, Tool.L, Tool.C])
def test_fields(window: MainWindow, theme: Theme, tool: Tool) -> None:
    w = window
    w.apply_theme(theme)
    s = w.session
    uid = s.place_symbol(tool, (10, 6))
    c = w.crossover.canvas
    c.symbols[uid].setSelected(True)
    p = w.crossover.properties
    assert p.nominal.isVisible() and p.series.currentText() == "E12"
    assert p.loss.isVisible() == (tool != Tool.R)
    assert p.tolerance.currentText() == ("±3%" if tool == Tool.L else "Not specified")
    assert not p.driver.isVisible()
    enter(p.reference, "Custom1")
    assert component(s.project.active_version, uid).reference == "Custom1"
    before = s.project
    enter(p.nominal, "3,4e-", confirm=False)
    assert s.project is before
    QTest.keyClick(p.nominal, KEY.Key_Return)
    assert s.project is before and w.statusBar().currentMessage()
    enter(p.nominal, "1.78", confirm=False)
    QTest.keyClick(p.nominal, KEY.Key_Escape)
    assert s.project is before
    enter(p.nominal, "1,78")
    if tool != Tool.R:
        enter(p.loss, "0")
        assert p.loss.text() == "0"
    presets = (None, 1, 2, 3, 5, 10, 20) if tool == Tool.L else (None, 1, 2, 5, 10, 20)
    for index, percent in enumerate(presets):
        p.tolerance.activated.emit(index)
        assert (
            getattr(component(s.project.active_version, uid), "tolerance_percent")
            == percent
        )
    p.tolerance.activated.emit(len(presets))
    assert p.custom.isVisible()
    enter(p.custom, "2,125")
    assert p.tolerance.currentText() == "Custom"
    enter(p.custom, "100")
    assert (
        getattr(component(s.project.active_version, uid), "tolerance_percent") == 2.125
    )
    before = s.project
    p.series.setCurrentText("E6")
    assert s.project is before
    layout = drawing(s)
    old_label = c.symbols[uid].value
    wheel(c.view.viewport())
    assert p.nominal.text().replace(",", ".") == "2.2"
    assert c.symbols[uid].value != old_label
    assert drawing(s) == layout
    p.minus.click()
    assert p.nominal.text().replace(",", ".") == "1.5"
    QTest.keyClick(p.nominal, KEY.Key_Up)
    assert p.nominal.text().replace(",", ".") == "2.2"
    wheel(c.view.viewport(), -120)
    assert p.nominal.text().replace(",", ".") == "1.5"
    assert (
        getattr(component(s.project.active_version, uid), "tolerance_percent") == 2.125
    )
    if tool != Tool.R:
        assert p.loss.text() == "0"
    assert not p.grab().isNull()


def test_source_and_ground(window: MainWindow) -> None:
    w = window
    c = w.crossover.canvas
    layout = drawing(w.session)
    owner = layout.parts[0].owner
    p = w.crossover.properties
    with patch("loudspeakerstudio.ui.component_properties.QLocale") as locale:
        locale.system.return_value = QLocale("de_DE")
        c.symbols[owner].setSelected(True)
        assert p.nominal.text() == "2,83"
        assert not any(
            x.isVisible() for x in (p.reference, p.series, p.loss, p.tolerance)
        )
        enter(p.nominal, "-2")
        assert p.nominal.text() == "2,83" and not w.session.modified
        enter(p.nominal, "4.125", confirm=False)
        w._finish_edits()
        assert p.nominal.text() == "4,125"
        assert c.symbols[owner].value.replace(",", ".") == "4.125V"
    c.view.clear_selection()
    c.symbols[layout.grounds[0].owner].setSelected(True)
    assert p.summary.isVisible() and not p.keys
    assert all(not widget.isVisible() for widget in p.rows)


def test_preference(qtbot: QtBot, tmp_path: Path) -> None:
    s = ProjectSession()
    uid = s.place_symbol(Tool.C, (13, 6))
    s.edit_component(uid, "capacitance_f", "8.415")
    s.save(tmp_path / "pref.lss")
    w = show(qtbot, s)
    w.crossover.canvas.symbols[uid].setSelected(True)
    before = s.project
    current = s.simulation.current
    w.crossover.properties.series.setCurrentText("E24")
    w.files.settings.sync()
    assert not s.modified and s.project is before and s.simulation.current is current
    assert (
        show(qtbot, ProjectSession()).crossover.properties.series.currentText() == "E24"
    )


def test_navigation(window: MainWindow) -> None:
    w = window
    s = w.session
    v = w.crossover.canvas.view
    port = v.viewport()
    uid = s.place_symbol(Tool.R, (11, 4))
    ground = drawing(s).grounds[0].owner
    source = drawing(s).parts[0].owner
    driver = s.place_symbol(Tool.D, (18, 8), create_driver=True)
    s.connect_wire(pin(source), pin(uid))
    wire = drawing(s).routes[0].route_id
    before = s.project
    scale = v.transform().m11()
    x, y = v.horizontalScrollBar(), v.verticalScrollBar()
    x0, y0 = x.value(), y.value()
    wheel(port, -120)
    assert v.transform().m11() == scale and x.value() == x0 and y.value() > y0
    for ids, wires in [
        (set(), {wire}),
        ({uid}, {wire}),
        ({source}, set()),
        ({driver}, set()),
        ({ground}, set()),
        ({uid, driver}, set()),
    ]:
        v.clear_selection()
        v.wires.update(wires)
        for i in ids:
            v.canvas.symbols[i].setSelected(True)
        wheel(port, -120)
        assert s.project is before
    v.clear_selection()
    v.canvas.symbols[uid].setSelected(True)
    y0 = y.value()
    wheel(port, -120, MOD.ShiftModifier)
    assert x.value() > x0 and y.value() == y0
    wheel(port, 120, MOD.ControlModifier)
    assert v.transform().m11() > scale
    wheel(port, -120, pixels=QPoint(-3, 4), phase=Qt.ScrollPhase.ScrollUpdate)
    wheel(port, 120, pixels=QPoint(2, 7))
    wheel(port, 30)
    wheel(port, 120, dx=120)
    wheel(port, 120, MOD.AltModifier)
    assert s.project is before
    v.begin(Tool.C)
    wheel(port)
    assert v.tool == Tool.C
    v.cancel()
    v.start = pin(uid)
    wheel(port)
    assert v.start == pin(uid)
    v.cancel()
    v.moving = uid
    wheel(port)
    assert v.moving == uid and s.project is before
    v.cancel()


@pytest.mark.parametrize("mode", ["button", "key", "drag", "wire"])
@pytest.mark.parametrize("mixed", [False, True])
def test_proposals(window: MainWindow, mode: str, mixed: bool) -> None:
    w = window
    s = w.session
    if mixed:
        s.add_from_library(m.DriverDefinition(classification="Passive Radiator"))
    a, b = s.add_driver(), s.add_driver()
    s.rename_driver(a, "Woofer")
    v = w.crossover.canvas.view
    port = v.viewport()
    row = 7
    if mode == "wire":
        source = drawing(s).parts[0]
        row = source.anchor(True)[1]
        end = s.place_symbol(Tool.R, (20, row))
        s.connect_wire(pin(source.owner), pin(end))
    point = v.mapFromScene(grid(10, row))
    before = s.project
    if mode == "drag":
        button, local = drag_tool(w, Tool.D, point)
    else:
        if mode == "key":
            QTest.keyClick(v, KEY.Key_D)
        else:
            QTest.mouseClick(v.canvas.tools.buttons[Tool.D], LEFT)
        hover(port, point)
    with patch.object(Preview, "badge") as badge:
        assert not port.grab().isNull()
        assert "Woofer" in badge.call_args.args[0]
    assert s.project is before
    if mode == "drag":
        QTest.mouseRelease(button, LEFT, pos=local)
    else:
        QTest.mouseClick(port, LEFT, pos=point)
    (part,) = elements(s.project)
    assert part.driver_id == a
    if mode == "wire":
        assert part.positive_node_id and part.negative_node_id
    layout = drawing(s)
    p = w.crossover.properties
    assert p.driver.currentData() == a and not p.nominal.isVisible()
    p.polarity.activated.emit(1)
    p.driver.activated.emit(1)
    (edited,) = elements(s.project)
    assert edited.driver_id == b and edited.component_id == part.component_id
    assert edited.polarity is m.Polarity.INVERTED
    assert edited.positive_node_id == part.positive_node_id
    assert edited.negative_node_id == part.negative_node_id
    assert drawing(s) == layout and len(s.project.drivers) == 2 + int(mixed)
    assert p.driver.count() == 2


@pytest.mark.parametrize("existing", [False, True])
@pytest.mark.parametrize("action", ["cancel", "new", "reuse"])
def test_placement_dialog(window: MainWindow, existing: bool, action: str) -> None:
    s = window.session
    v = window.crossover.canvas.view
    if existing:
        s.place_symbol(Tool.D, (13, 6), create_driver=True)
    before = s.project
    events = []

    def changed() -> None:
        events.append(s.project)
        window._refresh()

    s.on_change = changed

    def choose() -> None:
        dialog = QApplication.activeModalWidget()
        assert isinstance(dialog, AssignmentDialog)
        try:
            assert s.project is before and not dialog.grab().isNull()
            assert hasattr(dialog, "reuse") == existing
            if action == "new":
                dialog.new_button.click()
            elif action == "reuse" and existing:
                dialog.reuse.click()
            elif action == "cancel":
                QTest.keyClick(dialog, KEY.Key_Escape)
        finally:
            if dialog.isVisible():
                dialog.reject()

    v.begin(Tool.D)
    QTimer.singleShot(0, choose)
    QTest.mouseClick(v.viewport(), LEFT, pos=v.mapFromScene(grid(8, 7)))
    assert not v.tool and window.pages.currentWidget() is window.splitter
    if action == "cancel" or (action == "reuse" and not existing):
        assert s.project is before and not events
        return
    assert events == [s.project]
    assert len(s.project.drivers) == int(existing) + int(action == "new")
    assert window.drivers.list.count() == len(s.project.drivers)
    assert elements(s.project)[-1].driver_id == s.project.drivers[-1].driver_id


@pytest.mark.parametrize("ways", [2, 3])
def test_live_results(qtbot: QtBot, ways: int) -> None:
    s, _ = routed_network(ways)
    w = show(qtbot, s)
    confirm(w)
    v = w.crossover.canvas.view
    coil = next(
        c.component_id
        for c in s.project.active_version.circuit.components
        if isinstance(c, m.Inductor) and c.reference == "L"
    )
    v.canvas.symbols[coil].setSelected(True)
    a, z = w.diagrams.response, w.diagrams.impedance
    total, impedance = a.curves[-1].magnitude, z.curves[0].magnitude
    before = s.simulation.current
    p = w.crossover.properties
    enter(p.nominal, "0.83", confirm=False)
    assert s.simulation.current is before
    QTest.keyClick(p.nominal, KEY.Key_Return)
    assert not np.array_equal(total, a.curves[-1].magnitude)
    assert not np.array_equal(impedance, z.curves[0].magnitude)
    last = a.curves[-1].magnitude
    wheel(v.viewport())
    assert p.nominal.text() == "1"
    assert not np.array_equal(last, a.curves[-1].magnitude)
    for d in (a, z):
        lo, hi = d.state.magnitude
        wheel(d.plot.viewport(), 120, MOD.ShiftModifier)
        if d is a:
            assert d.state.magnitude == (lo, hi + 5)
            wheel(d.plot.viewport(), -120, MOD.ShiftModifier)
        assert d.state.magnitude == (lo, hi)
        wheel(d.plot.viewport(), 120, MOD.ControlModifier)
        assert d.state.magnitude == (lo, hi + 5)
    s.place_symbol(Tool.R, (20, 7))
    assert (
        a.curves[-1].total
        and z.curves
        and "Active paths only" in v.accessibleDescription()
        and v.canvas.hint.isHidden()
    )
    assert s.simulation.current.inactive
