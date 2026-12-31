"""Optional reflection and local interpolation of frequency-aligned polar sweeps."""

from __future__ import annotations

from bisect import bisect_left
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from functools import lru_cache
from math import log
from typing import Literal

import numpy as np
from numpy.typing import NDArray

from loudspeakerstudio.models import MeasurementPlane
from loudspeakerstudio.models._numeric import Samples, as_float64, finite_scalar

from .acoustic import _amplitude, _complex_response
from .spatial import Direction, DirectionalResponse, PhysicalKey, Real, _check_sources
from .summation import ReferenceGroup

type PhaseMode = Literal["unknown", "wrapped", "unwrapped"]


@dataclass(frozen=True, slots=True, kw_only=True)
class Symmetry:
    """Explicit pressure symmetry assumptions scoped to one input dataset."""

    horizontal: bool = False
    vertical: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.horizontal, bool) or not isinstance(self.vertical, bool):
            raise TypeError("Explicit boolean symmetry options required")

    def enabled(self, plane: MeasurementPlane) -> bool:
        if not isinstance(plane, MeasurementPlane):
            raise TypeError("Expected a measurement plane")
        return (
            self.horizontal if plane == MeasurementPlane.HORIZONTAL else self.vertical
        )


@dataclass(frozen=True, slots=True, init=False, eq=False)
class Observation:
    """One original spectrum, optionally with angular phase evidence in degrees."""

    spectrum: DirectionalResponse
    timing: ReferenceGroup | None
    mode: PhaseMode
    _phase: bytes | None = field(repr=False)

    def __init__(
        self,
        spectrum: DirectionalResponse,
        phase_deg: Samples | None = None,
        *,
        timing: ReferenceGroup | None = None,
        mode: PhaseMode = "unknown",
    ) -> None:
        if not isinstance(spectrum, DirectionalResponse) or spectrum.supports:
            raise ValueError("Use original measured spectra only")
        if timing is not None and not isinstance(timing, ReferenceGroup):
            raise TypeError("Expected a timing reference")
        if mode not in ("unknown", "wrapped", "unwrapped"):
            raise ValueError("Unknown angular phase convention")
        phase = None
        if spectrum.source is not None:
            total = spectrum.source.total
            if phase_deg is not None or mode == "unwrapped" or total is None:
                raise ValueError("Engine sums supply their own principal phase")
            phase = total.phase_deg
        elif phase_deg is not None:
            phase = as_float64("phase_deg", phase_deg)
            if phase.shape != spectrum.frequency_hz.shape:
                raise ValueError("Expected one phase per frequency")
            phase = np.where(np.isneginf(spectrum.level_db), np.nan, phase)
        elif mode != "unknown":
            raise ValueError("Phase samples are required")
        object.__setattr__(self, "spectrum", spectrum)
        object.__setattr__(self, "timing", timing)
        object.__setattr__(self, "mode", mode)
        object.__setattr__(self, "_phase", None if phase is None else phase.tobytes())

    @property
    def phase_deg(self) -> Real | None:
        return None if self._phase is None else np.frombuffer(self._phase, np.float64)


@dataclass(frozen=True, slots=True, eq=False)
class AngularResult:
    """The original support, estimate and per-bin phase (NaN if undefined)."""

    requested: Direction
    observations: tuple[Observation, ...]
    interval_deg: tuple[float, float] | None
    spectrum: DirectionalResponse | None
    method: str
    diagnostics: tuple[str, ...]
    _phase: bytes | None = field(default=None, repr=False)

    @property
    def phase_deg(self) -> Real | None:
        return None if self._phase is None else np.frombuffer(self._phase, np.float64)

    @property
    def values(self) -> NDArray[np.complex128] | None:
        """Complex pressure for known bins only. Timing must also be compatible."""
        s = self.spectrum
        phase = self.phase_deg
        if s is None or phase is None:
            return None
        source = (s.reflected_from or s).source
        if source is not None and source.total is not None:
            return source.total.values
        amplitude = _amplitude(s.level_db, 20e-6 if s.reference.absolute else 1.0)
        return _complex_response(amplitude, phase)

    @property
    def symmetry_sources(self) -> tuple[Direction, ...]:
        """Actual original directions used under reflection, in support order."""
        s = self.spectrum
        if s is None:
            return ()
        if s.reflected_from is not None:
            return (s.reflected_from.direction,)
        return tuple(
            r.reflected_from.direction
            for r in s.supports
            if r.reflected_from is not None
        )

    @property
    def timing(self) -> ReferenceGroup | None:
        """Evidence for a complete complex spectrum, subject to cross-driver checks."""
        if self.spectrum is None or self.phase_deg is None:
            return None
        if np.any(np.isnan(self.phase_deg) & np.isfinite(self.spectrum.level_db)):
            return None
        return self.observations[0].timing


def _magnitude(left: Real, right: Real, before: float, after: float) -> Real:
    # Linear amplitude, evaluated in log space. Compute both weights from
    # their distances to retain even a tiny contribution beside a null.
    scale = 20 / log(10)
    peak = np.maximum(left, right)
    active = np.isfinite(peak) & (left != right)
    total = log(before + after)
    with np.errstate(over="ignore", under="ignore"):
        dense = bool(active.all())
        top = peak if dense else peak[active]
        a = ((left if dense else left[active]) - top) / scale + (log(after) - total)
        b = ((right if dense else right[active]) - top) / scale + (log(before) - total)
        top += scale * np.logaddexp(a, b, out=a)
        if not dense:
            peak[active] = top
    if not np.isfinite(top).all():
        raise ValueError("Angular magnitude outside numerical range")
    return peak


@lru_cache(maxsize=64)
def _log_weights(distances: tuple[tuple[float, float], ...]) -> tuple[Real, Real]:
    weights = []
    for before, after in distances:
        total = log(before + after)
        weights.append((log(after) - total, log(before) - total))
    a, b = np.asarray(weights).T
    a.flags.writeable = b.flags.writeable = False
    return a, b


def magnitude_rows(
    left: Real, right: Real, distances: Sequence[tuple[float, float]]
) -> Real:
    """Apply the same linear-amplitude interpolation to a shared bracket.

    Keep the scalar log weights and order of operations of _magnitude.
    Each pair shares its active frequency mask across all output rows.
    """
    if len(distances) == 1:
        return _magnitude(left, right, *distances[0])[None, :]
    scale = 20 / log(10)
    peak = np.maximum(left, right)
    active = np.isfinite(peak) & (left != right)
    dense = bool(active.all())
    if not active.any():
        return np.broadcast_to(peak, (len(distances), len(peak))).copy()
    a, b = _log_weights(tuple(distances))
    with np.errstate(over="ignore", under="ignore"):
        # No gather and scatter for fully populated, nonconstant brackets.
        top = peak if dense else peak[active]
        x = ((left if dense else left[active]) - top) / scale + a[:, None]
        y = ((right if dense else right[active]) - top) / scale + b[:, None]
        combined: Real = np.logaddexp(x, y, out=x)
        combined *= scale
        combined += top
    if not np.isfinite(combined).all():
        raise ValueError("Angular magnitude outside numerical range")
    if dense:
        return combined
    result = np.broadcast_to(peak, (len(distances), len(peak))).copy()
    result[:, active] = combined
    return result


def _phase_between(
    left: Observation, right: Observation, fraction: float, shortest: bool
) -> tuple[str, bytes | None, tuple[str, ...]]:
    a, b = left.phase_deg, right.phase_deg
    if a is None or b is None:
        return "magnitude", None, ("missing_phase",)
    if left.timing is None or left.timing != right.timing:
        return "magnitude", None, ("incompatible_or_unknown_timing",)
    notes = []
    if left.mode == right.mode == "unwrapped":
        method = "magnitude_unwrapped"
        with np.errstate(over="ignore", invalid="ignore"):
            phase = (1 - fraction) * a + fraction * b
        if np.isinf(phase).any():
            return "magnitude", None, ("phase_range",)
    elif left.mode == right.mode == "wrapped" and shortest:
        method = "magnitude_shortest_arc"
        notes.append("shortest_arc_assumed")
        start = np.fmod(a, 360)
        delta = np.fmod(np.fmod(b, 360) - start, 360)
        delta[delta > 180] -= 360
        delta[delta < -180] += 360
        tie = abs(delta) == 180
        if tie.any():
            notes.append("ambiguous_half_turn")
            delta[tie] = np.nan
        phase = start + fraction * delta
    else:
        return "magnitude", None, ("angular_phase_unresolved",)
    if np.isnan(a).any() or np.isnan(b).any():
        notes.append("phase_undefined_at_null")
    return method, phase.tobytes(), tuple(notes)


def _index(
    observations: Sequence[Observation],
    symmetry: Symmetry,
    unavailable: Sequence[Direction],
) -> dict[PhysicalKey, AngularResult]:
    if not isinstance(symmetry, Symmetry):
        raise TypeError("Expected explicit symmetry options")
    points: dict[PhysicalKey, AngularResult] = {}
    for obs in observations:
        if not isinstance(obs, Observation):
            raise TypeError("Expected original observations")
        d = obs.spectrum.direction
        if d.key in points:
            raise ValueError(f"Multiple observations for {d.key}")
        points[d.key] = AngularResult(
            d,
            (obs,),
            None,
            obs.spectrum,
            "driver_symmetry" if obs.spectrum.driver_mirrored else "measured",
            ("missing_phase",) if obs._phase is None else (),
            obs._phase,
        )
    for d in unavailable:
        if not isinstance(d, Direction):
            raise TypeError("Expected an unavailable direction")
        if d.key in points:
            raise ValueError(f"Multiple observations for {d.key}")
        points[d.key] = AngularResult(
            d, (), None, None, "unavailable", ("unusable_original",)
        )
    # Only originals participate. Reserve all measured and failed keys first.
    for (plane, angle), original in tuple(points.items()):
        if (
            original.spectrum is None
            or plane == "axis"
            or not symmetry.enabled(original.requested.plane)
            or (plane, -angle) in points
        ):
            continue
        reflected = original.spectrum._reflect()
        points[reflected.direction.key] = replace(
            original,
            requested=reflected.direction,
            spectrum=reflected,
            method="symmetry",
        )
    return points


def apply_symmetry(
    observations: Sequence[Observation],
    *,
    symmetry: Symmetry = Symmetry(),
    unavailable: Sequence[Direction] = (),
) -> tuple[AngularResult, ...]:
    """Expand one dataset, without interpolation, in physical key order.

    Reserve known failed directions in unavailable. Inspect the returned
    method, diagnostics and original observations for the decision per key.
    """
    points = _index(observations, symmetry, unavailable)
    results = []
    for (plane, angle), point in sorted(points.items()):
        if point.method == "measured":
            if plane == "axis":
                note = "shared_axis"
            elif not symmetry.enabled(point.requested.plane):
                note = "symmetry_disabled"
            else:
                opposite = points[plane, -angle]
                note = {
                    "measured": "opposite_measured",
                    "driver_symmetry": "opposite_generated",
                    "unavailable": "opposite_unusable",
                    "symmetry": "opposite_generated",
                }[opposite.method]
            point = replace(point, diagnostics=point.diagnostics + (note,))
        results.append(point)
    return tuple(results)


class _Sweep[T]:
    """One signed plane. Keep failed observations as interval boundaries."""

    def __init__(
        self, points: Sequence[tuple[Direction, T]], plane: MeasurementPlane
    ) -> None:
        self.samples: dict[float, T] = {}
        for d, point in points:
            kind, angle = d.key
            if kind == "axis" or d.plane == plane:
                self.samples[angle] = point
                if angle == 180:
                    self.samples[-180] = point
        self.angles = sorted(self.samples)

    def bracket(self, x: float) -> tuple[float, float] | None:
        i = bisect_left(self.angles, x)
        if i == 0 or i == len(self.angles):
            return None
        return self.angles[i - 1], self.angles[i]


def driver_supports(
    directions: Sequence[Direction], targets: Sequence[Direction], max_gap_deg: float
) -> dict[PhysicalKey, tuple[Direction, ...]]:
    """Plan exact or adjacent original inputs before choosing frequency coverage."""
    if not 0 < finite_scalar("max_gap_deg", max_gap_deg) < 180:
        raise ValueError("Specify a positive gap below 180 degrees")
    points = {d.key: d for d in directions}
    if len(points) != len(directions):
        raise ValueError("Resolve physical duplicates before planning")
    pairs = [(d, d) for d in directions]
    planes = {p: _Sweep(pairs, p) for p in MeasurementPlane}
    supports: dict[PhysicalKey, tuple[Direction, ...]] = {}
    for d in targets:
        if d.key in points:
            supports[d.key] = (points[d.key],)
            continue
        sweep = planes[d.plane]
        pair = sweep.bracket(d.key[1])
        if pair and pair[1] - pair[0] <= max_gap_deg:
            supports[d.key] = tuple(sweep.samples[x] for x in pair)
    return supports


def interpolate(
    observations: Sequence[Observation],
    requested: Sequence[Direction],
    *,
    max_gap_deg: float,
    assume_shortest_arc: bool = False,
    symmetry: Symmetry = Symmetry(),
    unavailable: Sequence[Direction] = (),
) -> tuple[AngularResult, ...]:
    """Evaluate one radiator or system at the requested directions, in order.

    Exact originals precede exact reflections. For intermediate targets
    prefer a local original bracket within the maximum supported spacing.
    Never bypass incompatible evidence or use estimates as new observations.
    """
    limit = finite_scalar("max_gap_deg", max_gap_deg)
    if not 0 < limit < 180 or not isinstance(assume_shortest_arc, bool):
        raise ValueError("Specify a positive gap below 180 degrees and boolean policy")
    points = _index(observations, symmetry, unavailable)
    originals = [(p.requested, p) for p in points.values() if p.method != "symmetry"]
    measured = {p: _Sweep(originals, p) for p in MeasurementPlane}
    expanded = {
        p: _Sweep([(v.requested, v) for v in points.values()], p)
        for p in MeasurementPlane
        if symmetry.enabled(p)
    }

    def evaluate(target: Direction) -> AngularResult:
        key = target.key
        if key in points:
            exact = points[key]
            return (
                exact if exact.requested is target else replace(exact, requested=target)
            )
        x = key[1]
        sweep = measured[target.plane]
        interval = sweep.bracket(x)
        if target.plane in expanded and (
            interval is None or interval[1] - interval[0] > limit
        ):
            candidate = expanded[target.plane]
            pair = candidate.bracket(x)
            # Do not manufacture a forward anchor or bridge a missing
            # forward axis using a sample and its own reflection.
            if pair is not None and not pair[0] < 0 < pair[1]:
                sweep, interval = candidate, pair
        if interval is None:
            return AngularResult(
                target, (), None, None, "unavailable", ("outside_coverage",)
            )
        low, high = interval
        left, right = sweep.samples[low], sweep.samples[high]
        supports = left.observations + right.observations
        lft, rgt = left.spectrum, right.spectrum
        try:
            if lft is None or rgt is None:
                raise ValueError("unusable_original")
            if low < 0 < high and (lft.driver_mirrored or rgt.driver_mirrored):
                raise ValueError("outside_coverage")
            if high - low > limit:
                raise ValueError("angular_gap_exceeds_limit")
            if lft.reference != rgt.reference:
                raise ValueError("incompatible_amplitude_reference")
            _check_sources([(lft, 1.0), (rgt, 1.0)])
            if not np.array_equal(lft.frequency_hz, rgt.frequency_hz):
                raise ValueError("common_frequency_grid_required")
            levels = _magnitude(lft.level_db, rgt.level_db, x - low, high - x)
            result = DirectionalResponse(
                target, lft.reference, lft.frequency_hz, levels, supports=(lft, rgt)
            )
        except ValueError as error:
            return AngularResult(
                target, supports, interval, None, "unavailable", (str(error),)
            )
        method, values, notes = _phase_between(
            supports[0], supports[1], (x - low) / (high - low), assume_shortest_arc
        )
        return AngularResult(target, supports, interval, result, method, notes, values)

    return tuple(evaluate(d) for d in requested)
