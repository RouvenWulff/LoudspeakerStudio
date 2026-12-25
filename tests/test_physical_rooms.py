"""Physical topology, independent ledgers and direct editing regressions."""

from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from random import Random
from uuid import uuid4

import pytest
from PySide6.QtCore import QPointF
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from test_cabinet_tree import cabinet
from test_enclosure_tuning_ui import enter
from test_extension import setup as linked
from test_graphical_cabinet import LEFT, point
from test_interactive_cabinet import BOX, example
from test_internal_chambers import variant

from loudspeakerstudio.application.cabinet_edit import install, remove_port
from loudspeakerstudio.application.chambers import (
    add_internal,
    change_internal,
    ledger,
    remove_wall,
    split,
)
from loudspeakerstudio.application.enclosure_response import response
from loudspeakerstudio.application.extension import TerminalResponses
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import DriverDefinition, Project, ProjectDriver
from loudspeakerstudio.models.enclosure import (
    Enclosures,
    Mount,
    Principle,
    Role,
    VolumeDefinition,
    VolumeMode,
)
from loudspeakerstudio.models.volume import balance, switch_volume


def empty() -> Project:
    return Project(enclosures=Enclosures().add_variant().set_cabinet(BOX))


def test_random_split_merge_history(tmp_path: Path) -> None:
    p = example()
    d = p.enclosures.quantity(2)
    assert d.chamber
    a, b = d.chamber.drivers
    d = d.place(Mount(a.id, "front", 120, 115)).place(Mount(b.id, "front", 120, 375))
    s = ProjectSession(replace(p, enclosures=d))
    start = s.project
    rng = Random(845)
    for n in range(110):
        y = rng.randint(190, 275)
        s.edit_enclosure(split(s.project, True, position=y), "Cut")
        v = variant(s)
        (wall,) = v.partitions
        low, high = v.chambers
        assert low.drivers == (b,) and high.drivers == (a,)
        values = ledger(s.project, v)
        for c, h in ((high, y - 20), (low, 450 - y)):
            gross = Decimal(h * 200 * 280) / 10**9
            assert values[c.id].gross == gross
            assert values[c.id].net == gross - Decimal(".0005")
        assert sum(item.gross for item in values.values()) + Decimal(
            ".00112"
        ) == Decimal(".0252")
        if n % 10 == 0:
            s.undo()
            assert not variant(s).shell
            s.redo()
            assert variant(s) == v
        s.edit_enclosure(remove_wall(s.project, wall), "Unite")
        v = variant(s)
        (c,) = v.chambers
        assert not v.shell and not v.owners and not v.partitions and not v.internals
        assert {i.id for i in c.drivers} == {a.id, b.id} and v.mounts == d.variants[
            0
        ].mounts
        assert balance(c, s.project).net == Decimal(".0242")
        assert s.project.drivers == start.drivers
    path = tmp_path / "reunited.lss"
    s.save(path)
    saved = s.project
    assert s.open_project(path) and s.project == saved and not s.geometry_original


def test_port_rooms(qtbot: QtBot, tmp_path: Path) -> None:
    panel = cabinet(qtbot, tmp_path / "ports.lss", empty())
    e = panel.owner
    s = e.session
    front = e.view.drawing
    side = e.view.side
    tools = panel.tools
    s.edit_enclosure(split(s.project, True, position=230), "Divide")
    QApplication.processEvents()
    lower, upper = variant(s).chambers
    assert not e.principle.isEnabled()
    for y in (330, 110, 180):
        tools.buttons["port"].click()
        pt = point(front, 120, y)
        tools.update_at(front, QPointF(pt))
        assert tools.draft and not tools.draft.error and tools.draft.result
        QTest.mouseClick(front, LEFT, pos=pt)
        assert not tools.active
    lo, hi = variant(s).chambers
    assert (
        lo.id == lower.id
        and hi.id == upper.id
        and len(lo.ducts) == 1
        and len(hi.ducts) == 2
    )
    assert lo.principle == hi.principle == Principle.REFLEX
    assert not hi.issue and hi.port.length_m == lo.port.length_m
    uid = hi.openings[1]
    panel.select(uid)
    assert e.tuning.inputs["count"].isReadOnly()
    enter(e.tuning.inputs["length_m"], "123")
    v = variant(s)
    c = v.chambers[1]
    assert c.individual and c.individual[1].length_m == 0.123
    assert response(s.project, c, None, 1).message == c.issue
    assert e.tuning.apply_ports.isVisible()
    path = tmp_path / "unequal.lss"
    s.save(path)
    copy = ProjectSession()
    assert copy.open_project(path) and variant(copy) == v
    e.tuning.apply_ports.click()
    after = variant(s)
    assert not after.chambers[1].issue and after.chambers[1].port.length_m == 0.123
    assert after.chambers[0] == lo
    s.undo()
    assert variant(s) == v
    s.redo()
    assert variant(s) == after
    panel.select(None)
    assert [n.text() for n in e.view.names] == [
        "Interior volume",
        "Internal panels",
        "Total displacement",
        "Chambers",
        "Total gross volume",
        "Total net volume",
    ]
    assert e.view.values[3].text() == "2"
    for y, room in ((95, upper), (345, lower)):
        QTest.mouseClick(side, LEFT, pos=point(side, 225, y))
        assert panel.scene.room == room.id and e.view.names[0].text() == "Chamber gross"
    QTest.mouseClick(side, LEFT, pos=point(side, 40, 330))
    assert panel.scene.uid == lo.openings[0]
    panel.move_part(Mount(uid, "front", 120, 418))
    moved = variant(s)
    assert panel.scene.uid == uid and moved.selected == lo.id
    assert uid in moved.chambers[0].openings and moved.chambers[0].individual
    assert uid not in moved.chambers[1].openings and not moved.chambers[1].individual
    tools.trash.click()
    assert variant(s).chambers[0] == lo
    panel.select(lo.openings[0])
    tools.trash.click()
    assert variant(s).chambers[0].principle == Principle.CLOSED
    assert variant(s).chambers[1].principle == Principle.REFLEX


@pytest.mark.parametrize("axis,side", [(0, -1), (0, 1), (1, -1), (1, 1), (2, 1)])
def test_odd_edges(qtbot: QtBot, tmp_path: Path, axis: int, side: int) -> None:
    s = ProjectSession(empty())
    s.edit_enclosure(add_internal(s.project), "Inside")
    inner = replace(
        variant(s).internals[0], x=120, y=200, width=131, height=141, depth=133
    )
    s.edit_enclosure(change_internal(s.project, inner), "Odd")
    panel = cabinet(qtbot, tmp_path / "odd.lss", s.project)
    e = panel.owner
    d = e.view.side if axis == 2 else e.view.drawing
    panel.select(inner.other)
    QApplication.processEvents()
    before = panel.scene.layout.envelopes[inner.other].bounds
    delta = QPointF(0, 11 * d.scale) if axis == 1 else QPointF(11 * d.scale, 0)
    for symmetric in (True, False):
        d.inner = (inner, axis, side)
        d.original = (inner,)
        d.move_inner(delta, False, symmetric)
        after = panel.scene.layout.envelopes[inner.other].bounds
        for i in range(3):
            for j in (0, 1):
                expected = 0
                if i == axis:
                    if j == int(side == 1):
                        expected = 11
                    elif symmetric and axis != 2:
                        expected = -11
                assert after[i][j] - before[i][j] == expected
        d.end_drag(not symmetric)
    path = tmp_path / "edited.lss"
    e.session.save(path)
    assert s.open_project(path) and variant(s) == variant(e.session)
    e.session.undo()
    assert variant(e.session).internals == (inner,)


def test_modes_and_acoustic_identity() -> None:
    s, _, link, _ = linked()
    d = s.project.enclosures
    assert d.chamber
    ident = d.chamber.drivers[0].id
    manual = VolumeDefinition(VolumeMode.NET, Decimal(".010"))
    d = d.set_cabinet(BOX).set_volume(manual).place(Mount(ident, "front", 120, 340))
    s.edit_enclosure(d, "Plan")
    s.edit_enclosure(switch_volume(s.project, VolumeMode.DIMENSIONS), "Dimensions")
    reference = TerminalResponses().get(s.project, link)
    s.edit_enclosure(switch_volume(s.project, VolumeMode.NET), "Plan")
    assert variant(s).chambers[0].volume == manual
    s.undo()
    s.edit_enclosure(split(s.project, True, position=170), "Cut")
    s.edit_enclosure(remove_wall(s.project, variant(s).partitions[0]), "Merge")
    assert variant(s).chambers[0].volume == VolumeDefinition(
        VolumeMode.DIMENSIONS, manual.manual_m3
    )
    assert (
        TerminalResponses().get(s.project, link).pressure_per_volt.tobytes()
        == reference.pressure_per_volt.tobytes()
    )


def test_vertical_and_passive_conflicts() -> None:
    p = empty()
    for name in ("One", "Two"):
        p = p.add_driver(
            ProjectDriver(
                name=name,
                definition=DriverDefinition(classification="Passive Radiator"),
            )
        )
    s = ProjectSession(p)
    s.edit_enclosure(split(p, False, position=110), "Divide")
    for x, driver in zip((60, 180), p.drivers, strict=True):
        m = Mount(uuid4(), "front", x, 145)
        s.edit_enclosure(
            install(s.project, m, (), driver.driver_id, Role.RADIATOR, False, {}),
            "Passive",
        )
    v = variant(s)
    assert all(
        c.principle == Principle.PASSIVE and len(c.radiators) == 1 for c in v.chambers
    )
    s.edit_enclosure(remove_wall(s.project, v.partitions[0]), "Merge")
    (c,) = variant(s).chambers
    assert c.issue and c.legacy_radiators and len(c.radiators) == 2
    uid = uuid4()
    s.edit_enclosure(
        install(
            s.project, Mount(uid, "rear", 80, 330), (), None, Role.DRIVER, False, {}
        ),
        "Hybrid",
    )
    (c,) = variant(s).chambers
    assert c.hybrid and c.issue and len(c.active_instances) == 2
    s.edit_enclosure(remove_port(s.project.enclosures, uid), "Remove port")
    assert variant(s).chambers[0].principle == Principle.PASSIVE


def test_split_invalidates_ambiguous_extension(tmp_path: Path) -> None:
    from loudspeakerstudio.models import DriverElement

    s, owner, link, _ = linked()
    s.set_extension(owner, link)
    d = s.project.enclosures.set_cabinet(BOX).set_volume(
        VolumeDefinition(VolumeMode.DIMENSIONS, Decimal(".033"))
    )
    assert d.chamber
    d = d.place(Mount(d.chamber.drivers[0].id, "front", 120, 110))
    s.edit_enclosure(d, "Mount")
    before = s.project
    s.edit_enclosure(split(before, True, position=210), "Split")
    from loudspeakerstudio.models.circuits import BassExtension

    def current() -> BassExtension:
        item = next(
            x.extension
            for x in s.project.active_version.circuit.components
            if isinstance(x, DriverElement)
        )
        assert item
        return item

    assert current() == replace(link, chamber=None)
    assert variant(s).chambers[1].drivers
    with pytest.raises(ValueError):
        TerminalResponses().get(s.project, current())
    s.undo()
    assert s.project == before and current() == link
    s.redo()
    path = tmp_path / "reselect.lss"
    saved = variant(s)
    s.save(path)
    assert s.open_project(path) and variant(s) == saved
    assert current() == replace(link, chamber=None)
    s.edit_enclosure(remove_wall(s.project, saved.partitions[0]), "Merge")
    assert current() == replace(link, chamber=None)
    assert variant(s).chambers[0].volume == VolumeDefinition(
        VolumeMode.DIMENSIONS, Decimal(".033")
    )


def test_overlapping_hole_and_independent_volume() -> None:
    s, _, link, _ = linked()
    d = s.project.enclosures.set_cabinet(BOX).set_volume(
        VolumeDefinition(VolumeMode.DIMENSIONS, None)
    )
    assert d.chamber
    d = d.place(Mount(d.chamber.drivers[0].id, "front", 120, 355))
    s.edit_enclosure(d, "Mount")
    s.edit_enclosure(split(s.project, True, position=210), "Separate")
    reference = TerminalResponses().get(s.project, link)
    mid = example().drivers[0]
    s.add_from_library(mid.definition)
    uid = s.project.drivers[-1].driver_id
    m = Mount(uuid4(), "front", 120, 115)
    s.edit_enclosure(install(s.project, m, (), uid, Role.DRIVER, False, {}), "Midrange")
    assert variant(s).chambers[1].drivers[0].id == m.id
    assert (
        reference.pressure_per_volt.tobytes()
        == TerminalResponses().get(s.project, link).pressure_per_volt.tobytes()
    )
    s.edit_enclosure(s.project.enclosures.place(replace(m, y=175)), "Intersect")
    c = variant(s).chambers[1]
    result = response(s.project, c, None, 1)
    assert (
        "Opening intersects partition" in result.message and result.prediction is None
    )
    s.undo()
    s.edit_enclosure(remove_wall(s.project, variant(s).partitions[0]), "Unite")
    (c,) = variant(s).chambers
    assert c.mixed and len(c.drivers) == 2 and len(s.project.drivers) == 2
    assert balance(c, s.project).net == Decimal(".0247")
    assert "Different driver models" in response(s.project, c, None, 1).message


def test_mounted_duct_penetration_after_merge() -> None:
    s = ProjectSession(
        replace(
            empty(), enclosures=empty().enclosures.set_cabinet(replace(BOX, rear=0.031))
        )
    )
    s.edit_enclosure(split(s.project, True, position=230), "Divide")
    m = Mount(uuid4(), "rear", 120, 130)
    s.edit_enclosure(install(s.project, m, (), None, Role.DRIVER, False, {}), "Add")
    v = variant(s)
    a = ledger(s.project, v)[v.chambers[1].id]
    assert a.ducts > 0
    s.edit_enclosure(remove_wall(s.project, v.partitions[0]), "Merge")
    (c,) = variant(s).chambers
    b = balance(c, s.project)
    assert b.port and b.port.displacement_m3 == a.ducts
    assert c.openings == (m.id,) and c.port.length_m == v.chambers[1].port.length_m


def test_random_three_dimensional_ledger() -> None:
    from loudspeakerstudio.application.chambers import detach, structure

    rng = Random(8453)
    for _ in range(32):
        s = ProjectSession(empty())
        y = rng.randint(80, 140)
        x = rng.randint(65, 92)
        s.edit_enclosure(split(s.project, True, position=y), "Upper")
        s.edit_enclosure(split(s.project, False, position=x), "Left")
        s.edit_enclosure(add_internal(s.project), "Internal")
        v = variant(s)
        a, b, d = rng.randint(56, 74), rng.randint(80, 125), rng.randint(102, 231)
        t = rng.randint(6, 15)
        inner = replace(
            v.internals[0], x=165, y=290, width=a, height=b, depth=d, thickness=t
        )
        s.edit_enclosure(change_internal(s.project, inner), "Size")
        v = variant(s)
        outer = a * b * d
        enclosed = (a - 2 * t) * (b - 2 * t) * (d - t)
        boards = 20 * 280 * (200 + 450 - y)
        wood = boards + outer - enclosed
        gross = [
            (200 - x) * (450 - y) * 280 - outer,
            200 * (y - 20) * 280,
            (x - 20) * (450 - y) * 280,
            enclosed,
        ]
        layout = structure(v)
        assert [layout.gross(c.id) * 10**9 for c in v.chambers] == gross
        assert sum(gross) + wood == 200 * 450 * 280
        assert layout.locate((165, 290, 25)) == inner.other
        assert layout.locate((165, 290, 295)) == inner.source
        assert layout.locate((165, 405, 25)) == inner.source
        s.edit_enclosure(detach(s.project, inner), "Unbox")
        for wall in reversed(v.partitions):
            s.edit_enclosure(remove_wall(s.project, wall), "Unite")
        (c,) = variant(s).chambers
        assert balance(c, s.project).net == Decimal(".0252")


def test_empty_passive_plan(tmp_path: Path) -> None:
    p = empty()
    d = p.enclosures.set_volume(
        VolumeDefinition(VolumeMode.NET, Decimal(".032"))
    ).configure(Principle.PASSIVE)
    s = ProjectSession(replace(p, enclosures=d))
    s.edit_enclosure(switch_volume(s.project, VolumeMode.DIMENSIONS), "Construct")
    assert variant(s).chambers[0].principle == Principle.CLOSED
    path = tmp_path / "passive-plan.lss"
    s.save(path)
    assert s.open_project(path)
    assert switch_volume(s.project, VolumeMode.NET) == d


def test_turn_equivalent_slots_keep_cutout_orientation(tmp_path: Path) -> None:
    from loudspeakerstudio.application.construction import components
    from loudspeakerstudio.models.ports import Port, Shape

    s = ProjectSession(empty())
    s.edit_enclosure(split(s.project, True, position=210), "Divide")
    for room, width, height, y in zip(
        variant(s).chambers, (0.06, 0.02), (0.02, 0.06), (325, 115), strict=True
    ):
        port = Port(
            shape=Shape.RECT,
            width_m=width,
            height_m=height,
            wall_m=0.002,
            length_m=0.11,
        )
        m = Mount(uuid4(), "front", 120, y)
        s.edit_enclosure(
            install(s.project, m, (), None, Role.DRIVER, False, {room.id: port}), "Slot"
        )

    def openings() -> dict[int, tuple[float | None, float | None]]:
        return {
            p.mount.y: (p.width, p.height)
            for p in components(s.project, variant(s), BOX)
        }

    prior = openings()
    assert prior == {325: (64, 24), 115: (24, 64)}
    s.edit_enclosure(remove_wall(s.project, variant(s).partitions[0]), "Merge")
    (room,) = variant(s).chambers
    assert not room.issue and room.port.count == 2 and openings() == prior
    path = tmp_path / "slots.lss"
    s.save(path)
    assert s.open_project(path) and openings() == prior
    s.edit_enclosure(s.project.enclosures.add_variant(duplicate=True), "Duplicate")
    assert openings() == prior and set(variant(s).chambers[0].openings).isdisjoint(
        room.openings
    )
