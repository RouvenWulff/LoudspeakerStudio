"""Compensated residuals of the original complex branch equations."""

import numpy as np
from numpy.typing import NDArray

type Real = NDArray[np.float64]
type Complex = NDArray[np.complex128]


def _split(x: Real) -> tuple[Real, Real]:
    # Dekker split for a 53-bit significand. Extreme inputs outside the
    # supported arithmetic range are rejected by the caller.
    scaled = (2**27 + 1) * x
    high = scaled - (scaled - x)
    return high, x - high


def _product(a: Real, b: Real) -> tuple[Real, Real]:
    """Product and its roundoff, without requiring hardware FMA."""
    x = a * b
    ah, al = _split(a)
    bh, bl = _split(b)
    return x, (((ah * bh - x) + ah * bl) + al * bh) + al * bl


def _defect(drop: Real, first: tuple[Real, Real], second: tuple[Real, Real]) -> Real:
    """Subtract two products, retaining the tails through cancellation."""
    a, da = first
    b, db = second
    total = a + b
    part = total - a
    tail = (a - (total - part)) + (b - part)
    return (drop - total) - (tail + (da + db))


def voltage_tail(positive: Complex, negative: Complex, drop: Complex) -> Complex:
    """TwoSum remainder of the reported potential difference."""
    part = drop - positive
    return (positive - (drop - part)) + (-negative - part)


def current_defect(
    z: Complex, current: Complex, drop: Complex, tail: Complex
) -> Complex:
    """Estimate (V+ − V− − Z I) / Z including product and subtraction errors."""
    defect = np.empty_like(z)
    defect.real = _defect(
        drop.real, _product(z.real, current.real), _product(-z.imag, current.imag)
    )
    defect.imag = _defect(
        drop.imag, _product(z.real, current.imag), _product(z.imag, current.real)
    )
    return (defect + tail) / z
