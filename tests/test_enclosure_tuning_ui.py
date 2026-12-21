"""Exercise native tuning edits and independent workspace preferences."""

from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QToolButton
from pytestqt.qtbot import QtBot
from test_component_properties import wheel
from test_enclosure_tuning import BOX, ROUND
from test_enclosure_ui import window

from loudspeakerstudio.models import DriverDefinition, ThieleSmallParameters
from loudspeakerstudio.models.enclosure import Enclosures, Principle, Role
from loudspeakerstudio.models.ports import Shape, TuningMode
from loudspeakerstudio.ui.tuning import TuningEdit


def enter(editor: TuningEdit, text: str) -> None:
    editor.setFocus()
    editor.selectAll()
    QTest.keyClicks(editor, text)
    QTest.keyClick(editor, Qt.Key.Key_Return)


def test_port_edits(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    w.enclosure_button.click()
    e = w.enclosure
    t = e.tuning
    assert e.create_button.isVisible() and not t.isVisible()
    for selector in (e.variant,):
        buttons = selector.controls.findChildren(QToolButton)
        assert [b.defaultAction() for b in buttons] == list(selector.buttons.values())
        assert all(b.isVisible() for b in buttons)
        assert [b.isEnabled() for b in buttons] == [
            selector is e.variant,
            False,
            False,
            False,
        ]
    e.variant.buttons["new"].trigger()
    w.session.edit_enclosure(e.designs.set_cabinet(BOX), "Dimensions")
    e.principle.setCurrentIndex(1)
    assert not t.isVisible()
    e.adjust.click()
    assert t.isVisible()
    with patch.object(
        w.session.simulation, "refresh", wraps=w.session.simulation.refresh
    ) as refresh:
        for key, value in (("diameter_m", "60"), ("wall_m", "2"), ("length_m", "160")):
            enter(t.inputs[key], value)
        assert e.designs.chamber and e.designs.chamber.port == ROUND
        e.tabs.setCurrentIndex(0)
        assert e.view.values[2].text() == "0.45 L"
        e.tabs.setCurrentIndex(1)
        assert "34.6788 Hz" in e.tuning_caption.text()
        f = t.inputs["count"]
        f.setFocus()
        f.selectAll()
        QTest.keyClicks(f, "1.5")
        assert not e.tuning_caption.isVisible() and not t.readout.isVisible()
        QTest.keyClick(f, Qt.Key.Key_Return)
        assert f.text() == "1" and t.message.isVisible()
        QTest.keyClick(f, Qt.Key.Key_Up)
        assert f.text() == "2" and t.inputs["count"] is f
        QTest.mouseClick(f, Qt.MouseButton.LeftButton)
        wheel(f, 120, Qt.KeyboardModifier.ShiftModifier)
        assert f.text() == "12"
        enter(f, "1")
        t.mode.setCurrentIndex(1)
        assert "length_m" not in t.inputs and "target_hz" in t.inputs
        enter(t.inputs["target_hz"], "38")
        assert t.readout.cells[2][1].text() == "125.517 mm"
        t.shape.setCurrentIndex(1)
        assert not e.tuning_caption.isVisible()
        enter(t.inputs["width_m"], "45")
        enter(t.inputs["height_m"], "40")
        assert "Equal-area" in t.message.text()
        t.shape.setCurrentIndex(0)
        assert t.inputs["diameter_m"].text() == "60"
        w.session.undo()
        assert t.inputs["width_m"].text() == "45"
        w.session.redo()
        assert e.designs.chamber.port.shape == Shape.ROUND
        t.ends.setCurrentIndex(3)
        assert not e.tuning_caption.isVisible()
        enter(t.inputs["correction_m"], "43,047")
        assert t.readout.cells[2][1].text() == "125.517 mm"
        e.principle.setCurrentIndex(0)
        assert not t.isVisible() and "Net volume" in e.tuning_caption.text()
        assert "Fb" not in e.tuning_caption.text()
        w.session.undo()
        assert t.inputs["correction_m"].text() == "43.047"
        refresh.assert_not_called()


def test_instance_edits(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    s = w.session
    ts = ThieleSmallParameters(mms_kg=0.04, cms_m_per_n=0.001, sd_m2=0.015)
    uid = s.add_from_library(
        DriverDefinition(classification="Passive Radiator", thiele_small=ts)
    )
    original = s.project.get_driver(uid)
    w.enclosure_button.click()
    e = w.enclosure
    s.edit_enclosure(Enclosures().add_variant().configure(Principle.PASSIVE), "Start")
    e.inputs.volume_mode.setCurrentIndex(1)
    net = e.inputs.inputs["net_volume"]
    net.setFocus()
    QTest.keyClicks(net, "35")
    QTest.keyClick(net, Qt.Key.Key_Return)
    e.tabs.setCurrentIndex(1)
    e._assign(uid, Role.RADIATOR)
    e._assign(uid, Role.RADIATOR)
    t = e.tuning
    a, b = list(t.inputs.values())
    enter(a, "20")
    assert not t.mode.isEnabled() and "Coupled" in t.result.text()
    enter(b, "20")
    assert t.mode.isEnabled()
    assert "34.5243" in e.tuning_caption.text()
    t.mode.setCurrentIndex(1)
    enter(t.inputs["radiator_target_hz"], "99")
    assert "negative" in t.message.text() and not e.tuning_caption.isVisible()
    enter(t.inputs["radiator_target_hz"], "28")
    assert all("each" in line.text() for line in t.mass_lines.values())
    t.mode.setCurrentIndex(0)
    assert e.designs.chamber
    saved = e.designs.chamber
    assert saved.instances[0].added_kg == saved.instances[1].added_kg
    assert saved.instances[0].added_kg != 0.02
    assert len(next(iter(t.inputs.values())).text()) <= 10
    s.undo()
    assert e.designs.chamber.radiator_mode == TuningMode.TARGET
    s.redo()
    assert e.designs.chamber == saved
    assert s.project.get_driver(uid) == original
    e.principle.setCurrentIndex(0)
    assert not t.isVisible()
    e.principle.setCurrentIndex(2)
    assert e.designs.chamber == saved


def test_independent_layout(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    w.enclosure_button.click()
    QApplication.processEvents()
    e = w.enclosure
    e.create_button.click()
    QApplication.processEvents()
    panes = e.panes
    panes.moveSplitter(392, 1)
    enc = panes.sizes()
    e.tabs.setCurrentIndex(1)
    panes.moveSplitter(426, 1)
    simulation = panes.sizes()
    assert simulation != enc
    e.tabs.setCurrentIndex(0)
    w.drivers_button.click()
    QApplication.processEvents()
    w.drivers.moveSplitter(330, 1)
    drivers = w.drivers.sizes()
    w.workspace.click()
    QApplication.processEvents()
    w.splitter.moveSplitter(610, 1)
    crossover = w.splitter.sizes()
    w.enclosure_button.click()
    QApplication.processEvents()
    assert panes.sizes() == enc
    w.resize(820, 600)
    QApplication.processEvents()
    assert e.variant.controls.y() == e.variant.box.y()
    assert e.variant.box.width() > 135
    w.files.settings.sync()
    w.hide()
    again = window(qtbot, tmp_path)
    again.enclosure_button.click()
    QApplication.processEvents()
    p = again.enclosure.panes
    assert p.sizes() == enc
    again.enclosure.tabs.setCurrentIndex(1)
    assert p.sizes() == simulation
    again.drivers_button.click()
    QApplication.processEvents()
    assert again.drivers.sizes() == drivers
    again.workspace.click()
    QApplication.processEvents()
    assert again.splitter.sizes() == crossover
