"""Independent directional references for optional, dataset-scoped symmetry."""

from collections.abc import Sequence
from math import cos, inf, log10, radians

import numpy as np
import pytest
from numpy.testing import assert_allclose, assert_array_equal
from test_angular import REF, TIME, F, sample, spectrum
from test_spinorama import ALL, GROUPS, WINDOW, curves, levels
from test_summation import H, V, calculate, record, setup_drivers

from loudspeakerstudio.models import (
    DriverSimulationSettings,
    MeasurementPlane,
    Polarity,
)
from loudspeakerstudio.simulation import ReferenceGroup
from loudspeakerstudio.simulation.angular import (
    AngularResult,
    Observation,
    Symmetry,
    apply_symmetry,
    interpolate,
)
from loudspeakerstudio.simulation.spatial import (
    Direction,
    DirectionalResponse,
    SpatialReference,
    energetic_average,
)
from loudspeakerstudio.simulation.spinorama import spinorama

BOTH = Symmetry(horizontal=True, vertical=True)
H_ONLY = Symmetry(horizontal=True)
V_ONLY = Symmetry(vertical=True)


def sweep(vertical: bool = True) -> list[Observation]:
    return [sample(0)] + [
        sample(a, plane=p)
        for p in ((H, V) if vertical else (H,))
        for a in range(15, 91, 15)
    ]


def evaluate(
    data: list[Observation], angles: Sequence[float], policy: Symmetry = BOTH
) -> tuple[AngularResult, ...]:
    return interpolate(
        data, [Direction(H, a) for a in angles], max_gap_deg=15, symmetry=policy
    )


@pytest.mark.parametrize(
    ("policy", "horizontal", "vertical"),
    [
        (Symmetry(), False, False),
        (H_ONLY, True, False),
        (V_ONLY, False, True),
        (BOTH, True, True),
    ],
)
def test_configurations(policy: Symmetry, horizontal: bool, vertical: bool) -> None:
    data = sweep()
    results = apply_symmetry(data, symmetry=policy)
    keys = {r.requested.key for r in results}
    expected = {o.spectrum.direction.key for o in data}
    for plane, enabled in ((H, horizontal), (V, vertical)):
        if enabled:
            expected.update(Direction(plane, -a).key for a in range(15, 91, 15))
    assert len(keys) == len(results) == len(expected) and keys == expected
    for r in results:
        (obs,) = r.observations
        if r.method == "measured":
            assert r.spectrum is obs.spectrum and not r.symmetry_sources
            note = (
                "shared_axis"
                if r.requested.angle_deg == 0
                else (
                    "opposite_generated"
                    if policy.enabled(r.requested.plane)
                    else "symmetry_disabled"
                )
            )
            assert note in r.diagnostics
        else:
            assert r.method == "symmetry" and r.symmetry_sources == (
                obs.spectrum.direction,
            )
            assert r.values is None and r.phase_deg is None
            assert "missing_phase" in r.diagnostics
    if not (horizontal or vertical):
        assert all(r.method == "measured" for r in apply_symmetry(data))
    result = interpolate(data, ALL, max_gap_deg=15, symmetry=policy)
    assert sum(r.spectrum is not None for r in result) == 19 + 9 * (
        horizontal + vertical
    )
    assert all(r.spectrum is None for r in result if abs(r.requested.key[1]) > 90)


def test_boolean_policies_only() -> None:
    with pytest.raises(TypeError):
        Symmetry(horizontal=1)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        Symmetry(vertical="no")  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        apply_symmetry([], symmetry=None)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("source", "target"),
    [
        (15, -15),
        (-25.5, 25.5),
        (120, -120),
        (-150, 150),
        (390, -30),
        (-735, 15),
        (270, 90),
    ],
)
def test_identity_and_no_front_to_back(source: float, target: float) -> None:
    original = sample(source)
    responses = apply_symmetry([original], symmetry=BOTH)
    assert len(responses) == 2
    mirror = next(r for r in responses if r.method == "symmetry")
    assert mirror.requested == Direction(H, target)
    assert spectrum(mirror).reflected_from is original.spectrum
    assert mirror.observations == (original,)
    assert mirror.symmetry_sources == (Direction(H, source),)
    assert spectrum(mirror).reference is original.spectrum.reference
    assert all(r.requested.plane is H for r in responses)
    for r in evaluate([original], [0, 180]):
        assert r.spectrum is None
    with pytest.raises(ValueError, match="original"):
        Observation(spectrum(mirror))
    with pytest.raises(ValueError, match="original"):
        spectrum(mirror)._reflect()


@pytest.mark.parametrize(("first", "second"), [(0, -360), (180, -180), (-540, 180)])
def test_shared_axes_and_ambiguity(first: float, second: float) -> None:
    a = sample(first, plane=V)
    results = apply_symmetry([a], symmetry=BOTH)
    assert len(results) == 1 and "shared_axis" in results[0].diagnostics
    assert evaluate([a], [second])[0].spectrum is a.spectrum
    with pytest.raises(ValueError, match="Multiple"):
        apply_symmetry([a, sample(second, 90)], symmetry=BOTH)
    with pytest.raises(ValueError, match="Multiple"):
        apply_symmetry([a], symmetry=BOTH, unavailable=[Direction(H, second)])


def test_isolated_points_cannot_create_axes_or_rear_coverage() -> None:
    data = [sample(5), sample(60), sample(90), sample(175)]
    assert all(
        r.spectrum is None for r in evaluate(data, [-2, 0, 2, 120, -120, 179, 180])
    )
    with pytest.raises(ValueError, match="Multiple"):
        evaluate([sample(30), sample(390)], [-30])
    assert not apply_symmetry([], symmetry=BOTH)
    assert evaluate([], [-30])[0].diagnostics == ("outside_coverage",)


def test_failed_original_is_a_barrier() -> None:
    data = [sample(0), sample(10), sample(-15)]
    failed = [Direction(H, 350)]
    point = next(
        r
        for r in apply_symmetry(data, symmetry=BOTH, unavailable=failed)
        if r.requested == Direction(H, 10)
    )
    assert "opposite_unusable" in point.diagnostics
    for r in interpolate(
        data,
        [Direction(H, x) for x in (-5, -10, -12)],
        max_gap_deg=15,
        symmetry=BOTH,
        unavailable=failed,
    ):
        assert r.spectrum is None and r.diagnostics == ("unusable_original",)


@pytest.mark.parametrize("absolute", [False, True])
def test_complex_identity_and_buffer_ownership(absolute: bool) -> None:
    reference = SpatialReference(ReferenceGroup("fixture", "assumed"), absolute)
    db = np.array([80.0, -inf, 13.0, -52.0])
    phase = np.array([123.0, 45.0, -90.0, -1750.0])
    obs = Observation(
        DirectionalResponse(Direction(V, -32), reference, F, db),
        phase,
        timing=TIME,
        mode="unwrapped",
    )
    original, mirror = apply_symmetry([obs], symmetry=V_ONLY)
    s = spectrum(mirror)
    assert s.reference is reference and mirror.timing is TIME
    assert mirror.observations[0].mode == "unwrapped"
    assert_array_equal(s.level_db, db)
    assert_array_equal(phase, [123, 45, -90, -1750])
    assert_array_equal(mirror.phase_deg, [123, np.nan, -90, -1750])
    expected = (
        (20e-6 if absolute else 1.0) * 10 ** (db / 20) * np.exp(1j * np.deg2rad(phase))
    )
    assert mirror.values is not None
    assert_allclose(mirror.values, expected, rtol=6e-15, atol=0)
    assert_array_equal(mirror.values, original.values)
    for x, y in [
        (s.frequency_hz, obs.spectrum.frequency_hz),
        (s.level_db, obs.spectrum.level_db),
        (mirror.phase_deg, obs.phase_deg),
    ]:
        assert x is not None and y is not None and np.shares_memory(x, y)
        with pytest.raises(ValueError):
            x.setflags(write=True)


def test_opposing_originals_always_win() -> None:
    p = Observation(sample(30, 81, V).spectrum, F, mode="wrapped", timing=TIME)
    n = Observation(sample(-30, 43, V).spectrum, -F, mode="wrapped", timing=TIME)
    data = [p, n, sample(15, 71, V), sample(-42, 45, V)]
    assert len(apply_symmetry(data, symmetry=H_ONLY)) == 4
    expanded = apply_symmetry(data, symmetry=BOTH)
    assert len(expanded) == 6
    for result in expanded:
        if abs(result.requested.angle_deg) == 30:
            expected = p if result.requested.angle_deg > 0 else n
            assert "opposite_measured" in result.diagnostics
            assert result.spectrum is expected.spectrum
            assert_array_equal(result.phase_deg, expected.phase_deg)
    missing_phase = sample(-30, 43, V)
    opposite = apply_symmetry([p, missing_phase], symmetry=BOTH)[0]
    assert opposite.spectrum is missing_phase.spectrum and opposite.values is None


def test_complex_sum_exact_cancellation_and_interference() -> None:
    m = record(angle=30)
    p, e = setup_drivers([m], [m])
    driver = p.drivers[1].driver_id
    inverted = p.set_polarity(p.active_version.version_id, driver, Polarity.INVERTED)
    delayed = p.set_driver_settings(
        driver, DriverSimulationSettings(time_offset_s=0.001)
    )
    for system, expected in [
        (inverted, [0j] * 3),
        (delayed, [0.2 - 0.2j, 0j, 0.4 + 0j]),
    ]:
        total = calculate(system, e, H, 30)
        assert total.total is not None
        s = DirectionalResponse.from_sum(total, REF.group)
        obs = Observation(s, mode="wrapped", timing=TIME)
        reflected = evaluate([obs], [-30])[0]
        assert spectrum(reflected).reflected_from is s and s.source is total
        assert reflected.values is not None
        assert np.shares_memory(reflected.values, total.total.values)
        assert_array_equal(reflected.values, expected)
        assert_array_equal(reflected.phase_deg, total.total.phase_deg)
        assert_array_equal(spectrum(reflected).level_db, total.total.level_db)
        assert s.direction == Direction(H, 30) and len(total.individuals) == 2


@pytest.mark.parametrize("mismatch", ["grid", "reference", "absolute"])
def test_incompatible_originals_are_not_hidden(mismatch: str) -> None:
    reference = REF
    if mismatch == "absolute":
        reference = SpatialReference(REF.group, True)
    if mismatch == "reference":
        reference = SpatialReference(ReferenceGroup("other", "known"), False)
    wrong = Observation(
        DirectionalResponse(
            Direction(H, -15), reference, F + 1 if mismatch == "grid" else F, F
        )
    )
    bad, mid = evaluate([sample(0), sample(15), wrong], [-15, -10])
    assert bad.spectrum is wrong.spectrum and mid.spectrum is None
    assert mid.diagnostics == (
        (
            "common_frequency_grid_required"
            if mismatch == "grid"
            else "incompatible_amplitude_reference"
        ),
    )
    opposite = Observation(
        DirectionalResponse(Direction(H, 15), reference, wrong.spectrum.frequency_hz, F)
    )
    copy, mixed = evaluate([sample(0), opposite], [-15, -10])
    assert spectrum(copy).reference is reference
    assert_array_equal(spectrum(copy).frequency_hz, wrong.spectrum.frequency_hz)
    assert mixed.spectrum is None and mixed.diagnostics == mid.diagnostics


def test_engine_conflicts_survive_both_operations() -> None:
    def engine(angle: float) -> Observation:
        p, e = setup_drivers([record(angle=angle)])
        return Observation(
            DirectionalResponse.from_sum(calculate(p, e, H, angle), REF.group)
        )

    a, b = engine(10), engine(20)
    rejected = evaluate([a, b], [-15])[0]
    assert rejected.spectrum is None and "project" in rejected.diagnostics[0]
    p, e = setup_drivers([record(angle=10), record(angle=20)])
    data = [
        Observation(DirectionalResponse.from_sum(calculate(p, e, H, x), REF.group))
        for x in (10, 20)
    ]
    mirrored, combined = evaluate(data, [-10, -15])
    for r in (mirrored, combined):
        with pytest.raises(ValueError, match="project"):
            energetic_average(
                [(r.requested, 1), (a.spectrum.direction, 1)], [spectrum(r), a.spectrum]
            )


def analytic(angle: float, plane: MeasurementPlane = H) -> Observation:
    # Linear in |angle| for pressure magnitude and unwrapped phase.
    x = abs(angle) / 90
    level = 20 * np.log10(1 - x * F / 16000)
    phase = -360 * F * (0.0007 + x * 0.00025)
    return Observation(
        DirectionalResponse(Direction(plane, angle), REF, F, level),
        phase,
        mode="unwrapped",
        timing=TIME,
    )


@pytest.mark.parametrize("step", [5, 10])
def test_ideal_symmetry_processing_orders(step: int) -> None:
    one_side = [analytic(a) for a in range(0, 91, 15)]
    both_sides = [analytic(a) for a in range(-90, 91, 15)]
    positive = list(range(0, 91, step))
    negative = [-a for a in positive]
    # Compare interpolation on the source side with evaluation on the reflected
    # side and an independently sampled second sweep.
    original = evaluate(one_side, positive, Symmetry())
    mirrored = evaluate(one_side, negative)
    direct = evaluate(both_sides, negative)
    reversed_input = evaluate(one_side[::-1], negative)
    for angle, a, b, c, d in zip(
        positive, original, mirrored, direct, reversed_input, strict=True
    ):
        expected = (1 - angle * F / 1440000) * np.exp(
            -2j * np.pi * F * (0.0007 + angle / 360000)
        )
        for r in (a, b, c, d):
            assert r.values is not None
            assert_allclose(r.values, expected, atol=2e-14, rtol=0)
        assert b.observations == d.observations and b.method == d.method
        assert_array_equal(b.values, d.values)
        assert not c.symmetry_sources and not a.symmetry_sources
        if angle == 0:
            assert b.spectrum is one_side[0].spectrum
        elif angle % 15 == 0:
            assert b.method == "symmetry" and b.symmetry_sources == (
                Direction(H, angle),
            )
        else:
            assert b.method == "magnitude_unwrapped" and b.symmetry_sources
            assert b.interval_deg == (-15 * (angle // 15 + 1), -15 * (angle // 15))
            assert all(
                x.spectrum in [s.spectrum for s in one_side] for x in b.observations
            )
            with pytest.raises(ValueError, match="original"):
                Observation(spectrum(b))


def test_measured_brackets_and_asymmetric_order_effect() -> None:
    data = [sample(0), sample(15), sample(-15, 20 * log10(4))]
    # On the negative side the measured magnitude changes from 1 to 4.
    # Reflecting an interpolated positive response instead would give 1.
    negative, positive = evaluate(data, [-10, 10])
    assert not negative.symmetry_sources
    assert_allclose(spectrum(negative).level_db, 20 * log10(3), atol=1e-14, rtol=0)
    assert_array_equal(spectrum(positive).level_db, 0)
    # A mirrored +6 sample is not allowed to displace a valid original bracket.
    extra = sample(6, 80)
    reflected, local = evaluate([*data, extra], [-6, -10])
    assert reflected.method == "symmetry"
    assert local.observations == negative.observations
    assert_array_equal(spectrum(local).level_db, spectrum(negative).level_db)


def test_combined_support_and_phase_evidence() -> None:
    a = Observation(
        sample(-30).spectrum, [170.0, -170.0, 0.0, 80.0], mode="wrapped", timing=TIME
    )
    b = Observation(
        sample(15).spectrum, [-170.0, 170.0, 180.0, 80.0], mode="wrapped", timing=TIME
    )
    target = Direction(H, -22.5)
    no_assumption = evaluate([a, b], [-22.5])[0]
    assert no_assumption.values is None and no_assumption.symmetry_sources == (
        Direction(H, 15),
    )
    result = interpolate(
        [b, a], [target], max_gap_deg=15, symmetry=BOTH, assume_shortest_arc=True
    )[0]
    assert result.observations == (a, b)
    assert result.method == "magnitude_shortest_arc"
    assert "shortest_arc_assumed" in result.diagnostics
    assert "ambiguous_half_turn" in result.diagnostics
    assert result.timing is None and result.values is not None
    assert_array_equal(result.phase_deg, [180, -180, np.nan, 80])
    assert np.isnan(result.values[2])
    s = spectrum(result)
    assert s.supports[0] is a.spectrum and s.supports[1].reflected_from is b.spectrum
    assert s.supports[1].direction == Direction(H, -15)
    mean = energetic_average([(target, 1)], [s])
    assert mean.contributions[0][0].supports[1].reflected_from is b.spectrum
    for other in (Observation(b.spectrum, F, mode="wrapped"), sample(15)):
        r = evaluate([a, other], [-22.5])[0]
        assert r.spectrum and r.values is None and r.diagnostics
    assert evaluate([a, b], [-10])[0].spectrum is None


def test_rear_anchor_and_full_turn_from_other_plane() -> None:
    data = [sample(170), sample(540, plane=V)]
    result = evaluate(data, [-175, 180, -180, 170 + 360])
    assert result[0].interval_deg == (-180, -170)
    assert result[0].symmetry_sources == (Direction(H, 170),)
    assert result[1].spectrum is result[2].spectrum is data[1].spectrum
    assert result[3].spectrum is data[0].spectrum
    assert evaluate([sample(170)], [-175])[0].spectrum is None


@pytest.mark.parametrize("workflow", ["A", "B", "C", "D", "E", "off"])
def test_practical_coverage_and_metric_dependencies(workflow: str) -> None:
    data = sweep(vertical=workflow != "A")
    policy = H_ONLY if workflow in ("A", "B") else BOTH
    if workflow == "D":
        data.extend([sample(-15, 20 * log10(2), V), sample(-30, 20 * log10(3), V)])
    if workflow == "E":
        data = [sample(a) for a in (0, -27, 12, 43, 90)] + [
            sample(a, plane=V) for a in (-17, 49)
        ]
    if workflow == "off":
        policy = Symmetry()
    results = interpolate(data, ALL, max_gap_deg=15, symmetry=policy)
    available = [spectrum(r) for r in results if r.spectrum]
    keys = {r.direction.key for r in available}
    h = set(range(10, 91, 10))
    v = set(h)
    if workflow == "E":
        h, v = {10, 20, 90}, set()
    if workflow == "A":
        v = set()
    if workflow != "off":
        h.update({-x for x in h})
    if workflow in ("C", "D"):
        v.update({-x for x in v})
    expected = {Direction(H, 0).key}
    expected.update(Direction(H, x).key for x in h)
    expected.update(Direction(V, x).key for x in v)
    assert keys == expected and len(available) == len(expected)
    assert all(r.diagnostics for r in results if not r.spectrum)
    metrics = spinorama(available)
    ok = workflow in ("C", "D")
    assert [c.reason is None for c in curves(metrics)] == [
        True,
        ok,
        False,
        False,
        False,
        False,
        False,
    ]
    assert all(c.level_db is None for c in curves(metrics) if c.reason)
    assert bool({d.key for d in WINDOW} - keys) == (not ok)
    for name, directions in GROUPS.items():
        missing = {d.key for d in directions} - keys
        assert bool(metrics.groups[name].reason) == bool(missing)
    if ok:
        expected_db = 10 * log10(97 / 81) if workflow == "D" else 0
        assert_allclose(
            levels(metrics.listening_window), expected_db, rtol=0, atol=2e-14
        )
        avg = metrics.listening_window.average
        assert avg is not None and len(avg.contributions) == 9
        assert any(p.reflected_from for r, _ in avg.contributions for p in r.supports)
        assert len(ALL) - len(keys) == 33
        assert "axis" in str(metrics.early_reflections.reason)
    if workflow == "C":
        five = [Direction(H, 0)] + [
            Direction(p, a) for p in (H, V) for a in range(-90, 91, 5) if a
        ]
        fine = interpolate(data, five, max_gap_deg=15, symmetry=policy)
        assert len(fine) == 73 and all(r.spectrum is not None for r in fine)
        assert sum(r.method == "measured" for r in fine) == 13
        assert sum(r.method == "symmetry" for r in fine) == 12
        assert sum(bool(r.interval_deg and r.symmetry_sources) for r in fine) == 24


@pytest.mark.parametrize("dipole", [False, True])
def test_full_reference_isotropic_and_dipole(dipole: bool) -> None:
    def reference(d: Direction) -> Observation:
        angle = d.key[1]
        pressure = (0.0 if abs(angle) == 90 else cos(radians(angle))) if dipole else 1.0
        db = -inf if pressure == 0 else 20 * log10(abs(pressure))
        phase = 180.0 if pressure < 0 else 0.0
        return Observation(
            DirectionalResponse(d, REF, F, [db] * 4),
            [phase] * 4,
            mode="wrapped",
            timing=TIME,
        )

    complete = [reference(d) for d in ALL]
    one_side = [o for o in complete if o.spectrum.direction.key[1] >= 0]
    expected = spinorama([o.spectrum for o in complete])
    for data in (one_side, complete):
        expanded = apply_symmetry(data, symmetry=BOTH)
        assert len(expanded) == 70
        assert sum(r.method == "symmetry" for r in expanded) == 70 - len(data)
        for r in expanded:
            theta = r.requested.key[1]
            pressure = (
                (0.0 if abs(theta) == 90 else cos(radians(theta))) if dipole else 1.0
            )
            assert r.values is not None
            assert_allclose(r.values, pressure, rtol=0, atol=4e-16)
        actual = spinorama([spectrum(r) for r in expanded])
        for a, b in zip(curves(expected), curves(actual), strict=True):
            assert_array_equal(levels(a), levels(b))
            if not dipole:
                assert_array_equal(levels(b), 0.0)
        if dipole:
            window = (
                1
                + 4 * cos(radians(10)) ** 2
                + 2 * cos(radians(20)) ** 2
                + 2 * cos(radians(30)) ** 2
            ) / 9
            assert_allclose(
                levels(actual.listening_window), 10 * log10(window), atol=4e-15, rtol=0
            )


def test_vertical_two_way_sum_is_a_single_dataset() -> None:
    # Two equal pressures sum in phase above the axis and cancel below it.
    p, e = setup_drivers(
        [record(plane=V, angle=a) for a in (-15, 15, 30)],
        [
            record(phase, plane=V, angle=a)
            for a, phase in ((-15, 180), (15, 0), (30, 90))
        ],
    )
    inputs = [
        Observation(
            DirectionalResponse.from_sum(calculate(p, e, V, a), REF.group),
            mode="wrapped",
            timing=TIME,
        )
        for a in (-15, 15, 30)
    ]
    assert len(apply_symmetry(inputs, symmetry=H_ONLY)) == 3
    results = apply_symmetry(inputs, symmetry=V_ONLY)
    assert len(results) == 4
    expected: dict[float, complex] = {
        -30: 0.2 + 0.2j,
        -15: 0j,
        15: 0.4 + 0j,
        30: 0.2 + 0.2j,
    }
    for r in results:
        assert r.values is not None
        assert_array_equal(r.values, expected[r.requested.angle_deg])
        assert (r.method == "symmetry") == (r.requested.angle_deg == -30)
        assert r.observations[0].spectrum.source is not None
        assert len(r.observations[0].spectrum.source.individuals) == 2


def test_asymmetric_complete_direction_set_is_unchanged() -> None:
    # The sign explicitly changes both magnitude and phase.
    data = [
        Observation(
            sample(d.angle_deg, d.key[1] / 4, d.plane).spectrum,
            F * d.key[1],
            mode="unwrapped",
            timing=TIME,
        )
        for d in ALL
    ]
    before = spinorama([o.spectrum for o in data])
    after = apply_symmetry(data[::-1], symmetry=BOTH)
    assert {spectrum(r) for r in after} == {o.spectrum for o in data}
    assert all(r.method == "measured" for r in after)
    metrics = spinorama([spectrum(r) for r in after])
    for a, b in zip(curves(before), curves(metrics), strict=True):
        assert_array_equal(levels(a), levels(b))


def test_angular_null_and_shortest_arc_on_mirrored_sweep() -> None:
    a = Observation(sample(15, -inf).spectrum, F, mode="wrapped", timing=TIME)
    b = Observation(sample(30).spectrum, F, mode="wrapped", timing=TIME)
    r = interpolate(
        [a, b],
        [Direction(H, -22.5)],
        max_gap_deg=15,
        assume_shortest_arc=True,
        symmetry=H_ONLY,
    )[0]
    assert r.symmetry_sources == (Direction(H, 30), Direction(H, 15))
    assert "phase_undefined_at_null" in r.diagnostics
    assert r.values is not None and np.isnan(r.values).all()
    assert_allclose(spectrum(r).level_db, 20 * log10(0.5), rtol=0, atol=5e-14)
