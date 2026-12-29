"""Synthetic native impedance exports. No third-party data."""

import pytest
from numpy.testing import assert_array_equal

from loudspeakerstudio.io import (
    ColumnMapping,
    ImportSettings,
    MeasurementImportError,
    MeasurementSource,
    MeasurementType,
    import_measurement,
    preview_measurement,
)
from loudspeakerstudio.models import ImpedanceMeasurement

SIGNATURE = "* This data was exported from the Dayton Audio Test System: DATS"
HEADER = "Freq    Impedance Phase"


def native(*lines: str, newline: str = "\n") -> MeasurementSource:
    return MeasurementSource(
        "probe.TXT", newline.join((SIGNATURE, "*", *lines)).encode()
    )


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
@pytest.mark.parametrize("sep", ["\t", "    "])
@pytest.mark.parametrize(
    "parameters", [(), ("Re\t0 [Ohms]",), ("D  0 [mm]", "Qms 1.2", "Vas\t0 [liters]")]
)
def test_native_export(newline: str, sep: str, parameters: tuple[str, ...]) -> None:
    data = native(
        *parameters,
        "* comment",
        HEADER,
        sep.join(("10.25", "7.0", "-4.25")),
        sep.join(("20", "6.75", "+2")),
        newline=newline,
    )
    preview = preview_measurement(data)
    assert preview.diagnostic is None
    assert preview.header and preview.header.line == 4 + len(parameters)
    assert preview.rows[0].line == 5 + len(parameters)
    assert preview.settings.measurement_type is MeasurementType.IMPEDANCE
    m = import_measurement(data, preview.settings).measurement
    assert isinstance(m, ImpedanceMeasurement)
    assert_array_equal(m.frequency_hz, [10.25, 20])
    assert_array_equal(m.magnitude_ohm, [7, 6.75])
    assert_array_equal(m.phase_deg, [-4.25, 2])


@pytest.mark.parametrize(
    "row",
    ["20 NaN 0", "20 3 inf", "10 5 0", "9 5 0", "20 -1 0", "20 0 0", "20 6", "oops"],
)
def test_bad_row(row: str) -> None:
    with pytest.raises(MeasurementImportError, match="probe.TXT:7:"):
        import_measurement(native("Re 0", HEADER, "10 6 0", "", row))


@pytest.mark.parametrize(
    "rows",
    [
        (),
        ("Re 0",),
        (HEADER,),
        ("1 2 3", HEADER, "20 6 1"),
        ("Freq SPL Phase", "20 6 0"),
        ("Re inf", HEADER, "20 6 0"),
        ("Freq Impedance", "20 6 0"),
    ],
)
def test_no_guessing(rows: tuple[str, ...]) -> None:
    with pytest.raises(MeasurementImportError, match="DATS|No measurement"):
        import_measurement(native(*rows))


@pytest.mark.parametrize(
    "settings",
    [
        ImportSettings(measurement_type=MeasurementType.ACOUSTIC),
        ImportSettings(columns=ColumnMapping(1, 0, 2)),
        ImportSettings(header=False),
    ],
)
def test_wrong_role(settings: ImportSettings) -> None:
    with pytest.raises(MeasurementImportError):
        import_measurement(native(HEADER, "10 5 0"), settings)
