"""Component field gestures, editing boundaries and live publication."""

from pathlib import Path
from unittest.mock import patch

import pytest
from numpy.testing import assert_array_equal
from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit, QWidget
from pytestqt.qtbot import QtBot
from test_acoustic import CAL
from test_component_properties import enter, show
from test_live_presentation import delayed
from test_results_workspace import confirm
from test_wiring import routed_network

from loudspeakerstudio import models as m
from loudspeakerstudio.application import component_fields as fields
from loudspeakerstudio.application import simulation
from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.simulation import solve_network
from loudspeakerstudio.ui.main_window import MainWindow

MOD = Qt.KeyboardModifier
SHIFT = MOD.ShiftModifier
KEY = Qt.Key
LEFT = Qt.MouseButton.LeftButton
PHASE = Qt.ScrollPhase


def scroll(
    widget: QWidget,
    dy: int = 120,
    mods: Qt.KeyboardModifier = MOD.NoModifier,
    *,
    x: int = 0,
    pixel: int = 0,
    pixel_x: int = 0,
    timestamp: int = 0,
    phase: Qt.ScrollPhase = PHASE.NoScrollPhase,
    outside: bool = False,
) -> bool:
    pos = QPoint(-4, -4) if outside else widget.rect().center()
    event = QWheelEvent(
        pos,
        widget.mapToGlobal(pos),
        QPoint(pixel_x, pixel),
        QPoint(x, dy),
        Qt.MouseButton.NoButton,
        mods,
        phase,
        False,
    )
    event.setTimestamp(timestamp)
    QApplication.sendEvent(widget, event)
    return event.isAccepted()


def number(editor: QLineEdit) -> str:
    return editor.text().replace(",", ".")


@pytest.fixture
def coil(qtbot: QtBot, tmp_path: Path) -> MainWindow:
    s = ProjectSession()
    uid = s.place_symbol(Tool.L, (10, 6))
    s.edit_component(uid, "inductance_h", "0.68")
    s.edit_component(uid, "dcr_ohm", "0.335")
    s.place_symbol(Tool.C, (17, 6))
    s.save(tmp_path / "local.lss")
    w = show(qtbot, s)
    # A synthetic mouse click does not activate a background Cocoa window.
    # Require real window-system activation before sending field gestures.
    handle = w.windowHandle()
    assert handle is not None
    handle.requestActivate()
    qtbot.waitUntil(lambda: handle.isExposed() and w.isActiveWindow())
    assert QApplication.activeWindow() is w
    w.crossover.canvas.symbols[uid].setSelected(True)
    QApplication.processEvents()
    return w


@pytest.mark.parametrize("series", ["E6", "E12", "E24"])
@pytest.mark.parametrize("initial", [0.68e-3, 0.91234e-3, 10e-6, 8.2, 0.99999, 999.0])
@pytest.mark.parametrize("sign", [-1, 1])
def test_preferred_coarse_identical_to_five(
    series: str, initial: float, sign: int
) -> None:
    expected = initial
    for _ in range(5):
        expected = fields.step_value(expected, series, sign)
    assert (
        fields.step_value(initial, series, sign * fields.PREFERRED_COARSE_STEPS)
        == expected
    )


@pytest.mark.parametrize("key", ["dcr_ohm", "esr_ohm"])
def test_fixed_increments_no_drift(key: str) -> None:
    s = ProjectSession()
    uid = s.place_symbol(Tool.L if key == "dcr_ohm" else Tool.C, (10, 6))
    part = fields.component(s.project.active_version, uid)
    field = fields.FIELDS[type(part)][1]
    part = fields.edit(part, key, "0,335")
    for coarse in (False, True):
        for direction in (1, -1):
            for _ in range(100):
                part = fields.edit(
                    part, key, fields.adjusted_text(field, part, direction, coarse)
                )
    assert getattr(part, key) == 0.335


def test_focus_and_pointer_gate(coil: MainWindow) -> None:
    w = coil
    p = w.crossover.properties
    n = p.nominal
    assert not n.hasFocus()
    assert not scroll(n)
    n.setFocus()
    assert n.hasFocus()
    assert not scroll(n)
    QTest.mouseClick(n, LEFT)
    assert not scroll(n, outside=True)
    assert not scroll(p.loss)
    assert not w.session.modified
    assert scroll(n)
    assert number(n) == "0.82" and w.session.modified
    assert n.hasFocus()
    scroll(n, -120)
    assert number(n) == "0.68"
    p.reference.setFocus()
    n.setFocus()
    assert not scroll(n)
    assert number(n) == "0.68"


def test_navigation_and_deactivation(coil: MainWindow) -> None:
    p = coil.crossover.properties
    n = p.nominal
    QTest.mouseClick(n, LEFT)
    QTest.keyClick(n, KEY.Key_Tab)
    assert p.coil_type.hasFocus()
    QTest.keyClick(p.coil_type, KEY.Key_Tab)
    assert p.wire.hasFocus()
    QTest.keyClick(p.wire, KEY.Key_Tab)
    assert p.loss.hasFocus() and scroll(p.loss)
    assert number(p.loss) == "0.345"
    QTest.keyClick(p.loss, KEY.Key_Backtab, SHIFT)
    assert p.wire.hasFocus()
    QTest.keyClick(p.wire, KEY.Key_Backtab, SHIFT)
    assert p.coil_type.hasFocus()
    QTest.keyClick(p.coil_type, KEY.Key_Backtab, SHIFT)
    assert n.hasFocus() and scroll(n)
    assert number(n) == "0.82"
    QApplication.sendEvent(coil, QEvent(QEvent.Type.WindowDeactivate))
    QApplication.sendEvent(coil, QEvent(QEvent.Type.WindowActivate))
    assert not scroll(n)
    QTest.mouseClick(n, LEFT)
    coil.drivers_button.click()
    coil.workspace.click()
    n.setFocus()
    assert not scroll(n) and number(n) == "0.82"


def test_other_window_disarms_numeric_wheel(coil: MainWindow, qtbot: QtBot) -> None:
    field = coil.crossover.properties.nominal
    QTest.mouseClick(field, LEFT)
    assert field.hasFocus()
    other = QWidget()
    qtbot.addWidget(other)
    other.show()
    other.windowHandle().requestActivate()
    qtbot.waitUntil(other.isActiveWindow)
    assert not coil.isActiveWindow() and not field.hasFocus()
    assert not scroll(field)
    assert number(field) == "0.68" and not coil.session.modified
    coil.windowHandle().requestActivate()
    qtbot.waitUntil(coil.isActiveWindow)
    field.setFocus()
    assert field.hasFocus() and not scroll(field)
    QTest.mouseClick(field, LEFT)
    assert scroll(field) and number(field) == "0.82"


def test_selection_version_and_reload_disarm(coil: MainWindow) -> None:
    s = coil.session
    c = coil.crossover.canvas
    p = coil.crossover.properties
    n = p.nominal
    uid = p.owner
    assert uid and s.path
    cap = next(
        x.component_id
        for x in s.project.active_version.circuit.components
        if isinstance(x, m.Capacitor)
    )
    QTest.mouseClick(n, LEFT)
    scroll(n, 90)
    # Rebind the same focused widget without any intervening focus events.
    with patch.object(c.view, "selected", return_value={cap}):
        p.show_selection("C")
        assert n.hasFocus() and not scroll(n)
    p.show_selection("L")
    assert n.hasFocus() and not scroll(n)
    QTest.mouseClick(n, LEFT)
    scroll(n, 30)
    assert not s.modified
    s.duplicate_version()
    c.symbols[uid].setSelected(True)
    n.setFocus()
    assert not scroll(n)
    QTest.mouseClick(n, LEFT)
    assert s.open_project(s.path)
    c.symbols[uid].setSelected(True)
    n.setFocus()
    assert not scroll(n) and not s.modified


@pytest.mark.parametrize("state", ["readOnly", "disabled"])
def test_ineligible_controls(coil: MainWindow, state: str) -> None:
    p = coil.crossover.properties
    n = p.nominal
    QTest.mouseClick(n, LEFT)
    set_state = n.setReadOnly if state == "readOnly" else n.setDisabled
    set_state(True)
    scroll(n)
    QTest.keyClick(n, KEY.Key_Up)
    p.plus.click()
    set_state(False)
    n.setFocus()
    assert not scroll(n)
    for control in (p.reference, p.series, p.tolerance):
        control.setFocus()
        scroll(control)
    assert not coil.session.modified and p.series.currentText() == "E12"


def test_partial_deltas_and_modes(coil: MainWindow) -> None:
    n = coil.crossover.properties.nominal
    QTest.mouseClick(n, LEFT)
    scroll(n, 90)
    scroll(n, -60)
    scroll(n, -30)
    assert not coil.session.modified
    scroll(n, -30)
    assert number(n) == "0.56"
    scroll(n, 60)
    scroll(n, 60, SHIFT)
    assert number(n) == "0.56"
    scroll(n, 60, SHIFT)
    assert number(n) == "1.5"
    scroll(n, 0, SHIFT, x=-120)
    assert number(n) == "0.56"
    scroll(n, 0, x=120)
    scroll(n, 240, pixel=4)
    assert number(n) == "0.82"
    scroll(n, 90)
    QApplication.sendEvent(n, QEvent(QEvent.Type.Leave))
    scroll(n, 30)
    assert number(n) == "0.82"


def test_precise_gesture_momentum_and_reentry(coil: MainWindow) -> None:
    p = coil.crossover.properties
    n = p.nominal
    QTest.mouseClick(n, LEFT)
    scroll(n, 0, phase=PHASE.ScrollBegin)
    scroll(n, pixel=15, phase=PHASE.ScrollUpdate)
    assert not coil.session.modified
    scroll(n, pixel=5, phase=PHASE.ScrollUpdate)
    assert number(n) == "0.82"
    scroll(n, pixel=120, phase=PHASE.ScrollMomentum)
    scroll(n, pixel=120, phase=PHASE.ScrollEnd)
    scroll(n, pixel=120, phase=PHASE.ScrollUpdate)
    assert number(n) == "0.82"
    scroll(n, 0, pixel=10, phase=PHASE.ScrollBegin)
    QTest.mouseClick(p.loss, LEFT)
    scroll(p.loss, pixel=120, phase=PHASE.ScrollUpdate)
    scroll(p.loss, pixel=120, phase=PHASE.ScrollMomentum)
    assert number(p.loss) == "0.335"
    scroll(p.loss, 0, pixel=-20, phase=PHASE.ScrollBegin)
    assert number(p.loss) == "0.325"


@pytest.mark.parametrize(
    "mod",
    [
        MOD.ControlModifier,
        MOD.MetaModifier,
        MOD.AltModifier,
        SHIFT | MOD.ControlModifier,
    ],
)
def test_no_other_step_modes(coil: MainWindow, mod: Qt.KeyboardModifier) -> None:
    p = coil.crossover.properties
    QTest.mouseClick(p.nominal, LEFT)
    scroll(p.nominal, 120, mod)
    QTest.keyClick(p.nominal, KEY.Key_Up, mod)
    QTest.mouseClick(p.plus, LEFT, mod)
    assert not coil.session.modified


@pytest.mark.parametrize("series", ["E6", "E12", "E24"])
def test_buttons_arrows_and_wheel(coil: MainWindow, series: str) -> None:
    p = coil.crossover.properties
    p.series.setCurrentText(series)
    n = p.nominal
    enter(n, "0.672")
    QTest.mouseClick(n, LEFT)
    scroll(n)
    regular = number(n)
    enter(n, "0.672")
    QTest.keyClick(n, KEY.Key_Up)
    assert number(n) == regular
    enter(n, "0.672")
    QTest.mouseClick(p.plus, LEFT)
    assert number(n) == regular
    enter(n, "0.672")
    scroll(coil.crossover.canvas.view.viewport())
    assert number(n) == regular
    enter(n, "0.672")
    for _ in range(5):
        QTest.keyClick(n, KEY.Key_Up)
    larger = number(n)
    enter(n, "0.672")
    QTest.mouseClick(p.plus, LEFT, SHIFT)
    assert number(n) == larger
    QTest.keyClick(n, KEY.Key_Down, SHIFT)
    assert number(n) != larger
    enter(n, "0.672")
    QTest.mouseClick(n, LEFT)
    scroll(n, 120, SHIFT)
    assert number(n) == larger


@pytest.mark.parametrize(
    "draft", ["", ",", ".", "1,4e-", "-3", "oops", "1e9999", "0.75"]
)
def test_draft_then_cancel(coil: MainWindow, draft: str) -> None:
    p = coil.crossover.properties
    n = p.nominal
    QTest.mouseClick(n, LEFT)
    enter(n, draft, confirm=False)
    scroll(n)
    QTest.keyClick(n, KEY.Key_Down, SHIFT)
    QTest.mouseClick(p.plus, LEFT)
    assert n.text() == draft and n.isModified() and n.hasFocus()
    assert not coil.session.modified
    QTest.keyClick(n, KEY.Key_Escape)
    assert number(n) == "0.68" and not coil.session.modified


@pytest.mark.parametrize(
    ("tool", "value", "higher", "lower", "coarse_up", "coarse_down"),
    [
        (Tool.L, "0.68", "0.82", "0.56", "1.8", "0.27"),
        (Tool.C, "10", "12", "8.2", "27", "3.9"),
        (Tool.R, "8.2", "10", "6.8", "22", "3.3"),
        (Tool.C, "820", "1000", "680", "2200", "330"),
    ],
)
def test_e12_examples(
    qtbot: QtBot,
    tool: Tool,
    value: str,
    higher: str,
    lower: str,
    coarse_up: str,
    coarse_down: str,
) -> None:
    s = ProjectSession()
    uid = s.place_symbol(tool, (10, 6))
    w = show(qtbot, s)
    c = w.crossover.canvas
    c.symbols[uid].setSelected(True)
    p = w.crossover.properties
    n = p.nominal
    enter(n, value)
    QTest.mouseClick(n, LEFT)
    cursor = n.cursorPosition()
    for dy, mod, target in [
        (120, MOD.NoModifier, higher),
        (-120, MOD.NoModifier, lower),
        (120, SHIFT, coarse_up),
        (-120, SHIFT, coarse_down),
    ]:
        label = c.symbols[uid].value
        scroll(n, dy, mod)
        assert n.hasFocus() and number(n) == target
        assert n.cursorPosition() == min(cursor, len(target))
        assert not n.hasSelectedText() and label != c.symbols[uid].value
        part = fields.component(s.project.active_version, uid)
        field = fields.FIELDS[type(part)][0]
        assert getattr(part, field.key) == field.parse(target)
        enter(n, value)
        cursor = n.cursorPosition()
    QTest.mouseClick(p.minus, LEFT, SHIFT)
    assert number(n) == coarse_down


@pytest.mark.parametrize("tool", [Tool.L, Tool.C])
def test_optional_loss_steps_and_boundaries(
    qtbot: QtBot, tool: Tool, tmp_path: Path
) -> None:
    s = ProjectSession()
    uid = s.place_symbol(tool, (10, 6))
    w = show(qtbot, s)
    w.crossover.canvas.symbols[uid].setSelected(True)
    p = w.crossover.properties
    loss = p.loss
    nominal = p.nominal.text()
    if tool is Tool.L:
        enter(loss, "")
    s.save(tmp_path / "loss.lss")
    QTest.mouseClick(loss, LEFT)
    scroll(loss, -120)
    assert not loss.text() and not s.modified
    scroll(loss)
    assert number(loss) == "0.01"
    scroll(loss, -120)
    assert number(loss) == "0"
    s.save()
    with patch.object(w.results, "refresh") as refresh:
        scroll(loss, -120, SHIFT)
        assert not s.modified and number(loss) == "0"
        refresh.assert_not_called()
    enter(loss, "0,335")
    assert number(loss) == "0.335"
    QTest.keyClick(loss, KEY.Key_Up)
    assert number(loss) == "0.345"
    QTest.keyClick(loss, KEY.Key_Down, SHIFT)
    assert number(loss) == "0.245"
    scroll(loss, 120, SHIFT)
    scroll(loss, -120)
    assert number(loss) == "0.335" and p.nominal.text() == nominal
    enter(loss, "", confirm=False)
    scroll(loss)
    assert loss.isModified() and not loss.text()
    QTest.keyClick(loss, KEY.Key_Return)
    assert (
        not loss.text()
        and getattr(fields.component(s.project.active_version, uid), p.keys[loss])
        is None
    )


def test_source_and_manual_precision(coil: MainWindow) -> None:
    w = coil
    c = w.crossover.canvas
    c.view.clear_selection()
    uid = next(
        x.component_id
        for x in w.session.project.active_version.circuit.components
        if isinstance(x, m.ACVoltageSource)
    )
    c.symbols[uid].setSelected(True)
    p = w.crossover.properties
    n = p.nominal
    QTest.mouseClick(n, LEFT)
    scroll(n)
    assert number(n) == "2.93" and not p.plus.isVisible()
    QTest.keyClick(n, KEY.Key_Down, SHIFT)
    assert number(n) == "1.93"
    enter(n, "1,234567891e-1", confirm=False)
    QTest.keyClick(n, KEY.Key_Return)
    scroll(n, 120, SHIFT)
    assert number(n) == "1.1234567891"
    enter(n, "0")
    scroll(n, -120)
    assert number(n) == "0"


def test_rebinding_and_manual_recovery(coil: MainWindow) -> None:
    p = coil.crossover.properties
    n = p.nominal
    QTest.mouseClick(n, LEFT)
    enter(n, "3.4e-", confirm=False)
    p.show_selection(p.text())
    assert n.isModified() and n.text() == "3.4e-"
    QTest.keyClick(n, KEY.Key_Return)
    assert number(n) == "0.68" and not coil.session.modified
    enter(n, "0,6775", confirm=False)
    p.loss.setFocus()
    assert number(n) == "0.6775"
    n.setFocus()
    p.show_selection(p.text())
    assert not scroll(n)
    QTest.mouseClick(n, LEFT)
    scroll(n)
    assert number(n) == "0.68"


def test_slow_fractional_wheel_and_series_reset(coil: MainWindow) -> None:
    p = coil.crossover.properties
    n = p.nominal
    QTest.mouseClick(n, LEFT)
    scroll(n, 100)
    QTest.qWait(550)
    scroll(n, 30)
    assert number(n) == "0.82"
    p.series.setCurrentText("E24")
    scroll(n, 110)
    assert number(n) == "0.82"
    scroll(n, 10)
    assert number(n) == "0.91"


def test_live_publication(qtbot: QtBot, tmp_path: Path) -> None:
    s, _ = routed_network(2)
    w = show(qtbot, s)
    confirm(w)
    c = w.crossover.canvas
    uid = next(
        x.component_id
        for x in s.project.active_version.circuit.components
        if x.reference == "L"
    )
    c.symbols[uid].setSelected(True)
    p = w.crossover.properties
    n = p.nominal
    enter(n, "0.68")
    s.save(tmp_path / "active.lss")
    qtbot.waitUntil(lambda: not w.results.busy)
    before = s.simulation.current
    QTest.mouseClick(n, LEFT)
    with (
        patch.object(s, "_apply", wraps=s._apply) as applied,
        patch.object(w.results, "step", wraps=w.results.step) as steps,
        patch.object(w.results, "refresh", wraps=w.results.refresh) as updates,
        patch.object(w.results.live, "submit", wraps=w.results.live.submit) as submit,
        patch.object(simulation, "solve_network", wraps=solve_network) as solve,
    ):
        with delayed() as started:
            scroll(n, 120, SHIFT)
            assert started.wait(5)
            assert number(n) == "1.8" and s.modified and w.isWindowModified()
            assert (
                applied.call_count
                == updates.call_count
                == submit.call_count
                == solve.call_count
                == 1
            )
            for _ in range(6):
                scroll(n, -120)
            assert number(n) == "0.56"
            assert applied.call_count == steps.call_count == 7
            assert updates.call_count == submit.call_count == solve.call_count == 1
            assert w.results.queued and not w.results.live.pending
            qtbot.waitUntil(lambda: updates.call_count == 2)
            assert s.simulation.current is not before
            assert solve.call_count == 2 and submit.call_count == 1
        qtbot.waitUntil(lambda: not w.results.busy)
        assert submit.call_count >= 2
        assert all(call.args[1] is s.project for call in submit.call_args_list[1:])
    assert not w.results.live.pending
    model = simulation.WorkspaceSimulation()
    model.refresh(s.project)
    model.declare(
        [r for d in s.project.drivers for r in d.definition.acoustic_measurements], CAL
    )
    model.confirm(s.project, simulation.Confirmation(compatible=True))
    expected = model.refresh(s.project)
    current = s.simulation.current
    assert current is not before and current.electrical and expected.electrical
    assert (
        current.acoustic
        and current.acoustic.total
        and expected.acoustic
        and expected.acoustic.total
    )
    assert_array_equal(
        current.electrical.input_impedance_ohm, expected.electrical.input_impedance_ohm
    )
    assert_array_equal(current.acoustic.total.values, expected.acoustic.total.values)
    assert_array_equal(
        w.diagrams.response.curves[-1].magnitude, expected.acoustic.total.level_db
    )
    assert_array_equal(
        w.diagrams.impedance.curves[0].magnitude,
        expected.electrical.impedance_magnitude_ohm,
    )
    assert (
        w.results.snapshot
        and w.results.snapshot.version_id == s.project.active_version.version_id
    )
    QTest.mouseClick(p.loss, LEFT)
    with patch.object(w.results, "refresh", wraps=w.results.refresh) as updates:
        scroll(p.loss, 120, SHIFT)
        assert updates.call_count == 1


def test_scroll_area_delivery(coil: MainWindow) -> None:
    left = coil.crossover
    n = left.properties.nominal
    win = coil.windowHandle()
    assert win
    left.splitter.setSizes([500, 100])
    QApplication.processEvents()
    bar = left.properties_area.verticalScrollBar()
    assert bar.maximum() > 0
    bar.setValue(0)
    pos = n.mapTo(coil, n.rect().center())
    assert coil.childAt(pos) is n
    QTest.wheelEvent(win, pos, QPoint(0, -120))
    QApplication.processEvents()
    assert bar.value() > 0 and not coil.session.modified
    bar.setValue(0)
    QTest.mouseClick(n, LEFT)
    assert n.hasFocus() and coil.isActiveWindow()
    start = bar.value()
    QTest.wheelEvent(win, n.mapTo(coil, n.rect().center()), QPoint(0, -120))
    QApplication.processEvents()
    assert bar.value() == start and number(n) == "0.56"


def test_invalid_limit_and_noop(coil: MainWindow) -> None:
    p = coil.crossover.properties
    n = p.nominal
    enter(n, "5e-321")
    coil.session.save()
    QTest.mouseClick(n, LEFT)
    before = coil.session.project
    with patch.object(coil.results, "refresh") as updates:
        scroll(n, -120, SHIFT)
        assert not coil.session.modified and coil.session.project is before
        updates.assert_not_called()
    enter(p.loss, "1e30")
    coil.session.save()
    QTest.mouseClick(p.loss, LEFT)
    with patch.object(coil.results, "refresh") as updates:
        scroll(p.loss)
        assert not coil.session.modified
        updates.assert_not_called()


def test_gesture_context_and_button_accessibility(coil: MainWindow) -> None:
    p = coil.crossover.properties
    n = p.nominal
    assert "Shift" in n.accessibleDescription() and "Shift" in p.plus.toolTip()
    assert "0.01" in p.loss.toolTip() and "0.1" in p.loss.toolTip()
    QTest.mouseClick(n, LEFT)
    scroll(n, 0, pixel=14, phase=PHASE.ScrollBegin)
    p.loss.setFocus()
    QTest.mouseClick(n, LEFT)
    scroll(n, 0, pixel=100, phase=PHASE.ScrollUpdate)
    assert not coil.session.modified
    scroll(n, 0, pixel=15, phase=PHASE.ScrollBegin)
    scroll(n, 0, SHIFT, pixel=12, phase=PHASE.ScrollUpdate)
    assert not coil.session.modified
    scroll(n, 0, SHIFT, pixel=8, phase=PHASE.ScrollUpdate)
    assert number(n) == "1.8"
    p.minus.setFocus()
    QTest.keyClick(p.minus, KEY.Key_Space, SHIFT)
    assert number(n) == "0.68"


@pytest.mark.parametrize(
    ("deltas", "interval"),
    [([1] * 60, 800), ([2, 4, 1, 3] * 6, 150), ([13, 12, 16, 19], 20), ([60], 1)],
)
def test_equal_trackpad_distance(
    coil: MainWindow, deltas: list[int], interval: int
) -> None:
    p = coil.crossover.properties
    n = p.nominal
    QTest.mouseClick(n, LEFT)
    scroll(n, 0, phase=PHASE.ScrollBegin)
    distance = 0
    with patch.object(coil.results, "refresh", wraps=coil.results.refresh) as updates:
        for i, dy in enumerate(deltas, 1):
            scroll(
                n, dy * 2, pixel=dy, phase=PHASE.ScrollUpdate, timestamp=i * interval
            )
            # Deliver distinct trackpad samples in separate Qt turns.
            QApplication.processEvents()
            distance += dy
            assert number(n) == ("0.68", "0.82", "1", "1.2")[distance // 20]
            assert n.hasFocus()
        assert distance == 60
        assert updates.call_count == (1 if len(deltas) == 1 else 3)
    scroll(n, 0, phase=PHASE.ScrollEnd)
    assert number(n) == "1.2"


def test_small_updates_survive_empty_events_and_refresh(coil: MainWindow) -> None:
    p = coil.crossover.properties
    n = p.nominal
    QTest.mouseClick(n, LEFT)
    scroll(n, 0, phase=PHASE.ScrollBegin)
    for _ in range(60):
        scroll(n, 2, pixel=1, phase=PHASE.ScrollUpdate)
        scroll(n, 0, phase=PHASE.ScrollUpdate)
    assert number(n) == "1.2"
    scroll(n, 0, pixel=27, phase=PHASE.ScrollUpdate)
    assert number(n) == "1.5"
    p.show_selection(p.text())
    coil.results.refresh()
    QApplication.processEvents()
    scroll(n, 0, pixel_x=1, phase=PHASE.ScrollUpdate)
    scroll(n, 0, pixel=13, phase=PHASE.ScrollUpdate)
    assert number(n) == "1.8"


def test_slow_unphased_pixels_and_fractional_reversal(coil: MainWindow) -> None:
    n = coil.crossover.properties.nominal
    QTest.mouseClick(n, LEFT)
    scroll(n, 0, pixel=19)
    QTest.qWait(550)
    scroll(n, 0, pixel=1)
    assert number(n) == "0.82"
    scroll(n, 0, pixel=19)
    scroll(n, 0, pixel=-1)
    assert number(n) == "0.82"
    scroll(n, 0, pixel=-19)
    assert number(n) == "0.68"


def test_mixed_deltas_in_one_gesture(coil: MainWindow) -> None:
    n = coil.crossover.properties.nominal
    QTest.mouseClick(n, LEFT)
    scroll(n, 0, phase=PHASE.ScrollBegin)
    for _ in range(10):
        scroll(n, 2, pixel=1, phase=PHASE.ScrollUpdate)
        # One small angle-only report must not erase the preceding pixel.
        scroll(n, 1, phase=PHASE.ScrollUpdate)
    assert not coil.session.modified
    scroll(n, 20, pixel=10, phase=PHASE.ScrollUpdate)
    assert number(n) == "0.82"
    scroll(n, 0, phase=PHASE.ScrollEnd)
    # A conventional wheel may include estimated pixel distances.
    scroll(n, 120, pixel=80)
    assert number(n) == "1"
    scroll(n, -120, SHIFT, pixel=-80)
    assert number(n) == "0.39"


def test_shift_redirected_pixels_and_gesture_boundaries(coil: MainWindow) -> None:
    n = coil.crossover.properties.nominal
    QTest.mouseClick(n, LEFT)
    scroll(n, 0, SHIFT, phase=PHASE.ScrollBegin)
    for _ in range(20):
        scroll(n, 0, SHIFT, x=2, pixel_x=1, phase=PHASE.ScrollUpdate)
    assert number(n) == "1.8"
    scroll(n, 0, SHIFT, pixel_x=19, phase=PHASE.ScrollUpdate)
    scroll(n, 0, SHIFT, phase=PHASE.ScrollEnd)
    scroll(n, 0, SHIFT, phase=PHASE.ScrollBegin)
    scroll(n, 0, SHIFT, pixel_x=1, phase=PHASE.ScrollUpdate)
    scroll(n, 0, SHIFT, pixel_x=80, phase=PHASE.ScrollMomentum)
    scroll(n, 0, SHIFT, pixel_x=80, phase=PHASE.ScrollUpdate)
    assert number(n) == "1.8"
    scroll(n, 0, SHIFT, phase=PHASE.ScrollBegin)
    scroll(n, 0, SHIFT, pixel=-20, phase=PHASE.ScrollUpdate)
    assert number(n) == "0.68"


def test_selection_interrupts_trackpad(coil: MainWindow) -> None:
    c = coil.crossover.canvas
    p = coil.crossover.properties
    n = p.nominal
    cap = next(
        x.component_id
        for x in coil.session.project.active_version.circuit.components
        if isinstance(x, m.Capacitor)
    )
    QTest.mouseClick(n, LEFT)
    scroll(n, 0, pixel=19, phase=PHASE.ScrollBegin)
    c.view.clear_selection()
    c.symbols[cap].setSelected(True)
    assert p.owner == cap
    assert not scroll(n, 0, pixel=40, phase=PHASE.ScrollUpdate)
    QTest.mouseClick(n, LEFT)
    scroll(n, 0, pixel=40, phase=PHASE.ScrollUpdate)
    scroll(n, 0, pixel=40, phase=PHASE.ScrollMomentum)
    scroll(n, 0, pixel=1, phase=PHASE.ScrollBegin)
    assert not coil.session.modified
    scroll(n, 0, pixel=19, phase=PHASE.ScrollUpdate)
    assert number(n) == "12"
