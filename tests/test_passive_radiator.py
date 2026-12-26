"""Classification boundaries, history and non-destructive recovery."""

from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QInputDialog, QMessageBox
from pytestqt.qtbot import QtBot
from test_cabinet import REFERENCE
from test_driver_library import populated, same
from test_enclosure_ui import window
from test_wiring import routed_network

from loudspeakerstudio import models as m
from loudspeakerstudio.application.component_fields import proposal
from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import calculate, elements
from loudspeakerstudio.application.spatial import SpatialSettings
from loudspeakerstudio.models.enclosure import Enclosures, Principle, Role
from loudspeakerstudio.models.volume import balance
from loudspeakerstudio.persistence.library import Library
from loudspeakerstudio.ui import comparison
from loudspeakerstudio.ui.diagram_layout import Kind
from loudspeakerstudio.ui.driver_assignment import AssignmentDialog

PR = "Passive Radiator"
RADIATOR = m.DriverDefinition(model="PR", classification=PR)


@pytest.mark.parametrize("order", ["WPMPT", "PPWMT", "WMPPPTP", "PPP", ""])
def test_order_and_exhaustion(order: str) -> None:
    s = ProjectSession()
    types = {"P": PR, "W": "Woofer", "M": None, "T": "Tweeter"}
    ids = [
        s.add_from_library(m.DriverDefinition(classification=types[k])) for k in order
    ]
    expected = [uid for k, uid in zip(order, ids, strict=True) if k != "P"]
    for index, uid in enumerate(expected):
        candidate = proposal(s.project)
        assert candidate and candidate.driver_id == uid
        s.place_symbol(Tool.D, (12, 6 + index * 7))
    assert proposal(s.project) is None
    s.place_symbol(Tool.D, (25, 6))
    parts = elements(s.project)
    assert [p.reference for p in parts] == [f"D{i + 1}" for i in range(len(parts))]
    assert [p.driver_id for p in parts] == [*expected, None]
    s.duplicate_version()
    assert elements(s.project) == parts
    s.create_version()
    assert proposal(s.project) == (
        s.project.get_driver(expected[0]) if expected else None
    )


def test_illegal_edits_and_copied_symbols() -> None:
    s = ProjectSession()
    radiator = s.add_from_library(
        replace(RADIATOR, classification=" PASSIVE  radiator ")
    )
    copy = s.duplicate_driver(radiator)
    assert not s.project.electrical_drivers
    driver = s.add_driver()
    symbol = s.place_symbol(Tool.D, (12, 6))
    before = s.project
    v = before.active_version
    (part,) = elements(before)
    assert part.driver_id == driver
    for uid in (radiator, copy):
        with pytest.raises(ValueError, match=PR):
            s.place_symbol(Tool.D, (22, 6), driver_id=uid)
        with pytest.raises(ValueError, match=PR):
            s.assign_driver(symbol, uid)
        with pytest.raises(ValueError, match=PR):
            before.resolve_driver(uid, v.version_id)
        with pytest.raises(ValueError, match=PR):
            before.set_polarity(v.version_id, uid, m.Polarity.NORMAL)
        illegal = replace(part, driver_id=uid)
        circuit = replace(v.circuit, components=(*v.circuit.components[:-1], illegal))
        with pytest.raises(ValueError, match=PR):
            before.set_circuit(v.version_id, circuit)
    assert s.project is before
    s.undo()
    assert not elements(s.project)
    s.redo()
    assert s.project == before


def test_references_and_dormant_instances(tmp_path: Path) -> None:
    s = ProjectSession()
    active = s.add_driver()
    s.place_symbol(Tool.D, (13, 6))
    s.duplicate_version()
    s.create_version()
    s.edit_enclosure(Enclosures().add_variant().set_cabinet(REFERENCE), "New")
    s.assign_to_chamber(active)
    base = s.project.enclosures
    before = s.project
    with pytest.raises(ValueError, match=PR) as blocked:
        s.edit_driver_field(active, "classification", PR)
    for name in ("Version 1", "Version 2", "Volume 1"):
        assert name in str(blocked.value)
    assert s.project is before
    radiator = s.add_from_library(RADIATOR)
    assert s.project.enclosures == base
    with pytest.raises(ValueError, match=PR):
        s.assign_to_chamber(radiator)
    assert s.project.enclosures == base
    s.edit_enclosure(base.configure(Principle.PASSIVE), "Change principle")
    before = s.project
    s.assign_to_chamber(radiator)
    c = s.project.enclosures.chamber
    assert c and c.principle == Principle.PASSIVE and c.cabinet == REFERENCE
    assert [i.role for i in c.instances] == [Role.DRIVER, Role.RADIATOR]
    s.undo()
    assert s.project == before
    s.redo()
    s.assign_to_chamber(radiator)
    e = s.project.enclosures
    assert e.chamber
    a, b, d = e.chamber.instances
    assert b.id != d.id
    e = e.override(a.id, 0).override(b.id, 0.0004).override(d.id, 0.0002)
    s.edit_enclosure(e, "Overrides")
    assert e.chamber and balance(e.chamber, s.project).radiators == Decimal("0.0006")
    s.edit_enclosure(e.configure(Principle.CLOSED), "Close")
    closed = s.project.enclosures.chamber
    assert closed and len(closed.instances) == 3
    assert balance(closed, s.project).radiators == 0
    with pytest.raises(ValueError, match="Volume 1"):
        s.edit_driver_field(radiator, "classification", "Woofer")
    with pytest.raises(ValueError, match=PR):
        s.edit_enclosure(
            s.project.enclosures.unassign(a.id).assign(radiator, Role.DRIVER), "Bypass"
        )
    path = tmp_path / "dormant.lss"
    s.save(path)
    s.open_project(path)
    assert not s.modified and s.project.enclosures.configure(Principle.PASSIVE) == e
    s.edit_enclosure(e.unassign(b.id).unassign(d.id), "Resolve")
    s.edit_driver_field(radiator, "classification", "Woofer")
    assert s.project.get_driver(radiator) in s.project.electrical_drivers


def test_historical_network_never_reuses_a_solve(tmp_path: Path) -> None:
    s, _ = routed_network(2)
    valid = s.project
    assert s.simulation.refresh(valid).electrical
    first, *other = valid.drivers
    uid = first.driver_id
    legacy = replace(
        valid,
        drivers=(
            replace(first, definition=replace(first.definition, classification=PR)),
            *other,
        ),
    )
    assert PR in calculate(legacy, None, {}).problem
    assert s.simulation.refresh(legacy).electrical is None
    assert not s.simulation.angular_results(legacy)
    demand = comparison.Demand(
        frozenset({Kind.HORIZONTAL, Kind.IMPEDANCE}),
        SpatialSettings(),
        None,
        "On Axis",
        (0.0,),
    )
    assert comparison.calculate(
        ProjectSession(legacy).state(), demand
    ) == comparison.Output({}, {})
    with pytest.raises(ValueError, match=PR):
        s.simulation.spatial(legacy)
    assert s.simulation.refresh(valid).electrical
    with pytest.raises(ValueError, match=PR):
        ProjectSession(legacy).set_reference()
    path = tmp_path / "legacy.lss"
    ProjectSession(legacy).save(path)
    s.open_project(path)
    assert not s.modified and s.project.active_version == valid.active_version
    assert s.project.assignment_conflicts
    with pytest.raises(ValueError, match=PR):
        s.duplicate_version()
    part = next(p for p in elements(s.project) if p.driver_id == uid)
    s.assign_driver(part.component_id, other[0].driver_id)
    repaired = next(
        p for p in elements(s.project) if p.component_id == part.component_id
    )
    assert repaired.positive_node_id == part.positive_node_id
    assert repaired.negative_node_id == part.negative_node_id
    assert s.project.active_version.layout == valid.active_version.layout
    assert not s.project.assignment_conflicts
    s.undo()
    assert s.project.assignment_conflicts
    s.redo()
    assert not s.project.assignment_conflicts


def test_explicit_polarity_and_legacy_chamber() -> None:
    s = ProjectSession()
    uid = s.add_driver()
    v = s.project.active_version
    p = s.project.set_polarity(v.version_id, uid, m.Polarity.INVERTED)
    s = ProjectSession(p)
    with pytest.raises(ValueError, match="polarity"):
        s.edit_driver_field(uid, "classification", PR)
    e = (
        Enclosures()
        .add_variant()
        .configure(Principle.PASSIVE)
        .assign(uid, Role.RADIATOR)
    )
    legacy = replace(p, enclosures=e)
    assert e.chamber and balance(e.chamber, legacy).net is None
    s = ProjectSession(legacy)
    s.clear_unused_polarities(uid)
    s.edit_driver_field(uid, "classification", PR)
    assert not s.project.assignment_conflicts
    assert s.project.enclosures == e


@pytest.mark.parametrize("principle", list(Principle))
def test_section_constraints(principle: Principle) -> None:
    s = ProjectSession()
    s.edit_enclosure(Enclosures().add_variant().configure(principle), "New")
    active = s.add_driver()
    radiator = s.add_from_library(RADIATOR)
    before = s.project
    revision = s.history.revision
    for uid, role in [(active, Role.RADIATOR), (radiator, Role.DRIVER)]:
        with pytest.raises(ValueError, match="section"):
            s.assign_to_chamber(uid, role=role)
        with pytest.raises(ValueError, match="section"):
            s.add_from_library(
                before.get_driver(uid).definition, to_chamber=True, role=role
            )
    if principle != Principle.PASSIVE:
        with pytest.raises(ValueError, match=PR):
            s.assign_to_chamber(radiator, role=Role.RADIATOR)
        with pytest.raises(ValueError, match=PR):
            s.add_from_library(RADIATOR, to_chamber=True)
    assert s.project is before and s.history.revision == revision
    s.assign_to_chamber(active, role=Role.DRIVER)
    c = s.project.enclosures.chamber
    assert c and c.principle == principle and c.instances[0].role == Role.DRIVER


def test_mixed_chambers(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(QInputDialog, "getItem", lambda *args: (args[3][-1], True))
    db = Library(tmp_path / "test.db")
    woofer = m.DriverDefinition(model="Low", classification="Woofer")
    other = m.DriverDefinition(model="Other")
    for d in (woofer, other, RADIATOR):
        db.save(d)
    w = window(qtbot, tmp_path)
    s = w.session
    e = w.enclosure
    ids = [s.add_from_library(d) for d in (woofer, RADIATOR, other)]
    designs = (
        Enclosures().add_variant().configure(Principle.REFLEX).set_cabinet(REFERENCE)
    )
    designs = designs.add_chamber().configure(Principle.PASSIVE).add_chamber()
    s.edit_enclosure(designs, "Mixed chambers")
    w.enclosure_button.click()
    e.tabs.setCurrentIndex(1)
    assert e.legacy.isVisible()
    assert designs.variant
    first, middle, last = designs.variant.chambers
    electrical = ids[::2]
    for n, original in enumerate((first, middle, last)):
        e.legacy.setCurrentIndex(n)
        assert e.designs.chamber == original
        assert e.radiators.isVisible() == (n == 1)
        from loudspeakerstudio.ui.quick_entry import ProjectPicker

        picker = ProjectPicker(e, s.project, Role.DRIVER)
        assert [
            picker.list.item(j).data(Qt.ItemDataRole.UserRole)
            for j in range(picker.list.count())
        ] == electrical
        before = e.designs
        e.assign_existing(ids[0], Role.DRIVER)
        assert e.designs.chamber
        installed = e.designs.chamber.instances[-1]
        assert installed.driver_id == ids[0] and installed.role == Role.DRIVER
        assert e.designs.unassign(installed.id) == before
        before = e.designs
        e.drivers.library.click()
        lib = w.library
        assert lib and lib.isVisible()
        assert {item.model for item in lib.list.rows.items} == {"Low", "Other"}
        assert lib.category.findText(PR) < 0
        lib.search.setText("PR")
        assert not lib.list.rows.items and not lib.add.isEnabled()
        lib.search.clear()
        assert lib.add.isEnabled()
        lib.search.setText("Other")
        before_copy = s.project
        with patch.object(
            QMessageBox, "exec", return_value=QMessageBox.StandardButton.Cancel
        ):
            lib.add.click()
        assert s.project is before_copy
        with patch.object(
            QMessageBox, "exec", return_value=QMessageBox.StandardButton.Yes
        ):
            lib.add.click()
        new = s.project.drivers[-1]
        assert new.driver_id == ids[2] and s.project.drivers == before_copy.drivers
        assert new.definition.definition_id not in {
            woofer.definition_id,
            other.definition_id,
        }
        assert (
            e.designs.chamber
            and e.designs.chamber.instances[-1].driver_id == new.driver_id
        )
        assert e.designs.chamber and e.designs.chamber.id == original.id
        assert e.designs.chamber.principle == original.principle
        assert (
            len(e.designs.chamber.drivers) == 1
            and e.designs.chamber.drivers[0].id == installed.id
        )
        assert e.designs.assign(ids[0], Role.DRIVER, replace_model=True) == before

    e.legacy.setCurrentIndex(1)
    assert (
        ProjectPicker(e, s.project, Role.RADIATOR)
        .list.item(0)
        .data(Qt.ItemDataRole.UserRole)
        == ids[1]
    )
    before_import = s.project
    e.radiators.library.click()
    assert w.library and w.library.list.rows.items
    assert [item.model for item in w.library.list.rows.items] == ["PR"]
    assert w.library.category.findText("Woofer") < 0
    w.library.add.click()
    assert e.designs.chamber and e.designs.chamber.id == middle.id
    imported = e.designs.chamber.instances[-1]
    assert imported.role == Role.RADIATOR and imported.driver_id == ids[1]
    assert (
        s.project.get_driver(imported.driver_id).definition.definition_id
        != RADIATOR.definition_id
    )
    assert e.designs.unassign(imported.id) == before_import.enclosures
    s.undo()
    assert s.project == before_import
    s.redo()
    for _ in range(2):
        e.assign_existing(ids[1], Role.RADIATOR)
    assert e.radiator_quantity.value() == 3
    assert e.radiators.rows.count() == 1 and e.drivers.rows.count() == 1
    latest = e.designs.chamber.instances[-1]
    assert latest.driver_id == ids[1]
    e._select_instance(latest.id)
    assert e.inputs.displacement.isChecked() and e.inputs.inputs[latest.id].isVisible()
    saved = e.designs.override(latest.id, 0.00045)
    s.edit_enclosure(saved, "Local override")
    e.principle.setCurrentIndex(0)
    assert not e.radiators.isVisible() and not e.radiators.tools["new"].isEnabled()
    assert e.designs.chamber and balance(e.designs.chamber, s.project).radiators == 0
    path = tmp_path / "mixed.lss"
    s.save(path)
    s.open_project(path)
    w.enclosure_button.click()
    assert e.designs == saved.configure(Principle.CLOSED)
    e.principle.setCurrentIndex(2)
    assert e.designs == saved and imported.id in e.remove_buttons
    e.remove_buttons[imported.id].click()
    assert e.designs == saved.clear_radiators()
    s.undo()
    assert e.designs == saved


@pytest.mark.parametrize("radiators_only", [True, False])
def test_empty_assignment_section(
    qtbot: QtBot, tmp_path: Path, radiators_only: bool
) -> None:
    definition = (
        RADIATOR if radiators_only else m.DriverDefinition(model="Unclassified")
    )
    Library(tmp_path / "test.db").save(definition)
    w = window(qtbot, tmp_path)
    w.session.add_from_library(definition)
    w.enclosure_button.click()
    e = w.enclosure
    if radiators_only:
        e.tabs.setCurrentIndex(1)  # Legacy empty volumes live in Cabinet Designer.
    e._command("new")
    e.principle.setCurrentIndex(2)
    empty = e.drivers if radiators_only else e.radiators
    assert empty.isVisible() and not empty.tools["new"].isEnabled()
    before = w.session.project
    empty.library.click()
    lib = w.library
    assert lib and not lib.list.rows.items and not lib.entry
    assert lib.empty.isVisible() and not lib.add.isEnabled()
    lib.reload_requested()
    assert not lib.entry and not lib.add.isEnabled()
    lib.transfer()
    w.enclosure_button.click()
    assert w.session.project is before


def test_library_target_guard_and_filter_restore(qtbot: QtBot, tmp_path: Path) -> None:
    db = Library(tmp_path / "test.db")
    db.save(RADIATOR)
    db.save(m.DriverDefinition(model="Low", classification="Woofer"))
    w = window(qtbot, tmp_path)
    s = w.session
    s.edit_enclosure(
        Enclosures().add_variant().configure(Principle.PASSIVE).add_chamber(), "New"
    )
    w.drivers_button.click()
    w.drivers.from_library.click()
    lib = w.library
    assert lib
    lib.search.setText("Low")
    w.enclosure_button.click()
    e = w.enclosure
    e.tabs.setCurrentIndex(1)
    assert e.legacy.isVisible()
    e.legacy.setCurrentIndex(0)
    e.radiators.library.click()
    assert lib.entry and lib.entry.model == "PR" and lib.add.isEnabled()
    lib.form.category.setCurrentText("Woofer")
    assert not lib.add.isEnabled()
    lib.discard()
    assert lib.add.isEnabled() and lib.draft.passive
    assert e.designs.variant
    s.select_enclosure(e.designs.variant.chambers[1].id, chamber=True)
    before = s.project
    with patch.object(QMessageBox, "warning") as warn:
        lib.add.click()
        warn.assert_called_once()
    assert s.project is before
    w.enclosure_button.click()
    w.drivers_button.click()
    assert lib.search.text() == "Low"
    lib.search.clear()
    assert len(lib.list.rows.items) == 2 and lib.add.text() == "Add to Project"


def test_visibility_and_retained_values(qtbot: QtBot, tmp_path: Path) -> None:
    data = populated(tmp_path)
    db = Library(tmp_path / "test.db")
    db.save(data)
    w = window(qtbot, tmp_path)
    w.drivers_button.click()
    w.drivers.from_library.click()
    assert w.library
    form = w.library.form
    form.category.setCurrentText(PR)
    assert w.library.add.isEnabled()
    for key in (
        "nominal_ohm",
        "re_ohm",
        "le_h",
        "qes",
        "qts",
        "bl_n_per_a",
        "peak_w",
        "rated_w",
    ):
        assert form.lines[key].isHidden()
    assert not form.lines["fs_hz"].isHidden() and not form.lines["xmech_m"].isHidden()
    assert w.library.measurements.splitter.isHidden()
    form.category.setCurrentText("Midwoofer")
    assert form.lines["nominal_ohm"].text() == "8"
    assert not w.library.measurements.splitter.isHidden()
    assert w.library.measurements.pages[0].target
    same(data, form.read(w.library.draft))
    uid = w.session.add_from_library(data)
    w.drivers.refresh(uid)
    editor = w.drivers.editor
    box = editor.classification
    box.setCurrentText(PR)
    box.activated.emit(box.currentIndex())
    assert editor.fields["re_ohm"].isHidden()
    assert editor.fields["time_offset_s"].isHidden()
    assert not editor.fields["displacement_m3"].isHidden()
    assert w.drivers.measurements.splitter.isHidden()
    assert all(page.target is None for page in w.drivers.measurements.pages)
    dialog = AssignmentDialog(w, w.session.project)
    assert not hasattr(dialog, "reuse")
    dialog.deleteLater()
    box.setCurrentText("Midwoofer")
    box.activated.emit(box.currentIndex())
    same(data, w.session.project.get_driver(uid).definition)
    assert not w.drivers.measurements.splitter.isHidden()
    w.library.discard()


def test_recovery_in_workspace(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    s = w.session
    uid = s.add_driver()
    s.add_from_library(RADIATOR)
    active = s.add_driver()
    part = s.place_symbol(Tool.D, (14, 6))
    original = s.project
    w.drivers_button.click()
    w.drivers.refresh(uid)
    box = w.drivers.editor.classification
    with patch.object(QMessageBox, "warning") as warn:
        box.setCurrentText(PR)
        box.activated.emit(box.currentIndex())
        warn.assert_called_once()
        assert "D1" in warn.call_args.args[2]
    assert s.project is original and box.currentIndex() == -1
    driver, *rest = original.drivers
    legacy = replace(original, drivers=(replace(driver, definition=RADIATOR), *rest))
    path = tmp_path / "recovery.lss"
    ProjectSession(legacy).save(path)
    s.open_project(path)
    assert w.assignment_warning.isVisible() and not s.modified
    w.workspace.click()
    w.crossover.canvas.symbols[part].setSelected(True)
    choice = w.crossover.properties.driver
    assert choice.currentIndex() == -1 and choice.count() == 1
    assert choice.itemData(0) == active
    choice.activated.emit(0)
    assert not w.assignment_warning.isVisible()
    assert elements(s.project)[0].driver_id == active
    w.undo_action.trigger()
    assert w.assignment_warning.isVisible() and not s.modified
    w.redo_action.trigger()
    assert not w.assignment_warning.isVisible() and s.modified


def test_manual_creation_import_and_version_guard(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    s = w.session
    w.drivers_button.click()
    w.drivers.buttons["new"].click()
    editor = w.drivers.editor
    editor.classification.setCurrentText(PR)
    editor.classification.activated.emit(editor.classification.currentIndex())
    for key, text in [("xmech_m", "20"), ("displacement_m3", "0.45")]:
        line = editor.fields[key]
        line.setText(text)
        line.editingFinished.emit()
    driver = s.project.drivers[0]
    assert driver.definition.passive
    assert driver.definition.specifications.xmech_m == 0.020
    assert driver.definition.specifications.displacement_m3 == 0.00045
    assert not w.drivers.list.item(0).icon().isNull()
    assert not s.project.enclosures.variants
    uid = s.add_driver()
    part = s.place_symbol(Tool.D, (12, 6))
    s.set_reference()
    s.delete_symbol(part)
    before = s.project
    s.confirm_clear = lambda: False
    s.edit_driver_field(uid, "classification", PR)
    assert s.project is before
    s.restore_reference()
    assert elements(s.project)[0].driver_id == uid
    assert driver not in s.project.electrical_drivers
