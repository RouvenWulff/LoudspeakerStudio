"""Translate a design to physical parts without changing its acoustic model."""

from dataclasses import dataclass, replace
from decimal import Decimal
from uuid import UUID

from loudspeakerstudio.models.cabinet import EXTRAS, Cabinet, exact
from loudspeakerstudio.models.enclosure import (
    MAX_OPENINGS,
    Enclosures,
    Instance,
    Mount,
    Principle,
    Role,
    Variant,
    VolumeDefinition,
    VolumeMode,
)
from loudspeakerstudio.models.mounting import Part, propose
from loudspeakerstudio.models.ports import Shape, TuningMode, port_result
from loudspeakerstudio.models.project import Project
from loudspeakerstudio.models.volume import balance, effective_volume, resolve_port


def add_airspace(project: Project) -> Enclosures:
    """Promote one cabinet to shared construction on explicit request only."""
    designs = project.enclosures
    v = designs.variant
    c = designs.chamber
    if not v or not c or (not v.shell and len(v.chambers) > 1):
        raise ValueError("Select one cabinet first.")
    if not v.shell:
        chamber = c
        if c.volume_mode == VolumeMode.DIMENSIONS:
            value = effective_volume(c, project).net_m3
            if value is None:
                raise ValueError("Resolve the current net volume first.")
            chamber = replace(
                c, plan=c.volume, volume=VolumeDefinition(VolumeMode.NET, value)
            )
        designs = designs._update(replace(v, shell=c.cabinet, chambers=(chamber,)))
    return designs.add_chamber()


def remove_airspace(project: Project) -> Enclosures:
    designs = project.enclosures
    v = designs.variant
    if not v or not v.shell or len(v.chambers) < 2:
        raise ValueError("Keep the last chamber.")
    result = designs.delete_chamber()
    remaining = result.variant
    assert remaining
    if len(remaining.chambers) == 1:
        c = remaining.chambers[0]
        return result._update(
            replace(remaining, shell=None, chambers=(replace(c, cabinet=v.shell),))
        )
    return result


def mm(value: float | Decimal | None) -> float | None:
    return float(value) * 1000 if value is not None else None


def _driver(project: Project, i: Instance, owner: UUID | None) -> Part:
    driver = project.get_driver(i.driver_id)
    d = driver.definition
    spec = d.specifications
    frame = driver.frame
    size = mm(spec.diameter_m)
    cut = mm(spec.cutout_m)
    area = d.thiele_small.sd_m2 if d.thiele_small else None
    return Part(
        Mount(i.id, "front", 0, 0),
        driver.name,
        owner,
        i.driver_id,
        frame.frame_width if frame.rectangular else size,
        frame.frame_height if frame.rectangular else size,
        frame.opening_width if frame.slot else cut,
        frame.opening_height if frame.slot else cut,
        mm(spec.depth_m),
        flange=mm(spec.flange_m),
        round=not frame.rectangular,
        rectangular_cut=frame.slot,
        radiator=i.role == Role.RADIATOR,
        area=float(area) if area else None,
    )


def components(project: Project, v: Variant, box: Cabinet) -> list[Part]:
    """Legacy variants retain independent geometries, including inactive parts."""
    parts: list[Part] = []
    for c in v.chambers:
        if not v.shell and c.id != v.selected:
            continue
        parts.extend(_driver(project, i, c.id) for i in c.active_instances)
        if c.principle != Principle.REFLEX:
            continue
        for uid, p in c.ducts:
            length = (
                mm(p.length_m)
                if p.mode == TuningMode.FIXED
                else mm(
                    resolve_port(replace(c, port=p, individual=()), project).physical_m
                )
            )
            circular = p.shape == Shape.ROUND
            w = mm(p.diameter_m if circular else p.width_m)
            h = mm(p.diameter_m if circular else p.height_m)
            wall = mm(p.wall_m)
            width = w + 2 * wall if w and wall is not None else None
            height = h + 2 * wall if h and wall is not None else None
            parts.append(
                Part(
                    Mount(uid, "rear", 0, 0),
                    "Bass Reflex Port",
                    c.id,
                    None,
                    width,
                    height,
                    width,
                    height,
                    length,
                    circular,
                    wall=wall,
                )
            )
    parts.extend(_driver(project, i, None) for i in v.independent)
    saved = {m.id: m for m in v.mounts}
    located = {p.id: replace(p, mount=saved[p.id]) for p in parts if p.id in saved}
    ready = bool(box.geometry().outer)
    for part in parts:
        if part.id not in located:
            located[part.id] = (
                propose(box, part, list(located.values()))
                if ready and len(located) < 128
                else part
            )
    result = []
    for original in parts:
        part = located[original.id]
        if part.mount.rotated:
            part = replace(
                part,
                width=part.height,
                height=part.width,
                cut=part.cut_height,
                cut_height=part.cut,
            )
        result.append(part)
    return result


@dataclass(frozen=True)
class Allocation:
    available: Decimal | None
    assigned: Decimal
    occupied: Decimal
    missing: bool

    @property
    def remaining(self) -> Decimal | None:
        return (
            self.available - self.assigned - self.occupied
            if self.available is not None
            else None
        )


def allocation(
    project: Project, v: Variant, placed: list[Part] | None = None
) -> Allocation:
    """Net targets plus known displacements. Count common extras once."""
    box = v.shell
    assert box
    gross = box.geometry().gross
    if v.constructed:
        from .chambers import ledger, structure

        accounts = ledger(project, v)
        wood = sum((b.gross for b in structure(v).boards.values()), Decimal())
        layout = structure(v)
        wood += sum((layout.material(uid) for uid in layout.envelopes), Decimal())
        return Allocation(
            gross,
            sum((a.net or Decimal() for a in accounts.values()), Decimal()),
            wood + sum((a.ducts + a.fixed for a in accounts.values()), Decimal()),
            any(a.missing or a.net is None for a in accounts.values())
            or len(accounts) < len(v.chambers),
        )
    faces = {
        p.id: p.mount.face
        for p in (components(project, v, box) if placed is None else placed)
    }
    assigned = Decimal(0)
    missing = False
    values: list[Decimal | None] = []
    for key in EXTRAS:
        item = getattr(box, key)
        values.append(exact(item) if item is not None else None)
    for i in v.independent:
        item = project.get_driver(i.driver_id).definition.specifications.displacement_m3
        values.append(exact(item) if item is not None else None)
    for c in v.chambers:
        net = effective_volume(c, project).net_m3
        missing |= net is None
        if net:
            assigned += net
        b = balance(c, project)
        values.extend((b.drivers, b.radiators))
        if c.principle == Principle.REFLEX:
            # Measure each penetration on its own panel using the existing
            # fixed-length duct resolver, independent of the air allocation.
            length = resolve_port(c, project).physical_m
            if length is None or c.port.count > MAX_OPENINGS:
                values.append(None)
            else:
                duct = replace(
                    c.port, count=1, length_m=float(length), mode=TuningMode.FIXED
                )
                for uid in c.openings:
                    face = faces.get(uid, "front")
                    mounted = Cabinet(front=box.panel(face))
                    values.append(
                        port_result(duct, mounted, net, direct=True).displacement_m3
                    )
        missing |= any(
            i.displacement_m3 is None
            and project.get_driver(
                i.driver_id
            ).definition.specifications.displacement_m3
            is None
            for i in c.active_instances
        )
    return Allocation(
        gross,
        assigned,
        sum((v for v in values if v is not None), Decimal(0)),
        missing or None in values,
    )
