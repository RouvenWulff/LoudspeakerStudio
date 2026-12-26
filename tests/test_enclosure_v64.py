"""Exercise driver identity and draft lifetime through the native workspaces."""

from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit, QMessageBox
from pytestqt.qtbot import QtBot
from test_enclosure_tuning import ROUND
from test_enclosure_ui import choose, window
from test_wiring import routed_network

from loudspeakerstudio.application.component_fields import proposal
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import DriverDefinition, ThieleSmallParameters
from loudspeakerstudio.models.enclosure import Principle, Role
from loudspeakerstudio.persistence.library import Library
from loudspeakerstudio.ui.main_window import MainWindow


def type_value(field: QLineEdit, text: str) -> None:
    field.setFocus()
    field.selectAll()
    QTest.keyClicks(field, text)
    QTest.keyClick(field, Qt.Key.Key_Tab)
    QApplication.processEvents()


@pytest.mark.parametrize("page", range(3))
def test_preview_is_not_a_project_edit(qtbot: QtBot, tmp_path: Path, page: int) -> None:
    w = window(qtbot, tmp_path)
    s, e = w.session, w.enclosure
    other = s.add_driver()
    uid = s.add_driver()
    w.enclosure_button.click()
    path = tmp_path / "draft.lss"
    s.save(path)
    original, revision = s.project, s.history.revision
    from loudspeakerstudio.ui.simulation_picker import SimulationPicker

    picker = SimulationPicker(e, s, e.theme, w.library_path)
    picker.tabs.setCurrentIndex(page)
    picker.reject()
    picker.deleteLater()
    for index in (1, 2, 0, page):
        e.tabs.setCurrentIndex(index)
        assert e.designs.chamber is None
        assert not e.browser.buttons["duplicate"].isEnabled()
        assert not e.browser.buttons["delete"].isEnabled()
    assert s.project is original and not s.modified and s.history.revision == revision
    s.save()
    restored = ProjectSession()
    assert restored.open_project(path) and restored.project == original
    e.tabs.setCurrentIndex(0)
    choose(w, 0, 1)
    edited = s.project
    c = e.designs.chamber
    assert (
        c and c.drivers[0].driver_id == uid != other and c.principle == Principle.CLOSED
    )
    s.undo()
    assert s.project == original and not s.modified and e.designs.chamber is None
    s.redo()
    assert s.project == edited and e.selection.driver == uid


def test_three_designs_one_driver(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    s, e = w.session, w.enclosure
    uid = s.add_driver()
    w.enclosure_button.click()
    for i, litres in enumerate(("20", "35", "30")):
        choose(w)
        if i:
            e.principle.setCurrentIndex(i)
        e.inputs.volume_mode.setCurrentIndex(1)
        type_value(e.inputs.inputs["net_volume"], litres)
        c = e.designs.chamber
        assert c and c.volume and c.volume.manual_m3 == Decimal(litres) / 1000
        if i == 1:
            s.edit_enclosure(e.designs.set_tuning(replace(c, port=ROUND)), "Port")
    assert len(s.project.drivers) == 1 and len(e.selection.variants) == 3
    pr = s.add_from_library(
        DriverDefinition(
            classification="Passive Radiator",
            thiele_small=ThieleSmallParameters(
                mms_kg=0.04, cms_m_per_n=0.001, sd_m2=0.015
            ),
        )
    )
    assert e.assign_existing(pr, Role.RADIATOR)
    e.radiator_quantity.setValue(2)
    assert e.designs.chamber
    type_value(e.tuning.inputs["added_kg"], "20")
    variants = e.designs.variants
    assert all(v.driver_ids == {uid} for v in variants)
    assert len(s.project.electrical_drivers) == 1 and len(e.browser.rows) == 3
    assert all(row.driver == uid for row in e.rows)
    assert variants[1].chamber and variants[1].chamber.port == ROUND
    passive = variants[2].chamber
    assert passive and [i.added_kg for i in passive.instances[1:]] == [0.02, 0.02]
    s.edit_driver_field(uid, "fs_hz", "31,25")
    for index in (1, 0, 2, 0):
        e.design_box.setCurrentIndex(index)
        assert e.selection.driver == uid and e.designs.variant == variants[index]
        driver = s.project.get_driver(next(iter(variants[index].driver_ids)))
        ts = driver.definition.thiele_small
        assert ts and ts.fs_hz == 31.25
    type_value(e.inputs.inputs["net_volume"], "22")
    assert e.designs.variants[1:] == variants[1:]
    assert e.designs.variants[0] != variants[0]
    e.design_box.setCurrentIndex(2)
    e.browser.buttons["duplicate"].click()
    copy = e.designs.chamber
    assert copy and copy.id != passive.id
    assert replace(copy, id=passive.id, instances=passive.instances) == passive
    assert len(copy.instances) == len(passive.instances)
    for old, new in zip(passive.instances, copy.instances, strict=True):
        assert old.id != new.id and replace(new, id=old.id) == old
    assert len(s.project.electrical_drivers) == 1
    path = tmp_path / "designs.lss"
    s.save(path)
    saved = s.project
    s.new_project()
    assert s.open_project(path)
    assert s.project == saved and e.selection.driver == uid
    assert e.designs.chamber == copy and e.design_box.count() == 4


def test_crossover_order_and_context_actions(qtbot: QtBot, tmp_path: Path) -> None:
    s, _ = routed_network(2)
    w = MainWindow(
        s,
        settings=QSettings(str(tmp_path / "local.ini"), QSettings.Format.IniFormat),
        library_path=tmp_path / "local.db",
    )
    qtbot.addWidget(w, before_close_func=lambda _: s.new_project())
    w.show()
    QApplication.processEvents()
    w.enclosure_button.click()
    e = w.enclosure
    uid = s.project.electrical_drivers[0].driver_id
    s.add_from_library(DriverDefinition(classification="Passive Radiator"))
    free = s.add_driver()
    s.add_driver()
    before = s.project
    choose(w)
    e.quantity.setValue(6)
    e._command("new")
    for key in ("duplicate", "delete"):
        assert e.browser.buttons[key].toolTip() == key.title()
    e.browser.buttons["duplicate"].click()
    assert len(e.selection.variants) == 3
    assert s.project.drivers == before.drivers
    assert proposal(s.project) == before.get_driver(free)
    with patch.object(QMessageBox, "exec", return_value=QMessageBox.StandardButton.Yes):
        for count in (2, 1, 0):
            e.browser.buttons["delete"].click()
            assert len(e.selection.variants) == count
            assert s.project.crossover_versions == before.crossover_versions
            assert s.project.drivers == before.drivers
            assert proposal(s.project) == before.get_driver(free)
    assert not e.browser.rows and e.selection.driver == uid
    w.drivers_button.click()
    w.driver_tabs.setCurrentIndex(0)
    QApplication.processEvents()
    w.drivers.refresh(uid)
    w.drivers.buttons["duplicate"].click()
    fresh = w.drivers.editor.driver_id
    assert (
        fresh
        and fresh != uid
        and s.project.get_driver(fresh) in s.project.electrical_drivers
    )
    type_value(w.drivers.editor.fields["model"], "Independent")
    assert s.project.get_driver(uid) == before.get_driver(uid)
    assert s.project.get_driver(fresh).definition.model == "Independent"
    assert s.project.crossover_versions == before.crossover_versions


def test_explicit_reuse_and_ambiguous_sources(qtbot: QtBot, tmp_path: Path) -> None:
    db = Library(tmp_path / "test.db")
    definition = DriverDefinition(model="Shared", classification="Woofer")
    db.save(definition)
    w = window(qtbot, tmp_path)
    s, e = w.session, w.enclosure
    first = s.add_from_library(definition)
    second = s.duplicate_driver(first)
    w.enclosure_button.click()
    choose(w, 0, 0)
    assert e.selection.driver == first and len(s.project.drivers) == 2
    path = tmp_path / "ambiguous.lss"
    s.save(path)
    s.new_project()
    assert s.open_project(path)
    w.enclosure_button.click()
    choose(w, 0, 1)
    assert e.selection.driver == second and len(s.project.drivers) == 2
    assert e.designs.variants[0].driver_ids == {first}
    assert e.designs.variants[1].driver_ids == {second}
    assert db.load(db.entries()[0]) == definition


def test_independent_splits_and_active_edits(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    s, e = w.session, w.enclosure
    ids = [s.add_driver() for _ in range(8)]
    w.enclosure_button.click()
    for _ in range(20):
        e._command("new")
    w.resize(1440, 600)
    e.card.expand.click()
    QApplication.processEvents()
    split = e.panes
    initial = split.sizes()
    assert initial[0] == pytest.approx(sum(initial) * 0.20, abs=2)
    split.moveSplitter(360, 1)
    moved = split.sizes()
    assert moved != initial
    top = e.browser.tree.verticalScrollBar()
    centre = e.viewport_scroll.verticalScrollBar()
    assert top.maximum() > 0 and centre.maximum() > 0
    top.setValue(top.maximum())
    position = top.value()
    centre.setValue(centre.maximum())
    assert position == top.value()
    s.edit_driver_field(ids[0], "model", "Edited")
    for page in (1, 2, 0, 1, 0):
        e.tabs.setCurrentIndex(page)
        QApplication.processEvents()
        assert e.selection.driver == ids[0]
        if page == 1:
            assert e.empty.isVisible() and not e.components.isVisible()
        elif page == 2:
            assert (
                e.resonances.browser.isVisible() and not e.cabinet_section.isVisible()
            )
        else:
            assert e.cabinet_section.y() > e.batch.y()
    assert s.project.get_driver(ids[0]).definition.model == "Edited"
    assert len(s.project.enclosures.variants) == 20 and split.sizes() == moved
    w.files.settings.sync()
    other = window(qtbot, tmp_path)
    other.enclosure_button.click()
    QApplication.processEvents()
    restored = other.enclosure.panes
    assert restored.sizes() == moved
    handle = restored.handle(1)
    assert handle
    other._reset_layout()
    assert restored.sizes() == initial


def test_first_net_edit_and_shared_advanced_fields(
    qtbot: QtBot, tmp_path: Path
) -> None:
    w = window(qtbot, tmp_path)
    s, e = w.session, w.enclosure
    uid = s.add_driver()
    w.enclosure_button.click()
    choose(w)
    from PySide6.QtWidgets import QLineEdit

    assert not e.card.findChildren(QLineEdit)
    for key, text in (("mms_kg", "16,25"), ("depth_m", "80")):
        s.edit_driver_field(uid, key, text)
    definition = s.project.get_driver(uid).definition
    assert definition.specifications.depth_m == 0.08
    assert definition.thiele_small and definition.thiele_small.mms_kg == 0.01625
    assert len(e.designs.variants) == 1
    before = s.project
    net = e.inputs.inputs["net_volume"]
    net.setFocus()
    QTest.keyClick(net, Qt.Key.Key_Up)
    after = s.project
    assert len(after.enclosures.variants) == 1
    c = after.enclosures.chamber
    assert c and c.volume and c.volume.manual_m3 == Decimal(".0001")
    assert not c.targeting and c.cabinet.height is None
    s.undo()
    assert s.project == before and len(e.designs.variants) == 1
    s.redo()
    assert s.project == after
