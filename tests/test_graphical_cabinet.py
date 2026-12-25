"""Direct cabinet editing, history, isolation and independent volume references."""

from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox
from pytestqt.qtbot import QtBot
from test_cabinet_tree import cabinet
from test_interactive_cabinet import BOX, example
from test_internal_chambers import variant

from loudspeakerstudio.application.cabinet_edit import propose_internal
from loudspeakerstudio.application.chambers import (
    add_internal,
    change_internal,
    ledger,
    remove_wall,
    split,
    structure,
)
from loudspeakerstudio.application.construction import (
    add_airspace,
    allocation,
    components,
)
from loudspeakerstudio.application.project_files import PersistenceError
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import DriverDefinition, ProjectDriver
from loudspeakerstudio.models.enclosure import (
    Principle,
    Role,
    VolumeDefinition,
    VolumeMode,
)
from loudspeakerstudio.models.ports import Port, Shape
from loudspeakerstudio.persistence._enclosure import (
    decode_enclosures,
    encode_enclosures,
)
from loudspeakerstudio.persistence.project import needs_upgrade
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.cabinet_canvas import Interactive

LEFT = Qt.MouseButton.LeftButton
RIGHT = Qt.MouseButton.RightButton


def point(d: Interactive, x: int, y: int) -> QPoint:
    return (d.frame.topLeft() + QPointF(x, y) * d.scale).toPoint()


def test_split_over_midrange() -> None:
    p = example()
    box = replace(
        BOX, width=0.290, height=1.1, depth=0.335, recess=0.015, thickness=0.019
    )
    s = ProjectSession(replace(p, enclosures=p.enclosures.set_cabinet(box)))
    s.edit_enclosure(add_internal(s.project), "Box")
    i = replace(
        variant(s).internals[0],
        x=145,
        y=291,
        width=196,
        height=196,
        depth=228,
        thickness=19,
    )
    s.edit_enclosure(change_internal(s.project, i), "Midrange")
    s.select_enclosure(i.source, chamber=True)
    before = variant(s)
    with pytest.raises(ValueError, match="intersects"):
        split(s.project, True, position=388)
    assert variant(s) == before
    s.edit_enclosure(split(s.project, True, position=400), "Board")
    current = variant(s)
    w = current.partitions[0]
    assert current.internals == (replace(i, source=w.other),)
    layout = structure(current)
    assert layout.envelopes == structure(before).envelopes
    assert layout.boards[w.id].gross == Decimal(252 * 297 * 19) / 10**9
    assert (
        ledger(s.project, current)[w.other].gross
        == Decimal((400 - 19) * 252 * 297 - 196 * 196 * 228) / 10**9
    )
    assert current.mounts == before.mounts
    assert allocation(s.project, current).remaining == 0
    s.edit_enclosure(remove_wall(s.project, w), "Merge")
    assert variant(s).internals == before.internals
    assert ledger(s.project, variant(s)) == ledger(p, before)
    s.undo()
    assert variant(s) == current
    s.redo()
    assert allocation(s.project, variant(s)).remaining == 0


def test_driver_fit_and_target() -> None:
    p = example()
    s = ProjectSession(p)
    unit = components(p, variant(s), BOX)[0]
    proposed = propose_internal(p, BOX, "front", 120, 250, None, unit, False, 4)
    s.edit_enclosure(proposed, "Enclose")
    v = variant(s)
    i = v.internals[0]
    assert i.full_width and (i.width, i.height, i.depth) == (200, 200, 140)
    assert v.chamber and v.chamber.drivers[0].id == unit.id
    assert (
        ledger(s.project, v)[i.other].net == Decimal(200 * 160 * 120 - 500000) / 10**9
    )
    assert (
        ledger(s.project, v)[i.source].net
        == Decimal(200 * 450 * 280 - 200 * 200 * 140) / 10**9
    )
    assert allocation(s.project, v).remaining == 0
    s.undo()
    assert s.project == p
    d = add_airspace(p).set_volume(VolumeDefinition(VolumeMode.NET, Decimal(".00144")))
    assert d.variant
    main, other = d.variant.chambers
    before = replace(p, enclosures=d.select_chamber(main.id))
    sized = propose_internal(before, BOX, "rear", 120, 250, other.id, None, False, 0)
    assert sized.variant and sized.chamber and sized.chamber.id == other.id
    # 100 x 150 outside, two pairs of 20 mm sides, one 20 mm cap.
    assert sized.variant.internals[0].depth == 238
    assert (
        ledger(before, sized.variant)[other.id].net == Decimal(60 * 110 * 218) / 10**9
    )


@pytest.mark.parametrize("dark", [False, True])
def test_one_shot(qtbot: QtBot, tmp_path: Path, dark: bool) -> None:
    panel = cabinet(qtbot, tmp_path / "edit.lss", example())
    e = panel.owner
    e.apply_theme(DARK if dark else LIGHT)
    d = e.view.drawing
    t = panel.tools
    s = e.session
    before = s.project
    assert panel.cabinet and panel.tree.currentItem() is panel.cabinet
    assert not t.trash.isEnabled() and t.isVisible() and panel.add.isHidden()
    assert t.percent.text() == "100%"
    QTest.mouseClick(t.buttons["partition"], LEFT)
    QTest.mouseMove(d, point(d, 120, 110))
    draft = t.draft
    assert draft and draft.result and draft.geometry and not draft.error
    assert "200 × 280 × 20 mm" in draft.label
    QTest.mouseClick(d, RIGHT, pos=point(d, 120, 110))
    assert draft.rotated and draft.error and not draft.result
    QTest.mouseClick(d, LEFT, pos=point(d, 120, 110))
    assert t.active and s.project is before
    QTest.keyClick(d, Qt.Key.Key_Escape)
    assert not t.active and not s.history.past and s.project is before
    t.buttons["inner"].click()
    t.buttons["partition"].click()
    assert t.active and not t.buttons["inner"].isChecked()
    t.plus.click()
    QApplication.processEvents()
    assert t.percent.text() == "120%" and t.active
    QTest.mousePress(d, Qt.MouseButton.MiddleButton, pos=QPoint(15, 15))
    QTest.mouseMove(d, QPoint(28, 32))
    QTest.mouseRelease(d, Qt.MouseButton.MiddleButton, pos=QPoint(28, 32))
    QApplication.processEvents()
    assert not d.pan.isNull()
    where = point(d, 120, 110)
    QTest.mouseMove(d, where)
    QApplication.processEvents()
    expected = round((where.y() - d.frame.top()) / d.scale)
    QTest.mouseClick(d, LEFT, pos=where)
    w = variant(s).partitions[0]
    assert w.position == expected and panel.scene.uid == w.id
    assert not t.active and len(s.history.past) == 1
    assert not e.inputs.expand.isVisible() and panel.structures.editor.isVisible()
    QTest.keyClick(d, Qt.Key.Key_Down, Qt.KeyboardModifier.ShiftModifier)
    assert variant(s).partitions[0].position == expected + 10
    QTest.keyClick(d, Qt.Key.Key_Delete)
    assert not variant(s).partitions and len(variant(s).chambers) == 1
    assert not variant(s).shell and panel.tree.currentItem() is panel.cabinet
    assert e.view.values[3].text() == "1"
    s.undo()
    assert variant(s).partitions
    s.undo()
    s.undo()
    assert s.project == before
    t.fit.click()
    assert d.zoom == 1 and d.pan.isNull()
    t.buttons["partition"].click()
    e.tabs.setCurrentIndex(0)
    assert not t.active
    e.tabs.setCurrentIndex(1)
    assert panel.tree.currentItem() is panel.cabinet


def test_driver_and_library(qtbot: QtBot, tmp_path: Path) -> None:
    panel = cabinet(qtbot, tmp_path / "driver.lss", example())
    e = panel.owner
    t = panel.tools
    s = e.session
    d = e.view.drawing
    before = s.project
    original = panel.scene.parts[0]
    assert original.driver
    t.buttons["driver"].click()
    t.menu.actions()[0].trigger()
    t.menu.close()
    assert t.active
    QTest.mouseClick(d, RIGHT, pos=point(d, 120, 90))
    assert t.draft and not t.draft.rotated
    QTest.mouseClick(d, LEFT, pos=point(d, 120, 410))
    assert t.draft.error
    QTest.mouseClick(e.view.rear, LEFT, pos=point(e.view.rear, 120, 160))
    assert len(panel.scene.parts) == 2 and len(s.project.drivers) == 1
    assert (
        panel.scene.parts[0] == original and panel.scene.uid == panel.scene.parts[1].id
    )
    assert not e.inputs.expand.isVisible() and panel.details.isVisible()
    assert not e.kind_row.isVisible() and e.inputs.deductions.isVisible()
    field = panel.axes[0]
    field.setFocus()
    field.selectAll()
    QTest.keyClick(field, Qt.Key.Key_Backspace)
    assert len(panel.scene.parts) == 2
    QTest.keyClick(field, Qt.Key.Key_Escape)
    QTest.keyClick(d, Qt.Key.Key_Backspace)
    assert panel.scene.parts == [original] and s.project.drivers == before.drivers
    s.undo()
    s.undo()
    assert s.project == before
    model = DriverDefinition(model="Sealed")
    for cancel in (True, False):
        t.choosing = True
        assert e.create_copy(model, Role.DRIVER, "Add", from_library=True, back=True)
        assert s.project is before and not s.library_sources
        if cancel:
            QTest.keyClick(d, Qt.Key.Key_Escape)
            assert not t.active and not s.history.past
    QTest.mouseClick(d, LEFT, pos=point(d, 120, 65))
    uid = panel.scene.parts[-1].driver
    assert uid and s.library_sources[uid] == model.definition_id
    assert len(s.history.past) == 1 and len(s.project.drivers) == 2
    QTest.mouseClick(d, LEFT, pos=QPoint(7, 7))
    assert not t.trash.isEnabled() and panel.tree.currentItem() is panel.cabinet
    s.undo()
    assert s.project == before


def test_slot(qtbot: QtBot, tmp_path: Path) -> None:
    p = example()
    d = p.enclosures.configure(Principle.REFLEX)
    c = d.chamber
    assert c
    port = Port(
        shape=Shape.RECT, width_m=0.060, height_m=0.020, wall_m=0.002, length_m=0.085
    )
    d = d.set_tuning(replace(c, port=port)).configure(Principle.CLOSED)
    panel = cabinet(qtbot, tmp_path / "port.lss", replace(p, enclosures=d))
    e = panel.owner
    t = panel.tools
    s = e.session
    front = e.view.drawing
    t.port()
    pt = point(front, 120, 70)
    QTest.mouseClick(front, RIGHT, pos=pt)
    QTest.mouseClick(front, LEFT, pos=pt)
    part = panel.scene.parts[-1]
    assert part.mount.rotated and (part.width, part.height) == (24, 64)
    assert panel.scene.uid == part.id and e.tuning.hardware.isVisible()
    assert e.tuning.advanced.isHidden() and not e.inputs.dimensions.isVisible()
    assert needs_upgrade(tmp_path / "port.lss", s.project)
    encoded = encode_enclosures(s.project.enclosures)
    with pytest.raises(PersistenceError):
        decode_enclosures(encoded, 12)
    mount = next(
        record
        for record in encoded["variants"][0]["physical"]["mounts"]
        if "rotated" in record
    )
    with pytest.raises(PersistenceError):
        decode_enclosures(encoded, 13)
    mount["rotated"] = 1
    with pytest.raises(ValueError, match="rotation"):
        decode_enclosures(encoded, 14)
    path = tmp_path / "rotated.lss"
    s.save(path)
    clone = ProjectSession()
    assert clone.open_project(path)
    assert clone.project == s.project
    t.port()
    QTest.mouseClick(front, LEFT, pos=point(front, 120, 390))
    assert len(panel.scene.parts) == 3
    panel.select(part.id)
    t.trash.click()
    assert len(panel.scene.parts) == 2 and panel.scene.parts[-1].mount.y > 380
    panel.select(panel.scene.parts[-1].id)
    with patch.object(
        QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes
    ):
        t.trash.click()
    assert len(panel.scene.parts) == 1
    s.undo()
    s.undo()
    s.undo()
    assert s.project == clone.project


def test_radiator_and_inner(qtbot: QtBot, tmp_path: Path) -> None:
    pm = ProjectDriver(
        name="Test PR", definition=DriverDefinition(classification="Passive Radiator")
    )
    p = example().add_driver(pm)
    panel = cabinet(
        qtbot,
        tmp_path / "rad.lss",
        replace(p, enclosures=p.enclosures.configure(Principle.PASSIVE)),
    )
    t = panel.tools
    s = panel.owner.session
    d = panel.owner.view.drawing
    assert t.driver(pm.driver_id, Role.RADIATOR, False)
    QTest.mouseClick(d, LEFT, pos=point(d, 120, 60))
    assert panel.scene.parts[-1].radiator
    assert panel.owner.tuning.hardware.isVisible()
    t.trash.click()
    assert len(panel.scene.parts) == 1 and len(s.project.drivers) == 2
    t.buttons["inner"].click()
    QTest.mouseClick(d, LEFT, pos=point(d, 120, 392))
    v = variant(s)
    assert v.internals and panel.structures.inner.isVisible()
    inner = v.internals[0]
    assert panel.tree.currentItem() == panel.roots[inner.other]
    assert panel.roots[inner.other].parent() == panel.cabinet
    t.trash.click()
    assert not variant(s).internals and len(variant(s).chambers) == 1
    assert not panel.roots
    s.undo()
    assert variant(s) == v


def test_context_and_occupied_chamber(qtbot: QtBot, tmp_path: Path) -> None:
    panel = cabinet(qtbot, tmp_path / "occupied.lss", example())
    t = panel.tools
    s = panel.owner.session
    d = panel.owner.view.drawing
    original = panel.scene.parts[0]
    QTest.mouseClick(d, RIGHT, pos=d.centre(original.mount).toPoint())
    assert panel.scene.uid == original.id and any(
        a.text() == "Delete" for a in t.menu.actions()
    )
    t.menu.close()
    t.buttons["inner"].click()
    choice = next(a for a in t.menu.actions() if a.text() == "Enclose selected driver")
    choice.trigger()
    t.menu.close()
    QTest.mouseClick(d, LEFT, pos=d.centre(original.mount).toPoint())
    before = variant(s)
    box = before.internals[0]
    assert (
        panel.scene.room == box.other and panel.scene.parts[0].mount == original.mount
    )
    assert panel.items[original.id].parent() == panel.roots[box.other]
    row = panel.tree.visualItemRect(panel.roots[box.other])
    QTest.mouseClick(panel.tree.viewport(), RIGHT, pos=row.center())
    assert any(a.text() == "Remove construction" for a in t.menu.actions())
    t.menu.close()
    t.trash.click()
    assert len(variant(s).chambers) == 1
    assert not variant(s).internals and panel.scene.parts[0].id == original.id
    assert panel.tree.currentItem() is panel.cabinet
    s.undo()
    assert variant(s) == before
    s.undo()
    assert not variant(s).internals
    t.buttons["port"].click()
    assert (
        t.active
        and s.project.enclosures.chamber
        and s.project.enclosures.chamber.principle == Principle.CLOSED
    )
    t.cancel()
    assert not s.history.past


def test_library_placement(qtbot: QtBot, tmp_path: Path) -> None:
    from test_enclosure_ui import window

    from loudspeakerstudio.models.enclosure import Enclosures
    from loudspeakerstudio.persistence.library import Library

    db = Library(tmp_path / "test.db")
    definition = DriverDefinition(model="Test model")
    db.save(definition)
    w = window(qtbot, tmp_path)
    w.enclosure_button.click()
    e = w.enclosure
    e.tabs.setCurrentIndex(1)
    s = w.session
    s.edit_enclosure(Enclosures().add_variant().set_cabinet(BOX), "Empty")
    QApplication.processEvents()
    start = s.project
    t = e.components.tools
    for action, y in enumerate((0, 120, 350)):
        t.buttons["driver"].click()
        choose = next(a for a in t.menu.actions() if a.text() == "From Library…")
        t.menu.close()
        choose.trigger()
        assert w.library and w.pages.currentWidget() is w.library
        w.library.add.click()
        QApplication.processEvents()
        assert w.pages.currentWidget() is e and t.active
        d = e.view.drawing
        if not action:
            QTest.keyClick(d, Qt.Key.Key_Escape)
            assert not t.active and s.project is start and not s.library_sources
        else:
            QTest.mouseClick(d, LEFT, pos=point(d, 120, y))
            assert not t.active
            assert (
                len(s.project.drivers) == 1 and len(e.components.scene.parts) == action
            )
            assert (
                s.library_sources[s.project.drivers[0].driver_id]
                == definition.definition_id
            )
    s.undo()
    s.undo()
    assert s.project == start and db.load(db.entries()[0]) == definition
