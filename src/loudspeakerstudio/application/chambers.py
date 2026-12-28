"""Physical chamber commands. Geometry drives net volume in a single forward pass."""

from dataclasses import dataclass, replace
from decimal import Decimal
from uuid import UUID

from loudspeakerstudio.models.cabinet import EXTRAS, exact
from loudspeakerstudio.models.enclosure import (
    Chamber,
    Enclosures,
    Principle,
    Role,
    Variant,
    VolumeDefinition,
    VolumeMode,
)
from loudspeakerstudio.models.mounting import xyz
from loudspeakerstudio.models.partitions import (
    VIEWS,
    Internal,
    Layout,
    Partition,
    interior,
    subdivide,
)
from loudspeakerstudio.models.partitions import project as project_bounds
from loudspeakerstudio.models.ports import port_result
from loudspeakerstudio.models.project import Project
from loudspeakerstudio.models.volume import bracing, duct_panel, unequal_displacement

from .construction import add_airspace, components
from .rooms import resolve


@dataclass(frozen=True)
class Account:
    gross: Decimal
    fixed: Decimal
    ducts: Decimal
    missing: bool
    net: Decimal | None
    drivers: Decimal
    radiators: Decimal
    extras: Decimal


def structure(v: Variant) -> Layout:
    return subdivide(v.shell, v.partitions, v.internals) if v.shell else Layout({}, {})


def ledger(project: Project, v: Variant) -> dict[UUID, Account]:
    box = v.shell
    if not box or not v.constructed:
        return {}
    layout = structure(v)
    assembly = bracing(v, box)
    loads: dict[UUID, list[float | None]] = {k: [] for k in layout.cells}
    for owner, key in zip(v.owners, EXTRAS, strict=True):
        if key != "bracing" or not v.braces or v.include_manual:
            loads[owner].append(getattr(box, key))
    extras = {
        uid: sum((exact(n) for n in group if n is not None), Decimal())
        for uid, group in loads.items()
    }
    mounts = {m.id: m for m in v.mounts}
    unresolved = False
    for i in v.independent:
        mount = mounts.get(i.id)
        if mount:
            home = layout.locate(
                xyz(box, mount, 1000 * (box.panel(mount.face) or 0) + 0.001)
            )
            if home:
                loads[home].append(
                    project.get_driver(
                        i.driver_id
                    ).definition.specifications.displacement_m3
                )
            else:
                unresolved = True
        else:
            unresolved = True
    result = {}
    for c in v.chambers:
        if c.id not in loads:
            continue
        values = loads[c.id]
        radiators = Decimal()
        for inst in c.active_instances:
            amount = inst.displacement_m3
            if amount is None:
                amount = project.get_driver(
                    inst.driver_id
                ).definition.specifications.displacement_m3
            values.append(amount)
            if inst.role == Role.RADIATOR and amount is not None:
                radiators += exact(amount)
        gross = layout.gross(c.id)
        fixed = sum((exact(a) for a in values if a is not None), Decimal())
        wood = assembly.material(c.id)
        fixed += wood
        extras[c.id] += wood
        available = gross - fixed
        net = available if available > 0 else None
        missing = unresolved or None in values
        ducts = Decimal()
        if c.principle == Principle.REFLEX:
            panel, thickest = duct_panel(v, c)
            port = port_result(c.port, panel, net, direct=False, minimum_m=thickest)
            if c.individual:
                port = unequal_displacement(c, box, {m.id: m.face for m in v.mounts})
            if port.physical_m and port.physical_m < thickest:
                missing = True
                net = None
            elif port.displacement_m3 is not None:
                ducts = port.displacement_m3
                net = (
                    (available - ducts if available > ducts else None)
                    if c.individual
                    else port.net_m3
                )
            elif port.impossible:
                net = None
            else:
                missing = True
        result[c.id] = Account(
            gross,
            fixed,
            ducts,
            missing,
            None
            if any(b.room == c.id and b.id in assembly.errors for b in v.braces)
            else net,
            fixed - extras[c.id] - radiators,
            radiators,
            extras[c.id],
        )
    return result


def sync(project: Project, v: Variant, *, require_air: bool = False) -> Variant:
    if v.constructed:
        v = resolve(project, v)
    accounts = ledger(project, v)
    chambers = []
    for c in v.chambers:
        if c.id in accounts:
            net = accounts[c.id].net
            if require_air and net is None:
                if v.braces and v.shell and (error := bracing(v, v.shell).error):
                    raise ValueError(f"{c.name} · {error}")
                raise ValueError(f"{c.name} needs more space or a feasible port.")
            if c.linked or c.initial or not c.volume or c.volume.manual_m3 != net:
                c = replace(c.manual(), volume=VolumeDefinition(VolumeMode.NET, net))
        chambers.append(c)
    return replace(v, chambers=tuple(chambers)) if tuple(chambers) != v.chambers else v


def split(
    project: Project,
    horizontal: bool,
    other: UUID | None = None,
    *,
    position: int | None = None,
) -> Enclosures:
    designs = project.enclosures
    v = designs.variant
    c = designs.chamber
    if not v or not c:
        raise ValueError("Choose a chamber.")
    box = v.shell or c.cabinet
    if not v.shell and c.volume_mode != VolumeMode.DIMENSIONS:
        raise ValueError("Define the cabinet dimensions first.")
    cell = structure(v).cells.get(c.id) if v.constructed else interior(box)
    if c.id in structure(v).envelopes:
        raise ValueError("Make through partitions before adding internal chambers.")
    if not cell or not box.thickness:
        raise ValueError("Select a constructed chamber and set panel thickness.")
    fresh = other is None
    if other is None:
        designs = add_airspace(project)
        assert designs.chamber
        other = designs.chamber.id
        designs = designs.select_chamber(c.id)
    v = designs.variant
    assert v
    thickness = max(1, round(box.thickness * 1000))
    start, end = cell.span(horizontal)
    pos = position if position is not None else round((start + end - thickness) / 2)
    if fresh:
        names = {r.name for r in v.chambers}

        def title(base: str) -> str:
            n = 2
            name = base
            while name in names:
                name = f"{base} {n}"
                n += 1
            return name

        top = title("Upper chamber" if horizontal else "Left chamber")
        bottom = title("Lower chamber" if horizontal else "Right chamber")
        v = replace(
            v,
            chambers=tuple(
                replace(r, name=top)
                if r.id == other
                else replace(r, name=bottom)
                if r.id == c.id and r.name == "Chamber 1"
                else r
                for r in v.chambers
            ),
        )
    wall = Partition(c.id, other, horizontal, pos, thickness)
    cell.cut(wall)
    # Resolve each envelope in the OLD parent. Replaying a full span or a
    # rear/side attachment in the wrong leaf could silently move the box.
    previous = structure(v)
    children = []
    for item in v.internals:
        if item.source == c.id:
            low, high = previous.envelopes[item.other].span(horizontal)
            if high <= pos:
                item = replace(item, source=other)
            elif low < pos + thickness:
                raise ValueError("Partition intersects an internal chamber.")
        children.append(item)
    mounts = {m.id: m for m in v.mounts}
    for p in components(project, v, box):
        mounts.setdefault(p.id, p.mount)
    v = replace(
        v,
        mounts=tuple(mounts.values()),
        partitions=(*v.partitions, wall),
        braces=tuple(
            replace(b, room=wall.other)
            if b.room == wall.source and b.point[int(wall.horizontal)] < wall.position
            else b
            for b in v.braces
        ),
        internals=tuple(children),
        owners=v.owners or (c.id,) * 3,
    )
    if previous.envelopes != structure(v).envelopes:
        raise ValueError("Partition would move or resize an internal chamber.")
    return designs._update(sync(project, v, require_air=True))


def change_wall(project: Project, wall: Partition) -> Enclosures:
    designs = project.enclosures
    v = designs.variant
    if not v or not any(w.id == wall.id for w in v.partitions):
        raise ValueError("Select the original partition.")
    v = replace(
        v, partitions=tuple(wall if w.id == wall.id else w for w in v.partitions)
    )
    return designs._update(sync(project, v, require_air=True))


def remove_wall(project: Project, wall: Partition) -> Enclosures:
    designs = project.enclosures
    v = designs.variant
    if not v or wall not in v.partitions:
        raise ValueError("Select the original partition.")
    # Promote the surviving subtree. Cuts made in the detached subtree
    # keep their chamber IDs and become splits of the enlarged source.
    remaining = tuple(
        replace(w, source=wall.source) if w.source == wall.other else w
        for w in v.partitions
        if w != wall
    )
    owners = (
        tuple(wall.source if i == wall.other else i for i in v.owners)
        if remaining or v.internals
        else ()
    )
    children = tuple(
        replace(w, source=wall.source) if w.source == wall.other else w
        for w in v.internals
    )
    v = replace(v, partitions=remaining, owners=owners, internals=children)
    v = resolve(project, v, merge=(wall.other, wall.source))
    return designs._update(sync(project, v))


def add_internal(project: Project, other: UUID | None = None) -> Enclosures:
    designs = project.enclosures
    v = designs.variant
    c = designs.chamber
    if not v or not c or (not v.shell and c.volume_mode != VolumeMode.DIMENSIONS):
        raise ValueError("Define the cabinet dimensions first.")
    box = v.shell or c.cabinet
    layout = structure(v)
    parent = layout.cells.get(c.id) if v.constructed else interior(box)
    if not parent or not box.thickness:
        raise ValueError("Select a constructed parent and set the panel thickness.")
    if other is None:
        designs = add_airspace(project)
        assert designs.chamber
        other = designs.chamber.id
    designs = designs.select_chamber(other)
    v = designs.variant
    assert v
    if other == c.id or other in layout.cells:
        raise ValueError("Choose an unallocated chamber.")
    mounts = {m.id: m for m in v.mounts}
    parts = components(project, v, box)
    for p in parts:
        mounts.setdefault(p.id, p.mount)
    t = max(1, round(box.thickness * 1000))
    anchor = next(
        (mounts[p.id] for p in parts if p.chamber == other and p.driver), None
    )
    face = anchor.face if anchor else "front"
    (left, r), (a, b), (f, k) = project_bounds(box, parent.bounds, face)
    for fraction in (0.65, 0.42, 0.25):
        w, h, d = [
            max(2 * t + 1, int(float(length) * fraction))
            for length in (r - left, b - a, k - f)
        ]
        h = min(h, max(w, round(w * 1.35)))
        points = [(anchor.x, anchor.y)] if anchor else []
        points.extend(
            (
                round(float(left) + float(r - left) * x),
                round(float(a) + float(b - a) * y),
            )
            for y in (0.5, 0.25, 0.75, 0.15, 0.85)
            for x in (0.5, 0.25, 0.75)
        )
        for x, y in points:
            try:
                inner = Internal(c.id, other, face, x, y, w, h, d, t)
                new = replace(
                    v,
                    mounts=tuple(mounts.values()),
                    internals=(*v.internals, inner),
                    owners=v.owners or (c.id,) * 3,
                )
                fitted = sync(project, new, require_air=True)
            except ValueError:
                continue
            chamber = fitted.chamber
            desired = v.chamber.volume if v.chamber else None
            if chamber and desired and desired.manual_m3:
                try:
                    return fit_internal(
                        replace(project, enclosures=designs._update(fitted)),
                        fitted,
                        chamber,
                        desired.manual_m3,
                        "depth",
                    )
                except ValueError:
                    # Keep an editable proposal. The inspector compares the old
                    # target with the actual air available in this construction.
                    return designs._update(fitted)
            return designs._update(fitted)
    raise ValueError("No free space. Check parent dimensions, displacements and ports.")


def change_internal(project: Project, inner: Internal) -> Enclosures:
    designs = project.enclosures
    v = designs.variant
    if not v or not any(
        w.other == inner.other and w.source == inner.source for w in v.internals
    ):
        raise ValueError("Select an internal chamber.")
    new = replace(
        v, internals=tuple(inner if w.other == inner.other else w for w in v.internals)
    )
    return designs._update(sync(project, new, require_air=True))


def detach(project: Project, inner: Internal) -> Enclosures:
    designs = project.enclosures
    v = designs.variant
    if (
        not v
        or inner not in v.internals
        or any(w.source == inner.other for w in v.internals)
    ):
        raise ValueError("Detach nested chambers first.")
    remaining = tuple(w for w in v.internals if w != inner)
    owners = (
        tuple(inner.source if i == inner.other else i for i in v.owners)
        if remaining or v.partitions
        else ()
    )
    new = replace(v, internals=remaining, owners=owners)
    new = resolve(project, new, merge=(inner.other, inner.source))
    return designs._update(sync(project, new, require_air=True))


def air_step(v: Variant, layout: Layout, room: UUID, axis: int) -> Decimal:
    """Air gained per mm. Full-span children grow with their parent."""
    cell = layout.cells[room]
    low, high = cell.bounds[axis - 1]
    variable = cell.gross
    for child in v.internals:
        if child.source != room:
            continue
        axes = tuple(abs(n) for n in VIEWS[child.face])
        if child.full[axes.index(axis)]:
            variable -= layout.envelopes[child.other].gross
    step = variable / (high - low)
    if v.braces and v.shell:
        for stock in bracing(v, v.shell).stock.values():
            if stock.brace.room == room:
                step -= stock.growth(axis - 1)
        if step <= 0:
            raise ValueError("Check brace clearances before resizing.")
    return step


def fit_internal(
    project: Project, v: Variant, c: Chamber, target: Decimal, axis: str
) -> Enclosures:
    """Invert the clear cross-section, then verify discrete shared-wall transitions."""
    box = v.shell
    assert box
    layout = structure(v)
    w = next(i for i in v.internals if i.other == c.id)
    index = ("width", "height", "depth").index(axis)
    if w.full[index]:
        raise ValueError("Choose an unbound dimension.")
    cell = layout.cells[c.id]
    a, b = project_bounds(box, cell.bounds, w.face)[index]
    lo, hi = project_bounds(box, layout.cells[w.source].bounds, w.face)[index]
    centre = (w.x, w.y, None)[index]
    limit = (
        hi - lo
        if centre is None
        else 2 * min(Decimal(centre) - lo, hi - Decimal(centre))
    )
    step = air_step(v, layout, c.id, abs(VIEWS[w.face][index]))
    account = ledger(project, v)[c.id]
    duct = account.ducts
    if c.principle == Principle.REFLEX:
        panel, thickest = duct_panel(v, c)
        result = port_result(c.port, panel, target, direct=True, minimum_m=thickest)
        if result.displacement_m3 is not None:
            duct = result.displacement_m3
    clear = (b - a) + (target + account.fixed + duct - account.gross) / step
    ideal = clear + w.thickness * (1 if centre is None else 2)
    candidates = []
    for n in {int(limit), int(limit) - 1, int(ideal), int(ideal) + 1}:
        try:
            changed = change_internal(
                project,
                replace(w, width=n)
                if index == 0
                else replace(w, height=n)
                if index == 1
                else replace(w, depth=n),
            )
        except ValueError:
            continue
        chamber = changed.chamber
        if chamber and chamber.volume and chamber.volume.manual_m3 is not None:
            candidates.append((abs(chamber.volume.manual_m3 - target), changed))
    if not candidates or min(e for e, _ in candidates) > step:
        raise ValueError(
            "Target cannot be reached. Check shared walls and available space."
        )
    return min(candidates, key=lambda pair: pair[0])[1]


def fit_room(
    project: Project, target: Decimal, wall_id: UUID | str | None
) -> Enclosures:
    """Compare realizable integer positions by forward evaluation of both sides."""
    designs = project.enclosures
    v = designs.variant
    c = designs.chamber
    if not v or not c or not target.is_finite() or target <= 0:
        raise ValueError("Enter a positive chamber volume.")
    layout = structure(v)
    if c.id not in layout.cells or target > sum(
        (b.gross for b in layout.cells.values()), Decimal()
    ):
        raise ValueError("Requested volume exceeds the available space.")
    if c.id in layout.envelopes:
        return fit_internal(
            project, v, c, target, wall_id if isinstance(wall_id, str) else "depth"
        )
    cell = layout.cells[c.id]
    adjacent = layout.adjacent(c.id)
    if len(adjacent) == 1:
        wall_id = adjacent[0]
    if wall_id not in adjacent:
        raise ValueError("Choose an adjacent partition.")
    wall = next(w for w in v.partitions if w.id == wall_id)
    account = ledger(project, v)[c.id]
    a, b = cell.span(wall.horizontal)
    step = air_step(v, layout, c.id, 2 if wall.horizontal else 1)
    sign = 1 if wall.position == b else -1
    ducts = account.ducts
    if c.principle == Principle.REFLEX:
        panel, thickest = duct_panel(v, c)
        revised = port_result(c.port, panel, target, direct=True, minimum_m=thickest)
        if revised.displacement_m3 is not None:
            ducts = revised.displacement_m3
    exact_position = (
        wall.position + sign * (target + account.fixed + ducts - account.gross) / step
    )
    candidates = []
    for pos in range(int(exact_position) - 1, int(exact_position) + 3):
        try:
            updated = change_wall(project, replace(wall, position=pos))
        except ValueError:
            continue
        current = updated.chamber
        if current and current.volume and current.volume.manual_m3 is not None:
            candidates.append((abs(current.volume.manual_m3 - target), updated))
    if not candidates or min(d for d, _ in candidates) > step:
        raise ValueError(
            "Requested volume does not fit. Check adjacent chambers and ports."
        )
    return min(candidates, key=lambda pair: pair[0])[1]
