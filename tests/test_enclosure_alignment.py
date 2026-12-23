"""Independent physical and passive alignment controls."""

from dataclasses import replace
from itertools import product
from math import sqrt, tau

import numpy as np
import pytest
from test_closed_box import BL, RHO, C, K, M, R, T

from loudspeakerstudio.application.box_alignment import recommend
from loudspeakerstudio.models.enclosure import Capacitor, Principle
from loudspeakerstudio.simulation.alignments import fit
from loudspeakerstudio.simulation.bass_reflex import Vent
from loudspeakerstudio.simulation.closed_box import Drive, predict

V = Vent(36, 0.002, 2, 7, 30, 45)


def test_ohmic_and_boundaries() -> None:
    d = Drive(0.03, capacitor=Capacitor(True, 0.001))
    r, k = d.feed(8)
    fc = 1 / (tau * 0.001 * 8)
    assert fc == pytest.approx(19.89436788648692, rel=1e-14)
    assert 1 / (1 + r + k / (1j * tau * fc)) == pytest.approx(0.5 + 0.5j, rel=1e-14)
    for c, e in [(0, 0), (-1, 0), (1, -1), (np.nan, 0), (1, np.inf)]:
        with pytest.raises(ValueError):
            Capacitor(True, c, e)
    with pytest.raises(ValueError):
        Drive(0.03, capacitor=Capacitor(True))
    for duct in [None, V]:
        plain = predict(T, Drive(0.03), duct).spectrum
        assert plain
        for farads, esr, enabled in [
            (1e6, 0, True),
            (0.001, 0.9, False),
            (1e-12, 500, True),
        ]:
            cap = Capacitor(enabled, farads, esr)
            a = predict(T, Drive(0.03, capacitor=cap), duct).spectrum
            assert a
            if not enabled:
                np.testing.assert_array_equal(a.pressure, plain.pressure)
                np.testing.assert_array_equal(a.impedance, plain.impedance)
                np.testing.assert_array_equal(a.delay_s, plain.delay_s)
            elif farads > 1:
                assert a.cutoffs == pytest.approx(plain.cutoffs, rel=1e-8)
            else:
                assert max(abs(a.current)) < 2e-8


@pytest.mark.parametrize("s,p", [(1, 1), (1, 2), (2, 1), (2, 2), (2, 3), (3, 2)])
@pytest.mark.parametrize("vent", [None, V])
@pytest.mark.parametrize(
    "uf,esr",
    [(100, 0), (220, 0.2), (330, 0), (470, 0.5), (680, 0.1), (1000, 0), (2200, 3)],
)
def test_shared_feed(s: int, p: int, vent: Vent | None, uf: int, esr: float) -> None:
    _check_feed(s, p, vent, uf, esr, 0)


@pytest.mark.parametrize("s,p", [(1, 1), (1, 2), (2, 1), (2, 3), (3, 2)])
@pytest.mark.parametrize("vent", [None, V])
@pytest.mark.parametrize("rs", [0, 0.1, 0.5, 1, 2, 8])
@pytest.mark.parametrize("uf,esr", [(0, 0), (390, 0.23)])
def test_resistive_feed(
    s: int, p: int, vent: Vent | None, rs: float, uf: int, esr: float
) -> None:
    _check_feed(s, p, vent, uf, esr, rs)


def _check_feed(
    s: int, p: int, vent: Vent | None, uf: int, esr: float, rs: float
) -> None:
    drive = Drive(
        0.03, 2.83, s, p, Capacitor(True, uf / 1e6, esr) if uf else Capacitor(), rs
    )
    t = replace(T, le_h=0.0006)
    result = predict(t, drive, vent)
    d = result.spectrum
    assert d and d.displacement is not None and d.excursion_peak is not None
    n = s * p
    a = 0.022
    cb = 0.03 / K
    wb = tau * 36
    mp = 1 / (cb * wb**2)
    gl = wb * cb / 7 if vent else 0
    ra = 1 / (wb * cb * 30) if vent else 0
    rp = wb * mp / 45 if vent else 0

    def solve(f: float) -> tuple[complex, complex, complex, complex, complex]:
        w = 1j * tau * f
        zc = rs + (esr + 1e6 / (w * uf) if uf else 0)
        # Separate unknown array voltage and one current in each string.
        matrix = [
            [1, p * zc, 0, 0, 0],
            [-1, s * (6 + w * 0.0006), s * BL, 0, 0],
            [0, -BL, R + w * M + 1 / (w * C), -a, 0],
            [0, 0, n * a, gl + 1 / (ra + 1 / (w * cb)), 1],
            [0, 0, 0, -1, rp + w * mp] if vent else [0, 0, 0, 0, 1],
        ]
        v, i, u, h, q = np.linalg.solve(matrix, [2.83, 0, 0, 0, 0])
        return v, i, u, h, q

    def pressure(f: float) -> complex:
        _, _, u, _, q = solve(f)
        return 1j * f * RHO * (n * a * u + q)

    for j in range(0, len(d.hz), 57):
        f = float(d.hz[j])
        w = 1j * tau * f
        zc = rs + (esr + 1e6 / (w * uf) if uf else 0)
        v, i, u, h, q = solve(f)
        z = s * ((6 + w * 0.0006) * i + BL * u) / (p * i)
        assert d.impedance[j] == pytest.approx(z + zc, rel=2e-10, abs=2e-12)
        assert d.current[j] == pytest.approx(i * p, rel=2e-10, abs=2e-12)
        assert d.driver_current[j] == pytest.approx(i, rel=2e-10, abs=2e-12)
        assert 2.83 - d.current[j] * zc == pytest.approx(v, rel=2e-10, abs=2e-12)
        assert v / 2.83 == pytest.approx(z / (z + zc), rel=2e-10, abs=2e-12)
        assert d.pressure[j] == pytest.approx(pressure(f), rel=2e-10, abs=2e-12)
        assert d.displacement[j] == pytest.approx(u / w, rel=2e-10, abs=2e-12)
        assert d.excursion_peak[j] == pytest.approx(
            sqrt(2) * abs(u / w), rel=2e-10, abs=2e-12
        )
        if vent:
            b = d.reflex
            assert b and b.vent.fb_hz == 36
            assert b.driver_pressure[j] == pytest.approx(
                1j * f * RHO * n * a * u, rel=2e-10, abs=2e-12
            )
            assert b.port_pressure[j] == pytest.approx(
                1j * f * RHO * q, rel=2e-10, abs=2e-12
            )
            assert b.speed_peak[j] == pytest.approx(
                sqrt(2) * abs(q) / 0.002, rel=2e-10, abs=2e-12
            )
        loss = (esr + rs) * abs(i * p) ** 2 + n * (6 * abs(i) ** 2 + R * abs(u) ** 2)
        loss += (
            gl * abs(h) ** 2 + rp * abs(q) ** 2 + ra * abs(h / (ra + 1 / (w * cb))) ** 2
        )
        assert d.current[j].real * 2.83 == pytest.approx(loss, rel=1e-10)
        assert z.real > 0
        assert d.input_w[j] == pytest.approx(loss, rel=1e-10)
        assert drive.resistor_loss_w(d.current)[j] == pytest.approx(
            loss - (v * (p * i).conjugate()).real - abs(i * p) ** 2 * esr, abs=2e-10
        )
        df = f * 1e-5
        delay = -np.angle(pressure(f + df) / pressure(f - df)) / (2 * tau * df)
        assert d.delay_s[j] == pytest.approx(delay, abs=2e-9)


def test_rise_and_base() -> None:
    raw = predict(T, Drive(0.03))
    hp = predict(T, Drive(0.03, capacitor=Capacitor(True, 0.001)))
    assert raw.spectrum and hp.spectrum
    assert (hp.fc, hp.qtc) == (raw.fc, raw.qtc)
    d = hp.spectrum
    assert max(abs(1 - d.current / (1j * tau * d.hz * 0.001 * 2.83))) > 1.01
    assert d.cutoffs != raw.spectrum.cutoffs and d.zmin != raw.spectrum.zmin


@pytest.mark.parametrize("loss", [0.0, 1 / 7])
def test_butterworth_polynomial(loss: float) -> None:
    # Match the denominator coefficients. A shunt leak also changes the numerator.
    d = sqrt(4 + 2 * sqrt(2)) - loss
    alpha = sqrt(2) - d * loss
    original = replace(T, qes=1 / (d - 1 / 4))
    ql = 1 / loss if loss else None
    a = fit(original, ql)
    if not loss:
        assert (
            a.exact
            and a.fb == 30
            and a.volume == pytest.approx(0.05 / alpha, rel=1e-14)
        )
    else:
        assert not a.exact
    result = predict(original, Drive(0.05 / alpha), Vent(30, 0.003, 1, ql))
    data = result.spectrum
    assert data
    x = data.hz / 30
    reference = x**8 / (1 + x**8) * (1 + (loss / x) ** 2)
    gain = RHO * 30 * sqrt(0.05 / K) * sqrt(tau * 30 * (d - 0.25) / 6)
    np.testing.assert_allclose(
        abs(data.pressure_per_volt / gain) ** 2, reference, rtol=3e-13, atol=0
    )


@pytest.mark.parametrize(
    "q,fs,vas", [(0.24, 28, 0.02), (0.4, 30, 0.05), (0.48, 50, 0.012)]
)
@pytest.mark.parametrize("rs", [0, 0.5])
def test_fit_neighborhood(q: float, fs: float, vas: float, rs: float) -> None:
    t = replace(T, qes=1 / (1 / q - 0.25), fs_hz=fs, vas_m3=vas)
    a = fit(t, referred_ohm=rs)
    damping = 0.25 + (1 / q - 0.25) * 6 / (6 + rs)
    # Independent impedance-domain computation of the score.
    x = np.geomspace(0.55, 4, 49)
    s = 1j * x

    def cost(volume: float, fb: float, corner: float) -> float:
        b = fb / fs
        y = s + b / 7 + b * b / s
        flow = 1 / (s + damping + 1 / s + vas / volume / y)
        db = 20 * np.log10(abs(s * flow * (1 - b * b / (s * y))))
        error = db + 10 * np.log10(1 + (corner / (x * fs)) ** 8)
        return float(
            np.mean(error**2)
            + sum(max(0, float(x)) ** 2 for x in db)
            + 0.04 * np.log2(volume * corner / (vas * fs))
        )

    target = cost(a.volume, a.fb, a.corner)
    for i, j, k in product([0.99, 1.0, 1.01], repeat=3):
        assert cost(a.volume * i, a.fb * j, a.corner * k) >= target - 1e-10
    assert fit(t, 12, 30, 60, referred_ohm=rs) != a


def test_advice() -> None:
    assert not recommend(replace(T, vas_m3=None)).ready
    assert not recommend(replace(T, qts=0.63)).choices
    assert recommend(replace(T, fs_hz=20)).choices == (Principle.CLOSED,)
    assert recommend(replace(T, fs_hz=55, vas_m3=0.01)).first == Principle.REFLEX
    assert recommend(T).choices == (Principle.CLOSED, Principle.REFLEX)
    for t in (replace(T, qes=1.0), replace(T, fs_hz=400), replace(T, qts=0.64)):
        with pytest.raises(ValueError):
            fit(t)


def test_resistance_reference() -> None:
    from loudspeakerstudio.simulation.driver_parameters import effective_qts

    t = replace(T, qes=0.4)
    qes = 0.4 * 6.5 / 6
    assert qes == pytest.approx(0.4333333333, abs=1e-10)
    assert effective_qts(t, 0.5) == pytest.approx(0.3909774436, abs=1e-10)
    d = Drive(0.03, resistance_ohm=0.5)
    assert 2.83 / (1 + d.feed(8)[0]) == pytest.approx(2.663529411764706, rel=1e-14)
    for s, p in [(1, 1), (2, 1), (1, 2), (2, 3)]:
        q = 1 / (1 / 4 + 6 / (0.4 * (6 + 0.5 * p / s)))
        pred = predict(t, replace(d, series=s, parallel=p))
        assert pred.qtc == pytest.approx(q * sqrt(1 + s * p * 0.05 / 0.03), rel=1e-13)
        assert pred.driver.parameters.re_ohm == 6
    assert fit(t, referred_ohm=0.5) != fit(t)
    for rs in [-1, np.nan, np.inf]:
        with pytest.raises(ValueError):
            Drive(0.03, resistance_ohm=rs)
