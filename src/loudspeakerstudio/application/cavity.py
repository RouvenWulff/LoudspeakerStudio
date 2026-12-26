"""Project the actual cabinet into a rigid reference, never infer shape from litres."""

from dataclasses import dataclass, replace
from math import pi, sqrt
from uuid import UUID

from loudspeakerstudio.models.enclosure import Chamber, Principle, Variant, VolumeMode
from loudspeakerstudio.models.mounting import xyz
from loudspeakerstudio.models.partitions import VIEWS, Bounds, interior
from loudspeakerstudio.models.project import Project
from loudspeakerstudio.simulation.modes import Aperture, Vector

from .chambers import structure
from .construction import components
from .rooms import geometry_error


@dataclass(frozen=True)
class Cavity:
    lengths: Vector
    sources: tuple[tuple[str, Aperture], ...]
    note: str
    approximate: bool
    ids: tuple[UUID, ...]
    bounds: Bounds
    pieces: tuple[Bounds, ...]


def cavity(project: Project, v: Variant, c: Chamber) -> Cavity:
    box = v.shell or c.cabinet
    if not v.shell and c.volume_mode == VolumeMode.NET or not box.geometry().clear:
        raise ValueError("Cabinet dimensions are required for modal analysis.")
    if v.shell and not v.constructed and len(v.chambers) > 1:
        raise ValueError("Define physical chamber boundaries in Cabinet Designer.")
    error = geometry_error(project, c)
    if error:
        raise ValueError(error)
    layout = structure(v)
    cell = layout.cells.get(c.id) if v.constructed else interior(box)
    if not cell:
        raise ValueError("Missing physical chamber boundaries.")
    pieces = layout.air.get(c.id, [cell.bounds])
    if not pieces:
        raise ValueError("No clear air space.")
    bounds = pieces[0] if len(pieces) == 1 else cell.bounds
    approximate = len(pieces) > 1 or any(b.room == c.id for b in v.braces)
    w, h, d = (float(b - a) / 1000 for a, b in bounds)
    lengths = w, h, d
    sources = []
    ids = []
    notes = ["Rigid closed reference · empty cavity."]
    if c.principle != Principle.CLOSED:
        notes.append("Port or radiator treated as sealed. No tuning or radiation.")
    if approximate:
        notes.append("Idealized envelope only · internal obstacles ignored.")
    saved = {m.id for m in v.mounts}
    for part in components(project, replace(v, selected=c.id), box):
        if part.chamber != c.id:
            continue
        face = part.mount.face
        u, t, n = (abs(i) - 1 for i in VIEWS[face])
        if part.driver:
            label = "PR" if part.radiator else "Driver"
            inward = (box.panel(face) or 0) * 1000
            width = height = 2 * sqrt(part.area / pi) if part.area else 0.0
        else:
            label = "Port"
            if (
                not part.depth
                or not part.cut
                or not part.cut_height
                or part.wall is None
            ):
                notes.append("Incomplete port omitted.")
                continue
            inward = part.depth
            width = (part.cut - 2 * part.wall) / 1000
            height = (part.cut_height - 2 * part.wall) / 1000
        x, y, z = (
            (a - float(b[0])) / 1000
            for a, b in zip(xyz(box, part.mount, inward), bounds, strict=True)
        )
        source = Aperture(
            (x, y, z), (u, t, n), width, height, bool(part.driver) or part.round
        )
        try:
            source.mean(lengths, (1, 0, 0))
        except ValueError as exc:
            notes.append(f"{label} omitted · {exc}")
            continue
        label += " · " + ("Sd" if part.area else "point" if part.driver else "mouth")
        if part.id not in saved:
            label += " · proposed"
        ids.append(part.id)
        sources.append((label, source))
    return Cavity(
        lengths,
        tuple(sources),
        " ".join(dict.fromkeys(notes)),
        approximate,
        tuple(ids),
        bounds,
        tuple(pieces),
    )
