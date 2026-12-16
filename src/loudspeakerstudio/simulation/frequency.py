"""Logarithmic grids and explicit coverage of required measurement inputs."""

from collections.abc import Sequence
from dataclasses import dataclass
from math import frexp, log1p, log2
from typing import Literal

import numpy as np
from numpy.typing import NDArray

from loudspeakerstudio.models import AcousticMeasurement, ImpedanceMeasurement
from loudspeakerstudio.models._numeric import Samples, Scalar, as_float64, finite_scalar

MAX_GRID_POINTS = 1_000_000
_DEFAULT_MIN = 20.0
_DEFAULT_MAX = 20_000.0
_DEFAULT_RESOLUTION = 96

type RangeHz = tuple[float, float]
type CoverageStatus = Literal["full", "partial", "none", "single"]


def evaluation_frequencies(frequency_hz: Samples) -> NDArray[np.float64]:
    """Validate evaluation coordinates without sorting or changing their order."""
    frequency = as_float64("frequency_hz", frequency_hz)
    if frequency.ndim != 1 or not frequency.size:
        raise ValueError("frequency_hz must be a nonempty one-dimensional array")
    if np.any(frequency <= 0):
        raise ValueError("frequency_hz must be strictly positive")
    return frequency


def _limits(minimum_hz: Scalar, maximum_hz: Scalar) -> RangeHz:
    low = finite_scalar("minimum_hz", minimum_hz)
    high = finite_scalar("maximum_hz", maximum_hz)
    if not 0 < low < high:
        raise ValueError("Require 0 < minimum_hz < maximum_hz")
    return low, high


def _resolution(value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, np.integer)):
        raise ValueError("intervals_per_octave must be a positive integer")
    if not 1 <= int(value) <= 2**53:
        raise ValueError("intervals_per_octave must be between 1 and 2**53")
    return int(value)


def frequency_grid(
    minimum_hz: Scalar = _DEFAULT_MIN,
    maximum_hz: Scalar = _DEFAULT_MAX,
    intervals_per_octave: int = _DEFAULT_RESOLUTION,
) -> NDArray[np.float64]:
    """Return exact endpoints and octave steps anchored at the lower limit.

    Reject grids exceeding MAX_GRID_POINTS or collapsing in float64.
    """
    low, high = _limits(minimum_hz, maximum_hz)
    resolution = _resolution(intervals_per_octave)
    base, power = frexp(low)
    top, top_power = frexp(high)
    # Do not form high / low across the entire binary64 range.
    if high - low <= low:
        octaves = log1p((high - low) / low) / log1p(1.0)
    else:
        octaves = (top_power - power) + log2(top / base)
    count = int(octaves * resolution)
    if count >= MAX_GRID_POINTS:
        raise ValueError(f"Grid would exceed {MAX_GRID_POINTS} points")

    # Separate whole octaves so even a span over 1024 octaves is usable.
    # Probe one extra step. The log estimate can round down just below
    # an integer even when the last regular point is one ULP below high.
    indices = np.arange(1, count + 2, dtype=np.int64)
    whole, remainder = np.divmod(indices, resolution)
    with np.errstate(under="ignore", over="ignore"):
        interior = np.ldexp(base * np.exp2(remainder / resolution), power + whole)
    # Compare in Hz. The probe can exceed even the largest finite endpoint.
    interior = interior[: np.searchsorted(interior, high)]
    if interior.size + 2 > MAX_GRID_POINTS:
        raise ValueError(f"Grid would exceed {MAX_GRID_POINTS} points")
    grid = np.concatenate(([low], interior, [high]))
    if not np.all(grid[1:] > grid[:-1]):
        raise ValueError("Grid spacing cannot be distinguished in float64 Hz")
    return grid


@dataclass(frozen=True, slots=True)
class CoverageLimit:
    """One binding measurement boundary, identified even for duplicate filenames."""

    measurement_index: int
    filename: str | None
    boundary: Literal["lower", "upper"]
    frequency_hz: float


@dataclass(frozen=True, slots=True)
class FrequencyCoverage:
    """Intersection of supplied measurements and its overlap with the request."""

    requested_hz: RangeHz
    common_hz: RangeHz | None
    actual_hz: RangeHz | None
    status: CoverageStatus
    diagnostics: tuple[CoverageLimit, ...]

    def grid(
        self,
        intervals_per_octave: int = _DEFAULT_RESOLUTION,
        *,
        allow_reduction: bool = False,
    ) -> NDArray[np.float64]:
        """Build a supported grid only after explicit consent to any reduction."""
        if self.actual_hz is None:
            raise ValueError(f"No common coverage for {self.requested_hz} Hz")
        if self.actual_hz != self.requested_hz and allow_reduction is not True:
            raise ValueError(
                f"Requested {self.requested_hz} Hz, supported {self.actual_hz} Hz. "
                "Set allow_reduction=True to use the intersection."
            )
        low, high = self.actual_hz
        if low == high:
            _resolution(intervals_per_octave)
            return np.array([low], dtype=np.float64)
        return frequency_grid(low, high, intervals_per_octave)


def common_frequency_coverage(
    required: Sequence[ImpedanceMeasurement | AcousticMeasurement],
    minimum_hz: Scalar = _DEFAULT_MIN,
    maximum_hz: Scalar = _DEFAULT_MAX,
) -> FrequencyCoverage:
    """Inspect frequency extents only. No driver selection or phase inference."""
    requested = _limits(minimum_hz, maximum_hz)
    if not isinstance(required, Sequence) or isinstance(required, (str, bytes)):
        raise TypeError("required must be a sequence of measurements")
    if not required:
        raise ValueError("At least one required measurement is needed")
    ranges: list[RangeHz] = []
    for index, record in enumerate(required):
        if not isinstance(record, (ImpedanceMeasurement, AcousticMeasurement)):
            raise TypeError(f"Expected a measurement at required[{index}]")
        hz = record.frequency_hz
        ranges.append((float(hz[0]), float(hz[-1])))

    lower = max(r[0] for r in ranges)
    upper = min(r[1] for r in ranges)
    low, high = max(lower, requested[0]), min(upper, requested[1])
    limits: list[CoverageLimit] = []
    for index, (start, end) in enumerate(ranges):
        metadata = required[index].metadata
        name = metadata.original_filename if metadata else None
        if start == lower and lower > requested[0]:
            limits.append(CoverageLimit(index, name, "lower", lower))
        if end == upper and upper < requested[1]:
            limits.append(CoverageLimit(index, name, "upper", upper))
    status: CoverageStatus
    if low > high:
        status = "none"
    elif low == high:
        status = "single"
    elif (low, high) == requested:
        status = "full"
    else:
        status = "partial"
    return FrequencyCoverage(
        requested,
        (lower, upper) if lower <= upper else None,
        (low, high) if low <= high else None,
        status,
        tuple(limits),
    )
