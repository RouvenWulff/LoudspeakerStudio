"""Exercise native tuning edits and independent workspace preferences."""

from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from test_component_properties import wheel
from test_enclosure_tuning import BOX, ROUND
from test_enclosure_ui import start, window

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
    assert e.browser.buttons["new"].isEnabled()
    assert all(
        not e.browser.buttons[k].isEnabled() for k in ("rename", "duplicate", "delete")
    )
    start(w)
    e.closed.mode.setCurrentIndex(0)
    from loudspeakerstudio.models.enclosure import VolumeDefinition, VolumeMode
    from loudspeakerstudio.models.volume import balance

    sample = Enclosures().add_variant().set_cabinet(BOX)
    assert sample.chamber
    physical = balance(
        replace(sample.chamber, principle=Principle.REFLEX, port=ROUND),
        w.session.project,
    )
    w.session.edit_enclosure(
        e.designs.set_volume(VolumeDefinition(VolumeMode.NET, physical.net)),
        "Net reference",
    )
    e.principle.setCurrentIndex(1)
    assert not t.mode.isVisible()
    assert t.alignment.currentText() == "Maximally Flat"
    t.alignment.setCurrentIndex(1)
    assert t.alignment.currentText() == "Manual"
    e.tabs.setCurrentIndex(0)
    assert e.tuning.isVisible()
    e.tabs.setCurrentIndex(0)
    assert t.isVisible()
    with patch.object(
        w.session.simulation, "refresh", wraps=w.session.simulation.refresh
    ) as refresh:
        for key, value in (("diameter_m", "60"), ("wall_m", "2"), ("length_m", "160")):
            enter(t.inputs[key], value)
        assert e.designs.chamber and e.designs.chamber.port == replace(
            ROUND, whole_mm=True
        )
        e.create_cabinet()
        w.session.edit_enclosure(e.designs.set_cabinet(BOX), "Dimensions")
        e.inputs.volume_mode.setCurrentIndex(0)
        assert (
            e.view.values[2].text() == "0.5 L"
            and "driver" in e.view.values[2].toolTip()
        )
        assert t.inputs["count"].isReadOnly()
        e.tabs.setCurrentIndex(0)
        assert (
            t.inputs["target_hz"].text() == "34.68"
            and t.readout.cells[2][1].text() == "34.68 Hz"
        )
        e.inputs.volume_mode.setCurrentIndex(1)
        f = t.inputs["count"]
        assert not f.isReadOnly()
        f.setFocus()
        f.selectAll()
        QTest.keyClicks(f, "1.5")
        assert "Fb" not in t.result.text() and not t.readout.isVisible()
        QTest.keyClick(f, Qt.Key.Key_Return)
        assert f.text() == "1" and t.message.isVisible()
        QTest.keyClick(f, Qt.Key.Key_Up)
        assert f.text() == "2" and t.inputs["count"] is f
        QApplication.processEvents()
        e.viewport_scroll.ensureWidgetVisible(f)
        QApplication.processEvents()
        assert f.visibleRegion().contains(f.rect().center())
        QTest.mouseClick(f, Qt.MouseButton.LeftButton)
        wheel(f, 120, Qt.KeyboardModifier.ShiftModifier)
        assert f.text() == "12"
        enter(f, "1")
        assert e.inputs.definition.isHidden()
        assert "length_m" in t.inputs and "target_hz" in t.inputs
        enter(t.inputs["target_hz"], "38")
        assert (
            t.inputs["length_m"].text() == "126"
            and t.readout.cells[2][1].text() != "— Hz"
        )
        t.shape.setCurrentIndex(1)
        assert "Fb" not in t.result.text()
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
        assert "Fb" not in t.result.text()
        enter(t.inputs["correction_m"], "43,047")
        assert (
            t.inputs["length_m"].text() == "126"
            and t.readout.cells[2][1].text() != "— Hz"
        )
        e.principle.setCurrentIndex(0)
        assert not t.isVisible() and e.inputs.inputs["net_volume"].isVisible()
        assert "Fb" not in t.result.text()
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
    start(w)
    e.principle.setCurrentIndex(2)
    e.inputs.volume_mode.setCurrentIndex(1)
    net = e.inputs.inputs["net_volume"]
    net.setFocus()
    QTest.keyClicks(net, "35")
    QTest.keyClick(net, Qt.Key.Key_Return)
    # Assignment and persistent edits belong to Simulation.
    e.assign_existing(uid, Role.RADIATOR)
    e.assign_existing(uid, Role.RADIATOR)
    t = e.tuning
    assert e.designs.chamber
    enter(t.inputs["added_kg"], "20")
    assert e.designs.chamber and [i.added_kg for i in e.designs.chamber.radiators] == [
        0.02,
        0.02,
    ]
    assert t.mode.isEnabled()
    assert "34.52 Hz" in t.result.text()
    t.mode.setCurrentIndex(1)
    enter(t.inputs["radiator_target_hz"], "99")
    assert "negative" in t.message.text() and "Fb" not in t.result.text()
    enter(t.inputs["radiator_target_hz"], "28")
    assert t.mass_line and "each" in t.mass_line.text()
    t.mode.setCurrentIndex(0)
    assert e.designs.chamber
    saved = e.designs.chamber
    assert saved.radiators[0].added_kg == saved.radiators[1].added_kg
    assert saved.radiators[0].added_kg != 0.02
    assert len(t.inputs["added_kg"].text()) <= 10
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
    start(w)
    e.create_cabinet()
    e.tabs.setCurrentIndex(0)
    QApplication.processEvents()
    panes = e.panes
    panes.moveSplitter(392, 1)
    enc = panes.sizes()
    e.tabs.setCurrentIndex(1)
    panes.moveSplitter(426, 2)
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
    assert e.browser.buttons["duplicate"].isVisible()
    assert not e.design_box.isVisible()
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
