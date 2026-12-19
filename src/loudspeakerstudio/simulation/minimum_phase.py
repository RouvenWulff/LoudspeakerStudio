"""Finite-band Bode reconstruction for independent scientific validation."""

from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from .group_delay import Complex, Delay, Mask, _differentiate, _grid, frequency_gaps
from .spatial import Real


@dataclass(frozen=True, slots=True, eq=False)
class Reconstruction:
    """Continuous phase in radians, plus the alternative flat-tail phase."""

    frequency_hz: Real
    phase_rad: Real
    flat_rad: Real
    boundary: Mask


def _tail(t: Real) -> Real:
    """Integral of log(coth(x/2))/pi from t to infinity, including t=0."""
    # Load special functions only on first use.
    from scipy.special import spence  # type: ignore[import-untyped]

    q = np.exp(-t)
    return np.asarray((spence(1 - q) - spence(1 + q)) / np.pi, dtype=float)


@lru_cache(maxsize=8)
def _kernel(n: int, span: float) -> tuple[Complex, Real]:
    """Only grid geometry is cached. Pad for linear convolution of slopes."""
    t = np.linspace(0, span, n + 1)
    tail = _tail(t)
    weights = -np.diff(tail)
    size = 1 << (3 * n - 2).bit_length()
    return np.fft.rfft(np.concatenate((weights[::-1], weights)), size), tail - _tail(
        t + 16 * np.log(2.0)
    )


def _segment(f: Real, magnitude: Real) -> tuple[Real, Real]:
    x = np.log(f)
    span = float(x[-1] - x[0])
    n = min(65536, 4 * len(x))
    kernel, outside = _kernel(n, span)
    u = np.linspace(x[0], x[-1], n + 1)
    a = np.log(magnitude)
    slopes = np.diff(np.interp(u, x, a)) * (n / span)
    spectrum = np.fft.rfft(slopes, 2 * (len(kernel) - 1))
    flat = np.fft.irfft(spectrum * kernel)[n - 1 : 2 * n]
    width = min(np.log(2.0) / 2, span / 2)
    low = (np.interp(x[0] + width, x, a) - a[0]) / width
    high = (a[-1] - np.interp(x[-1] - width, x, a)) / width
    estimate = flat + low * outside + high * outside[::-1]
    return np.interp(x, u, estimate), np.interp(x, u, flat)


def minimum_phase(hz: Real, magnitude: Real) -> Reconstruction:
    """Reconstruct each connected positive band separately, without a floor."""
    f = _grid(hz, magnitude)
    valid = np.isfinite(magnitude) & (magnitude > 0)
    edge = valid[1:] & valid[:-1] & ~frequency_gaps(f)
    phase = np.full(f.shape, np.nan)
    flat = phase.copy()
    boundary = np.zeros(f.shape, dtype=bool)
    starts = np.flatnonzero(valid & ~np.r_[False, edge])
    ends = np.flatnonzero(valid & ~np.r_[edge, False]) + 1
    for start, end in zip(starts, ends, strict=True):
        if end - start < 3:
            continue
        band = slice(start, end)
        x = f[band]
        phase[band], flat[band] = _segment(x, magnitude[band])
        boundary[band] = (x / 2 < x[0]) | (x > x[-1] / 2)
    return Reconstruction(f, phase, flat, boundary)


def minimum_delay(hz: Real, reference: Reconstruction) -> Delay:
    """Report sensitivity to unsupported tails separately from completeness."""
    f = _grid(hz, reference.phase_rad)
    if not np.array_equal(f, reference.frequency_hz):
        raise ValueError("Reconstruction grid mismatch")
    delta = np.diff(reference.phase_rad)
    delta[frequency_gaps(f)] = np.nan
    seconds = _differentiate(f, delta)
    alternate = _differentiate(f, np.diff(reference.flat_rad))
    sensitive = abs(seconds - alternate) * f * 2 * np.pi > 0.02
    reduced = (reference.boundary | sensitive) & np.isfinite(seconds)
    return Delay(
        f,
        seconds,
        reduced,
        (
            "Reconstructed from magnitude. 16 octaves of end slope, then flat.",
            "Reduced near band edges or sensitive to flat continuation.",
            "Measurement windows and noise can affect the entire estimate.",
        ),
    )


def excess_delay(measured: Delay, minimum: Delay) -> Delay:
    """Subtract matched derivatives from one response on one grid."""
    if not np.array_equal(measured.frequency_hz, minimum.frequency_hz):
        raise ValueError("Delay grid mismatch")
    difference = measured.seconds - minimum.seconds
    return Delay(
        measured.frequency_hz,
        difference,
        (measured.reduced | minimum.reduced) & np.isfinite(difference),
        measured.notes + minimum.notes,
    )
