"""Indexed, exact grid queries for a single proposed wire and transient guides."""

from bisect import bisect_left, bisect_right
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from itertools import pairwise
from uuid import UUID

from loudspeakerstudio import models as m
from loudspeakerstudio.models.schematic import Anchors, Layout, Point, Route, Target

type Key = UUID | Target
type Line = tuple[Point, Point]


@dataclass(frozen=True)
class Plan:
    """One new route per consecutive pair, with no synthetic pins at bends."""

    intermediate: tuple[Target, ...]
    bends: tuple[tuple[Point, ...], ...]


def _groups(links: dict[Key, set[Key]]) -> dict[Key, Key]:
    """Index the connected sets once per circuit, without running a solve."""
    groups: dict[Key, Key] = {}
    for seed in links:
        if seed not in groups:
            pending = [seed]
            while pending:
                here = pending.pop()
                if here not in groups:
                    groups[here] = seed
                    pending.extend(links[here])
    return groups


class Grid:
    """Rebuild on layout or topology changes, never during pointer movement."""

    def __init__(self, anchors: Anchors, layout: Layout, circuit: m.Circuit) -> None:
        self.anchors = anchors
        self.route_count = len(layout.routes)
        self.junction_count = len(layout.junctions)
        self.node_count = len(circuit.nodes)
        self.at: dict[Point, list[Target]] = defaultdict(list)
        self.rows: dict[int, list[int]] = defaultdict(list)
        self.columns: dict[int, list[int]] = defaultdict(list)
        for t, (point, _) in anchors.items():
            self.at[point].append(t)
        for x, y in self.at:
            self.rows[y].append(x)
            self.columns[x].append(y)
        for line in (*self.rows.values(), *self.columns.values()):
            line.sort()
        self.edges: dict[tuple[int, int], list[tuple[int, int, Route, int]]] = (
            defaultdict(list)
        )
        for r in layout.routes:
            path = (anchors[r.start][0], *r.bends, anchors[r.end][0])
            for i, (a, b) in enumerate(pairwise(path)):
                axis = int(a[0] == b[0])
                low, high = sorted((a[axis], b[axis]))
                self.edges[axis, a[1 - axis]].append((low, high, r, i))
        # Mirror ideal-link contraction on a draft, including still-open pins.
        # Only source-cycle checks also treat voltage sources as graph edges.
        links: dict[Key, set[Key]] = defaultdict(set)
        sources = []
        branches = []
        for part in circuit.components:
            p, n = (
                self.key(Target(part.component_id, role))
                for role in ("positive", "negative")
            )
            if isinstance(part, m.ACVoltageSource):
                sources.append((p, n))
            elif getattr(part, "state", None) == m.ComponentState.BYPASSED:
                links[p].add(n)
                links[n].add(p)
            else:
                branches.append((p, n, part.reference))
        self.contracted = _groups(links)
        self.conflicts: dict[Key, dict[Key, str]] = defaultdict(dict)
        for p, n, reference in branches:
            p, n = self.contracted.get(p, p), self.contracted.get(n, n)
            if p != n:
                self.conflicts[p][n] = self.conflicts[n][p] = reference
        for p, n in sources:
            links[p].add(n)
            links[n].add(p)
        self.ideal = _groups(links)

    def hits(self, point: Point) -> list[tuple[Route, int]]:
        """Only inspect the two grid lines under the pointer. Count a bend once."""
        hits = []
        for axis in (0, 1):
            for low, high, route, index in self.edges.get((axis, point[1 - axis]), ()):
                if low <= point[axis] <= high and not (
                    index and route.bends[index - 1] == point
                ):
                    hits.append((route, index))
        return hits

    def key(self, t: Target) -> Key:
        return self.anchors[t][1] or t

    def aligned(self, moving: Iterable[Point], exclude: set[UUID]) -> tuple[Line, ...]:
        """Nearest stationary terminals on both axes with a visual cap."""
        result: dict[tuple[Point, int, int], Line] = {}
        for p in moving:
            for axis, values in enumerate(
                (self.rows.get(p[1], []), self.columns.get(p[0], []))
            ):
                for side, indices in enumerate(
                    (
                        range(bisect_left(values, p[axis]) - 1, -1, -1),
                        range(bisect_right(values, p[axis]), len(values)),
                    )
                ):
                    for i in indices:
                        q = (values[i], p[1]) if axis == 0 else (p[0], values[i])
                        if all(t.owner not in exclude for t in self.at[q]):
                            # Do not overpaint a nearer guide with the same
                            # line from the far pin of a horizontal/vertical part.
                            key = (q, axis, side)
                            prior = result.get(key)
                            if prior is None or abs(p[axis] - q[axis]) < abs(
                                prior[0][axis] - q[axis]
                            ):
                                result[key] = (p, q)
                            if len(result) >= 12:
                                return tuple(result.values())
                            break
        return tuple(result.values())

    def continuations(
        self, previous: Point, point: Point
    ) -> Iterable[tuple[Point, ...]]:
        """Look ahead and to both sides. A second viable stop proves ambiguity."""
        for axis, values in enumerate(
            (self.rows.get(point[1], []), self.columns.get(point[0], []))
        ):
            for step in (-1, 1):
                if (point[axis] - previous[axis]) * step < 0:
                    continue
                i = (
                    bisect_left(values, point[axis]) - 1
                    if step < 0
                    else bisect_right(values, point[axis])
                )
                if 0 <= i < len(values):
                    yield tuple(
                        (values[j], point[1]) if axis == 0 else (point[0], values[j])
                        for j in (i, i + step)
                        if 0 <= j < len(values)
                    )

    def single(self, p: Point) -> Target:
        targets = self.at[p]
        if any(
            not (
                (i == 0 and r.start in targets)
                or (i == len(r.bends) and r.end in targets)
            )
            for r, i in self.hits(p)
        ):
            raise ValueError("A terminal overlaps another wire. Separate them first.")
        if len(targets) > 1 and len({self.key(t) for t in targets}) > 1:
            raise ValueError("Overlapping terminals. Separate them before wiring.")
        return next((t for t in targets if t.role == "junction"), targets[0])

    def _validate(self, keys: set[Key], explicit: set[Key], points: set[Point]) -> None:
        groups = set()
        for key in keys:
            group = self.ideal.get(key)
            if group is not None:
                if group in groups:
                    raise ValueError(
                        "Wire would short a source or bridge an ideal link."
                    )
                groups.add(group)
        # Explicit node-to-node links can intentionally shunt a remote branch.
        # A newly inferred contact must never introduce such a shunt, nor can
        # one stroke run through both terminals of the same symbol.
        seen: set[UUID] = set()
        for point in points:
            for t in self.at.get(point, ()):
                if t.role in ("positive", "negative"):
                    if t.owner in seen:
                        raise ValueError(
                            "Wire would bypass a component. Route around its terminal."
                        )
                    seen.add(t.owner)
        keys = {self.contracted.get(k, k) for k in keys}
        explicit = {self.contracted.get(k, k) for k in explicit}
        for key in keys - explicit:
            conflicts = self.conflicts.get(key)
            if conflicts:
                for other in keys.intersection(conflicts):
                    raise ValueError(
                        f"Wire would bypass {conflicts[other]}. Route around it."
                    )

    def plan(
        self, path: tuple[Point, ...], ends: Iterable[Key], *, inferred: bool = False
    ) -> Plan:
        """Walk in drawing order. Count each bend on the incoming leg."""
        if len(path) < 2 or path[0] == path[-1]:
            raise ValueError("Choose a distinct destination.")
        explicit = set(ends)
        keys = explicit.copy()
        middle = []
        pieces = []
        bends: list[Point] = []
        visited = {path[0], path[-1]}
        spans: dict[tuple[int, int], list[tuple[int, int]]] = defaultdict(list)
        for endpoint in visited:
            if endpoint in self.at:
                self.single(endpoint)

        for index, (a, b) in enumerate(pairwise(path)):
            vertical = a[0] == b[0]
            line = self.columns.get(a[0], []) if vertical else self.rows.get(a[1], [])
            low, high = sorted((a[int(vertical)], b[int(vertical)]))
            row = (int(vertical), a[0] if vertical else a[1])
            if any(lo < high and low < hi for lo, hi, _, _ in self.edges.get(row, ())):
                raise ValueError("This wire already exists along part of the route.")
            if any(lo < high and low < hi for lo, hi in spans[row]):
                raise ValueError("Wire overlaps itself. Choose a simpler route.")
            spans[row].append((low, high))
            values = line[bisect_left(line, low) : bisect_right(line, high)]
            if a[int(vertical)] > b[int(vertical)]:
                values.reverse()
            for value in values:
                p = (a[0], value) if vertical else (value, a[1])
                if p == a or (p == b and index == len(path) - 2):
                    continue
                if p in visited:
                    raise ValueError(
                        "Wire returns to a terminal. Choose a simpler route."
                    )
                visited.add(p)
                target = self.single(p)
                keys.add(self.key(target))
                middle.append(target)
                pieces.append(tuple(bends))
                bends.clear()
            if index < len(path) - 2 and b not in self.at:
                bends.append(b)
        pieces.append(tuple(bends))
        # A suggested end must never receive the manual shunt exception.
        self._validate(keys, set() if inferred else explicit, visited)
        return Plan(tuple(middle), tuple(pieces))
