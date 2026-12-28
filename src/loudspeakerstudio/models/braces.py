"""Parametric cabinet stock. World coordinates and local cutouts in mm."""

from dataclasses import dataclass, field, replace
from decimal import Decimal as D
from uuid import UUID, uuid4

from .partitions import Bounds, Cell, Layout, Span, connected, subtract, tuple_cell

PI = D("3.141592653589793238462643383279502884197")
KINDS = ("Window", "Shelf", "Cross", "T", "Bar")
PLANES = ((2, 1), (0, 2), (0, 1))


def integer(n: int, low: int = 1) -> None:
    if type(n) is not int or not low <= n <= 10**9:
        raise ValueError(f"Enter whole millimetres from {low} to 1000000000.")


@dataclass(frozen=True, slots=True)
class Cutout:
    """Centre relative to the low corner of the plate in its local plane."""

    x: int
    y: int
    width: int
    height: int
    radius: int = 0
    circular: bool = True

    def __post_init__(self) -> None:
        for n in (self.x, self.y, self.width, self.height):
            integer(n)
        integer(self.radius, 0)
        if type(self.circular) is not bool or (
            self.circular and (self.width != self.height or self.radius)
        ):
            raise ValueError("A round cutout needs one diameter.")


@dataclass(frozen=True, slots=True)
class Brace:
    """Plate leading position or along-bar reference and transverse leading edges."""

    room: UUID
    kind: str
    axis: int
    point: tuple[int, ...]
    thickness: int
    width: int = 30
    radius: int = 0
    edges: tuple[int, ...] = ()
    dx: int = 0
    dy: int = 0
    holes: tuple[Cutout, ...] = ()
    name: str = ""
    id: UUID = field(default_factory=uuid4)
    turn: int = 0
    pattern: str = "1"
    web: int | None = None

    @property
    def extended(self) -> bool:
        return (
            self.kind == "T"
            or bool(self.turn)
            or self.pattern != "1"
            or self.web is not None
        )

    def __post_init__(self) -> None:
        if (
            not isinstance(self.room, UUID)
            or not isinstance(self.id, UUID)
            or self.kind not in KINDS
            or type(self.turn) is not int
            or self.turn not in range(4)
            or self.pattern not in ("1", "2H", "2V", "4")
            or type(self.axis) is not int
            or self.axis not in range(3)
            or not isinstance(self.name, str)
            or len(self.name) > 100
            or not (self.name or " ").isprintable()
            or not isinstance(self.point, tuple)
            or len(self.point) != 3
            or not isinstance(self.edges, tuple)
            or len(self.edges) not in (0, 4)
            or not isinstance(self.holes, tuple)
            or len(self.holes) > 64
            or not all(isinstance(h, Cutout) for h in self.holes)
        ):
            raise ValueError("Invalid brace definition.")
        for n in (self.thickness, self.width, *self.edges):
            integer(n)
        for n in (*self.point, self.dx, self.dy):
            integer(n, -(10**9))
        integer(self.radius, 0)
        if self.web is not None:
            integer(self.web)

    @property
    def title(self) -> str:
        return self.name or ("T-Brace" if self.kind == "T" else self.kind + " brace")

    @property
    def plane(self) -> tuple[int, int]:
        return PLANES[self.axis]

    def at(self, axis: int, value: int) -> "Brace":
        pos = list(self.point)
        pos[axis] = value
        return replace(self, point=tuple(pos))


def extent(span: Span) -> D:
    return span[1] - span[0]


def overlap(a: Span, b: Span) -> D:
    return min(a[1], b[1]) - max(a[0], b[0])


def centred(m: D, w: D) -> Span:
    return m - w / 2, m + w / 2


@dataclass(frozen=True, slots=True)
class Opening:
    """Rounded rectangle including the circle as a limiting case."""

    x: Span
    y: Span
    r: D

    @property
    def area(self) -> D:
        return extent(self.x) * extent(self.y) - (4 - PI) * self.r**2

    def intersects(self, other: "Opening") -> bool:
        radius = self.r + other.r
        if not radius:
            return overlap(self.x, other.x) > 0 and overlap(self.y, other.y) > 0
        # Distance between the two rectangles of arc centres.
        return (
            sum(
                max(D(), radius + max(a[0] - b[1], b[0] - a[1])) ** 2
                for a, b in ((self.x, other.x), (self.y, other.y))
            )
            < radius**2
        )

    def contains(self, other: "Opening") -> bool:
        margins = (
            min(other.x[0] - self.x[0], self.x[1] - other.x[1]),
            min(other.y[0] - self.y[0], self.y[1] - other.y[1]),
        )
        r = max(D(), self.r - other.r)
        return min(margins) >= 0 and sum(max(D(), r - m) ** 2 for m in margins) <= r**2

    def chord(self, along_x: bool, position: D) -> Span | None:
        """Section at constant X (or Y), returning the open interval on Y (or X)."""
        a, b = (self.x, self.y) if along_x else (self.y, self.x)
        if not a[0] < position < a[1]:
            return None
        offset = max(D(), self.r - min(position - a[0], a[1] - position))
        trim = self.r - max(D(), self.r**2 - offset**2).sqrt()
        return b[0] + trim, b[1] - trim


def patch(bounds: Bounds, axis: int, span: Span) -> Bounds:
    return (*bounds[:axis], span, *bounds[axis + 1 :])


@dataclass(frozen=True, slots=True)
class Stock:
    brace: Brace
    bounds: Bounds
    blocks: tuple[Bounds, ...]
    openings: tuple[Opening, ...]

    def span(self, axis: int) -> Span:
        """Actual stock extents after clipping, independent of the cell outline."""
        return (
            min(block[axis][0] for block in self.blocks),
            max(block[axis][1] for block in self.blocks),
        )

    @property
    def volume(self) -> D:
        if self.brace.kind in ("Cross", "T"):
            return (
                sum((tuple_cell(b).gross for b in self.blocks), D())
                - D(self.brace.width) ** 2 * self.brace.thickness / 10**9
            )
        return (
            tuple_cell(self.bounds).gross
            - sum((h.area for h in self.openings), D()) * self.brace.thickness / 10**9
        )

    def growth(self, axis: int) -> D:
        """Local material gain in m³ per mm of clear span, before contact changes."""
        b = self.brace
        if b.kind == "Bar":
            return D(b.width * b.thickness) / 10**9 if b.axis == axis else D()
        if axis == b.axis:
            return D()
        u, v = b.plane
        if b.kind == "Window":
            left, right, top, bottom = b.edges or (b.width,) * 4
            strip = D(top + bottom if axis == u else left + right)
            if b.pattern in ("4", "2H" if axis == u else "2V"):
                strip += b.web or b.width
        elif b.kind == "T":
            half_axis = u if b.turn % 2 else v
            strip = D(b.width) / (2 if axis == half_axis else 1)
        elif b.kind == "Shelf":
            strip = extent(self.bounds[v if axis == u else u])
        else:
            strip = D(b.width)
        return strip * b.thickness / 10**9

    def clears(self, block: Bounds, round_axis: int | None = None) -> bool:
        u, v = self.brace.plane
        n = self.brace.axis
        radius = extent(block[u]) / 2 if n == round_axis else D()
        if round_axis is not None and n != round_axis:
            # Cylinder across a plate. Its widest chord inside the material,
            # projected along the normal, bounds the actual overlap exactly.
            r = extent(block[n]) / 2
            mid = block[n][0] + r
            a, z = self.bounds[n]
            gap = max(D(), a - mid, mid - z)
            if gap >= r:
                return True
            along = v if u == round_axis else u
            centre = sum(block[along], D()) / 2
            block = patch(block, along, centred(centre, 2 * (r * r - gap * gap).sqrt()))
        return any(
            h.contains(Opening(block[u], block[v], radius)) for h in self.openings
        )

    def collides(
        self,
        bounds: Bounds,
        round_axis: int | None = None,
        *,
        mouth_axis: int | None = None,
    ) -> bool:
        """A port mouth is a plane. Its open area must also clear flush stock."""
        for block in self.blocks:
            if any(
                not a[0] <= b[0] <= a[1] if axis == mouth_axis else overlap(a, b) <= 0
                for axis, (a, b) in enumerate(zip(block, bounds, strict=True))
            ):
                continue
            if round_axis is not None:
                u, v = PLANES[round_axis]
                if not Opening(bounds[u], bounds[v], extent(bounds[u]) / 2).intersects(
                    Opening(block[u], block[v], D())
                ):
                    continue
            if not self.clears(bounds, round_axis):
                return True
        return False

    def barriers(self) -> list[Bounds]:
        """Conservative inscribed passages for face-connected air checks."""
        pieces = list(self.blocks)
        u, v = self.brace.plane
        for h in self.openings:
            inset = h.r * (1 - D("0.5").sqrt())
            void = patch(
                patch(self.bounds, u, (h.x[0] + inset, h.x[1] - inset)),
                v,
                (h.y[0] + inset, h.y[1] - inset),
            )
            pieces = [s for p in pieces for s in subtract(p, void)]
        return pieces


def automatic_hole(cell: Cell, b: Brace) -> Cutout:
    """Find a free region on the plate, including between existing holes."""
    u, v = b.plane
    w, h = (int(extent(cell.bounds[i])) for i in (u, v))
    for divisor in (2, 3, 5, 8, 16, 32):
        size = max(1, min(w, h) // divisor)
        for i in range(1, divisor):
            for j in range(1, divisor):
                x, y = round(w * i / divisor), round(h * j / divisor)
                if min(x, y, w - x, h - y) <= size / 2:
                    continue
                hole = Cutout(x, y, size, size)
                try:
                    apertures(
                        replace(b, kind="Shelf", holes=(*b.holes, hole)), cell.bounds
                    )
                except ValueError:
                    continue
                return hole
    raise ValueError("Leave room for another cutout.")


def apertures(b: Brace, bounds: Bounds) -> tuple[Opening, ...]:
    u, v = b.plane
    x, y = bounds[u], bounds[v]
    if b.kind == "Window":
        left, r, t, d = b.edges or (b.width,) * 4

        def divide(low: D, high: D, split: bool) -> tuple[Span, ...]:
            if not split:
                return ((low, high),)
            a, z = centred((low + high) / 2, D(b.web or b.width))
            return ((low, a), (z, high))

        xs = divide(x[0] + left, x[1] - r, b.pattern in ("2V", "4"))
        ys = divide(y[0] + t, y[1] - d, b.pattern in ("2H", "4"))
        holes = [Opening(a, z, D(b.radius)) for z in ys for a in xs]
    else:
        holes = [
            Opening(
                centred(x[0] + h.x, D(h.width)),
                centred(y[0] + h.y, D(h.height)),
                D(h.width) / 2 if h.circular else D(h.radius),
            )
            for h in b.holes
        ]
    if not holes:
        raise ValueError("Keep a through opening or use a partition.")
    for i, hole in enumerate(holes):
        if min(extent(hole.x), extent(hole.y)) <= 0:
            raise ValueError("Frame widths close the opening.")
        if 2 * hole.r > min(extent(hole.x), extent(hole.y)):
            raise ValueError("Corner radius exceeds half the shorter side.")
        if any(lo <= a or hi >= d for (lo, hi), (a, d) in ((hole.x, x), (hole.y, y))):
            raise ValueError("Keep cutouts inside the plate with a positive rim.")
        if any(hole.intersects(other) for other in holes[:i]):
            raise ValueError("Cutouts overlap.")
    return tuple(holes)


def supported(
    layout: Layout, room: UUID, bounds: Bounds, axis: int, anchor: Span
) -> Bounds:
    """Trim the length at child faces on either side of the intended joint."""
    low, high = bounds[axis]
    for uid, outer in layout.envelopes.items():
        cut = outer.bounds
        if uid == room or outer.gross >= layout.cells[room].gross:
            continue
        if any(overlap(cut[i], bounds[i]) <= 0 for i in PLANES[axis]):
            continue
        if cut[axis][1] <= anchor[0]:
            low = max(low, cut[axis][1])
        elif cut[axis][0] >= anchor[1]:
            high = min(high, cut[axis][0])
        else:
            raise ValueError("Brace joint inside an internal chamber.")
    if low >= high or not low <= anchor[0] <= anchor[1] <= high:
        raise ValueError("Brace reference outside the available span.")
    return patch(bounds, axis, (low, high))


def resolve(b: Brace, layout: Layout) -> Stock:
    if b.room not in layout.cells:
        raise ValueError("Select a constructed chamber.")
    space = layout.cells[b.room].bounds
    u, v = b.plane
    n = b.axis
    pos = D(b.point[n])
    bounds = space
    holes: tuple[Opening, ...] = ()
    blocks: tuple[Bounds, ...] = ()
    if b.kind == "Bar":
        for i, size in ((u, b.width), (v, b.thickness)):
            start = D(b.point[i])
            if (
                start < space[i][0]
                or start + size > space[i][1]
                or size >= extent(space[i])
            ):
                raise ValueError("Bar crosses a wall or leaves no passage.")
            bounds = patch(bounds, i, (start, start + size))
        # A resize can shorten a span past the original click.
        pos = min(max(pos, space[n][0]), space[n][1])
        bounds = supported(layout, b.room, bounds, n, (pos, pos))
    else:
        if (
            pos < space[n][0]
            or pos + b.thickness > space[n][1]
            or b.thickness >= extent(space[n])
        ):
            raise ValueError("Brace crosses a panel or partition.")
        bounds = patch(space, n, (pos, pos + b.thickness))
        if b.kind in ("Cross", "T"):
            strips = []
            for i, offset in ((u, b.dx), (v, b.dy)):
                a, d = space[i]
                band = centred((a + d) / 2 + offset, D(b.width))
                if band[0] <= a or band[1] >= d:
                    raise ValueError("Leave clear space around the cross.")
                strips.append(patch(bounds, i, band))
            if b.kind == "T":
                # Keep the full lap. Clip the arm on the unused side before
                # resolving its support so obstacles there have no effect.
                arm = b.turn % 2
                along = u if arm else v
                joint = strips[1 - arm][along]
                lo, hi = space[along]
                span = (lo, joint[1]) if b.turn in (0, 3) else (joint[0], hi)
                strips[arm] = patch(strips[arm], along, span)
            blocks = (
                supported(layout, b.room, strips[0], v, strips[1][v]),
                supported(layout, b.room, strips[1], u, strips[0][u]),
            )
        else:
            holes = apertures(b, bounds)
    return Stock(b, bounds, blocks or (bounds,), holes)


@dataclass
class Assembly:
    stock: dict[UUID, Stock] = field(default_factory=dict)
    errors: dict[UUID, str] = field(default_factory=dict)

    def material(self, room: UUID | None = None) -> D:
        return sum(
            (
                s.volume
                for s in self.stock.values()
                if room is None or s.brace.room == room
            ),
            D(),
        )

    @property
    def error(self) -> str:
        return next(iter(self.errors.values()), "")


def assemble(braces: tuple[Brace, ...], layout: Layout) -> Assembly:
    if len({b.id for b in braces}) != len(braces):
        raise ValueError("Duplicate brace identity.")
    result = Assembly()
    by_room: dict[UUID, list[Stock]] = {}
    for b in braces:
        try:
            s = resolve(b, layout)
        except ValueError as exc:
            result.errors[b.id] = str(exc)
            continue
        result.stock[b.id] = s
        cell = layout.cells[b.room]
        if any(
            outer.gross < cell.gross and s.collides(outer.bounds)
            for outer in layout.envelopes.values()
        ):
            result.errors[b.id] = "Brace intersects an internal chamber."
        group = by_room.setdefault(b.room, [])
        for other in group:
            if any(
                all(overlap(left, r) > 0 for left, r in zip(a, c, strict=True))
                and not s.clears(c)
                and not other.clears(a)
                for a in s.blocks
                for c in other.blocks
            ):
                result.errors[b.id] = result.errors[other.brace.id] = (
                    "Brace material overlaps."
                )
        group.append(s)
    for room, items in by_room.items():
        if any(s.brace.id in result.errors for s in items):
            continue
        # A separated plate with a through opening, bar or cross leaves one
        # connected space. Test groups and additional obstacles together.
        if len(items) == 1 and room not in layout.air:
            continue
        air = layout.air.get(room, [layout.cells[room].bounds])
        for item in items:
            for block in item.barriers():
                air = [p for piece in air for p in subtract(piece, block)]
                if len(air) > 1024:
                    break
            if len(air) > 1024:
                break
        if len(air) > 1024 or not connected(air):
            for item in items:
                result.errors[item.brace.id] = (
                    "Air path uncertain. Separate braces or enlarge openings."
                )
    return result
