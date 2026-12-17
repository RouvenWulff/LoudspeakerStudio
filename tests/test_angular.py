"""Analytical angular interpolation probes. See docs/spinorama.md."""

from math import inf, log10, radians, sin

import numpy as np
import pytest
from numpy.testing import assert_allclose, assert_array_equal
from scipy.special import j1  # type: ignore[import-untyped]
from test_summation import H, V, calculate, record, setup_drivers

from loudspeakerstudio.models import MeasurementPlane
from loudspeakerstudio.simulation import ReferenceGroup
from loudspeakerstudio.simulation.angular import AngularResult, Observation, interpolate
from loudspeakerstudio.simulation.spatial import (
    Direction,
    DirectionalResponse,
    Real,
    SpatialReference,
)
from loudspeakerstudio.simulation.spinorama import SOUND_POWER_WEIGHTS, spinorama

TIME = ReferenceGroup("clock", "known")
REF = SpatialReference(ReferenceGroup("system", "known"), False)
F = np.array([250.0, 1000.0, 4000.0, 8000.0])
TARGETS = [d for d, _ in SOUND_POWER_WEIGHTS]


def sample(angle: float, db: float = 0, plane: MeasurementPlane = H) -> Observation:
    return Observation(DirectionalResponse(Direction(plane, angle), REF, F, [db] * 4))


def spectrum(result: AngularResult) -> DirectionalResponse:
    assert result.spectrum is not None
    return result.spectrum


def test_practical_front_only_and_direct_queries() -> None:
    data = [sample(a, 80) for a in range(0, 91, 15)]
    five = interpolate(data, [Direction(H, a) for a in range(0, 91, 5)], max_gap_deg=15)
    for i, r in enumerate(five):
        assert_array_equal(spectrum(r).level_db, 80)
        assert r.values is None and r.timing is None
        if i % 3 == 0:
            assert r.spectrum is data[i // 3].spectrum and r.method == "measured"
        else:
            assert r.method == "magnitude"
            assert len(spectrum(r).supports) == 2
            with pytest.raises(ValueError, match="original"):
                Observation(spectrum(r))
    ten = interpolate(data[::-1], TARGETS, max_gap_deg=15)
    valid = [spectrum(r) for r in ten if r.spectrum]
    assert len(valid) == 10
    assert {s.direction.angle_deg for s in valid} == set(range(0, 91, 10))
    assert spinorama(valid).sound_power.reason
    for r in ten:
        if r.spectrum:
            expected = five[int(r.requested.angle_deg / 5)]
            assert r.observations == expected.observations
        else:
            assert r.diagnostics and r.values is None


def test_aliases_gaps_and_no_wrap() -> None:
    data = [sample(-175), sample(175)]
    assert all(
        r.spectrum is None
        for r in interpolate(
            data, [Direction(H, x) for x in (179, -178, 0, 180)], max_gap_deg=15
        )
    )
    back = sample(-180, plane=V)
    a, b, c = interpolate(
        data + [back], [Direction(H, x) for x in (180, -177, 177)], max_gap_deg=5
    )
    assert a.spectrum is back.spectrum
    assert b.interval_deg == (-180, -175) and c.interval_deg == (175, 180)
    assert (
        interpolate([sample(0)], [Direction(V, 360)], max_gap_deg=5)[0].method
        == "measured"
    )
    with pytest.raises(ValueError, match="Multiple"):
        interpolate([back, sample(180)], [], max_gap_deg=5)
    gap = interpolate([sample(0), sample(45)], [Direction(H, 10)], max_gap_deg=15)[0]
    assert gap.diagnostics == ("angular_gap_exceeds_limit",)


@pytest.mark.parametrize("gap", [0, -1, 180, 360, inf, np.nan])
def test_gap_policy(gap: float) -> None:
    with pytest.raises(ValueError):
        interpolate([], [], max_gap_deg=gap)


def test_frequency_and_reference_limits() -> None:
    for hz, ref, code in [
        (F + 1, REF, "common_frequency_grid_required"),
        (F, SpatialReference(REF.group, True), "incompatible_amplitude_reference"),
    ]:
        other = Observation(DirectionalResponse(Direction(H, 15), ref, hz, F))
        exact, missing = interpolate(
            [sample(0), other], [Direction(H, 15), Direction(H, 10)], max_gap_deg=15
        )
        assert exact.spectrum is other.spectrum
        assert missing.spectrum is None and missing.diagnostics == (code,)


def test_phase_wrap_half_turn_and_unknown_timing() -> None:
    a = Observation(sample(0).spectrum, [170, -170, 0, 45], mode="wrapped", timing=TIME)
    b = Observation(
        sample(10).spectrum, [-170, 170, 180, 45], mode="wrapped", timing=TIME
    )
    target = [Direction(H, 5)]
    default = interpolate([a, b], target, max_gap_deg=10)[0]
    assert default.phase_deg is None and default.spectrum
    r = interpolate([a, b], target, max_gap_deg=10, assume_shortest_arc=True)[0]
    assert_array_equal(r.phase_deg, [180, -180, np.nan, 45])
    assert "ambiguous_half_turn" in r.diagnostics
    assert r.timing is None and r.values is not None and np.isnan(r.values[2])
    for timing in (None, ReferenceGroup("other", "known")):
        different = Observation(b.spectrum, F, mode="wrapped", timing=timing)
        r = interpolate(
            [a, different], target, max_gap_deg=10, assume_shortest_arc=True
        )[0]
        assert r.values is None and r.spectrum and "timing" in r.diagnostics[0]


def test_nulls_and_linear_magnitude() -> None:
    a = Observation(sample(-10, -inf).spectrum, F, mode="unwrapped", timing=TIME)
    b = Observation(sample(10).spectrum, F, mode="unwrapped", timing=TIME)
    r = interpolate([a, b], [Direction(H, 0)], max_gap_deg=20)[0]
    assert_allclose(spectrum(r).level_db, 20 * log10(0.5), rtol=0, atol=5e-14)
    assert r.phase_deg is not None and np.isnan(r.phase_deg).all() and not r.timing
    silent = interpolate(
        [sample(0, -inf), sample(10, -inf)], [Direction(H, 5)], max_gap_deg=10
    )[0]
    assert_array_equal(spectrum(silent).level_db, -inf)


def test_extreme_magnitudes_and_immutable_inputs() -> None:
    top = float(np.finfo(float).max)
    a = sample(0, top)
    b = sample(10, -top)
    result = interpolate([a, b], [Direction(H, 5)], max_gap_deg=10)[0]
    assert_array_equal(spectrum(result).level_db, top)
    assert_array_equal(b.spectrum.level_db, -top)
    with pytest.raises(ValueError):
        spectrum(result).level_db.setflags(write=True)
    for invalid in [np.nan, inf]:
        with pytest.raises(ValueError):
            Observation(a.spectrum, [invalid] * 4)


def test_engine_sum_provenance() -> None:
    p, e = setup_drivers([record(170), record(-170, 80, H, 10)])
    originals = [
        DirectionalResponse.from_sum(calculate(p, e, H, i), REF.group) for i in [0, 10]
    ]
    data = [Observation(r, mode="wrapped", timing=TIME) for r in originals]
    exact, mid = interpolate(
        data,
        [Direction(H, 0), Direction(H, 5)],
        max_gap_deg=10,
        assume_shortest_arc=True,
    )
    assert exact.spectrum is originals[0]
    assert spectrum(mid).supports == tuple(originals)
    assert mid.timing == TIME and mid.values is not None
    assert_allclose(mid.values, -0.2, rtol=0, atol=2e-15)


def piston(angles: Real) -> tuple[Real, Real]:
    """Synthetic ka=0.00035*f. Front lobe only, no undefined phase."""
    s = np.sin(np.deg2rad(angles[:, None]))
    x = s * F * 0.00035
    m = 2 * j1(x) / np.where(x == 0, 1, x)
    m[x == 0] = 1
    return m, 0.0006 * s


@pytest.mark.parametrize("step", [5, 10, 15, 30, 0])
def test_withheld_piston(step: int) -> None:
    grid = (
        np.arange(-90.0, 91, step)
        if step
        else np.array([-90.0, -73, -50, -34, -10, 0, 9, 25, 48, 57, 79, 90])
    )
    angles = np.setdiff1d(np.arange(-90.0, 91), grid)
    m, t = piston(grid)
    data = [
        Observation(
            DirectionalResponse(Direction(H, x), REF, F, 20 * np.log10(y)),
            -360 * F * delay,
            timing=TIME,
            mode="unwrapped",
        )
        for x, y, delay in zip(grid, m, t, strict=True)
    ]
    estimates = interpolate(data, [Direction(H, x) for x in angles], max_gap_deg=30)
    predicted = np.stack([r.values for r in estimates if r.values is not None])
    hi = grid.searchsorted(angles)
    w = ((angles - grid[hi - 1]) / (grid[hi] - grid[hi - 1]))[:, None]
    amp = (1 - w) * m[hi - 1] + w * m[hi]
    delay = (1 - w) * t[hi - 1] + w * t[hi]
    z = np.exp(-2j * np.pi * F * t)
    expected = amp * np.exp(-2j * np.pi * F * delay)
    assert_allclose(predicted, expected, rtol=0, atol=2e-14)
    truth, actual = piston(angles)
    field = truth * np.exp(-2j * np.pi * F * actual)
    cart = (1 - w) * m[hi - 1] * z[hi - 1] + w * m[hi] * z[hi]
    logarithmic = m[hi - 1] ** (1 - w) * m[hi] ** w * np.exp(-2j * np.pi * F * delay)
    aligned = amp * np.exp(-2j * np.pi * F * actual)
    shortest = amp * z[hi - 1] * np.exp(1j * w * np.angle(z[hi] / z[hi - 1]))
    for name, value in [
        ("Cartesian", cart),
        ("linear", predicted),
        ("log", logarithmic),
        ("aligned", aligned),
        ("shortest", shortest),
    ]:
        db = 20 * np.log10(abs(value) / truth)
        phase = np.angle(value / field, deg=True)
        error = np.linalg.norm(value - field) / np.linalg.norm(field)
        print(
            step,
            name,
            np.sqrt(np.mean(db**2)),
            np.max(abs(db)),
            np.sqrt(np.mean(phase**2)),
            error,
        )
    assert np.linalg.norm(predicted - field) < np.linalg.norm(cart - field)
    assert np.linalg.norm(aligned - field) < np.linalg.norm(predicted - field)


@pytest.mark.parametrize("count", [2, 3])
def test_separated_drivers_and_crossover(count: int) -> None:
    # Far-field relative delays for two displaced sources and a central one.
    grids = [[-6, 9], [-8, 4], [-11, 7]]
    delays = [0.0005, -0.0005, 0]
    x = 1j * F / 1000
    gains = [1 / (1 + x), -x / (1 + x), x / (1 + x) ** 2]
    parts = []
    for grid, delay, gain in zip(grids[:count], delays, gains):
        data = [
            Observation(
                sample(a).spectrum,
                -360 * F * delay * sin(radians(a)),
                timing=TIME,
                mode="unwrapped",
            )
            for a in grid
        ]
        result = interpolate(data, [Direction(H, 0)], max_gap_deg=20)[0]
        assert result.timing == TIME and result.values is not None
        parts.append(result.values * gain)
    exact = sum(gains[:count])
    assert_allclose(sum(parts), exact, rtol=0, atol=0.01)


def test_interference_null_before_and_after_sum() -> None:
    # Mirrored path changes, with one inverted radiator. Exact null at zero.
    drivers = []
    for sign in (-1, 1):
        drivers.append(
            [
                Observation(
                    sample(a).spectrum,
                    sign * F * 0.01 * a,
                    mode="unwrapped",
                    timing=TIME,
                )
                for a in (-10, 10)
            ]
        )
    target = [Direction(H, 0)]
    a, b = [interpolate(driver, target, max_gap_deg=20)[0].values for driver in drivers]
    assert a is not None and b is not None
    assert_array_equal(a - b, 0)
    totals = []
    for left, right in zip(*drivers, strict=True):
        assert left.phase_deg is not None and right.phase_deg is not None
        z = np.exp(1j * np.deg2rad(left.phase_deg)) - np.exp(
            1j * np.deg2rad(right.phase_deg)
        )
        totals.append(
            Observation(
                DirectionalResponse(
                    left.spectrum.direction, REF, F, 20 * np.log10(abs(z))
                ),
                np.angle(z, deg=True),
                mode="wrapped",
                timing=TIME,
            )
        )
    after = interpolate(totals, target, max_gap_deg=20, assume_shortest_arc=True)[0]
    assert after.timing is None and np.all(np.isfinite(spectrum(after).level_db))
    assert "ambiguous_half_turn" in after.diagnostics


def test_dipole_measured_null() -> None:
    grid = np.arange(0.0, 181, 15)
    data = [
        sample(a, -inf if a == 90 else 20 * log10(abs(np.cos(radians(a)))))
        for a in grid
    ]
    results = interpolate(data, [Direction(H, a) for a in range(181)], max_gap_deg=15)
    amplitude = 10 ** (np.array([spectrum(r).level_db[0] for r in results]) / 20)
    # Linear interpolation remainder bounded by max |f''| * h^2/8 per lobe.
    assert_allclose(
        amplitude,
        abs(np.cos(np.deg2rad(np.arange(181)))),
        rtol=0,
        atol=radians(15) ** 2 / 8,
    )
    assert amplitude[90] == 0


def pattern(d: Direction) -> DirectionalResponse:
    # Smooth, asymmetric and frequency-dependent full-space pressure pattern.
    a = radians(d.angle_deg)
    m = (
        1
        + 0.55 * np.cos(a)
        + (0.18 if d.plane == H else -0.13) * sin(a)
        + 0.2 * np.cos(3 * a) * F / 8000
    )
    return DirectionalResponse(d, REF, F, 20 * np.log10(m))


@pytest.mark.parametrize("step", [5, 10, 15, 30])
def test_spinorama_reconstruction(step: int) -> None:
    grid = [
        Direction(p, a)
        for p in (H, V)
        for a in range(-180, 180, step)
        if p == H or a not in (-180, 0)
    ]
    data = [Observation(pattern(d)) for d in grid]
    full = spinorama([pattern(d) for d in TARGETS])
    results = interpolate(data, TARGETS, max_gap_deg=step)
    reduced = spinorama([spectrum(r) for r in results])
    errors = []
    for name in (
        "on_axis",
        "listening_window",
        "early_reflections",
        "sound_power",
        "spdi",
        "erdi",
        "pir",
    ):
        diff = getattr(reduced, name).level_db - getattr(full, name).level_db
        errors.append(float(np.max(abs(diff))))
    print("Spinorama", step, errors)
    assert errors[0] == 0
    if step <= 10:
        assert max(errors) == 0
    else:
        assert 0 < max(errors) < 0.5


def test_unknown_phase_and_source_mismatch() -> None:
    p, e = setup_drivers([record()])
    q, f = setup_drivers([record(angle=15)])
    data = [
        Observation(
            DirectionalResponse.from_sum(
                calculate(project, solution, H, angle), REF.group
            )
        )
        for project, solution, angle in [(p, e, 0), (q, f, 15)]
    ]
    r = interpolate(data, [Direction(H, 10)], max_gap_deg=15)[0]
    assert r.spectrum is None and "project" in r.diagnostics[0]
    with pytest.raises(ValueError):
        Observation(data[0].spectrum, F)
    a = Observation(sample(0).spectrum, F, timing=TIME)
    b = Observation(sample(15).spectrum, F, timing=TIME)
    r = interpolate(
        [a, b], [Direction(H, 10)], max_gap_deg=15, assume_shortest_arc=True
    )[0]
    assert r.spectrum and r.values is None


def test_unwrapped_hidden_turn_and_negative_irregular_angle() -> None:
    phase = np.array([0.0, -180, -360, -720])
    a = Observation(sample(-13.25).spectrum, np.zeros(4), timing=TIME, mode="unwrapped")
    b = Observation(sample(-1.25).spectrum, phase, timing=TIME, mode="unwrapped")
    r = interpolate([b, a], [Direction(H, -10.25)], max_gap_deg=12)[0]
    assert_array_equal(r.phase_deg, phase / 4)
    assert r.values is not None
    assert_allclose(r.values, np.exp(1j * np.deg2rad(phase / 4)), rtol=0, atol=3e-16)
    assert_array_equal(b.phase_deg, phase)


def test_wrong_grid_and_unrepresentable_linear_pressure() -> None:
    with pytest.raises(ValueError):
        Observation(sample(0).spectrum, [1])
    with pytest.raises(ValueError):
        Observation(sample(0).spectrum, mode="wrapped")
    data = [
        Observation(sample(a, 10000).spectrum, F, timing=TIME, mode="unwrapped")
        for a in (0, 15)
    ]
    r = interpolate(data, [Direction(H, 5)], max_gap_deg=15)[0]
    assert_array_equal(spectrum(r).level_db, 10000)
    with pytest.raises(ValueError, match="numerical range"):
        _ = r.values
