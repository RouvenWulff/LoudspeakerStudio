"""Bounded geometric presets. No acoustic ranking or collision simulation."""

from dataclasses import dataclass, replace
from decimal import Decimal
from itertools import product
from math import ceil, floor, prod

from .cabinet import AXES, Cabinet, Dimensions
from .enclosure import Chamber, Enclosures, Principle, Role, VolumeMode
from .ports import Shape
from .project import Project
from .tuning import radiator_result
from .volume import Balance, balance, required_gross, resolve_port, switch_volume

# Relative volume error after rounding all three outside lengths to mm.
TOLERANCE = Decimal("0.005")
PRESETS = {
    "Compact": Dimensions(1.2, 0.85, 1.04),
    "Floorstanding": Dimensions(2.7, 0.59, 0.63),
    "Low Profile": Dimensions(0.60, 1.65, 1.01),
}
GAP = 0.008  # illustrative perimeter and spacing from the approved study, metres


@dataclass(frozen=True, slots=True)
class Proposal:
    name: str
    error: str = ""
    notes: tuple[str, ...] = ()
    resolved: Dimensions | None = None
    cabinet: Cabinet | None = None
    result: Balance | None = None
    frequency: float | None = None


def _span(sizes: list[float], across: bool) -> tuple[float, float]:
    if not sizes:
        return 0.0, 0.0
    short = max(sizes) + 2 * GAP
    long = sum(sizes) + GAP * (len(sizes) + 1)
    return (long, short) if across else (short, long)


def _minimum(
    c: Chamber, project: Project, across: bool
) -> tuple[Dimensions, list[str]]:
    """One row or stack per face. Rear radiators are checked separately."""
    notes = []
    front: list[float] = []
    rear: list[float] = []
    depth = 0.0
    incomplete = False
    independent = tuple(
        i
        for v in project.enclosures.variants
        if not v.shell and v.independent and any(ch.id == c.id for ch in v.chambers)
        for i in v.independent
    )
    for instance in (*c.active_instances, *independent):
        driver = project.get_driver(instance.driver_id)
        spec = driver.definition.specifications
        if driver.frame.rectangular:
            side = max(driver.frame.frame_width or 0, driver.frame.frame_height or 0)
            (rear if instance.role == Role.RADIATOR else front).append(side / 1000)
            incomplete |= not (driver.frame.frame_width and driver.frame.frame_height)
        if not (spec.diameter_m or driver.frame.rectangular) or not spec.depth_m:
            incomplete = True
        if spec.diameter_m:
            (rear if instance.role == Role.RADIATOR else front).append(spec.diameter_m)
        if spec.depth_m:
            panel = c.cabinet.panel("front" if instance.role == Role.DRIVER else "rear")
            depth = max(depth, spec.depth_m - (panel or 0))
    if incomplete:
        notes.append("Check missing diameter or depth.")
    if not c.drivers:
        notes.append("No active driver assigned.")
    if (
        c.principle == Principle.PASSIVE
        and not rear
        and not any(i.role == Role.RADIATOR for i in c.active_instances)
    ):
        notes.append("No radiator assigned.")
    w, h = _span(front, across)
    rw, rh = _span(rear, across)
    if c.principle == Principle.REFLEX:
        p = c.port
        port = resolve_port(c, project)
        width, height = (
            (p.diameter_m, p.diameter_m)
            if p.shape == Shape.ROUND
            else (p.width_m, p.height_m)
        )
        if not width or not height or port.inside_m is None or p.wall_m is None:
            raise ValueError(port.error or "Complete port geometry.")
        # Front ports in a row below the drivers. One opening width behind.
        w = max(w, (width + 2 * p.wall_m + GAP) * p.count + GAP)
        h += height + 2 * p.wall_m + GAP + (0 if h else GAP)
        depth = max(depth, float(port.inside_m) + width)
    return Dimensions(max(h, rh), max(w, rw), depth), notes


def _resolve(
    gross: float, ratios: Dimensions, minimum: Dimensions, offsets: Dimensions
) -> Dimensions:
    """Scale free axes proportionally. Fix each binding constraint once."""
    if prod(minimum) > gross:
        raise ValueError("Insufficient volume for baffle and depth clearances.")
    free = list(range(3))
    clear = list(minimum)
    remaining = gross
    while free:
        scale = (remaining / prod(ratios[i] for i in free)) ** (1 / len(free))
        limiting = max(free, key=lambda i: minimum[i] / ratios[i])
        if scale * ratios[limiting] >= minimum[limiting]:
            for i in free:
                clear[i] = ratios[i] * scale
            break
        remaining /= minimum[limiting]
        free.remove(limiting)
    return Dimensions(*(clear[i] + offsets[i] for i in range(3)))


def frequency(c: Chamber, project: Project) -> float | None:
    if c.principle == Principle.REFLEX:
        return resolve_port(c, project).fb_hz
    if c.principle == Principle.PASSIVE:
        return radiator_result(c, project).fb_hz
    return None


def _proposal(
    name: str,
    c: Chamber,
    project: Project,
    target: Decimal,
    gross: float,
    offsets: Dimensions,
) -> Proposal:
    minimum, notes = _minimum(c, project, name == "Low Profile")
    resolved = _resolve(gross, PRESETS[name], minimum, offsets)
    # Examine only the adjacent millimetres. Rank by the ordinary cabinet
    # volume, then verify the coupled forward solution below.
    limits = [
        max(ceil((minimum[i] + offsets[i]) * 1000 - 1e-9), floor(offsets[i] * 1000) + 1)
        for i in range(3)
    ]
    choices = [
        sorted({max(limits[i], op(resolved[i] * 1000)) for op in (floor, ceil)})
        for i in range(3)
    ]
    candidates = [
        replace(c.cabinet, height=h / 1000, width=w / 1000, depth=d / 1000)
        for h, w, d in product(*choices)
    ]
    cabinet = min(
        candidates, key=lambda box: abs(float(box.geometry().gross or 0) - gross)
    )
    assert c.volume
    fitted = replace(
        c, cabinet=cabinet, volume=replace(c.volume, mode=VolumeMode.DIMENSIONS)
    )
    result = balance(fitted, project)
    port = result.port
    error = result.geometry.error or " ".join(result.warnings)
    if port:
        width = c.port.diameter_m if c.port.shape == Shape.ROUND else c.port.width_m
        if port.error:
            error = port.error
        elif not port.fits or (
            result.geometry.clear
            and port.inside_m is not None
            and float(port.inside_m) + (width or 0)
            > result.geometry.clear.depth + 1e-12
        ):
            error = "Check port footprint or rear clearance."
    if not error and (not result.net or abs(result.net - target) > TOLERANCE * target):
        error = "Whole millimetres miss the target by more than 0.5%."
    if result.omission_note:
        notes.append("Unknown displacements count as zero.")
    return Proposal(
        name,
        error,
        tuple(notes),
        resolved,
        cabinet,
        result,
        frequency(fitted, project) if not error else None,
    )


def proposals(c: Chamber, project: Project) -> tuple[Proposal, ...]:
    """Preview all three cases without changing the project's active chamber."""
    if c.volume_mode != VolumeMode.NET or not c.volume or not c.volume.manual_m3:
        return ()
    target = c.volume.manual_m3
    try:
        allowances = []
        for axis in AXES:
            extra = c.cabinet.allowance(axis)
            if extra is None:
                raise ValueError("Enter panel thickness.")
            allowances.append(float(extra))
        offsets = Dimensions(*allowances)
        gross = float(required_gross(c, project, target))
        if gross <= 0 or gross > 1e18:
            raise ValueError("Volume outside the supported cabinet range.")
    except ValueError as exc:
        return tuple(Proposal(name, str(exc)) for name in PRESETS)
    results = []
    for name in PRESETS:
        try:
            results.append(_proposal(name, c, project, target, gross, offsets))
        except ValueError as exc:
            results.append(Proposal(name, str(exc)))
    return tuple(results)


def adopt(project: Project, proposal: Proposal) -> Enclosures:
    """Revalidate the selected preview before applying its outside dimensions."""
    c = project.enclosures.chamber
    if (
        not c
        or proposal.error
        or not proposal.cabinet
        or proposal not in proposals(c, project)
    ):
        raise ValueError("Select a current, feasible proposal.")
    fitted = switch_volume(project, VolumeMode.DIMENSIONS).set_cabinet(proposal.cabinet)
    # A proposal adopts the exact whole-millimetre geometry that was previewed.
    return fitted.unlink() if c.linked else fitted
