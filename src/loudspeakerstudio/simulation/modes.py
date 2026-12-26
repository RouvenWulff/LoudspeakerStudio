"""Rigid rectangular cavity. Coordinates and lengths in metres, peak spatial basis."""

from dataclasses import dataclass
from enum import StrEnum
from functools import lru_cache
from itertools import product
from math import cos, floor, fsum, hypot, isfinite, pi, prod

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


@dataclass(frozen=True, order=True, slots=True)
class Mode:
    hz: float
    order: Order

    @property
    def family(self) -> Family:
        return tuple(Family)[2 - self.order.count(0)]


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
    result = []
    w, h, d = lengths
    for i, j, k in product(*ranges):
        hz = speed / 2 * hypot(i / w, j / h, k / d)
        if 0 < hz <= ceiling:
            result.append(Mode(hz, (i, j, k)))
            if len(result) > 4096:
                raise ValueError(error)
    return tuple(sorted(result))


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
    # Use the computed frequencies, never rounded labels or filtered rows.
    return fsum(
        2 ** (3 - root.order.count(0))
        * source.mean(lengths, root.order)
        * receiver.mean(lengths, root.order)
        for root in roots
        if root.hz == mode.hz
    )
