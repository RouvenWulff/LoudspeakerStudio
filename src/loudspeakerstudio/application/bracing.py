"""Side-effect free brace proposals shared by drawing, properties and history."""

from dataclasses import dataclass, replace
from decimal import Decimal
from uuid import UUID

from loudspeakerstudio.models import Project
from loudspeakerstudio.models.braces import Assembly, Brace, automatic_hole, extent
from loudspeakerstudio.models.cabinet import Cabinet
from loudspeakerstudio.models.enclosure import Variant, VolumeMode
from loudspeakerstudio.models.mounting import Check, Part, brace_check
from loudspeakerstudio.models.partitions import Cell, interior
from loudspeakerstudio.models.volume import bracing, effective_volume

from .chambers import structure, sync
from .construction import components


def host(v: Variant, box: Cabinet, room: UUID) -> Cell:
    if not v.constructed:
        return interior(box)
    cell = structure(v).cells.get(room)
    if not cell:
        raise ValueError("Choose a constructed chamber.")
    return cell


def default_brace(
    room: UUID, cell: Cell, box: Cabinet, kind: str, axis: int, point: tuple[int, ...]
) -> Brace:
    sizes = [int(extent(span)) for span in cell.bounds]
    t = max(1, round((box.thickness or box.panel("front") or 0) * 1000))
    b = Brace(room, kind, axis, point, t)
    u, v = b.plane
    width = max(1, min(30, min(sizes[u], sizes[v]) // 3))
    if kind in ("Cross", "T", "Bar"):
        width, t = t, 50
    if kind == "Bar":
        b = b.at(u, point[u] - width // 2).at(v, point[v] - t // 2)
    elif kind not in ("T", "Cross"):
        t = min(t, max(1, sizes[axis] // 2))
    b = replace(b, width=width, thickness=t)
    if kind == "Shelf":
        b = replace(b, holes=(automatic_hole(cell, b),))
    return b


def inspect(v: Variant, box: Cabinet, parts: list[Part]) -> Assembly:
    result = bracing(v, box)
    for uid, stock in result.stock.items():
        one = Assembly({uid: stock})
        for part in parts:
            if brace_check(box, part, one, Check((), ())).collisions:
                result.errors.setdefault(uid, "Intersects " + part.name)
                break
    return result


@dataclass(frozen=True)
class Proposal:
    project: Project
    assembly: Assembly
    net: Decimal | None
    error: str


def propose(base: Project, b: Brace) -> Proposal:
    designs = base.enclosures
    v = designs.variant
    if (
        not v
        or not v.chamber
        or not v.shell
        and v.chamber.volume_mode != VolumeMode.DIMENSIONS
    ):
        raise ValueError("Define the cabinet dimensions first.")
    box = v.shell or v.chamber.cabinet
    braces = {item.id: item for item in v.braces}
    braces[b.id] = b
    updated = replace(v, braces=tuple(braces.values()))
    updated = sync(base, updated) if v.constructed else updated
    project = replace(base, enclosures=designs._update(updated))
    parts = components(project, updated, box)
    assembly = inspect(updated, box, parts)
    room = next(c for c in updated.chambers if c.id == b.room)
    net = effective_volume(room, project).net_m3
    error = assembly.errors.get(b.id, "")
    if net is None and not error:
        error = "Check remaining volume and port dimensions."
    return Proposal(project, assembly, net, error)


def remove(v: Variant, uid: UUID) -> Variant:
    remaining = tuple(b for b in v.braces if b.id != uid)
    return replace(
        v, braces=remaining, include_manual=v.include_manual and bool(remaining)
    )
