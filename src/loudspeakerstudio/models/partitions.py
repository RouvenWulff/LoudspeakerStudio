"""Ordered rectangular cuts. Dimensions in mm, volumes in m³."""

from dataclasses import dataclass, field, replace
from decimal import Decimal
from uuid import UUID, uuid4

from .cabinet import Cabinet, exact


@dataclass(frozen=True, slots=True)
class Partition:
    """Split one leaf, retaining its ID on the lower or right side."""

    source: UUID
    other: UUID
    horizontal: bool
    position: int
    thickness: int
    id: UUID = field(default_factory=uuid4)

    def __post_init__(self) -> None:
        if (
            not all(isinstance(k, UUID) for k in (self.source, self.other, self.id))
            or type(self.horizontal) is not bool
        ):
            raise ValueError("Invalid partition identity or orientation.")
        if any(
            type(n) is not int or not 1 <= n <= 10**9
            for n in (self.position, self.thickness)
        ):
            raise ValueError("Enter positive whole millimetres for the partition.")


@dataclass(frozen=True, slots=True)
class Cell:
    left: Decimal
    top: Decimal
    right: Decimal
    bottom: Decimal
    depth: Decimal
    front: Decimal = Decimal()

    @property
    def bounds(self) -> "Bounds":
        return (
            (self.left, self.right),
            (self.top, self.bottom),
            (self.front, self.front + self.depth),
        )

    @property
    def gross(self) -> Decimal:
        return (self.right - self.left) * (self.bottom - self.top) * self.depth / 10**9

    def span(self, horizontal: bool) -> tuple[Decimal, Decimal]:
        return (self.top, self.bottom) if horizontal else (self.left, self.right)

    def cut(self, wall: Partition) -> tuple["Cell", "Cell", "Cell"]:
        start, end = self.span(wall.horizontal)
        a = Decimal(wall.position)
        b = a + wall.thickness
        if not start < a < b < end:
            raise ValueError("Partition must leave positive clear space on both sides.")
        if wall.horizontal:
            return (
                replace(self, bottom=a),
                replace(self, top=a, bottom=b),
                replace(self, top=b),
            )
        return (
            replace(self, right=a),
            replace(self, left=a, right=b),
            replace(self, left=b),
        )


# Internal chamber coordinates use the same outside observer as driver mounts.
# Each signed axis describes a local coordinate in world X, Y, Z.
VIEWS = {
    "front": (1, 2, 3),
    "rear": (-1, 2, -3),
    "left": (-3, 2, 1),
    "right": (3, 2, -1),
    "top": (1, -3, 2),
    "bottom": (1, 3, -2),
    "section": (3, 2, 1),
}
Span = tuple[Decimal, Decimal]
Bounds = tuple[Span, ...]


def project(
    box: Cabinet, bounds: Bounds, face: str, *, inverse: bool = False
) -> Bounds:
    lengths = [exact(a or 0) * 1000 for a in (box.width, box.height, box.depth)]
    lengths[1] -= exact(box.recess) * 1000
    axes = VIEWS[face]
    result = list(bounds)
    for i, axis in enumerate(axes):
        j = abs(axis) - 1
        a, b = bounds[i if inverse else j]
        result[j if inverse else i] = (
            (a, b) if axis > 0 else (lengths[j] - b, lengths[j] - a)
        )
    return tuple(result)


@dataclass(frozen=True, slots=True)
class Internal:
    """Outer envelope centred on X/Y, measured from the parent's inner face."""

    source: UUID
    other: UUID
    face: str
    x: float
    y: float
    width: int
    height: int
    depth: int
    thickness: int
    full_width: bool = False
    full_height: bool = False
    full_depth: bool = False

    def __post_init__(self) -> None:
        if (
            not isinstance(self.source, UUID)
            or not isinstance(self.other, UUID)
            or not isinstance(self.face, str)
            or self.face not in VIEWS
            or self.face == "section"
            or any(type(n) is not bool for n in self.full)
        ):
            raise ValueError("Invalid internal chamber or mounting surface.")
        for key in ("x", "y"):
            value = getattr(self, key)
            if (
                type(value) not in (int, float)
                or not 1 <= value <= 10**9
                or value * 2 % 1
            ):
                raise ValueError("Use whole or half millimetres for internal centres.")
            if value % 1 == 0:
                object.__setattr__(self, key, int(value))
        if any(
            type(n) is not int or not 1 <= n <= 10**9
            for n in (
                self.width,
                self.height,
                self.depth,
                self.thickness,
            )
        ):
            raise ValueError(
                "Use positive whole millimetres for internal construction."
            )

    @property
    def full(self) -> tuple[bool, ...]:
        return self.full_width, self.full_height, self.full_depth

    def resolve(self, box: Cabinet, parent: Cell) -> tuple[Cell, Cell]:
        envelope = []
        air = []
        for (lo, hi), centre, size, full in zip(
            project(box, parent.bounds, self.face),
            (self.x, self.y, None),
            (self.width, self.height, self.depth),
            self.full,
            strict=True,
        ):
            start = lo if centre is None else Decimal(centre) - Decimal(size) / 2
            a, b = (lo, hi) if full else (start, start + size)
            if a < lo or b > hi:
                raise ValueError(
                    "Internal chamber exceeds parent space. Check dimensions."
                )
            envelope.append((a, b))
            inner = (
                a + (self.thickness if a > lo else 0),
                b - (self.thickness if b < hi else 0),
            )
            if inner[0] >= inner[1]:
                raise ValueError("Panel thickness leaves no clear internal space.")
            air.append(inner)
        return tuple_cell(
            project(box, tuple(envelope), self.face, inverse=True)
        ), tuple_cell(project(box, tuple(air), self.face, inverse=True))


def tuple_cell(bounds: Bounds) -> Cell:
    (x, u), (y, v), (z, w) = bounds
    return Cell(x, y, u, v, w - z, z)


def subtract(bounds: Bounds, cut: Bounds) -> list[Bounds]:
    """Peel disjoint slabs from a cuboid. Face contact removes no volume."""
    # Reject a separating axis before allocating slabs. Check empty
    # spans too, even if they fall entirely inside the opposite interval.
    if len(bounds) != 3 or len(cut) != 3:
        raise ValueError("Expected three spans per cuboid.")
    for axis in (0, 1, 2):
        a, b = bounds[axis]
        c, d = cut[axis]
        if b <= c or d <= a or b <= a or d <= c:
            return [bounds]
    left = list(bounds)
    slabs = []
    for i, (c, d) in enumerate(cut):
        a, b = left[i]
        if a < c:
            left[i] = (a, c)
            slabs.append(tuple(left))
        if b > d:
            left[i] = (d, b)
            slabs.append(tuple(left))
        left[i] = (max(a, c), min(b, d))
    return slabs


def connected(pieces: list[Bounds]) -> bool:
    """Only open faces connect air. An edge or corner is insufficient."""
    if len(pieces) < 2:
        return bool(pieces)

    # Subtraction leaves positive-volume cuboids. Only opposite faces on
    # the same plane can meet. Index their exact decimal coordinates.
    faces: dict[tuple[int, int, Decimal], list[int]] = {}
    for i, piece in enumerate(pieces):
        if len(piece) != 3:
            raise ValueError("Expected three spans per cuboid.")
        for axis, span in enumerate(piece):
            if span[0] >= span[1]:
                return False
            for side, coordinate in enumerate(span):
                faces.setdefault((axis, side, coordinate), []).append(i)

    reached = {0}
    todo = [0]
    while todo and len(reached) < len(pieces):
        piece = pieces[todo.pop()]
        for axis, span in enumerate(piece):
            for side, coordinate in enumerate(span):
                for i in faces.get((axis, 1 - side, coordinate), ()):
                    if i in reached:
                        continue
                    other = pieces[i]
                    if all(
                        piece[j][0] < other[j][1] and other[j][0] < piece[j][1]
                        for j in range(3)
                        if j != axis
                    ):
                        reached.add(i)
                        todo.append(i)
    return len(reached) == len(pieces)


@dataclass(frozen=True)
class Layout:
    cells: dict[UUID, Cell]
    boards: dict[UUID, Cell]
    envelopes: dict[UUID, Cell] = field(default_factory=dict)
    air: dict[UUID, list[Bounds]] = field(default_factory=dict)

    def gross(self, uid: UUID) -> Decimal:
        if uid not in self.air:
            return self.cells[uid].gross
        return sum((tuple_cell(b).gross for b in self.air[uid]), Decimal())

    def locate(self, point: tuple[float, ...]) -> UUID | None:
        for uid, cell in self.cells.items():
            for piece in self.air.get(uid, [cell.bounds]):
                if all(
                    float(a) - 1e-8 <= value <= float(b) + 1e-8
                    for (a, b), value in zip(piece, point, strict=True)
                ):
                    return uid
        return None

    def material(self, uid: UUID) -> Decimal:
        return self.envelopes[uid].gross - self.cells[uid].gross

    def adjacent(self, uid: UUID) -> list[UUID]:
        if uid in self.envelopes:
            return []
        c = self.cells[uid]
        return [
            k
            for k, b in self.boards.items()
            if (c.top == b.bottom or c.bottom == b.top)
            and max(c.left, b.left) < min(c.right, b.right)
            or (c.left == b.right or c.right == b.left)
            and max(c.top, b.top) < min(c.bottom, b.bottom)
        ]


def interior(box: Cabinet) -> Cell:
    g = box.geometry()
    if not g.clear:
        raise ValueError(g.error)
    x = exact(box.panel("left") or 0) * 1000
    y = exact(box.panel("top") or 0) * 1000
    return Cell(
        x,
        y,
        x + exact(g.clear.width) * 1000,
        y + exact(g.clear.height) * 1000,
        exact(g.clear.depth) * 1000,
        exact(box.panel("front") or 0) * 1000,
    )


def subdivide(
    box: Cabinet, walls: tuple[Partition, ...], internals: tuple[Internal, ...] = ()
) -> Layout:
    if not walls and not internals:
        return Layout({}, {})
    rooms = {(walls[0].source if walls else internals[0].source): interior(box)}
    boards: dict[UUID, Cell] = {}
    for wall in walls:
        if wall.source not in rooms or wall.other in rooms or wall.id in boards:
            raise ValueError("Choose a constructed chamber and an unallocated chamber.")
        rooms[wall.other], boards[wall.id], rooms[wall.source] = rooms[wall.source].cut(
            wall
        )
    layout = Layout(rooms, boards)
    for inner in internals:
        if inner.source not in rooms or inner.other in rooms:
            raise ValueError(
                "Select an existing parent and an unallocated internal chamber."
            )
        parent = rooms[inner.source]
        outer, clear = inner.resolve(box, parent)
        old = layout.air.get(inner.source, [parent.bounds])
        pieces = [b for piece in old for b in subtract(piece, outer.bounds)]
        if len(pieces) > 1024:
            raise ValueError(
                "Too many separate regions to verify chamber connectivity."
            )
        if (
            layout.gross(inner.source)
            - sum((tuple_cell(b).gross for b in pieces), Decimal())
            != outer.gross
        ):
            raise ValueError("Internal chambers overlap.")
        layout.air[inner.source] = pieces
        rooms[inner.other] = clear
        layout.envelopes[inner.other] = outer
    if any(not connected(pieces) for pieces in layout.air.values()):
        raise ValueError("This divides or consumes the remaining air. Use a partition.")
    return layout
