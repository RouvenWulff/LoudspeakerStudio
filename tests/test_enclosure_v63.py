"""Native driver workflow, inverse geometry and radiator acceptance cases."""

from dataclasses import replace
from decimal import Decimal
from math import pi
from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QInputDialog, QMessageBox
from pytestqt.qtbot import QtBot
from test_cabinet import REFERENCE
from test_enclosure_tuning import BOX, DIRECT, ROUND, TOL
from test_enclosure_tuning_ui import enter
from test_enclosure_ui import window

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import DriverDefinition
from loudspeakerstudio.models.cabinet import AXES
from loudspeakerstudio.models.enclosure import Enclosures, Principle, Role, VolumeMode
from loudspeakerstudio.models.ports import TuningMode
from loudspeakerstudio.models.specifications import Specifications
from loudspeakerstudio.models.tuning import radiator_result
from loudspeakerstudio.models.volume import balance, effective_volume, fit_net_volume
from loudspeakerstudio.persistence.library import Library
from loudspeakerstudio.ui.arrangements import Arrangement
from loudspeakerstudio.ui.quick_entry import QuickEntry


@pytest.mark.parametrize("axis", AXES)
@pytest.mark.parametrize("target_mode", [False, True])
def test_fit_net_independent(axis: str, target_mode: bool) -> None:
    s = ProjectSession()
    uid = s.add_from_library(
        DriverDefinition(specifications=Specifications(displacement_m3=0.0004))
    )
    box = replace(
        REFERENCE,
        front=0.022,
        right=0.020,
        bracing=0.001,
        crossover=0.0002,
        additional=0.0001,
    )
    d = (
        Enclosures()
        .add_variant()
        .assign(uid, Role.DRIVER)
        .quantity(2)
        .configure(Principle.REFLEX)
        .set_cabinet(box)
        .set_volume(DIRECT)
    )
    c = d.chamber
    assert c
    port = replace(
        ROUND, mode=TuningMode.TARGET if target_mode else TuningMode.FIXED, target_hz=42
    )
    d = d.set_tuning(replace(c, port=port)).override(c.drivers[1].id, 0.0006)
    s.edit_enclosure(d, "Input")
    fitted = fit_net_volume(s.project, Decimal(".035"), axis).chamber
    assert fitted and fitted.volume_mode == VolumeMode.DIMENSIONS
    # Independent millimetre reference, one mixed-end circular duct.
    length = 160.0
    if target_mode:
        length = 1000 * pi * 0.03**2 * (343.2 / (2 * pi * 42)) ** 2 / 0.035 - 30 * (
            0.6133 + 0.8216
        )
    gross = 35000000 + 2300000 + pi * 32**2 * (length - 22)
    clear = {"height": 732, "width": 196, "depth": 299}
    wanted = gross * clear[axis] / (732 * 196 * 299)
    assert fitted.cabinet.dimension(axis, True) == pytest.approx(
        wanted / 1000, rel=TOL, abs=0
    )
    assert replace(fitted.cabinet, **{axis: getattr(box, axis)}) == box
    assert float(balance(fitted, s.project).net or 0) == pytest.approx(
        0.035, rel=TOL, abs=0
    )
    assert (
        s.project.enclosures == d
        and fitted.volume
        and fitted.volume.manual_m3 == DIRECT.manual_m3
    )


def test_fit_rejects_without_overwriting() -> None:
    s = ProjectSession()
    d = Enclosures().add_variant().set_volume(DIRECT)
    s.edit_enclosure(d, "Missing")
    with pytest.raises(ValueError):
        fit_net_volume(s.project, Decimal(".035"), "height")
    d = d.set_cabinet(BOX).configure(Principle.REFLEX)
    assert d.chamber
    for port in (
        ROUND,
        replace(ROUND, length_m=0.35),
        replace(ROUND, wall_m=None),
        replace(ROUND, diameter_m=0.31),
        replace(ROUND, mode=TuningMode.TARGET, target_hz=3),
    ):
        before = d.set_tuning(replace(d.chamber, port=port))
        s.edit_enclosure(before, "Check")
        for value in ("0", "NaN", "-0.1", "1e-100", ".035"):
            if port == ROUND and value == ".035":
                continue
            with pytest.raises(ValueError):
                fit_net_volume(s.project, Decimal(value), "height")
        assert s.project.enclosures == before


def test_shared_driver_variants(qtbot: QtBot, tmp_path: Path) -> None:
    store = Library(tmp_path / "test.db")
    definition = DriverDefinition(
        model="Active",
        classification="Woofer",
        specifications=Specifications(nominal_ohm=8),
    )
    store.save(definition)
    store.save(DriverDefinition(model="Passive", classification="Passive Radiator"))
    w = window(qtbot, tmp_path)
    s, e = w.session, w.enclosure
    w.enclosure_button.click()
    e.browser.from_library.click()
    assert w.library and [item.model for item in w.library.list.rows.items] == [
        "Active"
    ]
    w.library.add.click()
    uid = e.properties.driver_id
    assert uid and w.pages.currentWidget() is e and e.edits.transient
    assert not s.project.enclosures.variants
    field = e.properties.fields["model"]
    field.setFocus()
    field.selectAll()
    QTest.keyClicks(field, "Edited")
    w.drivers_button.click()
    w.driver_tabs.setCurrentIndex(0)
    assert w.drivers.editor.fields["model"].text() == "Edited"
    assert s.project.get_driver(uid).definition.model == "Edited"
    assert (
        store.load(next(x for x in store.entries() if x.model == "Active"))
        == definition
    )
    w.enclosure_button.click()
    assert e.edits.transient
    e.quantity.setValue(6)
    assert e.nominal.text() == "—"
    for index, value in enumerate(("1.33", "5.33", "12.00", "48.00")):
        e.connection.setCurrentIndex(index)
        assert e.nominal.text() == value + " Ω"
    first = e.designs.variant
    assert first
    e._command("new")
    e.principle.setCurrentIndex(1)
    s.edit_enclosure(e.designs.set_cabinet(REFERENCE), "Box")
    second = e.designs.variant
    assert second and second != first
    with patch.object(
        QInputDialog, "getItem", return_value=("New project driver…", True)
    ):
        e.browser.buttons["new"].click()
    other = e.selection.driver
    assert other and other != uid and e.edits.transient and e.design_box.count() == 3
    original = s.project
    e._select_design(1)
    assert e.designs.variant == second
    e._select_design(2)
    assert s.project == original and e.details.isVisible() and e.edits.transient
    e._command("new")
    assert e.designs.chamber and e.designs.chamber.drivers[0].driver_id == other
    assert e.nominal.text() == "—"
    e.tabs.setCurrentIndex(1)
    e.design_box.setCurrentIndex(1)
    assert e.designs.variant == second and e.design_box.count() == 3
    e.tabs.setCurrentIndex(0)
    before = s.project
    e.browser.buttons["duplicate"].click()
    assert e.selection.driver == uid and s.project.drivers == before.drivers
    assert len(e.selection.variants) == 3 and len(e.designs.variants) == 4
    copy = e.designs.variant
    assert copy and copy.id != second.id and copy.driver_ids == {uid}
    assert second.chamber and copy.chamber
    assert second.chamber.id != copy.chamber.id
    assert (
        replace(copy.chamber, id=second.chamber.id, instances=second.chamber.instances)
        == second.chamber
    )
    assert len(copy.chamber.instances) == len(second.chamber.instances)
    assert not {i.id for i in copy.chamber.instances}.intersection(
        i.id for i in second.chamber.instances
    )
    saved = s.project
    s.undo()
    assert s.project == before
    s.redo()
    assert s.project == saved
    s.save(tmp_path / "variants.lss")
    restored = ProjectSession()
    assert restored.open_project(tmp_path / "variants.lss")
    assert restored.project.enclosures == saved.enclosures


def test_link_step_and_deliberate_transfer(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    w.enclosure_button.click()
    s, e = w.session, w.enclosure
    d = Enclosures().add_variant().set_cabinet(REFERENCE)
    s.edit_enclosure(d, "Box")
    assert e.inputs.expand.isChecked()
    assert e.inputs.inputs["depth"].isVisible()
    e.inputs.axis.setCurrentIndex(2)
    field = e.inputs.inputs["net_volume"]
    field.setFocus()
    QTest.keyClick(field, Qt.Key.Key_Up)
    QTest.keyClick(field, Qt.Key.Key_Up, Qt.KeyboardModifier.ShiftModifier)
    c = e.designs.chamber
    assert c and c.cabinet.height == 0.8 and c.cabinet.width == 0.235
    assert float(balance(c, s.project).net or 0) == pytest.approx(
        0.044649608, rel=TOL, abs=0
    )
    s.edit_enclosure(d.set_volume(DIRECT), "Manual")
    e.tabs.setCurrentIndex(1)
    old = e.designs
    assert old.chamber and old.chamber.cabinet == REFERENCE
    assert not e.inputs.axis.isVisible()
    assert old.chamber.volume and old.chamber.volume.manual_m3
    s.edit_enclosure(
        fit_net_volume(s.project, old.chamber.volume.manual_m3, "depth"), "Fit"
    )
    fitted = e.designs.chamber
    assert fitted and fitted.volume_mode == VolumeMode.DIMENSIONS
    assert fitted.cabinet.depth != 0.34 and fitted.cabinet.height == 0.8
    s.undo()
    assert e.designs == old
    s.redo()
    assert e.designs.chamber == fitted


def test_p32_to_p35(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    w.enclosure_button.click()
    s, e = w.session, w.enclosure
    s.edit_enclosure(
        Enclosures()
        .add_variant()
        .set_cabinet(BOX)
        .set_volume(DIRECT)
        .configure(Principle.PASSIVE),
        "Start",
    )

    def add() -> None:
        q = QApplication.activeModalWidget()
        assert isinstance(q, QuickEntry)
        for key, text in (("mms_kg", "40"), ("cms_m_per_n", "1"), ("sd_m2", "150")):
            q.fields[key].setText(text)
        q.buttons.button(QDialogButtonBox.StandardButton.Ok).click()

    QTimer.singleShot(0, add)
    e.radiators.tools["quick"].click()
    assert e.designs.chamber and len(e.browser.rows) == 1
    assert e.rows[0].driver is None and not s.project.electrical_drivers
    first = e.designs.chamber.instances[0]
    enter(e.tuning.inputs["added_kg"], "20")
    assert radiator_result(e.designs.chamber, s.project).fb_hz == pytest.approx(
        28.408640920285347, rel=TOL
    )
    e.radiator_quantity.stepUp()
    second = e.designs.chamber.instances[1]
    assert second.id != first.id and second.added_kg == 0.02
    assert radiator_result(e.designs.chamber, s.project).fb_hz == pytest.approx(
        34.52434154861872, rel=TOL
    )
    assert "34.52 Hz" in e.tuning.result.text()
    e.tuning.mode.setCurrentIndex(1)
    assert all(
        r.added_kg == pytest.approx(0.02, rel=TOL)
        for r in radiator_result(e.designs.chamber, s.project).rows
    )
    enter(e.tuning.inputs["radiator_target_hz"], "99")
    assert "negative" in e.tuning.message.text()
    s.undo()
    e.tuning.mode.setCurrentIndex(0)
    enter(e.tuning.inputs["added_kg"], "10")
    assert e.tuning.mode.isEnabled()
    assert [x.added_kg for x in e.designs.chamber.radiators] == [0.01, 0.01]
    e.inputs.volume_mode.setCurrentIndex(0)
    e.inputs.expand.setChecked(True)
    e.inputs.displacement.setChecked(True)
    for i, litres in ((first, "0.2"), (second, "0.3")):
        field = e.inputs.inputs[i.id]
        field.setFocus()
        field.selectAll()
        QTest.keyClicks(field, litres)
        QTest.keyClick(field, Qt.Key.Key_Return)
    saved = e.designs
    assert effective_volume(e.designs.chamber, s.project).net_m3 == Decimal(".0345")
    e.principle.setCurrentIndex(0)
    assert effective_volume(e.designs.chamber, s.project).net_m3 == Decimal(".035")
    e.principle.setCurrentIndex(2)
    assert e.designs == saved
    with patch.object(
        QMessageBox, "question", return_value=QMessageBox.StandardButton.Cancel
    ):
        e.radiator_quantity.stepDown()
        assert e.designs == saved
    e.remove_buttons[first.id].click()
    assert e.designs == saved.clear_radiators()
    s.undo()
    assert e.designs == saved


def test_independent_pages(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    w.enclosure_button.click()
    e = w.enclosure
    e.create_button.click()
    settings = (Arrangement.ONE_TWO, Arrangement.THREE, Arrangement.ONE_FOUR)
    widths = []
    for i, arrangement in enumerate(settings):
        e.tabs.setCurrentIndex(i)
        QApplication.processEvents()
        assert e.graphs.arrangement == (
            Arrangement.ONE_TWO if i == 0 else Arrangement.TWO
        )
        e.graphs.arrange(arrangement)
        e.panes.moveSplitter(360 + i * 20, 1 if i == 0 else 2 if i == 1 else 3)
        widths.append(e.panes.sizes())
        assert all(
            len(p.inspection.group) == len(e.graphs.plots)
            for p in e.graphs.plots.values()
        )
    w.files.settings.sync()
    again = window(qtbot, tmp_path)
    again.enclosure_button.click()
    again.enclosure.create_button.click()
    for i, arrangement in enumerate(settings):
        again.enclosure.tabs.setCurrentIndex(i)
        QApplication.processEvents()
        assert again.enclosure.graphs.arrangement == arrangement
        assert again.enclosure.panes.sizes() == pytest.approx(widths[i], abs=1)


def test_shared_fields_and_explicit_library_export(
    qtbot: QtBot, tmp_path: Path
) -> None:
    w = window(qtbot, tmp_path)
    w.resize(820, 600)
    s, e = w.session, w.enclosure
    uid = s.add_driver()
    w.enclosure_button.click()
    e._command("new")
    editor = e.properties
    for key, text in (
        ("model", "Model 8"),
        ("re_ohm", "6,2"),
        ("qes", "0,25"),
        ("qms", "4"),
    ):
        field = editor.fields[key]
        field.setFocus()
        field.selectAll()
        QTest.keyClicks(field, text)
        QTest.keyClick(field, Qt.Key.Key_Tab)
        QApplication.processEvents()
    assert not editor.fields["qts"].text()
    assert not editor.horizontalScrollBar().maximum()
    assert e.nominal.text() == "—"
    before = s.project
    definition = before.get_driver(uid).definition
    ts = definition.thiele_small
    assert ts and ts.re_ohm == 6.2 and ts.qts is None
    with patch.object(
        QMessageBox, "exec", return_value=QMessageBox.StandardButton.Cancel
    ) as dialog:
        e.browser.buttons["delete"].click()
        dialog.assert_called_once()
    assert s.project is before
    e.browser.to_library.click()
    store = Library(tmp_path / "test.db")
    (entry,) = store.entries()
    saved = store.load(entry)
    assert saved.definition_id != definition.definition_id
    assert replace(saved, definition_id=definition.definition_id) == definition
    assert s.project is before
    w.enclosure_button.click()
    with patch.object(
        QInputDialog, "getItem", return_value=("New project driver…", True)
    ):
        e.browser.buttons["new"].click()
    assert e.edits.transient and e.details.isVisible()
    previous = s.project
    for index in (1, 2, 0, 2, 1, 0):
        e.tabs.setCurrentIndex(index)
        QApplication.processEvents()
        assert (
            not e.create_button.isVisible()
            and (e.resonances if index == 2 else e.details).isVisible()
        )
        assert not e.browser.buttons["duplicate"].isEnabled()
    assert s.project is previous


def test_unassigned_and_legacy_copy(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    e, s = w.enclosure, w.session
    one, two = s.add_driver(), s.add_driver()
    d = Enclosures().add_variant().add_variant().assign(one, Role.DRIVER)
    d = d.add_chamber().assign(two, Role.DRIVER).set_cabinet(BOX)
    s.edit_enclosure(d, "Legacy")
    w.enclosure_button.click()
    assert e.browser.tree.topLevelItemCount() == 2 and not e.legacy.isVisible()
    e._select_design(next(i for i, row in enumerate(e.rows) if row.driver is None))
    assert e.designs.variant == d.variants[0] and e.selection.driver is None
    e.select_driver(one)
    assert e.designs == d
    e.browser.buttons["duplicate"].click()
    clone = e.selection.driver
    v = e.designs.variant
    assert v and clone == one and v.id != d.selected
    assert (
        v.driver_ids == {one, two} and s.project.electrical_drivers == s.project.drivers
    )
    assert v.chamber == v.chambers[1] and v.chamber.cabinet == BOX
    assert e.designs.variants[:2] == d.variants
    s.undo()
    assert e.designs == d
