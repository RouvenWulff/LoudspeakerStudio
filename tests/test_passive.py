"""Independent dimensional network checks for passive radiator systems."""

from dataclasses import replace
from math import sqrt, tau
from uuid import uuid4

import numpy as np
import pytest

from loudspeakerstudio.models import ThieleSmallParameters as T
from loudspeakerstudio.models.enclosure import Capacitor
from loudspeakerstudio.models.tuning import mechanical
from loudspeakerstudio.simulation.bass_reflex import Vent
from loudspeakerstudio.simulation.closed_box import Drive, predict
from loudspeakerstudio.simulation.enclosure_grid import GRID, Complex, Real
from loudspeakerstudio.simulation.passive import (
    Diaphragm,
    Load,
    balanced_mass,
    passive_response,
)

K = 1.204 * 343.2**2
A = 0.021
M = K * A**2 / (0.04 * (tau * 40) ** 2)
B = sqrt(6 * M * tau * 40 / 0.4)
TSP = T(fs_hz=40, re_ohm=6, sd_m2=A, vas_m3=0.04, qms=5, qes=0.4, le_h=0.00055)
UNIT = Diaphragm(0.060, 0.001, 0.015, 1.3, 0.005, 0.01)


def reference(f: Real, d: Drive, b: Load, *, leach: bool = False) -> Complex:
    """Full currents, pistons and cavity without elimination."""
    s = 1j * tau * f
    n = 3 + b.count
    matrix = np.zeros((len(f), n, n), dtype=np.complex128)
    C = d.capacitor
    feed = d.resistance_ohm + (
        C.esr + 1 / (s * C.farads) if C.enabled and C.farads else 0.0
    )
    blocked = 6 + (4 * (s / (tau * 1000)) ** 0.61 if leach else s * 0.00055)
    matrix[:, 0, 0] = d.series * blocked + d.parallel * feed
    matrix[:, 0, 1] = d.series * B
    matrix[:, 1, 0] = -B
    matrix[:, 1, 1] = M * (tau * 40 / 5 + s + (tau * 40) ** 2 / s)
    matrix[:, 1, 2] = -A
    matrix[:, 2, 1] = A * d.series * d.parallel
    cb = d.volume_m3 / K
    w = sqrt((1 / b.unit.compliance + b.count * b.unit.area**2 / cb) / b.unit.mass)
    matrix[:, 2, 2] = w * cb / (b.ql or np.inf) + 1 / (
        1 / (w * cb * (b.qa or np.inf)) + 1 / (s * cb)
    )
    for j, u in enumerate([b.unit] * b.count, 3):
        matrix[:, 2, j] = u.area
        matrix[:, j, 2] = -u.area
        matrix[:, j, j] = (u.resistance or 0.0) + s * u.mass + 1 / (s * u.compliance)
    rhs = np.zeros(n)
    rhs[0] = d.voltage_rms_v
    return np.asarray(np.linalg.solve(matrix, rhs).T, dtype=np.complex128)


@pytest.mark.parametrize("volume", [0.0005, 0.04, 4.0])
@pytest.mark.parametrize("series,parallel", [(1, 1), (3, 1), (1, 3), (2, 3)])
@pytest.mark.parametrize("filtered", [False, True])
def test_matrix(volume: float, series: int, parallel: int, filtered: bool) -> None:
    d = Drive(volume, 3.8, series, parallel, Capacitor(filtered, 0.00047, 0.13), 0.5)
    b = Load(UNIT, 3, 9, 12)
    out = passive_response(TSP, d, b).spectrum
    assert out and out.passive and out.velocity is not None
    f = out.hz
    s = 1j * tau * f
    i, v, p, *units = reference(f, d, b)

    def close(x: Complex | Real, y: Complex | Real) -> None:
        np.testing.assert_allclose(x, y, rtol=3e-10, atol=2e-11)

    close(out.driver_current, i)
    close(out.current, parallel * i)
    close(out.impedance, d.voltage_rms_v / (parallel * i))
    close(out.velocity, v)
    close(out.passive.internal, p)
    assert out.excursion_peak is not None
    close(out.excursion_peak, sqrt(2) * abs(v / s))
    count = series * parallel
    pressure = s * 1.204 / tau * A * count * v
    close(out.passive.driver_pressure, pressure)
    power = count * (6 * abs(i) ** 2 + M * tau * 40 / 5 * abs(v) ** 2)
    power += abs(i * parallel) ** 2 * (0.5 + (0.13 if filtered else 0))
    cb = volume / K
    w = sqrt((1 / UNIT.compliance + 3 * UNIT.area**2 / cb) / UNIT.mass)
    ra = 1 / (w * cb * 12)
    power += abs(p) ** 2 * (w * cb / 9 + ra / abs(ra + 1 / (s * cb)) ** 2)
    for speed in units:
        close(out.passive.velocity, speed)
        close(out.passive.peak, sqrt(2) * abs(speed / s))
        pressure += s * 1.204 / tau * UNIT.area * speed
        power += (UNIT.resistance or 0) * abs(speed) ** 2
    close(out.passive.passive_pressure, pressure - out.passive.driver_pressure)
    close(out.pressure, pressure)
    close(out.input_w, power)
    assert np.min(out.impedance.real) >= 6 * series / parallel + 0.5 - 1e-10

    def emitted(h: Real) -> Complex:
        _, velocity, _, *parts = reference(h, d, b)
        flow = count * A * velocity
        for part in parts:
            flow += UNIT.area * part
        return np.asarray(1j * h * 1.204 * flow, dtype=np.complex128)

    h = f[::17]
    gd = -np.angle(emitted(h * 1.000001) / emitted(h * 0.999999)) / (2e-6 * tau * h)
    np.testing.assert_allclose(out.delay_s[::17], gd, atol=1e-8, rtol=1e-6)


def test_ideal_null_and_loading() -> None:
    d = Drive(0.035)
    u = replace(UNIT, resistance=None)
    b = Load(u, 2)
    p = passive_response(TSP, d, b)
    out = p.spectrum
    assert out and out.passive and out.excursion_peak is not None
    j = np.searchsorted(out.hz, u.fs)
    assert out.pressure[j] == 0 and np.isnan(out.delay_s[j]) and np.isnan(out.spl[j])
    assert abs(out.passive.driver_pressure[j]) > 0.01
    assert abs(out.passive.driver_pressure[j] + out.passive.passive_pressure[j]) < 1e-12
    assert out.excursion_peak[np.searchsorted(out.hz, 34.52434154861872)] < 1e-12
    assert all(f and f > u.fs for f in out.cutoffs)
    assert balanced_mass(p, 0.04, None, None) is None
    twice = passive_response(TSP, replace(d, voltage_rms_v=5.66), b).spectrum
    assert twice and twice.passive
    np.testing.assert_allclose(twice.pressure, 2 * out.pressure, rtol=1e-10, atol=1e-11)
    np.testing.assert_allclose(
        twice.passive.velocity, 2 * out.passive.velocity, atol=1e-12
    )


def test_limits() -> None:
    d = Drive(0.035)
    u = replace(UNIT, resistance=None, compliance=1e10)
    fb = sqrt(K * u.area**2 / d.volume_m3 / u.mass) / tau
    for unit, vent in [(u, Vent(fb, u.area, 1, None)), (replace(u, mass=1e11), None)]:
        actual = passive_response(TSP, d, Load(unit, 1)).spectrum
        expected = predict(TSP, d, vent).spectrum
        assert actual and expected
        i, j = (np.searchsorted(x.hz, GRID) for x in (actual, expected))
        np.testing.assert_allclose(
            actual.pressure[i], expected.pressure[j], rtol=1e-8, atol=1e-10
        )
        np.testing.assert_allclose(
            actual.impedance[i], expected.impedance[j], rtol=1e-8, atol=1e-10
        )


def test_derived_and_consistent() -> None:
    uid = uuid4()
    t = T(
        fs_hz=1 / (tau * sqrt(0.04 * 0.001)),
        vas_m3=K * 0.015**2 * 0.001,
        sd_m2=0.015,
        qms=4,
    )
    x = mechanical(uid, t, 0.02)
    assert x.original_kg == pytest.approx(0.04)
    assert x.compliance == pytest.approx(0.001)
    assert x.resistance == pytest.approx(sqrt(0.04 / 0.001) / 4)
    assert x.loaded_q == pytest.approx(4 * sqrt(1.5))
    assert x.loaded_fs == pytest.approx(float(t.fs_hz or 0) / sqrt(1.5))
    assert t.mms_kg is None
    y = mechanical(uid, T(mms_kg=0.04, cms_m_per_n=0.001, sd_m2=0.015), 0)
    assert y.loaded_q is None and y.total_kg == 0.04


def test_leach_feedback_and_damped_notch() -> None:
    def magnitude(f: float) -> float:
        s = 1j * tau * f
        mechanical = M * (s + tau * 40 / 5 + (tau * 40) ** 2 / s)
        return abs(6 + 4 * (s / (tau * 1000)) ** 0.61 + B**2 / mechanical)

    t = replace(TSP, z1k_ohm=magnitude(1000), z10k_ohm=magnitude(10000))
    d = Drive(0.035, resistance_ohm=0.5)
    b = Load(UNIT, 2)
    result = passive_response(t, d, b)
    assert result.coil and result.coil.model == "Leach"
    p = result.spectrum
    assert p and p.passive and p.velocity is not None
    s = 1j * tau * p.hz
    motor = 6 + 4 * (s / (tau * 1000)) ** 0.61
    # The common feed drop plus blocked and motional voltages must close.
    np.testing.assert_allclose(
        (motor + 0.5) * p.current + B * p.velocity,
        d.voltage_rms_v,
        atol=1e-11,
        rtol=1e-11,
    )
    assert np.isfinite(p.delay_s).all()
    assert abs(p.pressure[np.searchsorted(p.hz, UNIT.fs)]) > 0
    assert len(p.passive.peaks) == 2
    assert p.passive.peaks[0] < b.fb(d.volume_m3) < p.passive.peaks[1]

    # Differentiate the phase of the total pressure from independent
    # force and flow balances. No differentiation of a fitted impedance.
    def pressure(hz: Real) -> Complex:
        _, v, _, u, w = reference(hz, d, b, leach=True)
        flow = A * v + UNIT.area * (u + w)
        return np.asarray(1j * hz * 1.204 * flow, dtype=np.complex128)

    indices = [np.argmin(abs(p.hz - f)) for f in (20, 40, 100, 500, 1000)]
    h = p.hz[indices]
    assert len(np.unique(h)) == 5
    estimates = []
    for step in (1e-5, 1e-6):
        lo, hi = pressure(h * (1 - step)), pressure(h * (1 + step))
        assert min(abs(lo).min(), abs(hi).min()) > 1e-6
        estimates.append(-np.angle(hi / lo) / (2 * step * tau * h))
    np.testing.assert_allclose(estimates[0], estimates[1], rtol=0, atol=1e-8)
    np.testing.assert_allclose(p.delay_s[indices], estimates[-1], rtol=0, atol=1e-9)


def test_common_mass_offer_and_redundant_data() -> None:
    d = Drive(0.035)
    b = Load(UNIT, 2)
    result = passive_response(TSP, d, b)
    proposal = balanced_mass(result, 0.04, None, None)
    assert proposal is not None and proposal >= 0
    assert balanced_mass(result, 0.04, None, None) == proposal
    assert result.spectrum and result.spectrum.passive
    assert result.spectrum.passive.load == b
    with pytest.raises(ValueError):
        Load(UNIT, 0)
    # Rounded Vas must not override an explicit moving mass in the Fs identity.
    r = mechanical(uuid4(), T(fs_hz=24, mms_kg=0.04, vas_m3=0.03, sd_m2=0.015), 0)
    assert r.loaded_fs == pytest.approx(24, abs=1e-10)
    assert r.checks and r.resistance is None


def test_under_tuning_and_sub_resonant_crossings() -> None:
    # A finite suspension retains a second-order low-frequency tail.
    # Place both resonances far above the lower band edge.
    d = Drive(0.004)
    t = replace(TSP, fs_hz=600, vas_m3=0.004)
    u = replace(UNIT, compliance=1e-6, resistance=None)
    p = passive_response(t, d, Load(u, 1)).spectrum
    assert p
    ratio = abs(p.pressure[100] / p.pressure[0])
    assert ratio == pytest.approx((p.hz[100] / p.hz[0]) ** 2, rel=0.004)
    # No upper crossing within the calculated band.
    high = replace(UNIT, compliance=1e-7, resistance=None)
    q = passive_response(TSP, d, Load(high, 1)).spectrum
    assert q and q.cutoffs == (None, None, None)
