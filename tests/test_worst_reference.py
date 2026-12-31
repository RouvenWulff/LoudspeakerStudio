"""Direct circuit identities and independent witnesses for tolerance envelopes."""

from dataclasses import replace
from decimal import Decimal, localcontext
from math import log10, tau

import numpy as np
import pytest
from numpy.testing import assert_allclose, assert_array_equal
from numpy.typing import NDArray
from test_active_network import measured, project, speaker
from test_network import A, B, C, F, G, cap, circuit, coil, r, source
from test_tolerance_reference import DB_ATOL, study

from loudspeakerstudio import models as m
from loudspeakerstudio.application.tolerance import Analysis
from loudspeakerstudio.simulation import solve_network

type Vector = NDArray[np.float64]


def replay(a: Analysis, offsets: Vector, levels: Vector) -> None:
    """Check all coordinates and replay several full, frequency-independent trials."""
    assert offsets.shape == (len(a.parts), len(a.hz))
    assert np.all(np.abs(offsets) <= 1)
    for i in (0, len(a.hz) // 2, len(a.hz) - 1):
        fixed = {
            part.component_id: float(offsets[k, i]) for k, part in enumerate(a.parts)
        }
        assert_allclose(a.trial(fixed)[i], levels[i], rtol=0, atol=DB_ATOL)


def test_ten_ohm_counterexample_and_loaded_divider() -> None:
    # First measure across R2 with no extra load at all. The partial
    # derivatives of R2/(R1+R2) have opposite signs throughout the box.
    cases = (
        (10, 10, "-6.020599913"),
        (9, 9, "-6.020599913"),
        (11, 11, "-6.020599913"),
        (9, 11, "-5.192746210"),
        (11, 9, "-6.935749724"),
    )
    for x, y, published in cases:
        with localcontext() as ctx:
            ctx.prec = 55
            db = 20 * (Decimal(y) / Decimal(x + y)).log10()
            assert f"{db:.9f}" == published
        net = circuit(source(1), r("R1", x, A, B), r("R2", y, B, G))
        volts = solve_network(net, F).node_voltages_v[B]
        assert_allclose(20 * np.log10(abs(volts)), float(db), rtol=0, atol=2e-14)

    # The acoustic solver has a real 8-ohm load in parallel with R2.
    # This changes the levels but preserves strict opposite monotonicity.
    d = measured("Driver")
    upper = replace(r("R1", 10, A, B), tolerance_percent=10)
    lower = replace(r("R2", 10, B, G), tolerance_percent=10)
    a = study(project(circuit(source(), upper, lower, speaker(d)), d))
    result = a.worst_case()
    for x, y, levels, offsets in (
        (11, 9, result.lower, result.low_offsets),
        (9, 11, result.upper, result.high_offsets),
    ):
        z = 8 * y / (8 + y)
        assert_allclose(levels, 80 + 20 * log10(z / (x + z)), rtol=0, atol=DB_ATOL)
        assert_array_equal(offsets[0], x - 10)
        assert_array_equal(offsets[1], y - 10)
        replay(a, offsets, levels)


@pytest.mark.parametrize("kind", ["RC", "RL"])
def test_first_order_box_with_fixed_losses(kind: str) -> None:
    load = measured("Driver")
    resistor = replace(r("R", 4, A, C), tolerance_percent=10)
    reactive = (
        replace(cap(C, B), esr_ohm=0.25, tolerance_percent=20)
        if kind == "RC"
        else replace(coil(C, B), dcr_ohm=0.25, tolerance_percent=20)
    )
    a = study(project(circuit(source(), resistor, reactive, speaker(load)), load))
    x = tau * a.hz
    result = a.worst_case()
    for sign, levels, offsets in (
        (1, result.lower, result.low_offsets),
        (-1, result.upper, result.high_offsets),
    ):
        reactance = (
            1 / (x * 1e-5 * (1 - sign * 0.2))
            if kind == "RC"
            else x * 1e-3 * (1 + sign * 0.2)
        )
        expected = 80 + 20 * np.log10(8 / np.hypot(12.25 + sign * 0.4, reactance))
        assert_allclose(levels, expected, rtol=0, atol=DB_ATOL)
        replay(a, offsets, levels)


@pytest.mark.parametrize("notch", [False, True])
def test_two_variable_resonance_has_exact_continuous_reference(notch: bool) -> None:
    load = measured("Driver")
    inductance = 0.03
    capacitance = 1 / ((tau * 1280) ** 2 * inductance * 1.137)
    first, last = (B, G) if notch else (A, B)
    inductive = replace(
        coil(first, C), inductance_h=inductance, dcr_ohm=0.4, tolerance_percent=20
    )
    c = replace(
        cap(C, last), capacitance_f=capacitance, esr_ohm=0.1, tolerance_percent=20
    )
    feed = (r("R", 8, A, B),) if notch else ()
    a = study(project(circuit(source(), inductive, c, *feed, speaker(load)), load))
    w = tau * a.hz

    def reactance(x: float | Vector, y: float | Vector) -> Vector:
        return np.asarray(
            w * inductance * (1 + 0.2 * x) - 1 / (w * capacitance * (1 + 0.2 * y)),
            dtype=float,
        )

    def level(x: Vector) -> Vector:
        # At the notch the series LC is in parallel with the 8-ohm load,
        # driven through 8 ohms. |H|² increases with X². The ordinary series
        # branch has |H|² decreasing with X².
        z = 0.5 + 1j * x
        h = z / (8 + 2 * z) if notch else 8 / (8 + z)
        return np.asarray(80 + 20 * np.log10(abs(h)), dtype=float)

    # X is continuous and increases in both variables. Closest to zero is
    # either a boundary or an exact interior resonance, jointly tuned.
    lo, hi = reactance(-1, -1), reactance(1, 1)
    near = np.clip(np.zeros_like(w), lo, hi)
    far = np.maximum(abs(lo), abs(hi))
    assert np.count_nonzero(near == 0) > 20
    assert far[0] == abs(lo[0]) and far[-1] == abs(hi[-1])
    near_level, far_level = level(near), level(far)
    mc = a.monte_carlo(100, seed=93)
    result = a.worst_case(mc)
    assert np.all(result.lower <= mc.levels.min(axis=0))
    assert np.all(result.upper >= mc.levels.max(axis=0))
    for offsets, levels, reference in (
        (result.low_offsets, result.lower, np.minimum(near_level, far_level)),
        (result.high_offsets, result.upper, np.maximum(near_level, far_level)),
    ):
        replay(a, offsets, levels)
        assert_allclose(level(reactance(*offsets)), levels, rtol=0, atol=DB_ATOL)
        assert_allclose(levels, reference, rtol=0, atol=DB_ATOL)
    i = int(np.argmin(abs(a.hz - 1280)))
    corners = [level(reactance(x, y))[i] for x in (-1, 1) for y in (-1, 1)]
    assert min(abs(near_level[i] - v) for v in corners) > 4

    for row in a.sensitivity():
        if row.component_id == inductive.component_id:
            low, high = reactance(-1, 0), reactance(1, 0)
        else:
            low, high = reactance(0, -1), reactance(0, 1)
        best = level(np.clip(np.zeros_like(w), low, high))
        opposite = level(np.maximum(abs(low), abs(high)))
        nominal = level(reactance(0, 0))
        expected = np.maximum(abs(best - nominal), abs(opposite - nominal))
        assert_allclose(row.deviation, expected, rtol=0, atol=DB_ATOL)


def test_two_drivers_with_opposing_phase_and_delay() -> None:
    first = measured("One")
    second = replace(
        measured("Two", phase=-18),
        settings=m.DriverSimulationSettings(time_offset_s=14e-6),
    )
    inverted = replace(
        speaker(second), positive_node_id=C, polarity=m.Polarity.INVERTED
    )
    one = replace(r("R1", 8, A, B), tolerance_percent=25)
    two = replace(r("R2", 9, A, C), tolerance_percent=25)
    a = study(
        project(circuit(source(), one, two, speaker(first), inverted), first, second)
    )
    phi = np.deg2rad(18) + tau * a.hz * 14e-6
    factor = np.exp(-1j * phi)
    result = a.worst_case()

    # With real divider gains u, v, squared magnitude is a convex
    # quadratic u²+v²−2uv cos(phi). Its unconstrained stationary point
    # (0,0) is outside the positive gain intervals. Minimize each edge
    # by orthogonal projection. The maximum is at a vertex.
    left = (8 / 18, 8 / 14)
    right = (8 / 19.25, 8 / 14.75)
    corners = [abs(x - y * factor) for x in left for y in right]
    projected = [abs(x - np.clip(x * np.cos(phi), *right) * factor) for x in left]
    projected.extend(abs(np.clip(y * np.cos(phi), *left) - y * factor) for y in right)
    expected = 80 + 20 * np.log10(np.min(projected, axis=0))
    assert expected[0] < 80 + 20 * np.log10(min(c[0] for c in corners))
    assert_allclose(result.lower, expected, rtol=0, atol=DB_ATOL)
    assert_allclose(
        result.upper, 80 + 20 * np.log10(np.max(corners, axis=0)), rtol=0, atol=DB_ATOL
    )
    for offsets, levels in (
        (result.low_offsets, result.lower),
        (result.high_offsets, result.upper),
    ):
        replay(a, offsets, levels)
        u = 8 / (16 + 2 * offsets[0])
        v = 8 / (17 + 2.25 * offsets[1])
        assert_allclose(
            80 + 20 * np.log10(abs(u - v * factor)), levels, rtol=0, atol=DB_ATOL
        )

    # Direct 1001 by 1001 meshes include corners and use no search logic.
    grid = np.linspace(-1, 1, 1001)
    for i in (0, len(a.hz) // 2, len(a.hz) - 1):
        dense = 80 + 20 * np.log10(
            abs(8 / (16 + 2 * grid[:, None]) - 8 * factor[i] / (17 + 2.25 * grid))
        )
        assert -DB_ATOL <= dense.min() - result.lower[i] < 2e-5
        assert_allclose(dense.max(), result.upper[i], rtol=0, atol=DB_ATOL)


def test_deep_interior_cancellation_and_excluded_parts() -> None:
    # The imaginary part of the second, inverted driver is the only
    # surviving pressure at the interior minimum of this one-dimensional box.
    first, second = measured("First"), measured("Second", phase=1e-5)
    inverted = replace(
        speaker(second), positive_node_id=C, polarity=m.Polarity.INVERTED
    )
    variable = replace(r("R1", 8, A, B), tolerance_percent=20)
    fixed = replace(r("R2", 8.7, A, C), tolerance_percent=0)
    open_part = replace(
        cap(A, B), state=m.ComponentState.OPEN_CIRCUIT, tolerance_percent=20
    )
    floating = m.Resistor(reference="R3", resistance_ohm=50, tolerance_percent=3)
    a = study(
        project(
            circuit(
                source(), variable, fixed, open_part, floating, speaker(first), inverted
            ),
            first,
            second,
        )
    )
    assert a.parts == (variable,)
    other = 8 / 16.7 * np.exp(1j * np.deg2rad(1e-5))
    result = a.worst_case()
    best = (8 / other.real - 16) / 1.6
    assert -1 < best < 1
    assert_allclose(result.low_offsets[0], best, rtol=0, atol=2e-12)
    assert_allclose(
        result.lower, 80 + 20 * np.log10(abs(other.imag)), rtol=0, atol=DB_ATOL
    )
    assert_allclose(
        result.upper, 80 + 20 * np.log10(abs(8 / 14.4 - other)), rtol=0, atol=DB_ATOL
    )
    replay(a, result.low_offsets, result.lower)


@pytest.mark.parametrize("normal", [False, True])
def test_sampled_notch_and_interpolated_order_statistics(normal: bool) -> None:
    load = measured("Driver")
    inductor = replace(coil(B, C), dcr_ohm=0.1, tolerance_percent=5)
    capacitor = replace(cap(C, G), esr_ohm=0.15, tolerance_percent=20)
    a = study(
        project(
            circuit(source(), r("R", 8, A, B), inductor, capacitor, speaker(load)), load
        )
    )

    def offsets(part: m.Inductor | m.Capacitor) -> Vector:
        rng = np.random.Generator(np.random.PCG64([658, part.component_id.int]))
        if normal:
            x = rng.normal(size=512)
            return np.asarray(x[abs(x) <= 3][:100, None] / 3, dtype=float)
        return np.asarray(2 * rng.random((100, 1)) - 1, dtype=float)

    jw = 1j * tau * a.hz
    branch = (
        0.25
        + jw * 1e-3 * (1 + 0.05 * offsets(inductor))
        + 1 / (jw * 1e-5 * (1 + 0.20 * offsets(capacitor)))
    )
    expected = 80 + 20 * np.log10(abs(branch / (8 + 2 * branch)))
    samples = a.monte_carlo(100, 658, normal)
    assert_allclose(samples.levels, expected, rtol=0, atol=DB_ATOL)
    ordered = np.sort(expected, axis=0)
    for coverage, k, weight in ((50, 24, 0.75), (95, 2, 0.475), (100, 0, 0.0)):
        shown = samples.display(coverage)
        for actual, values in ((shown.lower, ordered), (shown.upper, ordered[::-1])):
            ref = (1 - weight) * values[k] + weight * values[k + 1]
            assert_allclose(actual, ref, rtol=0, atol=DB_ATOL)


def test_rounding_at_nearly_full_tolerance_preserves_feasible_witness() -> None:
    # Largest binary64 percentage below 100. Evaluating (1 - percent/100)
    # directly loses a substantial fraction of the allowed minimum resistance.
    percent = float(np.nextafter(100.0, 0.0))
    driver = measured("One")
    part = replace(r("R", 1e12, A, B), tolerance_percent=percent)
    a = study(project(circuit(source(), part, speaker(driver)), driver))
    with localcontext() as ctx:
        ctx.prec = 55
        smallest = Decimal(10) ** 12 * (100 - Decimal.from_float(percent)) / 100
        expected = float(80 + 20 * (8 / (8 + smallest)).log10())
    result = a.worst_case()
    assert_array_equal(result.high_offsets, -1.0)
    assert_allclose(result.upper, expected, rtol=0, atol=DB_ATOL)
    replay(a, result.high_offsets, result.upper)
