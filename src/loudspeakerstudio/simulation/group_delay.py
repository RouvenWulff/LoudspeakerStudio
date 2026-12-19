"""Conventional group delay. See docs/group-delay.md."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from .frequency import evaluation_frequencies
from .quality import BinState
from .spatial import Real

type Mask = NDArray[np.bool_]
type Complex = NDArray[np.complex128]


@dataclass(frozen=True, slots=True, eq=False)
class Delay:
    """Seconds on the input grid. Missing samples break both lines and inspection."""

    frequency_hz: Real
    seconds: Real
    reduced: Mask
    notes: tuple[str, ...]

    def bin_state(self, index: int) -> BinState:
        return (
            BinState.FINITE
            if np.isfinite(self.seconds[index])
            else BinState.UNAVAILABLE
        )


def _grid(hz: Real, values: Real | Complex) -> Real:
    f = evaluation_frequencies(hz)
    if f.shape != values.shape or np.any(np.diff(f) <= 0):
        raise ValueError("Expected aligned samples in strictly increasing Hz")
    if np.any(np.diff(np.log(f)) <= 0):
        raise ValueError("Insufficient frequency precision")
    return f


def frequency_gaps(hz: Real) -> Mask:
    """Identify isolated holes on linear and logarithmic sampling grids."""
    df = np.diff(hz)
    gap = np.zeros(len(df), dtype=bool)
    if len(df) >= 3:
        gap[1:-1] = df[1:-1] > 8 * np.maximum(df[:-2], df[2:])
    return gap


def ambiguous_steps(step: Real) -> Mask:
    """Stop at a suspected fold until a gap begins a separate band."""
    unsafe = np.abs(step) >= 0.9 * np.pi
    if len(step) > 1:
        fold = np.r_[np.abs(np.diff(step)) > 1.5 * np.pi, False]
        if fold.any():
            index = np.arange(len(step))
            last_fold = np.maximum.accumulate(np.where(fold, index, -1))
            last_gap = np.maximum.accumulate(np.where(np.isfinite(step), -1, index))
            unsafe |= last_fold > last_gap
    return unsafe


def _differentiate(f: Real, increments: Real) -> Real:
    """Negative three-point quadratic derivative at interior knots only."""
    dt = np.diff(f)
    result = np.full(f.shape, np.nan)
    with np.errstate(over="ignore", invalid="ignore"):
        slope = -increments / dt / (2 * np.pi)
        fraction = dt[:-1] / (dt[:-1] + dt[1:])
        result[1:-1] = (1 - fraction) * slope[:-1] + fraction * slope[1:]
    result[~np.isfinite(result)] = np.nan
    return result


def group_delay(
    hz: Real,
    response: Complex,
    *,
    known_delay_s: float = 0.0,
    unwrapped_rad: Real | None = None,
) -> Delay:
    """Differentiate local principal increments, retaining a known common delay."""
    f = _grid(hz, response)
    if not np.isfinite(known_delay_s):
        raise ValueError("Invalid delay")
    valid = np.isfinite(response) & (response != 0)
    phase = np.full(f.shape, np.nan)
    phase[valid] = np.angle(response[valid])
    if known_delay_s:
        with np.errstate(over="ignore", invalid="ignore"):
            phase += 2 * np.pi * np.fmod(f * known_delay_s, 1.0)
    if unwrapped_rad is not None:
        if unwrapped_rad.shape != f.shape or not np.isfinite(unwrapped_rad).all():
            raise ValueError("Invalid unwrapped recording")
        phase -= np.fmod(unwrapped_rad, 2 * np.pi)
    step = (np.diff(phase) + np.pi) % (2 * np.pi) - np.pi
    notes = ["Principal phase increments assume less than half a turn per interval."]
    if not valid.all():
        notes.append("Missing phase, zero magnitude or cancellation.")
    # A sampled sweep can fold back into apparently small principal angles.
    # A near-Nyquist sign reversal is evidence of a possible cycle slip.
    gaps = frequency_gaps(f)
    step[gaps] = np.nan
    unsafe = ambiguous_steps(step)
    if gaps.any():
        notes.append("Isolated frequency gap.")
    if unsafe.any():
        notes.append("Ambiguous rotation. Suspected phase folds limit coverage.")
    step[unsafe] = np.nan
    if unwrapped_rad is not None:
        step += np.diff(unwrapped_rad)
        notes.append("Explicit unwrapped recording retained.")
    seconds = _differentiate(f, step) + known_delay_s
    reduced = np.zeros(f.shape, dtype=bool)
    reduced[1:-1] = np.maximum(abs(step[:-1]), abs(step[1:])) > np.pi / 2
    return Delay(f, seconds, reduced & np.isfinite(seconds), tuple(notes))
