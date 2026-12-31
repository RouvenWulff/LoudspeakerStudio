"""Immutable display limits in Hz, dB SPL or ohms, and degrees."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace
from math import floor, isfinite, log10

import numpy as np
from numpy.typing import NDArray

type Limits = tuple[float, float]
type Samples = NDArray[np.float64]
# Shared absolute pressure display, independent of the sampled levels.
SPL_SCALE = (60, 110, 5)
SPL_BOUNDS: Limits = SPL_SCALE[:2]
LEVEL_LIMITS = (-150, 150)
IMPEDANCE_LIMITS = (0, 150)
WRAPPED_PHASE_LIMITS = (-180, 180)
_GRAPHICS_MAX = float(np.finfo(np.float32).max)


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
    step: int = 5
    wrapped_phase: bool = False
    directivity: Limits | None = None
    di_only: bool = False
    angular: bool = False
    delay: bool = False
    sensitivity: bool = False

    def __post_init__(self) -> None:
        if not 0 < self.frequency[0] < self.frequency[1] < float("inf"):
            raise ValueError("Frequency limits must be positive and increasing.")
        _check("Frequency", self.log_frequency)
        _check("Magnitude", self.magnitude)
        _check("Phase", self.phase)
        if self.di_only and self.directivity is None:
            raise ValueError("A DI-only view requires index limits.")
        if self.directivity is not None:
            _check("Directivity index", self.directivity)
            if self.directivity[0] < -150 or self.directivity[1] > 150:
                raise ValueError("Index limits must stay between -150 and 150 dB.")
        low, high = self.vertical_limits
        if self.magnitude[0] < low or self.magnitude[1] > high:
            unit = (
                "ms"
                if self.delay
                else "°"
                if self.wrapped_phase or self.angular
                else "Ω"
                if self.impedance
                else "dB"
            )
            raise ValueError(
                f"Vertical limits must stay between {low:g} and {high:g} {unit}."
            )

    @property
    def vertical_limits(self) -> Limits:
        """Permitted primary display range, independent of data and secondary phase."""
        if self.sensitivity:
            return 0, _GRAPHICS_MAX
        if self.delay:
            return -_GRAPHICS_MAX, _GRAPHICS_MAX
        if self.wrapped_phase or self.angular:
            return WRAPPED_PHASE_LIMITS
        return IMPEDANCE_LIMITS if self.impedance else LEVEL_LIMITS

    @property
    def log_frequency(self) -> Limits:
        return log10(self.frequency[0]), log10(self.frequency[1])

    @property
    def ordinate(self) -> Limits:
        """The displayed left axis. Acoustic limits remain independent of DI."""
        if self.di_only:
            assert self.directivity is not None
            return self.directivity
        return self.magnitude

    def with_ordinate(self, bounds: Limits) -> DiagramView:
        if self.di_only:
            return replace(self, directivity=bounds)
        return replace(self, magnitude=bounds)

    def adjusted(self, steps: int, upper_only: bool) -> DiagramView | None:
        """Return None if either proposed limit cannot take the requested step."""
        if not steps:
            return None
        low, high = self.ordinate
        delta: float = self.step * steps
        if self.delay or self.sensitivity:
            # One major division, including close-ups below 1 ms or 1 dB.
            base = 10.0 ** floor(log10((high - low) / 10))
            delta = steps * next(
                n * base for n in (1, 2, 5, 10, 20) if n * base >= (high - low) / 10
            )

        new_low = low if upper_only else low + delta
        try:
            return self.with_ordinate((new_low, high + delta))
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
    data = [p[np.isfinite(p)] for p in series if np.isfinite(p).any()]
    if not data:
        return -180, 180
    low, high = _bounds(data)
    if low >= -180 and high <= 180:
        return -180, 180
    low, high = _padded((low, high), 5)
    return min(-180, low), max(180, high)
