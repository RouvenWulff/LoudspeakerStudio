"""Immutable version-local drafting geometry. Only Circuit defines connectivity."""

from dataclasses import dataclass, field
from uuid import UUID, uuid4

from ._identity import validate_id
from .circuits import Circuit

type Point = tuple[int, int]
DEFAULT_SOURCE: Point = (3, 6)


def _point(point: Point) -> None:
    if (
        not isinstance(point, tuple)
        or len(point) != 2
        or not all(type(n) is int and abs(n) <= 90_000 for n in point)
    ):
        raise ValueError("Expected a bounded integer grid point")


@dataclass(frozen=True, slots=True)
class Placement:
    """Component UUID or independent Ground instance UUID, clockwise degrees."""

    owner: UUID
    position: Point
    rotation: int = 0

    def __post_init__(self) -> None:
        validate_id("symbol", self.owner)
        _point(self.position)
        if type(self.rotation) is not int or self.rotation not in (0, 90, 180, 270):
            raise ValueError("Expected quarter turns in degrees")

    def anchor(self, positive: bool) -> Point:
        """Keep terminal roles fixed while rotating about the symbol centre."""
        dx, dy = ((2, 0), (0, 2), (-2, 0), (0, -2))[self.rotation // 90]
        sign = -1 if positive else 1
        return self.position[0] + sign * dx, self.position[1] + sign * dy


@dataclass(frozen=True, slots=True)
class Junction:
    node: UUID
    position: Point
    owner: UUID = field(default_factory=uuid4)

    def __post_init__(self) -> None:
        validate_id("node", self.node)
        validate_id("junction", self.owner)
        _point(self.position)


@dataclass(frozen=True, slots=True)
class Target:
    """A local interaction endpoint, never identified by a node or coordinates."""

    owner: UUID
    role: str

    def __post_init__(self) -> None:
        validate_id("owner", self.owner)
        if not isinstance(self.role, str) or self.role not in (
            "positive",
            "negative",
            "ground",
            "junction",
        ):
            raise ValueError("Invalid schematic target")


@dataclass(frozen=True, slots=True)
class Route:
    start: Target
    end: Target
    bends: tuple[Point, ...] = ()
    route_id: UUID = field(default_factory=uuid4)

    def __post_init__(self) -> None:
        validate_id("route", self.route_id)
        if (
            not isinstance(self.start, Target)
            or not isinstance(self.end, Target)
            or self.start == self.end
        ):
            raise ValueError("Expected distinct endpoints")
        if not isinstance(self.bends, tuple):
            raise TypeError("Expected immutable waypoints")
        for point in self.bends:
            _point(point)


type Anchors = dict[Target, tuple[Point, UUID | None]]


@dataclass(frozen=True, slots=True)
class Layout:
    """All placed parts, local Ground instances, explicit junctions and routes."""

    parts: tuple[Placement, ...] = ()
    grounds: tuple[Placement, ...] = ()
    junctions: tuple[Junction, ...] = ()
    routes: tuple[Route, ...] = ()

    def __post_init__(self) -> None:
        for entries, kind in (
            (self.parts, Placement),
            (self.grounds, Placement),
            (self.junctions, Junction),
            (self.routes, Route),
        ):
            if not isinstance(entries, tuple) or not all(
                isinstance(e, kind) for e in entries
            ):
                raise TypeError("Expected an immutable tuple of schematic entries")
        ids = [p.owner for p in (*self.parts, *self.grounds)]
        ids.extend(j.owner for j in self.junctions)
        ids.extend(r.route_id for r in self.routes)
        if len(set(ids)) != len(ids):
            raise ValueError("Duplicate schematic identity")

    def anchors(self, circuit: Circuit) -> Anchors:
        """Validate associations and resolve endpoint geometry against one circuit."""
        parts = {c.component_id: c for c in circuit.components}
        if set(parts) != {p.owner for p in self.parts}:
            raise ValueError("Schematic placements must match the circuit")
        result: Anchors = {}
        for p in self.parts:
            c = parts[p.owner]
            result[Target(p.owner, "positive")] = (p.anchor(True), c.positive_node_id)
            result[Target(p.owner, "negative")] = (p.anchor(False), c.negative_node_id)
        for g in self.grounds:
            if circuit.ground_node_id is None:
                raise ValueError("Ground symbol requires the common reference")
            result[Target(g.owner, "ground")] = (g.position, circuit.ground_node_id)
        nodes = {n.node_id for n in circuit.nodes}
        for j in self.junctions:
            if j.node not in nodes:
                raise ValueError("Unknown junction node")
            result[Target(j.owner, "junction")] = (j.position, j.node)
        for route in self.routes:
            if route.start not in result or route.end not in result:
                raise ValueError("Unknown route target")
            start, node = result[route.start]
            end, other = result[route.end]
            if node is None or node != other:
                raise ValueError("Route requires an existing common node")
            previous = start
            for point in (*route.bends, end):
                if (previous[0] == point[0]) == (previous[1] == point[1]):
                    raise ValueError("Expected nonzero orthogonal segment")
                previous = point
        return result

    @classmethod
    def inventory(cls, circuit: Circuit) -> "Layout":
        """Display an unrouted circuit in storage order without guessing wires."""
        return cls(
            tuple(
                Placement(c.component_id, ((i % 3 - 1) * 9, (i // 3) * 7))
                for i, c in enumerate(circuit.components)
            )
        )
