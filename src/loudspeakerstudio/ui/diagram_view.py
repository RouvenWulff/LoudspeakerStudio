"""Immutable display limits in Hz, dB SPL or ohms, and degrees."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace
from math import isclose, isfinite, log10, ulp
from sys import float_info

import numpy as np
from numpy.typing import NDArray

type Limits = tuple[float, float]
type Samples = NDArray[np.float64]
_GRAPHICS_MAX = float(np.finfo(np.float32).max)
_MIN_HZ = ulp(0.0)


def _check(label: str, bounds: Limits) -> None:
    low, high = bounds
    if not (isfinite(low) and isfinite(high) and low < high):
        raise ValueError(f"{label} needs a finite minimum below the maximum.")
    # Keep distinguishable coordinates after ViewBox transforms and tick layout.
    if high - low <= max(1.0, abs(low), abs(high)) * 1e-14:
        raise ValueError(f"{label} limits are too close to display reliably.")
    if max(abs(low), abs(high)) > _GRAPHICS_MAX:
        raise ValueError(f"{label} exceeds the graphics range.")


@dataclass(frozen=True)
class DiagramView:
    """One view, independent of the selected data and project lifecycle."""

    magnitude: Limits
    impedance: bool = False
    frequency: Limits = (20, 20000)
    phase: Limits = (-180, 180)
    show_phase: bool = False
    auto_phase: bool = True

    def __post_init__(self) -> None:
        if not 0 < self.frequency[0] < self.frequency[1] < float("inf"):
            raise ValueError("Frequency limits must be positive and increasing.")
        _check("Frequency", self.log_frequency)
        _check("Magnitude", self.magnitude)
        _check("Phase", self.phase)
        if self.impedance and self.magnitude[0] < 0:
            raise ValueError("Impedance magnitude cannot be negative.")

    @property
    def log_frequency(self) -> Limits:
        return log10(self.frequency[0]), log10(self.frequency[1])

    def adjusted(self, steps: int, upper_only: bool) -> DiagramView | None:
        """Return None if either proposed limit cannot take the requested step."""
        if not steps:
            return None
        low, high = self.magnitude
        delta = 5 * steps
        new_low = low if upper_only else low + delta
        # A huge finite coordinate may round a five-unit move to four or eight.
        if not isclose((high + delta) - high, delta, rel_tol=1e-12) or (
            not upper_only and not isclose(new_low - low, delta, rel_tol=1e-12)
        ):
            return None
        try:
            return replace(self, magnitude=(new_low, high + delta))
        except ValueError:
            return None


def _bounds(series: Iterable[Samples]) -> Limits:
    ranges = [
        (float(values.min()), float(values.max())) for values in series if values.size
    ]
    if not ranges:
        raise ValueError("No samples to fit.")
    return min(r[0] for r in ranges), max(r[1] for r in ranges)


def _padded(bounds: Limits, minimum: float) -> Limits:
    low, high = bounds
    if max(abs(low), abs(high)) > _GRAPHICS_MAX:
        raise ValueError("Samples exceed the graphics range. View unchanged.")
    margin = max(minimum, (high - low) * 0.05, max(abs(low), abs(high)) * 1e-12)
    return max(-_GRAPHICS_MAX, low - margin), min(_GRAPHICS_MAX, high + margin)


def phase_limits(series: Iterable[Samples]) -> Limits:
    """Keep the conventional scale for wrapped phase and extend for real samples."""
    data = list(series)
    if not data:
        return -180, 180
    low, high = _bounds(data)
    if low >= -180 and high <= 180:
        return -180, 180
    low, high = _padded((low, high), 5)
    return min(-180, low), max(180, high)


def fit_view(
    view: DiagramView, series: Iterable[tuple[Samples, Samples, Samples | None]]
) -> DiagramView:
    """Fit the selected records, including samples outside the current viewport."""
    rows = list(series)
    first, last = _bounds(row[0] for row in rows)
    # Pad in decades without exponentiating past the float64 endpoints.
    margin = max(0.05, (log10(last) - log10(first)) * 0.05)
    scale = 10**margin
    frequency = max(_MIN_HZ, first / scale), min(float_info.max, last * scale)
    if frequency[0] == frequency[1]:
        frequency = first, first * 2
    low, high = _padded(_bounds(row[1] for row in rows), 5)
    phase = view.phase
    phases = [p for _, _, p in rows if p is not None]
    if view.show_phase and phases:
        phase = _padded(_bounds(phases), 5)
    return replace(
        view,
        frequency=frequency,
        magnitude=(max(0, low) if view.impedance else low, high),
        phase=phase,
        auto_phase=False if view.show_phase and phases else view.auto_phase,
    )
