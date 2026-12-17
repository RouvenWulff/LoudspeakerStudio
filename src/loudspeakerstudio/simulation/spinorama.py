"""Full-space Spinorama curves for measured system responses. See docs/spinorama.md."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import asin, radians, sin, tau
from types import MappingProxyType

import numpy as np

from loudspeakerstudio.models import MeasurementPlane

from .spatial import (
    Direction,
    DirectionalResponse,
    PhysicalKey,
    Real,
    SpatialAverage,
    SpatialReference,
    _check_sources,
    _mean,
    energetic_average,
)

_H = MeasurementPlane.HORIZONTAL
_V = MeasurementPlane.VERTICAL
_AXIS = Direction(_H, 0)


def _horizontal(*angles: int) -> tuple[Direction, ...]:
    return tuple(Direction(_H, a) for a in angles)


def _vertical(*angles: int) -> tuple[Direction, ...]:
    return tuple(Direction(_V, a) for a in angles)


_WINDOW = _horizontal(*range(-30, 31, 10)) + _vertical(-10, 10)
_GROUPS = {
    "floor": _vertical(-20, -30, -40),
    "ceiling": _vertical(40, 50, 60),
    "front": _horizontal(*range(-30, 31, 10)),
    "side": _horizontal(*range(-80, -39, 10), *range(40, 81, 10)),
    "rear": _horizontal(-90, 90, 180),
}

# Shared definitions also describe the support of an unavailable curve.
ON_AXIS_WEIGHTS = ((_AXIS, 1.0),)
WINDOW_WEIGHTS = tuple((d, 1.0) for d in _WINDOW)
GROUP_WEIGHTS = MappingProxyType(
    {name: tuple((d, 1.0) for d in group) for name, group in _GROUPS.items()}
)
# The disjoint groups have equal totals, equivalent to the nested power mean.
REFLECTION_WEIGHTS = tuple(
    (d, 1 / len(group)) for group in _GROUPS.values() for d in group
)


def _quadrant(boundary: int) -> float:
    """Fraction of a sphere in one quarter of a square pyramid."""
    nearest = min(boundary, 180 - boundary)
    fraction = asin(sin(radians(nearest)) ** 2) / (2 * tau)
    return fraction if boundary <= 90 else 0.25 - fraction


def _weight(angle: int) -> float:
    """Reconstruct Appendix C Table 7 at its published precision."""
    distance = min(abs(angle), 180 - abs(angle))
    cell = _quadrant(distance + 5) - _quadrant(max(0, distance - 5))
    # The 10 degree entry differs from nearest rounding by one last unit.
    return round(cell + (1e-9 if distance == 10 else 0), 9)


SOUND_POWER_WEIGHTS = tuple(
    (Direction(plane, angle), _weight(angle))
    for plane in (_H, _V)
    for angle in range(-170, 181, 10)
    if plane == _H or angle not in (0, 180)
)


@dataclass(frozen=True, slots=True, eq=False)
class Curve:
    """One result or its failure, retaining directional or derived evidence."""

    name: str
    average: SpatialAverage | None = None
    inputs: tuple[Curve, ...] = ()
    reason: str | None = None
    _derived: bytes | None = None

    @property
    def level_db(self) -> Real | None:
        """Indices are differences in dB. NaN marks a zero-over-zero bin."""
        if self.average is not None:
            return self.average.level_db
        return (
            None if self._derived is None else np.frombuffer(self._derived, np.float64)
        )

    @property
    def frequency_hz(self) -> Real | None:
        if self.reason:
            return None
        return (self.average or self.inputs[0]).frequency_hz

    @property
    def reference(self) -> SpatialReference | None:
        """Input pressure reference, including for dimensionless ratios."""
        if self.reason:
            return None
        return (self.average or self.inputs[0]).reference


@dataclass(frozen=True, slots=True)
class Spinorama:
    """Independent results and inspectable first-reflection groups."""

    on_axis: Curve
    listening_window: Curve
    early_reflections: Curve
    sound_power: Curve
    spdi: Curve
    erdi: Curve
    pir: Curve
    groups: Mapping[str, Curve]
    duplicate_keys: frozenset[PhysicalKey]
    observations: tuple[DirectionalResponse, ...] = ()


def _difference(window: SpatialAverage, other: SpatialAverage) -> Real:
    # Separate peak differences from energy corrections. Otherwise a common
    # very large finite dB offset can erase the entire directivity index.
    def components(mean: SpatialAverage) -> tuple[Real, Real]:
        levels = np.stack([r.level_db for r, _ in mean.contributions])
        peak = levels.max(axis=0)
        if mean._correction is not None:
            return peak, np.frombuffer(mean._correction, np.float64)
        active = np.isfinite(peak)
        with np.errstate(over="ignore"):
            levels[:, active] -= peak[active]
        correction = _mean(levels, np.array([w for _, w in mean.contributions]))
        correction[~active] = 0
        return peak, correction

    a, da = components(window)
    b, db = components(other)
    with np.errstate(invalid="ignore", over="ignore"):
        result = (a - b) + (da - db)
    if np.any(np.isfinite(a) & np.isfinite(b) & ~np.isfinite(result)):
        raise ValueError("Directivity index outside float64 range")
    return result


def _derive(name: str, *inputs: Curve) -> Curve:
    averages: list[SpatialAverage] = []
    for curve in inputs:
        if curve.average is None:
            return Curve(name, inputs=inputs, reason=f"{curve.name}: {curve.reason}")
        averages.append(curve.average)
    try:
        first = averages[0]
        for mean in averages[1:]:
            if mean.reference != first.reference:
                raise ValueError("Incompatible spatial references")
            if not np.array_equal(mean.frequency_hz, first.frequency_hz):
                raise ValueError("A common frequency grid is required")
        _check_sources([item for mean in averages for item in mean.contributions])
        if name == "PIR":
            values = _mean(
                np.stack([m.level_db for m in averages]), np.array([12, 44, 44])
            )
        else:
            values = _difference(*averages)
    except ValueError as error:
        return Curve(name, inputs=inputs, reason=str(error))
    return Curve(name, inputs=inputs, _derived=values.tobytes())


def spinorama(observations: Sequence[DirectionalResponse]) -> Spinorama:
    """Evaluate the supported curves independently without filling any gaps."""
    by_key = {}
    duplicates = set()
    for response in observations:
        if not isinstance(response, DirectionalResponse):
            raise TypeError("Expected directional system responses")
        key = response.direction.key
        if key in by_key:
            duplicates.add(key)
        by_key[key] = response

    def evaluate(name: str, required: Sequence[tuple[Direction, float]]) -> Curve:
        data = []
        for d, _ in required:
            if d.key in duplicates:
                return Curve(name, reason=f"Multiple observations for {d.key}")
            if d.key not in by_key:
                return Curve(name, reason=f"Missing direction {d.key}")
            data.append(by_key[d.key])
        try:
            return Curve(name, average=energetic_average(required, data))
        except ValueError as error:
            return Curve(name, reason=str(error))

    axis = evaluate("On Axis", ON_AXIS_WEIGHTS)
    window = evaluate("Listening Window", WINDOW_WEIGHTS)
    power = evaluate("Sound Power", SOUND_POWER_WEIGHTS)
    groups = {name: evaluate(name, weights) for name, weights in GROUP_WEIGHTS.items()}
    early = evaluate("Early Reflections", REFLECTION_WEIGHTS)
    return Spinorama(
        axis,
        window,
        early,
        power,
        _derive("SPDI", window, power),
        _derive("ERDI", window, early),
        _derive("PIR", window, early, power),
        MappingProxyType(groups),
        frozenset(duplicates),
        tuple(observations),
    )
