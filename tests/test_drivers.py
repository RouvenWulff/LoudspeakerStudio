"""Driver data, angular uniqueness, ownership and simulation setting constraints."""

import subprocess
import sys
from dataclasses import FrozenInstanceError, replace
from uuid import UUID

import numpy as np
import pytest
from numpy.testing import assert_array_equal

from loudspeakerstudio.models import (
    AcousticMeasurement,
    DriverDefinition,
    DriverPolarity,
    DriverSimulationSettings,
    ImpedanceMeasurement,
    MeasurementMetadata,
    MeasurementPlane,
    ProjectDriver,
    ThieleSmallParameters,
)


def test_empty_definition_can_be_completed_incrementally() -> None:
    empty = DriverDefinition()
    assert empty.manufacturer is None
    assert empty.model is None
    assert empty.classification is None
    assert empty.notes is None
    assert empty.thiele_small is None
    assert not empty.acoustic_measurements
    assert empty.impedance_measurement is None
    assert empty.definition_id != DriverDefinition().definition_id

    partial = replace(empty, thiele_small=ThieleSmallParameters(re_ohm=5.8))
    assert partial.definition_id == empty.definition_id
    assert partial.thiele_small is not None
    assert partial.thiele_small.re_ohm == 5.8
    assert partial.thiele_small.fs_hz is None
    assert partial.thiele_small.qts is None
    assert partial.impedance_measurement is None
    assert empty.thiele_small is None


def test_manual_specifications_preserve_si_values_and_rounded_factors() -> None:
    parameters = ThieleSmallParameters(
        fs_hz=42.1,
        re_ohm=5.6,
        le_h=0.00042,
        qms=4.5,
        qes=0.43,
        qts=0.39,
        vas_m3=0.017,
        sd_m2=0.013,
        mms_kg=0.016,
        cms_m_per_n=0.0009,
        rms_kg_per_s=0.94,
        bl_n_per_a=7.4,
        xmax_m=0.005,
    )
    definition = DriverDefinition(
        manufacturer="Workshop",
        model="Prototype A",
        classification="Custom wideband",
        notes="Second sample",
        thiele_small=parameters,
    )
    assert definition.manufacturer == "Workshop"
    assert definition.model == "Prototype A"
    assert definition.classification == "Custom wideband"
    assert definition.notes == "Second sample"
    assert definition.thiele_small == parameters
    assert (parameters.fs_hz, parameters.re_ohm, parameters.le_h) == (
        42.1,
        5.6,
        0.00042,
    )
    assert (parameters.qms, parameters.qes, parameters.qts) == (4.5, 0.43, 0.39)
    assert (parameters.vas_m3, parameters.sd_m2, parameters.mms_kg) == (
        0.017,
        0.013,
        0.016,
    )
    assert parameters.cms_m_per_n == 0.0009
    assert parameters.rms_kg_per_s == 0.94
    assert parameters.bl_n_per_a == 7.4
    assert parameters.xmax_m == 0.005


def test_explicit_zero_and_missing_parameters_are_distinct() -> None:
    parameters = ThieleSmallParameters(le_h=0, xmax_m=0, qms=4.2, qes=0.5)
    assert parameters.le_h == 0
    assert parameters.xmax_m == 0
    assert parameters.qts is None
    assert ThieleSmallParameters().le_h is None
    assert ThieleSmallParameters().xmax_m is None


@pytest.mark.parametrize(
    "name",
    [
        "fs_hz",
        "re_ohm",
        "qms",
        "qes",
        "qts",
        "vas_m3",
        "sd_m2",
        "mms_kg",
        "cms_m_per_n",
        "rms_kg_per_s",
        "bl_n_per_a",
    ],
)
def test_positive_parameters_reject_zero_and_negative_values(name: str) -> None:
    for bad in (0.0, -0.01):
        with pytest.raises(ValueError, match=name):
            ThieleSmallParameters(**{name: bad})


@pytest.mark.parametrize("name", ["le_h", "xmax_m"])
def test_nonnegative_parameters_reject_negative_values(name: str) -> None:
    with pytest.raises(ValueError, match=name):
        ThieleSmallParameters(**{name: -0.00001})


@pytest.mark.parametrize("bad", [np.nan, np.inf, -np.inf])
def test_nonfinite_values_are_rejected(bad: float) -> None:
    with pytest.raises(ValueError, match="qes.*finite"):
        ThieleSmallParameters(qes=bad)
    with pytest.raises(ValueError, match="le_h.*finite"):
        ThieleSmallParameters(le_h=bad)
    with pytest.raises(ValueError, match="level_adjustment_db.*finite"):
        DriverSimulationSettings(level_adjustment_db=bad)
    with pytest.raises(ValueError, match="time_offset_s.*finite"):
        DriverSimulationSettings(time_offset_s=bad)
    with pytest.raises(ValueError, match="target_distance_m.*finite"):
        DriverSimulationSettings(target_distance_m=bad)


def test_driver_numbers_follow_measurement_conversion_rules() -> None:
    parameters = ThieleSmallParameters(
        fs_hz=np.longdouble("63.1"), re_ohm=np.float32(6.8)
    )
    settings = DriverSimulationSettings(
        level_adjustment_db=np.longdouble("-1.1"),
        time_offset_s=np.float64(0.0003),
        target_distance_m=np.longdouble("2.1"),
    )
    assert parameters.fs_hz == 63.1
    assert parameters.re_ohm == float(np.float32(6.8))
    assert settings.level_adjustment_db == -1.1
    assert settings.time_offset_s == 0.0003
    assert settings.target_distance_m == 2.1
    with pytest.raises(ValueError, match="fs_hz.*integer"):
        ThieleSmallParameters(fs_hz=2**53 + 1)
    with pytest.raises(ValueError, match="level_adjustment_db.*integer"):
        DriverSimulationSettings(level_adjustment_db=2**53 + 1)


@pytest.mark.skipif(
    np.finfo(np.longdouble).maxexp <= np.finfo(np.float64).maxexp,
    reason="longdouble has no larger exponent range",
)
def test_extended_range_is_checked_at_storage_precision() -> None:
    with pytest.raises(ValueError, match="fs_hz.*float64"):
        ThieleSmallParameters(fs_hz=np.finfo(np.longdouble).max)
    with pytest.raises(ValueError, match="time_offset_s.*float64"):
        DriverSimulationSettings(time_offset_s=np.finfo(np.longdouble).max)


def test_underflow_cannot_turn_a_nonzero_parameter_into_an_explicit_zero() -> None:
    tiny = np.finfo(np.longdouble).smallest_subnormal
    if float(tiny) != 0.0:
        pytest.skip("longdouble cannot represent a positive value rounding to zero")
    with pytest.raises(ValueError, match="le_h.*non-negative"):
        ThieleSmallParameters(le_h=-tiny)
    with pytest.raises(ValueError, match="xmax_m.*non-negative"):
        ThieleSmallParameters(xmax_m=-tiny)
    with pytest.raises(ValueError, match="le_h.*float64"):
        ThieleSmallParameters(le_h=tiny)
    with pytest.raises(ValueError, match="xmax_m.*float64"):
        ThieleSmallParameters(xmax_m=tiny)
    with pytest.raises(ValueError, match="fs_hz.*positive"):
        ThieleSmallParameters(fs_hz=tiny)
    with pytest.raises(ValueError, match="target_distance_m.*positive"):
        DriverSimulationSettings(target_distance_m=tiny)


@pytest.mark.parametrize("plane", list(MeasurementPlane))
def test_incomplete_irregular_measurement_series(plane: MeasurementPlane) -> None:
    series = [
        AcousticMeasurement([500], [level], angle_deg=angle, plane=plane)
        for angle, level in [(32.5, 79), (-10, 85), (12, 84)]
    ]
    driver = DriverDefinition(acoustic_measurements=series)
    assert [m.angle_deg for m in driver.acoustic_measurements] == [32.5, -10, 12]
    assert all(m.plane is plane for m in driver.acoustic_measurements)
    assert driver.thiele_small is None
    assert driver.impedance_measurement is None


def test_distinct_planes_and_adjacent_angles_are_not_duplicates() -> None:
    horizontal = AcousticMeasurement(
        [20], [80], angle_deg=0, plane=MeasurementPlane.HORIZONTAL
    )
    vertical = AcousticMeasurement(
        [20], [81], angle_deg=0, plane=MeasurementPlane.VERTICAL
    )
    nearby = AcousticMeasurement(
        [20], [82], angle_deg=1e-12, plane=MeasurementPlane.HORIZONTAL
    )
    driver = DriverDefinition(acoustic_measurements=[horizontal, vertical, nearby])
    assert tuple(driver.acoustic_measurements) == (horizontal, vertical, nearby)


@pytest.mark.parametrize("plane", list(MeasurementPlane))
@pytest.mark.parametrize(("a", "b"), [(-12.5, -12.5), (0.0, -0.0)])
def test_duplicate_known_position_is_rejected(
    plane: MeasurementPlane, a: float, b: float
) -> None:
    first = AcousticMeasurement([30], [80], angle_deg=a, plane=plane)
    other = AcousticMeasurement([100], [75], angle_deg=b, plane=plane)
    with pytest.raises(ValueError, match=f"Duplicate {plane.value}.*{b}"):
        DriverDefinition(acoustic_measurements=[first, other])


@pytest.mark.parametrize(
    ("plane", "angle"), [(None, None), (None, 0.0), (MeasurementPlane.VERTICAL, None)]
)
def test_unknown_directions_remain_independent(
    plane: MeasurementPlane | None, angle: float | None
) -> None:
    first = AcousticMeasurement([20], [80], angle_deg=angle, plane=plane)
    second = AcousticMeasurement([20], [83], angle_deg=angle, plane=plane)
    definition = DriverDefinition(acoustic_measurements=[first, second])
    assert tuple(definition.acoustic_measurements) == (first, second)
    for measurement in definition.acoustic_measurements:
        assert measurement.plane is plane
        assert measurement.angle_deg == angle


def test_project_retains_originals_when_external_collection_and_definition_change() -> (
    None
):
    metadata = MeasurementMetadata(notes="Original")
    original = AcousticMeasurement([50], [83], metadata=metadata)
    source = [original]
    definition = DriverDefinition(acoustic_measurements=source)
    driver = ProjectDriver(name="Left", definition=definition)
    source.clear()
    revised = replace(definition, acoustic_measurements=source)
    assert not revised.acoustic_measurements
    assert driver.definition.acoustic_measurements[0] is original
    assert original.metadata is not None
    assert original.metadata.notes == "Original"
    assert original.phase_deg is None
    with pytest.raises(TypeError):
        definition.acoustic_measurements[0] = original  # type: ignore[index]
    with pytest.raises(FrozenInstanceError):
        setattr(definition, "notes", "Changed")
    with pytest.raises(FrozenInstanceError):
        setattr(original.metadata, "notes", "Changed")
    with pytest.raises(ValueError):
        original.spl_db[0] = 0


def test_optional_impedance_retains_missing_or_measured_zero_phase() -> None:
    magnitude = ImpedanceMeasurement([50], [7.6])
    measured = ImpedanceMeasurement([50], [7.6], [0])
    first = DriverDefinition(impedance_measurement=magnitude)
    second = replace(first, impedance_measurement=measured)
    assert first.impedance_measurement is magnitude
    assert first.impedance_measurement.phase_deg is None
    assert second.impedance_measurement is measured
    assert_array_equal(second.impedance_measurement.phase_deg, [0.0])


def test_project_identity_is_independent_of_name_and_definition() -> None:
    definition = DriverDefinition(definition_id=UUID(int=1))
    first = ProjectDriver(name="Woofer", definition=definition)
    second = ProjectDriver(name="Woofer", definition=definition)
    assert first.driver_id != second.driver_id
    assert first.driver_id != definition.definition_id
    renamed = replace(first, name="Bass")
    assert renamed.driver_id == first.driver_id
    assert renamed.definition is definition
    assert first.name == "Woofer"
    assert definition.definition_id == UUID(int=1)
    with pytest.raises(FrozenInstanceError):
        setattr(first, "driver_id", second.driver_id)


def test_settings_are_independent_and_leave_originals_unchanged() -> None:
    sound = AcousticMeasurement(
        [50, 80], [82, 86], [0, -35], metadata=MeasurementMetadata()
    )
    impedance = ImpedanceMeasurement([50], [6.8])
    definition = DriverDefinition(
        acoustic_measurements=[sound], impedance_measurement=impedance
    )
    left = ProjectDriver(name="Left", definition=definition)
    right = ProjectDriver(name="Right", definition=definition)
    settings = DriverSimulationSettings(
        level_adjustment_db=-3,
        time_offset_s=0.002,
        target_distance_m=1.5,
    )
    adjusted = replace(left, settings=settings)
    assert adjusted.driver_id == left.driver_id
    assert adjusted.settings.level_adjustment_db == -3
    assert adjusted.settings.target_distance_m == 1.5
    assert left.settings == right.settings
    assert not hasattr(right.settings, "polarity")
    assert right.settings.level_adjustment_db == 0
    assert right.settings.time_offset_s == 0
    assert right.settings.target_distance_m is None
    assert adjusted.definition is right.definition is definition
    assert sound.metadata is not None and sound.metadata.distance_m is None
    assert_array_equal(sound.spl_db, [82, 86])
    assert_array_equal(sound.phase_deg, [0, -35])
    assert_array_equal(impedance.magnitude_ohm, [6.8])
    with pytest.raises(FrozenInstanceError):
        setattr(settings, "time_offset_s", 0)


@pytest.mark.parametrize(("level", "time"), [(3.2, -0.001), (-4.2, 0.00025)])
def test_signed_adjustments(level: float, time: float) -> None:
    settings = DriverSimulationSettings(level_adjustment_db=level, time_offset_s=time)
    assert settings.level_adjustment_db == level
    assert settings.time_offset_s == time


@pytest.mark.parametrize("distance", [0.0, -0.1])
def test_invalid_target_distance(distance: float) -> None:
    with pytest.raises(ValueError, match="target_distance_m.*positive"):
        DriverSimulationSettings(target_distance_m=distance)


def test_invalid_identifiers_and_project_name() -> None:
    definition = DriverDefinition()
    with pytest.raises(TypeError, match="definition_id"):
        DriverDefinition(definition_id="123")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="definition_id"):
        DriverDefinition(definition_id=UUID(int=0))
    with pytest.raises(TypeError, match="driver_id"):
        ProjectDriver(name="W", definition=definition, driver_id=1)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="driver_id"):
        ProjectDriver(name="W", definition=definition, driver_id=UUID(int=0))
    with pytest.raises(ValueError, match="name"):
        ProjectDriver(name="  ", definition=definition)


def test_reject_incompatible_field_types() -> None:
    with pytest.raises(TypeError, match="manufacturer"):
        DriverDefinition(manufacturer=[])  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="thiele_small"):
        DriverDefinition(thiele_small={})  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="impedance_measurement"):
        DriverDefinition(impedance_measurement=AcousticMeasurement([50], [80]))  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="acoustic_measurements"):
        DriverDefinition(acoustic_measurements="")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="acoustic_measurements"):
        DriverDefinition(acoustic_measurements=[ImpedanceMeasurement([50], [8])])  # type: ignore[list-item]
    with pytest.raises(TypeError, match="definition"):
        ProjectDriver(name="A", definition=None)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="settings"):
        ProjectDriver(name="A", definition=DriverDefinition(), settings={})  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="polarity"):
        DriverPolarity(driver_id=UUID(int=1), polarity=-1)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="qms"):
        ThieleSmallParameters(qms=True)
    with pytest.raises(ValueError, match="level_adjustment_db"):
        DriverSimulationSettings(level_adjustment_db="3")  # type: ignore[arg-type]


def test_driver_construction_without_qt_or_other_loudspeakerstudio_packages() -> None:
    # Use a fresh interpreter because pytest-qt can load Qt during collection.
    program = """
import sys
from loudspeakerstudio.models import (
    DriverDefinition, ProjectDriver, ThieleSmallParameters
)
definition = DriverDefinition(thiele_small=ThieleSmallParameters(re_ohm=6.8))
ProjectDriver(name="Example", definition=definition)
print(*sys.modules, sep="\\n")
"""
    result = subprocess.run(
        [sys.executable, "-I", "-c", program],
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    forbidden = {
        "PySide6",
        "pyqtgraph",
        "sqlite3",
        "loudspeakerstudio.application",
        "loudspeakerstudio.io",
        "loudspeakerstudio.persistence",
        "loudspeakerstudio.simulation",
        "loudspeakerstudio.ui",
    }
    assert not forbidden.intersection(result.stdout.splitlines())
