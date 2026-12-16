"""Atomic schematic edits. Validate a complete replacement before session adoption."""

from dataclasses import replace
from enum import Enum
from itertools import pairwise
from uuid import UUID, uuid4

from loudspeakerstudio import models as m
from loudspeakerstudio.models.schematic import Layout, Placement, Point, Route, Target


class Tool(Enum):
    """Placement keys and artwork types. Ground has no electrical component."""

    R = m.Resistor
    L = m.Inductor
    C = m.Capacitor
    G = None
    D = m.DriverElement


def default_angle(kind: type[m.Component] | None) -> int:
    """The upward cone turns right and the left positive lead turns up."""
    return 90 if kind in (m.DriverElement, m.ACVoltageSource) else 0


def toggle_angle(kind: type[m.Component] | None, angle: int) -> int:
    """Pair the default with its clockwise alternative and the two legacy turns."""
    step = 90 if (angle - default_angle(kind)) % 180 == 0 else -90
    return (angle + step) % 360


def _part(tool: Tool, circuit: m.Circuit) -> m.Component:
    used = {c.reference.strip().casefold() for c in circuit.components}
    n = 1
    while f"{tool.name}{n}".casefold() in used:
        n += 1
    ref = f"{tool.name}{n}"
    if tool is Tool.R:
        return m.Resistor(reference=ref, resistance_ohm=1)
    if tool is Tool.L:
        return m.Inductor(reference=ref, inductance_h=1e-3)
    if tool is Tool.C:
        return m.Capacitor(reference=ref, capacitance_f=1e-5)
    if tool is Tool.D:
        return m.DriverElement(reference=ref)
    raise ValueError("Unsupported component")


def insert(
    v: m.CrossoverVersion, tool: Tool, point: Point, angle: int | None
) -> tuple[m.CrossoverVersion, UUID]:
    """Allocate identities only on confirmation. Coincidence never joins nodes."""
    if not isinstance(tool, Tool):
        raise ValueError("Unsupported placement tool.")
    c = v.circuit
    layout = v.layout or Layout.inventory(c)
    if angle is None:
        angle = default_angle(tool.value)
    if tool is Tool.G:
        if c.ground_node_id is None:
            ground = m.CircuitNode()
            c = replace(c, nodes=(*c.nodes, ground), ground_node_id=ground.node_id)
        owner = uuid4()
        layout = replace(
            layout, grounds=(*layout.grounds, Placement(owner, point, angle))
        )
    else:
        part = _part(tool, c)
        owner = part.component_id
        c = replace(c, components=(*c.components, part))
        layout = replace(layout, parts=(*layout.parts, Placement(owner, point, angle)))
    if max(len(layout.parts), len(layout.grounds), len(c.nodes)) > 8192:
        raise ValueError("Project file capacity reached.")
    return replace(v, circuit=c, layout=layout), owner


def remove(v: m.CrossoverVersion, owner: UUID) -> m.CrossoverVersion:
    """Drop dependent artwork, retaining all nodes, drivers and unrelated routes."""
    c = v.circuit
    layout = v.layout or Layout.inventory(c)
    part = next((p for p in c.components if p.component_id == owner), None)
    if isinstance(part, m.ACVoltageSource):
        raise ValueError("Voltage sources cannot be deleted.")
    if part is not None:
        c = replace(c, components=tuple(p for p in c.components if p is not part))
    elif not any(g.owner == owner for g in layout.grounds):
        raise ValueError("Unknown symbol.")
    layout = replace(
        layout,
        parts=tuple(p for p in layout.parts if p.owner != owner),
        grounds=tuple(g for g in layout.grounds if g.owner != owner),
        routes=tuple(
            r for r in layout.routes if owner not in (r.start.owner, r.end.owner)
        ),
    )
    return replace(v, circuit=c, layout=layout)


def _adjust(
    route: Route, moved: dict[Target, Point], original: dict[Target, Point]
) -> Route:
    """Keep fixed bends. Add at most one elbow per displaced terminal."""
    if route.start not in moved and route.end not in moved:
        return route
    a, b = original[route.start], original[route.end]
    start, end = moved.get(route.start, a), moved.get(route.end, b)
    bends = list(route.bends)
    for first in (True, False):
        old, new, other = (a, start, end) if first else (b, end, start)
        if old == new:
            continue
        fixed = bends[0 if first else -1] if bends else other
        if bends and new == fixed:
            # Returning to a previous position can absorb the adjacent elbow.
            bends.pop(0 if first else -1)
        elif new[0] != fixed[0] and new[1] != fixed[1]:
            elbow = (new[0], fixed[1]) if old[1] == fixed[1] else (fixed[0], new[1])
            bends.insert(0 if first else len(bends), elbow)
    points = [start, *bends, end]
    previous = (0, 0)
    for (x, y), (x2, y2) in pairwise(points):
        dx, dy = x2 - x, y2 - y
        # A negative dot product between orthogonal-grid steps means reversal.
        if dx == dy == 0 or dx * previous[0] + dy * previous[1] < 0:
            raise ValueError(
                "Wire would collapse or double back. Choose another position."
            )
        previous = dx, dy
    if len(bends) > 8192:
        raise ValueError("Too many wire bends.")
    return replace(route, bends=tuple(bends))


def transform(
    v: m.CrossoverVersion, owner: UUID, point: Point | None = None
) -> m.CrossoverVersion:
    """Move to a grid point or toggle orientation when no point is supplied."""
    c = v.circuit
    layout = v.layout or Layout.inventory(c)
    old = next((p for p in (*layout.parts, *layout.grounds) if p.owner == owner), None)
    if old is None:
        raise ValueError("Unknown symbol.")
    if point == old.position:
        return v
    part = next((p for p in c.components if p.component_id == owner), None)
    kind = type(part) if part else None
    rotation = toggle_angle(kind, old.rotation) if point is None else old.rotation
    turn = rotation - old.rotation
    new = replace(old, position=point or old.position, rotation=rotation)
    changes = {owner: new}
    if (
        isinstance(part, m.ACVoltageSource)
        and part.negative_node_id == c.ground_node_id
    ):
        for g in layout.grounds:
            if g.position == old.anchor(False):
                changes[g.owner] = replace(
                    g, position=new.anchor(False), rotation=(g.rotation + turn) % 360
                )
                break
    original = {t: p for t, (p, _) in layout.anchors(c).items()}
    moved = {
        t: changes[t.owner].position
        if t.role == "ground"
        else changes[t.owner].anchor(t.role == "positive")
        for t in original
        if t.owner in changes
    }
    updated = replace(
        layout,
        parts=tuple(changes.get(p.owner, p) for p in layout.parts),
        grounds=tuple(changes.get(g.owner, g) for g in layout.grounds),
        routes=tuple(_adjust(r, moved, original) for r in layout.routes),
    )
    return replace(v, layout=updated)
