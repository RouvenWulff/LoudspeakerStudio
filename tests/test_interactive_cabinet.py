"""Physical edits must stay separate from the acoustic source and network."""

import json
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
from zipfile import ZipFile

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from test_enclosure_ui import window
from test_extension import setup as linked

from loudspeakerstudio.application.construction import (
    add_airspace,
    allocation,
    components,
    remove_airspace,
)
from loudspeakerstudio.application.extension import TerminalResponses, target
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import DriverDefinition, Project, ProjectDriver
from loudspeakerstudio.models.cabinet import Cabinet
from loudspeakerstudio.models.enclosure import (
    Enclosures,
    Mount,
    Principle,
    Role,
    SealedTuning,
    VolumeDefinition,
    VolumeMode,
    opening,
)
from loudspeakerstudio.models.mounting import Part, check_part, overlap, xyz
from loudspeakerstudio.models.specifications import Specifications
from loudspeakerstudio.models.volume import effective_volume
from loudspeakerstudio.persistence.project import needs_upgrade
from loudspeakerstudio.ui.appearance import DARK, LIGHT

BOX = Cabinet(
    width=0.24,
    height=0.5,
    depth=0.32,
    thickness=0.02,
    recess=0.01,
    bracing=0.0,
    additional=0.0,
    crossover=0.0,
)


def example() -> Project:
    driver = ProjectDriver(
        name="Test",
        definition=DriverDefinition(
            specifications=Specifications(
                diameter_m=0.16, cutout_m=0.14, depth_m=0.09, displacement_m3=0.0005
            )
        ),
    )
    designs = (
        Enclosures()
        .add_variant()
        .set_cabinet(BOX)
        .assign(driver.driver_id, Role.DRIVER)
    )
    return Project(drivers=(driver,), enclosures=designs)


@pytest.mark.parametrize(
    ("face", "point"),
    [
        ("front", (40, 80, 10)),
        ("rear", (200, 80, 310)),
        ("top", (40, 10, 240)),
        ("bottom", (40, 480, 80)),
        ("left", (10, 80, 280)),
        ("right", (230, 80, 40)),
    ],
)
def test_world(face: str, point: tuple[int, int, int]) -> None:
    assert xyz(BOX, Mount(uuid4(), face, 40, 80), 10) == point


def test_mechanical_checks() -> None:
    p = example()
    v = p.enclosures.variant
    assert v
    (a,) = components(p, v, BOX)
    assert a.mount.x == 120 and not check_part(BOX, a, []).text
    b = replace(a, mount=Mount(uuid4(), "front", 130, 250))
    assert overlap(a, b) and overlap(a, b, holes=True)
    assert len(check_part(BOX, a, [b]).collisions) == 2
    slot = Part(
        Mount(uuid4(), "front", 120, 345),
        "Slot",
        a.chamber,
        None,
        100,
        30,
        100,
        30,
        301,
        False,
    )
    assert not overlap(a, slot)
    assert "Insufficient" in check_part(BOX, slot, [a]).text
    corner = replace(slot, mount=replace(slot.mount, x=40, y=40))
    assert "Outside" in check_part(BOX, corner, []).text
    assert "adjacent" in check_part(BOX, corner, []).text
    assert "Outside" in check_part(replace(BOX, width=0.15), a, []).text
    unknown = replace(a, depth=None)
    status = check_part(BOX, unknown, [])
    assert status.uncertain and not status.collisions
    rear = replace(slot, mount=Mount(uuid4(), "rear", 120, 345))
    assert "Port paths" in check_part(BOX, slot, [rear]).text
    with pytest.raises(ValueError):
        Mount(a.id, "inside", 1, 1)
    with pytest.raises(ValueError):
        Mount(a.id, "left", True, 1)
    with pytest.raises(ValueError):
        p.enclosures.place(replace(a.mount, id=uuid4()))


def test_shared_and_duplicate(tmp_path: Path) -> None:
    s = ProjectSession(example())
    d = s.project.enclosures
    path = tmp_path / "cabinet.lss"
    s.save(path)
    with ZipFile(path) as z:
        assert json.loads(z.read("manifest.json"))["schema"] == 7
    assert s.open_project(path)
    c = d.chamber
    assert c
    ident = c.drivers[0].driver_id
    m = Mount(c.drivers[0].id, "front", 120, 285)
    s.edit_enclosure(d.place(m).sealed_back(ident), "Mount")
    assert needs_upgrade(path, s.project)
    assert effective_volume(c, s.project).net_m3 == Decimal("0.0242")
    s.edit_enclosure(add_airspace(s.project), "Share")
    shared = s.project.enclosures
    v = shared.variant
    assert v and v.shell == BOX and v.chambers[0].id == c.id
    assert effective_volume(v.chambers[0], s.project).net_m3 == Decimal("0.0242")
    assert v.chambers[1].volume_mode == VolumeMode.NET
    assert remove_airspace(s.project).variant
    s.edit_enclosure(
        shared.set_volume(VolumeDefinition(VolumeMode.NET, Decimal(".005"))).assign(
            ident, Role.DRIVER
        ),
        "Add mid",
    )
    v = s.project.enclosures.variant
    assert v
    totals = allocation(s.project, v)
    assert totals.available == Decimal("0.0252") and totals.assigned == Decimal(
        "0.0292"
    )
    assert totals.occupied == Decimal("0.0015") and totals.remaining == Decimal(
        "-0.0055"
    )
    s.edit_enclosure(s.project.enclosures.add_variant(duplicate=True), "Duplicate")
    dup = s.project.enclosures.variant
    assert dup and dup != v and dup.mounts[0].id != m.id and dup.mounts[0].y == 285
    assert dup.independent[0].id != v.independent[0].id
    assert dup.driver_ids == v.driver_ids and len(s.project.drivers) == 1
    s.edit_enclosure(
        s.project.enclosures.set_cabinet(replace(BOX, height=0.7)), "Resize"
    )
    saved = s.project
    assert saved.enclosures.variants[0] == v
    s.undo()
    s.undo()
    assert s.project.enclosures.variant == v
    s.redo()
    s.redo()
    assert s.project == saved
    s.save(path)
    with ZipFile(path) as z:
        assert json.loads(z.read("manifest.json"))["schema"] == 10
    original = path.read_bytes()
    assert s.open_project(path) and s.geometry_original == path
    assert all(
        len(item.chambers) == 1
        and not item.shell
        and len(item.chambers[0].drivers) == 2
        for item in s.project.enclosures.variants
    )
    with pytest.raises(OSError):
        s.save(path)
    assert path.read_bytes() == original
    assert s.project.drivers == saved.drivers
    with pytest.raises(ValueError):
        s.project.remove_driver(ident)


def test_port_and_terminal_identity(tmp_path: Path) -> None:
    s, uid, link, _ = linked(Principle.REFLEX)
    s.set_extension(uid, link)
    terminal = TerminalResponses()
    before = terminal.get(s.project, link)
    c = target(s.project, link)
    assert c
    m = Mount(opening(c.id, 0), "rear", 120, 300)
    s.edit_enclosure(s.project.enclosures.place(m), "Move")
    assert terminal.get(s.project, link) is before and target(s.project, link) == c
    s.edit_enclosure(s.project.enclosures.add_variant(duplicate=True), "Copy")
    v = s.project.enclosures.variant
    assert v and v.mounts[0].id == opening(v.chambers[0].id, 0)
    path = tmp_path / "link.lss"
    s.save(path)
    assert s.open_project(path)
    assert terminal.get(s.project, link) is before
    assert target(s.project, link) == c


def test_manipulation(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    w.resize(1366, 768)
    if QApplication.platformName() == "cocoa":
        w.raise_()
        w.activateWindow()
        qtbot.waitUntil(w.isActiveWindow)
    path = tmp_path / "cabinet.lss"
    ProjectSession(example()).save(path)
    s = w.session
    assert s.open_project(path)
    w.enclosure_button.click()
    e = w.enclosure
    e.tabs.setCurrentIndex(1)
    panel = e.components
    scene = panel.scene
    assert len(scene.parts) == 1 and not panel.roots
    for theme in (LIGHT, DARK):
        e.apply_theme(theme)
        for i in range(8):
            e.view.views.setCurrentIndex(i)
            QApplication.processEvents()
            assert e.view.drawing.scale > 0
    e.view.views.setCurrentIndex(1)
    QApplication.processEvents()
    d = e.view.drawing
    pt = d.centre(scene.parts[0].mount).toPoint()
    start = s.project
    left = Qt.MouseButton.LeftButton
    with patch("loudspeakerstudio.ui.enclosure.response", side_effect=AssertionError):
        QTest.mousePress(d, left, pos=pt)
        QTest.mouseMove(d, pt + QPoint(2, 26))
        assert scene.pending and scene.pending.x == 120 and d.guides
        QTest.keyClick(d, Qt.Key.Key_Escape)
        QTest.mouseRelease(d, left, pos=pt)
        assert not scene.pending and s.project is start
        QTest.mousePress(d, left, pos=pt)
        for i in range(1, 21):
            QTest.mouseMove(d, pt + QPoint(2, i))
        assert s.project is start
        QTest.mouseRelease(d, left, pos=pt + QPoint(2, 20))
        assert len(s.history.past) == 1 and panel.axes[1].value() > 250
        s.undo()
        assert s.project == start
        s.redo()
        QTest.keyClick(d, Qt.Key.Key_Left)
        assert panel.axes[0].value() == 119
        field = panel.axes[0]
        field.setFocus()
        field.selectAll()
        QTest.keyClicks(field, "105")
        QTest.keyClick(field, Qt.Key.Key_Return)
        assert field.hasFocus() and scene.parts[0].mount.x == 105
        wheel = QWheelEvent(
            QPointF(15, 10),
            QPointF(),
            QPoint(),
            QPoint(0, 120),
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
            Qt.ScrollPhase.ScrollUpdate,
            False,
        )
        QApplication.sendEvent(field, wheel)
        assert field.hasFocus() and scene.parts[0].mount.x == 106
        panel.center(0)
        assert scene.parts[0].mount.x == 120
        panel.face.setCurrentIndex(1)
        assert d.face == "rear" and scene.parts[0].mount.face == "rear"
        QApplication.sendEvent(d, wheel)
        assert d.zoom > 1
        QTest.mousePress(d, left, pos=QPoint(10, 10))
        QTest.mouseMove(d, QPoint(40, 20))
        QTest.mouseRelease(d, left, pos=QPoint(40, 20))
        assert not d.pan.isNull() and scene.uid == scene.parts[0].id
        QTest.mouseClick(d, left, pos=QPoint(10, 10))
        assert scene.uid is None and panel.details.isHidden()
        e.view.fit.click()
        assert d.pan.isNull() and d.zoom == 1
    panel.actions_for_selection()
    assert all(a.text() != "Add chamber" for a in panel.menu.actions())
    s.edit_enclosure(add_airspace(s.project), "Legacy allocation")
    assert e.designs.chamber
    panel.select(e.designs.chamber.id)
    assert len(panel.roots) == 1 and panel.cabinet and e.legacy.currentIndex() == 1
    root = panel.tree.topLevelItem(0)
    assert root
    panel.tree.setCurrentItem(root)
    assert e.designs.variant
    assert (
        e.legacy.currentIndex() == 0
        and e.designs.chamber == e.designs.variant.chambers[0]
    )
    panel.actions_for_selection()
    panel.menu.actions()[0].trigger()
    assert len(scene.parts) == 2 and len(s.project.drivers) == 1
    assert scene.parts[0].mount.face == "rear"
    for tab in (0, 2, 1):
        e.tabs.setCurrentIndex(tab)
    w.drivers_button.click()
    w.enclosure_button.click()
    assert len(scene.parts) == 2 and scene.parts[0].mount.face == "rear"
    s.undo()
    panel.actions_for_selection()
    before = s.project
    assert e.create_copy(
        DriverDefinition(model="Sealed"),
        Role.DRIVER,
        "Add",
        from_library=True,
        back=True,
    )
    back = scene.parts[-1]
    assert back.chamber is None and back.driver
    assert len(s.project.drivers) == 2
    panel.select(back.id)
    panel.remove.click()
    assert len(s.project.drivers) == 2 and len(scene.parts) == 1
    s.undo()
    s.undo()
    assert s.project == before
    s.redo()
    e.tabs.setCurrentIndex(0)
    assert not e.batch.isVisible() and e.empty.isVisible()
    e.tabs.setCurrentIndex(1)
    assert e.batch.isHidden()


def test_fixed_shell(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    s = w.session
    p = example()
    designs = p.enclosures.set_volume(
        VolumeDefinition(VolumeMode.DIMENSIONS, None)
    ).set_sealed(SealedTuning(target=True))
    path = tmp_path / "linked.lss"
    ProjectSession(replace(p, enclosures=designs)).save(path)
    assert s.open_project(path)
    w.enclosure_button.click()
    e = w.enclosure
    e.tabs.setCurrentIndex(1)
    assert e.designs.chamber and e.designs.chamber.linked
    e.components.actions_for_selection()
    e.components.menu.actions()[0].trigger()
    c = e.designs.chamber
    assert c and c.cabinet == BOX and len(c.drivers) == 2 and not c.linked
    s.undo()
    assert e.designs == designs


def test_shared_rectangle(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    s = w.session
    uid = s.add_driver()
    s.edit_enclosure(
        Enclosures().add_variant().set_cabinet(BOX).assign(uid, Role.DRIVER), "Add"
    )
    w.enclosure_button.click()
    e = w.enclosure
    e.tabs.setCurrentIndex(1)
    panel = e.components
    panel.select(panel.scene.parts[0].id)
    panel.mechanical.click()
    QApplication.processEvents()
    editor = w.drivers.editor
    assert editor.driver_id == uid and editor.fields["diameter_m"].isVisible()
    editor.rectangle.click()
    assert editor.fields["frame_width"].isVisible()
    for key, text in (
        ("frame_width", "120"),
        ("frame_height", "80"),
        ("opening_width", "92"),
        ("opening_height", "62"),
    ):
        s.edit_driver_field(uid, key, text)
    with pytest.raises(ValueError):
        s.edit_driver_field(uid, "diameter_m", "180")
    with pytest.raises(ValueError):
        s.edit_driver_field(uid, "opening_width", "90.5")
    path = tmp_path / "rect.lss"
    s.save(path)
    assert s.open_project(path)
    v = s.project.enclosures.variant
    assert v
    (part,) = components(s.project, v, BOX)
    assert not part.round and part.rectangular_cut
    assert (part.width, part.height, part.cut, part.cut_height) == (120, 80, 92, 62)
