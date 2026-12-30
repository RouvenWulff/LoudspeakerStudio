"""Exact three-path sums, quadrant handling and spatial energy controls."""

from fractions import Fraction
from itertools import permutations
from math import fsum, ldexp, log, nextafter

import numpy as np
import pytest

from loudspeakerstudio.simulation.impedance import _phasors
from loudspeakerstudio.simulation.sonogram import Sonogram
from loudspeakerstudio.simulation.spatial import _mean
from loudspeakerstudio.simulation.summation import _stream_sum, _three_way


def test_three_way_halfway_tails_and_cancellation() -> None:
    half = ldexp(1.0, -53)
    tiny = nextafter(0.0, 1.0)
    cases = [
        (1.0, half, tiny),
        (1.0, half, -tiny),
        (nextafter(1.0, 2.0), half, -tiny),
        (-1.0, -half, -tiny),
        (1.0, -half / 2, -tiny),
        (1e300, 1e-300, -1e300),
        (tiny, tiny, -tiny),
        (-0.0, -0.0, -0.0),
    ]
    triples = [order for case in cases for order in permutations(case)]
    exact = np.array([float(sum(map(Fraction, t))) for t in triples])
    components = np.asarray(triples).T
    paths = [x + 1j * x[::-1] for x in components]
    result = _three_way(*paths)
    assert result.real.tobytes() == exact.tobytes()
    assert result.imag.tobytes() == exact[::-1].tobytes()


def test_three_way_matches_stream_for_widely_separated_exponents() -> None:
    rng = np.random.default_rng(9521)
    shape = (3, 16384)
    series = np.ldexp(rng.uniform(-1, 1, shape), rng.integers(-1074, 1022, shape))
    series[2, ::7] = -series[0, ::7]
    paths = list(series.view(np.complex128))
    assert _three_way(*paths).tobytes() == _stream_sum(paths).tobytes()


@pytest.mark.parametrize("size", [2047, 2048, 2049, 8193, 65535])
def test_three_way_block_boundaries(size: int) -> None:
    rng = np.random.default_rng(9521)
    paths = rng.normal(size=(3, size * 2)).view(np.complex128)
    paths[2, ::2048] = -paths[0, ::2048]
    paths[1, 2047::2048] = -paths[0, 2047::2048]
    assert _three_way(*paths).tobytes() == _stream_sum(list(paths)).tobytes()


def test_recording_conditions_skip_unknowns_and_prioritize_distance() -> None:
    from dataclasses import replace

    from loudspeakerstudio.models.measurement_evidence import Conditions, mismatch
    from loudspeakerstudio.models.specifications import Setup

    unknown = Conditions(None, "", Setup.UNKNOWN, "", None, None, False)
    first, second = [setup for setup in Setup if setup is not Setup.UNKNOWN][:2]
    base = Conditions(1.0, "A", first, "A", 0.1, 0.2, False)
    assert mismatch([unknown, base, unknown]) == ""
    for item in (
        replace(base, reference="B"),
        replace(base, setup=second),
        replace(base, axis="B"),
        replace(base, width=0.2),
        replace(base, height=0.3),
    ):
        for records in permutations((base, unknown, item)):
            assert mismatch(records) == "incompatible_recordings"
            assert (
                mismatch((*records, replace(base, distance=2)))
                == "incompatible_distance"
            )


def test_phase_quadrants_and_projection_limits() -> None:
    angles = np.arange(-720, 721, 90, dtype=np.float64)
    expected = np.array([1.0, 1j, -1.0, -1j] * 4 + [1.0])
    np.testing.assert_array_equal(_phasors(np.ones_like(angles), angles), expected)
    with pytest.raises(ValueError, match="underflow"):
        _phasors(np.array([nextafter(0.0, 1.0)]), np.array([1.0]))


def test_energy_matches_individual_columns_with_silence() -> None:
    rng = np.random.default_rng(818)
    levels = rng.normal(85, 15, (142, 73))
    weights = rng.random(142)
    correction = np.zeros(levels.shape[1])
    dense = _mean(levels, weights, correction=correction)
    sparse = _mean(np.column_stack((levels, np.full(142, -np.inf))), weights)
    assert sparse[-1] == -np.inf
    assert dense.tobytes() == sparse[:-1].tobytes()
    independent = np.array(
        [
            10
            * log(
                fsum(w * 10 ** (x / 10) for w, x in zip(weights, col, strict=True))
                / fsum(weights),
                10,
            )
            for col in levels.T
        ]
    )
    np.testing.assert_allclose(dense, independent, atol=2e-13, rtol=0)


def test_normalization_distinguishes_overflow_and_nulls() -> None:
    maximum = float(np.finfo(float).max)
    levels = np.array([[maximum, -maximum, -np.inf, np.nan, 0.0]])
    reference = np.array([-maximum, maximum, 0.0, 0.0, -np.inf])
    np.testing.assert_array_equal(
        Sonogram.normalize(levels, reference),
        [[np.nan, np.nan, -np.inf, np.nan, np.nan]],
    )


def test_equilibration_owns_normalized_matrix() -> None:
    from loudspeakerstudio.simulation._mna import _equilibrate

    a = np.array([[[1 + 1j, 7j], [3 - 1j, 5j]]])
    b = np.array([[1 - 2j, 7 + 4j]])
    a.flags.writeable = b.flags.writeable = False
    envelope = np.array([[[2.0, 7.0], [4.0, 5.0]]])
    matrix, rhs, row, col = _equilibrate(a, envelope, b)
    np.testing.assert_array_equal(row, [[7, 5]])
    np.testing.assert_array_equal(col, [[0.8, 1]])
    assert not np.shares_memory(a, matrix)
    assert not np.shares_memory(b, rhs)
    for part in (np.real, np.imag):
        expected = part(a) / row[..., None] / col[:, None, :]
        np.testing.assert_array_equal(part(matrix), expected)
        np.testing.assert_array_equal(part(rhs), part(b) / row)
