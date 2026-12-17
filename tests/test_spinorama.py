"""Independent patterns and point probes for the full-space Spinorama curves."""

from math import atan, cos, fsum, inf, log10, pi, radians, sin, sqrt, tan

import numpy as np
import pytest
from numpy.testing import assert_allclose, assert_array_equal
from test_summation import H, V, calculate, record, setup_drivers

from loudspeakerstudio.simulation import ReferenceGroup
from loudspeakerstudio.simulation.spatial import (
    Direction,
    DirectionalResponse,
    Real,
    SpatialReference,
    energetic_average,
)
from loudspeakerstudio.simulation.spinorama import (
    SOUND_POWER_WEIGHTS,
    Curve,
    Spinorama,
    spinorama,
)

AXIS = Direction(V, 360)
BACK = Direction(V, -180)
ALL = [AXIS, BACK] + [
    Direction(p, sign * a)
    for a in range(10, 180, 10)
    for sign in (1, -1)
    for p in (H, V)
]
WINDOW = [AXIS, Direction(V, 10), Direction(V, -10)] + [
    Direction(H, a) for a in [-30, -20, -10, 10, 20, 30]
]
GROUPS = {
    "floor": [Direction(V, a) for a in [-40, -30, -20]],
    "ceiling": [Direction(V, a) for a in [60, 50, 40]],
    "front": [d for d in WINDOW if d.plane == H or d == AXIS],
    "side": [Direction(H, a) for a in [-80, -70, -60, -50, -40, 40, 50, 60, 70, 80]],
    "rear": [BACK, Direction(H, 90), Direction(H, -90)],
}
REF = SpatialReference(ReferenceGroup("fixture", "known"), False)
HZ = [100, 1000]


def response(d: Direction, level: float = 0) -> DirectionalResponse:
    return DirectionalResponse(d, REF, HZ, [level, level])


def levels(curve: Curve) -> Real:
    assert curve.reason is None
    data = curve.level_db
    assert data is not None
    return data


def curves(s: Spinorama) -> tuple[Curve, ...]:
    return (
        s.on_axis,
        s.listening_window,
        s.early_reflections,
        s.sound_power,
        s.spdi,
        s.erdi,
        s.pir,
    )


def geometric(d: Direction) -> float:
    # Rectangular pyramid formula atan(x*y/sqrt(1+x*x+y*y)).
    def sector(degrees: int) -> float:
        if degrees == 90:
            return 1 / 8
        x = tan(radians(degrees))
        return atan(x * x / sqrt(1 + 2 * x * x)) / (4 * pi)

    a = int(abs(d.angle_deg)) % 180
    a = min(a, 180 - a)
    if a == 90:
        return 2 * (sector(90) - sector(85))
    return sector(a + 5) - sector(max(0, a - 5))


def test_physical_weights_and_normalization() -> None:
    weights = {d.key: w for d, w in SOUND_POWER_WEIGHTS}
    assert len(weights) == len(SOUND_POWER_WEIGHTS) == 70
    assert set(weights) == {d.key for d in ALL}
    assert fsum(weights.values()) == pytest.approx(0.996373088, abs=2e-16, rel=0)
    for d in ALL:
        assert abs(weights[d.key] - geometric(d)) < 5.1e-10
    assert weights[AXIS.key] == weights[BACK.key] == 0.000604486
    assert weights[Direction(V, -170).key] == 0.004730189
    assert weights[Direction(H, 90).key] == 0.019629373


@pytest.mark.parametrize("direction", ALL)
def test_individual_direction(direction: Direction) -> None:
    # Exactly one nonzero pressure. This also distinguishes squared weights.
    s = spinorama([response(d, 0 if d == direction else -inf) for d in ALL])
    expected = geometric(direction)
    if direction in (AXIS, BACK):
        expected = 0.000604486
    assert_allclose(
        10 ** (levels(s.sound_power) / 10) * 0.996373088, expected, rtol=0, atol=5.1e-10
    )
    if direction in WINDOW:
        assert_allclose(levels(s.listening_window), -10 * log10(9), rtol=0, atol=2e-14)
    else:
        assert_array_equal(levels(s.listening_window), -inf)
    group = next((ds for ds in GROUPS.values() if direction in ds), None)
    if group:
        assert_allclose(
            levels(s.early_reflections), -10 * log10(5 * len(group)), rtol=0, atol=2e-14
        )
    else:
        assert_array_equal(levels(s.early_reflections), -inf)


@pytest.mark.parametrize("level", [80.0, 1e308, -1e308])
def test_isotropic(level: float) -> None:
    result = spinorama([response(d, level) for d in ALL])
    for c in curves(result):
        assert c.reference == REF
        assert_array_equal(c.frequency_hz, HZ)
        assert_array_equal(levels(c), 0 if c in (result.spdi, result.erdi) else level)
        assert not levels(c).flags.writeable


def test_window_domain_and_partial_coverage() -> None:
    s = spinorama([response(d, 20 if d == Direction(H, -20) else 0) for d in WINDOW])
    expected = 10 * log10(108 / 9)
    assert_allclose(levels(s.listening_window), expected, rtol=0, atol=1e-13)
    assert expected > 20 * log10(18 / 9) > 20 / 9
    assert_array_equal(levels(s.on_axis), 0)
    for c in curves(s)[2:]:
        assert c.reason and c.level_db is None


def test_group_mean_not_pooled_or_extended_rear() -> None:
    data = [
        response(d, 10 * log10(i))
        for i, ds in enumerate(GROUPS.values(), 1)
        for d in ds
    ]
    s = spinorama(data + [response(Direction(H, 100), 110)])
    for i, name in enumerate(GROUPS, 1):
        assert_allclose(levels(s.groups[name]), 10 * log10(i), rtol=0, atol=1e-13)
    assert_allclose(levels(s.early_reflections), 10 * log10(3), rtol=0, atol=1e-13)
    pooled = (3 + 6 + 21 + 40 + 15) / 26
    assert pooled > 3.25
    assert s.sound_power.reason and s.listening_window.reason


def test_asymmetric_and_derived_curves() -> None:
    # Independent linear energies. Excess energy 8 at V+10 and 3 at H-60.
    energy = {Direction(V, 10): 9, Direction(H, -60): 4}
    data = [response(d, 10 * log10(energy.get(d, 1))) for d in ALL]
    s = spinorama(data)
    lw = 17 / 9
    er = 1 + 3 / 50
    sp = 1 + (8 * 0.004730189 + 3 * 0.018165962) / 0.996373088
    pir = (12 * lw + 44 * er + 44 * sp) / 100
    for c, q in zip(curves(s), [1, lw, er, sp, lw / sp, lw / er, pir], strict=True):
        assert_allclose(levels(c), 10 * log10(q), rtol=0, atol=4e-14)
    assert s.pir.inputs == (s.listening_window, s.early_reflections, s.sound_power)
    assert s.erdi.inputs == (s.listening_window, s.early_reflections)
    assert abs(10 * log10(pir) - (1.2 * log10(lw) + 4.4 * log10(er * sp))) > 0.05
    scaled = energetic_average([(d, w * 1e250) for d, w in SOUND_POWER_WEIGHTS], data)
    assert_allclose(scaled.level_db, levels(s.sound_power), rtol=0, atol=1e-12)


def test_dipole_discrete_quadrature() -> None:
    def db(d: Direction) -> float:
        return (
            -inf
            if abs(d.angle_deg) == 90
            else 20 * log10(abs(cos(radians(d.angle_deg))))
        )

    s = spinorama([response(d, db(d)) for d in ALL])
    discrete = fsum(geometric(d) * cos(radians(d.angle_deg)) ** 2 for d in ALL) / fsum(
        geometric(d) for d in ALL
    )
    assert_allclose(10 ** (levels(s.sound_power) / 10), discrete, rtol=0, atol=5e-9)
    assert 0.028 < discrete - 1 / 3 < 0.029


def test_order_offset_and_extra_observations() -> None:
    data = [response(d, 17 * sin(radians(d.angle_deg))) for d in ALL]
    base = spinorama(data)
    extra = response(Direction(H, 15), 1e300)
    other = spinorama([extra, extra, *reversed(data)])
    assert other.duplicate_keys == {extra.direction.key}
    shifted = spinorama(
        [response(r.direction, float(r.level_db[0]) + 120) for r in data]
    )
    for a, b, c in zip(curves(base), curves(other), curves(shifted), strict=True):
        assert_array_equal(levels(a), levels(b))
        offset = 0 if a in (base.spdi, base.erdi) else 120
        assert_allclose(levels(a) + offset, levels(c), rtol=0, atol=1e-13)


def test_independent_support_and_duplicates() -> None:
    assert all(c.reason for c in curves(spinorama([])))
    axis = response(AXIS)
    a = spinorama([axis])
    assert a.on_axis.average and a.on_axis.average.contributions[0][0] is axis
    data = [response(d) for d in ALL if d != Direction(V, -150)]
    s = spinorama(data)
    assert s.sound_power.reason and s.pir.reason and s.spdi.reason
    assert_array_equal(levels(s.erdi), 0)
    for alias in (Direction(H, -180), Direction(H, 180), Direction(V, 180)):
        conflict = spinorama([response(d) for d in ALL] + [response(alias, 99)])
        assert "Multiple" in str(conflict.sound_power.reason)
        assert conflict.early_reflections.reason
        assert_array_equal(levels(conflict.listening_window), 0)


@pytest.mark.parametrize(
    "grid,ref",
    [
        ([100, 200], REF),
        (HZ, SpatialReference(REF.group, True)),
        (HZ, SpatialReference(ReferenceGroup("other", "known"), False)),
    ],
)
def test_incompatible_inputs(grid: list[int], ref: SpatialReference) -> None:
    d = Direction(V, 10)
    s = spinorama(
        [response(x) for x in ALL if d != x]
        + [DirectionalResponse(d, ref, grid, [0, 0])]
    )
    assert s.listening_window.reason and s.sound_power.reason
    assert s.spdi.reason and s.erdi.reason and s.pir.reason
    assert_array_equal(levels(s.early_reflections), 0)


def test_zero_energy_indices_and_extreme_offset() -> None:
    d = Direction(V, 10)
    data = [
        DirectionalResponse(x, REF, HZ, [-inf, 1e308 if x == d else -inf]) for x in ALL
    ]
    s = spinorama(data)
    for c in (s.spdi, s.erdi):
        assert np.isnan(levels(c)[0])
    assert levels(s.erdi)[1] == inf
    assert levels(s.spdi)[1] == pytest.approx(
        10 * log10(0.996373088 / (9 * 0.004730189)), rel=0, abs=1e-13
    )
    assert_array_equal(levels(s.pir), [-inf, 1e308])
    back = spinorama([response(x, 0 if x == BACK else -inf) for x in ALL])
    assert_array_equal(levels(back.spdi), -inf)
    assert_array_equal(levels(back.erdi), -inf)


def test_two_way_coherent_interference() -> None:
    # Equal drivers sum constructively on axis, cancel via opposite phase elsewhere.
    p, e = setup_drivers(
        [record(0, 80, d.plane, d.angle_deg) for d in WINDOW],
        [record(0 if d == AXIS else 180, 80, d.plane, d.angle_deg) for d in WINDOW],
    )
    data = [
        DirectionalResponse.from_sum(calculate(p, e, d.plane, d.angle_deg), REF.group)
        for d in WINDOW
    ]
    s = spinorama(data)
    assert_allclose(levels(s.on_axis), 80 + 10 * log10(4), rtol=0, atol=3e-13)
    assert_allclose(
        levels(s.listening_window), 80 + 10 * log10(4 / 9), rtol=0, atol=3e-13
    )
    assert s.listening_window.reference and s.listening_window.reference.absolute
    assert (
        s.on_axis.average
        and s.on_axis.average.contributions[0][0].source is data[0].source
    )


def test_unrepresentable_index_and_mixed_frequency_bins() -> None:
    data = [
        DirectionalResponse(d, REF, HZ, [-1e308 if d in WINDOW else 1e308, -10000])
        for d in ALL
    ]
    s = spinorama(data)
    for curve in (s.spdi, s.erdi):
        assert curve.reason and "outside float64" in curve.reason
        assert curve.level_db is None
    assert levels(s.pir)[1] == -10000
    assert levels(s.pir)[0] == 1e308


@pytest.mark.parametrize("value", [np.nan, np.inf])
def test_invalid_levels_rejected_at_boundary(value: float) -> None:
    with pytest.raises(ValueError):
        spinorama([response(AXIS, value)])
