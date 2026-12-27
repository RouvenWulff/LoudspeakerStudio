"""The active design owns alignment and vent settings, never a plot."""

from dataclasses import replace
from math import sqrt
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
from test_enclosure_ui import choose, window
from test_enclosure_v64 import type_value

from loudspeakerstudio.application.box_alignment import required_volume
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import DriverDefinition
from loudspeakerstudio.models.enclosure import (
    Enclosures,
    Role,
    VolumeMode,
)
from loudspeakerstudio.models.volume import balance
from loudspeakerstudio.ui.diagram_layout import Position
from loudspeakerstudio.ui.enclosure_layout import DiagramType
from loudspeakerstudio.ui.enclosure_selection import new_design


def test_references_and_legacy(tmp_path: Path) -> None:
    for q, litres in ((0.5, 800 / 9), (1 / sqrt(3), 600 / 13), (1 / sqrt(2), 400 / 17)):
        for count in (1, 2):
            assert float(required_volume(0.05, 0.4, q, count)) * 1000 == pytest.approx(
                litres * count, rel=1e-14
            )
    for invalid in (0.39, 0.4, 0.400000000000001, float("inf")):
        with pytest.raises(ValueError):
            required_volume(0.05, 0.4, invalid, 1)
    s = ProjectSession()
    uid = s.add_from_library(DriverDefinition(thiele_small=T))
    old = Enclosures().add_variant().assign(uid, Role.DRIVER).set_volume(DIRECT)
    s.edit_enclosure(old, "Existing")
    path = tmp_path / "legacy.lss"
    s.save(path)
    assert s.open_project(path)
    assert s.project.enclosures == old
    assert old.chamber and not old.chamber.targeting
    s.edit_enclosure(new_design(old, uid).set_resistance(0), "New")
    s.edit_driver_field(uid, "vas_m3", "65")
    designs = s.project.enclosures
    assert designs.variants[0] == old.variant
    assert designs.chamber and designs.chamber.volume
    assert float(designs.chamber.volume.manual_m3 or 0) == pytest.approx(0.065 * 8 / 17)


def test_alignment_workflow(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    e, s = w.enclosure, w.session
    w.enclosure_button.click()
    uid = s.add_from_library(DriverDefinition(thiele_small=T))
    choose(w)
    assert e.selection.driver == uid
    c = e.designs.chamber
    assert c and c.targeting and c.volume_mode == VolumeMode.NET
    assert e.closed.mode.currentText() == "Target Qtc"
    assert e.closed.alignment.currentText() == "Butterworth"
    assert "Butterworth (Maximally Flat)" in e.closed.alignment.toolTip()
    assert e.closed.field.isReadOnly() and e.closed.field.text() == "0.707"
    p = e.graphs.result.prediction
    q = 1 / (1 / 4 + 6 / (6.5 * (4 / 9)))
    expected = 0.05 * q**2 / (0.5 - q**2)
    assert p and p.spectrum and p.fc == pytest.approx(30 / sqrt(2) / q)
    assert p.qtc == pytest.approx(1 / sqrt(2))
    field = e.inputs.inputs["net_volume"]
    assert field.text() == f"{expected * 1000:.1f}"
    before = s.project
    type_value(field, f"{expected * 1000:.1f}")
    assert s.project is before
    w.activateWindow()
    QApplication.processEvents()
    QTest.mouseClick(field, Qt.MouseButton.LeftButton)
    wheel(field)
    assert field.text() == f"{expected * 1000 + 0.1:.1f}"
    edited = e.designs.chamber
    assert edited and not edited.targeting and e.closed.mode.currentIndex() == 0
    assert e.graphs.result.prediction and e.graphs.result.prediction.qtc != p.qtc
    s.undo()
    assert s.project == before and len(e.designs.variants) == 1
    s.redo()
    assert e.designs.chamber == edited
    e.closed.alignment.activated.emit(2)
    assert field.text() == f"{expected * 1000:.1f}"
    assert e.inputs.definition.isHidden()
    e.create_cabinet()
    e.inputs.volume_mode.setCurrentIndex(0)
    assert e.inputs.expand.isChecked() and e.inputs.sizes.isVisible()
    e.inputs.expand.click()
    for page in [1, 2, 0]:
        e.tabs.setCurrentIndex(page)
        assert not e.inputs.sizes.isVisible()
    e.quantity.setValue(2)
    e.connection.setCurrentIndex(0)
    assert e.designs.chamber
    wiring = e.designs.chamber.wiring(None)
    assert wiring.parallel and wiring.series
    q2 = 1 / (1 / 4 + 6 / ((6 + 0.5 * wiring.parallel / wiring.series) * (4 / 9)))
    assert (
        field.text() == f"{100 * q2**2 / (0.5 - q2**2):.1f}"
        and not e.inputs.expand.isChecked()
    )
    e.quantity.setValue(1)
    e.tabs.setCurrentIndex(1)
    e._dimension("width", False)
    assert e.inputs.expand.isChecked()
    type_value(e.inputs.inputs["width"], "270")
    resized = e.designs.chamber
    assert resized and resized.targeting and resized.cabinet.width == 0.27
    assert float(balance(resized, s.project).net or 0) == pytest.approx(expected)
    assert e.view.drawing.geometry_data == resized.cabinet.geometry()
    e.inputs.axis.setCurrentIndex(2)
    type_value(e.inputs.inputs["thickness"], "21")
    calculated = e.designs.chamber
    assert calculated and calculated.targeting and calculated.sealed.axis == "depth"
    assert float(balance(calculated, s.project).net or 0) == pytest.approx(expected)
    e._dimension("depth", True)
    type_value(e.inputs.inputs["depth"], "400")
    assert e.designs.chamber and not e.designs.chamber.targeting
    s.undo()
    assert e.designs.chamber == calculated
    e.closed.mode.setCurrentIndex(0)
    assert e.designs.chamber.cabinet == calculated.cabinet
    e.closed.mode.setCurrentIndex(1)
    e.inputs.volume_mode.setCurrentIndex(1)
    assert not e.inputs.sizes.isVisible()
    e.tabs.setCurrentIndex(0)
    e.closed.alignment.setCurrentIndex(3)
    assert not e.closed.field.isReadOnly()
    type_value(e.closed.field, "0,82")
    QTest.keyClick(e.closed.field, Qt.Key.Key_Up)
    assert e.closed.field.text() == "0.821"
    result = e.designs.chamber
    assert result and result.targeting and result.sealed.custom == 0.821
    path = tmp_path / "target.lss"
    s.save(path)
    e.browser.buttons["duplicate"].click()
    duplicate = e.designs.chamber
    assert duplicate and duplicate.sealed == result.sealed
    assert duplicate.volume == result.volume
    e.principle.setCurrentIndex(1)
    e.principle.setCurrentIndex(2)
    e.principle.setCurrentIndex(0)
    restored = e.designs.chamber
    assert restored and restored.port.auto_size and restored.port.diameter_m
    assert restored == replace(
        duplicate, port=restored.port, reflex_mode=restored.reflex_mode
    )
    assert s.open_project(path)
    w.enclosure_button.click()
    assert e.designs.chamber == result and not s.modified
    e.create_cabinet()
    captured = e.designs.chamber
    assert e.manual_view.isVisible() and e.manual_view.buttons[0].isEnabled()
    e.manual_view.buttons[0].click()
    assert e.designs.chamber.volume_mode == VolumeMode.DIMENSIONS
    assert not e.designs.chamber.targeting
    s.undo()
    assert e.designs.chamber == captured and captured.volume == result.volume


@pytest.mark.parametrize("library", [True, False])
def test_pending(qtbot: QtBot, tmp_path: Path, library: bool) -> None:
    w = window(qtbot, tmp_path)
    e, s = w.enclosure, w.session
    w.enclosure_button.click()
    d = DriverDefinition(thiele_small=replace(T, vas_m3=None))
    if library:
        s.add_from_library(d)
    else:
        new = s.add_driver()
        s.edit_driver_field(new, "fs_hz", "30")
        s.edit_driver_field(new, "qes", str(4 / 9))
        s.edit_driver_field(new, "qms", "4")
        s.edit_driver_field(new, "sd_m2", "220")
        s.edit_driver_field(new, "re_ohm", "6")
        s.edit_driver_field(new, "le_h", "0")
    choose(w)
    assert e.designs.chamber and e.designs.chamber.targeting
    assert not e.graphs.result.prediction and "Vas" in e.graphs.result.message
    uid = e.designs.chamber.drivers[0].driver_id
    s.edit_driver_field(uid, "vas_m3", "50")
    assert e.graphs.result.prediction
    s.edit_driver_field(uid, "qes", "1")
    assert "exceed" in e.closed.message.text()
    assert not e.graphs.result.prediction and not e.inputs.inputs["net_volume"].text()
    assert (
        not e.closed.alignment.model().index(2, 0).flags() & Qt.ItemFlag.ItemIsEnabled
    )
    e.closed.alignment.setCurrentIndex(3)
    type_value(e.closed.field, "1.0")
    assert e.graphs.result.prediction
    type_value(e.closed.field, "0")
    assert e.closed.field.text() == "1.000"
    type_value(e.inputs.inputs["net_volume"], "17")
    assert not e.designs.chamber.targeting
    s.edit_driver_field(uid, "qes", ".45")
    assert e.inputs.inputs["net_volume"].text() == "17.0"


def test_reflex_views_and_loss_history(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    e, s = w.enclosure, w.session
    s.add_from_library(DriverDefinition(thiele_small=T))
    w.enclosure_button.click()
    choose(w)
    e.principle.setCurrentIndex(1)
    assert e.designs.chamber and e.designs.chamber.automatic
    assert e.graphs.result.prediction
    d = e.designs.set_volume(DIRECT)
    assert d.chamber
    s.edit_enclosure(d.set_tuning(replace(d.chamber, port=ROUND)), "Duct")
    data = e.graphs.result.prediction
    assert data and data.spectrum and data.spectrum.reflex
    e.create_cabinet()
    for page in (1, 2, 0):
        e.tabs.setCurrentIndex(page)
        assert e.graphs.result.prediction == data
        panel = e.graphs.plots[Position.TOP_RIGHT if page == 2 else Position.TOP_LEFT]
        assert [c.name for c in panel.curves] == ["Driver", "Port", "Total"]
        assert panel.picker and panel.plot_legend
        QApplication.processEvents()
        assert [x.key.text for x in panel.plot_legend.cells] == [
            "Driver",
            "Port",
            "Total",
        ]
        picker = panel.picker
        menu = picker.button.menu()
        menu.aboutToShow.emit()
        next(a for a in menu.actions() if a.text() == "Driver").trigger()
        assert [c.name for c in panel.curves] == ["Port", "Total"]
        np.testing.assert_array_equal(panel.curves[-1].magnitude, data.spectrum.spl)
        assert e.graphs.result.prediction == data
    from loudspeakerstudio.ui.arrangements import Arrangement

    assert e.graphs.arrangement == Arrangement.ONE_TWO
    e.graphs.arrange(Arrangement.FOUR)
    right = Position.MIDDLE_RIGHT
    assert e.graphs.kinds[right] == DiagramType.PORT
    assert not e.tuning.advanced.isChecked()
    e.tuning.advanced.click()
    for key, value in (
        ("ql", "11"),
        ("qa", "40"),
        ("qp", "55"),
        ("velocity_limit", "0.1"),
    ):
        type_value(e.tuning.inputs[key], value)
    assert (
        "exceeded" in e.graphs.plots[right].inspection.overlay.accessibleDescription()
    )
    c = e.designs.chamber
    assert c and c.port == replace(ROUND, ql=11, qa=40, qp=55, velocity_limit=0.1)
    path = tmp_path / "loss.lss"
    s.save(path)
    e.graphs.select(right, DiagramType.DELAY)
    assert e.graphs.plots[right].curves
    e.principle.setCurrentIndex(0)
    assert e.graphs.kinds[right] == DiagramType.DELAY
    e.principle.setCurrentIndex(1)
    assert e.graphs.kinds[right] == DiagramType.DELAY
    assert [c.name for c in e.graphs.plots[Position.TOP_LEFT].curves] == [
        "Port",
        "Total",
    ]
    s.open_project(path)
    assert e.designs.chamber == c
    for key in ("ql", "qa", "qp"):
        f = e.tuning.inputs[key]
        f.setFocus()
        f.selectAll()
        QTest.keyClick(f, Qt.Key.Key_Backspace)
        QTest.keyClick(f, Qt.Key.Key_Return)
    assert e.designs.chamber.port.ql is None
    s.undo()
    assert e.designs.chamber.port.qp == 55
    s.redo()
    path = tmp_path / "ideal.lss"
    s.save(path)
    assert s.open_project(path)
    assert e.designs.chamber.port == replace(ROUND, ql=None, velocity_limit=0.1)
