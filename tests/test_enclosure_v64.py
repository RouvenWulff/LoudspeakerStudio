"""Exercise driver identity and draft lifetime through the native workspaces."""

from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit, QMenu, QMessageBox
from pytestqt.qtbot import QtBot
from test_enclosure_tuning import ROUND
from test_enclosure_ui import window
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
    e.select_driver(other)
    e.principle.setCurrentIndex(1)
    path = tmp_path / "draft.lss"
    s.save(path)
    original, revision = s.project, s.history.revision
    e.select_driver(uid)
    draft = e.designs.chamber
    assert draft and draft.principle == Principle.CLOSED
    assert draft.drivers[0].driver_id == uid
    for index in (1, 2, 0, page):
        e.tabs.setCurrentIndex(index)
        assert e.designs.chamber == draft and e.edits.transient
        assert e.principle.isEnabled() and not e.create_button.isVisible()
        assert not e.browser.buttons["duplicate"].isEnabled()
        assert not e.browser.buttons["delete"].isEnabled()
    assert s.project is original and not s.modified and s.history.revision == revision
    s.save()
    restored = ProjectSession()
    assert restored.open_project(path)
    assert restored.project.enclosures == original.enclosures
    if page == 0:
        type_value(e.properties.fields["fs_hz"], "33,75")
        assert s.project.enclosures == original.enclosures and e.edits.transient
        s.undo()
        assert not s.modified
        e.quantity.setValue(3)
    elif page == 1:
        type_value(e.inputs.inputs["height"], "900")
    else:
        e.principle.setCurrentIndex(2)
    edited = s.project
    c = edited.enclosures.chamber
    assert c and c.id == draft.id and not e.edits.transient
    assert edited.enclosures.variants[:-1] == original.enclosures.variants
    assert (
        len(c.drivers) == 3,
        c.cabinet.height == 0.9,
        c.principle == Principle.PASSIVE,
    )[page]
    s.undo()
    assert s.project == original and not s.modified and e.edits.transient
    assert e.selection.driver == uid
    s.redo()
    assert s.project == edited and e.selection.driver == uid


def test_three_designs_one_driver(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    s, e = w.session, w.enclosure
    uid = s.add_driver()
    w.enclosure_button.click()
    for i, litres in enumerate(("20", "35", "30")):
        if i:
            e._command("new")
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
    type_value(e.properties.fields["fs_hz"], "31,25")
    for index in (1, 0, 2, 0):
        e.design_box.setCurrentIndex(index)
        assert e.properties.driver_id == uid and e.designs.variant == variants[index]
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
    assert s.project == saved and e.properties.driver_id == uid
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
    e.select_driver(uid)
    e.quantity.setValue(6)
    e._command("new")
    for key in ("duplicate", "delete"):
        assert "enclosure design" in e.browser.buttons[key].toolTip()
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
    assert e.edits.transient and e.selection.driver == uid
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
    e.select_driver(second)
    e.browser.from_library.click()
    assert w.library

    def choose_copy(index: int) -> None:
        assert w.library
        w.library.add.click()
        menu = QApplication.activePopupWidget()
        assert isinstance(menu, QMenu)
        choices = [a for a in menu.actions() if not a.isSeparator()]
        assert [a.data() for a in choices] == [first, second]
        assert QApplication.activeModalWidget() is None
        choices[index].trigger()
        menu.close()
        QApplication.processEvents()

    choose_copy(0)
    assert e.selection.driver == first and len(s.project.drivers) == 2
    path = tmp_path / "ambiguous.lss"
    s.save(path)
    s.new_project()
    assert s.open_project(path)
    e.browser.from_library.click()
    choose_copy(1)
    assert (
        e.selection.driver == second and len(s.project.drivers) == 2 and not s.modified
    )
    assert db.load(db.entries()[0]) == definition


def test_independent_splits_and_active_edits(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    s, e = w.session, w.enclosure
    ids = [s.add_driver() for _ in range(8)]
    w.enclosure_button.click()
    e.select_driver(ids[0])
    QApplication.processEvents()
    split = e.driver_column
    initial = split.sizes()
    assert initial[0] == pytest.approx(sum(initial) * 0.42, abs=1)
    split.moveSplitter(219, 1)
    moved = split.sizes()
    assert moved != initial
    top = e.browser.tree.verticalScrollBar()
    bottom = e.properties.verticalScrollBar()
    centre = e.viewport_scroll.verticalScrollBar()
    assert top.maximum() > 0 and bottom.maximum() > 0
    top.setValue(top.maximum())
    position = top.value(), centre.value()
    bottom.setValue(bottom.maximum())
    assert position == (top.value(), centre.value())
    name = e.properties.fields["model"]
    name.setFocus()
    name.selectAll()
    QTest.keyClicks(name, "Edited")
    for page in (1, 2, 0, 1, 0):
        e.tabs.setCurrentIndex(page)
        QApplication.processEvents()
        assert e.selection.driver == ids[0] and e.edits.transient
        if page == 1:
            assert e.components.isVisible() and e.batch.isHidden()
            assert e.cabinet_section.y() < e.components.y()
        else:
            assert e.components.isHidden()
            if page == 2:
                assert (
                    e.resonances.browser.isVisible()
                    and not e.cabinet_section.isVisible()
                )
            else:
                assert e.cabinet_section.y() < e.batch.y()
    assert s.project.get_driver(ids[0]).definition.model == "Edited"
    assert not s.project.enclosures.variants and split.sizes() == moved
    w.files.settings.sync()
    other = window(qtbot, tmp_path)
    other.enclosure_button.click()
    QApplication.processEvents()
    restored = other.enclosure.driver_column
    assert restored.sizes() == moved
    handle = restored.handle(1)
    assert handle
    QTest.mouseDClick(handle, Qt.MouseButton.LeftButton)
    assert restored.sizes() == initial


def test_first_net_edit_and_shared_advanced_fields(
    qtbot: QtBot, tmp_path: Path
) -> None:
    w = window(qtbot, tmp_path)
    s, e = w.session, w.enclosure
    uid = s.add_driver()
    w.enclosure_button.click()
    fields = e.properties.fields
    assert "notes" not in fields and "level_adjustment_db" not in fields
    assert "target_distance_m" not in fields
    for key, text in (("mms_kg", "16,25"), ("depth_m", "80")):
        field = fields[key]
        assert field.isVisible()
        e.properties.ensureWidgetVisible(field)
        type_value(field, text)
    definition = s.project.get_driver(uid).definition
    assert definition.specifications.depth_m == 0.08
    assert definition.thiele_small and definition.thiele_small.mms_kg == 0.01625
    assert e.edits.transient
    before = s.project
    net = e.inputs.inputs["net_volume"]
    net.setFocus()
    QTest.keyClick(net, Qt.Key.Key_Up)
    after = s.project
    assert len(after.enclosures.variants) == 1
    c = after.enclosures.chamber
    assert c and c.volume and c.volume.manual_m3 == Decimal(".0001")
    assert not c.targeting and c.cabinet.height == 0.8
    s.undo()
    assert s.project == before and e.edits.transient
    s.redo()
    assert s.project == after
