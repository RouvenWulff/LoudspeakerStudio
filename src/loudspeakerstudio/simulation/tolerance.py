"""Bounded passive-component experiments on complete frequency responses."""

from collections.abc import Iterator
from fractions import Fraction
from uuid import UUID

import numpy as np
from numpy.typing import NDArray

from loudspeakerstudio.models import Capacitor, Inductor, Resistor

type Passive = Resistor | Inductor | Capacitor
type Real = NDArray[np.float64]
type Complex = NDArray[np.complex128]


def principal(part: Passive) -> float:
    if isinstance(part, Resistor):
        return float(part.resistance_ohm)
    if isinstance(part, Inductor):
        return float(part.inductance_h)
    return float(part.capacitance_f)


def endpoints(part: Passive) -> tuple[float, float]:
    """Round only once, including at the limits of the model's float64 domain."""
    if part.tolerance_percent is None:
        raise ValueError("Specify a component tolerance.")
    radius = Fraction(float(part.tolerance_percent)) / 100
    value = Fraction(principal(part))
    return float(value * (1 - radius)), float(value * (1 + radius))


def varied_values(part: Passive, x: Real, low: float, high: float) -> Real:
    """Map feasible offsets to physical values with scalar endpoint rounding."""
    nominal = principal(part)
    radius = float(part.tolerance_percent or 0) / 100
    value = nominal * (1 + x * radius)
    if radius > 0.99:
        # Near -100%, forming 1 - h loses significant digits in float64.
        value = np.where(x < 0, low + (1 + x) * (nominal - low), value)
    # Protect against the last ulp of arithmetic on the physical value.
    value = np.where(x == -1, low, np.where(x == 1, high, value))
    return np.clip(value, low, high, out=value)


def standardized(seed: int, component: UUID, size: int, normal: bool) -> Real:
    """One reproducible stream per component, independent of order and nominal."""
    rng = np.random.Generator(np.random.PCG64([seed, component.int]))
    if not normal:
        return rng.uniform(-1.0, 1.0, size)
    # Rejection sampling retains the conditional density without point masses.
    result = np.empty(size)
    filled = 0
    while filled < size:
        trial = rng.standard_normal(size - filled)
        accepted = trial[np.abs(trial) <= 3] / 3
        result[filled : filled + accepted.size] = accepted
        filled += accepted.size
    return result


def stationary(left: Complex, center: Complex, right: Complex) -> Iterator[Real]:
    """Propose inner extrema for a single branch. Never publish fitted levels.

    At fixed frequency a single impedance change is a rank-one update.
    By linearity the complex sum is (a t + b)/(c t + d) in normalized
    tolerance t, also for a capacitor with a constant series resistance.
    Fit in homogeneous coordinates to avoid dividing by small pressures.
    The derivative of the squared modulus has a quadratic numerator.
    All candidate values are checked by fresh circuit solves.
    """
    scale = np.maximum.reduce([np.abs(x) for x in (left, center, right)])
    scale[scale == 0] = 1
    # Scale real and imaginary parts separately to avoid complex reciprocal
    # overflow for subnormal pressures.
    low, m, r = (x.real / scale + 1j * (x.imag / scale) for x in (left, center, right))
    d = r - low
    c = (m - r) + (m - low)
    b = m * d
    a = m * c + 2 * (r - m) * (m - low)
    # |a t + b|² = A t² + 2 B t + C and analogously for the denominator.
    aa, ab, bb = abs(a) ** 2, (a * b.conj()).real, abs(b) ** 2
    cc, cd, dd = abs(c) ** 2, (c * d.conj()).real, abs(d) ** 2
    x, y, z = aa * cd - ab * cc, aa * dd - bb * cc, ab * dd - bb * cd
    norm = np.maximum.reduce([abs(x), abs(y), abs(z)])
    norm[norm == 0] = 1
    x, y, z = x / norm, y / norm, z / norm
    disc = y * y - 4 * x * z
    q = -0.5 * (y + np.copysign(np.sqrt(np.maximum(0, disc)), y))
    for numerator, denominator in ((q, x), (z, q)):
        valid = (disc >= 0) & (abs(numerator) < abs(denominator)) & (numerator != 0)
        if valid.any():
            yield np.divide(numerator, denominator, out=np.zeros_like(q), where=valid)


def axis_null(left: Complex, center: Complex, right: Complex) -> NDArray[np.bool_]:
    """An exactly axial, ordered fractional response crosses zero between signs.

    Three distinct collinear samples determine a line, not a circle. Ordering
    excludes a pole between the endpoints. Avoid inferring nulls from a small
    near-axis component or a small residual after rounding a stationary point.
    """

    def crosses(a: Real, b: Real, c: Real) -> NDArray[np.bool_]:
        lower, upper = np.minimum(a, c), np.maximum(a, c)
        return (lower < 0) & (upper > 0) & (lower < b) & (b < upper)

    real = (left.imag == 0) & (center.imag == 0) & (right.imag == 0)
    imag = (left.real == 0) & (center.real == 0) & (right.real == 0)
    result: NDArray[np.bool_] = (real & crosses(left.real, center.real, right.real)) | (
        imag & crosses(left.imag, center.imag, right.imag)
    )
    return result


def central(samples: Real, coverage: int) -> tuple[Real, Real]:
    """Linear order statistics by frequency, with exact nulls left explicit."""
    if coverage == 100:
        return samples.min(axis=0), samples.max(axis=0)
    if coverage not in (50, 95):
        raise ValueError("Unsupported central interval.")
    tail = (100 - coverage) / 200
    # Quantile interpolation between infinity and a finite level is not
    # defined in dB. Mark those frequencies as gaps instead of inventing a floor.
    with np.errstate(invalid="ignore"):
        # Limit the temporary partition buffer to 64 frequency columns.
        pair = np.empty((2, samples.shape[1]))
        for start in range(0, samples.shape[1], 64):
            block = slice(start, start + 64)
            pair[:, block] = np.quantile(
                samples[:, block], [tail, 1 - tail], axis=0, method="linear"
            )
    return pair[0], pair[1]
