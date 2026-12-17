"""Local angular interpolation on original, frequency-aligned polar sweeps."""

from __future__ import annotations

from bisect import bisect_left
from collections.abc import Sequence
from dataclasses import dataclass, field
from math import log
from typing import Literal

import numpy as np
from numpy.typing import NDArray

from loudspeakerstudio.models import MeasurementPlane
from loudspeakerstudio.models._numeric import Samples, as_float64, finite_scalar

from .acoustic import _amplitude, _complex_response
from .spatial import Direction, DirectionalResponse, PhysicalKey, Real
from .summation import ReferenceGroup

type PhaseMode = Literal["unknown", "wrapped", "unwrapped"]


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
        if s.source is not None and s.source.total is not None:
            return s.source.total.values
        amplitude = _amplitude(s.level_db, 20e-6 if s.reference.absolute else 1.0)
        return _complex_response(amplitude, phase)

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
        a = (left[active] - peak[active]) / scale + (log(after) - total)
        b = (right[active] - peak[active]) / scale + (log(before) - total)
        peak[active] += scale * np.logaddexp(a, b)
    if not np.isfinite(peak[active]).all():
        raise ValueError("Angular magnitude outside numerical range")
    return peak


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


def interpolate(
    observations: Sequence[Observation],
    requested: Sequence[Direction],
    *,
    max_gap_deg: float,
    assume_shortest_arc: bool = False,
) -> tuple[AngularResult, ...]:
    """Evaluate one radiator or system at the requested directions, in order.

    Supply the largest justified measurement spacing for this sweep. Never
    join the ends of an incomplete circle. A shared axis can anchor either
    plane but cannot supply an off-axis direction by itself.
    """
    limit = finite_scalar("max_gap_deg", max_gap_deg)
    if not 0 < limit < 180 or not isinstance(assume_shortest_arc, bool):
        raise ValueError("Specify a positive gap below 180 degrees and boolean policy")
    points: dict[PhysicalKey, Observation] = {}
    planes: dict[MeasurementPlane, dict[float, Observation]] = {
        p: {} for p in MeasurementPlane
    }
    for obs in observations:
        if not isinstance(obs, Observation):
            raise TypeError("Expected original observations")
        d = obs.spectrum.direction
        key = d.key
        if key in points:
            raise ValueError(f"Multiple observations for {key}")
        points[key] = obs
        if key[0] == "axis":
            for sweep in planes.values():
                sweep[key[1]] = obs
                if key[1] == 180:
                    sweep[-180] = obs
        else:
            planes[d.plane][key[1]] = obs
    angles = {p: sorted(sweep) for p, sweep in planes.items()}

    def evaluate(target: Direction) -> AngularResult:
        key = target.key
        if key in points:
            obs = points[key]
            phase = obs.phase_deg
            return AngularResult(
                target,
                (obs,),
                None,
                obs.spectrum,
                "measured",
                ("missing_phase",) if phase is None else (),
                None if phase is None else phase.tobytes(),
            )
        x = key[1]
        grid = angles[target.plane]
        i = bisect_left(grid, x)
        if i == 0 or i == len(grid):
            return AngularResult(
                target, (), None, None, "unavailable", ("outside_coverage",)
            )
        low, high = grid[i - 1], grid[i]
        sweep = planes[target.plane]
        a, b = sweep[low], sweep[high]
        supports = (a, b)
        interval = (low, high)
        lft, rgt = a.spectrum, b.spectrum
        try:
            if high - low > limit:
                raise ValueError("angular_gap_exceeds_limit")
            if lft.reference != rgt.reference:
                raise ValueError("incompatible_amplitude_reference")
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
            a, b, (x - low) / (high - low), assume_shortest_arc
        )
        return AngularResult(target, supports, interval, result, method, notes, values)

    return tuple(evaluate(d) for d in requested)
