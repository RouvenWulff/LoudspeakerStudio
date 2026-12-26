"""Cross-workspace input isolation, shared native curves and persistence."""

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from test_closed_box import T
from test_component_properties import wheel
from test_enclosure_tuning import DIRECT, ROUND
from test_enclosure_ui import window
from test_enclosure_v64 import type_value
from test_live_spatial import BOTH, FRONT, fixture

from loudspeakerstudio.application.enclosure_response import response
from loudspeakerstudio.application.simulation import WorkspaceSimulation
from loudspeakerstudio.models import DriverDefinition, ImpedanceMeasurement
from loudspeakerstudio.models.enclosure import Enclosures, Principle, Role
from loudspeakerstudio.models.specifications import Specifications
from loudspeakerstudio.persistence.library import LIBRARY, Library
from loudspeakerstudio.simulation.closed_box import predict
from loudspeakerstudio.ui.appearance import LIGHT
from loudspeakerstudio.ui.diagram_layout import Position
from loudspeakerstudio.ui.enclosure_layout import DiagramType
from loudspeakerstudio.ui.quick_entry import QuickEntry


@pytest.mark.parametrize("principle", [Principle.CLOSED, Principle.REFLEX])
def test_measurement_firewall(principle: Principle) -> None:
    project = fixture(1, FRONT)
    driver = project.drivers[0]
    designs = (
        Enclosures()
        .add_variant()
        .assign(driver.driver_id, Role.DRIVER)
        .set_volume(DIRECT)
    )
    chamber = designs.chamber
    assert chamber
    chamber = replace(chamber, principle=principle, port=ROUND)
    definition = replace(driver.definition, thiele_small=T)
    initial = None
    for z in (
        None,
        ImpedanceMeasurement([10, 30, 50, 1000], [6, 42, 10, 8], [5, 0, -12, 30]),
        ImpedanceMeasurement([10, 30, 50, 1000], [6, 10, 38, 8], [5, 40, 0, 30]),
        ImpedanceMeasurement([10, 1000], [85, 160], [70, -80]),
        None,
    ):
        changed = project.update_driver(
            replace(driver, definition=replace(definition, impedance_measurement=z))
        )
        predict.cache_clear()
        p = response(changed, chamber, DIRECT.manual_m3, 2.83).prediction
        assert p and p.spectrum
        if initial is None:
            initial = p.spectrum
        for key in (
            "pressure",
            "impedance",
            "current",
            "velocity",
            "delay_s",
            "displacement",
        ):
            np.testing.assert_array_equal(
                getattr(p.spectrum, key), getattr(initial, key)
            )
    before = project.update_driver(replace(driver, definition=definition))
    new = replace(
        definition, thiele_small=replace(T, z1k_ohm=9, z10k_ohm=24, le_h=0.001)
    )
    after = before.update_driver(replace(driver, definition=new))
    assert (
        after.drivers[0].definition.impedance_measurement
        is definition.impedance_measurement
    )
    assert (
        after.drivers[0].definition.acoustic_measurements
        == definition.acoustic_measurements
    )
    a = WorkspaceSimulation().spatial(before, BOTH)
    b = WorkspaceSimulation().spatial(after, BOTH)
    np.testing.assert_array_equal(
        a.electrical[(20, 20000)].input_impedance_ohm,
        b.electrical[(20, 20000)].input_impedance_ohm,
    )
    for k in a.directions:
        np.testing.assert_array_equal(a.directions[k].values, b.directions[k].values)


def test_driver_exchange(tmp_path: Path) -> None:
    a = Library(tmp_path / "a.db")
    b = Library(tmp_path / "b.db")
    t = replace(T, z1k_ohm=8.15, z10k_ohm=21.5)
    a.save(DriverDefinition(model="Dual", thiele_small=t))
    path = tmp_path / "a.lssl"
    a.export(path)
    b.import_file(path, LIBRARY)
    assert b.load(b.entries()[0]).thiele_small == t


def test_voltage_limits_and_persistence(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    s, e = w.session, w.enclosure
    uid = s.add_from_library(
        DriverDefinition(
            thiele_small=replace(T, xmax_m=0.002),
            specifications=Specifications(xmech_m=0.005),
        )
    )
    w.enclosure_button.click()
    assert e.edits.transient
    original = s.project
    voltage = e.signal.field
    assert voltage.text() == "2.83"
    type_value(voltage, "5,66")
    assert e.designs.variant and e.designs.variant.voltage_rms_v == 5.66
    s.undo()
    assert s.project == original and voltage.text() == "2.83"
    s.redo()
    assert voltage.text() == "5.66"
    voltage.setFocus()
    QTest.keyClick(voltage, Qt.Key.Key_Up, Qt.KeyboardModifier.ShiftModifier)
    assert voltage.text() == "5.76"
    w.activateWindow()
    QApplication.processEvents()
    QTest.mouseClick(voltage, Qt.MouseButton.LeftButton)
    wheel(voltage)
    assert voltage.text() == "5.77"
    type_value(voltage, "0")
    assert voltage.text() == "5.77"
    s.edit_enclosure(e.designs.set_volume(DIRECT), "Target")
    s.edit_driver_field(uid, "z1k_ohm", "8,65")
    s.edit_driver_field(uid, "z10k_ohm", "21.32")
    path = tmp_path / "active.lss"
    s.save(path)
    e.browser.buttons["duplicate"].click()
    assert e.designs.variant.voltage_rms_v == 5.77
    type_value(voltage, "18")
    assert e.designs.variants[0].voltage_rms_v == 5.77
    assert e.designs.variants[1].voltage_rms_v == 18
    e.tabs.setCurrentIndex(0)
    assert e.browser.selected
    e.browser.solo(e.browser.rows[e.browser.selected])
    cone = e.graphs.plots[Position.MIDDLE_LEFT]
    assert (
        len(cone.curves) == 3
        and "exceeded" in cone.inspection.overlay.accessibleDescription()
    )
    assert "Xmech" in cone.inspection.overlay.accessibleDescription()
    s.open_project(path)
    assert e.designs.variant.voltage_rms_v == 5.77
    saved = s.project.get_driver(uid).definition.thiele_small
    assert saved and saved.z1k_ohm == 8.65 and saved.z10k_ohm == 21.32
    for role in Role:
        box = QuickEntry(e, role, LIGHT)
        assert ("z1k_ohm" in box.fields) == (role == Role.DRIVER)
        if role == Role.DRIVER:
            assert "free-air" in box.fields["z10k_ohm"].toolTip()
        box.reject()


@pytest.mark.parametrize("width,height", [(820, 600), (1440, 900)])
def test_shared_response(qtbot: QtBot, tmp_path: Path, width: int, height: int) -> None:
    w = window(qtbot, tmp_path)
    w.resize(width, height)
    s, e = w.session, w.enclosure
    uid = s.add_from_library(DriverDefinition(thiele_small=replace(T, xmax_m=0.004)))
    w.enclosure_button.click()
    s.edit_enclosure(e.designs.set_volume(DIRECT), "Target")
    expected = e.graphs.result.prediction
    assert expected and expected.spectrum
    for page in [1, 2, 0]:
        e.tabs.setCurrentIndex(page)
        QApplication.processEvents()
        assert e.graphs.result.prediction is expected
        if page == 2:
            assert not e.graphs.plots[Position.TOP_LEFT].curves
            assert e.graphs.plots[Position.TOP_RIGHT].curves
        else:
            assert all(panel.curves for panel in e.graphs.plots.values())
        assert e.charts.height() <= w.height()
    e.tabs.setCurrentIndex(1)
    panel = e.graphs.plots[Position.TOP_LEFT]
    layer = panel.layers[0][0]
    e.manual_view.buttons[0].click()
    assert e.view.isVisible()
    now = e.graphs.result.prediction
    assert now and now != expected and now.spectrum
    assert panel.layers[0][0] is layer
    s.undo()
    assert e.graphs.result.prediction == expected
    # Change physical assignments in Simulation.
    e.tabs.setCurrentIndex(0)
    e.quantity.setValue(2)
    e.tabs.setCurrentIndex(0)
    assert "connection" in e.graphs.result.message
    e.tabs.setCurrentIndex(0)
    e.connection.setCurrentIndex(0)
    e.tabs.setCurrentIndex(0)
    assert e.graphs.result.prediction
    e.graphs.toggle_maximum(Position.TOP_LEFT)
    e.graphs.select(Position.TOP_LEFT, DiagramType.DELAY)
    assert e.graphs.plots[Position.TOP_LEFT].curves
    for index in (1, 2):
        e.tabs.setCurrentIndex(0)
        e.principle.setCurrentIndex(index)
        assert e.signal.isVisible()
        e.tabs.setCurrentIndex(0)
        assert e.signal.isVisible()
        if index == 2:
            assert "Assign a passive radiator" in e.graphs.result.message
        assert all(bool(p.curves) == (index == 1) for p in e.graphs.plots.values())
    e.tabs.setCurrentIndex(0)
    e.principle.setCurrentIndex(0)
    e.tabs.setCurrentIndex(0)
    s.edit_driver_field(uid, "qts", "0.8")
    assert "Inconsistent" in e.graphs.result.message
    assert all(not p.curves for p in e.graphs.plots.values())
    s.undo()
    s.edit_driver_field(uid, "sd_m2", "")
    assert e.graphs.result.prediction and e.graphs.result.prediction.spectrum
    assert not e.graphs.plots[Position.MIDDLE_LEFT].curves
