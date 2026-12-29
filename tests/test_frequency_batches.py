"""Keep frequency slicing numerically and diagnostically transparent."""

from unittest.mock import patch

import numpy as np
import pytest
from test_network import A, B, G, circuit, coil, r, source

from loudspeakerstudio.simulation import _mna, solve_network


@pytest.mark.parametrize("size", [255, 256, 511, 1024, 2049])
def test_frequency_order_and_serial_fallback(size: int) -> None:
    network = circuit(source(), coil(A, B), r("R", 8, B, G))
    hz = np.geomspace(20, 20000, size)
    with _mna._batch_slot:
        serial = solve_network(network, hz)
    result = solve_network(network, hz)
    assert serial == result
    expected = 12 * 8 / (8 + 2j * np.pi * hz * 0.001)
    np.testing.assert_allclose(
        result.node_voltages_v[B], expected, rtol=2e-12, atol=2e-14
    )


@pytest.mark.parametrize("index", [0, 170, 171, 342, 514])
def test_singular_sample_keeps_its_global_index(index: int) -> None:
    a = np.ones((515, 1, 1), dtype=np.complex128)
    a[index] = 0
    rhs = np.ones((515, 1), dtype=np.complex128)
    with pytest.raises(_mna.NumericalFailure) as failure:
        _mna._linear_solve(a, np.abs(a), rhs, 1)
    assert failure.value.code == "singular"
    assert failure.value.sample == index
    assert not _mna._batch_slot.locked()


def test_worker_failure_is_replayed_in_original_order() -> None:
    a = np.arange(1, 516, dtype=np.complex128).reshape(-1, 1, 1)
    rhs = np.ones((515, 1), dtype=np.complex128)
    svd = np.linalg.svd

    def reject(matrix: _mna.Complex, *, compute_uv: bool) -> _mna.Real:
        if np.any(matrix == 201):
            raise np.linalg.LinAlgError("Injected factorization failure")
        return svd(matrix, compute_uv=False)

    with (
        patch.object(np.linalg, "svd", reject),
        pytest.raises(_mna.NumericalFailure) as failure,
    ):
        _mna._linear_solve(a, np.abs(a), rhs, 1)
    assert (failure.value.code, failure.value.sample) == ("factorization", 200)
    assert not _mna._batch_slot.locked()
    result = _mna._linear_solve(a, np.abs(a), rhs, 1)
    np.testing.assert_array_equal(result, np.linalg.solve(a, rhs[..., None])[..., 0])
