"""Cartesian interpolation of measured electrical impedance on log frequency."""

from decimal import Context, Decimal
from fractions import Fraction

import numpy as np
from numpy.typing import NDArray

from loudspeakerstudio.models import ImpedanceMeasurement
from loudspeakerstudio.models._numeric import Samples

from .frequency import evaluation_frequencies
from .impedance import measured_impedance

type _Real = NDArray[np.float64]


def _log_distance(low: _Real, high: _Real) -> _Real:
    """Compute ln(high / low) for strictly ordered positive float64 pairs."""
    gap = high - low
    close = gap <= low
    if close.all():
        return np.log1p(gap / low)
    distance = np.empty_like(low)
    # Adjacent frequencies can have identical rounded absolute logarithms.
    distance[close] = np.log1p(gap[close] / low[close])
    # Split wide ratios into mantissa and exponent to avoid overflow.
    a, exponent_a = np.frexp(low[~close])
    b, exponent_b = np.frexp(high[~close])
    distance[~close] = (exponent_b - exponent_a) * np.log(2.0) + np.log(b / a)
    return distance


def _precise_blend(
    low: float, x: float, high: float, left: float, right: float
) -> float:
    """Enclose the result for exact binary64 inputs until rounding is certain."""
    start = Fraction(left)
    delta = Fraction(right) - start
    for digits in (64, 128, 256):
        context = Context(prec=digits)
        # Decimal.ln is correctly rounded. Enclose each log by its neighbors,
        # then do all remaining interval operations as exact rational arithmetic.
        # ln(1) is exact. Its Decimal neighbors would depend on Emin.
        logs = [Decimal.from_float(f).ln(context) for f in (low, x, high)]
        a_lo, x_lo, b_lo = (
            Fraction(v.next_minus(context)) if v else Fraction(0) for v in logs
        )
        a_hi, x_hi, b_hi = (
            Fraction(v.next_plus(context)) if v else Fraction(0) for v in logs
        )
        # t increases with log(x) and decreases with either log endpoint.
        t_min = (x_lo - a_hi) / (b_hi - a_hi)
        t_max = (x_hi - a_lo) / (b_lo - a_lo)
        first = start + delta * t_min
        last = start + delta * t_max
        if first * last > 0 and float(first) == float(last):
            result = float(first)
            if result == 0:
                raise ValueError("Interpolated impedance component underflowed to zero")
            return result

        # Exact zeros and rounding ties can straddle a boundary indefinitely.
        # A rational weight p/q requires high/low to be a rational q-th
        # power. Its reduced numerator must therefore be at least 2**q.
        if digits == 64:
            span = Fraction(high) / Fraction(low)
            limit = span.numerator.bit_length() - 1
            candidate = t_min.limit_denominator(limit)
            if t_min <= candidate <= t_max:
                ratio = Fraction(x) / Fraction(low)
                if ratio**candidate.denominator == span**candidate.numerator:
                    exact = start + delta * candidate
                    if exact and float(exact) == 0:
                        raise ValueError(
                            "Interpolated impedance component underflowed to zero"
                        )
                    return float(exact)
    raise ValueError(f"Cannot resolve impedance cancellation at {x} Hz")


def _blend(
    left: _Real,
    right: _Real,
    nearer_left: NDArray[np.bool_],
    weight: _Real,
    low: _Real,
    x: _Real,
    high: _Real,
) -> _Real:
    """Blend from the nearer endpoint and check for significant cancellation."""
    _, exponent = np.frexp(np.maximum(np.abs(left), np.abs(right)))
    with np.errstate(under="ignore"):
        a = np.ldexp(left, -exponent)
        b = np.ldexp(right, -exponent)
        near = np.where(nearer_left, a, b)
        far = np.where(nearer_left, b, a)
        mixed = near + weight * (far - near)
        # Losing eight or more bits relative to the starting term triggers
        # recomputation, never a threshold on the physical impedance itself.
        sensitive = (near != 0) & (np.abs(mixed) <= np.abs(near) / 256)
        result: _Real = np.ldexp(mixed, exponent)
    if np.any((result == 0) & (mixed != 0) & ~sensitive):
        raise ValueError("Interpolated impedance component underflowed to zero")
    for i in np.flatnonzero(sensitive):
        result[i] = _precise_blend(
            float(low[i]), float(x[i]), float(high[i]), float(left[i]), float(right[i])
        )
    return result


def interpolate_impedance(
    measurement: ImpedanceMeasurement, frequency_hz: Samples
) -> NDArray[np.complex128]:
    """Evaluate measured Z in ohms at positive Hz values in caller order.

    Interpolate real and imaginary parts linearly in log frequency, preserving
    exact source coordinates. Reject any extrapolation or missing phase.
    """
    if not isinstance(measurement, ImpedanceMeasurement):
        raise TypeError("Expected an ImpedanceMeasurement")
    targets = evaluation_frequencies(frequency_hz)
    source = measurement.frequency_hz
    outside = (targets < source[0]) | (targets > source[-1])
    if outside.any():
        index = int(np.argmax(outside))
        raise ValueError(
            f"frequency_hz[{index}] = {targets[index]} Hz outside measured range "
            f"[{source[0]}, {source[-1]}] Hz. Extrapolation is unsupported."
        )

    values = measured_impedance(measurement)
    upper = np.searchsorted(source, targets)
    result = values[upper]
    between = source[upper] != targets
    if not between.any():
        return result

    # The explicit range check and exact-match branch guarantee two neighbors.
    hi = upper[between]
    lo = hi - 1
    x = targets[between]
    low, high = source[lo], source[hi]
    before = _log_distance(low, x)
    after = _log_distance(x, high)
    nearer_left = before <= after
    weight = np.minimum(before, after) / (before + after)
    left, right = values[lo], values[hi]
    result.real[between] = _blend(
        left.real, right.real, nearer_left, weight, low, x, high
    )
    result.imag[between] = _blend(
        left.imag, right.imag, nearer_left, weight, low, x, high
    )
    return result
