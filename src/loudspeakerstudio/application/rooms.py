"""Resolve mounted hardware against the connected physical air regions."""

from dataclasses import replace
from uuid import UUID

from loudspeakerstudio.models.cabinet import Cabinet
from loudspeakerstudio.models.circuits import DriverElement
from loudspeakerstudio.models.enclosure import (
    MAX_OPENINGS,
    Chamber,
    Instance,
    Principle,
    Role,
    Variant,
    VolumeDefinition,
    VolumeMode,
    physical_ids,
)
from loudspeakerstudio.models.mounting import (
    Check,
    Part,
    brace_check,
    check_room,
    surface,
    xyz,
)
from loudspeakerstudio.models.partitions import Layout, subdivide
from loudspeakerstudio.models.ports import Port, Shape
from loudspeakerstudio.models.project import Project
from loudspeakerstudio.models.volume import bracing

from . import component_fields
from .construction import components


def destination(box: Cabinet, layout: Layout, part: Part) -> UUID | None:
    """Locate the mouth in 3D. A continuous opening must also clear every panel."""
    m = part.mount
    entry = surface(box, m.face).near + 1e-6
    home = layout.locate(xyz(box, m, entry))
    if not part.driver and part.depth and part.depth > entry:
        end = layout.locate(xyz(box, m, part.depth - 1e-6))
        if end != home:
            return None
    if (
        home
        and check_room(
            box, replace(part, chamber=home), layout, Check((), ())
        ).collisions
    ):
        return None
    return home


def resolve(
    project: Project, v: Variant, *, merge: tuple[UUID, UUID] | None = None
) -> Variant:
    """Retain one chamber per connected region, including the last unsplit shell."""
    box = v.shell
    if not box or not box.geometry().clear:
        return v
    layout = subdivide(box, v.partitions, v.internals)
    fallback = merge[1] if merge else v.chambers[0].id
    ids = set(layout.cells) or {fallback}
    if fallback not in ids:
        fallback = next(iter(layout.cells))
    rooms = {c.id: c for c in v.chambers}
    by_id = {p.id: p for p in components(project, v, box)}
    mounts = {m.id: m for m in v.mounts}
    for part in by_id.values():
        mounts.setdefault(part.id, part.mount)

    def home(uid: UUID, old: UUID) -> UUID:
        if layout.cells and uid in by_id:
            found = destination(box, layout, by_id[uid])
            if found:
                return found
        return old if old in ids else fallback

    units: dict[UUID, list[Instance]] = {key: [] for key in ids}
    ports: dict[UUID, list[tuple[UUID, Port]]] = {key: [] for key in ids}
    active: set[UUID] = set()
    groups = {
        frozenset(i.id for i in c.drivers): c.connection
        for c in v.chambers
        if c.drivers
    }
    sources: dict[UUID, Chamber] = {}
    for c in v.chambers:
        if c.principle == Principle.REFLEX and c.port.count > MAX_OPENINGS:
            raise ValueError("Too many ports for automatic assignment.")
        passive = c.principle == Principle.PASSIVE or c.hybrid
        for inst in c.instances:
            target = home(inst.id, c.id)
            units[target].append(inst)
            if inst.role == Role.RADIATOR and passive:
                active.add(target)
                sources.setdefault(target, c)
        for key, p in c.ducts:
            ports[home(key, c.id)].append((key, p))
    result = []
    for uid, c in rooms.items():
        if uid not in ids:
            continue
        if uid in sources and not c.radiators:
            source = sources[uid]
            c = replace(
                c,
                radiator_mode=source.radiator_mode,
                radiator_target_hz=source.radiator_target_hz,
                radiator_qa=source.radiator_qa,
                radiator_ql=source.radiator_ql,
            )
        updated = c.with_instances(tuple(units[uid])).installed(
            tuple(ports[uid]), uid in active
        )
        # Equal rectangular openings can enter the room with opposite local axes.
        # Canonicalize the common bore without turning the physical cutouts.
        if not updated.individual and updated.port.shape == Shape.RECT:
            for key, duct in ports[uid]:
                if duct.width_m != updated.port.width_m and key in mounts:
                    mounts[key] = replace(mounts[key], rotated=not mounts[key].rotated)
        drivers = frozenset(i.id for i in updated.drivers)
        if drivers in groups and updated.connection != groups[drivers]:
            updated = replace(updated, connection=groups[drivers])
        if not layout.cells:
            updated = replace(
                updated.manual(),
                cabinet=box,
                volume=updated.plan or VolumeDefinition(VolumeMode.DIMENSIONS, None),
                plan=None,
            )
        result.append(updated)
    selected = v.selected if v.selected in ids else fallback
    valid = set(physical_ids(tuple(result), v.independent))
    new = replace(
        v,
        chambers=tuple(result),
        braces=tuple(
            b if b.room in ids else replace(b, room=fallback) for b in v.braces
        ),
        selected=selected,
        shell=box if layout.cells else None,
        mounts=tuple(m for m in mounts.values() if m.id in valid),
    )
    return v if new == v else new


def protect_links(before: Project, after: Project) -> Project:
    """Never let an old link follow the surviving ID into unrelated hardware."""
    prior = {v.id: v for v in before.enclosures.variants}
    uncertain = set()
    for current in after.enclosures.variants:
        old = prior.get(current.id)
        if not old or current is old or not (old.shell or current.shell):
            continue
        by_room = {r.id: {i.id for i in r.drivers} for r in current.chambers}
        for c in old.chambers:
            ids = {i.id for i in c.drivers}
            if ids and c.id in by_room and not ids.issubset(by_room[c.id]):
                uncertain.add((current.id, c.id))
    if not uncertain:
        return after
    for version in after.crossover_versions.versions:
        revised = version
        for part in version.circuit.components:
            if (
                isinstance(part, DriverElement)
                and (link := part.extension)
                and (link.design, link.chamber) in uncertain
            ):
                revised = component_fields.update(
                    revised, replace(part, extension=replace(link, chamber=None))
                )
        if revised is not version:
            after = after.update_version(revised)
    return after


def geometry_error(project: Project, c: Chamber) -> str:
    """An ambiguous penetration cannot be treated as an acoustic connection."""
    for v in project.enclosures.variants:
        if (
            v.braces
            and (v.shell or c.volume_mode == VolumeMode.DIMENSIONS)
            and any(r.id == c.id for r in v.chambers)
        ):
            box = v.shell or c.cabinet
            assembly = bracing(v, box)
            for brace in v.braces:
                if brace.room == c.id and brace.id in assembly.errors:
                    return assembly.errors[brace.id]
            for part in components(project, v, box):
                if part.chamber in (None, c.id):
                    collisions = brace_check(
                        box, part, assembly, Check((), ())
                    ).collisions
                    if collisions:
                        return part.name + " · " + collisions[0]
        if (
            not v.shell
            or not v.constructed
            or not any(r.id == c.id for r in v.chambers)
        ):
            continue
        layout = subdivide(v.shell, v.partitions, v.internals)
        for part in components(project, v, v.shell):
            if part.chamber == c.id and destination(v.shell, layout, part) != c.id:
                check = check_room(v.shell, part, layout, Check((), ()))
                return (
                    part.name
                    + " · "
                    + (
                        check.collisions[0]
                        if check.collisions
                        else "Check the chamber opening."
                    )
                )
    return ""
