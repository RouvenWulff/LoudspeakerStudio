"""Distribution, streaming and independent whole-curve divider references."""

from concurrent.futures import CancelledError
from dataclasses import replace
from math import erf, sqrt
from unittest.mock import patch
from uuid import UUID

import numpy as np
import pytest
from numpy.testing import assert_allclose, assert_array_equal
from numpy.typing import NDArray
from test_active_network import measured, project, speaker
from test_network import A, B, circuit, r, source

from loudspeakerstudio.application.simulation import WorkspaceSimulation
from loudspeakerstudio.application.tolerance import Analysis, excessive
from loudspeakerstudio.simulation.passive_sweep import Sweep
from loudspeakerstudio.simulation.tolerance import central, standardized


@pytest.mark.parametrize("normal", [False, True])
def test_conditional_density_and_independent_streams(normal: bool) -> None:
    x, y = (standardized(91, UUID(int=i), 100_000, normal) for i in [3, 4])
    assert np.all(abs(x) < 1) and np.all(abs(y) < 1)
    assert abs(np.corrcoef(x, y)[0, 1]) < 0.015
    for limit in (0.1, 0.5, 0.75, 0.98):
        expected = erf(3 * limit / sqrt(2)) / erf(3 / sqrt(2)) if normal else limit
        assert abs(np.mean(abs(x) < limit) - expected) < 0.006
    assert_array_equal(x[:500], standardized(91, UUID(int=3), 500, normal))
    assert not np.array_equal(x, standardized(92, UUID(int=3), len(x), normal))


def test_quantiles_are_pointwise_linear_order_statistics() -> None:
    x = np.arange(100, dtype=float)
    a = np.stack([x, 99 - x, 2 * x], axis=1)
    for k, j in [(50, 24.75), (95, 2.475), (100, 0)]:
        lo, hi = central(a, k)
        assert_allclose(lo, [j, j, 2 * j], rtol=0, atol=5e-14)
        assert_allclose(hi, [99 - j, 99 - j, 198 - 2 * j], rtol=0, atol=5e-14)
    assert_array_equal(a[:, 0], x)


def divider(value: float, number: int = 1) -> Analysis:
    load = measured("D")
    resistors = [
        replace(
            r(f"R{i}", value, A, B),
            component_id=UUID(int=600 + i),
            tolerance_percent=10,
        )
        for i in range(number)
    ]
    p = project(circuit(source(), *resistors, speaker(load)), load)
    owner = WorkspaceSimulation()
    owner.refresh(p)
    return Analysis(p, owner)


@pytest.mark.parametrize("normal", [False, True])
def test_draws_are_constant_over_frequency_and_reused_on_edit(normal: bool) -> None:
    for nominal in (3.0, 5.0):
        a = divider(nominal)
        sample = a.monte_carlo(100, 109, normal)
        draws = standardized(109, UUID(int=600), 100, normal)
        reference = 80 + 20 * np.log10(8 / (8 + nominal * (1 + 0.1 * draws)))
        assert_allclose(
            sample.levels,
            np.broadcast_to(reference[:, None], sample.levels.shape),
            rtol=0,
            atol=2e-12,
        )
        assert len(sample.display(0).individuals) == 24
        assert_array_equal(a.trial({}), a.nominal)
        for i in (0, 49, 99):
            fresh = divider(nominal * (1 + 0.1 * draws[i]))
            assert_allclose(sample.levels[i], fresh.nominal, rtol=0, atol=2e-12)
        assert a.project.active_version.circuit == a.version.circuit


def test_cost_limit_and_cooperative_cancellation() -> None:
    assert not excessive(12)
    a = divider(4, 13)
    with pytest.raises(ValueError, match=r"8,192.*Monte Carlo"):
        a.limits()
    with pytest.raises(ValueError):
        a.monte_carlo(123)
    with pytest.raises(ValueError):
        a.trial({a.parts[0].component_id: 1.02})
    a.cancelled = lambda: True
    with pytest.raises(CancelledError):
        a.monte_carlo(10000)


def test_one_difficult_trial_does_not_change_other_solver_paths() -> None:
    a = divider(3.0)
    assert a._sweep
    offsets = np.array([[[-0.2], [0.2], [0.9], [0.5]]])
    expected = a._pressure(offsets)
    original = Sweep.pressure

    def difficult(plan: Sweep, x: NDArray[np.float64]) -> NDArray[np.complex128]:
        if (x == 0.9).any():
            raise FloatingPointError("ill-conditioned equivalent")
        return original(plan, x)

    with (
        patch.object(Sweep, "pressure", difficult),
        patch.object(a, "_compute", wraps=a._compute) as slow,
    ):
        got = a._pressure(offsets)
        assert slow.call_count == 1
    assert_array_equal(got[[0, 1, 3]], expected[[0, 1, 3]])
    assert_allclose(got[2], expected[2], atol=2e-11, rtol=0)
