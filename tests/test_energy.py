"""Independent linear-energy checks for optional E90 system estimates."""

from math import cos, fsum, inf, log10, radians

import numpy as np
import pytest
from numpy.testing import assert_allclose, assert_array_equal
from test_angular import sample
from test_spinorama import (
    ALL,
    AXIS,
    BACK,
    HZ,
    REF,
    WINDOW,
    curves,
    levels,
    response,
)
from test_summation import H, V, calculate, record, setup_drivers

from loudspeakerstudio.simulation import ReferenceGroup
from loudspeakerstudio.simulation.angular import AngularResult, Observation, Symmetry
from loudspeakerstudio.simulation.energy import (
    FRONT,
    FRONT_WEIGHT,
    REAR_WEIGHT,
    RearEstimation,
    _correction,
    analyze_energy,
    analyze_sweep,
)
from loudspeakerstudio.simulation.spatial import (
    Direction,
    DirectionalResponse,
    SpatialReference,
)
from loudspeakerstudio.simulation.spinorama import SOUND_POWER_WEIGHTS, spinorama

E90 = RearEstimation.E90_V1
BOTH = Symmetry(horizontal=True, vertical=True)
FORWARD = [d for d in ALL if abs(d.key[1]) <= 90]
# Independent published weight sums including a single shared forward cell.
M = 0.537445290 / 0.996373088
SIDE_SHARE = 4 * 0.019629373 / 0.537445290


def side(d: Direction) -> bool:
    return abs(d.key[1]) == 90


def positive() -> list[Observation]:
    return [sample(0)] + [sample(a, plane=p) for p in (H, V) for a in range(15, 91, 15)]


def test_front_identity_and_weights() -> None:
    assert {d.key for d in FRONT} == {d.key for d in FORWARD}
    assert len(FRONT) == 37
    assert sum(map(side, FRONT)) == 4
    assert FRONT_WEIGHT == pytest.approx(M, abs=2e-16, rel=0)
    assert REAR_WEIGHT == pytest.approx(0.4605983477, abs=5e-11, rel=0)
    assert FRONT_WEIGHT + REAR_WEIGHT == 1
    assert fsum(w for _, w in SOUND_POWER_WEIGHTS) == 0.996373088


@pytest.mark.parametrize(
    ("side_db", "rear_db"), [(0, 0), (-1, -2), (-3, -6), (-6, -12), (-10, -20), (3, 3)]
)
@pytest.mark.parametrize("absolute", [False, True])
def test_known_side_to_front_ratios(side_db: int, rear_db: int, absolute: bool) -> None:
    # Construct F=1 including the four side cells, independently of E90.
    other = (1 - SIDE_SHARE * 10 ** (side_db / 10)) / (1 - SIDE_SHARE)
    offset = np.array([-80.0, 94.0])
    ref = SpatialReference(ReferenceGroup("aligned", "known"), absolute)
    data = [
        DirectionalResponse(
            d, ref, HZ, offset + (side_db if side(d) else 10 * log10(other))
        )
        for d in FORWARD
    ]
    a = analyze_energy(data, estimation=E90)
    correction = 10 * log10(M + (1 - M) * 10 ** (rear_db / 10))
    assert_allclose(levels(a.available_angle), offset, rtol=0, atol=4e-14)
    assert_allclose(
        levels(a.estimated_sound_power), offset + correction, rtol=0, atol=4e-14
    )
    assert_allclose(
        levels(a.estimated_spdi), 10 * log10(other) - correction, rtol=0, atol=3e-14
    )
    assert a.estimated_sound_power.reference == ref
    assert a.estimated_spdi.reference == ref
    assert_array_equal(a.estimated_spdi.frequency_hz, HZ)
    assert a.estimation.value == "E90-v1" and a.estimation.assumption
    assert a.required_front == FRONT and not a.missing_front
    assert a.supported_weight == FRONT_WEIGHT and a.unsupported_weight == REAR_WEIGHT


def test_unequal_sides_frequency_dependence_and_energy_sum() -> None:
    # Pressures vary independently on each side and at the common axis.
    values = {d.key: np.array([0.5, 2.0]) for d in FORWARD}
    values[AXIS.key] = np.array([3.0, 1.0])
    for i, d in enumerate(filter(side, FORWARD), 1):
        values[d.key] = np.array([i, i / 10])
    data = [
        DirectionalResponse(d, REF, HZ, 20 * np.log10(values[d.key])) for d in FORWARD
    ]
    front = (0.537445290 - 4 * 0.019629373 - 0.000604486) * np.array([0.25, 4])
    front += 0.000604486 * np.array([9.0, 1.0]) + 0.019629373 * np.array([30.0, 0.30])
    f = front / 0.537445290
    rear = np.array([7.5, 0.075**2 / f[1]])
    power = (front + 0.458927798 * rear) / 0.996373088
    a = analyze_energy(data[::-1], estimation=E90)
    assert_allclose(
        levels(a.estimated_sound_power), 10 * np.log10(power), atol=1e-14, rtol=0
    )
    assert_allclose(
        levels(a.estimated_spdi),
        10 * np.log10(np.array([11.0, 33.0]) / 9 / power),
        atol=2e-14,
        rtol=0,
    )
    assert a.available_angle.average is not None
    assert {r for r, _ in a.available_angle.average.contributions} == set(data)
    for c in [a.estimated_sound_power, a.estimated_spdi, a.available_angle]:
        with pytest.raises(ValueError):
            levels(c).setflags(write=True)


def test_zero_side_all_silent_and_silent_window() -> None:
    data = [
        DirectionalResponse(
            d,
            REF,
            [1, 2, 3],
            [-inf if side(d) else 0, -inf, -inf if d in WINDOW else 0],
        )
        for d in FORWARD
    ]
    a = analyze_energy(data, estimation=E90)
    partial = levels(a.available_angle)
    assert_allclose(partial[0], 10 * log10(1 - SIDE_SHARE), atol=1e-14, rtol=0)
    power = levels(a.estimated_sound_power)
    assert_allclose(power[0], 10 * log10(M * (1 - SIDE_SHARE)), atol=1e-14, rtol=0)
    assert partial[1] == power[1] == -inf
    index = levels(a.estimated_spdi)
    assert np.isnan(index[1]) and index[2] == -inf
    with pytest.raises(ValueError, match="silent front"):
        _correction(np.array([-inf]), np.array([0.0]))


@pytest.mark.parametrize(
    "offset", [1e4, -1e4, 1e280, -1e280, np.finfo(float).max, -np.finfo(float).max]
)
def test_extreme_common_offsets_retain_index(offset: float) -> None:
    data = [response(d, -inf if side(d) else offset) for d in FORWARD]
    a = analyze_energy(data, estimation=E90)
    change = 10 * log10(M * (1 - SIDE_SHARE))
    assert_allclose(
        levels(a.estimated_sound_power), offset + change, rtol=0, atol=3e-12
    )
    assert_allclose(levels(a.estimated_spdi), -change, rtol=0, atol=2e-14)


def test_extreme_ratios_do_not_destroy_available_results() -> None:
    limit = float(np.finfo(float).max)
    a = analyze_energy(
        [response(d, -limit if side(d) else limit) for d in FORWARD], estimation=E90
    )
    assert_allclose(
        levels(a.estimated_spdi), -10 * log10(M * (1 - SIDE_SHARE)), rtol=0, atol=2e-14
    )
    b = analyze_energy(
        [response(d, limit if side(d) else -limit) for d in FORWARD], estimation=E90
    )
    assert_array_equal(levels(b.estimated_sound_power), limit)
    assert b.estimated_spdi.reason and "outside float64" in b.estimated_spdi.reason


def test_independent_activation_and_provenance() -> None:
    data = positive()
    original = [o.spectrum.level_db.copy() for o in data]
    plain = analyze_sweep(data, max_gap_deg=15, symmetry=BOTH)
    assert plain.estimation is RearEstimation.DISABLED
    assert plain.estimation.assumption is None
    assert plain.estimated_sound_power.reason == "Rear estimation disabled"
    assert plain.estimated_spdi.level_db is None
    assert len(plain.supported) == 37
    enabled = analyze_sweep(data, max_gap_deg=15, symmetry=BOTH, estimation=E90)
    assert [c.reason is None for c in curves(enabled.regular)] == [True, True] + [
        False
    ] * 5
    assert_allclose(levels(enabled.estimated_sound_power), 0, rtol=0, atol=2e-14)
    assert_allclose(levels(enabled.estimated_spdi), 0, rtol=0, atol=2e-14)
    results = [x for x in enabled.observations if isinstance(x, AngularResult)]
    assert len(enabled.off_grid) == 6
    assert (
        len([r for r in results if abs(r.requested.key[1]) > 90 and r.spectrum is None])
        == 33
    )
    assert all(r.values is None for r in results)
    assert {d.plane for r in results for d in r.symmetry_sources} == {H, V}
    mixed = [r for r in results if r.interval_deg and r.symmetry_sources]
    assert len(mixed) == 12
    assert all(o in data for r in mixed for o in r.observations)
    for o, before in zip(data, original, strict=True):
        assert_array_equal(o.spectrum.level_db, before)
    with pytest.raises(TypeError):
        analyze_energy([], estimation=True)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("policy", "count"),
    [(Symmetry(), 19), (Symmetry(horizontal=True), 28), (Symmetry(vertical=True), 28)],
)
def test_no_automatic_symmetry(policy: Symmetry, count: int) -> None:
    a = analyze_sweep(positive(), max_gap_deg=15, symmetry=policy, estimation=E90)
    assert len(a.supported) == count and len(a.missing_front) == 37 - count
    assert a.estimated_sound_power.reason == "Missing required front directions"
    assert a.estimated_spdi.level_db is None and a.regular.sound_power.level_db is None


def test_two_sided_measurements_need_no_symmetry() -> None:
    original = positive() + [
        sample(a, plane=p) for p in (H, V) for a in range(-90, 0, 15)
    ]
    a = analyze_sweep(original, max_gap_deg=15, estimation=E90)
    assert len(a.supported) == 37 and not a.estimated_sound_power.reason
    assert all(
        isinstance(r, AngularResult) and not r.symmetry_sources for r in a.observations
    )


@pytest.mark.parametrize(
    "missing",
    [Direction(H, -40), Direction(V, 10), Direction(V, -90), Direction(H, 90), AXIS],
)
def test_missing_front_retains_independent_metrics(missing: Direction) -> None:
    a = analyze_energy([response(d) for d in FORWARD if d != missing], estimation=E90)
    assert len(a.missing_front) == 1 and a.missing_front[0].key == missing.key
    assert a.estimated_sound_power.level_db is None and a.estimated_spdi.reason
    assert a.available_angle.reason is None
    assert (a.regular.listening_window.reason is None) == (missing not in WINDOW)


@pytest.mark.parametrize(
    "rear", [BACK, Direction(V, 120), Direction(H, -94.5), Direction(V, 255)]
)
def test_rear_even_off_grid_blocks_e90(rear: Direction) -> None:
    data = positive() + [sample(rear.angle_deg, plane=rear.plane)]
    a = analyze_sweep(data, symmetry=BOTH, max_gap_deg=15, estimation=E90)
    assert a.estimated_sound_power.reason == "Partial rear coverage"
    assert a.estimated_spdi.level_db is None
    assert any(
        isinstance(r, AngularResult) and r.spectrum is data[-1].spectrum
        for r in a.observations
    )
    assert a.available_angle.average and a.regular.listening_window.average
    if rear == BACK:
        assert (
            a.regular.early_reflections.average and a.regular.erdi.level_db is not None
        )
        assert a.regular.pir.level_db is None


@pytest.mark.parametrize("kind", ["isotropic", "dipole", "asymmetric"])
def test_complete_data_wins(kind: str) -> None:
    def db(d: Direction) -> float:
        if kind == "isotropic":
            return 0.0
        if kind == "asymmetric":
            return d.key[1] / 4
        if side(d):
            return -inf
        return 20 * log10(abs(cos(radians(d.key[1]))))

    data = [response(d, db(d)) for d in ALL]
    baseline = spinorama(data)
    a = analyze_energy(data, estimation=E90)
    for actual, expected in zip(curves(a.regular), curves(baseline), strict=True):
        assert_array_equal(levels(actual), levels(expected))
    assert a.estimated_sound_power.reason == "Complete Sound Power available"
    assert a.estimated_spdi.level_db is None
    assert a.available_angle.average is a.regular.sound_power.average
    assert a.supported_weight == 1 and not a.unsupported_weight


def test_full_derived_grid_retains_symmetry_and_complete_path() -> None:
    a = analyze_sweep(
        [Observation(response(d)) for d in ALL if d.key[1] >= 0],
        max_gap_deg=10,
        symmetry=BOTH,
        estimation=E90,
    )
    assert a.estimated_sound_power.reason == "Complete Sound Power available"
    avg = a.regular.sound_power.average
    assert avg and sum(r.reflected_from is not None for r, _ in avg.contributions) == 34


def test_partial_metric_and_explicit_subsets() -> None:
    a = analyze_energy(
        [
            response(AXIS, 10),
            response(Direction(H, 270)),
            response(Direction(V, 77), 150),
        ]
    )
    assert len(a.supported) == 2 and a.off_grid == (Direction(V, 77),)
    assert a.supported_weight == pytest.approx(
        (0.000604486 + 0.019629373) / 0.996373088, rel=1e-15
    )
    expected = 10 * log10(
        (10 * 0.000604486 + 0.019629373) / (0.000604486 + 0.019629373)
    )
    assert_allclose(levels(a.available_angle), expected, rtol=0, atol=1e-14)
    assert all(c.level_db is None for c in curves(a.regular)[1:])
    for value in (90.0, -inf):
        single = analyze_energy([response(BACK, value)])
        assert_array_equal(levels(single.available_angle), value)
    horizontal = analyze_energy(
        [response(d) for d in FORWARD if d.plane == H or d == AXIS], estimation=E90
    )
    assert len(horizontal.supported) == 19
    assert_allclose(levels(horizontal.available_angle), 0, rtol=0, atol=1e-14)
    assert horizontal.estimated_sound_power.reason


@pytest.mark.parametrize(
    "kind", ["empty", "offgrid", "alias", "reference", "grid", "failed"]
)
def test_unusable_subsets_never_renormalize(kind: str) -> None:
    data = [response(d) for d in FORWARD]
    failed = []
    if kind == "empty":
        data = []
    if kind == "offgrid":
        data = [response(Direction(H, 15))]
    if kind == "alias":
        data.append(response(Direction(H, 0)))
    if kind == "reference":
        data[-1] = DirectionalResponse(
            data[-1].direction,
            SpatialReference(ReferenceGroup("other", "known"), False),
            HZ,
            HZ,
        )
    if kind == "grid":
        data[-1] = DirectionalResponse(data[-1].direction, REF, [200, 300], HZ)
    if kind == "failed":
        failed = [Direction(H, 101)]
    a = analyze_energy(data, estimation=E90, unavailable=failed)
    assert a.available_angle.reason and a.estimated_sound_power.reason
    assert not a.supported and a.unsupported_weight == 1
    if kind == "failed":
        assert a.invalid and a.regular.listening_window.average
    if kind == "alias":
        assert a.regular.duplicate_keys == {AXIS.key}


def test_incompatible_sums_and_failed_angular_observations() -> None:
    def coherent(angle: float) -> DirectionalResponse:
        p, e = setup_drivers([record(angle=angle)])
        return DirectionalResponse.from_sum(calculate(p, e, H, angle), REF.group)

    a = analyze_energy([coherent(10), coherent(20)], estimation=E90)
    assert a.available_angle.reason and "project" in a.available_angle.reason
    b = analyze_sweep(
        positive(), max_gap_deg=15, symmetry=BOTH, estimation=E90, unavailable=[BACK]
    )
    assert b.invalid and b.estimated_sound_power.reason and b.available_angle.reason
    assert b.regular.listening_window.average
    with pytest.raises(TypeError):
        analyze_energy([None])  # type: ignore[list-item]


def test_identical_front_different_rear_and_dipole_limitation() -> None:
    data = [response(d) for d in FORWARD]
    estimate = analyze_energy(data, estimation=E90)
    for rear, ref in [(0, 0), (10, 10 * log10(M + 10 * (1 - M)))]:
        actual = spinorama(data + [response(d, rear) for d in ALL if d not in FORWARD])
        assert_allclose(levels(actual.sound_power), ref, atol=2e-14, rtol=0)
    assert_allclose(levels(estimate.estimated_sound_power), 0, atol=2e-14, rtol=0)
    dipole = [
        response(d, -inf if side(d) else 20 * log10(abs(cos(radians(d.key[1])))))
        for d in FORWARD
    ]
    a = analyze_energy(dipole, estimation=E90)
    # Opposite lobes contribute equally. The four equatorial terms vanish.
    assert_allclose(
        levels(a.estimated_sound_power),
        10 * log10(0.36174919435 / 2),
        atol=1e-9,
        rtol=0,
    )


def test_smooth_forward_pattern_against_withheld_rear() -> None:
    # C.1 smooth field. Compare all bins to an independent linear-pressure
    # interpolation on the positive sweep and a direct linear-energy sum.
    hz = 500 * 2 ** (np.arange(121) / 24)

    def pressure(angle: float) -> np.ndarray:
        return np.exp(-((hz / 2300) ** 1.2) * (1 - cos(radians(angle))))

    data = [
        Observation(
            DirectionalResponse(Direction(p, a), REF, hz, 20 * np.log10(pressure(a)))
        )
        for p in (H, V)
        for a in range(0, 91, 15)
        if p == H or a
    ]
    result = analyze_sweep(data, max_gap_deg=15, symmetry=BOTH, estimation=E90)
    estimated = levels(result.estimated_sound_power)
    angles = np.arange(0, 91, 15)
    original = np.stack([pressure(float(a)) for a in angles])
    interp = np.stack([np.interp(np.arange(0, 91, 10), angles, x) for x in original.T])
    weights = dict((d.key, w) for d, w in SOUND_POWER_WEIGHTS)
    f = (
        sum(weights[d.key] * interp[:, int(abs(d.key[1]) / 10)] ** 2 for d in FORWARD)
        / 0.537445290
    )
    # For this strictly decreasing pattern S < F at every tested frequency.
    expected = M * f + (1 - M) * original[-1] ** 4 / f
    assert_allclose(estimated, 10 * np.log10(expected), rtol=0, atol=5e-14)
    truth = sum(weights[d.key] * pressure(d.key[1]) ** 2 for d in ALL) / 0.996373088
    error = abs(estimated - 10 * np.log10(truth))
    # Rounded C.1 regression statistic for this particular field only.
    assert np.mean(error) == pytest.approx(0.04070229, rel=0, abs=5e-9)


def test_failed_original_and_invalid_levels_are_not_ordinary_gaps() -> None:
    data = [response(d) for d in FORWARD]
    r = analyze_energy(data, unavailable=[AXIS], estimation=E90)
    assert r.regular.on_axis.reason and r.invalid == (AXIS,)
    assert r.estimated_sound_power.reason and r.available_angle.reason
    for invalid in [np.nan, inf]:
        with pytest.raises(ValueError):
            response(AXIS, invalid)


def test_four_side_mean_is_distinct_from_an_outer_sector() -> None:
    # Only the 80 degree cells have nonzero energy. An average including
    # 70 or 80 degrees would spuriously estimate nonzero rear radiation.
    data = [response(d, 0 if abs(d.key[1]) == 80 else -inf) for d in FORWARD]
    a = analyze_energy(data, estimation=E90)
    assert_allclose(
        levels(a.estimated_sound_power) - levels(a.available_angle),
        10 * log10(M),
        rtol=0,
        atol=1e-14,
    )


def test_regular_reflections_without_full_power_are_preserved() -> None:
    data = [response(d) for d in ALL if d.key != Direction(H, -130).key]
    a = analyze_energy(data, estimation=E90)
    assert a.estimated_sound_power.reason == "Partial rear coverage"
    assert [c.reason is None for c in curves(a.regular)] == [
        True,
        True,
        True,
        False,
        False,
        True,
        False,
    ]
