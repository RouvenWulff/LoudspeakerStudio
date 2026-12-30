"""Exact direction identity and explicit recording evidence, without conversions."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from decimal import Decimal
from math import isfinite, remainder

import numpy as np

from .measurements import AcousticMeasurement, MeasurementPlane
from .specifications import Setup, Specifications


def canonical(angle: float) -> float:
    """Fold only exact full turns and identify the two rear endpoints."""
    if -180 < angle <= 180:
        return angle if angle else 0.0
    if float(angle).is_integer():
        value = remainder(angle, 360.0)
        return abs(value) if value == 0 or abs(value) == 180 else value
    # Subtracting a turn in binary64 changes e.g. 349.9 to a neighbor
    # of -10.1. Fold the shortest round-trip decimal spelling exactly.
    numerator, denominator = Decimal(str(angle)).as_integer_ratio()
    residue = numerator % (360 * denominator)
    if residue > 180 * denominator:
        residue -= 360 * denominator
    return residue / denominator


def physical(plane: MeasurementPlane, angle: float) -> tuple[str, float]:
    value = canonical(angle)
    return ("axis" if value in (0, 180) else plane.name, value)


def declaration(m: AcousticMeasurement, key: str) -> str:
    """Read only structured import decisions. Never reparse an archived file."""
    if not m.metadata or not m.metadata.origin:
        return ""
    values = {v for k, v in m.metadata.origin.interpretation if k == key}
    if len(values) > 1:
        return "conflicting"
    return next(iter(values), "")


def equivalent(a: AcousticMeasurement, b: AcousticMeasurement) -> bool:
    """Compare samples and references, ignoring file names, plane and raw angle."""
    if a is b:
        return True
    left, right = a.phase_deg, b.phase_deg
    return (
        (a.metadata.distance_m if a.metadata else None)
        == (b.metadata.distance_m if b.metadata else None)
        and (a.metadata.reference if a.metadata else None)
        == (b.metadata.reference if b.metadata else None)
        and all(
            declaration(a, k) == declaration(b, k)
            for k in ("phase_mode", "phase_type", "level_timing_m")
        )
        and np.array_equal(a.frequency_hz, b.frequency_hz)
        and np.array_equal(a.spl_db, b.spl_db)
        and (
            left is right
            or (a.plane is not b.plane and (left is None or right is None))
            or (left is not None and right is not None and np.array_equal(left, right))
        )
    )


@dataclass(frozen=True, slots=True)
class Conditions:
    """Effective comparison conditions, independent of the driver origin on a baffle."""

    distance: float | None
    reference: str
    setup: Setup
    axis: str
    width: float | None
    height: float | None
    conflict: bool


def conditions(spec: Specifications, m: AcousticMeasurement) -> Conditions:
    details = (
        spec.horizontal if m.plane is MeasurementPlane.HORIZONTAL else spec.vertical
    )
    meta = m.metadata
    distance = float(meta.distance_m) if meta and meta.distance_m is not None else None
    conflict = (
        distance is not None
        and details.distance_m is not None
        and distance != details.distance_m
    )
    # A declared *joint* level and time reference supersedes capture distance.
    # An SPL-only normalization is insufficient for coherent pressure sums.
    effective = declaration(m, "level_timing_m")
    if effective:
        try:
            distance = float(effective)
        except ValueError:
            conflict = True
        else:
            conflict |= not isfinite(distance) or distance <= 0
    return Conditions(
        distance if distance is not None else details.distance_m,
        (meta.reference or "").strip() if meta else "",
        details.setup,
        details.axis.strip(),
        details.width_m,
        details.height_m,
        conflict,
    )


def mismatch(records: Iterable[Conditions]) -> str:
    """Unknown evidence neither establishes nor contradicts a common setup."""
    items = tuple(records)
    if (
        any(c.conflict for c in items)
        or len({c.distance for c in items if c.distance is not None}) > 1
    ):
        return "incompatible_distance"
    if (
        len({c.reference for c in items if c.reference}) > 1
        or len({c.setup for c in items if c.setup is not Setup.UNKNOWN}) > 1
        or len({c.axis for c in items if c.axis}) > 1
        or len({c.width for c in items if c.width}) > 1
        or len({c.height for c in items if c.height}) > 1
    ):
        return "incompatible_recordings"
    return ""


type Key = tuple[str, float]


def indexed(
    series: Iterable[AcousticMeasurement],
    spec: Specifications | None = None,
    declarations: Mapping[AcousticMeasurement, object] | None = None,
) -> tuple[dict[Key, AcousticMeasurement], set[Key]]:
    """One deterministic observation per physical key. Disputed keys are excluded.

    A second plane at a shared axis may complete a magnitude-only trace.
    Compare each plane first so a missing phase cannot hide a local conflict.
    """
    by_key: dict[Key, AcousticMeasurement] = {}
    disputed: set[Key] = set()
    by_plane: dict[tuple[MeasurementPlane, float], AcousticMeasurement] = {}
    for m in series:
        if m.plane is None or m.angle_deg is None:
            continue
        key = physical(m.plane, m.angle_deg)
        local = by_plane.setdefault((m.plane, key[1]), m)
        if not equivalent(local, m):
            disputed.add(key)
        prev = by_key.setdefault(key, m)
        if prev is m:
            continue
        if (
            not equivalent(prev, m)
            or (spec is not None and conditions(spec, prev) != conditions(spec, m))
            or (
                declarations is not None
                and declarations.get(prev) != declarations.get(m)
            )
        ):
            disputed.add(key)
        assert prev.plane is not None and prev.angle_deg is not None
        if (m.phase_deg is None, m.plane.name, m.angle_deg) < (
            prev.phase_deg is None,
            prev.plane.name,
            prev.angle_deg,
        ):
            by_key[key] = m
    for key in disputed:
        del by_key[key]
    return by_key, disputed
