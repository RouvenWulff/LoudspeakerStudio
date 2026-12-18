"""Portable current-balance regressions with independent reference networks."""

from fractions import Fraction
from itertools import permutations

import numpy as np
import pytest
from numpy.testing import assert_allclose, assert_array_equal
from test_network import A, G, circuit, driver, r, source

from loudspeakerstudio.simulation import (
    NetworkError,
    ResolvedImpedance,
    _mna,
    frequency_grid,
    solve_network,
)
from loudspeakerstudio.simulation._branch_residual import current_defect, voltage_tail


@pytest.mark.parametrize("capacitance", [1, 2.2, 4.7, 8.2, 10, 12, 22, 47, 100])
@pytest.mark.parametrize("complex_load", [False, True])
def test_attenuated_high_pass_on_common_return(
    capacitance: float, complex_load: bool
) -> None:
    # Series C, shunt L, series C and R feeding two parallel loads.
    # A separate series RL path draws a much larger current at low frequency.
    hz = frequency_grid()
    w = 2j * np.pi * hz
    driver_z = 6 + w * 1e-4 + 16 / (1 + 3j * (hz / 90 - 90 / hz)) if complex_load else 8
    tweeter = np.broadcast_to(driver_z, hz.shape)
    woofer = tweeter + 1
    z1, z2, z3 = 1 / (w * 1.8e-6), 0.33 + w * 680e-6, 1 / (w * capacitance * 1e-6)
    zl = 0.23 + w * 390e-6
    z = np.column_stack((z1, z2, z3, hz * 0 + 12, hz * 0 + 18, tweeter, zl, woofer))
    positive = np.array([0, 1, 1, 2, 3, 3, 0, 4, 0])
    negative = np.array([1, 5, 2, 3, 5, 5, 4, 5, 5])
    v, drops, currents = _mna.solve_batch(5, positive, negative, z, np.array([2.83j]))
    load = 18 * tweeter / (18 + tweeter)
    path = z3 + 12 + load
    parallel = path * z2 / (path + z2)
    high = 2.83j / (z1 + parallel)
    low = 2.83j / (zl + woofer)
    series = high * parallel / path
    terminal = series * load
    expected = np.column_stack(
        (
            high,
            high * parallel / z2,
            series,
            series,
            terminal / 18,
            terminal / tweeter,
            low,
            low,
            -(high + low),
        )
    )
    assert_allclose(currents, expected, rtol=2e-12, atol=0)
    assert_array_equal(drops, v[:, positive] - v[:, negative])
    _mna._validate(v, positive, negative, z, np.array([2.83j]), drops, currents)


@pytest.mark.parametrize("volts", [2.0**-12, 1.0, 128.0])
@pytest.mark.parametrize("offset", [1, 2.0**-16])
def test_complex_bridge_exact_rational_reference(volts: float, offset: float) -> None:
    # Four resistive arms, complex cross-link and a very light parallel load.
    # Thévenin reduction at the bridge terminals, exact on both Cartesian axes.
    u = Fraction(volts)
    last = 4 + Fraction(offset)
    left = u / 2
    right = u * last / (4 + last)
    resistance = 2 + 4 * last / (4 + last) + 3
    scale = (left - right) / (resistance**2 + 25)
    cross = complex(float(scale * resistance), float(-5 * scale))
    b = float(left) - 2 * cross
    c = float(right) + float(4 * last / (4 + last)) * cross
    small = volts / 2**25
    source_i = -((volts - b) / 4 + (volts - c) / 4 + small)
    z = np.array([4, 4, 4, float(last), 3 + 5j, 2**25], dtype=complex)
    expected = np.array(
        [
            (volts - b) / 4,
            b / 4,
            (volts - c) / 4,
            c / float(last),
            cross,
            small,
            source_i,
        ]
    )
    for order in permutations(range(3)):
        indices = np.array((*order, 3))
        for reverse in (False, True):
            loads = np.arange(6)[::-1] if reverse else np.arange(6)
            seq = np.append(loads, 6)
            pos = indices[[0, 1, 0, 2, 1, 0, 0]][seq]
            neg = indices[[1, 3, 2, 3, 2, 3, 3]][seq]
            v, drops, i = _mna.solve_batch(
                3, pos, neg, z[None, loads], np.array([volts + 0j])
            )
            assert_allclose(v[0, indices], [volts, b, c, 0], rtol=2e-12, atol=0)
            assert_allclose(i[0], expected[seq], rtol=2e-12, atol=volts * 2e-15)
            assert_allclose(i[0, seq == 5], small, rtol=2e-12, atol=0)
            assert_array_equal(drops, v[:, pos] - v[:, neg])


def test_defect_retains_complex_product_and_subtraction_tails() -> None:
    v = np.array([[1 + 1j]])
    n = np.array([[2.0**-57 - (2.0**-56) * 1j]])
    drop = v - n
    z = np.array([[3 + 4j]])
    i = drop / z
    tail = voltage_tail(v, n, drop)
    assert_array_equal(tail, -n)
    a, b = Fraction(i[0, 0].real), Fraction(i[0, 0].imag)
    x = 1 - Fraction(n[0, 0].real) - 3 * a + 4 * b
    y = 1 - Fraction(n[0, 0].imag) - 4 * a - 3 * b
    exact = complex(float((3 * x + 4 * y) / 25), float((3 * y - 4 * x) / 25))
    assert_allclose(current_defect(z, i, drop, tail), exact, rtol=5e-16, atol=0)


def test_refine_only_failed_rows_and_validate_real_outputs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    solve = _mna._linear_solve
    calls: list[int] = []
    original = current_defect

    def perturb(
        a: _mna.Complex, envelope: _mna.Real, b: _mna.Complex, branches: int
    ) -> _mna.Complex:
        result = solve(a, envelope, b, branches)
        result[1, -1] += 2.0**-49
        return result

    def observe(
        z: _mna.Complex, i: _mna.Complex, d: _mna.Complex, tail: _mna.Complex
    ) -> _mna.Complex:
        calls.append(len(z))
        return original(z, i, d, tail)

    monkeypatch.setattr(_mna, "current_defect", observe)
    parts = circuit(source(1), r("main", 1), r("light", 2**25))
    hz = [20, 200, 2000]
    control = solve_network(parts, hz)
    assert not calls
    monkeypatch.setattr(_mna, "_linear_solve", perturb)
    fixed = solve_network(parts, hz)
    assert calls == [1]
    for key, flow in fixed.branch_currents_a.items():
        assert_array_equal(flow, control.branch_currents_a[key])


def test_rounded_source_cannot_represent_tiny_parallel_load() -> None:
    # 1 + 2**-60 rounds to 1. KCL permits only 2**-86 A.
    d = driver(A, G)
    hz = [20, 100, 200, 1000]
    with pytest.raises(NetworkError, match="current_balance") as caught:
        solve_network(
            circuit(source(1), r("main", 1), d),
            hz,
            {d.component_id: ResolvedImpedance(hz, [2, 4, 2**60, 8])},
        )
    assert caught.value.frequency_hz == 200


def test_bad_correction_cannot_pass_as_a_solution(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    solve = np.linalg.solve
    calls = 0

    def corrupt(a: _mna.Complex, b: _mna.Complex) -> _mna.Complex:
        nonlocal calls
        calls += 1
        return solve(a, b) if calls == 1 else np.zeros_like(b)

    monkeypatch.setattr(np.linalg, "solve", corrupt)
    with pytest.raises(NetworkError, match="residual"):
        solve_network(circuit(source(1), r("main", 1), r("tiny", 2**60)), [20])
    assert calls == 2


def _mesh_reference(z: _mna.Complex, ways: int) -> _mna.Complex:
    """Independent loop currents for integer complex impedances and a 1 V drive."""
    count = 2 * ways - 1
    # Each outer loop passes down one filter and its driver. Each inner
    # loop crosses a link and returns through the two adjacent drivers.
    loops = np.zeros((len(z), count), dtype=int)
    for k in range(ways):
        loops[k, k] = loops[ways + k, k] = 1
    for k in range(ways - 1):
        loops[2 * ways + k, ways + k] = loops[ways + k + 1, ways + k] = 1
        loops[ways + k, ways + k] = -1
    matrix = loops.T @ (z[:, None] * loops)
    block = np.block([[matrix.real, -matrix.imag], [matrix.imag, matrix.real]])
    rows = [
        [Fraction(int(x)) for x in row] + [Fraction(int(j < ways))]
        for j, row in enumerate(block)
    ]
    # Positive branch resistances make the real part positive definite.
    # All entries and elimination steps are exact rational numbers.
    for j in range(len(rows)):
        pivot = rows[j][j]
        rows[j] = [value / pivot for value in rows[j]]
        for k, row in enumerate(rows):
            if k != j:
                rows[k] = [x - row[j] * y for x, y in zip(row, rows[j], strict=True)]
    values = np.array([row[-1] for row in rows], dtype=object)
    real = loops @ values[:count]
    imag = loops @ values[count:]
    return np.array([complex(a, b) for a, b in zip(real, imag, strict=True)])


@pytest.mark.parametrize("ways", [3, 4])
def test_linked_filters_against_exact_mesh_currents(ways: int) -> None:
    links = ways - 1
    z = np.array(
        [1 + 7j, 2 - 3j, 4 + 2j, 3 - 5j][:ways]
        + [7 + 2j, 6 - 1j, 5 + 3j, 9 - 4j][:ways]
        + [3 - 4j, 11 + 3j, 4 - 7j][:links]
    )
    expected = _mesh_reference(z, ways)
    nodes = np.arange(1, ways + 1)
    ground = ways + 1
    pos = np.concatenate((np.zeros(ways, dtype=int), nodes, nodes[:-1], [0, 0]))
    neg = np.concatenate((nodes, np.full(ways, ground), nodes[1:], [ground, ground]))
    small = 2.0**-25
    v, _, i = _mna.solve_batch(
        ground, pos, neg, np.append(z, 1 / small)[None, :], np.array([1 + 0j])
    )
    assert_allclose(i[0, :-2], expected, rtol=2e-12, atol=0)
    assert_allclose(i[0, -2], small, rtol=2e-12, atol=0)
    assert_allclose(i[0, -1], -sum(expected[:ways]) - small, rtol=2e-12, atol=0)
    assert_allclose(
        v[0, nodes], expected[ways : 2 * ways] * z[ways : 2 * ways], rtol=2e-12, atol=0
    )
