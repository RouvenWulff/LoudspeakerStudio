"""Direct pressure and force balance, independent of the normalized solver."""

from dataclasses import replace
from math import pi, sqrt, tau

import numpy as np
import pytest
from test_closed_box import BL, RHO, C, K, M, R, T, V
from test_enclosure_tuning import BOX, RECT, ROUND, TARGET

from loudspeakerstudio.models.ports import Port, port_result
from loudspeakerstudio.simulation.bass_reflex import Network, Vent
from loudspeakerstudio.simulation.closed_box import Drive, predict
from loudspeakerstudio.simulation.voice_coil import select_coil


@pytest.mark.parametrize(
    "series,parallel,ports",
    [(1, 1, 1), (2, 1, 1), (1, 2, 2), (2, 2, 2), (2, 3, 2), (3, 2, 3)],
)
@pytest.mark.parametrize(
    "le,ql,qa,qp",
    [
        (0, None, None, None),
        (0.0007, 7, None, None),
        (0.001, 12, 35, 55),
        (0, None, 2, 1),
    ],
)
def test_force_balance(
    series: int,
    parallel: int,
    ports: int,
    le: float,
    ql: float | None,
    qa: float | None,
    qp: float | None,
) -> None:
    n = series * parallel
    area = pi * 0.03**2
    inertance = RHO * 0.203047 / (ports * area)
    cb = V.volume_m3 / K
    wb = 1 / sqrt(inertance * cb)
    rp = inertance * wb / qp if qp else 0
    ra = 1 / (wb * cb * qa) if qa else 0
    gl = wb * cb / ql if ql else 0
    vent = Vent(wb / tau, ports * area, ports, ql, qa, qp)
    drive = Drive(0.025, 3.8, series, parallel)
    d = predict(replace(T, le_h=le), drive, vent).spectrum
    assert d and d.reflex and d.velocity is not None and d.displacement is not None
    b = d.reflex
    assert d.excursion_peak is not None

    def solve(f: float) -> tuple[complex, complex, complex, complex]:
        s = 1j * tau * f
        rows = [
            [6 + s * le, BL, 0, 0],
            [-BL, R + s * M + 1 / (s * C), -0.022, 0],
            [0, n * 0.022, gl + 1 / (ra + 1 / (s * cb)), 1],
            [0, 0, -1, rp + s * inertance],
        ]
        i, v, p, u = np.linalg.solve(rows, [3.8 / series, 0, 0, 0])
        return i, v, p, u

    for j in np.unique(
        np.r_[np.arange(0, len(d.hz), 53), np.argmin(abs(d.hz - wb / tau))]
    ):
        f = float(d.hz[j])
        s = 1j * tau * f
        i, v, p, u = solve(f)
        q = n * 0.022 * v
        rad = RHO * s / (2 * pi)
        check = [
            (d.current[j], i * parallel),
            (d.driver_current[j], i),
            (d.impedance[j], 3.8 / (i * parallel)),
            (d.velocity[j], v),
            (d.displacement[j], v / s),
            (d.volume_velocity[j], q),
            (b.driver_pressure[j], rad * q),
            (b.port_pressure[j], rad * u),
            (d.pressure[j], rad * (q + u)),
            (d.pressure_per_volt[j], rad * (q + u) / 3.8),
            (b.port_flow[j], u),
            (b.flow_each[j], u / ports),
            (b.speed_peak[j], sqrt(2) * abs(u) / (area * ports)),
            (d.excursion_peak[j], sqrt(2) * abs(v / s)),
        ]
        for actual, expected in check:
            assert actual == pytest.approx(expected, rel=2e-10, abs=2e-12)

        def pressure(hz: float) -> complex:
            _, speed, _, flow = solve(hz)
            return 1j * hz * RHO * (n * 0.022 * speed + flow)

        step = 1e-5 * f
        delay = -np.angle(pressure(f + step) / pressure(f - step)) / (2 * tau * step)
        assert d.delay_s[j] == pytest.approx(delay, abs=2e-9)
        losses = (
            n * (6 * abs(i) ** 2 + R * abs(v) ** 2)
            + gl * abs(p) ** 2
            + rp * abs(u) ** 2
            + ra * abs(p / (ra + 1 / (s * cb))) ** 2
        )
        assert 3.8 * d.current[j].real == pytest.approx(losses, rel=1e-10)
    assert np.min(d.impedance.real) >= 6 * series / parallel - 1e-12


def test_nulls_limits_and_scaling() -> None:
    vent = Vent(35, 0.003, 1, None)
    a = predict(T, V, vent).spectrum
    b = predict(T, replace(V, voltage_rms_v=5.66), vent).spectrum
    assert a and b and a.reflex and b.reflex
    assert a.reflex.excursion_dip_hz == pytest.approx(35)
    assert len(a.reflex.resonances) == 3
    assert a.reflex.resonances[1] == pytest.approx((35, 6))
    assert abs(a.pressure[0]) < 0.1 * abs(a.reflex.port_pressure[0])
    assert abs(a.volume_velocity[np.argmin(abs(a.hz - 35))]) < 1e-15
    assert a.excursion_peak is not None and b.excursion_peak is not None
    for one, two in (
        (a.pressure, b.pressure),
        (a.reflex.driver_pressure, b.reflex.driver_pressure),
        (a.reflex.port_pressure, b.reflex.port_pressure),
        (a.reflex.speed_peak, b.reflex.speed_peak),
        (a.excursion_peak, b.excursion_peak),
    ):
        np.testing.assert_array_equal(two, 2 * one)
    np.testing.assert_array_equal(a.impedance, b.impedance)
    np.testing.assert_allclose(b.spl - a.spl, 6.02059991328, atol=1e-10, rtol=0)
    damped = predict(T, V, replace(vent, ql=0.2)).spectrum
    assert damped and damped.reflex and not damped.reflex.resonances
    ws = tau * 30
    network = Network(
        ws, ws / 4, ws * 9 / 4, select_coil(T), 2 * ws**2, tau * 35, 0, 0, 0
    )
    hz = np.array([0.001, 0.002])
    for load, ratio in (
        (network, 16),
        (replace(network, resistance=50), 8),
        (replace(network, resistance=50, leak=10), 4),
    ):
        state = load.evaluate(hz)
        levels = abs(hz**2 * state.total / state.determinant)
        assert levels[1] / levels[0] == pytest.approx(ratio, rel=2e-6)
    # Zero neck admittance (infinite inertance), no parasitic losses.
    closed = predict(T, V).spectrum
    assert closed
    state = replace(network, wb=0).evaluate(closed.hz)
    np.testing.assert_allclose(state.z * 6, closed.impedance, rtol=1e-12)
    factor = RHO * BL * 0.022 / (tau * 6 * M)
    h = factor * (1j * tau * closed.hz) ** 2 * state.total / state.determinant
    np.testing.assert_allclose(h, closed.pressure_per_volt, rtol=1e-12)


@pytest.mark.parametrize(
    "port",
    [
        ROUND,
        RECT,
        replace(ROUND, mode=TARGET, target_hz=38),
        replace(ROUND, diameter_m=0.001),
        replace(ROUND, diameter_m=0.28),
    ],
)
@pytest.mark.parametrize("volume", [0.005, 0.035, 0.15])
def test_real_geometry(port: Port, volume: float) -> None:
    from decimal import Decimal

    r = port_result(port, BOX, Decimal(str(volume)), direct=True)
    if volume == 0.15 and port.mode == TARGET:
        # Even zero physical length would exceed the required inertance.
        assert r.impossible and not r.fb_hz and "non-positive" in r.error
        return
    assert r.fb_hz and r.area_m2
    vent = Vent(r.fb_hz, float(r.area_m2), port.count)
    driver = replace(T, z1k_ohm=9, z10k_ohm=24)
    p = predict(driver, Drive(volume), vent)
    assert p.coil and p.coil.model == "Leach"
    assert p.spectrum and p.spectrum.reflex and p.fc is None
    d = p.spectrum
    assert d.reflex
    np.testing.assert_allclose(
        d.reflex.driver_pressure + d.reflex.port_pressure, d.pressure, atol=1e-13
    )
    assert np.all(np.isfinite(d.delay_s))
