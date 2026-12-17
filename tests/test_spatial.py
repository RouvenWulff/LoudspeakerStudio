"""Analytical spatial references, independent of any Spinorama metric."""

from decimal import Decimal, localcontext
from math import inf, log10, nan, pi

import numpy as np
import pytest
from numpy.testing import assert_allclose, assert_array_equal
from test_summation import H, V, calculate, record, setup_drivers

from loudspeakerstudio.models._numeric import Samples
from loudspeakerstudio.simulation import (
    AcousticReference,
    ReferenceGroup,
    SummationReference,
)
from loudspeakerstudio.simulation.spatial import (
    Direction,
    DirectionalResponse,
    SpatialReference,
    energetic_average,
    solid_angle_sr,
)

A = Direction(H, 0)
B = Direction(V, -17.25)
C = Direction(H, 71)
GROUP = ReferenceGroup("same system at 2 m", "known")
REF = SpatialReference(GROUP, True)
GRID = [100, 200, 400]
MAX = float(np.finfo(float).max)
TINY = float(np.nextafter(0.0, 1.0))


def spectrum(
    direction: Direction,
    levels: Samples,
    hz: Samples = GRID,
    ref: SpatialReference = REF,
) -> DirectionalResponse:
    return DirectionalResponse(direction, ref, hz, levels)


def test_isotropic_irregular_and_immutable() -> None:
    levels = np.array([63.25, -inf, 87.5])
    directions = [A, B, C, Direction(H, -88.02), Direction(V, 145)]
    data = [spectrum(d, levels) for d in directions]
    weights = [(d, i + 1) for i, d in enumerate(directions)]
    result = energetic_average(weights, data)
    levels[:] = 0
    assert_array_equal(result.level_db, [63.25, -inf, 87.5])
    assert result.reference == REF
    assert len(result.contributions) == 5
    for view in (result.frequency_hz, result.level_db, data[0].level_db):
        with pytest.raises(ValueError):
            view.setflags(write=True)


@pytest.mark.parametrize("scale", [1.0, 1e-300, 1e300])
@pytest.mark.parametrize("shift", [0.0, 80.0, -180.0])
def test_known_energies_and_invariances(scale: float, shift: float) -> None:
    # Linear squared pressures [1, 100, 0] and [10, 0, 0].
    data = [
        spectrum(A, np.array([0, 20, -inf]) + shift),
        spectrum(B, np.array([10, -inf, -inf]) + shift),
    ]
    weights = [(A, scale), (B, 3 * scale)]
    result = energetic_average(weights, data)
    expected = [10 * log10(31 / 4) + shift, 10 * log10(25) + shift, -inf]
    assert_allclose(result.level_db, expected, rtol=0, atol=1e-12)
    reverse = energetic_average(weights[::-1], data[::-1])
    assert_array_equal(result.level_db, reverse.level_db)


def test_equal_weights_and_missing_zero_weight() -> None:
    result = energetic_average(
        [(A, 1), (B, 1), (C, 0)], [spectrum(A, [0, -inf, 10]), spectrum(B, [10, 0, 0])]
    )
    assert_allclose(result.level_db, 10 * np.log10([5.5, 0.5, 5.5]), rtol=0, atol=1e-14)
    assert len(result.contributions) == 2


def test_silence() -> None:
    result = energetic_average([(A, 1)], [spectrum(A, [-inf] * 3)])
    assert_array_equal(result.level_db, [-inf] * 3)


def test_extreme_levels_and_overflowing_weight_sum() -> None:
    result = energetic_average(
        [(A, MAX), (B, MAX)],
        [spectrum(A, [MAX, -MAX, -10000]), spectrum(B, [-MAX, -MAX, -inf])],
    )
    assert_array_equal(result.level_db, [MAX, -MAX, -10000 - 10 * log10(2)])


def test_tiny_weight_can_dominate() -> None:
    # Independent high-precision direct power calculation including a close tie.
    result = energetic_average(
        [(A, MAX), (B, TINY)],
        [spectrum(A, [0, 0, -inf]), spectrum(B, [7000, 6316, -7000])],
    )
    with localcontext() as ctx:
        ctx.prec = 70
        a, b = Decimal(MAX), Decimal(TINY)
        expected = []
        for power, level in [(1, 7000), (1, 6316), (0, -7000)]:
            mean = (a * power + b * Decimal(10) ** (Decimal(level) / 10)) / (a + b)
            expected.append(float(10 * mean.log10()))
    assert_allclose(result.level_db, expected, rtol=0, atol=3e-12)


@pytest.mark.parametrize("weight", [-1, -TINY, nan, inf, -inf, True, 0])
def test_bad_weight(weight: float) -> None:
    with pytest.raises(ValueError):
        energetic_average([(A, weight)], [spectrum(A, GRID)])


@pytest.mark.parametrize(
    "levels",
    [
        [nan, 1, 2],
        [inf, 1, 2],
        [True, -inf, 0],
        [1j, 2, 3],
        [1],
        np.ma.array(np.array(GRID), mask=[False, True, False]),
    ],
)
def test_bad_level_even_at_zero_weight(levels: Samples) -> None:
    with pytest.raises(ValueError):
        energetic_average([(A, 1), (B, 0)], [spectrum(A, GRID), spectrum(B, levels)])


@pytest.mark.parametrize("grid", [[0, 1, 2], [3, 2, 1], [1, 1, 2], [1, nan, 2], []])
def test_invalid_grid(grid: list[float]) -> None:
    with pytest.raises(ValueError):
        spectrum(A, grid, grid)


@pytest.mark.parametrize("grid", [[100, 300, 400], [100, 200], [500, 600], [400]])
def test_require_same_grid(grid: list[float]) -> None:
    with pytest.raises(ValueError, match="common frequency"):
        energetic_average(
            [(A, 1), (B, 1)], [spectrum(A, GRID), spectrum(B, grid, grid)]
        )


def test_missing_support_cannot_be_renormalized() -> None:
    with pytest.raises(ValueError, match="Missing"):
        energetic_average([(A, 1), (B, TINY)], [spectrum(A, GRID)])
    with pytest.raises(ValueError, match="Unrequested"):
        energetic_average([(A, 1)], [spectrum(B, GRID)])
    with pytest.raises(ValueError, match="positive"):
        energetic_average([], [])


@pytest.mark.parametrize(
    ("a", "b"),
    [
        (A, Direction(V, -0.0)),
        (A, Direction(H, 360)),
        (Direction(H, 180), Direction(V, -180)),
        (Direction(V, 180), Direction(V, -180)),
        (B, Direction(V, 342.75)),
    ],
)
def test_aliases_and_contradictions(a: Direction, b: Direction) -> None:
    original = spectrum(b, GRID)
    assert energetic_average([(a, 1)], [original]).contributions[0][0].direction == b
    with pytest.raises(ValueError, match="Duplicate"):
        energetic_average([(a, 1), (b, 1)], [original])
    for levels in (GRID, [0, 0, 0]):
        with pytest.raises(ValueError, match="Multiple observations"):
            energetic_average([(a, 1)], [original, spectrum(a, levels)])


def test_no_snapping_or_mirroring() -> None:
    directions = [
        A,
        Direction(H, -TINY),
        Direction(H, TINY),
        Direction(V, TINY),
        Direction(V, 180),
        Direction(H, np.nextafter(180.0, 0.0)),
    ]
    assert len({d.key for d in directions}) == len(directions)
    with pytest.raises(ValueError):
        Direction(H, inf)


@pytest.mark.parametrize(
    "reference",
    [
        SpatialReference(GROUP, False),
        SpatialReference(ReferenceGroup("other", "known"), True),
        SpatialReference(ReferenceGroup(GROUP.name, "assumed"), True),
    ],
)
def test_incompatible_references(reference: SpatialReference) -> None:
    with pytest.raises(ValueError, match="Incompatible"):
        energetic_average(
            [(A, 1), (B, 1)], [spectrum(A, GRID), spectrum(B, GRID, ref=reference)]
        )


def test_compatible_relative_magnitudes() -> None:
    ref = SpatialReference(ReferenceGroup("relative", "assumed"), False)
    result = energetic_average(
        [(A, 1), (B, 1)], [spectrum(A, GRID, ref=ref), spectrum(B, GRID, ref=ref)]
    )
    assert result.reference == ref
    assert_array_equal(result.level_db, GRID)


def test_coherent_first_then_energetic() -> None:
    # In phase at A, in quadrature at B. Relative energies 4 and 2.
    p, e = setup_drivers(
        [record(), record(0, 80, V, -17.25)], [record(), record(90, 80, V, -17.25)]
    )
    sums = [calculate(p, e, d.plane, d.angle_deg) for d in (A, B)]
    data = [DirectionalResponse.from_sum(s, GROUP) for s in sums]
    result = energetic_average([(A, 1), (B, 1)], data)
    assert_allclose(result.level_db, 80 + 10 * log10(3), rtol=0, atol=3e-13)
    assert data[1].source is sums[1]
    with pytest.raises(ValueError, match="unavailable"):
        DirectionalResponse.from_sum(calculate(p, e, H, 71), GROUP)
    other, electrical = setup_drivers([record(0, 80, V, -17.25)])
    different = DirectionalResponse.from_sum(
        calculate(other, electrical, V, -17.25), GROUP
    )
    with pytest.raises(ValueError, match="project or version"):
        energetic_average([(A, 1), (B, 1)], [data[0], different])


def test_sphere_octant_and_small_cap() -> None:
    assert solid_angle_sr(0, pi, 2 * pi) == 4 * pi
    assert solid_angle_sr(0, pi / 2, pi / 2) == pytest.approx(pi / 2, rel=1e-15, abs=0)
    # Leading cap area pi*r^2. Relative correction below 1e-20.
    assert solid_angle_sr(0, 1e-10, 2 * pi) == pytest.approx(
        pi * 1e-20, rel=1e-15, abs=0
    )


@pytest.mark.parametrize(
    "bounds",
    [
        (0, 0, 1),
        (1, 0, 1),
        (-1, 1, 1),
        (0, 4, 1),
        (0, 1, 0),
        (0, 1, 7),
        (0, inf, 1),
        (0, TINY, 1),
    ],
)
def test_bad_cell(bounds: tuple[float, float, float]) -> None:
    with pytest.raises(ValueError):
        solid_angle_sr(*bounds)


def test_spatial_group_cannot_override_conflicting_engine_references() -> None:
    p, e = setup_drivers([record(), record(0, 80, V, -17.25)])

    def response(d: Direction, voltage: float, name: str) -> DirectionalResponse:
        ref = SummationReference(
            acoustic=AcousticReference(voltage_rms_v=voltage, preserve_level=True),
            timing=GROUP,
            amplitude=ReferenceGroup(name, "known"),
        )
        return DirectionalResponse.from_sum(
            calculate(p, e, d.plane, d.angle_deg, ref), GROUP
        )

    a = response(A, 1, "same")
    weights = [(A, 1), (B, 1)]
    with pytest.raises(ValueError, match="excitation"):
        energetic_average(weights, [a, response(B, 2, "same")])
    with pytest.raises(ValueError, match="amplitude"):
        energetic_average(weights, [a, response(B, 1, "other")])
    result = energetic_average(weights, [a, response(B, 1, "same")])
    assert_allclose(result.level_db, 80, rtol=0, atol=2e-13)
