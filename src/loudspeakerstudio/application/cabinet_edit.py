"""Pure placement proposals for the cabinet canvas. Lengths are millimetres."""

from dataclasses import replace
from math import ceil
from uuid import UUID

from loudspeakerstudio.models import DriverElement, Project
from loudspeakerstudio.models.cabinet import Cabinet
from loudspeakerstudio.models.enclosure import (
    Chamber,
    Enclosures,
    Instance,
    Mount,
    Principle,
    Role,
    Variant,
)
from loudspeakerstudio.models.mounting import (
    Part,
    brace_check,
    check_part,
    check_room,
    surface,
    xyz,
)
from loudspeakerstudio.models.partitions import Cell, Internal, interior
from loudspeakerstudio.models.partitions import project as local
from loudspeakerstudio.models.ports import Port, TuningMode
from loudspeakerstudio.models.volume import bracing

from .chambers import fit_internal, structure, sync
from .construction import add_airspace, components, remove_airspace


def primary(v: Variant) -> UUID | None:
    """Cabinet owns the original acoustic space unless divided by a through cut."""
    if v.partitions or not v.chambers:
        return None
    if not v.shell:
        return v.selected
    if v.internals:
        return v.internals[0].source
    return v.chambers[0].id


def linked(p: Project, room: UUID) -> bool:
    return any(
        isinstance(element, DriverElement)
        and element.extension is not None
        and element.extension.chamber == room
        for version in p.crossover_versions.versions
        for element in version.circuit.components
    )


def drop_room(p: Project) -> Enclosures:
    v = p.enclosures.variant
    c = p.enclosures.chamber
    if (
        not v
        or not c
        or c.id == primary(v)
        or c.id in structure(v).cells
        or linked(p, c.id)
    ):
        raise ValueError("Detach construction and resolve crossover links first.")
    return remove_airspace(p)


def remove_port(d: Enclosures, uid: UUID) -> Enclosures:
    """Equal ducts have numbered slots. Preserve every surviving mount."""
    v = d.variant
    c = d.chamber
    if not c or not v or c.principle != Principle.REFLEX:
        raise ValueError("Choose a bass reflex port.")
    if uid not in c.openings:
        raise ValueError("Select an installed port.")
    updated = c.manual().installed(
        tuple(item for item in c.ducts if item[0] != uid), c.hybrid
    )
    result = d._edit(updated)
    current = result.variant
    assert current
    return result._update(
        replace(current, mounts=tuple(m for m in current.mounts if m.id != uid))
    )


def port_template(p: Project, c: Chamber) -> Port:
    """Reuse physical dimensions or seed an editable stock port."""
    if c.ducts or c.port.diameter_m or c.port.width_m:
        return c.port
    from loudspeakerstudio.simulation.port_design import BORES_MM

    from .box_alignment import port_advice

    suggestion = port_advice(replace(c, port=replace(c.port, wall_m=0.002)), p)
    if suggestion and suggestion.geometry.physical_m:
        return replace(
            suggestion.port,
            mode=TuningMode.FIXED,
            length_m=float(suggestion.geometry.physical_m),
            count=1,
            auto_size=False,
        )
    bore = next(size for size in BORES_MM if size >= 50)
    return replace(
        c.port,
        diameter_m=bore / 1000,
        wall_m=0.002,
        length_m=0.1,
        mode=TuningMode.FIXED,
        count=1,
        auto_size=False,
    )


def install(
    p: Project,
    m: Mount,
    visible: tuple[Mount, ...],
    driver: UUID | None,
    role: Role,
    back: bool,
    templates: dict[UUID, Port],
) -> Enclosures:
    """Stage by entry face before full geometry validation."""
    d = p.enclosures
    v = d.variant
    assert v and v.chamber
    c = v.chamber
    if v.shell and v.constructed and not back:
        surface_mm = surface(v.shell, m.face)
        uid = structure(v).locate(xyz(v.shell, m, surface_mm.near + 1e-6))
        if uid is None:
            raise ValueError("Opening meets a partition or an internal wall.")
        d = d.select_chamber(uid)
        selected = d.chamber
        assert selected
        c = selected
    if driver:
        if p.chamber_role(driver) != role:
            raise ValueError("Choose a chassis matching this tool.")
        unit = Instance(driver, role, id=m.id)
        if back:
            d = d._update(replace(v, independent=(*v.independent, unit)))
        else:
            if role == Role.RADIATOR and c.radiators:
                if c.legacy_radiators or c.radiators[0].driver_id != driver:
                    raise ValueError("Use the existing radiator model in this chamber.")
                unit = replace(unit, added_kg=c.radiators[0].added_kg)
            passive = (
                role == Role.RADIATOR or c.principle == Principle.PASSIVE or c.hybrid
            )
            c = (
                c.manual()
                .with_instances((*c.instances, unit))
                .installed(c.ducts, passive)
            )
            d = d._edit(c)
    else:
        if c.id not in templates:
            templates[c.id] = port_template(p, c)
        port = templates[c.id]
        c = c.manual().installed(
            (*c.ducts, (m.id, port)), c.principle == Principle.PASSIVE or c.hybrid
        )
        d = d._edit(c)
    return d.keep_dimensions().place(m, visible)


def internal_size(
    box: Cabinet,
    parent: Cell,
    face: str,
    x: int,
    y: int,
    driver: Part | None,
    rotate: bool,
    snap: int,
) -> tuple[int, int, int, int, int, bool, bool]:
    """Propose a whole-mm envelope without creating any chamber or panel."""
    if not box.thickness:
        raise ValueError("Set panel thickness.")
    t = max(1, round(box.thickness * 1000))
    limits = local(box, parent.bounds, face)
    span = [int(b - a) for a, b in limits]
    sizes = [max(2 * t + 1, round(n / 2)) for n in span]
    sizes[1] = min(sizes[1], max(sizes[0], sizes[0] * 3 // 2))
    if driver:
        if driver.mount.face != face:
            raise ValueError("Use the driver's mounting face.")
        for j, (frame, hole) in enumerate(
            ((driver.width, driver.cut), (driver.height, driver.cut_height))
        ):
            if frame or hole:
                sizes[j] = ceil(max(frame or 0, hole or 0)) + 2 * t
        if driver.depth:
            sizes[2] = max(sizes[2], ceil(driver.depth) + t)
        if abs(x - driver.mount.x) <= snap:
            x = driver.mount.x
        if abs(y - driver.mount.y) <= snap:
            y = driver.mount.y
    if rotate:
        sizes[0], sizes[1] = sizes[1], sizes[0]
    centres = [x, y]
    full = []
    for j, (a, b) in enumerate(limits[:2]):
        full.append(sizes[j] >= span[j])
        if full[-1]:
            sizes[j] = span[j]
            centres[j] = round((a + b) / 2)
        elif snap:
            # Outer edges can be half-integral. Snap to whole-mm centres.
            half = sizes[j] / 2
            near = min(
                (ceil(float(a) + half), round((a + b) / 2), int(float(b) - half)),
                key=lambda n: abs(n - centres[j]),
            )
            if abs(near - centres[j]) <= snap:
                centres[j] = near
    return centres[0], centres[1], sizes[0], sizes[1], sizes[2], full[0], full[1]


def propose_internal(
    p: Project,
    box: Cabinet,
    face: str,
    x: int,
    y: int,
    other: UUID | None,
    driver: Part | None,
    rotate: bool,
    snap: int,
) -> Enclosures:
    """Respect measured envelopes and use one panel thickness as editable margin."""
    d = p.enclosures
    v = d.variant
    c = d.chamber
    if not v or not c or not box.thickness:
        raise ValueError("Set panel thickness.")
    parent = structure(v).cells.get(c.id) if v.constructed else interior(box)
    if not parent:
        raise ValueError("Choose the containing chamber.")
    if other is None:
        d = add_airspace(p)
        assert d.chamber
        other = d.chamber.id
    d = d.select_chamber(other)
    v = d.variant
    assert v and v.chamber
    if other == c.id or other in structure(v).cells:
        raise ValueError("This chamber already has a construction.")
    x, y, width, height, depth, full_width, full_height = internal_size(
        box, parent, face, x, y, driver, rotate, snap
    )
    item = Internal(
        c.id,
        other,
        face,
        x,
        y,
        width,
        height,
        depth,
        max(1, round(box.thickness * 1000)),
        full_width,
        full_height,
    )
    mounts = {m.id: m for m in v.mounts}
    for part in components(p, v, box):
        mounts.setdefault(part.id, part.mount)
    desired = v.chamber.volume
    new = replace(
        v,
        mounts=tuple(mounts.values()),
        internals=(*v.internals, item),
        owners=v.owners or (c.id,) * 3,
    )
    result = d._update(sync(p, new, require_air=True))
    if (
        driver
        and result.chamber
        and not any(i.id == driver.id for i in result.chamber.drivers)
    ):
        raise ValueError("Place the chamber around the entire driver opening.")
    fitted = result.variant
    assert fitted and fitted.chamber
    if desired and desired.manual_m3:
        result = fit_internal(
            replace(p, enclosures=result),
            fitted,
            fitted.chamber,
            desired.manual_m3,
            "depth",
        )
    return result


def conflict(
    box: Cabinet, v: Variant, parts: list[Part], prior: dict[UUID, tuple[str, ...]]
) -> str:
    """Block new collisions. Existing unrelated problems remain visible."""
    layout = structure(v)
    assembly = bracing(v, box)
    if assembly.error:
        return assembly.error
    for part in parts:
        check = check_room(box, part, layout, check_part(box, part, parts))
        check = brace_check(box, part, assembly, check)
        for issue in check.collisions:
            if issue not in prior.get(part.id, ()):
                return part.name + " · " + issue
    return ""
