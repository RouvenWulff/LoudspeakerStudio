"""Coupled vent and cavity load. See docs/science/bass-reflex.md."""

from dataclasses import dataclass
from functools import lru_cache
from math import isfinite, pi, sqrt, tau

import numpy as np

from loudspeakerstudio.models.ports import AIR_DENSITY, quantity

from .enclosure_grid import GRID, Complex, Real
from .voice_coil import Coil


@dataclass(frozen=True, slots=True)
class Vent:
    """Resolved parallel array. No physical dimensions are recalculated here."""

    fb_hz: float
    total_area_m2: float
    count: int
    ql: float | None = 7
    qa: float | None = None
    qp: float | None = None

    def __post_init__(self) -> None:
        if type(self.count) is not int or self.count < 1:
            raise ValueError("Invalid port count.")
        if not all(isfinite(x) and x > 0 for x in (self.fb_hz, self.total_area_m2)):
            raise ValueError("Invalid port geometry.")
        for q in (self.ql, self.qa, self.qp):
            quantity(q)


@dataclass(frozen=True, slots=True, eq=False)
class Contributions:
    vent: Vent
    driver_pressure: Complex
    port_pressure: Complex
    port_flow: Complex
    flow_each: Complex
    speed_peak: Real
    resonances: tuple[tuple[float, float], ...]
    excursion_dip_hz: float | None
    port_peak_hz: float | None
    speed_peak_hz: float | None


@dataclass(frozen=True, slots=True, eq=False)
class _State:
    cone: Complex
    port: Complex
    total: Complex
    z: Complex
    # d/d ln(f), before division by the coupled determinant.
    dcone: Complex
    dport: Complex
    dtotal: Complex
    dz: Complex
    determinant: Complex
    log_slope: Complex

    def slopes(self) -> tuple[Real, ...]:
        # Avoid dividing by the cone motion at its ideal null.
        x = ((self.dcone - self.cone * self.log_slope) * self.cone.conj()).real
        speed = (self.dport / self.port - self.log_slope).real + 1
        return (
            (self.dz / self.z).real,
            x,
            speed,
            speed + 1,
            (self.dtotal / self.total - self.log_slope).real + 2,
        )


def acoustic_terms(
    s: Complex,
    wb: float | Real,
    leak: float | Real,
    absorption: float | Real,
    resistance: float | Real,
) -> tuple[Complex, Complex, Complex, Complex, Complex, Complex]:
    """Common cone, port and coherent numerators for evaluation and tuning."""
    b = s * absorption + 1
    r = s + resistance
    y = s + b * leak
    total = r * y
    port = b * -(wb**2)
    return b, r, y, total, port, total - port


@dataclass(frozen=True, slots=True)
class Network:
    ws: float
    dm: float
    de: float
    coil: Coil
    stiffness: float
    wb: float
    leak: float
    absorption: float
    resistance: float
    feed_resistance: float = 0
    feed_rate: float = 0

    def evaluate(self, hz: Real) -> _State:
        """Eliminate rear pressure without division by the Helmholtz zero."""
        s: Complex = np.asarray(1j * tau * hz, dtype=np.complex128)
        a = (
            self.coil.amplitude
            / self.coil.re
            * (s / (tau * 1000)) ** self.coil.exponent
        )
        da = self.coil.exponent * a - self.feed_rate / s
        a += self.feed_resistance + self.feed_rate / s
        b, r, y, total, port, cone = acoustic_terms(
            s, self.wb, self.leak, self.absorption, self.resistance
        )
        free = s * s + self.dm * s + self.ws**2
        load = self.stiffness * s * r * b
        h = free * cone + load
        g = (1 + a) * h + self.de * s * cone
        db = s * self.absorption
        dt = s * y + r * (s + self.leak * db)
        dp = db * -(self.wb**2)
        dc = dt - dp
        dh = (
            (2 * s + self.dm) * s * cone
            + free * dc
            + load
            + self.stiffness * s * (s * b + r * db)
        )
        dg = da * h + (1 + a) * dh + self.de * s * (cone + dc)
        z = g / h
        return _State(cone, port, total, z, dc, dp, dt, (dg - z * dh) / h, g, dg / g)

    def markers(
        self,
    ) -> tuple[list[float], tuple[float | None, ...], list[float], list[float]]:
        """Bracket extrema independently of plot samples. Keep only isolated dips."""
        from scipy.optimize import brentq  # type: ignore[import-untyped]

        fb = self.wb / tau
        start = min(1.0, fb, self.ws / tau) * 1e-4
        scan = np.unique(
            np.r_[
                np.geomspace(start, 10.0, 257),
                GRID,
                min(1000.0, fb),
                min(1000.0, self.ws / tau),
            ]
        )
        slopes = self.evaluate(scan).slopes()

        # The bracket checks and Brent iterations revisit scalar endpoints.
        # Keep scalar rounding separate from the vector scan. Never share
        # these values with a different network or a later marker search.
        @lru_cache(maxsize=32)
        def point(f: float) -> _State:
            return self.evaluate(np.asarray(f))

        extra = [fb]
        extrema = []
        for j, values in enumerate(slopes):
            roots: list[float] = []

            def slope(f: float) -> float:
                return float(point(f).slopes()[j])

            for i in np.flatnonzero(np.signbit(values[:-1]) != np.signbit(values[1:])):
                lo, hi = float(scan[i]), float(scan[i + 1])
                if hi < 10 and j != 4:
                    continue
                left, right = slope(lo), slope(hi)
                if left * right > 0:
                    continue
                root = float(brentq(slope, lo, hi, xtol=1e-13))
                if (10 < root < 1000 or j == 4) and (not roots or root != roots[-1]):
                    roots.append(root)
                    extra.append(root)
            extrema.append(roots)
        # First upward crossing of the ideal mass-controlled reference.
        bounds = [start, *extrema[4], 1000.0]
        cutoffs = []
        for loss in (3, 6, 10):
            level = 10 ** (-loss / 20)

            def error(f: float) -> float:
                m = point(f)
                return (tau * f) ** 2 * float(abs(m.total / m.determinant)) - level

            crossing = next(
                (
                    float(brentq(error, lo, hi, xtol=1e-13))
                    for lo, hi in zip(bounds, bounds[1:], strict=False)
                    if error(lo) < 0 <= error(hi)
                ),
                None,
            )
            cutoffs.append(crossing)
            if crossing is not None:
                extra.append(crossing)
        return extra, tuple(cutoffs), extrema[0], extrema[1]


def _unique_maximum(hz: Real, values: Real) -> float | None:
    i = np.flatnonzero(values == np.max(values))
    return float(hz[i[0]]) if len(i) == 1 else None


@dataclass(frozen=True, slots=True, eq=False)
class VentedTransfer:
    hz: Real
    cutoffs: tuple[float | None, ...]
    impedance: Complex
    flow: Complex
    pressure: Complex
    delay: Real
    vent: Vent
    port_flow: Complex
    resonances: tuple[tuple[float, float], ...]
    dip: float | None

    def scale(self, voltage: float) -> Contributions:
        flow = self.port_flow * voltage
        each = flow / self.vent.count
        speed = sqrt(2) * np.abs(flow) / self.vent.total_area_m2
        radiation = 1j * AIR_DENSITY * self.hz
        driver = radiation * self.flow * voltage
        port = radiation * flow
        for array in (flow, each, speed, driver, port):
            if not np.isfinite(array).all():
                raise ValueError("Non-finite vent response.")
            array.flags.writeable = False
        return Contributions(
            self.vent,
            driver,
            port,
            flow,
            each,
            speed,
            self.resonances,
            self.dip,
            _unique_maximum(self.hz, np.abs(port)),
            _unique_maximum(self.hz, speed),
        )


def _turns(hz: Real, values: Real, roots: list[float], peak: bool) -> list[int]:
    """Discard unresolved ripples and endpoints, including coincident roots."""
    result = []
    for f in roots:
        i = int(np.searchsorted(hz, f))
        if not 0 < i < len(hz) - 1:
            continue
        left, right = values[i - 1], values[i + 1]
        if values[i] > max(left, right) if peak else values[i] < min(left, right):
            result.append(i)
    return result


def network_for(
    vent: Vent,
    ws: float,
    dm: float,
    de: float,
    coil: Coil,
    alpha: float,
    feed_resistance: float,
    feed_rate: float = 0,
) -> Network:
    """Shared coupled system for response and manufacturing candidates."""
    wb = tau * vent.fb_hz
    return Network(
        ws,
        dm,
        de,
        coil,
        ws**2 * alpha,
        wb,
        wb / vent.ql if vent.ql else 0,
        1 / (wb * vent.qa) if vent.qa else 0,
        wb / vent.qp if vent.qp else 0,
        feed_resistance,
        feed_rate,
    )


@lru_cache(maxsize=8)
def vented_transfer(
    vent: Vent,
    ws: float,
    dm: float,
    de: float,
    coil: Coil,
    alpha: float,
    series: int,
    parallel: int,
    gain: float,
    feed_resistance: float = 0,
    feed_rate: float = 0,
) -> VentedTransfer:
    network = network_for(vent, ws, dm, de, coil, alpha, feed_resistance, feed_rate)
    extra, cutoffs, z_roots, x_roots = network.markers()
    hz = np.unique(np.concatenate((GRID, [f for f in extra if 10 <= f <= 1000])))
    m = network.evaluate(hz)
    s = 1j * tau * hz
    factor = parallel * gain * s / m.determinant
    flow = factor * m.cone
    port_flow = factor * m.port
    # Factored coherent sum, including the small residual below tuning.
    pressure = AIR_DENSITY * s / (2 * pi) * factor * m.total
    delay = (m.log_slope - m.dtotal / m.total).imag / (tau * hz)
    impedance = (coil.re * series / parallel) * m.z
    magnitude = np.abs(impedance)
    peaks = _turns(hz, magnitude, z_roots, True)
    valleys = _turns(hz, magnitude, z_roots, False)
    turns: tuple[tuple[float, float], ...] = ()
    if len(peaks) == 2:
        between = [i for i in valleys if peaks[0] < i < peaks[1]]
        if len(between) == 1:
            turns = tuple(
                (float(hz[i]), float(magnitude[i]))
                for i in (peaks[0], between[0], peaks[1])
            )
    dips = _turns(hz, np.abs(flow / s), x_roots, False)
    dip = float(hz[dips[0]]) if len(dips) == 1 else None
    for a in (hz, impedance, flow, pressure, delay, port_flow):
        a.flags.writeable = False
    return VentedTransfer(
        hz, cutoffs, impedance, flow, pressure, delay, vent, port_flow, turns, dip
    )
