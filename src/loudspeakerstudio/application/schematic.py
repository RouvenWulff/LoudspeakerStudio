"""Atomic schematic edits. Validate a complete replacement before session adoption."""

from collections import defaultdict, deque
from dataclasses import dataclass, field, replace
from enum import Enum
from itertools import pairwise
from uuid import UUID, uuid4

from loudspeakerstudio import models as m
from loudspeakerstudio.models.schematic import Layout, Placement, Point, Route, Target

from . import wiring
from .coils import new_inductor
from .contacts import contacts, keep_contacts, normalize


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


type Passive = m.Resistor | m.Inductor | m.Capacitor


def proposed_part(
    tool: Tool, circuit: m.Circuit, template: Passive | None = None
) -> m.Component:
    """Build the same initial reference and value for preview and insertion."""
    used = {c.reference.strip().casefold() for c in circuit.components}
    n = 1
    while f"{tool.name}{n}".casefold() in used:
        n += 1
    ref = f"{tool.name}{n}"
    if template is not None:
        if type(template) is not tool.value:
            raise ValueError("Placement type differs from copied component.")
        return replace(
            template,
            reference=ref,
            component_id=uuid4(),
            positive_node_id=None,
            negative_node_id=None,
        )
    if tool is Tool.R:
        return m.Resistor(reference=ref, resistance_ohm=1)
    if tool is Tool.L:
        return new_inductor(ref)
    if tool is Tool.C:
        return m.Capacitor(reference=ref, capacitance_f=1e-5)
    if tool is Tool.D:
        return m.DriverElement(reference=ref)
    raise ValueError("Unsupported component")


def insert(
    v: m.CrossoverVersion,
    tool: Tool,
    point: Point,
    angle: int | None,
    *,
    series: bool = False,
    direct: bool = False,
    template: Passive | None = None,
) -> tuple[m.CrossoverVersion, UUID]:
    """Allocate identities on confirmation. Series insertion is opt-in."""
    if not isinstance(tool, Tool):
        raise ValueError("Unsupported placement tool.")
    c = v.circuit
    layout = v.layout or Layout.inventory(c)
    if angle is None:
        angle = default_angle(tool.value)
    slot = series_slot(v, tool.value, point, angle) if series else None
    if slot:
        angle = slot.rotation
    if tool is Tool.G:
        if c.ground_node_id is None:
            ground = m.CircuitNode()
            c = replace(c, nodes=(*c.nodes, ground), ground_node_id=ground.node_id)
        owner = uuid4()
        layout = replace(
            layout, grounds=(*layout.grounds, Placement(owner, point, angle))
        )
    else:
        part = proposed_part(tool, c, template)
        owner = part.component_id
        c = replace(c, components=(*c.components, part))
        layout = replace(layout, parts=(*layout.parts, Placement(owner, point, angle)))
    if max(len(layout.parts), len(layout.grounds), len(c.nodes)) > 8192:
        raise ValueError("Project file capacity reached.")
    placed = replace(v, circuit=c, layout=layout)
    if slot:
        placed = wiring.splice(placed, owner, slot)
    elif direct:
        hits = wiring.attachments(v, point, angle, tool is Tool.G)
        placed = wiring.attach(placed, owner, hits)
    return placed, owner


def series_slot(
    v: m.CrossoverVersion,
    kind: type[m.Component] | None,
    point: Point,
    angle: int,
    owner: UUID | None = None,
) -> wiring.Insertion | None:
    """Shared eligibility and orientation for preview and confirmation."""
    if kind not in (m.Resistor, m.Inductor, m.Capacitor, m.DriverElement):
        return None
    return wiring.insertion(v, point, angle, toggle_angle(kind, angle), owner)


def remove(v: m.CrossoverVersion, owner: UUID) -> m.CrossoverVersion:
    """Remove a symbol while preserving adjacent wires and project drivers."""
    c = v.circuit
    layout = v.layout or Layout.inventory(c)
    part = next((p for p in c.components if p.component_id == owner), None)
    if isinstance(part, m.ACVoltageSource):
        raise ValueError("Voltage sources cannot be deleted.")
    if part is None and not any(g.owner == owner for g in layout.grounds):
        raise ValueError("Unknown symbol.")
    return wiring.cut(v, set(), owners={owner})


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
    return _keep(v, layout, updated)


def _keep(v: m.CrossoverVersion, layout: Layout, updated: Layout) -> m.CrossoverVersion:
    connected = keep_contacts(v, layout.anchors(v.circuit), updated)
    extended = {
        t for r in connected.routes[len(updated.routes) :] for t in (r.start, r.end)
    }
    return normalize(replace(v, layout=connected), extended)


def _translate(p: Point, delta: Point) -> Point:
    return p[0] + delta[0], p[1] + delta[1]


def _internal(layout: Layout, owners: set[UUID], c: m.Circuit) -> set[UUID]:
    """Keep junctions on paths between selected symbols, trimming outside twigs."""

    selected = owners.copy()
    links: dict[Target, set[Target]] = defaultdict(set)
    for r in layout.routes:
        if all(t.role == "junction" or t.owner in owners for t in (r.start, r.end)):
            links[r.start].add(r.end)
            links[r.end].add(r.start)
    for group in contacts(layout.anchors(c)):
        for t in group:
            if t.role == "junction":
                for other in group:
                    if other.owner in owners:
                        links[t].add(other)
                        links[other].add(t)
    queue = deque(t for t in links if t.role == "junction" and len(links[t]) < 2)
    while queue:
        leaf = queue.popleft()
        for other in links.pop(leaf):
            links[other].remove(leaf)
            if other.role == "junction" and len(links[other]) == 1:
                queue.append(other)
    # A separate closed loop without selected terminals stays fixed.
    stack = [t for t in links if t.owner in owners]
    while stack:
        for t in links[stack.pop()]:
            if t.role == "junction" and t.owner not in selected:
                selected.add(t.owner)
                stack.append(t)
    return selected


@dataclass
class MoveFeedback:
    """Grid positions from the movement transaction for transient painting."""

    moved: dict[Target, Point] = field(default_factory=dict)
    cuts: set[Point] = field(default_factory=set)
    contacts: tuple[Point, ...] = ()
    insertion: wiring.Insertion | None = None
    trimmed: tuple[Point, Point] | None = None


def move(
    v: m.CrossoverVersion,
    owners: set[UUID],
    delta: Point,
    *,
    disconnect: bool = False,
    wire_ids: set[UUID] | None = None,
    series: bool = False,
    direct: bool = False,
    feedback: MoveFeedback | None = None,
) -> m.CrossoverVersion:
    """Return one candidate for a connected drag, explicit cut or solo splice."""
    layout = v.layout or Layout.inventory(v.circuit)
    placements = {p.owner: p for p in (*layout.parts, *layout.grounds)}
    wires = wire_ids or set()
    if not wires <= {r.route_id for r in layout.routes}:
        raise ValueError("Unknown wire.")
    if not (owners or wires) or not owners <= placements.keys():
        raise ValueError("Select existing symbols to move.")
    if delta == (0, 0):
        return v
    moving = owners.copy()
    c = v.circuit
    for part in c.components:
        if (
            part.component_id in owners
            and isinstance(part, m.ACVoltageSource)
            and part.negative_node_id == c.ground_node_id
        ):
            for ground in layout.grounds:
                if ground.position == placements[part.component_id].anchor(False):
                    moving.add(ground.owner)
                    break
    if len(moving) > 1:
        moving = _internal(layout, moving, c)
    # A fully selected free endpoint or junction travels with its wires.
    incident: dict[Target, set[UUID]] = defaultdict(set)
    for r in layout.routes:
        incident[r.start].add(r.route_id)
        incident[r.end].add(r.route_id)
    for t, ids in incident.items():
        if t.role == "junction" and ids <= wires:
            moving.add(t.owner)
    changed: set[Target] = set()
    if disconnect:
        v, changed = wiring.detach(v, moving, wires)
        if feedback is not None and changed:
            before = layout.anchors(c)
            feedback.cuts.update(before[t][0] for t in changed if t in before)
        layout = v.layout or layout
    solo = len(owners) == 1 and len(moving) == 1 and not wires
    if solo and not disconnect:
        owner = next(iter(owners))
        old = placements[owner]
        point = _translate(old.position, delta)
        kind = next((type(p) for p in c.components if p.component_id == owner), None)
        slot = series_slot(v, kind, point, old.rotation, owner) if series else None
        if slot:
            placed = replace(old, position=point, rotation=slot.rotation)
            parts = tuple(placed if p.owner == owner else p for p in layout.parts)
            inserted = wiring.splice(
                replace(v, layout=replace(layout, parts=parts)), owner, slot
            )
            return _checked_contact(inserted, owner)
        if direct and kind is not m.ACVoltageSource:
            hits = wiring.attachments(v, point, old.rotation, kind is None, owner)
            if hits:
                translated = transform(v, owner, point)
                return _checked_contact(wiring.attach(translated, owner, hits), owner)
    original = {t: p for t, (p, _) in layout.anchors(v.circuit).items()}
    moved = {t: _translate(p, delta) for t, p in original.items() if t.owner in moving}

    if feedback is not None:
        feedback.moved = moved

    def shift(p: Placement) -> Placement:
        return (
            replace(p, position=_translate(p.position, delta))
            if p.owner in moving
            else p
        )

    def adjust(r: Route) -> Route:
        if r.start in moved and r.end in moved:
            return replace(r, bends=tuple(_translate(p, delta) for p in r.bends))
        if r.route_id in wires:
            return _drag_wire(r, original, moved, delta)
        return _adjust(r, moved, original)

    updated = replace(
        layout,
        parts=tuple(map(shift, layout.parts)),
        grounds=tuple(map(shift, layout.grounds)),
        junctions=tuple(
            replace(j, position=_translate(j.position, delta))
            if j.owner in moving
            else j
            for j in layout.junctions
        ),
        routes=tuple(map(adjust, layout.routes)),
    )
    if not disconnect:
        if wires and not owners and layout == updated:
            raise ValueError("Drag across the wire to shift it between fixed ends.")
        return _keep(v, layout, updated)
    detached = normalize(replace(v, layout=updated), changed)
    if solo:
        owner = next(iter(owners))
        kind = next((type(p) for p in c.components if p.component_id == owner), None)
        placement = shift(placements[owner])
        slot = series_slot(
            detached, kind, placement.position, placement.rotation, owner
        )
        # Keep orientation on a detached drag. Never splice a body crossing.
        if slot and slot.rotation == placement.rotation:
            inserted = wiring.splice(detached, owner, slot)
            if feedback is not None:
                feedback.insertion = slot
                feedback.contacts = tuple(
                    p for p in (slot.first, slot.last) if p not in slot.open_ends
                )
            return _checked_contact(inserted, owner)
        if kind in (m.Resistor, m.Inductor, m.Capacitor):
            trim = wiring.trim_released_lead(detached, placement, changed)
            if trim:
                attached, tip, contact = trim
                if feedback is not None:
                    assert attached.layout
                    anchors = attached.layout.anchors(attached.circuit)
                    feedback.contacts = tuple(
                        p
                        for t, (p, n) in anchors.items()
                        if t.owner == owner and n is not None
                    )
                    feedback.cuts.discard(tip)
                    feedback.trimmed = (tip, contact)
                return _checked_contact(attached, owner)
    attached, points = wiring.reconnect(detached, moving)
    if feedback is not None:
        feedback.contacts = points
    return (
        _checked_contact(attached, next(iter(owners)))
        if solo and len(points) == 2
        else attached
    )


def _checked_contact(v: m.CrossoverVersion, owner: UUID) -> m.CrossoverVersion:
    """Reject a passive move if a second path would bridge both pins."""
    part = next((p for p in v.circuit.components if p.component_id == owner), None)
    if (
        isinstance(part, (m.Resistor, m.Inductor, m.Capacitor))
        and part.positive_node_id is not None
        and part.positive_node_id == part.negative_node_id
    ):
        raise ValueError(
            "Both terminals would share one node. Choose a different span."
        )
    return v


def _drag_wire(
    r: Route, original: dict[Target, Point], moved: dict[Target, Point], delta: Point
) -> Route:
    """Translate a selected path with short orthogonal returns at fixed ends."""
    old = (original[r.start], *r.bends, original[r.end])
    shifted = [_translate(p, delta) for p in old]
    for reverse, t in ((False, r.start), (True, r.end)):
        if t in moved:
            continue
        if reverse:
            shifted.reverse()
        (x, y), (a, b) = shifted[:2]
        u, w = original[t]
        if y == b:
            shifted[0] = (u, y)
        else:
            shifted[0] = (x, w)
        if shifted[0] != (u, w):
            shifted.insert(0, (u, w))
        if reverse:
            shifted.reverse()
    path = wiring.orthogonal(shifted)
    if len(path) < 2 or len(path) > 8194:
        raise ValueError("Choose a different wire position.")
    return replace(r, bends=path[1:-1])
