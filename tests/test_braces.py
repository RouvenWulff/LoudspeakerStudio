"""Independent solid geometry, air balance, collision and file references."""

import json
from dataclasses import replace
from decimal import Decimal as D
from math import pi
from pathlib import Path
from random import Random
from uuid import uuid4
from zipfile import ZipFile

import pytest
from test_extension import setup as linked
from test_interactive_cabinet import BOX
from test_internal_chambers import variant
from test_physical_rooms import empty

from loudspeakerstudio.application.bracing import default_brace, propose, remove
from loudspeakerstudio.application.chambers import (
    add_internal,
    change_internal,
    change_wall,
    fit_room,
    ledger,
    remove_wall,
    split,
    structure,
)
from loudspeakerstudio.application.construction import allocation
from loudspeakerstudio.application.extension import TerminalResponses
from loudspeakerstudio.application.project_files import PersistenceError
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models.braces import Brace, Cutout, assemble, extent
from loudspeakerstudio.models.enclosure import Mount, Principle, VolumeMode
from loudspeakerstudio.models.mounting import Check, Part, brace_check
from loudspeakerstudio.models.partitions import Layout, interior
from loudspeakerstudio.models.ports import Port, TuningMode
from loudspeakerstudio.models.volume import (
    balance,
    effective_volume,
    fit_dimension,
    resolve_port,
    switch_volume,
)
from loudspeakerstudio.persistence._enclosure import (
    decode_enclosures,
    encode_enclosures,
)
from loudspeakerstudio.persistence.project import needs_upgrade

REF = replace(BOX, width=0.29, depth=0.335, thickness=0.019, recess=0)
ROOM = uuid4()
B = Brace(ROOM, "Window", 1, (145, 170, 167), 19)
LAYOUT = Layout({ROOM: interior(REF)}, {})


def test_reference() -> None:
    result = assemble((B,), LAYOUT)
    assert not result.error
    (hole,) = result.stock[B.id].openings
    assert (extent(hole.x), extent(hole.y)) == (D(192), D(237))
    assert result.material() == D("0.00055746")
    # Two full side rails and two rails between them.
    unequal = replace(B, edges=(17, 21, 32, 28))
    assert assemble((unequal,), LAYOUT).material() * 10**9 == (38 * 297 + 60 * 214) * 19
    rounded = replace(unequal, radius=18)
    expected = (38 * 297 + 60 * 214 + (4 - pi) * 18**2) * 19
    assert float(assemble((rounded,), LAYOUT).material() * 10**9) == pytest.approx(
        expected, abs=1e-8, rel=0
    )
    shelf = replace(
        B,
        kind="Shelf",
        holes=(
            Cutout(50, 70, 75, 75),
            Cutout(161, 60, 90, 54, 0, False),
            Cutout(120, 196, 160, 91, 15, False),
        ),
    )
    expected = (252 * 297 - pi * 37.5**2 - 90 * 54 - 160 * 91 + (4 - pi) * 225) * 19
    assert float(assemble((shelf,), LAYOUT).material() * 10**9) == pytest.approx(
        expected, abs=1e-8, rel=0
    )
    cross = replace(B, kind="Cross", dx=-21, dy=50)
    assert assemble((cross,), LAYOUT).material() * 10**9 == 30 * (252 + 267) * 19
    for axis, length in enumerate((252, 462, 297)):
        bar = replace(B, kind="Bar", axis=axis)
        assert assemble((bar,), LAYOUT).material() * 10**9 == length * 30 * 19


def test_blocked_air_and_invalid_parts() -> None:
    a = replace(B, kind="Shelf", holes=(Cutout(45, 50, 45, 45),))
    for b in (
        replace(B, width=126),
        replace(B, radius=97),
        replace(a, holes=()),
        replace(a, holes=a.holes * 2),
        replace(a, holes=(Cutout(15, 35, 50, 50),)),
        replace(B, kind="Cross", dx=120),
    ):
        assert assemble((b,), LAYOUT).error
    with pytest.raises(ValueError):
        replace(B, thickness=-1)
    flush = replace(a.at(1, 189), id=uuid4(), holes=(Cutout(185, 55, 50, 50),))
    assert "Air path" in assemble((a, flush), LAYOUT).error
    assert not assemble((a, flush.at(1, 190)), LAYOUT).error
    assert "overlap" in assemble((a, flush.at(1, 188)), LAYOUT).error
    assert not assemble((a, replace(flush, holes=a.holes)), LAYOUT).error
    tiny = replace(REF, width=0.055, depth=0.06, height=0.05)
    cell = interior(tiny)
    for kind in ("Window", "Shelf", "Cross", "Bar"):
        small = default_brace(ROOM, cell, tiny, kind, 1, (27, 25, 30))
        if kind in ("Cross", "Bar"):
            assert (small.thickness, small.width) == (50, 19)
            assert assemble((small,), Layout({ROOM: cell}, {})).error
            small = replace(small, width=5, thickness=5, point=(25, 25, 27))
        assert not assemble((small,), Layout({ROOM: cell}, {})).error


def test_real_holes_and_basket_clearance() -> None:
    plate = replace(B, axis=2, kind="Shelf", holes=(Cutout(126, 231, 80, 80),))
    stock = assemble((plate,), LAYOUT)
    ok = Check((), ())
    for driver, radiator in ((None, False), (uuid4(), False), (uuid4(), True)):
        p = Part(
            Mount(uuid4(), "rear", 145, 250),
            "Part",
            ROOM,
            driver,
            100,
            100,
            80,
            80,
            240,
            radiator=radiator,
        )
        assert brace_check(REF, p, stock, ok) == ok
        moved = replace(p, mount=replace(p.mount, x=146))
        assert brace_check(REF, moved, stock, ok).collisions
        assert brace_check(REF, replace(p, depth=None), stock, ok).uncertain
        assert not brace_check(REF, replace(moved, depth=149), stock, ok).collisions
    bar = replace(B, kind="Bar", axis=2, point=(130, 231, 220), id=uuid4())
    assert not assemble((plate, bar), LAYOUT).error
    assert assemble((plate, bar.at(0, 100)), LAYOUT).error


def test_ledger_and_random_resize() -> None:
    rng = Random(846)
    s = ProjectSession(empty())
    room = variant(s).chambers[0].id
    for _ in range(60):
        w, h, z = [rng.randint(300, 600) for _ in range(3)]
        left, right, front, rear, top, bottom, recess = [
            rng.randint(10, 25) for _ in range(7)
        ]
        box = replace(
            BOX,
            width=w / 1000,
            height=h / 1000,
            depth=z / 1000,
            left=left / 1000,
            right=right / 1000,
            front=front / 1000,
            rear=rear / 1000,
            top=top / 1000,
            bottom=bottom / 1000,
            recess=recess / 1000,
        )
        s.edit_enclosure(s.project.enclosures.set_cabinet(box), "Resize")
        x = w - left - right
        y = h - top - bottom - recess
        depth = z - front - rear
        gross = x * y * depth
        b = replace(B, room=room, width=rng.randint(10, 50))
        second = replace(b.at(1, 69), id=uuid4(), kind="Cross")
        expected = (
            2 * b.width * (x + depth - 2 * b.width) * 19
            + b.width * (x + depth - b.width) * 19
        )
        for item in (b, second):
            check = propose(s.project, item)
            assert not check.error
            s.edit_enclosure(check.project.enclosures, "Install")
        v = variant(s)
        assert len(v.chambers) == 1
        assert balance(v.chambers[0], s.project).net == D(gross - expected) / 10**9
        s.edit_enclosure(split(s.project, True, position=120), "Split")
        v = variant(s)
        assert len({i.room for i in v.braces}) == 2
        accounts = ledger(s.project, v)
        assert len(accounts) == 2 and allocation(s.project, v).remaining == 0
        assert sum(a.extras for a in accounts.values()) * 10**9 == expected
        s.edit_enclosure(remove_wall(s.project, v.partitions[0]), "Unite")
        assert variant(s).braces == (b, second)
        for item in (second, b):
            s.edit_enclosure(
                s.project.enclosures._update(remove(variant(s), item.id)), "Remove"
            )
        assert not variant(s).braces
        assert balance(variant(s).chambers[0], s.project).net == D(gross) / 10**9


def test_bar_lengths_and_internal_material() -> None:
    s = ProjectSession(empty())
    s.edit_enclosure(add_internal(s.project), "Box")
    inner = replace(
        variant(s).internals[0],
        x=120,
        y=130,
        width=160,
        height=160,
        depth=120,
        thickness=12,
    )
    s.edit_enclosure(change_internal(s.project, inner), "Adjust")
    bar = Brace(inner.source, "Bar", 2, (105, 90, 200), 19)
    window = Brace(inner.other, "Window", 1, (120, 123, 67), 19, width=20)
    for b in (bar, window):
        proposal = propose(s.project, b)
        assert not proposal.error
        s.edit_enclosure(proposal.project.enclosures, "Brace")
    for n in (120, 130, 110):
        s.edit_enclosure(change_internal(s.project, replace(inner, depth=n)), "Resize")
        v = variant(s)
        accounts = ledger(s.project, v)
        assert accounts[bar.room].extras * 10**9 == (280 - n) * 19 * 30
        assert (
            accounts[window.room].extras * 10**9
            == (136 * (n - 12) - 96 * (n - 52)) * 19
        )
        assert allocation(s.project, v).remaining == 0
        assert len(structure(v).cells) == 2
    assert (
        "internal"
        in propose(
            s.project, replace(window, room=inner.source, width=65)
        ).error.lower()
    )


def test_storage_and_manual(tmp_path: Path) -> None:
    s = ProjectSession(empty())
    box = replace(REF, bracing=0.001)
    s.edit_enclosure(s.project.enclosures.set_cabinet(box), "Box")
    original = tmp_path / "old.lss"
    s.save(original)
    c = variant(s).chambers[0]
    b = replace(B, room=c.id, name="Upper")
    proposal = propose(s.project, b)
    s.edit_enclosure(proposal.project.enclosures, "Add")
    before = variant(s)
    assert needs_upgrade(original, s.project)
    assert balance(c, s.project).additional == D(".00055746")
    s.edit_enclosure(
        s.project.enclosures._update(replace(before, include_manual=True)), "Additional"
    )
    assert balance(c, s.project).additional == D(".00155746")
    s.edit_enclosure(s.project.enclosures.add_variant(duplicate=True), "Clone")
    new = variant(s)
    assert new.braces[0] == replace(b, room=new.chambers[0].id, id=new.braces[0].id)
    assert new.braces[0].id != b.id and new.include_manual
    file = tmp_path / "braced.lss"
    s.save(file)
    with ZipFile(file) as archive:
        assert json.loads(archive.read("manifest.json"))["schema"] == 15
    loaded = ProjectSession()
    assert loaded.open_project(file) and variant(loaded) == new
    encoded = encode_enclosures(s.project.enclosures)
    assert decode_enclosures(encoded) == s.project.enclosures
    with pytest.raises(PersistenceError):
        decode_enclosures(encode_enclosures(s.project.enclosures), 14)
    s.undo()
    s.undo()
    s.undo()
    assert not variant(s).braces and balance(c, s.project).additional == D(".001")
    s.redo()
    assert variant(s) == before


@pytest.mark.parametrize("mode", [TuningMode.FIXED, TuningMode.TARGET])
def test_tuning_and_extension(mode: TuningMode) -> None:
    s, uid, link, _ = linked(Principle.REFLEX)
    s.set_extension(uid, link)
    s.edit_enclosure(
        switch_volume(s.project, VolumeMode.DIMENSIONS).set_cabinet(BOX), "Box"
    )
    c = variant(s).chambers[0]
    port = Port(diameter_m=0.05, wall_m=0.002, length_m=0.12, mode=mode, target_hz=42)
    s.edit_enclosure(s.project.enclosures._edit(replace(c, port=port)), "Duct")
    c = variant(s).chambers[0]
    before = resolve_port(c, s.project)
    cache = TerminalResponses()
    old = cache.get(s.project, link)
    result = propose(s.project, replace(B, room=c.id, point=(120, 90, 150)))
    assert not result.error
    s.edit_enclosure(result.project.enclosures, "Install")
    after = resolve_port(c, s.project)
    assert effective_volume(c, s.project).valid
    if mode == TuningMode.FIXED:
        assert after.physical_m == before.physical_m
        assert after.fb_hz and before.fb_hz and after.fb_hz > before.fb_hz
    else:
        assert (
            after.physical_m
            and before.physical_m
            and after.physical_m > before.physical_m
        )
        assert after.fb_hz == before.fb_hz
    assert cache.get(s.project, link) is not old
    s.undo()
    assert cache.get(s.project, link) is old


def test_target_size_and_partition_fit() -> None:
    s = ProjectSession(empty())
    c = variant(s).chambers[0]
    b = replace(B, room=c.id, axis=2, point=(110, 310, 165), thickness=20)
    s.edit_enclosure(propose(s.project, b).project.enclosures, "Install")
    # At width 280 the clear box is 240 x 450 x 280.
    goal = D(240 * 450 * 280 - (240 * 450 - 180 * 390) * 20) / 10**9
    fit = fit_dimension(c, s.project, goal, "width")
    assert fit.cabinet.width == pytest.approx(0.28, rel=1e-12)
    s.edit_enclosure(split(s.project, True, position=210), "Partition")
    s.select_enclosure(b.room, chamber=True)
    # Position 140 plus the panel leaves 310 mm below the cut.
    target = D(200 * 310 * 280 - (200 * 310 - 140 * 250) * 20) / 10**9
    fitted = fit_room(s.project, target, None)
    assert fitted.variant and fitted.variant.partitions[0].position == 140
    assert ledger(s.project, fitted.variant)[b.room].net == target
    with pytest.raises(ValueError, match="Frame widths"):
        change_wall(s.project, replace(variant(s).partitions[0], position=402))


def test_size_fit_with_large_shelf_fraction() -> None:
    s = ProjectSession(empty())
    c = variant(s).chambers[0]
    b = Brace(
        c.id, "Shelf", 1, (120, 45, 160), 280, holes=(Cutout(50, 50, 40, 40, 0, False),)
    )
    staged = propose(s.project, b)
    assert not staged.error
    # 300 mm clear width, with 170 mm of full air and a 40 mm square passage.
    goal = D(300 * 280 * 170 + 40 * 40 * 280) / 10**9
    fit = fit_dimension(c, staged.project, goal, "width")
    assert fit.cabinet.width == pytest.approx(0.34, rel=1e-12)


def test_cross_terminates_on_inner_and_nesting() -> None:
    from loudspeakerstudio.models.partitions import Internal, subdivide

    inner = Internal(ROOM, uuid4(), "front", 145, 150, 160, 220, 90, 12)
    nested = Internal(inner.other, uuid4(), "front", 145, 150, 100, 150, 55, 10)
    layout = subdivide(REF, (), (inner, nested))
    cross = replace(B, kind="Cross")
    bar = replace(
        B,
        kind="Bar",
        room=nested.other,
        id=uuid4(),
        axis=0,
        point=(145, 141, 25),
        width=10,
        thickness=10,
    )
    physical = assemble((cross, bar), layout)
    assert not physical.error
    assert physical.material(ROOM) * 10**9 == (252 + 297 - 90 - 30) * 30 * 19
    assert physical.material(nested.other) * 10**9 == 80 * 10 * 10
    assert len(layout.cells) == 3
    assert not assemble((cross.at(1, 270), bar), layout).error


def test_cut_chord_and_project_identity() -> None:
    (opening,) = assemble((replace(B, radius=20),), LAYOUT).stock[B.id].openings
    assert opening.chord(True, D(48)) is None
    assert opening.chord(True, D(57)) == (D(53), D(282))
    project = empty()
    v = project.enclosures.variant
    assert v
    b = replace(B, room=v.chambers[0].id)
    with pytest.raises(ValueError, match="Duplicate"):
        project.enclosures._update(replace(v, braces=(b, b)))
    with pytest.raises(ValueError, match="assignment"):
        replace(v, braces=(B,))
    original = propose(project, b).project
    direct = replace(original, enclosures=switch_volume(original, VolumeMode.NET))
    current = direct.enclosures.chamber
    assert current and current.volume
    assert current.volume.manual_m3 == balance(v.chambers[0], original).net
    assert effective_volume(current, direct).net_m3 == current.volume.manual_m3
    back = switch_volume(direct, VolumeMode.DIMENSIONS)
    assert back.variant and back.variant.braces == (b,)
