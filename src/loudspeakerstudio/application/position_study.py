"""Position-only experiments. Preserve inactive components and chamber ownership."""

from dataclasses import replace

from loudspeakerstudio.models.enclosure import Enclosures, Mount
from loudspeakerstudio.models.mounting import brace_check, check_part, check_room
from loudspeakerstudio.models.project import Project
from loudspeakerstudio.models.volume import bracing

from .chambers import structure
from .construction import components
from .rooms import destination


def reposition(project: Project, m: Mount) -> Enclosures:
    """Validate a temporary move without routing a component to another chamber."""
    d = project.enclosures
    v, c = d.variant, d.chamber
    if not v or not c:
        raise ValueError("Select an acoustic chamber.")
    box = v.shell or c.cabinet
    parts = components(project, v, box)
    original = next((p for p in parts if p.id == m.id and p.chamber == c.id), None)
    if (
        not original
        or replace(m, face=original.mount.face, x=original.mount.x, y=original.mount.y)
        != original.mount
    ):
        raise ValueError("Select a component of this chamber.")
    if not original.driver and box.panel(m.face) != box.panel(original.mount.face):
        raise ValueError("Change ports across unequal panels in Cabinet Designer.")
    if m == original.mount:
        return d
    moved = replace(original, mount=m)
    layout = structure(v)
    check = check_part(box, moved, parts)
    if v.constructed:
        check = check_room(box, moved, layout, check)
        if destination(box, layout, moved) != c.id:
            raise ValueError(check.text or "Keep the opening inside its chamber.")
    check = brace_check(box, moved, bracing(v, box), check)
    if check.collisions:
        raise ValueError(check.text)
    return d.place(m, tuple(p.mount for p in parts))
