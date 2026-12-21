"""Explicit wire operations on one immutable version. No geometric net discovery."""

from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, replace
from itertools import pairwise
from uuid import UUID, uuid4

from loudspeakerstudio import models as m
from loudspeakerstudio.models.schematic import (
    Anchors,
    Junction,
    Layout,
    Placement,
    Point,
    Route,
    Target,
)

from .contacts import contacts, degrees, locally_open, normalize
from .route_contacts import Grid, Plan

_LIMIT = 8192


def points(route: Route, anchors: Anchors) -> tuple[Point, ...]:
    return (anchors[route.start][0], *route.bends, anchors[route.end][0])


def orthogonal(stops: Iterable[Point]) -> tuple[Point, ...]:
    """Join grid stops horizontal-first, eliminating redundant straight steps."""
    path: list[Point] = []

    def append(p: Point) -> None:
        if path and path[-1] == p:
            return
        if len(path) >= 2:
            (x, y), (a, b) = path[-2:]
            if x == a == p[0] or y == b == p[1]:
                if (a - x) * (p[0] - a) + (b - y) * (p[1] - b) < 0:
                    raise ValueError("Wire would double back. Choose another waypoint.")
                path.pop()
        path.append(p)

    for stop in stops:
        if path:
            append((stop[0], path[-1][1]))
        append(stop)
    return tuple(path)


def segments(
    layout: Layout, anchors: Anchors, p: Point, exclude: set[UUID] | None = None
) -> list[tuple[Route, int]]:
    """Locate explicit segment hits. A bend belongs to a single route."""
    hits = []
    for r in layout.routes:
        if exclude and (r.start.owner in exclude or r.end.owner in exclude):
            continue
        previous = -2
        for i, (a, b) in enumerate(pairwise(points(r, anchors))):
            if all(
                min(u, v) <= c <= max(u, v) for u, v, c in zip(a, b, p, strict=True)
            ):
                if previous != i - 1 or p != a:
                    hits.append((r, i))
                previous = i
    return hits


type Membership = dict[Target, UUID | None]


def _apply(
    v: m.CrossoverVersion,
    layout: Layout,
    nodes: Membership,
    removed: set[UUID] | None = None,
) -> m.CrossoverVersion:
    """Commit assignments and artwork together. Keep unchanged electrical objects."""
    circuit = v.circuit
    parts = []
    for c in circuit.components:
        pos = nodes[Target(c.component_id, "positive")]
        neg = nodes[Target(c.component_id, "negative")]
        if (pos, neg) != (c.positive_node_id, c.negative_node_id):
            c = replace(c, positive_node_id=pos, negative_node_id=neg)
        parts.append(c)
    declared = [n for n in circuit.nodes if not removed or n.node_id not in removed]
    known = {n.node_id for n in declared}
    for node in nodes.values():
        if node is not None and node not in known:
            declared.append(m.CircuitNode(node_id=node))
            known.add(node)
    if tuple(declared) != circuit.nodes or tuple(parts) != circuit.components:
        circuit = replace(circuit, nodes=declared, components=parts)
    junctions = []
    for j in layout.junctions:
        node = nodes[Target(j.owner, "junction")]
        if node is None:
            raise ValueError("A junction needs a connected wire.")
        junctions.append(j if node == j.node else replace(j, node=node))
    if max(len(declared), len(junctions), len(layout.routes)) > _LIMIT or any(
        len(r.bends) > _LIMIT for r in layout.routes
    ):
        raise ValueError("Project file capacity reached.")
    return replace(
        v, circuit=circuit, layout=replace(layout, junctions=tuple(junctions))
    )


def _tap(
    layout: Layout, anchors: Anchors, point: Point, exclude: set[UUID] | None = None
) -> tuple[Layout, Target]:
    hits = segments(layout, anchors, point, exclude)
    if len(hits) != 1 or any(
        p == point and (not exclude or t.owner not in exclude)
        for t, (p, _) in anchors.items()
    ):
        raise ValueError("Choose a single wire away from crossings and terminals.")
    route, i = hits[0]
    path = points(route, anchors)
    node = anchors[route.start][1]
    assert node is not None
    j = Junction(node, point)
    target = Target(j.owner, "junction")
    anchors[target] = (point, node)
    routes = list(layout.routes)
    routes[routes.index(route)] = replace(route, end=target, bends=path[1 : i + 1])
    tail = path[i + 1 : -1]
    routes.append(
        Route(target, route.end, tail[1:] if tail and tail[0] == point else tail)
    )
    return replace(
        layout, junctions=(*layout.junctions, j), routes=tuple(routes)
    ), target


def _merge(
    v: m.CrossoverVersion,
    layout: Layout,
    anchors: Anchors,
    start: Target,
    end: Target,
    middle: tuple[Target, ...] = (),
) -> m.CrossoverVersion:
    nodes = {t: n for t, (_, n) in anchors.items()}
    ordered = (start, end, *middle)
    targets = set(ordered)
    joined = {nodes[t] for t in targets if nodes[t] is not None}
    live = {n for t, n in nodes.items() if t.role in ("positive", "negative")}
    # Preserve the reference first, then an existing live node in endpoint order.
    ground = v.circuit.ground_node_id
    keep = (
        ground
        if ground is not None and ground in joined
        else next(
            (nodes[t] for t in ordered if nodes[t] is not None and nodes[t] in live),
            next((nodes[t] for t in ordered if nodes[t] is not None), None),
        )
    )
    keep = keep or uuid4()
    for t, n in nodes.items():
        if n in joined or t in targets:
            nodes[t] = keep
    return _apply(v, layout, nodes, {n for n in joined if n is not None and n != keep})


def empty_point(layout: Layout, anchors: Anchors, point: Point) -> bool:
    """Check that the snapped location is clear of electrical targets."""
    return not any(p == point for p, _ in anchors.values()) and not segments(
        layout, anchors, point
    )


def _free_end(
    layout: Layout, anchors: Anchors, point: Target | Point, node: UUID | None
) -> tuple[Layout, Target]:
    if isinstance(point, Target) or not empty_point(layout, anchors, point):
        raise ValueError("Choose an empty grid point.")
    j = Junction(node or uuid4(), point)
    t = Target(j.owner, "junction")
    anchors[t] = (point, j.node)
    return replace(layout, junctions=(*layout.junctions, j)), t


def wire_plan(
    grid: Grid,
    start: Target | Point,
    end: Target | Point,
    via: tuple[Point, ...],
    *,
    open_start: bool = False,
    open_end: bool = False,
    inferred: bool = False,
) -> Plan:
    """Resolve existing nodes for both explicit taps and terminal clicks."""
    keys: list[UUID | Target] = []

    def endpoint(target: Target | Point, free: bool) -> Point:
        if isinstance(target, Target):
            if free or target not in grid.anchors:
                raise ValueError("Unknown wire terminal.")
            keys.append(grid.key(target))
            return grid.anchors[target][0]
        if free:
            if target in grid.at or grid.hits(target):
                raise ValueError("Choose an empty grid point.")
        else:
            hits = grid.hits(target)
            if len(hits) != 1 or target in grid.at:
                raise ValueError(
                    "Choose a single wire away from crossings and terminals."
                )
            keys.append(grid.key(hits[0][0].start))
        return target

    a = endpoint(start, open_start)
    b = endpoint(end, open_end)
    if inferred and len(keys) == 2 and keys[0] == keys[1]:
        raise ValueError("These points are already connected.")
    return grid.plan(orthogonal((a, *via, b)), keys, inferred=inferred)


@dataclass(frozen=True)
class Completion:
    """The exact stops and contacts of one suggested extension."""

    start: Target | Point
    open_start: bool
    via: tuple[Point, ...]
    end: Target
    plan: Plan


def completion(
    grid: Grid, start: Target | Point, path: tuple[Point, ...], *, open_start: bool
) -> Completion | None:
    """Require a single valid continuation from a free pointer position."""
    if len(path) < 2 or path[-1] in grid.at or grid.hits(path[-1]):
        return None
    via = path[1:]
    result = None
    # A branch adds a split route. A free start needs a temporary node.
    tap = isinstance(start, tuple) and not open_start
    if (
        grid.junction_count + isinstance(start, tuple) > _LIMIT
        or grid.node_count >= _LIMIT
        or any(max(map(abs, p)) > 90000 for p in path)
    ):
        return None
    for ray in grid.continuations(path[-2], path[-1]):
        for point in ray:
            try:
                end = grid.single(point)
                plan = wire_plan(
                    grid, start, end, via, open_start=open_start, inferred=True
                )
            except ValueError:
                # A blocked continuation cannot be skipped to reach a farther pin.
                break
            if grid.route_count + tap + len(plan.bends) > _LIMIT or any(
                len(bends) > _LIMIT for bends in plan.bends
            ):
                break
            if result is not None:
                return None
            result = Completion(start, open_start, via, end, plan)
    return result


def connect(
    v: m.CrossoverVersion,
    start: Target | Point,
    end: Target | Point,
    via: tuple[Point, ...] = (),
    *,
    open_start: bool = False,
    open_end: bool = False,
) -> m.CrossoverVersion:
    """Commit both temporary taps, the new route and any continuation together."""
    layout = v.layout or Layout.inventory(v.circuit)
    anchors = layout.anchors(v.circuit)
    grid = Grid(anchors, layout, v.circuit)
    plan = wire_plan(grid, start, end, via, open_start=open_start, open_end=open_end)
    if open_start:
        layout, start = _free_end(layout, anchors, start, None)
    elif not isinstance(start, Target):
        layout, start = _tap(layout, anchors, start)
    if start not in anchors:
        raise ValueError("Unknown starting terminal.")
    if open_end:
        layout, end = _free_end(layout, anchors, end, anchors[start][1])
    elif not isinstance(end, Target):
        layout, end = _tap(layout, anchors, end)
    if end not in anchors or start == end or anchors[start][0] == anchors[end][0]:
        raise ValueError("Choose a distinct destination.")
    ordered = (start, *plan.intermediate, end)
    additions = tuple(
        Route(a, b, bends)
        for (a, b), bends in zip(pairwise(ordered), plan.bends, strict=True)
    )
    merged = _merge(
        v,
        replace(layout, routes=(*layout.routes, *additions)),
        anchors,
        start,
        end,
        plan.intermediate,
    )
    return normalize(merged, set(ordered))


@dataclass(frozen=True)
class Attachment:
    """A deliberate placement hit. A grid point means a tap on one segment."""

    role: str
    point: Point
    destination: Target | Point


def _shares_leg(
    point: Point, neighbor: Point, hits: list[tuple[Route, int]], anchors: Anchors
) -> bool:
    """A wire cannot join by folding back over an occupied outgoing leg."""
    x, y = point
    u, v = neighbor
    step = (x + (u > x) - (u < x), y + (v > y) - (v < y))
    for r, i in hits:
        path = points(r, anchors)
        # Both segments contain point. Test both sides of an existing bend.
        for a, b in pairwise(
            path[i : i + 3] if path[i + 1] == point else path[i : i + 2]
        ):
            if all(
                min(p, q) <= s <= max(p, q) for p, q, s in zip(a, b, step, strict=True)
            ):
                return True
    return False


def destination(
    layout: Layout,
    anchors: Anchors,
    point: Point,
    exclude: set[UUID],
    neighbor: Point | None = None,
) -> Target | Point | None:
    """Resolve a single snapped contact against the stationary drawing."""
    pins = [t for t, (p, _) in anchors.items() if p == point and t.owner not in exclude]
    hits = segments(layout, anchors, point, exclude)
    if neighbor is not None and _shares_leg(point, neighbor, hits, anchors):
        return None
    if pins:
        if len(pins) > 1 and (
            len({anchors[t][1] for t in pins}) != 1 or anchors[pins[0]][1] is None
        ):
            return None
        # A later leg of the same route can cross its own terminal.
        if any(
            not ((i == 0 and r.start in pins) or (i == len(r.bends) and r.end in pins))
            for r, i in hits
        ):
            return None
        return next((t for t in pins if t.role == "junction"), pins[0])
    return point if len(hits) == 1 else None


def attachments(
    v: m.CrossoverVersion,
    point: Point,
    angle: int,
    ground: bool,
    owner: UUID | None = None,
) -> tuple[Attachment, ...]:
    """Only exact terminal hits qualify. Never use the symbol's bounding box."""
    layout = v.layout or Layout.inventory(v.circuit)
    anchors = layout.anchors(v.circuit)
    if owner is not None:
        if any(
            t.owner == owner and n is not None and t.role != "ground"
            for t, (_, n) in anchors.items()
        ):
            return ()
        if any(owner in (r.start.owner, r.end.owner) for r in layout.routes):
            return ()
        if any(any(t.owner == owner for t in group) for group in contacts(anchors)):
            return ()
    if ground:
        positions = {"ground": point}
    else:
        # A temporary placement only resolves the two existing anchor offsets.
        symbol = Placement(owner or v.version_id, point, angle)
        positions = {"positive": symbol.anchor(True), "negative": symbol.anchor(False)}
    result = []
    exclude = {owner} if owner else set()
    for role, p in positions.items():
        dest = destination(layout, anchors, p, exclude)
        if dest is not None:
            result.append(Attachment(role, p, dest))
    # A collinear drop covering a conductor must not bridge it. A clear
    # interior cut is handled exclusively by series insertion.
    if not ground and segments(layout, anchors, point):
        return ()
    return tuple(result)


def attach(
    v: m.CrossoverVersion, owner: UUID, hits: tuple[Attachment, ...]
) -> m.CrossoverVersion:
    """Use a shared node at the contact, never a zero-length route."""
    pairs = {Target(owner, h.role): h.destination for h in hits}
    return _land(v, pairs, {owner})


def _land(
    v: m.CrossoverVersion, pairs: dict[Target, Target | Point], moving: set[UUID]
) -> m.CrossoverVersion:
    """Join validated contacts. Absorb free wire anchors into their targets."""
    redirects: dict[Target, Target] = {}
    for t, dest in pairs.items():
        layout = v.layout
        assert layout is not None
        anchors = layout.anchors(v.circuit)
        if not isinstance(dest, Target):
            layout, dest = _tap(layout, anchors, dest, moving)
        if anchors[t][0] != anchors[dest][0]:
            raise ValueError("Attachment target changed.")
        v = _merge(v, layout, anchors, dest, t)
        if t.role == "junction":
            redirects[t] = dest
    if not redirects:
        return v
    layout = v.layout
    assert layout is not None
    routes = tuple(
        replace(
            r, start=redirects.get(r.start, r.start), end=redirects.get(r.end, r.end)
        )
        if r.start in redirects or r.end in redirects
        else r
        for r in layout.routes
    )
    remaining = tuple(
        j for j in layout.junctions if Target(j.owner, "junction") not in redirects
    )
    updated = replace(v, layout=replace(layout, routes=routes, junctions=remaining))
    return normalize(updated, set(redirects.values()))


def reconnect(
    v: m.CrossoverVersion, moving: set[UUID]
) -> tuple[m.CrossoverVersion, tuple[Point, ...]]:
    """Only exterior pins and one-leg ends can land on stationary geometry.

    Resolve all destinations before merging any nodes. A first connection
    must never make a second ambiguous crossing appear unambiguous.
    """
    layout = v.layout
    assert layout is not None
    anchors = layout.anchors(v.circuit)
    local = {t: a for t, a in anchors.items() if t.owner in moving}
    internal = tuple(r for r in layout.routes if r.start in local)
    counts = degrees(Layout(routes=internal), local)
    neighbors: dict[Target, Point] = {}
    for r in internal:
        path = points(r, local)
        neighbors[r.start] = path[1]
        neighbors[r.end] = path[-2]
    occupancy = Counter(p for p, _ in local.values())
    sources = {
        c.component_id for c in v.circuit.components if isinstance(c, m.ACVoltageSource)
    }
    blocked = {
        p.owner
        for p in layout.parts
        if p.owner in moving and segments(layout, anchors, p.position, moving)
    }
    pairs: dict[Target, Target | Point] = {}
    for t, (point, node) in local.items():
        if t.owner in sources or t.owner in blocked or occupancy[point] != 1:
            continue
        if not locally_open(t, node, counts[t]):
            continue
        dest = destination(layout, anchors, point, moving, neighbors.get(t))
        if dest is not None:
            pairs[t] = dest
    return _land(v, pairs, moving), tuple(local[t][0] for t in pairs)


def _groups(
    members: set[Target],
    routes: Iterable[Route],
    roots: set[Target],
    anchors: Anchors,
    moving: set[UUID] | None = None,
) -> list[set[Target]]:
    """Connected components of ideal wires. Ground symbols share a virtual edge."""
    links: dict[Target, set[Target]] = defaultdict(set)
    for r in routes:
        if r.start in members:
            links[r.start].add(r.end)
            links[r.end].add(r.start)
    for contact in contacts(anchors):
        for side in (False, True) if moving else (False,):
            for a, b in pairwise(
                t
                for t in contact
                if t in members and (t.owner in (moving or set())) == side
            ):
                links[a].add(b)
                links[b].add(a)
    for a, b in pairwise(roots & members):
        links[a].add(b)
        links[b].add(a)
    pending = members.copy()
    result = []
    while pending:
        stack = [pending.pop()]
        group = set(stack)
        while stack:
            for t in links[stack.pop()]:
                if t in pending:
                    group.add(t)
                    pending.remove(t)
                    stack.append(t)
        result.append(group)
    return result


def references(v: m.CrossoverVersion, layout: Layout, anchors: Anchors) -> set[Target]:
    roots = {t for t in anchors if t.role == "ground"}
    # A directly grounded source remains grounded when its local symbol moves.
    ground = v.circuit.ground_node_id
    if ground is None:
        return roots
    source_pins = {
        Target(c.component_id, "negative")
        for c in v.circuit.components
        if isinstance(c, m.ACVoltageSource) and c.negative_node_id == ground
    }
    positions = {anchors[t][0] for t in roots}
    grounded = {t for t, (_, n) in anchors.items() if n == ground}
    for group in _groups(grounded, layout.routes, set(), anchors):
        for pin in source_pins & group:
            if not group & roots or anchors[pin][0] in positions:
                roots.add(pin)
    return roots


def _split(
    v: m.CrossoverVersion,
    layout: Layout,
    changed: set[Target],
    *,
    added: Membership | None = None,
    deleted: set[UUID] | None = None,
    moving: set[UUID] | None = None,
) -> m.CrossoverVersion:
    """Repartition only affected old nets, refusing ambiguous implicit links."""
    old = v.layout or Layout.inventory(v.circuit)
    anchors = old.anchors(v.circuit)
    roots = references(v, old, anchors)
    # Removing a Ground glyph from a source preserves its reference. Explicit
    # deletion of the return wire itself is a different electrical operation.
    if deleted is not None and any(g.owner in deleted for g in old.grounds):
        roots.update(
            Target(c.component_id, "negative")
            for c in v.circuit.components
            if isinstance(c, m.ACVoltageSource)
            and c.negative_node_id == v.circuit.ground_node_id
        )
    nodes = {t: n for t, (_, n) in anchors.items()}
    affected = {nodes[t] for t in changed}
    present = {p.owner for p in (*layout.parts, *layout.grounds)}
    present.update(j.owner for j in layout.junctions)
    result = {t: n for t, n in nodes.items() if t.owner in present}
    partition_anchors = anchors.copy()
    if added:
        result.update(added)
        # A new series pin can touch an existing terminal directly, with
        # no residual lead. Include that contact only in the post-cut graph.
        for t, node in added.items():
            if t in anchors:
                partition_anchors[t] = (anchors[t][0], node)
        for j in layout.junctions:
            t = Target(j.owner, "junction")
            if t in added:
                partition_anchors[t] = (j.position, j.node)
    wired = {t for r in layout.routes for t in (r.start, r.end)}
    orphans = {t for t in changed if t.role == "junction" and t not in wired}
    if orphans:
        for t in orphans:
            result.pop(t, None)
        layout = replace(
            layout,
            junctions=tuple(
                j
                for j in layout.junctions
                if Target(j.owner, "junction") not in orphans
            ),
        )
    for node in affected:
        if node is None:
            continue
        before = {t for t, n in nodes.items() if n == node}
        after = {t for t, n in result.items() if n == node}
        if len(_groups(before, old.routes, roots, anchors)) != 1 or (
            node == v.circuit.ground_node_id and not before & roots
        ):
            raise ValueError(
                "This node has unrouted connections. Complete its wiring first."
            )
        groups = _groups(after, layout.routes, roots, partition_anchors, moving)
        # Preserve the reference and the fixed side. Resolve ties in layout order.
        rank = {t: i for i, t in enumerate(result)}
        groups.sort(
            key=lambda g: (
                not bool(g & roots),
                bool(moving and all(t.owner in moving for t in g)),
                -len(g),
                min(rank[t] for t in g),
            )
        )
        available = node != v.circuit.ground_node_id
        for group in groups:
            assigned: UUID | None
            if group & roots:
                assigned = node
            elif len(group) == 1:
                assigned = None
            else:
                assigned = node if available else uuid4()
                available = False
            for t in group:
                result[t] = assigned
    if deleted is not None:
        c = v.circuit
        parts = tuple(p for p in c.components if p.component_id not in deleted)
        if parts != c.components:
            v = replace(v, layout=None, circuit=replace(c, components=parts))
    # Retire only nodes made empty by this edit. Never recycle legacy IDs
    # or the common reference just because they have no visible route.
    retired = {n for n in affected if n is not None and n != v.circuit.ground_node_id}
    retired.difference_update(result.values())
    return _apply(v, layout, result, retired)


def cut(
    v: m.CrossoverVersion, ids: set[UUID], *, owners: set[UUID] | None = None
) -> m.CrossoverVersion:
    """Remove a complete selection while retaining sources and unrelated nets."""
    layout = v.layout or Layout.inventory(v.circuit)
    anchors = layout.anchors(v.circuit)
    deleted = set(owners or ())
    if not deleted <= {p.owner for p in (*layout.parts, *layout.grounds)}:
        raise ValueError("Unknown symbol.")
    protected = {
        c.component_id for c in v.circuit.components if isinstance(c, m.ACVoltageSource)
    }
    deleted -= protected
    for p in layout.parts:
        if p.owner in protected and owners and p.owner in owners:
            for g in layout.grounds:
                if (
                    anchors[Target(g.owner, "ground")]
                    == anchors[Target(p.owner, "negative")]
                ):
                    deleted.discard(g.owner)
                    break
    if not ids <= {r.route_id for r in layout.routes}:
        raise ValueError("Unknown wire.")
    if not ids and not deleted:
        return v
    changed: set[Target] = set()
    for group in contacts(anchors):
        if any(t.owner in deleted for t in group):
            changed.update(group)
    # Keep one anchor per existing electrical contact. Coincident points on
    # unrelated nets must stay independent. A bare pin needs no replacement.
    remaining = {a: t for t, a in anchors.items() if t.owner not in deleted}
    junctions = list(layout.junctions)
    added: Membership = {}

    def new_anchor(t: Target) -> Target:
        point, node = anchors[t]
        assert node is not None
        j = Junction(node, point)
        junctions.append(j)
        target = Target(j.owner, "junction")
        added[target] = node
        return target

    def retain(t: Target) -> Target:
        if t.owner not in deleted:
            return t
        changed.add(t)
        contact = anchors[t]
        if contact not in remaining:
            remaining[contact] = new_anchor(t)
        return remaining[contact]

    routes = []
    for r in layout.routes:
        if r.route_id in ids:
            changed.update((r.start, r.end))
        elif r.start.owner in deleted or r.end.owner in deleted:
            start, end = retain(r.start), retain(r.end)
            # A routed loop can return to a coincident pin after a move.
            # Keep two distinct targets at that shared contact.
            if start == end:
                if r.end.owner in deleted:
                    end = new_anchor(r.end)
                else:
                    start = new_anchor(r.start)
            routes.append(replace(r, start=start, end=end))
        else:
            routes.append(r)
    updated = replace(
        layout,
        parts=tuple(p for p in layout.parts if p.owner not in deleted),
        grounds=tuple(p for p in layout.grounds if p.owner not in deleted),
        junctions=tuple(junctions),
        routes=tuple(routes),
    )
    candidate = _split(v, updated, changed, added=added, deleted=deleted)
    return normalize(candidate, changed | set(added))


def detach(
    v: m.CrossoverVersion, moving: set[UUID], wire_ids: set[UUID]
) -> tuple[m.CrossoverVersion, set[Target]]:
    """Partition a drag at contacts, retaining each route on its chosen side.

    Add free anchors at the original grid position before translation. Wires
    sharing the same side of a cut keep a single contact there.
    """
    layout = v.layout or Layout.inventory(v.circuit)
    anchors = layout.anchors(v.circuit)
    changed: set[Target] = set()
    direct = set()
    for group in contacts(anchors):
        direct.update(group)
        if len({t.owner in moving for t in group}) > 1:
            changed.update(group)
    wired = {t for r in layout.routes for t in (r.start, r.end)}
    roots = references(v, layout, anchors)
    if any(
        t.owner in moving and t not in wired | direct | roots and n is not None
        for t, (_, n) in anchors.items()
    ):
        raise ValueError("Complete the unrouted connections before disconnecting.")
    junctions = list(layout.junctions)
    added: Membership = {}
    copies: dict[Target, Target] = {}

    def endpoint(t: Target, travels: bool) -> Target:
        if (t.owner in moving) == travels:
            return t
        changed.add(t)
        if t not in copies:
            p, node = anchors[t]
            assert node is not None
            j = Junction(node, p)
            copies[t] = Target(j.owner, "junction")
            added[copies[t]] = node
            junctions.append(j)
            if travels:
                moving.add(j.owner)
        return copies[t]

    routes = []
    for r in layout.routes:
        travels = r.route_id in wire_ids or (
            r.start.owner in moving and r.end.owner in moving
        )
        a, b = endpoint(r.start, travels), endpoint(r.end, travels)
        routes.append(replace(r, start=a, end=b) if (a, b) != (r.start, r.end) else r)
    if not changed:
        return v, set()
    layout = replace(layout, junctions=tuple(junctions), routes=tuple(routes))
    candidate = _split(v, layout, changed, added=added, moving=moving)
    return candidate, changed | set(added)


@dataclass(frozen=True)
class Insertion:
    """A replaceable span, ordered in route traversal direction."""

    route: Route
    index: int
    rotation: int
    first: Point
    last: Point
    open_ends: tuple[Point, ...]


def insertion(
    v: m.CrossoverVersion,
    center: Point,
    angle: int,
    other_angle: int,
    owner: UUID | None = None,
) -> Insertion | None:
    """Require a clear interior and allow unambiguous contacts at either pin."""
    layout = v.layout
    if not layout:
        return None
    anchors = layout.anchors(v.circuit)
    if owner is not None and any(
        t.owner == owner and n is not None for t, (_, n) in anchors.items()
    ):
        return None
    hits = segments(layout, anchors, center)
    if len(hits) != 1:
        return None
    r, i = hits[0]
    a, b = points(r, anchors)[i : i + 2]
    vertical = a[0] == b[0]
    axis = int(vertical)
    if min(abs(a[axis] - center[axis]), abs(b[axis] - center[axis])) < 2:
        return None
    direction = 1 if a[axis] < b[axis] else -1

    def at(offset: int) -> Point:
        x, y = center
        return (x, y + offset * direction) if vertical else (x + offset * direction, y)

    first, last = at(-2), at(2)
    interior = {at(-1), center, at(1)}
    if any(p in interior and t.owner != owner for t, (p, _) in anchors.items()):
        return None
    span = interior | {first, last}
    if any(p.position in span and p.owner != owner for p in layout.parts):
        return None
    if any(segments(layout, anchors, p) != hits for p in interior):
        return None
    # A bend belongs to this route. At a shared endpoint every incident
    # leg must terminate at the same electrical contact, not cross it.
    exclude = {owner} if owner else set()
    open_ends = []
    for point in (first, last):
        target = destination(layout, anchors, point, exclude)
        if target is None:
            return None
        if isinstance(target, Target) and target.role == "junction":
            if degrees(layout, anchors)[target] == 1:
                open_ends.append(point)
    node = anchors[r.start][1]
    members = {t for t, (_, n) in anchors.items() if n == node}
    roots = references(v, layout, anchors)
    if len(_groups(members, layout.routes, roots, anchors)) != 1 or (
        node == v.circuit.ground_node_id and not members & roots
    ):
        return None
    rotation = angle if angle % 180 == axis * 90 else other_angle
    return Insertion(r, i, rotation, first, last, tuple(open_ends))


def splice(v: m.CrossoverVersion, owner: UUID, slot: Insertion) -> m.CrossoverVersion:
    """Keep only the nonempty paths outside the two pins, without a bypass."""
    layout = v.layout
    if layout is None or slot.route not in layout.routes:
        raise ValueError("The insertion target changed.")
    part = next(p for p in layout.parts if p.owner == owner)
    anchors = layout.anchors(v.circuit)
    r = slot.route
    pos = Target(owner, "positive")
    neg = Target(owner, "negative")
    if anchors[pos][1] is not None or anchors[neg][1] is not None:
        raise ValueError("Only an open component can be inserted.")
    first, last = (pos, neg) if part.anchor(True) == slot.first else (neg, pos)
    if (anchors[first][0], anchors[last][0]) != (slot.first, slot.last):
        raise ValueError("Align the component with the selected wire.")
    return _replace_span(v, anchors, r, slot.index, first, last)


def _replace_span(
    v: m.CrossoverVersion,
    anchors: Anchors,
    r: Route,
    index: int,
    first: Target | None,
    last: Target | None,
) -> m.CrossoverVersion:
    """Replace one straight span. A missing side consumes a released tip."""
    layout = v.layout
    assert layout is not None
    path = points(r, anchors)
    left = path[: index + 1]
    right = path[index + 1 :]
    # Exact contact at a bend removes the bend. Contact at the end of
    # the route joins the pin directly in _split, without a zero-length lead.
    leads = []
    if first is not None:
        if left[-1] == anchors[first][0]:
            left = left[:-1]
        if left:
            leads.append(replace(r, end=first, bends=left[1:]))
    if last is not None:
        if right[0] == anchors[last][0]:
            right = right[1:]
        if right:
            leads.append(
                Route(last, r.end, right[:-1], uuid4() if leads else r.route_id)
            )
    routes = list(layout.routes)
    routes[routes.index(r) : routes.index(r) + 1] = leads
    node = anchors[r.start][1]
    added = {t: node for t in (first, last) if t is not None}
    updated = replace(layout, routes=tuple(routes))
    if leads and len(added) == 1:
        # Substituting one open pin for a verified one-leg end cannot
        # partition the net. Keep every other membership and route ID.
        tip = r.start if first is None else r.end
        remaining = tuple(j for j in layout.junctions if j.owner != tip.owner)
        nodes = {t: n for t, (_, n) in anchors.items() if t != tip}
        nodes.update(added)
        return _apply(v, replace(updated, junctions=remaining), nodes)
    return _split(v, updated, {r.start, r.end}, added=added)


def trim_released_lead(
    v: m.CrossoverVersion, part: Placement, changed: set[Target]
) -> tuple[m.CrossoverVersion, Point, Point] | None:
    """Handle a partial axial overlap after detaching a single passive.

    Only the newly released, one-leg end may disappear. The other end
    must reach a pin on the same straight segment. A prior user-created
    open end, a branch inside the span or an independent crossing blocks
    the edit. Perpendicular wires alone do not count as overlap.
    """
    layout = v.layout
    assert layout is not None
    anchors = layout.anchors(v.circuit)
    axis = int(part.rotation % 180 == 90)
    cross = 1 - axis
    center = part.position
    low, high = center[axis] - 2, center[axis] + 2
    overlap = []
    for route in layout.routes:
        for index, (a, b) in enumerate(pairwise(points(route, anchors))):
            if a[cross] == b[cross] == center[cross] and (
                min(a[axis], b[axis]) < high and max(a[axis], b[axis]) > low
            ):
                overlap.append((route, index))
    if not overlap:
        return None
    error = "Wire overlap. Choose a clear span or move the wire end first."
    if len(overlap) != 1:
        raise ValueError(error)
    r, i = overlap[0]
    a, b = points(r, anchors)[i : i + 2]

    def interior(p: Point) -> bool:
        return p[cross] == center[cross] and low < p[axis] < high

    start = interior(a)
    tip, outer = (r.start, b) if start else (r.end, a)
    if (
        i != (0 if start else len(r.bends))
        or not interior(anchors[tip][0])
        or interior(outer)
    ):
        raise ValueError(error)
    owner = part.owner
    positive = part.anchor(True)[axis] == (low if outer[axis] <= low else high)
    pin = Target(owner, "positive" if positive else "negative")
    contact = anchors[pin][0]
    dest = destination(layout, anchors, contact, {owner})
    counts = degrees(layout, anchors)
    if tip not in changed:
        # Keep a pre-existing branch at a pin. As with ordinary placement,
        # an ambiguous crossing at a pin stays unconnected.
        if dest is None or (isinstance(dest, Target) and counts[dest] >= 3):
            return None
        raise ValueError(error)
    if tip.role != "junction" or counts[tip] != 1:
        raise ValueError(error)
    if any(t != tip and interior(p) for t, (p, _) in anchors.items()) or any(
        p.owner != owner
        and p.position[cross] == center[cross]
        and low <= p.position[axis] <= high
        for p in layout.parts
    ):
        raise ValueError(error)
    for k in range(low + 1, high):
        p = (center[0], k) if axis else (k, center[1])
        if any(hit != (r, i) for hit in segments(layout, anchors, p)):
            raise ValueError(error)
    if dest is None or (
        isinstance(dest, Target) and dest.role == "junction" and counts[dest] == 1
    ):
        raise ValueError(error)
    # Resolve the opposite pin before changing any node memberships.
    other = Target(owner, "negative" if positive else "positive")
    point = anchors[other][0]
    opposite = destination(layout, anchors, point, {owner})
    if opposite is None and (
        segments(layout, anchors, point)
        or any(t != other and p == point for t, (p, _) in anchors.items())
    ):
        raise ValueError(error)
    trimmed = _replace_span(
        v, anchors, r, i, None if start else pin, pin if start else None
    )
    if opposite is not None:
        trimmed = _land(trimmed, {other: opposite}, {owner})
    return trimmed, anchors[tip][0], contact
