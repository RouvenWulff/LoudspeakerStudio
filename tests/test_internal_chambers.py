"""Independent millimetre occupancy, shell accounting and persistence."""

import json
from dataclasses import replace
from decimal import Decimal
from itertools import product
from pathlib import Path
from random import Random
from uuid import uuid4
from zipfile import ZipFile

import numpy as np
import pytest
from test_extension import setup as linked
from test_interactive_cabinet import BOX, example

from loudspeakerstudio.application.chambers import (
    add_internal,
    change_internal,
    detach,
    fit_room,
    ledger,
    split,
    structure,
)
from loudspeakerstudio.application.construction import add_airspace, allocation
from loudspeakerstudio.application.extension import TerminalResponses, target
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models.cabinet import PANELS
from loudspeakerstudio.models.enclosure import (
    Mount,
    Role,
    Variant,
    VolumeDefinition,
    VolumeMode,
)
from loudspeakerstudio.models.mounting import Check, Part, check_room, xyz
from loudspeakerstudio.models.partitions import Internal, interior, subdivide
from loudspeakerstudio.persistence.project import needs_upgrade


def variant(s: ProjectSession) -> Variant:
    v = s.project.enclosures.variant
    assert v
    return v


def test_reference() -> None:
    i = Internal(uuid4(), uuid4(), "front", 120, 245, 180, 250, 160, 19)
    layout = subdivide(BOX, (), (i,))
    cell = layout.cells[i.other]
    assert [b - a for a, b in cell.bounds] == [142, 212, 141]
    assert cell.gross == Decimal(".004244664")
    assert layout.material(i.other) == Decimal(".002955336")
    assert layout.gross(i.source) == Decimal(".0252") - Decimal(".0072")


def test_voxel_reference() -> None:
    """Enumerate 1 mm cubes independently, including all 32 wall-sharing masks."""
    rng = Random(843)
    box = replace(
        BOX, width=0.04, height=0.044, depth=0.038, thickness=0.004, recess=0.0
    )
    x, y, z = np.ogrid[:32, :36, :30]
    for left, right, top, bottom, rear in product((False, True), repeat=5):
        for _ in range(5):
            a = 0 if left else rng.randrange(2, 9, 2)
            b = 32 if right else rng.randrange(22, 31, 2)
            c = 0 if top else rng.randrange(2, 9, 2)
            d = 36 if bottom else rng.randrange(24, 35, 2)
            depth = 30 if rear else rng.randrange(10, 30)
            t = rng.randint(1, 5)
            i = Internal(
                uuid4(),
                uuid4(),
                "front",
                4 + (a + b) // 2,
                4 + (c + d) // 2,
                b - a,
                d - c,
                depth,
                t,
                left and right,
                top and bottom,
                rear,
            )
            envelope = (x >= a) & (x < b) & (y >= c) & (y < d) & (z < depth)
            solid = envelope & (
                ((x < a + t) & (a > 0))
                | ((x >= b - t) & (b < 32))
                | ((y < c + t) & (c > 0))
                | ((y >= d - t) & (d < 36))
                | ((z >= depth - t) & (depth < 30))
            )
            if rear and (
                (left and right and top == bottom) or (top and bottom and left == right)
            ):
                with pytest.raises(ValueError, match="remaining air"):
                    subdivide(box, (), (i,))
                continue
            layout = subdivide(box, (), (i,))
            assert layout.gross(i.source) * 10**9 == int(np.count_nonzero(~envelope))
            assert layout.gross(i.other) * 10**9 == int(
                np.count_nonzero(envelope & ~solid)
            )
            assert layout.material(i.other) * 10**9 == int(np.count_nonzero(solid))


@pytest.mark.parametrize("face", PANELS)
def test_face_and_opening(face: str) -> None:
    i = Internal(uuid4(), uuid4(), face, 110, 120, 110, 110, 100, 10)
    layout = subdivide(BOX, (), (i,))
    mount = Mount(uuid4(), face, 110, 120)
    assert layout.locate(xyz(BOX, mount, 21)) == i.other
    assert layout.locate(xyz(BOX, mount, 115)) is None
    assert layout.locate(xyz(BOX, mount, 121)) == i.source
    p = Part(mount, "Test", i.other, uuid4(), 100, 100, 80, 80, 100)
    base = Check((), ())
    assert not check_room(BOX, p, layout, base).text
    assert (
        "Opening outside"
        in check_room(BOX, replace(p, chamber=i.source), layout, base).text
    )
    assert (
        "Opening intersects"
        in check_room(BOX, replace(p, cut=100, radiator=True), layout, base).text
    )
    assert (
        "Insufficient depth"
        in check_room(BOX, replace(p, depth=117), layout, base).text
    )
    assert (
        "Port intersects"
        in check_room(BOX, replace(p, driver=None, depth=117), layout, base).text
    )
    assert (
        "magnet"
        in check_room(
            BOX, replace(p, mount=replace(mount, x=50), depth=117), layout, base
        ).text
    )


def test_topology() -> None:
    one = Internal(
        uuid4(), uuid4(), "front", 70, 230, 100, 100, 80, 10, full_depth=True
    )
    two = replace(one, other=uuid4(), x=170)
    with pytest.raises(ValueError, match="remaining air"):
        subdivide(BOX, (), (one, two))
    with pytest.raises(ValueError, match="overlap"):
        subdivide(BOX, (), (one, replace(two, x=169)))
    with pytest.raises(ValueError, match="exceeds"):
        subdivide(BOX, (), (replace(one, x=69),))
    with pytest.raises(ValueError, match="thickness"):
        subdivide(BOX, (), (replace(one, thickness=51),))
    with pytest.raises(ValueError):
        replace(one, thickness=0)
    with pytest.raises(ValueError):
        replace(one, full_width=1)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        replace(one, depth=True)
    layout = subdivide(BOX, (), (one, replace(two, x=169, width=98, full_depth=False)))
    assert len(layout.cells) == 3
    assert (
        sum(layout.gross(k) for k in layout.cells)
        + sum(layout.material(k) for k in layout.envelopes)
        == interior(BOX).gross
    )


def test_legacy_and_fit(tmp_path: Path) -> None:
    s = ProjectSession(example())
    s.edit_enclosure(add_airspace(s.project), "Free chamber")
    existing = variant(s)
    woofer, mid = existing.chambers
    s.edit_enclosure(
        s.project.enclosures.assign(woofer.drivers[0].driver_id, Role.DRIVER), "Driver"
    )
    units = variant(s).chambers
    s.edit_enclosure(
        s.project.enclosures.place(
            Mount(units[0].drivers[0].id, "front", 120, 350)
        ).place(Mount(units[1].drivers[0].id, "front", 120, 140)),
        "Mount in separate regions",
    )
    before = variant(s).chambers[1]
    s.select_enclosure(woofer.id, chamber=True)
    path = tmp_path / "chamber.lss"
    s.save(path)
    s.select_enclosure(mid.id, chamber=True)
    s.edit_enclosure(
        s.project.enclosures.set_volume(
            VolumeDefinition(VolumeMode.NET, Decimal(".002"))
        ),
        "Initial target",
    )
    s.select_enclosure(woofer.id, chamber=True)
    s.edit_enclosure(add_internal(s.project, mid.id), "Attach")
    actual = ledger(s.project, variant(s))[mid.id].net
    # Search all clear depths independently, including a flush far face.
    trial = variant(s).internals[0]
    area = (trial.width - 40) * (trial.height - 40)
    expected = min(
        (area * depth for depth in (*range(1, 260), 280)),
        key=lambda mm3: abs(mm3 - 2500000),
    )
    assert actual and actual * 10**9 == expected - 500000
    v = variant(s)
    assert v.chambers[1].drivers == before.drivers and v.selected == mid.id
    assert needs_upgrade(path, s.project)
    i = replace(
        v.internals[0],
        face="front",
        x=120,
        y=140,
        width=180,
        height=200,
        depth=160,
        thickness=10,
    )
    s.edit_enclosure(change_internal(s.project, i), "Edit")
    accounts = ledger(s.project, variant(s))
    assert accounts[mid.id].net == Decimal(".00432") - Decimal(".0005")
    assert accounts[woofer.id].net == Decimal(".0252") - Decimal(".00576") - Decimal(
        ".0005"
    )
    assert not allocation(s.project, variant(s)).remaining
    prev = s.project
    s.edit_enclosure(fit_room(s.project, Decimal(".005"), "depth"), "Target")
    v = variant(s)
    assert v.shell == BOX and v.internals[0].depth == 201
    assert ledger(s.project, v)[mid.id].net == Decimal(".0050008")
    s.undo()
    assert s.project == prev
    s.redo()
    assert variant(s) == v
    for axis in ("width", "height"):
        result = fit_room(s.project, Decimal(".004"), axis).variant
        assert result and result.shell == BOX and result.internals[0].depth == 201
        assert abs(
            (ledger(s.project, result)[mid.id].net or Decimal()) - Decimal(".004")
        ) < Decimal(".00002")
    with pytest.raises(ValueError):
        fit_room(s.project, Decimal(".018"), "depth")
    s.edit_enclosure(change_internal(s.project, replace(i, full_width=True)), "Full")
    with pytest.raises(ValueError):
        fit_room(s.project, Decimal(".005"), "width")
    s.edit_enclosure(
        s.project.enclosures.set_cabinet(replace(BOX, width=0.28, height=0.56)),
        "Resize",
    )
    v = variant(s)
    assert structure(v).envelopes[mid.id].gross == Decimal(".00768")
    assert v.internals[0].depth == 160
    s.edit_enclosure(s.project.enclosures.add_variant(duplicate=True), "Duplicate")
    copied = variant(s)
    assert set(structure(v).cells).isdisjoint(structure(copied).cells)
    saved = s.project
    s.save(path)
    with ZipFile(path) as z:
        assert json.loads(z.read("manifest.json"))["schema"] == 12
    assert s.open_project(path) and s.project == saved
    s.edit_enclosure(detach(s.project, copied.internals[0]), "Detach")
    assert not variant(s).constructed and len(variant(s).chambers) == 1
    assert variant(s).chambers[0].drivers == tuple(
        i for room in copied.chambers for i in room.drivers
    )


def test_board_nested_and_link() -> None:
    s, uid, link, _ = linked()
    s.set_extension(uid, link)
    terminal = TerminalResponses()
    s.edit_enclosure(
        s.project.enclosures.set_cabinet(BOX).set_volume(
            VolumeDefinition(VolumeMode.DIMENSIONS, None)
        ),
        "Construct",
    )
    driver = variant(s).chambers[0].drivers[0]
    s.edit_enclosure(
        s.project.enclosures.place(Mount(driver.id, "rear", 120, 350)), "Locate woofer"
    )
    s.edit_enclosure(split(s.project, True), "Divide")
    before = terminal.get(s.project, link)
    s.edit_enclosure(add_internal(s.project), "Internal")
    v = variant(s)
    assert target(s.project, link) == v.chambers[0]
    assert terminal.get(s.project, link) is not before
    with pytest.raises(ValueError):
        change_internal(s.project, replace(v.internals[0], y=240))
    s.edit_enclosure(
        change_internal(
            s.project,
            replace(v.internals[0], width=180, height=180, depth=200, thickness=10),
        ),
        "Expand",
    )
    s.edit_enclosure(add_internal(s.project), "Nest")
    v = variant(s)
    assert len(structure(v).cells) == 4
    assert not allocation(s.project, v).remaining
    with pytest.raises(ValueError):
        detach(s.project, v.internals[0])
    nested = replace(v.internals[1], width=80, height=80, full_depth=True)
    s.edit_enclosure(change_internal(s.project, nested), "Shared rear")
    s.select_enclosure(nested.source, chamber=True)
    # A full-depth child removes 80² from the parent's 160² mm² section.
    fit = fit_room(s.project, Decimal(".00384"), "depth").variant
    assert fit and fit.internals[0].depth == 210
    assert ledger(s.project, fit)[nested.source].net == Decimal(".00384")
