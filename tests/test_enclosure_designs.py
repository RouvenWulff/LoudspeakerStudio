"""Native design selection and application of construction proposals."""

from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox
from pytestqt.qtbot import QtBot
from test_enclosure_tuning import DIRECT, ROUND
from test_enclosure_ui import window
from test_enclosure_v64 import type_value

from loudspeakerstudio.models.enclosure import Principle, VolumeMode
from loudspeakerstudio.models.volume import balance


def test_design_list_commands(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    s, e = w.session, w.enclosure
    uid = s.add_driver()
    original = s.project
    w.enclosure_button.click()
    assert (
        e.edits.transient and len(e.browser.rows) == 1 and not e.design_box.isVisible()
    )
    e.principle.setCurrentIndex(1)
    first = e.designs.variant
    assert first
    with patch.object(QInputDialog, "getItem", side_effect=lambda *a: (a[3][0], True)):
        e.browser.buttons["new"].click()
    with patch.object(QInputDialog, "getText", return_value=("Studio", True)):
        e.browser.buttons["rename"].click()
    second = e.designs.variant
    assert second and second.name == "Studio" and second.id != first.id
    e.browser.buttons["duplicate"].click()
    assert len({r.variant for r in e.rows}) == 3 and all(
        r.driver == uid for r in e.rows
    )
    assert len(set(r.short for r in e.rows)) == 3
    assert not any("Variant 1" in r.text for r in e.rows)
    assert s.project.drivers == original.drivers
    e._select_design(0)
    assert e.designs.variant == first and not e.drivers.isVisible()
    for page, index in ((1, 1), (2, 0), (1, 2)):
        e.tabs.setCurrentIndex(page)
        if page == 2:
            assert (
                e.resonances.browser.tree.isVisible() and not e.design_box.isVisible()
            )
            assert first.chamber
            e.resonances.browser.activate(e.resonances.browser.rows[first.chamber.id])
            assert (
                e.resonances.browser.selected == first.chamber.id
                and e.designs.variant == second
            )
            continue
        assert e.design_box.isVisible() and not e.drivers.isVisible()
        assert e.design_box.currentIndex() == e.browser.tree.currentIndex().row()
        e.design_box.setCurrentIndex(index)
        assert e.design_box.toolTip() and e.designs.selected == e.rows[index].variant
        assert e.browser.tree.currentIndex().row() == index
    w.resize(820, 600)
    QApplication.processEvents()
    e.tabs.setCurrentIndex(0)
    QApplication.processEvents()
    designs = e.browser.tree
    assert designs.currentIndex().row() == 2
    item = designs.topLevelItem(2)
    assert item
    assert designs.viewport().rect().intersects(designs.visualItemRect(item))
    type_value(e.properties.fields["fs_hz"], "41,5")
    with patch.object(QMessageBox, "exec", return_value=QMessageBox.StandardButton.Yes):
        e.browser.buttons["delete"].click()
    assert e.designs.variants == (first, second)
    assert s.project.crossover_versions == original.crossover_versions


@pytest.mark.parametrize("index", range(3))
def test_choose_and_undo(qtbot: QtBot, tmp_path: Path, index: int) -> None:
    w = window(qtbot, tmp_path)
    s, e = w.session, w.enclosure
    s.add_driver()
    w.enclosure_button.click()
    e.principle.setCurrentIndex(1)
    c = e.designs.chamber
    assert c
    s.edit_enclosure(
        e.designs.set_tuning(replace(c, port=ROUND)).set_volume(DIRECT), "Target"
    )
    e.tabs.setCurrentIndex(1)
    pv = e.manual_view
    before = s.project
    for width, height in ((820, 600), (1440, 900), (1920, 1080)):
        w.resize(width, height)
        QApplication.processEvents()
        QApplication.processEvents()
        assert pv.rect().contains(pv.views.geometry())
        assert pv.selector.isVisible() == (width == 820)
        if pv.selector.isVisible():
            pv.selector.setCurrentIndex(index)
        for view in range(3):
            pv.views.setCurrentIndex(view)
            QApplication.processEvents()
            assert pv.buttons[index].isVisible() and pv.buttons[index].isEnabled()
            assert pv.rect().contains(pv.buttons[index].geometry())
            assert s.project is before
    preview = pv.art.options[index]
    pv.buttons[index].click()
    fitted = e.designs.chamber
    assert fitted and fitted.volume_mode == VolumeMode.DIMENSIONS
    assert fitted.cabinet == preview.cabinet and e.view.isVisible()
    assert fitted.port == ROUND and e.designs.selected == before.enclosures.selected
    assert balance(fitted, s.project) == preview.result
    for page in (0, 2, 1):
        e.tabs.setCurrentIndex(page)
        assert e.designs.chamber == fitted
    s.undo()
    assert s.project == before and pv.isVisible()
    s.redo()
    e.inputs.volume_mode.setCurrentIndex(1)
    assert e.designs.chamber and e.designs.chamber.volume == DIRECT
    assert e.designs.chamber.cabinet == preview.cabinet


def test_rounded_editors_and_live_preview(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    s, e = w.session, w.enclosure
    s.add_driver()
    w.enclosure_button.click()
    e.quantity.setValue(2)
    e.tabs.setCurrentIndex(1)
    e.closed.mode.setCurrentIndex(0)
    e.inputs.volume_mode.setCurrentIndex(0)
    field = e.inputs.inputs["net_volume"]
    type_value(field, "43,09999999999999")
    c = e.designs.chamber
    assert c and c.cabinet.height
    height = e.inputs.inputs["height"]
    old = s.project
    for _ in range(5):
        for f, value in (
            (field, "43.1"),
            (height, str(round(c.cabinet.height * 1000))),
        ):
            f.setFocus()
            f.selectAll()
            assert f.text() == value
            QTest.keyClick(f, Qt.Key.Key_Tab)
            assert f.text() == value
    assert height.toolTip() != height.text()
    assert s.project is old and not e.inputs.summary.isVisible()
    assert "zero" in e.inputs.info.toolTip()
    e.inputs.volume_mode.setCurrentIndex(1)
    original = s.project
    pv = e.manual_view
    before = pv.art.options
    field.setFocus()
    field.selectAll()
    QTest.keyClicks(field, "25,3")
    assert s.project is original and pv.art.options != before
    QTest.keyClick(field, Qt.Key.Key_Return)
    assert e.designs.chamber and e.designs.chamber.volume
    assert e.designs.chamber.volume.manual_m3 == Decimal(".0253")
    assert not e.inputs.expand.isVisible()
    before = pv.art.options
    e.inputs.volume_mode.setCurrentIndex(0)
    type_value(e.inputs.inputs["thickness"], "21")
    e.inputs.volume_mode.setCurrentIndex(1)
    assert pv.art.options != before
    assert e.designs.chamber.cabinet.height == c.cabinet.height
    assert e.designs.chamber.principle == Principle.CLOSED
