"""Directional level fields. Use complete system magnitudes, never integrated energy."""

from bisect import bisect_left
from collections.abc import Mapping
from dataclasses import dataclass
from math import isfinite
from types import MappingProxyType

import numpy as np

from .angular import magnitude_rows
from .frequency import evaluation_frequencies
from .interpolation import _log_distance
from .spatial import DirectionalResponse, Real, _check_sources


@dataclass(frozen=True, slots=True)
class Support:
    """One exact direction, discrete band or neighboring pair in signed degrees."""

    lower: float
    upper: float
    mirrored: bool


def _at(spectrum: DirectionalResponse, hz: Real, log_hz: Real | None = None) -> Real:
    """Match Directivity's log-frequency dB segments. Break at true nulls."""
    x = spectrum.frequency_hz
    y = spectrum.level_db
    if np.array_equal(x, hz):
        return y
    logs = np.log10(x)
    # Keep the original fast path and arithmetic on regular grids.
    # An interval smaller than sqrt(eps) on the log scale can lose more
    # than half the significant digits in its length.
    if np.all(np.isfinite(y)) and np.all(np.diff(logs) > np.sqrt(np.finfo(float).eps)):
        if log_hz is None:
            log_hz = np.log10(hz)
        levels = np.interp(log_hz, logs, y, left=np.nan, right=np.nan)
        levels[(hz < x[0]) | (hz > x[-1])] = np.nan
        return levels
    # Select brackets before taking logarithms. Distinct floats can have
    # identical rounded logs, including a query immediately beside a null.
    right = np.searchsorted(x, hz)
    exact = x[np.minimum(right, len(x) - 1)] == hz
    levels = np.full(hz.shape, np.nan)
    levels[exact] = y[right[exact]]
    between = (~exact) & (right > 0) & (right < len(x))
    i = right[between]
    finite = np.isfinite(y[i - 1]) & np.isfinite(y[i])
    i = i[finite]
    if i.size:
        q = hz[between][finite]
        a = _log_distance(x[i - 1], q)
        b = _log_distance(q, x[i])
        # A constant interval must not cross its own contour by roundoff.
        same = y[i - 1] == y[i]
        value = (b / (a + b)) * y[i - 1] + (a / (a + b)) * y[i]
        levels[np.flatnonzero(between)[finite]] = np.where(same, y[i], value)
    return levels


class Sonogram:
    """Single-plane data on original grids. None reserves a failed direction."""

    def __init__(
        self, rows: Mapping[float, DirectionalResponse | None], max_gap: float
    ) -> None:
        if not 0 < max_gap < 180 or any(not -180 <= a <= 180 for a in rows):
            raise ValueError("Invalid angular domain")
        self.max_gap = max_gap
        self.rows = MappingProxyType({a: r for a, r in rows.items() if r is not None})
        if not self.rows:
            raise ValueError("No valid directions")
        planes = set()
        for angle, r in self.rows.items():
            plane, a = r.direction.key
            if plane != "axis":
                planes.add(plane)
            if (a != angle and not (a == 180 and angle == -180)) or len(r.supports) > 1:
                raise ValueError("Expected original or reflected directions")
        if len(planes) > 1:
            raise ValueError("Mixed measurement planes")
        first = next(iter(self.rows.values()))
        if any(s.reference != first.reference for s in self.rows.values()):
            raise ValueError("Incompatible level references")
        _check_sources([(s, 1.0) for s in self.rows.values()])
        self.absolute = first.reference.absolute
        self.angles = tuple(sorted({*rows, 0.0}))
        self.band = (
            min(r.frequency_hz[0] for r in self.rows.values()),
            max(r.frequency_hz[-1] for r in self.rows.values()),
        )

    def _bounds(self, angle: float, interpolate: bool) -> tuple[float, float] | None:
        """Never span an invalid direction, missing axis or unsupported gap."""
        if not -180 <= angle <= 180:
            return None
        i = bisect_left(self.angles, angle)
        if angle in self.rows:
            lo = hi = angle
        elif i == 0 or i == len(self.angles):
            return None
        else:
            lo, hi = self.angles[i - 1 : i + 1]
            if interpolate:
                if hi - lo > self.max_gap:
                    return None
            else:
                nearest = lo if angle - lo <= hi - angle else hi
                if abs(nearest - angle) > self.max_gap / 2:
                    return None
                lo = hi = nearest
        if lo not in self.rows or hi not in self.rows:
            return None
        return lo, hi

    def support(self, angle: float, interpolate: bool) -> Support | None:
        """Include provenance on demand for inspection and discrete contours."""
        pair = self._bounds(angle, interpolate)
        if pair is None:
            return None
        lo, hi = pair
        return Support(
            lo,
            hi,
            any(
                self.rows[x].reflected_from is not None or self.rows[x].driver_mirrored
                for x in (lo, hi)
            ),
        )

    def levels(
        self, hz: Real, angles: Real, *, normalized: bool, interpolate: bool
    ) -> Real:
        """Evaluate angle × frequency in dB. NaN denotes no evidence, −∞ a null."""
        hz = evaluation_frequencies(hz)
        if angles.ndim != 1 or not np.isfinite(angles).all():
            raise ValueError("Expected finite angles")
        out = np.full((angles.size, hz.size), np.nan)
        if normalized and 0 not in self.rows:
            return out
        aligned: dict[float, Real] = {}
        log_hz = np.log10(hz)

        def row(a: float) -> Real:
            if a not in aligned:
                aligned[a] = _at(self.rows[a], hz, log_hz)
            return aligned[a]

        brackets: dict[tuple[float, float], list[int]] = {}
        for i, x in enumerate(angles):
            a = float(x)
            pair = self._bounds(a, interpolate)
            if pair is None:
                continue
            lo, hi = pair
            if lo == hi:
                out[i] = row(lo)
            else:
                brackets.setdefault((lo, hi), []).append(i)
        for (lo, hi), indices in brackets.items():
            # Bound temporary arrays even for a very dense angle grid.
            for start in range(0, len(indices), 32):
                batch = indices[start : start + 32]
                distances = [
                    (float(angles[i]) - lo, hi - float(angles[i])) for i in batch
                ]
                out[batch] = magnitude_rows(row(lo), row(hi), distances)
        return self.normalize(out, row(0)) if normalized else out

    @staticmethod
    def normalize(levels: Real, reference: Real) -> Real:
        """Subtract only finite references. Preserve directional zeros."""
        with np.errstate(over="ignore"):
            difference = levels - np.where(np.isfinite(reference), reference, np.nan)
        # Missing references already produced NaN. Only an overflow can
        # create a new infinity from a finite level.
        infinite = np.isinf(difference)
        if infinite.any():
            difference[infinite & np.isfinite(levels)] = np.nan
        return difference

    def read(
        self, hz: float, angle: float, *, normalized: bool, interpolate: bool
    ) -> tuple[float, Support] | None:
        support = self.support(angle, interpolate)
        if support is None or not isfinite(hz) or hz <= 0:
            return None
        db = float(
            self.levels(
                np.array([hz]),
                np.array([angle]),
                normalized=normalized,
                interpolate=interpolate,
            )[0, 0]
        )
        return None if np.isnan(db) else (db, support)


class Difference(Sonogram):
    """Pointwise dB difference. Both fields must independently support each cell."""

    def __init__(self, current: Sonogram, reference: Sonogram) -> None:
        first = next(iter(current.rows.values()))
        other = next(iter(reference.rows.values()))
        if first.reference != other.reference:
            raise ValueError("Incompatible level references")
        planes = {
            r.direction.key[0]
            for field in (current, reference)
            for r in field.rows.values()
        } - {"axis"}
        if len(planes) > 1:
            raise ValueError("Different measurement planes")
        self.current = current
        self.reference = reference
        self.absolute = False
        self.rows = MappingProxyType(
            {a: r for a, r in current.rows.items() if a in reference.rows}
        )
        self.angles = tuple(sorted(set(current.angles) | set(reference.angles)))
        self.max_gap = min(current.max_gap, reference.max_gap)
        self.band = (
            max(current.band[0], reference.band[0]),
            min(current.band[1], reference.band[1]),
        )
        if self.band[0] >= self.band[1]:
            raise ValueError("No common frequency span")

    def support(self, angle: float, interpolate: bool) -> Support | None:
        a = self.current.support(angle, interpolate)
        b = self.reference.support(angle, interpolate)
        if not a or not b or (not interpolate and a.lower != b.lower):
            return None
        return Support(
            min(a.lower, b.lower), max(a.upper, b.upper), a.mirrored or b.mirrored
        )

    def levels(
        self, hz: Real, angles: Real, *, normalized: bool, interpolate: bool
    ) -> Real:
        a = self.current.levels(
            hz, angles, normalized=normalized, interpolate=interpolate
        )
        b = self.reference.levels(
            hz, angles, normalized=normalized, interpolate=interpolate
        )
        valid = np.isfinite(a) & np.isfinite(b)
        if not interpolate:
            for i, angle in enumerate(angles):
                if not self.support(float(angle), False):
                    valid[i] = False
        with np.errstate(over="ignore"):
            result = np.subtract(a, b, out=np.full_like(a, np.nan), where=valid)
        result[~np.isfinite(result)] = np.nan
        return result
