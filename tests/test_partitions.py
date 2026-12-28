"""Independent dimensional examples and native interaction for cabinet cuts."""

import json
from dataclasses import asdict, replace
from decimal import Decimal
from math import pi
from pathlib import Path
from zipfile import ZipFile

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenu
from pytestqt.qtbot import QtBot
from test_enclosure_ui import window
from test_extension import setup as linked
from test_interactive_cabinet import BOX, example

from loudspeakerstudio.application.chambers import (
    change_wall,
    fit_room,
    ledger,
    remove_wall,
    split,
    structure,
)
from loudspeakerstudio.application.construction import add_airspace, components
from loudspeakerstudio.application.extension import TerminalResponses, target
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models.cabinet import Cabinet
from loudspeakerstudio.models.enclosure import (
    Mount,
    Principle,
    VolumeDefinition,
    VolumeMode,
    opening,
)
from loudspeakerstudio.models.mounting import check_part, check_room
from loudspeakerstudio.models.partitions import interior
from loudspeakerstudio.models.ports import Port, Shape
from loudspeakerstudio.ui.cabinet_inputs import NET


def test_recess() -> None:
    box = Cabinet(width=0.244, height=0.571, depth=0.316, thickness=0.019, recess=0.020)
    assert interior(box).gross == box.geometry().gross == Decimal("0.029378484")
    assert interior(box).bottom == 532
    # Clear cross section is 206 × 513 mm. Extra 20 mm of skirt stays outside.
    assert 206 * 513 * 278 == 29378484


def test_nested(tmp_path: Path) -> None:
    s = ProjectSession(example())
    d = s.project.enclosures
    s.edit_enclosure(
        d.set_cabinet(
            replace(BOX, top=0.018, bottom=0.022, rear=0.030, crossover=0.0001)
        ),
        "Set",
    )
    s.edit_enclosure(add_airspace(s.project), "Allocation")
    v = s.project.enclosures.variant
    assert v
    source, mid = v.chambers
    s.select_enclosure(source.id, chamber=True)
    s.edit_enclosure(split(s.project, True, mid.id), "Divide")
    v = s.project.enclosures.variant
    assert v and len(v.chambers) == 2
    s.edit_enclosure(
        change_wall(s.project, replace(v.partitions[0], position=168, thickness=16)),
        "Move",
    )
    s.edit_enclosure(split(s.project, False), "Split lower")
    v = s.project.enclosures.variant
    assert v and v.shell
    layout = structure(v)
    # Inner dimensions 200 × 450 × 270. Lower bay starts at 184, ends at 468.
    assert layout.cells[mid.id].gross == Decimal("0.0081")
    assert layout.cells[source.id].gross == Decimal("0.0069012")
    assert sum(b.gross for b in layout.boards.values()) == Decimal("0.0023976")
    assert sum(
        a.gross for a in (*layout.cells.values(), *layout.boards.values())
    ) == Decimal(".0243")
    assert ledger(s.project, v)[source.id].net == Decimal(".0063012")
    assert len(layout.adjacent(source.id)) == 2
    assert len(layout.adjacent(mid.id)) == 1
    with pytest.raises(ValueError):
        fit_room(s.project, Decimal(".005"), None)
    with pytest.raises(ValueError):
        change_wall(s.project, replace(v.partitions[1], position=20))
    with pytest.raises(ValueError):
        fit_room(s.project, Decimal("1"), v.partitions[1].id)
    s.edit_enclosure(fit_room(s.project, Decimal(".005"), v.partitions[1].id), "Fit")
    fitted = s.project.enclosures.variant
    assert fitted and fitted.shell == v.shell
    assert fitted.partitions[1].position == 127
    assert ledger(s.project, fitted)[source.id].net == Decimal("0.00499764")
    s.undo()
    assert s.project.enclosures.variant == v
    s.redo()
    assert s.project.enclosures.variant == fitted
    s.edit_enclosure(s.project.enclosures.add_variant(duplicate=True), "Copy")
    copy = s.project.enclosures.variant
    assert (
        copy and copy.shell == v.shell and copy.partitions[0].id != v.partitions[0].id
    )
    assert set(structure(copy).cells).isdisjoint(layout.cells)
    path = tmp_path / "nested.lss"
    saved = s.project
    s.save(path)
    with ZipFile(path) as z:
        assert json.loads(z.read("manifest.json"))["schema"] == 11
    assert s.open_project(path) and s.project == saved
    s.edit_enclosure(remove_wall(s.project, copy.partitions[0]), "Remove")
    result = s.project.enclosures.variant
    assert result and len(result.chambers) == 2 and len(result.partitions) == 1
    assert result.chambers[0].drivers == copy.chambers[0].drivers


@pytest.mark.parametrize("slot", [False, True])
def test_duct(slot: bool) -> None:
    s = ProjectSession(example())
    d = s.project.enclosures.set_cabinet(replace(BOX, rear=0.03)).configure(
        Principle.REFLEX
    )
    c = d.chamber
    assert c
    port = Port(
        diameter_m=0.04,
        wall_m=0.002,
        length_m=0.14,
        width_m=0.065,
        height_m=0.035,
        shape=Shape.RECT if slot else Shape.ROUND,
    )
    d = d.set_tuning(replace(c, port=port)).place(
        Mount(opening(c.id, 0), "rear", 120, 240)
    )
    s.edit_enclosure(d, "Port")
    s.edit_enclosure(split(s.project, True), "Divide")
    v = s.project.enclosures.variant
    assert v and v.shell
    parts = components(s.project, v, v.shell)
    a = ledger(s.project, v)[c.id]
    area = 0.069 * 0.039 if slot else pi * 0.022**2
    assert float(a.ducts) == pytest.approx(0.110 * area, abs=1e-14)
    for p in parts:
        status = check_room(v.shell, p, structure(v), check_part(v.shell, p, parts))
        assert "Opening intersects partition" in status.collisions
    s.edit_enclosure(fit_room(s.project, Decimal(".011"), None), "Fit")
    v = s.project.enclosures.variant
    assert v
    net = ledger(s.project, v)[c.id].net
    assert net and abs(net - Decimal(".011")) <= Decimal(".000027")


def wheel(n: int) -> QWheelEvent:
    return QWheelEvent(
        QPointF(90, 120),
        QPointF(),
        QPoint(),
        QPoint(0, n * 120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.ScrollUpdate,
        False,
    )


def test_native(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    w.resize(1366, 768)
    path = tmp_path / "box.lss"
    ProjectSession(example()).save(path)
    s = w.session
    assert s.open_project(path)
    w.enclosure_button.click()
    e = w.enclosure
    e.tabs.setCurrentIndex(1)
    panel = e.components
    view = e.view
    d = view.drawing
    left = Qt.MouseButton.LeftButton
    QApplication.processEvents()
    assert e.design_box.currentText() == "Variant 1"
    QTest.mousePress(d, left, pos=QPoint(6, 6))
    QTest.mouseMove(d, QPoint(40, 40))
    QTest.mouseRelease(d, left, pos=QPoint(40, 40))
    assert d.pan.isNull()
    QApplication.sendEvent(view.side, wheel(-1))
    assert d.zoom == 1
    QApplication.sendEvent(view.side, wheel(1))
    QApplication.processEvents()
    assert d.zoom == view.side.zoom == view.rear.zoom > 1
    assert d.scale == pytest.approx(view.side.scale)
    assert d.pan == view.side.pan == view.rear.pan
    previous = QPointF(d.pan)
    panel.actions_for_selection()
    add = next(a.menu() for a in panel.menu.actions() if a.text() == "Add partition")
    assert isinstance(add, QMenu)
    add.actions()[0].trigger()
    QApplication.processEvents()
    v = e.designs.variant
    assert v and len(v.partitions) == 1 and not e.legacy.isVisible()
    assert panel.structures.editor.isVisible()
    assert d.pan == previous
    w0 = v.partitions[0]
    assert not e.inputs.expand.isVisible()
    panel.select(None)
    assert e.inputs.expand.isVisible() and not e.kind_row.isVisible()
    tree_y = panel.tree.mapTo(w, QPoint()).y()
    e.inputs.expand.setChecked(True)
    e.inputs.panels.setChecked(True)
    e.inputs.displacement.setChecked(True)
    QApplication.processEvents()
    scroll = e.viewport_scroll.verticalScrollBar()
    scroll.setValue(20)
    assert scroll.value() == 20
    panel.select(v.chambers[1].id)
    QApplication.processEvents()
    assert e.design_box.currentText() == v.name and d.pan == previous
    assert panel.tree.mapTo(w, QPoint()).y() == tree_y
    assert e.designs.chamber == v.chambers[1] and scroll.value() == 0
    assert not e.inputs.panels.isVisible()
    panel.select(None)
    QApplication.processEvents()
    assert scroll.value() == 20
    panel.select(v.chambers[1].id)
    assert v.active_count == 1 and "Drivers  1" in w.counts.text()
    assert e.inputs.inputs[NET].isVisible()
    e.inputs.inputs[NET].setFocus()
    e.inputs.inputs[NET].selectAll()
    QTest.keyClicks(e.inputs.inputs[NET], "10.1")
    QTest.keyClick(e.inputs.inputs[NET], Qt.Key.Key_Return)
    v = e.designs.variant
    assert v and v.partitions[0].position == 200
    assert (
        v.chamber
        and v.chamber.volume
        and v.chamber.volume.manual_m3 == Decimal(".01008")
    )
    QApplication.sendEvent(view.side, wheel(-4))
    QApplication.processEvents()
    assert all(t.pan.isNull() and t.zoom == 1 for t in view.strip.drawings)
    pt = view.side.rect_for(panel.scene.layout.boards[w0.id]).center().toPoint()
    start = s.project
    net_text = view.values[-1].text()
    QTest.mousePress(view.side, left, pos=pt)
    QTest.mouseMove(view.side, pt + QPoint(0, 23))
    assert s.project is start and view.values[-1].text() != net_text
    QTest.mouseRelease(view.side, left, pos=pt + QPoint(0, 23))
    assert s.project != start
    s.undo()
    assert s.project == start
    s.redo()
    panel.select(w0.id)
    pos = panel.structures.position.value()
    QTest.keyClick(view.side, Qt.Key.Key_Down)
    assert panel.structures.position.value() == pos + 1
    old_thickness = panel.structures.thickness.value()
    start = s.project
    count = len(s.history.past)
    QApplication.sendEvent(panel.structures.thickness, wheel(1))
    assert s.project is start and len(s.history.past) == count
    assert panel.structures.thickness.value() == old_thickness
    QTest.mouseClick(panel.structures.thickness, left)
    QApplication.sendEvent(panel.structures.thickness, wheel(1))
    assert panel.structures.thickness.value() == old_thickness + 1
    s.undo()
    assert panel.structures.thickness.value() == old_thickness
    panel.structures.remove.click()
    assert e.designs.variant and not e.designs.variant.partitions
    assert len(e.designs.variant.chambers) == 1


def test_link_and_room_history(tmp_path: Path) -> None:
    s, uid, link, _ = linked()
    s.set_extension(uid, link)
    terminal = TerminalResponses()
    d = s.project.enclosures.set_cabinet(BOX).set_volume(
        VolumeDefinition(VolumeMode.DIMENSIONS, None)
    )
    s.edit_enclosure(d, "Construct")
    assert d.chamber
    s.edit_enclosure(
        d.place(Mount(d.chamber.drivers[0].id, "front", 120, 350)), "Locate woofer"
    )
    s.edit_enclosure(split(s.project, True), "Add board")
    v = s.project.enclosures.variant
    assert v and v.chamber
    c = target(s.project, link)
    assert c == v.chamber
    prior = terminal.get(s.project, link)
    s.edit_enclosure(
        s.project.enclosures.place(Mount(c.drivers[0].id, "front", 120, 345)), "Move"
    )
    assert terminal.get(s.project, link) is prior
    s.edit_enclosure(
        change_wall(s.project, replace(v.partitions[0], position=160)), "Adjust board"
    )
    assert terminal.get(s.project, link) is not prior
    assert target(s.project, link) != c
    s.undo()
    assert target(s.project, link) == c
    s.redo()
    saved = s.project
    path = tmp_path / "linked.lss"
    s.save(path)
    assert s.open_project(path)
    # Measurement objects deliberately use identity equality. Compare every
    # stored sample byte and metadata field after decoding a fresh instance.
    assert [asdict(d) for d in s.project.drivers] == [asdict(d) for d in saved.drivers]
    assert replace(s.project, drivers=saved.drivers) == saved
    assert target(s.project, link) == saved.enclosures.chamber
    assert (
        terminal.get(saved, link).pressure_per_volt.tobytes()
        == terminal.get(s.project, link).pressure_per_volt.tobytes()
    )


def test_recess_rendering(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    w.enclosure_button.click()
    e = w.enclosure
    e.tabs.setCurrentIndex(1)
    box = Cabinet(width=0.244, height=0.571, depth=0.316, thickness=0.019, recess=0.020)
    s = w.session
    s.edit_enclosure(s.project.enclosures.add_variant().set_cabinet(box), "Recess")
    e.view.views.setCurrentIndex(2)
    QApplication.processEvents()
    d = e.view.drawing
    data = d.layout_data()
    assert data
    image = d.grab().toImage()
    ratio = image.devicePixelRatio()
    x = round(data.air.center().x() * ratio)
    y = round((data.floor + data.outline.bottom()) * ratio / 2)
    assert image.pixelColor(x, y).name() == d.theme.header.lower()
    assert data.outline.bottom() - data.floor == pytest.approx(20 * d.scale, abs=1e-8)
