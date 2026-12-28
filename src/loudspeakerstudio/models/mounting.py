"""Panel coordinates and conservative mechanical checks. Lengths in mm."""

from dataclasses import dataclass, replace
from decimal import Decimal
from math import hypot, pi, sqrt
from uuid import UUID

from .braces import PLANES, Assembly, patch
from .cabinet import Cabinet
from .enclosure import Mount
from .partitions import VIEWS, Layout


@dataclass(frozen=True, slots=True)
class Surface:
    width: float
    height: float
    depth: float
    left: float
    right: float
    top: float
    bottom: float
    near: float
    far: float


def surface(box: Cabinet, face: str) -> Surface:
    """Face viewed from outside, top viewed from front, bottom tilted up."""
    w, h, d = (1000 * (n or 0) for n in (box.width, box.height, box.depth))
    left, r, t, b, f, k = (
        1000 * (box.panel(n) or 0)
        for n in ("left", "right", "top", "bottom", "front", "rear")
    )
    recess = 1000 * box.recess
    if face == "front":
        return Surface(w, h, d, left, r, t, b + recess, f, k)
    if face == "rear":
        return Surface(w, h, d, r, left, t, b + recess, k, f)
    if face == "left":
        return Surface(d, h, w, k, f, t, b + recess, left, r)
    if face == "right":
        return Surface(d, h, w, f, k, t, b + recess, r, left)
    if face == "top":
        return Surface(w, d, h, left, r, k, f, t, b + recess)
    if face == "bottom":
        return Surface(w, d, h - recess, left, r, f, k, b, t)
    raise ValueError("Unknown panel")


def xyz(box: Cabinet, m: Mount, inward: float = 0) -> tuple[float, float, float]:
    """World origin at top left front. Positive Z points towards the rear."""
    w, h, d = (1000 * (n or 0) for n in (box.width, box.height, box.depth))
    x, y, u = m.x, m.y, inward
    return {
        "front": (x, y, u),
        "rear": (w - x, y, d - u),
        "left": (u, y, d - x),
        "right": (w - u, y, x),
        "top": (x, u, d - y),
        "bottom": (x, h - box.recess * 1000 - u, y),
    }[m.face]


@dataclass(frozen=True, slots=True)
class Part:
    mount: Mount
    name: str
    chamber: UUID | None
    driver: UUID | None
    width: float | None
    height: float | None
    cut: float | None
    cut_height: float | None
    depth: float | None
    round: bool = True
    radiator: bool = False
    area: float | None = None
    wall: float | None = None
    rectangular_cut: bool = False
    flange: float | None = None

    @property
    def id(self) -> UUID:
        return self.mount.id

    @property
    def diaphragm(self) -> float | None:
        return sqrt(4 * self.area / pi) * 1000 if self.area else None

    def bounds(self, box: Cabinet) -> tuple[tuple[float, float], ...] | None:
        """Envelope inside the cutout. A basket need not fill this space."""
        if not self.depth or not self.cut or not self.cut_height:
            return None
        a = xyz(box, self.mount)
        b = xyz(box, self.mount, self.depth)
        r = self.cut / 2
        s = self.cut_height / 2
        padding = (
            (r, s, 0.0)
            if self.mount.face in ("front", "rear")
            else (0.0, s, r)
            if self.mount.face in ("left", "right")
            else (r, 0.0, s)
        )
        return tuple(
            (min(u, v) - p, max(u, v) + p)
            for u, v, p in zip(a, b, padding, strict=True)
        )


def overlap(a: Part, b: Part, *, holes: bool = False) -> bool:
    """Strict overlap, allowing tangency. Circle/rectangle uses closest point."""
    if a.mount.face != b.mount.face:
        return False
    a_round = not a.rectangular_cut if holes and a.driver else a.round
    b_round = not b.rectangular_cut if holes and b.driver else b.round
    if not a_round and b_round:
        return overlap(b, a, holes=holes)
    w, h = (a.cut, a.cut_height) if holes else (a.width, a.height)
    v, k = (b.cut, b.cut_height) if holes else (b.width, b.height)
    if not w or not h or not v or not k:
        return False
    x, y = abs(a.mount.x - b.mount.x), abs(a.mount.y - b.mount.y)
    if b_round:
        return hypot(x, y) < (w + v) / 2
    if a_round:
        return hypot(max(0, x - v / 2), max(0, y - k / 2)) < w / 2
    return x < (w + v) / 2 and y < (h + k) / 2


@dataclass(frozen=True)
class Check:
    collisions: tuple[str, ...]
    uncertain: tuple[str, ...]

    @property
    def text(self) -> str:
        return "\n".join((*self.collisions, *("Check · " + s for s in self.uncertain)))


def brace_check(box: Cabinet, part: Part, assembly: Assembly, base: Check) -> Check:
    if not assembly.stock:
        return base
    bounds = part.bounds(box)
    if not bounds:
        return Check(base.collisions, (*base.uncertain, "Brace clearance unknown"))
    block = tuple(
        (Decimal(str(round(a, 9))), Decimal(str(round(b, 9)))) for a, b in bounds
    )
    axis = (
        abs(VIEWS[part.mount.face][2]) - 1
        if not part.rectangular_cut
        and (part.round or part.driver)
        and part.cut == part.cut_height
        else None
    )
    issues = list(base.collisions)
    mouth = None
    if not part.driver and part.wall is not None:
        normal = VIEWS[part.mount.face][2]
        n = abs(normal) - 1
        end = block[n][int(normal > 0)]
        mouth = patch(block, n, (end, end))
        wall = Decimal(str(part.wall))
        for dim in PLANES[n]:
            lo, hi = mouth[dim]
            mouth = patch(mouth, dim, (lo + wall, hi - wall))
    for s in assembly.stock.values():
        if s.collides(block, axis):
            issues.append("Intersects " + s.brace.title)
        elif mouth and s.collides(mouth, axis, mouth_axis=n):
            issues.append("Port exit obstructed by " + s.brace.title)
    return Check(tuple(issues), base.uncertain)


type Envelope = tuple[tuple[float, float], ...]


def _port_overlap(a: Part, b: Part, first: Envelope, second: Envelope) -> bool:
    """Test circular and rectangular cross sections in world coordinates."""
    i, j = (abs(VIEWS[p.mount.face][2]) - 1 for p in (a, b))
    if i == j:
        # Parallel rounded rectangles intersect when the distance between
        # their core rectangles is less than the sum of the radii.
        depth = min(first[i][1], second[i][1]) - max(first[i][0], second[i][0])
        if depth < -1e-8:
            return False
        radius = sum((p.cut or 0) / 2 for p in (a, b) if p.round)
        gaps = [
            max(first[k][0] - second[k][1], second[k][0] - first[k][1])
            for k in PLANES[i]
        ]

        def intersects(bore: Part | None = None) -> bool:
            inset = (bore.wall or 0) if bore else 0
            limit = radius - inset if bore and bore.round else radius
            if not limit:
                return max(gaps) + inset < -1e-8
            return hypot(*(max(0, g + inset + limit) for g in gaps)) < limit - 1e-8

        # Contact between end rims alone leaves both openings clear.
        if depth <= 1e-8:
            return intersects(a) or intersects(b)
        return intersects()

    # Perpendicular axes. Clip each transverse disk to the other's axial
    # interval, then intersect the remaining spans on their common axis.
    if any(
        min(first[n][1], second[n][1]) <= max(first[n][0], second[n][0]) + 1e-8
        for n in (i, j)
    ):
        return False
    k = 3 - i - j

    def span(
        p: Part, bounds: Envelope, clip: tuple[float, float], along: int
    ) -> tuple[float, float]:
        lo, hi = bounds[k]
        if not p.round:
            return lo, hi
        mid = sum(bounds[along]) / 2
        gap = max(0.0, clip[0] - mid, mid - clip[1])
        half = sqrt(max(0.0, ((hi - lo) / 2) ** 2 - gap**2))
        return (lo + hi) / 2 - half, (lo + hi) / 2 + half

    lo, hi = span(a, first, second[j], j)
    start, end = span(b, second, first[i], i)
    return min(end, hi) > max(start, lo) + 1e-8


def check_part(box: Cabinet, a: Part, others: list[Part]) -> Check:
    face = a.mount.face
    s = surface(box, face)
    x, y = a.mount.x, a.mount.y
    problems = []
    notes = []
    if not all((a.width, a.height, a.depth, a.cut, a.cut_height)):
        notes.append("Incomplete mechanical data")
    if min(x, y, s.width - x, s.height - y) < 0 or (
        a.width
        and a.height
        and (min(x, s.width - x) < a.width / 2 or min(y, s.height - y) < a.height / 2)
    ):
        problems.append("Outside panel")
    if (
        a.cut
        and a.cut_height
        and (
            min(x - s.left, s.width - x - s.right) < a.cut / 2
            or min(y - s.top, s.height - y - s.bottom) < a.cut_height / 2
        )
    ):
        problems.append("Cutout intersects adjacent panel")
    if a.depth and a.depth > s.depth - s.far + 1e-8:
        problems.append("Insufficient mounting depth")
    if a.driver is None:
        if a.depth and a.depth < s.near:
            problems.append("Port does not clear panel")
        if a.depth and abs(a.depth - s.depth + s.far) < 1e-8:
            problems.append("Blocked port exit")
    bounds = a.bounds(box)
    if len(others) > 512:
        notes.append("Pair checks limited to 512 parts")
        return Check(tuple(problems), tuple(notes))
    for b in others:
        if len(problems) + len(notes) > 12:
            notes.append("Further conflicts omitted")
            break
        if a.id == b.id:
            continue
        if overlap(a, b):
            problems.append("Frame overlap · " + b.name)
        if overlap(a, b, holes=True):
            problems.append("Cutout overlap · " + b.name)
        if face == b.mount.face or not bounds:
            continue
        other = b.bounds(box)
        if not other:
            continue
        if not a.driver and not b.driver:
            if _port_overlap(a, b, bounds, other):
                problems.append("Port paths intersect · " + b.name)
        elif all(
            min(hi, v) > max(lo, u) + 1e-8
            for (lo, hi), (u, v) in zip(bounds, other, strict=True)
        ):
            notes.append("Depth envelopes intersect · " + b.name)
    return Check(tuple(problems), tuple(notes))


def propose(box: Cabinet, part: Part, placed: list[Part]) -> Part:
    """Keep installed parts fixed. Try centred stacks before alternative panels."""
    faces = (
        ("rear", "front", "left", "right")
        if part.driver is None or part.radiator
        else ("front", "left", "right", "rear")
    )
    fallback = None
    for face in faces:
        s = surface(box, face)
        cx = round(s.width / 2)
        cy = round(s.height / 2)
        # Search spacing for unknown frames is only a UI offset.
        half = (part.height or part.cut_height or 40) / 2
        rows = [cy, round(s.height * 0.25), round(s.height * 0.75)]
        for p in placed[:24]:
            if p.mount.face == face:
                span = half + (p.height or p.cut_height or 40) / 2 + 6
                rows.extend((round(p.mount.y - span), round(p.mount.y + span)))
        rows.extend((round(s.top + half + 4), round(s.height - s.bottom - half - 4)))
        for x in dict.fromkeys((cx, round(s.width * 0.25), round(s.width * 0.75))):
            for y in dict.fromkeys(rows):
                candidate = replace(part, mount=Mount(part.id, face, x, y))
                if not fallback:
                    fallback = candidate
                if any(
                    p.mount.face == face
                    and abs(p.mount.x - x) < 2
                    and abs(p.mount.y - y) < 2
                    for p in placed
                ):
                    continue
                result = check_part(box, candidate, placed)
                if not result.collisions and not any(
                    "envelope" in n for n in result.uncertain
                ):
                    return candidate
    return fallback or part


def check_internal(
    box: Cabinet,
    part: Part,
    layout: Layout,
    inward: float,
    problems: list[str],
    notes: list[str],
) -> None:
    from .partitions import project, subtract

    face = part.mount.face
    x, y = part.mount.x, part.mount.y
    r, s = (part.cut or 0) / 2, (part.cut_height or 0) / 2
    for uid, outer in layout.envelopes.items():
        for slab in subtract(outer.bounds, layout.cells[uid].bounds):
            (a, b), (c, d), (lo, hi) = [
                tuple(map(float, pair)) for pair in project(box, slab, face)
            ]
            dx, dy = max(a - x, x - b, 0.0), max(c - y, y - d, 0.0)
            if not r or not s:
                if dx + dy == 0 and part.depth and inward < hi and part.depth > lo:
                    if lo > inward + 1e-8:
                        problems.append("Insufficient depth at internal chamber")
                    else:
                        notes.append("Mounting depth inside internal chamber")
                continue
            if (
                dx >= r - 1e-8 or dy >= s - 1e-8
                if part.rectangular_cut or not part.driver and not part.round
                else hypot(dx, dy) >= r - 1e-8
            ):
                continue
            if lo <= inward + 1e-8 < hi:
                problems.append("Opening intersects internal chamber panel")
            elif part.depth and part.depth > lo + 1e-8 and inward < hi:
                if not part.driver:
                    problems.append("Port intersects internal chamber")
                elif dx + dy == 0:
                    problems.append("Insufficient depth at internal chamber")
                else:
                    notes.append("Basket and magnet clearance at internal chamber")
            elif not part.driver and part.depth and abs(part.depth - lo) < 1e-8:
                wall = part.wall or 0
                if (
                    hypot(dx, dy) < r - wall - 1e-8
                    if part.round
                    else dx < r - wall - 1e-8 and dy < s - wall - 1e-8
                ):
                    problems.append("Blocked port exit at internal chamber")


def check_room(box: Cabinet, part: Part, layout: Layout, base: Check) -> Check:
    """Test mounting holes at the inside face and conservative body envelopes."""
    if not layout.cells:
        return base
    problems = list(base.collisions)
    notes = list(base.uncertain)
    face = part.mount.face
    inward = surface(box, face).near
    x, y, _ = xyz(box, part.mount, inward)
    home = next(
        (
            k
            for k, c in layout.cells.items()
            if c.left <= x <= c.right and c.top <= y <= c.bottom
        ),
        None,
    )
    if layout.envelopes:
        home = layout.locate(xyz(box, part.mount, inward + 1e-6))
        check_internal(box, part, layout, inward, problems, notes)
    cell = layout.cells.get(part.chamber) if part.chamber else None
    if part.chamber and not cell:
        notes.append("Chamber has no constructed space")
    elif part.chamber and home and part.chamber != home:
        problems.append("Opening outside assigned chamber")
    if not home:
        problems.append("Mounting centre outside clear chamber")
    u, v = (part.cut or 0) / 2, (part.cut_height or 0) / 2
    if face in ("left", "right"):
        u = 0
    if face in ("top", "bottom"):
        v = 0
    bounds = part.bounds(box)
    for board in layout.boards.values():
        left, r, t, b = map(float, (board.left, board.right, board.top, board.bottom))
        if x + u > left and x - u < r and y + v > t and y - v < b:
            if (
                face not in ("front", "rear")
                or part.rectangular_cut
                or (not part.driver and not part.round)
                or hypot(max(left - x, x - r, 0), max(t - y, y - b, 0)) < u
            ):
                problems.append("Opening intersects partition")
                break
        if bounds:
            (x0, x1), (y0, y1), _ = bounds
            if min(x1, r) > max(x0, left) and min(y1, b) > max(y0, t):
                if not part.driver and face in ("front", "rear"):
                    # The exact cross-section check above already rejected
                    # intersections. A disk's bounding square can clip a corner.
                    continue
                if not part.driver:
                    problems.append("Straight port intersects partition")
                else:
                    notes.append("Check basket and magnet clearance at partition")
            elif not part.driver and part.depth:
                # A side opening can terminate exactly on a through partition.
                px, py, _ = xyz(box, part.mount, part.depth)
                wall = part.wall or 0
                if (
                    face in ("left", "right")
                    and min(abs(px - left), abs(px - r)) < 1e-8
                    and min(y1 - wall, b) > max(y0 + wall, t)
                ) or (
                    face in ("top", "bottom")
                    and min(abs(py - t), abs(py - b)) < 1e-8
                    and min(x1 - wall, r) > max(x0 + wall, left)
                ):
                    problems.append("Blocked port exit at partition")
        elif part.depth:
            end_x, end_y, _ = xyz(box, part.mount, part.depth)
            if (
                min(x, end_x) < r
                and max(x, end_x) > left
                and min(y, end_y) < b
                and max(y, end_y) > t
            ):
                notes.append("Check mounting depth at partition")
    return Check(tuple(dict.fromkeys(problems)), tuple(dict.fromkeys(notes)))
