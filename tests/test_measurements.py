"""Verify original measurement data, validation and package independence."""

import subprocess
import sys
from dataclasses import FrozenInstanceError

import numpy as np
import pytest
from numpy.testing import assert_array_equal
from numpy.typing import ArrayLike

from loudspeakerstudio.models import (
    AcousticMeasurement,
    ImpedanceMeasurement,
    MeasurementMetadata,
    MeasurementPlane,
)

type Model = type[AcousticMeasurement] | type[ImpedanceMeasurement]
both_models = pytest.mark.parametrize(
    "model", [AcousticMeasurement, ImpedanceMeasurement]
)
nonfinite = pytest.mark.parametrize("bad", [np.nan, np.inf, -np.inf])


@pytest.mark.parametrize(
    ("angle", "plane"),
    [
        (-15.5, MeasurementPlane.HORIZONTAL),
        (30.0, MeasurementPlane.VERTICAL),
        (0.0, None),
        (None, MeasurementPlane.VERTICAL),
    ],
)
def test_acoustic_response(angle: float | None, plane: MeasurementPlane | None) -> None:
    response = AcousticMeasurement(
        frequency_hz=[25, 100, 800],
        spl_db=[-12.5, 0, 130.25],
        angle_deg=angle,
        plane=plane,
    )
    assert_array_equal(response.frequency_hz, [25.0, 100.0, 800.0], strict=True)
    assert_array_equal(response.spl_db, [-12.5, 0.0, 130.25], strict=True)
    assert response.angle_deg == angle
    assert response.plane is plane


def test_impedance_response() -> None:
    response = ImpedanceMeasurement(
        frequency_hz=[30, 47, 150],
        magnitude_ohm=[5.25, 34, 6.5],
        phase_deg=[35, 0, -21.5],
    )
    assert_array_equal(response.frequency_hz, [30.0, 47.0, 150.0], strict=True)
    assert_array_equal(response.magnitude_ohm, [5.25, 34.0, 6.5], strict=True)
    assert_array_equal(response.phase_deg, [35.0, 0.0, -21.5], strict=True)


@both_models
def test_missing_phase_is_distinct_from_zero(model: Model) -> None:
    missing = model([50], [8])
    measured = model([50], [8], phase_deg=[0])
    assert missing.phase_deg is None
    assert missing.metadata is None
    assert_array_equal(measured.phase_deg, [0.0], strict=True)


@both_models
@pytest.mark.parametrize("phase", [[179, -179, 0], [540, 181, -720]])
def test_phase_preserves_wrapping(model: Model, phase: list[int]) -> None:
    response = model([50, 100, 200], [6, 8, 7], phase)
    assert_array_equal(response.phase_deg, phase)


def test_unknown_metadata_and_direction_stay_unknown() -> None:
    metadata = MeasurementMetadata(original_filename="woofer_15.frd")
    response = AcousticMeasurement([30], [80], metadata=metadata)
    assert response.angle_deg is None
    assert response.plane is None
    assert metadata.distance_m is None
    assert metadata.reference is None
    assert metadata.notes is None


@both_models
def test_frozen_metadata(model: Model) -> None:
    metadata = MeasurementMetadata(
        original_filename="sample.txt", distance_m=1.25, reference="run A", notes=""
    )
    response = model([50], [8], metadata=metadata)
    with pytest.raises(FrozenInstanceError):
        setattr(metadata, "distance_m", 2.0)
    with pytest.raises(FrozenInstanceError):
        setattr(response, "metadata", None)
    assert response.metadata is not None
    assert response.metadata.original_filename == "sample.txt"
    assert response.metadata.distance_m == 1.25
    assert response.metadata.reference == "run A"
    assert response.metadata.notes == ""


@both_models
def test_reject_mutable_metadata(model: Model) -> None:
    with pytest.raises(TypeError, match="metadata"):
        model([50], [8], metadata={})  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="notes"):
        MeasurementMetadata(notes=["shared"])  # type: ignore[arg-type]


def test_reject_unknown_plane() -> None:
    with pytest.raises(TypeError, match="plane"):
        AcousticMeasurement([50], [80], plane="diagonal")  # type: ignore[arg-type]


@both_models
def test_input_and_output_cannot_change_samples(model: Model) -> None:
    source = np.array([[30, 8, 12], [80, 7, -15]], dtype=np.float64)
    response = model(source[:, 0], source[:, 1], source[:, 2])
    source[:] = 0
    values = (
        response.spl_db
        if isinstance(response, AcousticMeasurement)
        else response.magnitude_ohm
    )
    phase = response.phase_deg
    assert phase is not None
    for view in (response.frequency_hz, values, phase):
        assert not view.flags.writeable
        with pytest.raises(ValueError):
            view[0] = 99
        with pytest.raises(ValueError):
            view.setflags(write=True)
        reshaped = view.reshape((1, 2), copy=False)
        assert not reshaped.flags.writeable

    assert response.phase_deg is not phase

    assert_array_equal(response.frequency_hz, [30, 80])
    assert_array_equal(response.phase_deg, [12, -15])
    if isinstance(response, AcousticMeasurement):
        assert_array_equal(response.spl_db, [8, 7])
    else:
        assert_array_equal(response.magnitude_ohm, [8, 7])


@both_models
@pytest.mark.parametrize(
    ("data", "reason"),
    [
        ([], "empty"),
        (10, "one-dimensional"),
        ([[10, 20]], "one-dimensional"),
    ],
)
def test_series_shape(model: Model, data: ArrayLike, reason: str) -> None:
    with pytest.raises(ValueError, match=f"frequency_hz.*{reason}"):
        model(data, [8, 9])
    with pytest.raises(ValueError, match=f"(spl_db|magnitude_ohm).*{reason}"):
        model([10, 20], data)
    with pytest.raises(ValueError, match=f"phase_deg.*{reason}"):
        model([10, 20], [8, 9], data)


@both_models
@pytest.mark.parametrize("data", [[8], [8, 9, 10]])
def test_lengths_must_match(model: Model, data: list[int]) -> None:
    with pytest.raises(ValueError, match="(spl_db|magnitude_ohm).*length"):
        model([10, 20], data)
    with pytest.raises(ValueError, match="phase_deg.*length"):
        model([10, 20], [8, 9], data)


@both_models
@nonfinite
def test_nonfinite_samples(model: Model, bad: float) -> None:
    with pytest.raises(ValueError, match="frequency_hz.*finite"):
        model([10, bad], [8, 9])
    with pytest.raises(ValueError, match="(spl_db|magnitude_ohm).*finite"):
        model([10, 20], [bad, 9])
    with pytest.raises(ValueError, match="phase_deg.*finite"):
        model([10, 20], [8, 9], [0, bad])


@both_models
@pytest.mark.parametrize(
    ("frequencies", "reason"),
    [
        ([0, 10, 20], "positive"),
        ([-1, 10, 20], "positive"),
        ([10, 20, 20], "strictly increasing"),
        ([10, 30, 20], "strictly increasing"),
    ],
)
def test_invalid_grid(model: Model, frequencies: list[int], reason: str) -> None:
    with pytest.raises(ValueError, match=f"frequency_hz.*{reason}"):
        model(frequencies, [8, 9, 10])


@pytest.mark.parametrize("bad", [0.0, -0.5])
def test_nonpositive_impedance(bad: float) -> None:
    with pytest.raises(ValueError, match="magnitude_ohm.*positive"):
        ImpedanceMeasurement([50, 100], [8, bad])


@nonfinite
def test_nonfinite_geometry(bad: float) -> None:
    with pytest.raises(ValueError, match="angle_deg.*finite"):
        AcousticMeasurement([50], [80], angle_deg=bad)
    with pytest.raises(ValueError, match="distance_m.*finite"):
        MeasurementMetadata(distance_m=bad)


@pytest.mark.parametrize("distance", [0.0, -1.0])
def test_nonpositive_distance(distance: float) -> None:
    with pytest.raises(ValueError, match="distance_m.*positive"):
        MeasurementMetadata(distance_m=distance)


@both_models
@pytest.mark.parametrize(
    "values",
    [[1 + 2j], ["8"], [True], np.ma.array([8], mask=[True]), [2**53 + 1]],
)
def test_reject_invalid_or_lossy_conversions(model: Model, values: ArrayLike) -> None:
    with pytest.raises(ValueError, match="spl_db|magnitude_ohm"):
        model([50], values)


@both_models
@pytest.mark.parametrize("values", [[1.0, False], [1, True], [2**53 + 1, 0.5]])
def test_mixed_sequences_preserve_input_validation(
    model: Model, values: ArrayLike
) -> None:
    with pytest.raises(ValueError, match="phase_deg"):
        model([50, 100], [8, 7], phase_deg=values)


@pytest.mark.parametrize("number", [float, np.float32, np.float64, np.longdouble])
def test_decimal_measurements(
    number: type[float] | type[np.float32] | type[np.float64] | type[np.longdouble],
) -> None:
    # Parse from text so longdouble inputs have not already rounded to float64.
    frequency = [number("63.1")]
    phase = [number("-12.3")]
    metadata = MeasurementMetadata(distance_m=number("1.1"))
    acoustic = AcousticMeasurement(
        frequency, [number("87.2")], phase, angle_deg=number("17.1"), metadata=metadata
    )
    impedance = ImpedanceMeasurement(frequency, [number("6.8")], phase)

    # Widening a float32 must preserve its original single-precision value.
    expected = [63.1, 87.2, 6.8, -12.3, 17.1, 1.1]
    if number is np.float32:
        expected = [float(np.float32(value)) for value in expected]
    hz, spl, ohm, degrees, angle, distance = expected
    for measurement in (acoustic, impedance):
        assert_array_equal(measurement.frequency_hz, [hz], strict=True)
        assert_array_equal(measurement.phase_deg, [degrees], strict=True)
    assert_array_equal(acoustic.spl_db, [spl], strict=True)
    assert_array_equal(impedance.magnitude_ohm, [ohm], strict=True)
    assert acoustic.angle_deg == angle
    assert metadata.distance_m == distance


@both_models
def test_converted_samples_remain_immutable(model: Model) -> None:
    source = np.array(["63.1", "87.2"], dtype=np.longdouble)
    measurement = model(source, [8, 9])
    source[:] = 0
    assert_array_equal(measurement.frequency_hz, [63.1, 87.2], strict=True)
    with pytest.raises(ValueError):
        measurement.frequency_hz.setflags(write=True)
    with pytest.raises(ValueError):
        measurement.frequency_hz[0] = 50


@pytest.mark.skipif(
    np.finfo(np.longdouble).nmant <= np.finfo(np.float64).nmant,
    reason="longdouble has no additional precision",
)
@both_models
def test_distinct_frequencies_must_remain_distinct_in_float64(model: Model) -> None:
    first = np.longdouble(64)
    second = np.nextafter(first, np.longdouble(65))
    assert first < second
    assert float(first) == float(second)
    with pytest.raises(ValueError, match="frequency_hz.*strictly increasing"):
        model([first, second], [8, 9])


@pytest.mark.skipif(
    np.finfo(np.longdouble).maxexp <= np.finfo(np.float64).maxexp,
    reason="longdouble has no larger exponent range",
)
def test_finite_input_overflow_is_rejected() -> None:
    large = np.finfo(np.longdouble).max
    assert np.isfinite(large)
    with pytest.raises(ValueError, match="spl_db.*float64"):
        AcousticMeasurement([50], [-large])
    with pytest.raises(ValueError, match="phase_deg.*float64"):
        ImpedanceMeasurement([50], [8], [large])
    with pytest.raises(ValueError, match="angle_deg.*float64"):
        AcousticMeasurement([50], [80], angle_deg=large)
    with pytest.raises(ValueError, match="distance_m.*float64"):
        MeasurementMetadata(distance_m=large)


def test_positive_quantities_must_remain_positive_in_float64() -> None:
    tiny = np.finfo(np.longdouble).smallest_subnormal
    if float(tiny) != 0.0:
        pytest.skip("longdouble cannot represent a positive value rounding to zero")
    assert tiny > 0
    with pytest.raises(ValueError, match="frequency_hz.*positive"):
        AcousticMeasurement([tiny], [80])
    with pytest.raises(ValueError, match="magnitude_ohm.*positive"):
        ImpedanceMeasurement([50], [tiny])
    with pytest.raises(ValueError, match="distance_m.*positive"):
        MeasurementMetadata(distance_m=tiny)


def test_integer_precision_checked_after_mixed_sequence_promotion() -> None:
    inexact = 2**53 + 1
    phase: list[int | np.longdouble] = [inexact, np.longdouble("0.1")]
    with pytest.raises(ValueError, match="phase_deg.*integer"):
        AcousticMeasurement([50, 100], [80, 85], phase)
    with pytest.raises(ValueError, match="distance_m.*integer"):
        MeasurementMetadata(distance_m=inexact)
    with pytest.raises(ValueError, match="magnitude_ohm.*integer"):
        ImpedanceMeasurement([50], np.array([inexact], dtype=np.uint64))
    exact = 2**53 + 2
    assert_array_equal(AcousticMeasurement([50], [exact]).spl_db, [float(exact)])


def test_models_are_independent() -> None:
    # pytest-qt may have imported Qt before test collection.
    program = """
import sys
from loudspeakerstudio.models import AcousticMeasurement, ImpedanceMeasurement
AcousticMeasurement([50], [80])
ImpedanceMeasurement([50], [8])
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
