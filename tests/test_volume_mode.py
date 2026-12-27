"""Direct volume, dimensional references, and cross-chamber editing."""

import json
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from test_cabinet import REFERENCE
from test_component_properties import wheel
from test_enclosure_ui import window
from test_project_files import _read, _seal, _write

from loudspeakerstudio.application.project_files import PersistenceError
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import DriverDefinition, Project, ThieleSmallParameters
from loudspeakerstudio.models.enclosure import (
    Chamber,
    Enclosures,
    Principle,
    Role,
    VolumeDefinition,
    VolumeMode,
)
from loudspeakerstudio.models.enclosure_inputs import InputState, chamber_inputs
from loudspeakerstudio.models.volume import (
    VolumeIssue,
    adopt_calculated,
    effective_volume,
    switch_volume,
)
from loudspeakerstudio.ui.appearance import DARK, LIGHT

NET = VolumeMode.NET
DIM = VolumeMode.DIMENSIONS
PRECISE = Decimal("0.013456789012345678901234567890123456789")


def test_first_visit_and_adoption() -> None:
    s = ProjectSession()
    uid = s.add_driver()
    # Independent reference in cubic millimetres, including local and extra volumes.
    cabinet = replace(REFERENCE, bracing=0.001, additional=0.000125)
    e = Enclosures().add_variant().set_cabinet(cabinet).assign(uid, Role.DRIVER)
    assert e.chamber
    key = e.chamber.instances[0].id
    e = e.override(key, 0.000625)
    s.edit_enclosure(e, "Start")
    assert e.chamber and e.chamber.volume_mode == DIM
    result = chamber_inputs(e.chamber, s.project)
    assert result.volume_state == InputState.DERIVED
    expected = Decimal(732 * 197 * 302 - 625000 - 1000000 - 125000) / 10**9
    assert result.volume.net_m3 == expected and result.volume.complete
    s.edit_enclosure(switch_volume(s.project, NET), "First visit")
    c = s.project.enclosures.chamber
    assert c and c.volume == VolumeDefinition(NET, expected)
    s.undo()
    assert s.project.enclosures == e
    s.redo()
    assert s.project.enclosures.chamber == c
    s.edit_enclosure(
        switch_volume(s.project, DIM).override(key, 0), "Clear displacement"
    )
    s.edit_enclosure(switch_volume(s.project, NET), "Return")
    previous = s.project
    assert (
        previous.enclosures.chamber and previous.enclosures.chamber.volume == c.volume
    )
    s.edit_enclosure(adopt_calculated(previous), "Adopt")
    changed = s.project.enclosures.chamber
    assert changed and changed.volume == VolumeDefinition(NET, Decimal(".042424608"))
    assert changed.cabinet == cabinet
    s.undo()
    assert s.project == previous
    s.redo()
    assert s.project.enclosures.chamber == changed


@pytest.mark.parametrize("principle", list(Principle))
def test_no_fallback_or_double_subtraction(principle: Principle) -> None:
    s = ProjectSession()
    driver = s.add_driver()
    radiator = s.add_from_library(DriverDefinition(classification="Passive Radiator"))
    e = (
        Enclosures()
        .add_variant()
        .set_cabinet(REFERENCE)
        .configure(principle)
        .assign(driver, Role.DRIVER)
    )
    if principle == Principle.PASSIVE:
        e = e.assign(radiator, Role.RADIATOR).assign(radiator, Role.RADIATOR)
    s.edit_enclosure(e, "Unknown displacement")
    assert e.chamber
    missing = effective_volume(e.chamber, s.project)
    assert VolumeIssue.DRIVER_DISPLACEMENT in missing.issues
    assert (VolumeIssue.PORT_DISPLACEMENT in missing.issues) == (
        principle == Principle.REFLEX
    )
    assert (VolumeIssue.RADIATOR_DISPLACEMENT in missing.issues) == (
        principle == Principle.PASSIVE
    )
    assert (
        not missing.complete
        and missing.valid
        and missing.net_m3 == REFERENCE.geometry().gross
    )
    s.edit_enclosure(switch_volume(s.project, NET), "Switch")
    c = s.project.enclosures.chamber
    assert c and c.volume == VolumeDefinition(NET, missing.net_m3)
    assert effective_volume(c, s.project).issues == ()
    assert adopt_calculated(s.project) == s.project.enclosures
    blank = replace(
        c, cabinet=Chamber("Empty").cabinet, volume=VolumeDefinition(NET, None)
    )
    assert effective_volume(blank, s.project).issues == (VolumeIssue.MISSING_NET,)
    s.edit_enclosure(
        s.project.enclosures.set_cabinet(blank.cabinet), "Remove dimensions"
    )
    with pytest.raises(ValueError):
        adopt_calculated(s.project)
    direct = replace(c, volume=VolumeDefinition(NET, PRECISE))
    for cabinet in (REFERENCE, replace(REFERENCE, bracing=1), Chamber("Empty").cabinet):
        for displacement in (None, 0, 0.4):
            items = tuple(replace(i, displacement_m3=displacement) for i in c.instances)
            result = effective_volume(
                replace(direct, cabinet=cabinet, instances=items), s.project
            )
            assert result.net_m3 == PRECISE and result.mode == NET
            assert result.complete and result.valid and not result.issues


def test_readiness_distinguishes_zero_unknown_conflicts_and_invalid() -> None:
    s = ProjectSession()
    ts = ThieleSmallParameters(le_h=0, xmax_m=0, fs_hz=35)
    uid = s.add_from_library(DriverDefinition(thiele_small=ts))
    pr = s.add_from_library(
        DriverDefinition(classification="Passive Radiator", thiele_small=ts)
    )
    e = (
        Enclosures()
        .add_variant()
        .configure(Principle.PASSIVE)
        .assign(uid, Role.DRIVER)
        .assign(pr, Role.RADIATOR)
    )
    c = e.chamber
    assert c
    data = chamber_inputs(c, s.project)
    assert data.volume_state == InputState.MISSING
    assert VolumeIssue.MISSING_GEOMETRY in data.volume.issues
    active, passive = data.instances
    values = {item.name: item for item in active.parameters}
    assert values["le_h"].explicit_zero and values["le_h"].state == InputState.SPECIFIED
    assert values["qts"].state == InputState.MISSING
    assert values["fs_hz"].value == 35
    assert "le_h" not in {item.name for item in passive.parameters}
    assert (
        len(chamber_inputs(replace(c, principle=Principle.CLOSED), s.project).instances)
        == 1
    )
    conflict = replace(c, instances=(replace(c.instances[0], role=Role.RADIATOR),))
    report = chamber_inputs(conflict, s.project)
    assert not report.instances[0].role_matches and not report.instances[0].parameters
    assert VolumeIssue.ASSIGNMENT_CONFLICT in report.volume.issues
    for cabinet, reason in [
        (replace(REFERENCE, depth=0.01), VolumeIssue.INVALID_GEOMETRY),
        (replace(REFERENCE, crossover=0.1), VolumeIssue.NONPOSITIVE),
    ]:
        invalid = Chamber("Invalid", cabinet=cabinet)
        report = chamber_inputs(invalid, Project())
        assert report.volume_state == InputState.INVALID
        assert report.volume.complete and report.volume.issues == (reason,)
        net = replace(invalid, volume=VolumeDefinition(NET, PRECISE))
        assert chamber_inputs(net, Project()).volume_state == InputState.SPECIFIED


def test_precision_copies_save_as_and_blank_restore(tmp_path: Path) -> None:
    s = ProjectSession()
    e = (
        Enclosures()
        .add_variant()
        .set_cabinet(REFERENCE)
        .set_volume(VolumeDefinition(NET, PRECISE))
    )
    s.edit_enclosure(e, "Volume")
    for _ in range(25):
        for mode in (DIM, NET):
            s.edit_enclosure(switch_volume(s.project, mode), "Toggle")
    assert s.project.enclosures == e
    path = tmp_path / "original.lss"
    s.save(path)
    original = path.read_bytes()
    copy = (
        e.add_variant(duplicate=True)
        .add_chamber(duplicate=True)
        .set_volume(VolumeDefinition(NET, None))
    )
    s.edit_enclosure(copy, "Blank copy")
    s.edit_enclosure(switch_volume(s.project, DIM), "Dimensions")
    dest = tmp_path / "copy.lss"
    saved = s.project
    s.save(dest)
    s.open_project(dest)
    assert s.project == saved and path.read_bytes() == original
    restored = switch_volume(s.project, NET)
    assert (
        restored == copy
        and restored.chamber
        and restored.chamber.volume == VolumeDefinition(NET, None)
    )
    assert restored.variant and e.chamber
    assert restored.variant.chambers[0].volume == e.chamber.volume
    s.open_project(path)
    assert s.project.enclosures == e


@pytest.mark.parametrize(
    "bad",
    [
        "0",
        "-1",
        "NaN",
        "sNaN",
        "Infinity",
        "1E+99999",
        "1E-99999",
        "9" * 65,
        "invalid",
        "1_2",
        True,
        0.25,
        {},
        [],
    ],
)
def test_bad_schema_volume(tmp_path: Path, bad: object) -> None:
    s = ProjectSession()
    s.edit_enclosure(
        Enclosures().add_variant().set_volume(VolumeDefinition(NET, PRECISE)), "Volume"
    )
    path = tmp_path / "bad.lss"
    s.save(path)
    files = _read(path)
    body = json.loads(files["project.json"])
    c = body["enclosures"]["variants"][0]["chambers"][0]
    c["volume"]["manual_m3"] = bad
    _seal(files, body, json.loads(files["references.json"]))
    manifest = json.loads(files["manifest.json"])
    manifest["schema"] = 7
    files["manifest.json"] = json.dumps(manifest).encode()
    _write(path, files)
    old = s.project
    with pytest.raises(PersistenceError):
        s.open_project(path)
    assert s.project is old and not s.modified


def test_native_net_edits(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    w.enclosure_button.click()
    e = w.enclosure
    e.tabs.setCurrentIndex(1)
    e.create_button.click()
    s = w.session
    # First switch of a legacy design without a previous manual value.
    s.edit_enclosure(Enclosures().add_variant().set_cabinet(REFERENCE), "Cabinet")
    controls = e.inputs
    controls.volume_mode.setCurrentIndex(1)
    f = controls.inputs["net_volume"]
    assert (
        f.text() == "43.5"
        and e.manual_view.target.text() == "Target 43.5 L · H × W × D (mm)"
    )
    assert e.manual_view.target.toolTip() == "43.549608 L"
    assert not hasattr(controls, "adopt")
    f.setFocus()
    f.selectAll()
    QTest.keyClicks(f, "12,345678901234567890123456789012345")
    QTest.keyClick(f, Qt.Key.Key_Return)
    assert e.designs.chamber and e.designs.chamber.volume == VolumeDefinition(
        NET, Decimal(".012345678901234567890123456789012345")
    )
    assert e.manual_view.target.toolTip() == "12.3456789012 L"
    for bad in ("0", "-1", "nan", "inf", "1e-500"):
        f.selectAll()
        QTest.keyClicks(f, bad)
        assert e.manual_view.target.text() == "Enter net volume"
        QTest.keyClick(f, Qt.Key.Key_Return)
        assert f.text() == "12.3" and controls.error.isVisible()
    f.selectAll()
    QTest.keyClicks(f, "7.25")
    assert e.manual_view.target.text() == "Target 7.2 L · H × W × D (mm)"
    QTest.keyClick(f, Qt.Key.Key_Return)
    QTest.keyClick(f, Qt.Key.Key_Up)
    assert f.text() == "7.4"
    QTest.keyClick(f, Qt.Key.Key_Down, Qt.KeyboardModifier.ShiftModifier)
    assert f.text() == "6.4"
    QTest.mouseClick(f, Qt.MouseButton.LeftButton)
    wheel(f)
    assert f.text() == "6.4"
    wheel(f, -120, Qt.KeyboardModifier.ShiftModifier)
    assert f.text() == "5.4"
    controls.volume_mode.setCurrentIndex(0)
    controls.volume_mode.setCurrentIndex(1)
    assert f.text() == "5.4"
    f.selectAll()
    QTest.keyClick(f, Qt.Key.Key_Backspace)
    controls.volume_mode.setCurrentIndex(0)
    assert e.view.isVisible() and not e.manual_view.isVisible()
    controls.volume_mode.setCurrentIndex(1)
    assert not f.text() and e.manual_view.target.text() == "Enter net volume"


def test_mixed_volume_layout(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    s = w.session
    s.add_driver()
    s.add_from_library(DriverDefinition(classification="Passive Radiator"))
    e = w.enclosure
    designs = (
        Enclosures()
        .add_variant()
        .configure(Principle.REFLEX)
        .set_volume(VolumeDefinition(NET, PRECISE))
    )
    designs = (
        designs.add_chamber()
        .configure(Principle.PASSIVE)
        .set_volume(VolumeDefinition(NET, Decimal(".02")))
    )
    designs = designs.add_chamber().set_cabinet(REFERENCE)
    s.edit_enclosure(designs, "Mixed modes")
    w.enclosure_button.click()
    e.tabs.setCurrentIndex(1)
    assert designs.variant
    for size, theme in [((820, 600), DARK), ((1440, 900), LIGHT)]:
        w.resize(*size)
        w.apply_theme(theme)
        for i, original in enumerate(designs.variant.chambers):
            e.legacy.setCurrentIndex(i)
            QApplication.processEvents()
            manual = i != 2
            assert e.manual_view.isVisible() == manual and e.view.isVisible() != manual
            assert (
                e.inputs.inputs["net_volume"].isVisible()
                and e.inputs.axis.isVisible() != manual
            )
            assert e.inputs.displacement.isVisible() != manual
            assert e.inputs.mode.isVisible() != manual
            assert e.inputs.volume_mode.currentIndex() == int(manual)
            assert e.radiators.isVisible() == (i == 1)
            assert e.designs.chamber and e.designs.chamber.volume == original.volume
            before = e.designs
            section = e.radiators if i == 1 else e.drivers
            e.assign_existing(s.project.drivers[int(i == 1)].driver_id, section.role)
            assert (
                e.designs.chamber.id == original.id
                and e.designs.chamber.principle == original.principle
            )
            assert e.designs.unassign(e.designs.chamber.instances[-1].id) == before
            if manual:
                assert not e.inputs.displacement.isVisible()
                assert effective_volume(e.designs.chamber, s.project).net_m3 == (
                    PRECISE if i == 0 else Decimal(".02")
                )
                assert (
                    e.manual_view.target.width()
                    >= e.manual_view.target.fontMetrics().horizontalAdvance(
                        e.manual_view.target.text()
                    )
                )
            e.tabs.setCurrentIndex(2)
            assert e.resonances.browser.selected == original.id
            assert e.designs.chamber and e.designs.chamber.id == original.id
            for plot in e.graphs.plots.values():
                if manual or not plot.mode_plot:
                    assert not tuple(plot.samples())
                else:
                    # Clear height, width and depth of the dimensional reference.
                    roots = plot.mode_plot.roots
                    assert len(roots) == 9
                    assert len(tuple(plot.samples())) == 3
                    for group, length, count in (
                        ("Height", 0.732, 6),
                        ("Width", 0.197, 1),
                        ("Depth", 0.302, 2),
                    ):
                        assert [f for f, k in roots if k == group] == pytest.approx(
                            [n * 343.2 / (2 * length) for n in range(1, count + 1)],
                            abs=1e-8,
                            rel=0,
                        )
            assert bool(e.resonances.room) == (not manual)
            e.tabs.setCurrentIndex(1)
