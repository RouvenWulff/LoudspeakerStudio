"""Frequency locations only. No driver loading, measured damping or modal gain."""

from dataclasses import dataclass
from functools import lru_cache
from math import isfinite, pi

import numpy as np
from numpy.typing import NDArray
from scipy.special import jnp_zeros  # type: ignore[import-untyped]

from loudspeakerstudio.models.ports import SOUND_SPEED, Ends, Port, Shape

from .modes import Family, modes

type Samples = NDArray[np.float64]
GROUPS = ("Height", "Width", "Depth", "Tangential", "Oblique", "Port")
DISPLAY_Q = 20.0


@dataclass(frozen=True)
class Band:
    group: str
    hz: tuple[float, ...]
    note: str = ""
    cutoff_hz: float = float("inf")


@lru_cache(maxsize=32)
def cabinet_bands(lengths: tuple[float, float, float], limit: int) -> tuple[Band, ...]:
    groups: dict[str, list[float]] = {}
    for m in modes(lengths, limit):
        family = m.family
        name = (
            ("Width", "Height", "Depth")[m.order.index(max(m.order))]
            if family == Family.AXIAL
            else family.value
        )
        groups.setdefault(name, []).append(m.hz)
    return tuple(Band(name, tuple(groups[name])) for name in GROUPS if name in groups)


def end_ratio(x: Samples, flanged: bool) -> Samples:
    """Isolated circular outlet phase correction L/a, Silva et al., Table 1."""
    eta, b1, b2, b3, b4 = (
        (0.8216, 0.244, 0.723, -0.0198, 0.00366)
        if flanged
        else (0.6133, 0.0599, 0.238, -0.0153, 0.00150)
    )
    y = x * x
    return eta * (1 + b1 * y) / (1 + y * (b2 + y * (b3 + y * b4)))


@lru_cache(maxsize=1)
def first_transverse() -> float:
    return float(jnp_zeros(1, 1)[0])


@lru_cache(maxsize=48)
def duct_band(port: Port, length: float, limit: int) -> Band:
    """Plane-wave round-trip phase roots below first rigid transverse cut-on."""
    if not isfinite(length) or length <= 0 or not 1 <= limit <= 20000:
        raise ValueError("Check physical port length and frequency limit.")
    radius = (port.diameter_m or 0) / 2
    if port.shape == Shape.ROUND and radius:
        cutoff = first_transverse() * SOUND_SPEED / (2 * pi * radius)
    elif port.shape == Shape.RECT and port.width_m and port.height_m:
        cutoff = SOUND_SPEED / (2 * max(port.width_m, port.height_m))
    else:
        raise ValueError("Specify the clear port cross section.")
    corrected = port.shape == Shape.ROUND and port.ends != Ends.MANUAL

    def phase(f: Samples) -> Samples:
        k = f * (2 * pi / SOUND_SPEED)
        if not corrected:
            return k * length
        x = k * radius
        ends = end_ratio(x, port.ends != Ends.FREE) + end_ratio(
            x, port.ends == Ends.BAFFLED
        )
        return k * length + x * ends

    upper = min(float(limit), cutoff)
    n = int(phase(np.array([upper]))[0] / pi + 1e-12)
    if n > 4096:
        raise ValueError("Too many duct orders. Reduce upper frequency.")
    orders = np.arange(1, n + 1, dtype=float)
    if corrected and n:
        low = np.zeros_like(orders)
        # A fixed bracket per order keeps roots independent of the display limit.
        high = np.minimum(cutoff, orders * SOUND_SPEED / (2 * length))
        for _ in range(54):
            mid = (low + high) / 2
            below = phase(mid) < orders * pi
            low = np.where(below, mid, low)
            high = np.where(below, high, mid)
        frequencies = (low + high) / 2
    else:
        frequencies = orders * SOUND_SPEED / (2 * length)
    label = (
        f"Isolated circular ends · {port.ends.value}"
        if corrected
        else "Ideal open ends · no radiation correction"
    )
    valid = (frequencies < np.nextafter(cutoff, 0)) & (frequencies <= limit)
    return Band(
        "Port",
        tuple(map(float, frequencies[valid])),
        f"{label} · cut-on {cutoff:.0f} Hz",
        cutoff,
    )


def envelope(
    roots: tuple[float, ...], low: float, high: float
) -> tuple[Samples, Samples]:
    """Upper envelope of unit-peak band-pass magnitudes on a log axis."""
    centres = np.unique(roots)
    if (
        not 0 < low < high
        or not np.isfinite(high)
        or not centres.size
        or np.any(centres <= 0)
        or not np.isfinite(centres).all()
    ):
        raise ValueError("Positive finite frequencies required.")
    # Adjacent lobes intersect at their geometric mean. Retain every peak.
    boundaries = np.sqrt(centres[:-1] * centres[1:])
    f = np.unique(np.concatenate((np.geomspace(low, high, 3072), centres, boundaries)))
    nearest = centres[np.searchsorted(boundaries, f)]
    return f, 1 / np.hypot(1, DISPLAY_Q * (f / nearest - nearest / f))
