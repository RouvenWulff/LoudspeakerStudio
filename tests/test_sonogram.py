"""Independent directional references, angular gaps and system-level evidence."""

from dataclasses import replace
from math import log10

import numpy as np
import pytest
from numpy.testing import assert_allclose, assert_array_equal
from test_live_spatial import AX, FRONT, H, V, sample, system

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.sonogram import directional_field
from loudspeakerstudio.application.spatial import SpatialSettings
from loudspeakerstudio.models import MeasurementPlane, Polarity
from loudspeakerstudio.simulation import AcousticReference
from loudspeakerstudio.simulation.sonogram import Sonogram
from loudspeakerstudio.simulation.spatial import (
    Direction,
    DirectionalResponse,
    SpatialReference,
)
from loudspeakerstudio.simulation.summation import ReferenceGroup

REFERENCE = SpatialReference(ReferenceGroup("fixture", "known"), False)
HZ = np.array([100.0, 1000.0, 10000.0])


def row(
    a: float,
    levels: list[float],
    hz: list[float] | None = None,
    plane: MeasurementPlane = H,
) -> DirectionalResponse:
    return DirectionalResponse(
        Direction(plane, a), REFERENCE, HZ if hz is None else hz, levels
    )


def sample_db(
    field: Sonogram, a: float, f: float = 1000, normalized: bool = True
) -> float:
    result = field.read(f, a, normalized=normalized, interpolate=True)
    assert result
    return result[0]


@pytest.mark.parametrize("absolute", [False, True])
def test_omni_and_complete_rear(absolute: bool) -> None:
    ref = replace(REFERENCE, absolute=absolute)
    original = np.array([68.0, 93.0, -350.0])
    rows = {
        float(i): DirectionalResponse(Direction(V, i), ref, HZ, original)
        for i in range(-180, 181, 15)
    }
    field = Sonogram(rows, 15)
    angles = np.arange(-180.0, 181.0)
    assert_array_equal(field.levels(HZ, angles, normalized=True, interpolate=True), 0.0)
    assert field.absolute is absolute
    for a in rows:
        assert_array_equal(
            field.levels(HZ, np.array([a]), normalized=False, interpolate=True)[0],
            original,
        )
    assert sample_db(field, -180) == sample_db(field, 180) == 0


def test_narrowing_and_irregular_magnitude_brackets() -> None:
    rows = {
        0.0: row(0, [75, 80, 85]),
        4.0: row(4, [75, 79, 80]),
        15.0: row(15, [75, 72, 65]),
    }
    field = Sonogram(rows, 15)
    expected = 20 * np.log10(
        0.75 * 10 ** (np.array([0.0, -1.0, -5.0]) / 20)
        + 0.25 * 10 ** (np.array([0.0, -8.0, -20.0]) / 20)
    )
    actual = field.levels(HZ, np.array([6.75]), normalized=True, interpolate=True)
    assert_allclose(actual[0], expected, atol=2e-13, rtol=0)
    assert sample_db(field, 4, 10000) == -5
    assert sample_db(field, 15, 10000) == -20
    assert sample_db(field, 15, 10**2.5) == pytest.approx(-4)
    assert field.support(15.01, True) is None
    assert field.support(-1, True) is None
    band = field.read(1000, 12, normalized=True, interpolate=False)
    assert band and band[0] == -8 and band[1].lower == band[1].upper == 15


def test_reserved_direction_and_large_hole() -> None:
    field = Sonogram(
        {0: row(0, [0] * 3), 6: None, 10: row(10, [1] * 3), 30: row(30, [2] * 3)}, 15
    )
    for a in (1, 6, 9, 15, 20):
        assert field.support(a, True) is None
    assert field.support(20, False) is None
    assert sample_db(field, 30) == 2


def test_reference_gaps_nulls_and_cancellation() -> None:
    a = row(0, [-np.inf, -500, 0])
    b = row(15, [0, 3, -np.inf])
    field = Sonogram({0: a, 15: b}, 15)
    for angle in (0, 7, 15):
        for hz in (100, 500):
            assert field.read(hz, angle, normalized=True, interpolate=True) is None
    assert sample_db(field, 0, 100, False) == -np.inf
    assert sample_db(field, 0) == 0
    assert sample_db(field, 15) == 503
    assert sample_db(field, 15, 10000) == -np.inf
    assert sample_db(field, 7.5, 10000) == pytest.approx(20 * log10(0.5))
    missing = Sonogram({15: b}, 15)
    assert missing.read(1000, 15, normalized=True, interpolate=True) is None
    assert sample_db(missing, 15, normalized=False) == 3


@pytest.mark.parametrize("value", [np.nan, np.inf])
def test_invalid_input(value: float) -> None:
    with pytest.raises(ValueError):
        row(0, [value, 0, 0])


def test_frequency_dependent_mask_and_incompatible_evidence() -> None:
    on = row(0, [0, 0, 0])
    off = row(15, [-1.0, -4.0], [1000, 10000])
    field = Sonogram({0: on, 15: off}, 15)
    assert field.read(999, 7.5, normalized=True, interpolate=True) is None
    assert (
        field.read(np.nextafter(1000.0, 0.0), 15, normalized=False, interpolate=True)
        is None
    )
    assert sample_db(field, 0, 100) == 0
    assert sample_db(field, 15, 1000) == -1
    assert sample_db(field, 15, 10**3.5) == pytest.approx(-2.5)
    assert field.read(10001, 15, normalized=False, interpolate=True) is None
    other = DirectionalResponse(
        Direction(H, 15), replace(REFERENCE, absolute=True), HZ, [1, 1, 1]
    )
    with pytest.raises(ValueError, match="Incompatible"):
        Sonogram({0: on, 15: other}, 15)
    with pytest.raises(ValueError, match="Mixed"):
        Sonogram({0: on, 15: off, 30: row(30, [0] * 3, plane=V)}, 15)


@pytest.mark.parametrize("plane", [H, V])
@pytest.mark.parametrize("mirror", [False, True])
def test_planes_asymmetry_and_symmetry(plane: MeasurementPlane, mirror: bool) -> None:
    recordings = [sample(AX)]
    for p, shift in [(H, 1), (V, 4)]:
        for a, v in [(15, shift), (-15, -shift), (30, -10)]:
            recordings.append(sample(Direction(p, a), v))
    project = system(recordings)
    model = ProjectSession(project).simulation
    model.refresh(project)
    settings = SpatialSettings(
        horizontal=mirror and plane == H, vertical=mirror and plane == V
    )
    sweep = model.angular_results(project)
    snap = model.spatial(project, settings)
    field = directional_field(plane, sweep, snap)
    expected = 1 if plane == H else 4
    assert sample_db(field, 15) == pytest.approx(expected)
    assert sample_db(field, -15) == pytest.approx(-expected)
    support = field.support(-15, True)
    assert support and not support.mirrored
    if mirror:
        assert sample_db(field, -30) == pytest.approx(-10)
        pair = field.support(-22.5, True)
        assert pair and pair.mirrored
    else:
        assert field.support(-30, True) is None
    other = directional_field(H if plane == V else V, sweep, snap)
    assert other.support(-30, True) is None


def test_horizontal_only_and_no_e90_directions() -> None:
    project = system([sample(d, -d.angle_deg / 3) for d in FRONT[:7]])
    model = ProjectSession(project).simulation
    model.refresh(project)
    sweep = model.angular_results(project)
    snap = model.spatial(project, SpatialSettings(horizontal=True, estimate_rear=True))
    field = directional_field(H, sweep, snap)
    assert set(field.rows) == set(range(-90, 91, 15))
    for angle in (-180, -91, 91, 135, 180):
        assert field.support(angle, True) is None
    with pytest.raises(ValueError, match="No vertical angles measured"):
        directional_field(V, sweep, snap)


@pytest.mark.parametrize("inverted", [False, True])
@pytest.mark.parametrize("absolute", [False, True])
def test_coherent_interference_and_directivity(inverted: bool, absolute: bool) -> None:
    off = Direction(H, 15)
    a = [sample(AX), sample(off)]
    b = [sample(AX, phase=60), sample(off, phase=135)]
    project = system(a, b)
    if inverted:
        project = project.set_polarity(
            project.active_version.version_id,
            project.drivers[1].driver_id,
            Polarity.INVERTED,
        )
    model = ProjectSession(project).simulation
    if absolute:
        model.declare(a + b, AcousticReference(calibration="absolute", voltage_rms_v=1))
    model.refresh(project)
    sweep = model.angular_results(project)
    field = directional_field(H, sweep, model.spatial(project))
    assert field.absolute is absolute
    sign = -1 if inverted else 1
    expected = 20 * log10(
        abs(1 + sign * np.exp(1j * np.deg2rad(135)))
        / abs(1 + sign * np.exp(1j * np.deg2rad(60)))
    )
    assert sample_db(field, 15) == pytest.approx(expected, abs=1e-12)
    result = sweep[H, 15].acoustic
    assert result and result.total
    assert_array_equal(field.rows[15].level_db, result.total.level_db)
    assert_array_equal(field.rows[15].frequency_hz, result.total.frequency_hz)


def test_batched_angles_match_individual_interpolation() -> None:
    levels = [80.0, -np.inf, 123.234567890123]
    field = Sonogram(
        {
            -15: row(-15, levels),
            0: row(0, [80.0, 55.0, -np.inf]),
            13: row(13, levels),
            17: None,
            20: row(20, levels),
        },
        15,
    )
    angles = np.linspace(-20, 25, 281)[::-1]
    for normalized in (False, True):
        actual = field.levels(HZ, angles, normalized=normalized, interpolate=True)
        reference = np.vstack(
            [
                field.levels(HZ, np.array([a]), normalized=normalized, interpolate=True)
                for a in angles
            ]
        )
        assert_array_equal(actual, reference)
