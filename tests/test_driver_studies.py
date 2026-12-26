"""Explicit driver-based studies. All SQLite files and settings are temporary."""

import json
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np
import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QMessageBox
from pytestqt.qtbot import QtBot
from simulation_examples import example, generate
from test_closed_box import T
from test_driver_library import same
from test_enclosure_ui import choose, window
from test_enclosure_v64 import type_value
from test_library_exchange import PDF, sample

from loudspeakerstudio.application import studies
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.study import Comparison
from loudspeakerstudio.models import DriverDefinition
from loudspeakerstudio.models.enclosure import (
    Enclosures,
    Principle,
    Role,
    VolumeDefinition,
    VolumeMode,
)
from loudspeakerstudio.persistence._enclosure import (
    decode_enclosures,
    encode_enclosures,
)
from loudspeakerstudio.persistence.library import Library
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.diagram_layout import Position
from loudspeakerstudio.ui.enclosure_form import litres
from loudspeakerstudio.ui.simulation_picker import SimulationPicker


def test_portable_and_balanced(tmp_path: Path) -> None:
    files = generate(tmp_path)
    assert list(files) == [26, 27, 28, 29]
    originals = [p.read_bytes() for p in files.values()]
    assert generate(tmp_path) == files
    assert [p.read_bytes() for p in files.values()] == originals
    for path, count in zip(files.values(), (1, 5, 3, 4), strict=True):
        session = ProjectSession()
        assert session.open_project(path)
        p = session.project
        with ZipFile(path) as archive:
            assert json.loads(archive.read("manifest.json"))["schema"] == 16
        assert p.enclosures.drive == 2.83
        assert len(p.enclosures.variants) == count
        assert len({p.enclosures.state(v).rank for v in p.enclosures.variants}) == count
        for v in p.enclosures.variants:
            c = v.chamber
            assert c and v.acoustic and c.volume_mode == VolumeMode.NET
            result = Comparison().solve(p, v, c, p.enclosures.drive)
            assert result.prediction and result.prediction.spectrum, result.message
            assert np.all(np.isfinite(result.prediction.spectrum.pressure))


def test_memories_and_target(tmp_path: Path) -> None:
    s = example(27)
    original = s.project.enclosures
    c = original.chamber
    assert c and c.radiators and c.volume
    passive = original.set_tuning(replace(c, radiator_ql=11))
    sealed = passive.configure(Principle.CLOSED).set_volume(
        VolumeDefinition(VolumeMode.NET, Decimal(".03"))
    )
    vent = sealed.configure(Principle.REFLEX).set_volume(
        VolumeDefinition(VolumeMode.NET, Decimal(".045"))
    )
    assert vent.chamber
    vent = vent.set_tuning(
        replace(vent.chamber, port=replace(vent.chamber.port, target_hz=35, ql=9))
    )
    s.edit_enclosure(vent, "Three principles")
    s.edit_enclosure(vent.configure(Principle.PASSIVE), "Return to passive")
    assert passive.chamber and vent.chamber and sealed.chamber
    assert s.project.enclosures.chamber == replace(
        passive.chamber,
        port=vent.chamber.port,
        sealed=sealed.chamber.sealed,
        reflex_mode=vent.chamber.reflex_mode,
    )
    s.undo()
    assert s.project.enclosures == vent
    s.redo()
    duplicate = s.project.enclosures.add_variant(duplicate=True)
    s.edit_enclosure(duplicate, "Copy")
    s.save(tmp_path / "history.lss")
    restored = ProjectSession()
    assert restored.open_project(tmp_path / "history.lss")
    d = restored.project.enclosures
    assert d == duplicate and d.chamber and d.variant and d.variant.simulation
    assert d.chamber.id != c.id and d.chamber.radiator_ql == 11
    back = d.configure(Principle.CLOSED)
    assert (
        back.chamber and sealed.chamber and back.chamber.volume == sealed.chamber.volume
    )
    again = back.configure(Principle.REFLEX)
    assert again.chamber and vent.chamber
    assert (
        again.chamber.port == vent.chamber.port
        and again.chamber.volume == vent.chamber.volume
    )
    assert again.variants[:-1] == duplicate.variants[:-1]
    designs = replace(again, simulation_voltage=5.1)
    p = replace(restored.project, enclosures=designs)
    destination = studies.cabinet(p)
    target = destination.enclosures.variant
    assert target and target.cabinet_copy and target.voltage_rms_v == 5.1
    assert target.driver_ids.isdisjoint(
        again.variant.driver_ids if again.variant else ()
    )
    assert target.chamber and target.chamber.port == again.chamber.port
    deleted = replace(
        destination.enclosures, selected=designs.selected
    ).delete_variant()
    assert target in deleted.variants
    assert decode_enclosures(encode_enclosures(deleted)) == deleted


def test_migration_and_validation() -> None:
    p = example(26).project
    uid = p.drivers[0].driver_id
    old = Enclosures().add_variant().assign(uid, Role.DRIVER).set_voltage(3.2)
    old = old.set_volume(VolumeDefinition(VolumeMode.NET, Decimal(".025")))
    old = old.add_variant(duplicate=True).set_voltage(7.5)
    legacy = replace(
        old,
        variants=tuple(replace(v, simulation=None) for v in old.variants),
        simulation_voltage=None,
    )
    raw = encode_enclosures(legacy)
    recovered = decode_enclosures(raw, 15)
    assert recovered.drive == 3.2 and encode_enclosures(recovered) == raw
    duplicate = encode_enclosures(example(27).project.enclosures)
    duplicate["variants"][1]["simulation"]["rank"] = 0
    with pytest.raises(ValueError, match="Duplicate simulation number"):
        decode_enclosures(duplicate)
    changed = replace(recovered, simulation_voltage=8.2)
    result = decode_enclosures(encode_enclosures(changed))
    assert result.drive == 8.2
    assert [v.voltage_rms_v for v in result.variants] == [3.2, 7.5]
    assert litres(Decimal(".00000427")) == "0.00427 L"
    assert litres(Decimal("5000")) == "5000000.0 L"
    for key, value in (("visible", 1), ("color", "red"), ("rank", -1), ("rank", True)):
        data = encode_enclosures(p.enclosures)
        data["variants"][0]["simulation"][key] = value
        with pytest.raises(ValueError):
            decode_enclosures(data)


def test_native_picker_and_conflict(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    e, s = w.enclosure, w.session
    w.enclosure_button.click()
    before = s.project

    def cancel() -> None:
        dlg = QApplication.activeModalWidget()
        assert isinstance(dlg, SimulationPicker)
        assert dlg.tabs.count() == 3
        dlg.reject()

    QTimer.singleShot(0, cancel)
    e.browser.buttons["new"].click()
    assert s.project is before and not e.browser.rows
    dlg = SimulationPicker(e, s, e.theme, w.library_path)
    dlg.tabs.setCurrentIndex(2)
    lib = dlg.pages[2]
    for key, value in dict(
        model="Synthetic",
        fs_hz="30",
        qms="4",
        qes="0.44",
        sd_m2="220",
        vas_m3="50",
        re_ohm="6",
        le_h="0",
    ).items():
        lib.form.lines[key].setText(value)
    with patch.object(QMessageBox, "warning") as warn:
        dlg.submit()
        warn.assert_not_called()
    assert dlg.saved and e.graphs.result.prediction
    driver = s.project.drivers[0]
    assert driver.library_id and driver.library_revision == 1
    db = Library(tmp_path / "test.db")
    assert db.entries()[0].id == driver.library_id
    browse = SimulationPicker(e, s, e.theme, w.library_path)
    browse.tabs.setCurrentIndex(1)
    view = browse.pages[1]
    assert view.form.lines["model"].isReadOnly()
    assert view.tabs.isEnabled() and view.form.general.isEnabled()
    browse.reject()
    choose(w, 1)
    assert len(s.project.drivers) == 1 and len(e.designs.variants) == 2
    e.browser.capture()
    frozen = e.browser.references[1][0].result
    original = s.project
    s.save(tmp_path / "original.lss")
    editor = SimulationPicker(e, s, e.theme, w.library_path, edit=driver)
    editor.pages[0].form.lines["fs_hz"].setText("32")
    editor.submit()
    assert editor.saved and s.project != original
    assert all(v.driver_ids == {driver.driver_id} for v in e.designs.variants)
    assert e.browser.references[1][0].result is frozen
    assert len(e.graphs.traces or ()) == 3
    assert all(t.result != frozen for t in (e.graphs.traces or ()) if not t.frozen)
    (entry,) = db.entries()
    new = db.load(entry)
    assert new.thiele_small and new.thiele_small.fs_hz == 32
    s.undo()
    assert s.project == original and db.load(entry) == new
    s.redo()
    current = s.project
    second = ProjectSession()
    assert second.open_project(tmp_path / "original.lss") and second.project == original
    stale = SimulationPicker(e, s, e.theme, w.library_path, edit=current.drivers[0])
    stale.pages[0].form.lines["fs_hz"].setText("34")
    db.save(replace(new, notes="External"), entry)
    with patch.object(QMessageBox, "warning") as warn:
        stale.submit()
        warn.assert_called_once()
    assert not stale.saved and s.project is current
    stale.reject()
    late = SimulationPicker(e, s, e.theme, w.library_path, edit=current.drivers[0])
    assert "differs" in late.note.text()
    late.reject()
    db.delete(db.entries()[0])
    missing = SimulationPicker(e, s, e.theme, w.library_path, edit=current.drivers[0])
    assert "New Library Driver" in missing.use.text()
    with (
        patch.object(Library, "save", side_effect=PermissionError),
        patch.object(QMessageBox, "warning") as warn,
    ):
        missing.submit()
        warn.assert_called_once()
    assert not db.entries() and s.project is current
    missing.submit()
    assert missing.saved and s.project.drivers[0].library_id != driver.library_id


def test_project_copy_keeps_measurements(qtbot: QtBot, tmp_path: Path) -> None:
    db, _, d = sample(tmp_path)
    w = window(qtbot, tmp_path)
    w.library_path = db.path
    w.enclosure_button.click()
    e, s = w.enclosure, w.session
    choose(w, 1)
    opened = s.project.drivers[0]
    edit = SimulationPicker(e, s, e.theme, db.path, edit=opened)
    edit.pages[0].form.lines["fs_hz"].setText("42")
    edit.submit()
    assert edit.saved
    driver, pdf = db.record(db.entries()[0])
    assert pdf == PDF and driver.specifications == d.specifications
    for item in (driver, s.project.drivers[0].definition):
        same(replace(d, thiele_small=item.thiele_small), item)
        assert item.specifications.photo == d.specifications.photo
        assert item.thiele_small and item.thiele_small.fs_hz == 42


def test_graphs_and_change(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    e, s = w.enclosure, w.session
    for fs in (30, 32):
        s.add_from_library(
            DriverDefinition(model="Twin", thiele_small=replace(T, fs_hz=fs))
        )
    w.apply_theme(LIGHT)
    w.enclosure_button.click()
    choose(w)
    assert not e.card.expand.isChecked() and not e.inputs.definition.isVisible()
    type_value(e.inputs.inputs["net_volume"], "27,5")
    first = e.designs.variant
    assert first and first.chamber
    e.browser.buttons["duplicate"].click()
    choose(w, 0, 1, change=True)
    assert first == e.designs.variants[0]
    assert e.designs.chamber and e.designs.chamber.volume == first.chamber.volume
    assert e.designs.chamber.drivers[0].driver_id == s.project.drivers[1].driver_id
    e.choose_color(first.id, "#39823c")
    selected = e.browser.selected
    assert selected and selected != first.chamber.id
    row = e.browser.rows[first.chamber.id]
    row.setCheckState(0, Qt.CheckState.Unchecked)
    type_value(e.signal.field, "4,5")
    assert e.designs.drive == 4.5 and e.browser.selected == selected
    assert len(e.graphs.traces or ()) == 1
    row.setCheckState(0, Qt.CheckState.Checked)
    for theme in (DARK, LIGHT):
        w.apply_theme(theme)
        for _ in range(2):
            e.graphs.toggle_maximum(Position.TOP_LEFT)
            assert all(panel.theme == theme for panel in e.graphs.plots.values())
            curves = e.graphs.plots[Position.TOP_LEFT].curves
            assert [c.name for c in curves] == ["1 · Total", "2 · Total"]
            assert curves[0].color(theme).name() == "#39823c"
    e._move_design(first.id, 1)
    assert e.browser.selected == selected
    assert [c.name for c in e.graphs.plots[Position.TOP_LEFT].curves] == [
        "2 · Total",
        "1 · Total",
    ]
    row = e.browser.rows[first.chamber.id]
    row.setCheckState(0, Qt.CheckState.Unchecked)
    saved = s.project
    s.save(tmp_path / "comparison.lss")
    s.new_project()
    assert s.open_project(tmp_path / "comparison.lss")
    w.enclosure_button.click()
    assert s.project == saved and e.browser.visible == {selected}
    assert e.browser.ink(first.chamber.id).name() == "#39823c"
