"""Independent dimensional references for the sealed small-signal model."""

from dataclasses import asdict, replace
from itertools import combinations
from math import log10, pi, sqrt, tau

import numpy as np
import pytest

from loudspeakerstudio.models import ThieleSmallParameters as TS
from loudspeakerstudio.models.derivations import suggestions
from loudspeakerstudio.simulation.closed_box import Drive, predict
from loudspeakerstudio.simulation.driver_parameters import resolve
from loudspeakerstudio.simulation.voice_coil import select_coil

T = TS(fs_hz=30, qms=4, qes=4 / 9, vas_m3=0.05, sd_m2=0.022, re_ohm=6, le_h=0)
V = Drive(0.025)
RHO = 1.204
K = RHO * 343.2**2
C = 0.05 / (K * 0.022**2)
M = 1 / ((tau * 30) ** 2 * C)
R = M * tau * 30 / 4
BL = sqrt(6 * M * tau * 30 / (4 / 9))
RAW = TS(
    mms_kg=M,
    cms_m_per_n=C,
    rms_kg_per_s=R,
    bl_n_per_a=BL,
    re_ohm=6,
    sd_m2=0.022,
    le_h=0,
)


def test_all_identifiable_bases() -> None:
    full = dict(
        asdict(T), qts=0.4, mms_kg=M, cms_m_per_n=C, rms_kg_per_s=R, bl_n_per_a=BL
    )
    count = 0
    for keys in combinations([k for k, v in full.items() if v], 6):
        result = resolve(TS(**{k: full[k] for k in keys}))
        if not result.missing:
            count += 1
            for key, v in full.items():
                if v:
                    assert getattr(result.parameters, key) == pytest.approx(
                        v, rel=1e-11
                    )
    assert count == 188


@pytest.mark.parametrize("total", [0.25, 0.4, 1 / sqrt(6), 0.85, 1.3])
def test_closed_form(total: float) -> None:
    q = total * sqrt(3)
    p = predict(replace(T, qes=1 / (1 / total - 1 / 4)), V)
    fc = 30 * sqrt(3)
    assert p.fc == pytest.approx(fc, rel=1e-13)
    assert p.qtc == pytest.approx(q, rel=1e-13)
    data = p.spectrum
    assert data
    x = data.hz / fc
    normalized = -(x**2) / (1 - x**2 + 1j * x / q)
    scale = RHO * 0.022 * sqrt(6 * M * tau * 30 * (1 / total - 1 / 4)) / (tau * 6 * M)
    np.testing.assert_allclose(data.pressure_per_volt, normalized * scale, rtol=2e-13)
    delay = (1 + x**2) / (tau * fc * q * ((1 - x**2) ** 2 + (x / q) ** 2))
    np.testing.assert_allclose(data.delay_s, delay, rtol=2e-13)
    assert data.zmax_hz == pytest.approx(fc, rel=1e-11)
    for db, f in zip((3, 6, 10), data.cutoffs, strict=True):
        assert f
        z = q**-2 - 2
        k = 10 ** (db / 10) - 1
        assert f == pytest.approx(
            fc * sqrt((z + sqrt(z * z + 4 * k)) / (2 * k)), rel=1e-12
        )
    if total == 1 / sqrt(6):
        assert abs(normalized[np.argmin(abs(x - 1))]) == pytest.approx(1 / sqrt(2))
        assert data.cutoffs[0] and data.cutoffs[0] > fc
        assert -20 * log10(q) == pytest.approx(3.01029995664)


@pytest.mark.parametrize("n", [1, 2, 4, 6])
@pytest.mark.parametrize("le", [0.0, 0.0012])
def test_force_pressure_and_work(n: int, le: float) -> None:
    for series in range(1, n + 1):
        if n % series:
            continue
        parallel = n // series
        d = predict(
            replace(RAW, le_h=le), Drive(0.025, 2.83, series, parallel)
        ).spectrum
        assert d and d.velocity is not None and d.excursion_peak is not None
        s = 1j * tau * d.hz
        # Independently solve the two dimensional force/voltage equations.
        mech = R + M * s + (1 / C + K * n * 0.022**2 / 0.025) / s
        z = 6 + s * le + BL**2 / mech
        i = 2.83 / series / z
        v = BL * i / mech
        np.testing.assert_allclose(d.impedance, z * series / parallel, rtol=2e-12)
        np.testing.assert_allclose(d.driver_current, i, rtol=2e-12)
        np.testing.assert_allclose(d.current, i * parallel, rtol=2e-12)
        np.testing.assert_allclose(d.velocity, v, rtol=2e-12)
        np.testing.assert_allclose(d.excursion_peak, sqrt(2) * abs(v / s), rtol=2e-12)
        np.testing.assert_allclose(d.volume_velocity, 0.022 * v * n, rtol=2e-12)
        pressure = RHO * s * 0.022 * v * n / (2 * pi)
        np.testing.assert_allclose(d.pressure, pressure, rtol=2e-12)
        np.testing.assert_allclose(
            d.spl, 20 * np.log10(abs(pressure) / 20e-6), atol=2e-11, rtol=0
        )
        np.testing.assert_allclose(
            2.83 * d.current.real, n * (6 * abs(i) ** 2 + R * abs(v) ** 2), rtol=2e-12
        )
        assert np.all(d.impedance.real >= 6 * series / parallel)
        assert d.zmin <= min(abs(z[0]), abs(z[-1])) * series / parallel + 1e-12


def test_volume_voltage_and_area() -> None:
    d = predict(T, V)
    twice = predict(T, replace(V, voltage_rms_v=5.66))
    a, b = d.spectrum, twice.spectrum
    assert a and b and a.excursion_peak is not None and b.excursion_peak is not None
    assert (d.fc, d.qtc) == (twice.fc, twice.qtc)
    np.testing.assert_array_equal(a.impedance, b.impedance)
    np.testing.assert_array_equal(2 * a.excursion_peak, b.excursion_peak)
    np.testing.assert_allclose(b.spl - a.spl, 6.020599913279624, atol=1e-12, rtol=0)
    free = predict(T, Drive(1e10))
    assert free.fc == pytest.approx(30, rel=1e-10)
    assert free.qtc == pytest.approx(0.4, rel=1e-10)
    tiny = predict(T, Drive(1e-9))
    assert tiny.spectrum and tiny.spectrum.cutoffs == (None, None, None)
    low = tiny.spectrum.spl
    assert low[0] + 12.0412 == pytest.approx(
        np.interp(20.0, tiny.spectrum.hz, low), abs=0.0001
    )
    partial = predict(replace(T, sd_m2=None), V).spectrum
    assert partial and partial.velocity is None
    np.testing.assert_array_equal(partial.pressure, a.pressure)
    np.testing.assert_array_equal(partial.impedance, a.impedance)


def test_rounding_missing_and_limits() -> None:
    good = replace(T, qes=0.5, qts=0.44)
    assert predict(good, V).spectrum
    assert not suggestions(good).conflicts
    assert "qts" in suggestions(replace(good, qts=0.8)).conflicts
    assert not predict(replace(good, qts=0.8), V).spectrum
    assert predict(TS(fs_hz=30, qts=0.4, vas_m3=0.05), V).qtc == pytest.approx(
        0.4 * sqrt(3)
    )
    assert "Re" in predict(replace(T, re_ohm=None), V).issue
    assert "qts" in resolve(TS(qes=0.3, qts=0.3)).conflicts
    for v in [0, -1, float("nan"), float("inf")]:
        with pytest.raises(ValueError):
            Drive(v)
        with pytest.raises(ValueError):
            Drive(0.025, v)
        with pytest.raises(ValueError):
            TS(z1k_ohm=v)
    with pytest.raises(ValueError):
        predict(T, Drive(1e-320))


def test_loss_model_and_fallback() -> None:
    def reference(f: float) -> complex:
        s = 1j * tau * f
        return 6 + 4 * (s / (tau * 1000)) ** 0.61 + BL**2 / (R + s * M + 1 / (s * C))

    measured = replace(T, z1k_ohm=abs(reference(1000)), z10k_ohm=abs(reference(10000)))
    select_coil.cache_clear()
    p = predict(measured, V)
    assert p.coil and p.coil.model == "Leach"
    assert p.coil.exponent == pytest.approx(0.61, abs=1e-12)
    assert p.coil.amplitude == pytest.approx(4, abs=1e-12)
    data = p.spectrum
    assert data and np.min(data.impedance.real) > 6
    s = 1j * tau * data.hz
    z = 6 + 4 * (s / (tau * 1000)) ** 0.61 + BL**2 / (R + s * M + 3 / (s * C))
    np.testing.assert_allclose(data.impedance, z, rtol=1e-12)
    assert predict(replace(measured, le_h=None), V).coil == p.coil
    hits = select_coil.cache_info().hits
    assert predict(measured, Drive(0.031)).coil is p.coil
    assert select_coil.cache_info().hits > hits
    for bad in [
        replace(measured, z1k_ohm=None),
        replace(measured, z10k_ohm=2),
        replace(measured, z10k_ohm=2000),
        replace(measured, z1k_ohm=20, z10k_ohm=8),
    ]:
        fallback = predict(replace(bad, le_h=0.001), V)
        assert fallback.coil and fallback.coil.model == "Re + Le" and fallback.coil.note
    default = select_coil(replace(T, le_h=None))
    assert default.model == "Re only" and default.note
    assert select_coil(T).note == ""
