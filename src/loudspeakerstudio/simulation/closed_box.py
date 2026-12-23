"""Shared symmetric motor, sealed cavity and compact half-space pressure.

RMS phasors with exp(+jωt). See docs/science/closed-box.md.
"""

from dataclasses import dataclass
from functools import lru_cache
from math import isfinite, pi, sqrt, tau
from typing import TYPE_CHECKING

import numpy as np

from loudspeakerstudio.models.drivers import ThieleSmallParameters
from loudspeakerstudio.models.enclosure import Capacitor
from loudspeakerstudio.models.ports import AIR_DENSITY

if TYPE_CHECKING:
    from .passive import PassiveResult

from .bass_reflex import Contributions, Vent, VentedTransfer, vented_transfer
from .driver_parameters import BULK, NAMES, Resolution, effective_qts, resolve
from .enclosure_grid import GRID as _GRID
from .enclosure_grid import Complex as Complex
from .enclosure_grid import Real as Real
from .voice_coil import Coil, select_coil


@dataclass(frozen=True, slots=True)
class Drive:
    volume_m3: float
    voltage_rms_v: float = 2.83
    series: int = 1
    parallel: int = 1
    capacitor: Capacitor = Capacitor()
    resistance_ohm: float = 0.0

    def resistor_loss_w(self, current: Complex) -> Real:
        """Real loss in the common source resistance at RMS input current."""
        return np.asarray(self.resistance_ohm * abs(current) ** 2, dtype=np.float64)

    def feed(self, re: float) -> tuple[float, float]:
        """Coefficients of (Rs + Zc) / (Re S/P) = r + k/s for the entire array."""
        c = self.capacitor
        reference = re * self.series / self.parallel
        if not c.enabled or not c.farads:
            return self.resistance_ohm / reference, 0.0
        return (self.resistance_ohm + c.esr) / reference, 1 / (c.farads * reference)

    def __post_init__(self) -> None:
        if not isfinite(self.resistance_ohm) or self.resistance_ohm < 0:
            raise ValueError("Enter finite non-negative series resistance.")
        if self.capacitor.enabled and not self.capacitor.farads:
            raise ValueError("Enter series capacitance.")
        if not all(isfinite(x) and x > 0 for x in (self.volume_m3, self.voltage_rms_v)):
            raise ValueError("Enter positive finite volume and RMS voltage.")
        if any(type(x) is not int or x < 1 for x in (self.series, self.parallel)):
            raise ValueError("Choose positive integer branch counts.")


@dataclass(frozen=True, slots=True, eq=False)
class Spectrum:
    hz: Real
    impedance: Complex
    current: Complex
    driver_current: Complex
    volume_velocity: Complex
    velocity: Complex | None
    displacement: Complex | None
    pressure: Complex
    pressure_per_volt: Complex
    spl: Real
    excursion_peak: Real | None
    delay_s: Real
    zmin: float
    zmin_hz: float
    zmax_hz: float
    cutoffs: tuple[float | None, ...]
    reflex: Contributions | None = None
    passive: "PassiveResult | None" = None

    @property
    def input_w(self) -> Real:
        return np.asarray(
            self.impedance.real * abs(self.current) ** 2, dtype=np.float64
        )


@dataclass(frozen=True, slots=True)
class Prediction:
    driver: Resolution
    drive: Drive
    fc: float | None = None
    qtc: float | None = None
    coil: Coil | None = None
    spectrum: Spectrum | None = None
    issue: str = ""


@dataclass(frozen=True, slots=True)
class _System:
    wc: float
    dm: float
    de: float
    coil: Coil
    resistance: float = 0
    rate: float = 0

    def term(self, s: complex) -> complex:
        return (
            self.coil.amplitude
            / self.coil.re
            * (s / (tau * 1000)) ** self.coil.exponent
        )

    def inverse(self, f: float) -> complex:
        s = 1j * tau * f
        return (1 + self.term(s) + self.resistance + self.rate / s) * (
            1 + self.dm / s + (self.wc / s) ** 2
        ) + self.de / s

    def slope(self, f: float, quantity: str) -> float:
        # d log |Z| or d log |1/H| per log frequency.
        s = 1j * tau * f
        a = self.term(s)
        da = self.coil.exponent * a - self.rate / s
        a += self.resistance + self.rate / s
        b = s * s + self.dm * s + self.wc**2
        db = 2 * s * s + self.dm * s
        g = (1 + a) * b + self.de * s
        dg = da * b + (1 + a) * db + self.de * s
        if quantity == "Z":
            return (
                (da + self.de * s * (b - db) / b**2) / (1 + a + self.de * s / b)
            ).real
        return (dg / g).real - (0 if quantity == "X" else 2)

    def markers(self) -> tuple[Real, tuple[float | None, ...]]:
        # Refine stationary points independently of the rendering resolution.
        from scipy.optimize import brentq  # type: ignore[import-untyped]

        fc = self.wc / tau
        start = min(1.0, fc) * 1e-4
        scan = np.unique(np.r_[np.geomspace(start, 1000.0, 513), 10.0, min(1000.0, fc)])
        s = 1j * tau * scan
        a = (
            self.coil.amplitude
            / self.coil.re
            * (s / (tau * 1000)) ** self.coil.exponent
        )
        da = self.coil.exponent * a - self.rate / s
        a += self.resistance + self.rate / s
        # Differentiate displacement directly. Adding two to a pressure
        # slope near -2 would lose the sign at very low frequencies.
        b = s * s + self.dm * s + self.wc**2
        db = 2 * s * s + self.dm * s
        g = (1 + a) * b + self.de * s
        slope = ((da * b + (1 + a) * db + self.de * s) / g).real
        z_slope = (
            (da + self.de * s * (b - db) / b**2) / (1 + a + self.de * s / b)
        ).real

        def stationary(y: Real, quantity: str) -> list[float]:
            indices = np.flatnonzero(np.signbit(y[:-1]) != np.signbit(y[1:]))
            roots = []
            for i in indices:
                lo, hi = float(scan[i]), float(scan[i + 1])
                if hi < 10 and quantity != "pressure":
                    continue
                # A mesh endpoint can coincide with a root within an ulp.
                left, right = self.slope(lo, quantity), self.slope(hi, quantity)
                if (left < 0) == (right < 0):
                    roots.append(lo if abs(left) < abs(right) else hi)
                else:
                    roots.append(
                        float(brentq(self.slope, lo, hi, args=(quantity,), xtol=1e-13))
                    )
            return roots

        peaks = stationary(slope - 2, "pressure")
        bounds = [start, *peaks, 1000.0]
        cutoffs: list[float | None] = []
        for loss in (3, 6, 10):
            level = 10 ** (loss / 20)

            def error(f: float) -> float:
                return abs(self.inverse(f)) - level

            crossing = next(
                (
                    float(brentq(error, lo, hi, xtol=1e-13))
                    for lo, hi in zip(bounds, bounds[1:], strict=False)
                    if error(lo) > 0 >= error(hi)
                ),
                None,
            )
            cutoffs.append(crossing)
        extra = [
            fc,
            *peaks,
            *stationary(z_slope, "Z"),
            *stationary(slope, "X"),
        ]
        extra.extend(f for f in cutoffs if f is not None)
        hz = np.unique(np.concatenate((_GRID, [f for f in extra if 10 <= f <= 1000])))
        return hz, tuple(cutoffs)


@dataclass(frozen=True, slots=True, eq=False)
class _Transfer:
    hz: Real
    cutoffs: tuple[float | None, ...]
    impedance: Complex
    flow: Complex
    pressure: Complex
    delay: Real


@lru_cache(maxsize=8)
def _transfer(
    system: _System, series: int, parallel: int, ws: float, vas: float
) -> _Transfer:
    """Unit array voltage. Changing drive level requires no new root search."""
    hz, cutoffs = system.markers()
    wc, dm, de, coil = system.wc, system.dm, system.de, system.coil
    s = np.asarray(1j * tau * hz, dtype=np.complex128)
    a = coil.amplitude / coil.re * (s / (tau * 1000)) ** coil.exponent
    da = coil.exponent * a - system.rate / s
    a += system.resistance + system.rate / s
    b = 1 + dm / s + (wc / s) ** 2
    g = (1 + a) * b + de / s
    # Motional impedance referred to one coil. N already enters wc.
    impedance = np.asarray(
        (coil.re * series / parallel) * (1 + a + de / (s * b)),
        dtype=np.complex128,
    )
    # Sd/sqrt(Mms) = omega_s sqrt(Vas/K). No assumed diaphragm area.
    gain = ws * sqrt(vas / BULK) * sqrt(de / coil.re)
    flow_per_volt = np.asarray(parallel * gain / (s * g), dtype=np.complex128)
    transfer = np.asarray(
        AIR_DENSITY * s * flow_per_volt / (2 * pi), dtype=np.complex128
    )
    # H = constant/G. Im(G'/G) differentiates a continuous phase branch.
    db = -dm / s - 2 * (wc / s) ** 2
    dg = da * b + (1 + a) * db - de / s
    delay = (dg / g).imag / (tau * hz)
    for array in (hz, impedance, flow_per_volt, transfer, delay):
        array.flags.writeable = False
    return _Transfer(hz, cutoffs, impedance, flow_per_volt, transfer, delay)


def _spectrum(
    system: _System,
    drive: Drive,
    ws: float,
    vas: float,
    sd: float | None,
    vent: Vent | None,
) -> Spectrum:
    if vent:
        gain = ws * sqrt(vas / BULK) * sqrt(system.de / system.coil.re)
        unit_vent = vented_transfer(
            vent,
            ws,
            system.dm,
            system.de,
            system.coil,
            drive.series * drive.parallel * vas / drive.volume_m3,
            drive.series,
            drive.parallel,
            gain,
            system.resistance,
            system.rate,
        )
        reflex = unit_vent.scale(drive.voltage_rms_v)
        unit: _Transfer | VentedTransfer = unit_vent
    else:
        reflex = None
        unit = _transfer(system, drive.series, drive.parallel, ws, vas)
    hz, impedance, transfer, delay = unit.hz, unit.impedance, unit.pressure, unit.delay
    current = drive.voltage_rms_v / impedance
    branch = current / drive.parallel
    flow = unit.flow * drive.voltage_rms_v
    velocity = flow / (drive.series * drive.parallel * sd) if sd else None
    displacement = velocity / (1j * tau * hz) if velocity is not None else None
    excursion = sqrt(2) * np.abs(displacement) if displacement is not None else None
    pressure = transfer * drive.voltage_rms_v
    spl = 20 * np.log10(abs(pressure) / 20e-6)
    for arr in (
        hz,
        impedance,
        current,
        branch,
        flow,
        velocity,
        displacement,
        excursion,
        transfer,
        pressure,
        spl,
        delay,
    ):
        if arr is not None:
            if not np.isfinite(arr).all():
                raise ValueError("Non-finite enclosure response.")
            arr.flags.writeable = False
    magnitude = abs(impedance)
    minimum = int(np.argmin(magnitude))
    return Spectrum(
        hz,
        impedance,
        current,
        branch,
        flow,
        velocity,
        displacement,
        pressure,
        transfer,
        spl,
        excursion,
        delay,
        float(magnitude[minimum]),
        float(hz[minimum]),
        float(hz[np.argmax(magnitude)]),
        unit.cutoffs,
        reflex,
    )


def _predict(driver: Resolution, drive: Drive, vent: Vent | None) -> Prediction:
    t = driver.parameters
    if "qts" in driver.conflicts:
        return Prediction(
            driver,
            drive,
            issue="Inconsistent driver parameters · check Qms, Qes and Qts",
        )
    fc: float | None
    if not vent and t.fs_hz and t.vas_m3:
        factor = sqrt(
            1 + drive.series * drive.parallel * float(t.vas_m3) / drive.volume_m3
        )
        fc = float(t.fs_hz) * factor
        effective = effective_qts(
            t, drive.resistance_ohm * drive.parallel / drive.series
        )
        qtc = effective * factor if effective else None
        if not isfinite(fc) or (qtc and not isfinite(qtc)):
            raise ValueError("Closed-box quantities outside numerical range.")
    else:
        fc = qtc = None
    missing = [NAMES[k] for k in driver.missing if k != "sd_m2"]
    if missing:
        if t.qts and not t.qms and not t.qes:
            missing.remove("Qes")
            missing[missing.index("Qms")] = "Qms or Qes"
        return Prediction(
            driver,
            drive,
            fc,
            qtc,
            issue="Missing driver parameters · " + ", ".join(missing),
        )
    assert t.fs_hz and t.qms and t.qes and t.vas_m3
    coil = select_coil(t)
    ws = tau * float(t.fs_hz)
    system = _System(
        tau * fc if fc else ws,
        ws / float(t.qms),
        ws / float(t.qes),
        coil,
        *drive.feed(coil.re),
    )
    spectrum = _spectrum(
        system, drive, ws, float(t.vas_m3), float(t.sd_m2) if t.sd_m2 else None, vent
    )
    return Prediction(driver, drive, fc, qtc, coil, spectrum)


@lru_cache(maxsize=16)
def predict(
    parameters: ThieleSmallParameters, drive: Drive, vent: Vent | None = None
) -> Prediction:
    """Return one immutable publication or a contextual diagnostic."""
    driver = resolve(parameters)
    try:
        with np.errstate(all="raise"):
            return _predict(driver, drive, vent)
    except (ArithmeticError, RuntimeError, ValueError) as exc:
        if vent:
            raise ValueError("Bass-reflex response outside numerical range.") from exc
        raise ValueError("Closed-box response outside numerical range.") from exc
