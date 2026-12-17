"""Supplementary system energy metrics. See docs/rear-energy.md."""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from enum import Enum
from math import fsum, log

import numpy as np

from .angular import AngularResult, Observation, Symmetry, interpolate
from .spatial import (
    Direction,
    DirectionalResponse,
    Real,
    SpatialAverage,
    _mean,
    energetic_average,
)
from .spinorama import SOUND_POWER_WEIGHTS, Curve, Spinorama, _difference, spinorama

_GRID = {d.key: w for d, w in SOUND_POWER_WEIGHTS}
_TOTAL = fsum(_GRID.values())
FRONT = tuple(d for d, _ in SOUND_POWER_WEIGHTS if abs(d.key[1]) <= 90)
FRONT_WEIGHT = fsum(_GRID[d.key] for d in FRONT) / _TOTAL
REAR_WEIGHT = 1 - FRONT_WEIGHT
_AVAILABLE = "Available-Angle Energy Average"
_POWER = "Estimated Sound Power"
_INDEX = "Estimated SPDI"


class RearEstimation(Enum):
    """Selecting E90 explicitly assumes a conventional front radiator."""

    DISABLED = "disabled"
    E90_V1 = "E90-v1"

    @property
    def assumption(self) -> str | None:
        if self is RearEstimation.E90_V1:
            return "Conventional predominantly front-radiating enclosure loudspeaker"
        return None


@dataclass(frozen=True, slots=True)
class EnergyAnalysis:
    """One system snapshot. Only the supplementary fields can contain estimates."""

    regular: Spinorama
    available_angle: Curve
    estimated_sound_power: Curve
    estimated_spdi: Curve
    estimation: RearEstimation
    observations: tuple[DirectionalResponse | AngularResult, ...]
    invalid: tuple[Direction, ...]
    off_grid: tuple[Direction, ...]
    missing_front: tuple[Direction, ...]
    symmetry: Symmetry | None = None
    max_gap_deg: float | None = None

    @property
    def supported(self) -> tuple[Direction, ...]:
        """Actual inputs to the validated weighted subset, in physical order."""
        mean = self.available_angle.average
        return () if mean is None else tuple(r.direction for r, _ in mean.contributions)

    @property
    def supported_weight(self) -> float:
        """Fraction of full Sound Power weight in the validated subset."""
        return fsum(_GRID[d.key] for d in self.supported) / _TOTAL

    @property
    def unsupported_weight(self) -> float:
        return 1 - self.supported_weight

    @property
    def required_front(self) -> tuple[Direction, ...]:
        return FRONT


def _correction(front_db: Real, side_db: Real) -> Real:
    """Calculate SP minus F in dB from means relative to a shared peak."""
    silent = np.isneginf(front_db)
    if np.any(silent & ~np.isneginf(side_db)):
        raise ValueError("Nonzero side energy with silent front")
    # Leave all-silent bins unchanged without ever forming zero / zero.
    delta = np.zeros_like(front_db)
    np.subtract(side_db, front_db, out=delta, where=~silent)
    ratio = delta * (log(10) / 10)
    # ln(R/F) = ln(S/F) + min(0, ln(S/F)). S is a subset of F, so
    # S/F is bounded above by the inverse of the four side weights.
    rear = ratio + np.minimum(0, ratio)
    with np.errstate(under="ignore"):
        return (10 / log(10)) * np.log1p(REAR_WEIGHT * np.expm1(rear))


def _e90_offset(front: SpatialAverage) -> Real:
    """Retain the side/front contrast even on huge common dB offsets."""
    levels = np.stack([r.level_db for r, _ in front.contributions])
    peak = levels.max(axis=0)
    # Opposite binary64 extremes can give -inf in relative levels. Such
    # terms have negligible energy relative to the retained peak.
    with np.errstate(over="ignore"):
        levels -= np.where(np.isfinite(peak), peak, 0)
    weights = np.array([w for _, w in front.contributions])
    sides = [abs(r.direction.key[1]) == 90 for r, _ in front.contributions]
    return _correction(_mean(levels, weights), _mean(levels[sides], np.ones(4)))


def _estimates(
    reason: str | None, available: Curve, window: Curve
) -> tuple[Curve, Curve]:
    front = available.average
    if reason is not None or front is None:
        power = Curve(_POWER, reason=reason or available.reason)
        return power, Curve(_INDEX, reason=power.reason)
    try:
        offset = _e90_offset(front)
        power = Curve(
            _POWER, inputs=(available,), _derived=(front.level_db + offset).tobytes()
        )
    except ValueError as exc:
        return Curve(_POWER, reason=str(exc)), Curve(_INDEX, reason=str(exc))
    if window.average is None:
        return power, Curve(_INDEX, reason=window.reason)
    # Every window input was validated together in the front mean. Keep
    # the small correction separate from the absolute level until the end.
    try:
        index = _difference(window.average, front) - offset
    except ValueError as exc:
        return power, Curve(_INDEX, reason=str(exc))
    return power, Curve(_INDEX, inputs=(window, power), _derived=index.tobytes())


def analyze_energy(
    observations: Sequence[DirectionalResponse | AngularResult],
    *,
    estimation: RearEstimation = RearEstimation.DISABLED,
    unavailable: Sequence[Direction] = (),
) -> EnergyAnalysis:
    """Analyze the entire known directional system dataset after coherent summation.

    Supply each physical direction once, including off-grid rear observations.
    Pass angular results intact and reserve known failed acquisitions in
    unavailable. Only unsupported queries and off-grid directions are excluded
    from the available-angle mean. Conflicts invalidate the subset as a whole.
    """
    if not isinstance(estimation, RearEstimation):
        raise TypeError("Expected an explicit rear estimation policy")
    failed = list(unavailable)
    if not all(isinstance(d, Direction) for d in failed):
        raise TypeError("Expected failed physical directions")
    responses = []
    for item in observations:
        if isinstance(item, AngularResult):
            if item.spectrum is None:
                if item.diagnostics not in (
                    ("outside_coverage",),
                    ("angular_gap_exceeds_limit",),
                ):
                    failed.append(item.requested)
                continue
            if item.requested.key != item.spectrum.direction.key:
                raise ValueError("Angular result disagrees with its direction")
            responses.append(item.spectrum)
        elif isinstance(item, DirectionalResponse):
            responses.append(item)
        else:
            raise TypeError("Expected directional system responses or angular results")

    blocked = {d.key for d in failed}
    valid = [r for r in responses if r.direction.key not in blocked]
    regular = spinorama(valid)
    keys = {r.direction.key for r in valid}
    missing = tuple(d for d in FRONT if d.key not in keys)
    off_grid = tuple(r.direction for r in responses if r.direction.key not in _GRID)
    weighted = [r for r in valid if r.direction.key in _GRID]
    if failed:
        available = Curve(_AVAILABLE, reason="Invalid directional observations")
    elif regular.duplicate_keys:
        available = Curve(_AVAILABLE, reason="Ambiguous physical directions")
    elif not weighted:
        available = Curve(_AVAILABLE, reason="No weighted directions")
    elif regular.sound_power.average is not None:
        available = Curve(_AVAILABLE, average=regular.sound_power.average)
    else:
        required = [(d, w) for d, w in SOUND_POWER_WEIGHTS if d.key in keys]
        try:
            available = Curve(_AVAILABLE, average=energetic_average(required, weighted))
        except ValueError as exc:
            available = Curve(_AVAILABLE, reason=str(exc))

    reason = available.reason
    if estimation is RearEstimation.DISABLED:
        reason = "Rear estimation disabled"
    elif regular.sound_power.average is not None:
        reason = "Complete Sound Power available"
    elif reason is None:
        if any(abs(s.direction.key[1]) > 90 for r in valid for s in (r, *r.supports)):
            reason = "Partial rear coverage"
        elif missing:
            reason = "Missing required front directions"
    power, index = _estimates(reason, available, regular.listening_window)
    return EnergyAnalysis(
        regular,
        available,
        power,
        index,
        estimation,
        tuple(observations),
        tuple(failed),
        off_grid,
        missing,
    )


def analyze_sweep(
    originals: Sequence[Observation],
    *,
    max_gap_deg: float,
    symmetry: Symmetry = Symmetry(),
    estimation: RearEstimation = RearEstimation.DISABLED,
    unavailable: Sequence[Direction] = (),
) -> EnergyAnalysis:
    """Query system magnitudes without losing off-grid or failed observations.

    The angular API rejects ambiguous original keys before interpolation.
    No shortest-arc phase assumption is needed for spatial energy.
    """
    targets = [d for d, _ in SOUND_POWER_WEIGHTS]
    original_directions = [o.spectrum.direction for o in originals]
    targets.extend(
        d for d in (*original_directions, *unavailable) if d.key not in _GRID
    )
    queries = interpolate(
        originals,
        targets,
        max_gap_deg=max_gap_deg,
        symmetry=symmetry,
        unavailable=unavailable,
    )
    return replace(
        analyze_energy(queries, estimation=estimation),
        symmetry=symmetry,
        max_gap_deg=float(max_gap_deg),
    )
