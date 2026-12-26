"""Interaction contracts for one-time choices and the unfiltered base alignment."""

from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from test_closed_box import T
from test_component_properties import wheel
from test_enclosure_ui import window
from test_enclosure_v64 import type_value

from loudspeakerstudio.models import DriverDefinition
from loudspeakerstudio.models.enclosure import Capacitor, Principle, Role, VolumeMode
from loudspeakerstudio.models.ports import TuningMode
from loudspeakerstudio.models.volume import resolve_port
from loudspeakerstudio.simulation.alignments import FitModel
from loudspeakerstudio.ui.arrangements import Arrangement
from loudspeakerstudio.ui.diagram_layout import Position
from loudspeakerstudio.ui.enclosure_layout import DiagramType

B = replace(T, fs_hz=55, vas_m3=0.01)


@pytest.mark.parametrize("choose", [True, False])
def test_pending_choice(qtbot: QtBot, tmp_path: Path, choose: bool) -> None:
    w = window(qtbot, tmp_path)
    w.enclosure_button.click()
    e = w.enclosure
    e.create_button.click()
    assert e.create_copy(
        DriverDefinition(thiele_small=replace(B, vas_m3=None)),
        Role.DRIVER,
        "Add",
        from_library=True,
    )
    c = e.designs.chamber
    assert c and c.initial
    if choose:
        e.principle.activated.emit(0)
    uid = c.drivers[0].driver_id
    w.session.edit_driver_field(uid, "vas_m3", "10")
    active = e.designs.chamber
    assert active and not active.initial and active.automatic != choose
    assert e.marker.advice.choices == (Principle.REFLEX,)
    assert e.principle.itemText(1) == "Bass Reflex"
    assert (
        e.principle.itemData(1, Qt.ItemDataRole.AccessibleDescriptionRole)
        == "Recommended"
    )
    assert "EBP" in e.principle.itemData(1, Qt.ItemDataRole.ToolTipRole)
    assert e.principle.itemData(2, Qt.ItemDataRole.AccessibleDescriptionRole) == ""
    w.session.edit_driver_field(uid, "fs_hz", "20")
    assert e.marker.advice.first == Principle.CLOSED
    assert e.designs.chamber and e.designs.chamber.principle == active.principle
    w.session.undo()
    assert e.designs.chamber == active
    w.session.redo()
    assert e.principle.currentIndex() == (0 if choose else 1)


def test_unfiltered_fit(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    s, e = w.session, w.enclosure
    uid = s.add_from_library(DriverDefinition(thiele_small=B))
    w.enclosure_button.click()
    e.select_driver(uid)
    c = e.designs.chamber
    assert c and c.automatic and c.volume_mode == VolumeMode.NET
    assert (
        c.port.mode == TuningMode.TARGET
        and c.port.auto_size
        and c.port.whole_mm
        and c.port.diameter_m == 0.03
        and c.port.wall_m == 0.002
    )
    first = resolve_port(c, s.project)
    assert first.physical_m and first.fb_hz
    t = e.tuning
    assert t.alignment.currentText() == "Maximally Flat"
    assert e.graphs.result.prediction
    field = t.inputs["target_hz"]
    type_value(field, field.text())
    assert e.edits.transient
    type_value(t.inputs["diameter_m"], "65")
    changed = e.designs.chamber
    assert changed and changed.automatic and changed.volume == c.volume
    assert resolve_port(changed, s.project).physical_m != first.physical_m
    type_value(t.inputs["count"], "2")
    many = e.designs.chamber
    assert many and many.automatic and many.port.target_hz == c.port.target_hz
    type_value(t.inputs["length_m"], "140")
    fixed = e.designs.chamber
    assert fixed and fixed.port.length_m == 0.14 and not fixed.automatic
    assert not t.mode.isVisible() and fixed.port.mode == TuningMode.FIXED
    s.undo()
    assert e.designs.chamber == many
    s.redo()
    assert e.designs.chamber == fixed
    t.alignment.setCurrentIndex(0)
    type_value(t.inputs["target_hz"], "41")
    assert e.designs.chamber and not e.designs.chamber.automatic
    t.alignment.setCurrentIndex(0)
    type_value(e.inputs.inputs["net_volume"], "18")
    assert t.alignment.currentText() == "Manual"
    s.undo()
    assert t.alignment.currentText() == "Maximally Flat"
    type_value(t.inputs["diameter_m"], "1")
    assert e.graphs.result.prediction is None
    assert "non-positive" in e.graphs.result.message
    assert t.inputs["target_hz"].text() and not t.inputs["length_m"].text()
    assert e.inputs.inputs["net_volume"].text()


@pytest.mark.parametrize("index", [0, 1])
def test_series(qtbot: QtBot, tmp_path: Path, index: int) -> None:
    w = window(qtbot, tmp_path)
    e, s = w.enclosure, w.session
    s.add_from_library(DriverDefinition(thiele_small=T))
    w.enclosure_button.click()
    e.principle.setCurrentIndex(index)
    base = e.designs.chamber
    old = e.graphs.result.prediction
    assert base and old and old.spectrum
    sig = e.signal
    assert not sig.panel.isVisible() and not sig.enabled.isChecked()
    with patch.object(FitModel, "search", side_effect=AssertionError):
        sig.enabled.click()
        assert sig.panel.isVisible() and sig.capacitor == Capacitor(True, 390e-6)
        assert e.graphs.result.prediction and e.graphs.result.prediction.spectrum
        type_value(sig.capacitance, "331.5")
        type_value(sig.esr, "0,17")
        assert sig.capacitor == Capacitor(True, 0.0003315, 0.17)
        w.activateWindow()
        QApplication.processEvents()
        QTest.mouseClick(sig.capacitance, Qt.MouseButton.LeftButton)
        wheel(sig.capacitance)
        assert sig.capacitance.text() == "341.5"
        QTest.keyClick(
            sig.capacitance, Qt.Key.Key_Down, Qt.KeyboardModifier.ShiftModifier
        )
        assert sig.capacitance.text() == "241.5"
        for page in [1, 2, 0]:
            e.tabs.setCurrentIndex(page)
            assert e.designs.chamber == base and e.graphs.result.prediction != old
        sig.enabled.click()
        assert e.graphs.result.prediction is old
        s.undo()
        assert sig.capacitor == Capacitor(True, 0.0002415, 0.17)
        s.redo()
        assert not sig.capacitor.enabled
        sig.enabled.click()
        assert sig.capacitance.text() == "241.5"
    path = tmp_path / "series.lss"
    s.save(path)
    e.browser.buttons["duplicate"].click()
    sig.enabled.click()
    assert (
        e.designs.variants[0].capacitor.enabled
        and not e.designs.variants[1].capacitor.enabled
    )
    assert s.open_project(path)
    assert e.designs.chamber == base and sig.capacitor == Capacitor(
        True, 0.0002415, 0.17
    )
    assert not s.modified


def test_unified_default(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    w.session.add_from_library(DriverDefinition(thiele_small=T))
    w.enclosure_button.click()
    e = w.enclosure
    e.tabs.setCurrentIndex(0)
    g = e.graphs
    for i in [0, 1, 2, 0]:
        e.tabs.setCurrentIndex(0)
        e.principle.setCurrentIndex(i)
        e.tabs.setCurrentIndex(0)
        assert e.designs.chamber and e.designs.chamber.principle == tuple(Principle)[i]
        assert g.arrangement == Arrangement.ONE_TWO
        assert list(g.arrangement.cells(None).values()) == [
            (0, 0, 2),
            (1, 0, 1),
            (1, 1, 1),
        ]
        assert [g.kinds[pos] for pos in g.arrangement.cells(None)] == [
            DiagramType.RESPONSE,
            DiagramType.IMPEDANCE,
            DiagramType.CONE,
        ]
        assert e.inputs.definition.isVisible()
        e.tabs.setCurrentIndex(0)
        e.inputs.volume_mode.setCurrentIndex(0)
        assert e.inputs.expand.isChecked() and e.inputs.sizes.isVisible()
        e.inputs.expand.click()
        e.tabs.setCurrentIndex(0)
        e.tabs.setCurrentIndex(0)
        assert not e.inputs.expand.isChecked()
        e.tabs.setCurrentIndex(0)
        e.inputs.volume_mode.setCurrentIndex(1)
        e.tabs.setCurrentIndex(0)
        assert not e.inputs.sizes.isVisible()
    g.arrange(Arrangement.FOUR)
    g.select(Position.TOP_LEFT, DiagramType.DELAY)
    g.store.sync()
    w2 = window(qtbot, tmp_path)
    w2.session.add_from_library(DriverDefinition(thiele_small=T))
    w2.enclosure_button.click()
    w2.enclosure.tabs.setCurrentIndex(0)
    other = w2.enclosure.graphs
    assert (
        other.arrangement.name == Arrangement.FOUR.name
        and other.kinds[Position.TOP_LEFT] == DiagramType.DELAY
    )
    other.toggle_maximum(Position.TOP_LEFT)
    w2.reset_diagrams.trigger()
    assert not other.maximum and other.arrangement == Arrangement.ONE_TWO
    assert other.kinds[Position.TOP_LEFT] == DiagramType.RESPONSE
    assert all(p.curves for p in other.plots.values())
    assert all(p.arrangement == Arrangement.TWO for p in w2.enclosure.pages[1:])
