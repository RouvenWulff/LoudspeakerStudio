"""Rigid rectangular cavity. Coordinates and lengths in metres, peak spatial basis."""

from dataclasses import dataclass
from enum import StrEnum
from fractions import Fraction
from functools import lru_cache
from math import cos, floor, fsum, hypot, isfinite, lcm, pi, prod, sqrt

import numpy as np
from numpy.typing import NDArray
from scipy.special import j1  # type: ignore[import-untyped]

from loudspeakerstudio.models.ports import SOUND_SPEED

Vector = tuple[float, float, float]
Order = tuple[int, int, int]


class Family(StrEnum):
    AXIAL = "Axial"
    TANGENTIAL = "Tangential"
    OBLIQUE = "Oblique"


_FAMILIES = tuple(Family)


@dataclass(frozen=True, order=True, slots=True)
class Mode:
    hz: float
    order: Order

    @property
    def family(self) -> Family:
        return _FAMILIES[2 - self.order.count(0)]


def _weights(lengths: Vector) -> tuple[Order, int]:
    """Integer coefficients of squared spatial frequency on a common scale."""
    a, b, c = (1 / Fraction(str(x)) ** 2 for x in lengths)
    scale = lcm(a.denominator, b.denominator, c.denominator)
    return (int(a * scale), int(b * scale), int(c * scale)), scale


def _root(weights: Order, order: Order) -> int:
    a, b, c = weights
    i, j, k = order
    return a * i * i + b * j * j + c * k * k


@lru_cache(maxsize=24)
def modes(
    lengths: Vector, ceiling: float, speed: float = SOUND_SPEED
) -> tuple[Mode, ...]:
    """Enumerate all non-static orders, including every member of repeated roots."""
    if len(lengths) != 3 or not all(
        isfinite(x) and x > 0 for x in (*lengths, ceiling, speed)
    ):
        raise ValueError("Positive finite lengths, frequency and sound speed required.")
    limits = [2 * ceiling * x / speed for x in lengths]
    error = "Too many modes. Reduce the upper frequency."
    if max(limits) > 4096:
        raise ValueError(error)
    ranges = [range(floor(n + 1e-10) + 1) for n in limits]
    if prod(map(len, ranges)) > 50000:
        raise ValueError(error)
    # Form each squared frequency once from the same decimal input
    # convention as the equality test. Independently rounded axes can
    # all miss an exact cutoff in the same direction.
    weights, scale = _weights(lengths)
    factor = Fraction(str(speed)) ** 2 / (4 * scale)
    num, den = factor.numerator, factor.denominator
    frequencies: dict[int, float] = {}
    result: list[Mode] = []
    xs, ys, zs = (
        [weight * n * n for n in axis]
        for weight, axis in zip(weights, ranges, strict=True)
    )
    for i, x in enumerate(xs):
        for j, y in enumerate(ys):
            xy = x + y
            for k, z in enumerate(zs):
                key = xy + z
                if not key:
                    continue
                if key not in frequencies:
                    frequencies[key] = sqrt(key * num / den)
                hz = frequencies[key]
                # For fixed i and j, frequency cannot decrease with k.
                # Compare the same rounded root, including the boundary.
                if hz > ceiling:
                    break
                result.append(Mode(hz, (i, j, k)))
                if len(result) > 4096:
                    raise ValueError(error)
    # Stable sorting retains lexicographic order at repeated roots.
    result.sort(key=lambda mode: mode.hz)
    return tuple(result)


@lru_cache(maxsize=96)
def _basis(n: int) -> NDArray[np.float64]:
    return np.cos(np.linspace(0, n * pi, max(257, n * 12 + 1)))


def section(order: Order, axes: Order, position: float) -> NDArray[np.float64]:
    """Sample a slice at a fraction of the normal dimension, without renormalizing."""
    u, v, t = axes
    if (
        not 0 <= position <= 1
        or sorted(axes) != [0, 1, 2]
        or min(order) < 0
        or max(order) > 256
    ):
        raise ValueError("Invalid slice or order above the display resolution.")
    return np.outer(_basis(order[v]), _basis(order[u])) * cos(order[t] * pi * position)


@dataclass(frozen=True)
class Aperture:
    center: Vector
    axes: Order
    width: float = 0
    height: float = 0
    circular: bool = True

    def mean(self, lengths: Vector, order: Order) -> float:
        """Signed area mean for uniform normal motion. Zero extent means point."""
        u, v, _ = self.axes
        if (
            sorted(self.axes) != [0, 1, 2]
            or min(order) < 0
            or self.circular
            and self.width != self.height
        ):
            raise ValueError("Invalid aperture or mode.")
        if (
            not all(
                isfinite(x) for x in (*lengths, *self.center, self.width, self.height)
            )
            or min(lengths) <= 0
            or min(self.width, self.height) < 0
            or bool(self.width) != bool(self.height)
        ):
            raise ValueError("Invalid aperture dimensions.")
        for axis, length in enumerate(lengths):
            radius = (self.width if axis == u else self.height if axis == v else 0) / 2
            if not radius - 1e-12 <= self.center[axis] <= length - radius + 1e-12:
                raise ValueError("Aperture outside the clear chamber.")
        wave = [pi * n / length for n, length in zip(order, lengths, strict=True)]
        value = prod(cos(k * x) for k, x in zip(wave, self.center, strict=True))
        if self.circular:
            arg = hypot(wave[u], wave[v]) * self.width / 2
            return value * float(2 * j1(arg) / arg) if arg else value
        return value * float(
            np.sinc(wave[u] * self.width / (2 * pi))
            * np.sinc(wave[v] * self.height / (2 * pi))
        )


def pair_weight(
    lengths: Vector,
    mode: Mode,
    source: Aperture,
    receiver: Aperture,
    speed: float = SOUND_SPEED,
) -> float:
    """Dimensionless source–receiver projection for one complete rigid eigenspace.

    The displayed basis has peak one. Each nonconstant cosine has volume
    mean square 1/2, so the two volume-normalized factors give 2 per axis.
    No modal denominator, source strength, loading or loss is included.
    """
    roots = modes(lengths, mode.hz, speed)
    if mode not in roots:
        raise ValueError("Selected mode does not belong to this chamber.")
    # Distinct exact roots can also round to the same binary64 frequency.
    weights, _ = _weights(lengths)
    key = _root(weights, mode.order)
    return fsum(
        2 ** (3 - root.order.count(0))
        * source.mean(lengths, root.order)
        * receiver.mean(lengths, root.order)
        for root in roots
        if _root(weights, root.order) == key
    )
