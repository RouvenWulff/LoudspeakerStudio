"""Independent divider, resonance and loaded bridge solutions in relative dB."""

from dataclasses import replace
from itertools import product
from math import tau
from uuid import uuid4

import numpy as np
import pytest
from numpy.testing import assert_allclose, assert_array_equal
from numpy.typing import NDArray
from test_active_network import measured, project, speaker
from test_network import A, B, C, D, G, cap, circuit, coil, r, source

from loudspeakerstudio import models as m
from loudspeakerstudio.application.coils import new_inductor
from loudspeakerstudio.application.simulation import WorkspaceSimulation
from loudspeakerstudio.application.tolerance import Analysis

type Values = NDArray[np.float64]
DB_ATOL = 2e-10


def study(p: m.Project) -> Analysis:
    owner = WorkspaceSimulation()
    owner.refresh(p)
    return Analysis(p, owner)


@pytest.mark.parametrize("kind", ["RL", "RC"])
def test_series_dividers_keep_auto_dcr_and_esr(kind: str) -> None:
    load = measured("Driver")
    variable: m.Inductor | m.Capacitor
    if kind == "RL":
        variable = replace(new_inductor("L"), positive_node_id=A, negative_node_id=B)
        assert variable.coil and variable.coil.auto_dcr and variable.dcr_ohm
        loss = float(variable.dcr_ohm)
    else:
        variable = replace(cap(A, B), esr_ohm=0.36, tolerance_percent=12.5)
        loss = 0.36
    a = study(project(circuit(source(), variable, speaker(load)), load))
    jw = 1j * tau * a.hz
    lo, hi = a.endpoints(variable.component_id)
    for result, sign in ((lo, -1), (a.nominal, 0), (hi, 1)):
        z = (
            jw * 1e-3 * (1 + sign * 0.03)
            if kind == "RL"
            else 1 / (jw * 10e-6 * (1 + sign * 0.125))
        )
        expected = 80 + 20 * np.log10(abs(8 / (8 + loss + z)))
        assert_allclose(result, expected, rtol=0, atol=DB_ATOL)


@pytest.mark.parametrize("vary_l", [True, False])
def test_series_resonance_inside_limits_and_crossing(vary_l: bool) -> None:
    # Tune resonance to a non-grid fraction of the allowed component interval.
    # A pure endpoint or midpoint scan misses the maximum near 1280 Hz.
    load = measured("Driver")
    f = 1280.0
    inductance = 0.030
    capacitance = 1 / ((tau * f) ** 2 * inductance * 1.137)
    inductor = replace(
        coil(A, C),
        inductance_h=inductance,
        dcr_ohm=0.4,
        tolerance_percent=20 if vary_l else 0,
    )
    c = replace(
        cap(C, B),
        capacitance_f=capacitance,
        esr_ohm=0.1,
        tolerance_percent=0 if vary_l else 20,
    )
    a = study(project(circuit(source(), inductor, c, speaker(load)), load))
    uid = inductor.component_id if vary_l else c.component_id
    w = tau * a.hz

    def divider(scale: float | Values) -> Values:
        x = w * inductance * (scale if vary_l else 1)
        x -= 1 / (w * capacitance * (1 if vary_l else scale))
        return np.asarray(80 + 20 * np.log10(8 / np.hypot(8.5, x)), dtype=np.float64)

    left, right = divider(0.8), divider(1.2)
    assert np.any(left > right) and np.any(left < right)
    assert_allclose(a.endpoints(uid), (left, right), rtol=0, atol=DB_ATOL)
    nominal = divider(1.0)
    corners = np.array([left, nominal, right])
    low, high = a.limits()
    assert_allclose(low, corners.min(axis=0), rtol=0, atol=DB_ATOL)
    assert_allclose(high, corners.max(axis=0), rtol=0, atol=DB_ATOL)
    # Minimum |reactance| occurs at resonance or the nearer boundary.
    tuning = 1 / (w**2 * inductance * capacitance)
    best = divider(np.clip(tuning, 0.8, 1.2))
    i = int(np.argmin(abs(a.hz - f)))
    assert best[i] > high[i] + 4
    expected = np.maximum(nominal - low, best - nominal)
    (row,) = a.sensitivity()
    assert_allclose(row.deviation, expected, rtol=0, atol=DB_ATOL)
    assert row.peak == pytest.approx(expected.max(), abs=DB_ATOL, rel=0)
    assert row.frequency == a.hz[expected.argmax()]


def test_coherent_sum_across_a_loaded_bridge() -> None:
    # Thevenin sources on each side of the bridge, with driver 2 already
    # loading the left side. Driver 1 spans the floating differential output.
    d1 = measured("Bridge", phase=25)
    record = m.ImpedanceMeasurement([20, 20000], [6.5, 12], [-18, 30])
    d1 = replace(
        d1,
        definition=replace(d1.definition, impedance_measurement=record),
        settings=m.DriverSimulationSettings(
            time_offset_s=130e-6, level_adjustment_db=-3
        ),
    )
    d2 = measured("Shunt", phase=-12)
    bridge = replace(speaker(d1), negative_node_id=C, polarity=m.Polarity.INVERTED)
    resistance = replace(r("R", 4.7, A, B), tolerance_percent=2)
    inductor = replace(coil(A, C), dcr_ohm=0.21, tolerance_percent=3)
    c = replace(cap(C, G), esr_ohm=0.12, tolerance_percent=10)
    p = project(circuit(source(), resistance, inductor, c, bridge, speaker(d2)), d1, d2)
    a = study(p)
    f = a.hz
    jw = 1j * tau * f
    terminals = np.array([6.5, 12]) * np.exp(1j * np.deg2rad([-18, 30]))
    z = np.interp(np.log(f), np.log([20, 20000]), terminals)

    def reference(x: float, y: float, t: float) -> Values:
        r1 = 4.7 * (1 + 0.02 * x)
        zl = 0.21 + jw * 1e-3 * (1 + 0.03 * y)
        zc = 0.12 + 1 / (jw * 1e-5 * (1 + 0.10 * t))
        left = 8 / (8 + r1)
        right = zc / (zl + zc)
        current = (left - right) / (left * r1 + z + zl * right)
        low = (left - current * left * r1) * np.exp(-1j * np.deg2rad(12))
        high = current * z * 10 ** (-3 / 20) * np.exp(1j * np.deg2rad(25) - jw * 130e-6)
        return np.asarray(80 + 20 * np.log10(abs(low - high)), dtype=np.float64)

    bounds = [reference(0, 0, 0)]
    assert_allclose(a.nominal, bounds[0], rtol=0, atol=DB_ATOL)
    for x, y, t in product((-1.0, 1.0), repeat=3):
        bounds.append(reference(x, y, t))
    lo, hi = a.limits()
    assert_allclose(lo, np.min(bounds, axis=0), rtol=0, atol=DB_ATOL)
    assert_allclose(hi, np.max(bounds, axis=0), rtol=0, atol=DB_ATOL)
    for x, y, t in ((-0.18, 0.72, 0.19), (0.32, -0.02, -0.83)):
        trial = a.trial(
            {resistance.component_id: x, inductor.component_id: y, c.component_id: t}
        )
        assert_allclose(trial, reference(x, y, t), rtol=0, atol=DB_ATOL)


def test_inactive_and_fixed_values_do_not_participate() -> None:
    load = measured("Driver")
    active = replace(r("R1", 1, A, C), tolerance_percent=99.99)
    zero = replace(r("R2", 2, C, D), tolerance_percent=0)
    unspecified = r("R3", 3, D, B)
    extra = uuid4()
    short = replace(
        coil(extra, A), state=m.ComponentState.BYPASSED, tolerance_percent=5
    )
    opened = replace(
        cap(A, G), state=m.ComponentState.OPEN_CIRCUIT, tolerance_percent=5
    )
    loose = m.Resistor(reference="R4", resistance_ohm=1, tolerance_percent=10)
    shunted = replace(r("R5", 2, A, extra), tolerance_percent=5)
    net = m.Circuit(
        ground_node_id=G,
        nodes=tuple(m.CircuitNode(node_id=uid) for uid in (A, B, C, D, G, extra)),
        components=(
            source(),
            replace(active, positive_node_id=extra),
            zero,
            unspecified,
            short,
            opened,
            loose,
            shunted,
            speaker(load),
        ),
    )
    a = study(project(net, load))
    assert [part.component_id for part in a.parts] == [active.component_id]
    fixed = a.endpoints(zero.component_id)
    assert_array_equal(fixed[0], a.nominal)
    assert_array_equal(fixed[1], a.nominal)
    with pytest.raises(ValueError):
        a.endpoints(unspecified.component_id)
    lo, hi = a.endpoints(active.component_id)
    for curve, value in ((lo, 0.0001), (hi, 1.9999)):
        assert_allclose(
            curve, 80 + 20 * np.log10(8 / (13 + value)), rtol=0, atol=DB_ATOL
        )


@pytest.mark.parametrize("phase", [0.0, 1e-6])
def test_cancellation_has_no_db_floor(phase: float) -> None:
    d1, d2 = measured("First"), measured("Second", phase=phase)
    variable = replace(r("R1", 8, A, B), tolerance_percent=20)
    opposite = replace(speaker(d2), positive_node_id=C, polarity=m.Polarity.INVERTED)
    a = study(
        project(
            circuit(source(), variable, r("R2", 8, A, C), speaker(d1), opposite), d1, d2
        )
    )
    (row,) = a.sensitivity()
    if phase == 0:
        assert np.isneginf(a.nominal).all()
        assert np.isnan(row.deviation).all()
        assert np.isnan(row.peak) and np.isnan(row.frequency)
        return
    nominal = 80 + 20 * np.log10(np.sin(np.deg2rad(phase) / 2))
    assert_allclose(a.nominal, nominal, rtol=0, atol=DB_ATOL)
    lower = 80 + 20 * np.log10(abs(8 / 14.4 - 0.5 * np.exp(1j * np.deg2rad(phase))))
    assert lower - nominal > 130
    assert_allclose(row.deviation, lower - nominal, rtol=0, atol=DB_ATOL)


def test_widely_separated_component_values() -> None:
    load = measured("Driver")
    variable = replace(cap(A, C), capacitance_f=47e-9, tolerance_percent=20)
    resistor = replace(r("R", 100_000, C, B), tolerance_percent=5)
    a = study(project(circuit(source(), variable, resistor, speaker(load)), load))
    result = a.trial({variable.component_id: 1, resistor.component_id: -1})
    expected = 80 + 20 * np.log10(
        abs(8 / (8 + 95_000 + 1 / (1j * tau * a.hz * 56.4e-9)))
    )
    assert_allclose(result, expected, rtol=0, atol=DB_ATOL)


def test_interior_resistor_cancellation() -> None:
    # Minimize distance from a real voltage divider to a complex constant
    # by matching the latter's real part. The imaginary part cannot cancel.
    phase = 1e-5
    d1, d2 = measured("One"), measured("Two", phase=phase)
    variable = replace(r("R1", 8, A, B), tolerance_percent=20)
    opposite = replace(speaker(d2), positive_node_id=C, polarity=m.Polarity.INVERTED)
    a = study(
        project(
            circuit(source(), variable, r("R2", 8.7, A, C), speaker(d1), opposite),
            d1,
            d2,
        )
    )
    other = 8 / 16.7 * np.exp(1j * np.deg2rad(phase))
    assert 6.4 < 8 / other.real - 8 < 9.6
    expected = 20 * np.log10(abs(0.5 - other) / other.imag)
    (row,) = a.sensitivity()
    assert_allclose(row.deviation, expected, rtol=0, atol=DB_ATOL)


def test_exact_interior_null_between_opposed_real_dividers() -> None:
    # Equal gains at R1 = R2. The fitted root may miss the exact value by a
    # few ulps and leave a nonzero residual in a subsequent circuit solve.
    d1, d2 = measured("One"), measured("Two")
    variable = replace(r("R1", 8, A, B), tolerance_percent=20)
    opposite = replace(speaker(d2), positive_node_id=C, polarity=m.Polarity.INVERTED)
    a = study(
        project(
            circuit(source(), variable, r("R2", 9.5, A, C), speaker(d1), opposite),
            d1,
            d2,
        )
    )
    assert np.isfinite(a.nominal).all()
    assert np.isneginf(a.trial({variable.component_id: 0.9375})).all()
    (row,) = a.sensitivity()
    assert np.isnan(row.deviation).all()
    assert np.isnan(row.peak) and np.isnan(row.frequency)


def test_rotated_opposed_dividers_warn_for_unresolved_extreme_ratios() -> None:
    d1, d2 = measured("One", phase=30), measured("Two", phase=30)
    variable = replace(r("R1", 8, A, B), tolerance_percent=20)
    opposite = replace(speaker(d2), positive_node_id=C, polarity=m.Polarity.INVERTED)
    a = study(
        project(
            circuit(source(), variable, r("R2", 9.5, A, C), speaker(d1), opposite),
            d1,
            d2,
        )
    )
    (row,) = a.sensitivity()
    assert np.isnan(row.peak) or row.precision_warning


def test_old_nominal_gain_is_rejected_even_when_circuit_matches() -> None:
    load = measured("Driver")
    variable = replace(r("R", 8, A, B), tolerance_percent=10)
    p = project(circuit(source(), variable, speaker(load)), load)
    owner = WorkspaceSimulation()
    owner.refresh(p)
    original = Analysis(p, owner)
    changed = p.set_driver_settings(
        load.driver_id, m.DriverSimulationSettings(level_adjustment_db=-3)
    )
    assert p.active_version.circuit == changed.active_version.circuit
    with pytest.raises(ValueError):
        Analysis(changed, owner)
    assert owner.current.acoustic and owner.current.acoustic.total
    assert_array_equal(owner.current.acoustic.total.level_db, original.nominal)
    owner.refresh(changed)
    updated = Analysis(changed, owner)
    assert_allclose(updated.nominal, original.nominal - 3, rtol=0, atol=DB_ATOL)
    assert_array_equal(updated.nominal, updated.trial({}))
