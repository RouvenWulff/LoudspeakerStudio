"""Scientific and diagnostic boundaries shared by the optimized data paths."""

import csv
from math import nextafter

import numpy as np
import pytest

from loudspeakerstudio.io import (
    MeasurementImportError,
    MeasurementSource,
    import_measurement,
)
from loudspeakerstudio.models import AcousticMeasurement
from loudspeakerstudio.models._numeric import as_float64
from loudspeakerstudio.simulation.acoustic import AcousticReference, prepare_recording
from loudspeakerstudio.simulation.interpolation import _log_distance


@pytest.mark.parametrize("delimiter", [";", "\t"])
def test_decimal_comma_preserves_quotes_signed_zero_and_source(delimiter: str) -> None:
    plain = "20,25; 80,125; -0,0\r\n21;82,0;0,000000000000001"
    quoted = '20,25;"80,125";"-0,0"\r\n"21";82,0;0,000000000000001'
    for text in (plain, quoted):
        raw = text.replace(";", delimiter).encode()
        result = import_measurement(MeasurementSource("x.frd", raw))
        assert result.source.content == raw
        assert result.settings.decimal_separator == ","
        row = result.measurement
        assert isinstance(row, AcousticMeasurement)
        assert row.frequency_hz.tobytes() == np.array([20.25, 21.0]).tobytes()
        assert row.spl_db.tobytes() == np.array([80.125, 82.0]).tobytes()
        assert row.phase_deg is not None
        assert row.phase_deg.tobytes() == np.array([-0.0, 1e-15]).tobytes()


@pytest.mark.parametrize("token", ["", "8.5", "1,23,4", "1e-600", "9007199254740993"])
def test_settled_decimal_comma_retains_error_position(token: str) -> None:
    raw = f"20,25;80,125;0\n\n21;{token};-1".encode()
    with pytest.raises(MeasurementImportError) as caught:
        import_measurement(MeasurementSource("x.frd", raw))
    issue = caught.value.diagnostic
    assert (issue.code, issue.line, issue.column, issue.token) == (
        "number",
        3,
        2,
        token,
    )


def test_plain_csv_still_checks_each_field_limit() -> None:
    limit = csv.field_size_limit()
    for extra in (0, 1):
        field = "0" * (limit + extra)
        raw = f"20,1;8,1;0\n21;{field};1".encode()
        source = MeasurementSource("x.frd", raw)
        if extra:
            with pytest.raises(MeasurementImportError) as caught:
                import_measurement(source)
            issue = caught.value.diagnostic
            assert (issue.code, issue.line) == ("structure", 2)
        else:
            row = import_measurement(source).measurement
            assert isinstance(row, AcousticMeasurement)
            assert row.spl_db[1] == 0.0


def test_native_float_arrays_keep_value_and_ownership_checks() -> None:
    levels = np.array([80.0, 1.0, -0.0, 2.0])[::2]
    measurement = AcousticMeasurement(np.array([20.0, 40.0]), levels)
    levels[:] = np.inf
    assert measurement.spl_db.tobytes() == np.array([80.0, -0.0]).tobytes()
    with pytest.raises(ValueError, match="only finite"):
        as_float64("level", levels)
    with pytest.raises(ValueError, match="unmasked"):
        as_float64("level", np.ma.array([1.0], mask=[True]))
    with pytest.raises(ValueError, match="booleans"):
        as_float64("level", [1.0, False])
    with pytest.raises(ValueError, match="integer precision"):
        as_float64("level", [1.0, 2**53 + 1])
    converted = as_float64("level", np.array([-0.0, 42.0], dtype=">f8"))
    assert converted.tobytes() == np.array([-0.0, 42.0]).tobytes()


def test_exact_grid_distinguishes_unknown_phase_from_zero() -> None:
    hz = np.array([20.0, 40.0, 80.0])
    ref = AcousticReference()
    absent = AcousticMeasurement(hz, [1.0, 2.0, 3.0])
    item = prepare_recording(absent, hz.copy(), ref)
    assert not item.interpolated and item.issues == ("missing_phase",)
    assert np.isnan(np.frombuffer(item.phase, np.float64)).all()
    phase = np.array([0.0, -0.0, 360.0])
    recorded = AcousticMeasurement(hz, absent.spl_db, phase)
    exact = prepare_recording(recorded, hz.copy(), ref)
    assert not exact.interpolated and not exact.issues
    assert exact.phase == phase.tobytes()
    # Same size and endpoints, one interior coordinate displaced by one ULP.
    hz[1] = nextafter(40.0, 80.0)
    changed = prepare_recording(recorded, hz, ref)
    assert changed.interpolated and changed.issues == ("unknown_phase_mode",)
    assert np.isnan(np.frombuffer(changed.phase, np.float64)[1])
    assert exact.phase == phase.tobytes()


def test_close_log_distance_agrees_with_mixed_extreme_span() -> None:
    low = np.array([10000.0, 100000.0, 1e-300])
    high = np.array([nextafter(10000.0, 20000.0), nextafter(100000.0, 2e5), 1e300])
    mixed = _log_distance(low, high)
    close = _log_distance(low[:2], high[:2])
    assert np.isfinite(mixed).all() and (mixed > 0).all()
    assert close.tobytes() == mixed[:2].tobytes()
    np.testing.assert_allclose(
        close, (high[:2] - low[:2]) / low[:2], rtol=3e-16, atol=0
    )
