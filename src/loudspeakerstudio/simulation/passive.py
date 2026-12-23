"""Passive diaphragm system. RMS phasors and outward velocities.

See docs/science/passive-radiator.md for the common pressure elimination.
"""

from dataclasses import dataclass, replace
from functools import lru_cache
from math import isfinite, sqrt, tau

import numpy as np

from loudspeakerstudio.models.drivers import ThieleSmallParameters
from loudspeakerstudio.models.ports import AIR_DENSITY

from .closed_box import Drive, Prediction, Spectrum
from .driver_parameters import BULK, NAMES, resolve
from .enclosure_grid import GRID, Complex, Real
from .voice_coil import Coil, select_coil


@dataclass(frozen=True, slots=True)
class Diaphragm:
    mass: float
    compliance: float
    area: float
    resistance: float | None
    xmax: float | None = None
    xmech: float | None = None

    def __post_init__(self) -> None:
        for x in (
            self.mass,
            self.compliance,
            self.area,
            self.resistance,
        ):
            if x is not None and (x <= 0 or not isfinite(x)):
                raise ValueError("Check passive radiator parameters.")

        for limit in (self.xmax, self.xmech):
            if limit is not None and (limit < 0 or not isfinite(limit)):
                raise ValueError("Check passive radiator travel limits.")

    @property
    def fs(self) -> float:
        return 1 / (tau * sqrt(self.mass * self.compliance))


@dataclass(frozen=True, slots=True)
class Load:
    unit: Diaphragm
    count: int
    ql: float | None = None
    qa: float | None = None

    def __post_init__(self) -> None:
        if type(self.count) is not int or not 1 <= self.count <= 512:
            raise ValueError("Check passive radiator quantity.")
        for q in (self.ql, self.qa):
            if q is not None and (not isfinite(q) or q <= 0):
                raise ValueError("Check passive radiator losses.")

    def fb(self, volume: float) -> float:
        stiffness = (
            1 / self.unit.compliance + self.count * BULK * self.unit.area**2 / volume
        )
        return sqrt(stiffness / self.unit.mass) / tau


@dataclass(frozen=True, eq=False, slots=True)
class PassiveResult:
    load: Load
    internal: Complex
    driver_pressure: Complex
    passive_pressure: Complex
    velocity: Complex
    peak: Real
    peaks: tuple[float, ...]
    dips: tuple[float, ...]


@dataclass(frozen=True, slots=True)
class _Motor:
    area: float
    mass: float
    stiffness: float
    resistance: float
    bl: float
    coil: Coil
    drive: Drive

    @property
    def reference(self) -> float:
        return (
            AIR_DENSITY
            * self.area
            * self.bl
            * self.drive.parallel
            * self.drive.voltage_rms_v
            / (tau * self.mass * self.coil.re)
        )

    def solve(
        self, f: Real, load: Load
    ) -> tuple[Complex, Complex, Complex, Complex, Real, Complex]:
        """Solve current, motion, pressures and group delay."""
        d = self.drive
        n = d.series * d.parallel
        s = np.asarray(1j * tau * f, dtype=np.complex128)
        cap = d.capacitor
        xc = 1 / (s * cap.farads) if cap.enabled and cap.farads else np.zeros_like(s)
        ratio = d.parallel / d.series
        extra = self.coil.amplitude * (s / (tau * 1000)) ** self.coil.exponent
        ze = (
            self.coil.re
            + extra
            + ratio * (d.resistance_ohm + (cap.esr if cap.enabled else 0) + xc)
        )
        dze = (self.coil.exponent * extra - ratio * xc) / s
        zm = self.resistance + self.mass * s + self.stiffness / s
        dzm = self.mass - self.stiffness / s**2
        cb = d.volume_m3 / BULK
        omega = tau * load.fb(d.volume_m3)
        relaxation = 1 / (omega * load.qa) if load.qa else 0.0
        air = cb * s / (1 + s * relaxation) + (cb * omega / load.ql if load.ql else 0.0)
        dair = cb / (1 + s * relaxation) ** 2
        # Multiply the cavity equation by the per-unit mechanical impedance.
        # This also handles a true pressure zero without dividing by zero.
        u = load.unit
        zr = u.mass * s + 1 / (u.compliance * s) + (u.resistance or 0.0)
        if u.resistance is None:
            zr[f == u.fs] = 0
        dzr = u.mass - 1 / (u.compliance * s**2)
        y = air * zr + load.count * u.area**2
        dy = dair * zr + air * dzr
        h = zm * y + n * self.area**2 * zr
        det = ze * h + self.bl**2 * y
        if np.any(
            abs(det) <= 128 * np.finfo(float).eps * (abs(ze * h) + abs(self.bl**2 * y))
        ):
            raise ValueError("Unresolved coupled resonance.")
        factor = self.bl * d.voltage_rms_v / d.series / det
        internal = -n * self.area * factor * zr
        speed = -n * self.area * factor * u.area
        velocity = y * factor
        current = ratio * d.voltage_rms_v * h / det
        dh = dzm * y + zm * dy + n * self.area**2 * dzr
        deriv = dze * h + ze * dh + self.bl**2 * dy
        valid = zr != 0
        delay = np.full_like(f, np.nan, dtype=np.float64)
        delay[valid] = ((deriv / det - dair / air)[valid] - dzr[valid] / zr[valid]).real
        pressure = -AIR_DENSITY * s * air * internal / tau
        return (
            np.asarray(current, dtype=np.complex128),
            np.asarray(velocity, dtype=np.complex128),
            np.asarray(internal, dtype=np.complex128),
            np.asarray(pressure, dtype=np.complex128),
            delay,
            np.asarray(speed, dtype=np.complex128),
        )


def _turns(y: Real) -> np.ndarray[tuple[int], np.dtype[np.intp]]:
    return np.flatnonzero((y[1:-1] > y[:-2]) & (y[1:-1] >= y[2:])) + 1


def _grid(m: _Motor, load: Load) -> tuple[Real, tuple[float | None, ...]]:
    from scipy.optimize import brentq  # type: ignore[import-untyped]

    special = np.array([load.fb(m.drive.volume_m3), load.unit.fs])
    f = np.unique(np.r_[GRID, special[(special >= 10) & (special <= 1000)]])
    _, _, _, p, _, _ = m.solve(f, load)
    cuts: list[float | None] = []
    # Last upward crossing after any intervening notches. Never bridge a zero.
    for loss in (3, 6, 10):
        target = m.reference * 10 ** (-loss / 20)
        level = abs(p) - target
        up = np.flatnonzero(
            (level[:-1] < 0) & (level[1:] >= 0) & (f[1:] > load.unit.fs)
        )
        if not len(up):
            cuts.append(None)
            continue
        j = up[-1]

        def error(x: float) -> float:
            return float(abs(m.solve(np.array([x]), load)[3][0]) - target)

        cuts.append(float(brentq(error, f[j], f[j + 1])))
    return np.unique(np.r_[f, [v for v in cuts if v is not None]]), tuple(cuts)


def _spectrum(m: _Motor, load: Load) -> Spectrum:
    f, cuts = _grid(m, load)
    current, v, p, out, delay, speed = m.solve(f, load)
    d = m.drive
    s = np.asarray(1j * tau * f, dtype=np.complex128)
    z = d.voltage_rms_v / current
    flow = d.parallel * d.series * m.area * v
    dr = AIR_DENSITY * s * flow / tau
    travel = np.asarray(sqrt(2) * abs(speed / s), dtype=np.float64)
    pr = AIR_DENSITY * s * load.count * load.unit.area * speed / tau
    if not np.allclose(out, dr + pr, rtol=1e-8, atol=1e-12):
        raise ValueError("Unresolved acoustic cancellation.")
    displacement = v / s
    peak = np.asarray(sqrt(2) * abs(displacement), dtype=np.float64)
    level = np.full_like(f, np.nan)
    valid = abs(out) > 0
    level[valid] = 20 * np.log10(abs(out[valid]) / 20e-6)
    magnitude = np.asarray(abs(z), dtype=np.float64)
    idx = int(np.argmin(magnitude))
    result = PassiveResult(
        load,
        p,
        dr,
        pr,
        speed,
        travel,
        tuple(map(float, f[_turns(magnitude)])),
        tuple(map(float, f[_turns(-peak)])),
    )
    branch = current / d.parallel
    transfer = out / d.voltage_rms_v
    for arr in (
        f,
        z,
        current,
        branch,
        flow,
        v,
        displacement,
        out,
        transfer,
        peak,
        p,
        dr,
        pr,
        speed,
        travel,
    ):
        if not np.isfinite(arr).all():
            raise ValueError("Non-finite passive radiator response.")
        arr.flags.writeable = False
    for samples in (delay, level):
        if not np.isfinite(samples[valid]).all():
            raise ValueError("Unresolved passive radiator response.")
        samples.flags.writeable = False
    return Spectrum(
        f,
        z,
        current,
        branch,
        flow,
        v,
        displacement,
        out,
        transfer,
        level,
        peak,
        delay,
        float(magnitude[idx]),
        float(f[idx]),
        float(f[np.argmax(magnitude)]),
        cuts,
        passive=result,
    )


def _motor(t: ThieleSmallParameters, d: Drive) -> _Motor:
    if not (t.sd_m2 and t.mms_kg and t.cms_m_per_n and t.rms_kg_per_s and t.bl_n_per_a):
        raise ValueError("Complete active driver mechanical parameters and Sd.")
    return _Motor(
        float(t.sd_m2),
        float(t.mms_kg),
        1 / float(t.cms_m_per_n),
        float(t.rms_kg_per_s),
        float(t.bl_n_per_a),
        select_coil(t),
        d,
    )


@lru_cache(maxsize=8)
def passive_response(t: ThieleSmallParameters, d: Drive, load: Load) -> Prediction:
    """One common chamber with independent mechanical branches."""
    driver = resolve(t)
    if driver.missing or "qts" in driver.conflicts:
        return Prediction(
            driver,
            d,
            issue="Check active driver · "
            + ", ".join(NAMES[k] for k in driver.missing or ("qts",)),
        )
    try:
        with np.errstate(all="raise"):
            motor = _motor(driver.parameters, d)
            return Prediction(
                driver, d, coil=motor.coil, spectrum=_spectrum(motor, load)
            )
    except ArithmeticError as exc:
        raise ValueError("Passive radiator response outside numerical range.") from exc


def balanced_mass(
    p: Prediction, original: float, xmax: float | None, xmech: float | None
) -> float | None:
    """Search common added mass at the actual available volume. Return kg each."""
    spectrum = p.spectrum
    t = p.driver.parameters
    if not spectrum or not spectrum.passive or not t.fs_hz:
        return None
    load = spectrum.passive.load
    u = load.unit
    if u.resistance is None or 0 in (u.xmax, u.xmech, xmax, xmech):
        return None
    count = load.count
    motor = _motor(t, p.drive)
    fs = float(t.fs_hz)
    stiffness = 1 / u.compliance + count * BULK * u.area**2 / p.drive.volume_m3
    top = sqrt(stiffness / original) / tau
    bottom = max(10.0, min(0.45 * fs, top))
    if top < bottom or bottom > 1000:
        return None
    best = float("inf")
    mass = None
    with np.errstate(all="raise"):
        for hz in np.geomspace(bottom, min(top, 1000.0), 33):
            total = (
                original
                if hz == top
                else max(original, float(stiffness / (tau * hz) ** 2))
            )
            unit = replace(u, mass=total)
            test = replace(load, unit=unit)
            f = np.unique(np.r_[GRID[::2], hz, unit.fs])
            f = f[(f >= 10) & (f <= 1000)]
            _, v, _, pressure, _, speed = motor.solve(f, test)
            level = 20 * np.log10(abs(pressure) / motor.reference)
            band = (f >= max(10, 0.55 * fs)) & (f <= min(1000, 4 * fs))
            if not band.any():
                return None
            wanted = -10 * np.log10(1 + (fs / f[band]) ** 8)
            loss = float(np.mean((level[band] - wanted) ** 2))
            loss += max(0.0, float(level.max())) ** 2
            for speed, linear, mechanical in (
                (v, xmax, xmech),
                (speed, u.xmax, u.xmech),
            ):
                travel = float(np.max(sqrt(2) * abs(speed) / (tau * f)))
                for limit in (linear, mechanical):
                    if limit:
                        loss += max(0.0, 20 * np.log10(travel / limit)) ** 2
            if loss < best:
                best = loss
                mass = total - original
    return mass
