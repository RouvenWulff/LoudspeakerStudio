"""Local contact geometry within an already declared electrical node."""

from collections import defaultdict
from dataclasses import replace
from itertools import pairwise
from uuid import UUID

from loudspeakerstudio import models as m
from loudspeakerstudio.models.schematic import Anchors, Layout, Point, Route, Target


def contacts(anchors: Anchors) -> list[list[Target]]:
    """Only pins sharing a non-null node can form a direct contact."""
    groups: dict[tuple[Point, UUID], list[Target]] = defaultdict(list)
    for t, (point, node) in anchors.items():
        if node is not None:
            groups[point, node].append(t)
    return [items for items in groups.values() if len(items) > 1]


def degrees(layout: Layout, anchors: Anchors) -> dict[Target, int]:
    """Count wire legs and physical terminals at each electrical contact."""
    counts = {t: int(t.role != "junction") for t in anchors}
    for r in layout.routes:
        counts[r.start] += 1
        counts[r.end] += 1
    for group in contacts(anchors):
        # Stacked, unwired Ground symbols only share the reference.
        if all(t.role == "ground" and counts[t] == 1 for t in group):
            continue
        degree = sum(counts[t] for t in group)
        for t in group:
            counts[t] = degree
    return counts


def locally_open(target: Target, node: UUID | None, degree: int) -> bool:
    """A free Ground or wire end can already have an electrical node."""
    return node is None or (target.role in ("ground", "junction") and degree == 1)


def _join(a: Route, b: Route, t: Target, anchors: Anchors) -> Route | None:
    """Retain the first identity and the path through the former branch."""
    start = a.start if a.end == t else a.end
    end = b.end if b.start == t else b.start
    if start == end:
        return None
    left = a.bends if a.end == t else a.bends[::-1]
    right = b.bends if b.start == t else b.bends[::-1]
    x, y = left[-1] if left else anchors[start][0]
    u, v = right[0] if right else anchors[end][0]
    p, q = anchors[t][0]
    straight = (x == p == u and min(y, v) < q < max(y, v)) or (
        y == q == v and min(x, u) < p < max(x, u)
    )
    bends = (*left, *(() if straight else ((p, q),)), *right)
    if len(bends) > 8192:
        return None
    return Route(start, end, bends, a.route_id)


def normalize(v: m.CrossoverVersion, changed: set[Target]) -> m.CrossoverVersion:
    """Simplify touched anchors only. One leg denotes a persistent free end."""
    layout = v.layout
    if not layout or not changed:
        return v
    anchors = layout.anchors(v.circuit)
    attached = {t for group in contacts(anchors) for t in group}
    routes = {r.route_id: r for r in layout.routes}
    links: dict[Target, dict[UUID, None]] = defaultdict(dict)
    for r in layout.routes:
        for t in (r.start, r.end):
            links[t][r.route_id] = None
    dead = set()
    for j in layout.junctions:
        t = Target(j.owner, "junction")
        if t not in changed:
            continue
        if not links[t]:
            dead.add(j.owner)
        elif t not in attached and len(links[t]) == 2:
            a, b = (routes[k] for k in links[t])
            joined = _join(a, b, t, anchors)
            if joined is None:
                continue
            dead.add(j.owner)
            del routes[b.route_id]
            routes[a.route_id] = joined
            links[joined.end].pop(b.route_id)
            links[joined.end][a.route_id] = None
    if not dead:
        return v
    return replace(
        v,
        layout=replace(
            layout,
            routes=tuple(routes.values()),
            junctions=tuple(j for j in layout.junctions if j.owner not in dead),
        ),
    )


def keep_contacts(v: m.CrossoverVersion, before: Anchors, layout: Layout) -> Layout:
    """Materialize a direct attachment as a real wire when its pins separate."""
    after = layout.anchors(v.circuit)
    routes = list(layout.routes)
    sources = {
        c.component_id for c in v.circuit.components if isinstance(c, m.ACVoltageSource)
    }
    for group in contacts(before):
        positions: dict[Point, Target] = {}
        for t in group:
            positions.setdefault(after[t][0], t)
        for a, b in pairwise(positions.values()):
            if (
                a.role == "negative"
                and a.owner in sources
                and b.role == "ground"
                or b.role == "negative"
                and b.owner in sources
                and a.role == "ground"
                or a.role == b.role == "ground"
            ):
                continue
            x, y = after[a][0]
            u, w = after[b][0]
            routes.append(Route(a, b, () if x == u or y == w else ((u, y),)))
    if len(routes) > 8192:
        raise ValueError("Too many wires.")
    return replace(layout, routes=tuple(routes))
