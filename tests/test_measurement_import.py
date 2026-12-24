"""Independent text fixtures for the single-file measurement boundary."""

import codecs
import subprocess
import sys
from dataclasses import FrozenInstanceError, replace
from pathlib import Path
from typing import Literal

import numpy as np
import pytest
from numpy.testing import assert_array_equal

from loudspeakerstudio.io import (
    ColumnMapping,
    ImportDiagnostic,
    ImportSettings,
    MeasurementImportError,
    MeasurementSource,
    MeasurementType,
    import_measurement,
    preview_measurement,
)
from loudspeakerstudio.models import (
    AcousticMeasurement,
    ImpedanceMeasurement,
    MeasurementMetadata,
    MeasurementPlane,
)

ACOUSTIC = MeasurementType.ACOUSTIC
IMPEDANCE = MeasurementType.IMPEDANCE


def source(text: str, filename: str = "sample.frd") -> MeasurementSource:
    return MeasurementSource(filename, text.encode("utf-8"))


def failure(
    data: MeasurementSource, settings: ImportSettings = ImportSettings()
) -> ImportDiagnostic:
    with pytest.raises(MeasurementImportError) as caught:
        import_measurement(data, settings)
    diagnostic = caught.value.diagnostic
    assert diagnostic.filename == data.filename
    assert data.filename in str(caught.value)
    return diagnostic


def test_irregular_acoustic_grid_preserves_original_data(tmp_path: Path) -> None:
    path = tmp_path / "treble_-30.FRD"
    raw = codecs.BOM_UTF8 + (
        b"* independent fixture\r\n"
        b"* Data: Frequency (Hertz), SPL (dB), Phase (degrees)\r\n"
        b"\r\n  19.150   +81.10   179\r\n"
        b"# note\r\n63.1  -1.25 -179\r\n"
        b"  // second range\r\n  1.01e+2 0 -7.2E2\r\n"
        b"15005  87.2   +540"
    )
    path.write_bytes(raw)
    result = import_measurement(path)
    assert path.read_bytes() == result.source.content == raw
    assert result.source.filename == path.name
    assert result.settings.measurement_type is ACOUSTIC
    assert result.settings.columns == ColumnMapping(0, 1, 2)
    assert result.settings.delimiter == "whitespace"
    m = result.measurement
    assert isinstance(m, AcousticMeasurement)
    assert_array_equal(m.frequency_hz, [19.15, 63.1, 101.0, 15005.0], strict=True)
    assert_array_equal(m.spl_db, [81.1, -1.25, 0.0, 87.2], strict=True)
    assert_array_equal(m.phase_deg, [179.0, -179.0, -720.0, 540.0], strict=True)
    assert m.angle_deg is None and m.plane is None
    assert m.metadata == MeasurementMetadata(original_filename=path.name)


@pytest.mark.parametrize("filename", ["speaker.frd", "speaker.zma"])
def test_missing_phase_and_measured_zero(filename: str) -> None:
    missing = import_measurement(source("20 8\n80 7", filename)).measurement
    measured = import_measurement(source("20 8 0\n80 7 -0.0", filename)).measurement
    assert missing.phase_deg is None
    assert measured.phase_deg is not None
    assert_array_equal(measured.phase_deg, [0.0, 0.0], strict=True)
    assert np.signbit(measured.phase_deg[1])
    if filename.endswith(".zma"):
        assert isinstance(missing, ImpedanceMeasurement)
        assert_array_equal(missing.magnitude_ohm, [8.0, 7.0])
    else:
        assert isinstance(missing, AcousticMeasurement)
        assert_array_equal(missing.spl_db, [8.0, 7.0])


def test_impedance_phase_and_metadata() -> None:
    original = source(
        "* Data: Frequency (Hertz), Impedance (ohms), Phase (degrees)\n"
        "20\t6.8\t0\n47.25\t+32.6\t-80.1\n80\t7.1\t+361.4",
        "Woofer.ZMA",
    )
    metadata = MeasurementMetadata("lab.zma", reference="run 7", notes="fixture")
    result = import_measurement(original, ImportSettings(metadata=metadata))
    assert result.source is original
    assert result.settings.delimiter == "\t"
    assert result.settings.measurement_type is IMPEDANCE
    m = result.measurement
    assert isinstance(m, ImpedanceMeasurement)
    assert m.metadata is metadata
    assert_array_equal(m.frequency_hz, [20.0, 47.25, 80.0])
    assert_array_equal(m.magnitude_ohm, [6.8, 32.6, 7.1])
    assert_array_equal(m.phase_deg, [0.0, -80.1, 361.4])
    assert m.phase_deg is not None
    for series in (m.frequency_hz, m.magnitude_ohm, m.phase_deg):
        with pytest.raises(ValueError):
            series.setflags(write=True)


def test_source_retained_independently_of_path(tmp_path: Path) -> None:
    path = tmp_path / "bass_90.frd"
    path.write_bytes(b"20 78.9\n30 79.5\n")
    metadata = MeasurementMetadata(distance_m=1.25, reference="measured", notes="  A ")
    settings = ImportSettings(
        metadata=metadata, angle_deg=-12.3, plane=MeasurementPlane.VERTICAL
    )
    preview = preview_measurement(path, settings)
    assert preview.source.content == path.read_bytes()
    path.write_bytes(b"changed")
    result = import_measurement(preview.source, settings)
    assert result.source is preview.source
    assert result.source.content == b"20 78.9\n30 79.5\n"
    assert path.read_bytes() == b"changed"
    m = result.measurement
    assert isinstance(m, AcousticMeasurement)
    assert m.metadata == replace(metadata, original_filename="bass_90.frd")
    assert m.plane is MeasurementPlane.VERTICAL
    assert m.angle_deg == -12.3
    assert_array_equal(m.spl_db, [78.9, 79.5])
    with pytest.raises(FrozenInstanceError):
        setattr(result.source, "content", b"")
    with pytest.raises(FrozenInstanceError):
        setattr(result, "measurement", None)
    with pytest.raises(ValueError):
        m.spl_db[0] = 0


@pytest.mark.parametrize(
    ("text", "delimiter", "decimal"),
    [
        ("+20.5  .91e2 -5.25", "whitespace", "."),
        ("20,5 91,0 -5,25", "whitespace", ","),
        ("20,5\t91\t-5,25", "\t", ","),
        ("20,5; 9,1E1; -5,25", ";", ","),
        ('"20.5", "91", "-5.25"', ",", "."),
        ("20.5,91,-5.25", ",", "."),
        ("20.5, 91, -5.25", ",", "."),
    ],
)
def test_text_conventions(text: str, delimiter: str, decimal: str) -> None:
    result = import_measurement(source(text))
    assert result.settings.delimiter == delimiter
    assert result.settings.decimal_separator == decimal
    m = result.measurement
    assert isinstance(m, AcousticMeasurement)
    assert_array_equal(m.frequency_hz, [20.5])
    assert_array_equal(m.spl_db, [91.0])
    assert_array_equal(m.phase_deg, [-5.25])


@pytest.mark.parametrize(
    ("name", "text", "kind"),
    [
        ("acoustic.txt", "Freq (Hz) SPL (dB) Phase (deg)\n20 87 30", ACOUSTIC),
        ("acoustic.csv", "Hz,dB SPL,°\n20,87,30", ACOUSTIC),
        (
            "electric.txt",
            "Frequency_Hz\tMagnitude_Ohm\tPhase_deg\n20\t87\t30",
            IMPEDANCE,
        ),
        ("electric.csv", "Frequency [Hz];|Z| [Ω];Phase [°]\n20;87;30", IMPEDANCE),
    ],
)
def test_recognized_headers(name: str, text: str, kind: MeasurementType) -> None:
    result = import_measurement(source(text, name))
    assert result.settings.measurement_type is kind
    assert result.settings.header is True
    assert_array_equal(result.measurement.phase_deg, [30.0])


def test_generic_reordered_with_extra_columns_and_explicit_decimal() -> None:
    data = source(
        'phase;note;SPL;frequency\n0;"A; B";80,125;50\n-15;B;83,125;125', "lab.csv"
    )
    settings = ImportSettings(
        measurement_type=ACOUSTIC,
        columns=ColumnMapping(3, 2, 0),
        delimiter=";",
        decimal_separator=",",
        header=True,
    )
    preview = preview_measurement(data, settings)
    assert preview.diagnostic is None
    assert preview.header is not None and preview.header.line == 1
    assert preview.header.fields == ("phase", "note", "SPL", "frequency")
    assert preview.column_count == 4
    assert preview.rows[0].fields == ("0", "A; B", "80,125", "50")
    assert preview.settings == settings
    m = import_measurement(data, settings).measurement
    assert isinstance(m, AcousticMeasurement)
    assert_array_equal(m.frequency_hz, [50, 125])
    assert_array_equal(m.spl_db, [80.125, 83.125])
    assert_array_equal(m.phase_deg, [0.0, -15.0])


def test_explicit_type_and_unknown_header() -> None:
    data = source("Y,X,Note\n6.8,25,abc", "misnamed.frd")
    m = import_measurement(
        data,
        ImportSettings(
            measurement_type=IMPEDANCE, columns=ColumnMapping(1, 0), header=True
        ),
    ).measurement
    assert isinstance(m, ImpedanceMeasurement)
    assert_array_equal(m.frequency_hz, [25.0])
    assert_array_equal(m.magnitude_ohm, [6.8])
    assert m.phase_deg is None


def test_generic_headerless_needs_explicit_roles() -> None:
    data = source("20 8 9\n30 6 8", "sample.txt")
    preview = preview_measurement(data)
    assert preview.settings.measurement_type is None
    assert preview.diagnostic == failure(data)
    assert preview.column_count == 3 and len(preview.rows) == 2
    assert preview.candidate_columns == ColumnMapping(0, 1, 2)
    assert preview.settings.columns is None
    assert "measurement type" in failure(data).message
    options = ImportSettings(measurement_type=IMPEDANCE)
    assert "Columns in Advanced settings" in failure(data, options).message
    result = import_measurement(data, replace(options, columns=ColumnMapping(0, 2)))
    assert isinstance(result.measurement, ImpedanceMeasurement)
    assert_array_equal(result.measurement.magnitude_ohm, [9.0, 8.0])
    assert result.measurement.phase_deg is None


def test_preview_is_not_validation() -> None:
    data = source("# note\n\nHz,SPL\n1,81\n2,82\n3,83\n4,84\n5,85\n6,bad", "lab.csv")
    preview = preview_measurement(data)
    assert preview.diagnostic is None and len(preview.rows) == 5
    assert preview.rows[-1].line == 8
    assert preview.settings.columns == ColumnMapping(0, 1)
    assert preview.settings.measurement_type is ACOUSTIC
    error = failure(data)
    assert (error.code, error.line, error.column, error.token) == (
        "number",
        9,
        2,
        "bad",
    )


@pytest.mark.parametrize(
    ("text", "code", "line", "column"),
    [
        ("", "format", None, None),
        ("* notes\n\n// only", "format", None, None),
        ("Hz SPL Phase", "format", 1, None),
        ("# note\n25", "columns", 2, None),
        ("20 5\n30 6 2", "structure", 2, 3),
        ("20 5 1\n\n# test\n30 6", "structure", 4, 3),
        ("Hz,SPL,deg\n20,81,1\n40,82,", "number", 3, 3),
        ("20\t5\t0\n30\t\t3", "number", 2, 2),
        ("20;5;1\n30;6;bad", "number", 2, 3),
        ("20,80,0\n,81,0", "number", 2, 1),
        ('20;5\n30;"6', "structure", 2, None),
        ("bad 81 0\n40 90 2", "number", 1, 1),
        ("# start\n20 88\nFrequency SPL\n40 91", "number", 3, 1),
        ("20 88\n20 99", "domain", 2, 1),
        ("# data\n\n60 88\n40 90", "domain", 4, 1),
        ("20 88\n0 89", "domain", 2, 1),
        ("-1 88", "domain", 1, 1),
        ("64 8\n64.000000000000001 9", "domain", 2, 1),
        ("1 2 3 4", "format", 1, None),
    ],
)
def test_no_repairs(text: str, code: str, line: int | None, column: int | None) -> None:
    error = failure(source(text))
    assert (error.code, error.line, error.column) == (code, line, column)
    assert error.message


@pytest.mark.parametrize("invalid", ["0", "-0.01"])
def test_nonpositive_impedance(invalid: str) -> None:
    data = source(f"* example\n20 7 0\n50 {invalid} 12", "driver.zma")
    error = failure(data)
    assert (error.code, error.line, error.column, error.token) == (
        "domain",
        3,
        2,
        invalid,
    )
    assert "positive" in error.message


def test_domain_location_uses_original_columns_and_validation_order() -> None:
    data = source("Ohm;Hz\n0;20\n# comment\n7;20", "x.csv")
    error = failure(data, ImportSettings(columns=ColumnMapping(1, 0)))
    assert (error.line, error.column, error.token) == (4, 2, "20")
    assert "strictly increasing" in error.message


@pytest.mark.parametrize(
    "token",
    [
        "NaN",
        "-inf",
        "+Infinity",
        "1e309",
        "-1e-500",
        "4e-9999999999999999",
        "9007199254740993",
        "1_000",
        "0x20",
        "8d3",
        "8.9dB",
        "1.2.3",
        "1,000.2",
        "--2",
    ],
)
def test_bad_tokens(token: str) -> None:
    error = failure(source(f"20;84;0\n80;85;{token}"))
    assert (error.code, error.line, error.column, error.token) == (
        "number",
        2,
        3,
        token,
    )
    assert "sample.frd:2:3" in str(error)


def test_representable_extremes_and_zero_exponent() -> None:
    data = source("5e-324 9007199254740994 -0e-500\n1e308 -1.2e308 +5e-324")
    m = import_measurement(data).measurement
    assert isinstance(m, AcousticMeasurement)
    tiny = np.finfo(np.float64).smallest_subnormal
    assert_array_equal(m.frequency_hz, [tiny, 1e308])
    assert_array_equal(m.spl_db, [9007199254740994.0, -1.2e308])
    assert_array_equal(m.phase_deg, [-0.0, tiny])


@pytest.mark.parametrize(
    "text",
    [
        "20;8,1\n30;8.2",
        "1,000;85",
        "1,000,85",
        "20;1,000,000",
        '20,"81,2"',
        "1,000 89.2",
        "20 1.20,3",
    ],
)
def test_ambiguous_or_mixed_separators(text: str) -> None:
    assert failure(source(text)).code in {"format", "number"}


def test_explicit_decimal_and_delimiter_resolve_ambiguity() -> None:
    result = import_measurement(
        source("1,000;8,500"), ImportSettings(decimal_separator=",")
    )
    assert isinstance(result.measurement, AcousticMeasurement)
    assert_array_equal(result.measurement.frequency_hz, [1.0])
    assert_array_equal(result.measurement.spl_db, [8.5])
    result = import_measurement(source("20,100,0"), ImportSettings(delimiter=","))
    assert_array_equal(result.measurement.phase_deg, [0.0])


@pytest.mark.parametrize(
    ("filename", "header"),
    [
        ("x.frd", "Frequency (kHz),SPL (dB),Phase (deg)"),
        ("x.frd", "Frequency (Hz),Amplitude,Phase (deg)"),
        ("x.frd", "Hz,Normalized SPL,deg"),
        ("x.frd", "Hz,dBFS,deg"),
        ("x.frd", "Hz,Ohm,deg"),
        ("x.frd", "* Freq(Hz) SPL(dB) Phase(rad)"),
        ("x.zma", "* Data: Frequency (Hertz), SPL (dB), Phase (degrees)"),
        ("x.zma", "Hz,Impedance (dB),deg"),
        ("x.txt", "Hz,SPL,rad"),
        ("x.csv", "Frequency (Hz),magnitude,phase"),
        ("x.csv", "SPL,Hz,deg"),
        ("x.csv", "Hz,SPL,SPL"),
    ],
)
def test_unsupported_or_conflicting_labels(filename: str, header: str) -> None:
    assert failure(source(header + "\n20,80,0", filename)).code == "format"


@pytest.mark.parametrize(
    "settings",
    [
        ImportSettings(columns=ColumnMapping(0, 0)),
        ImportSettings(columns=ColumnMapping(0, 1, 1)),
        ImportSettings(columns=ColumnMapping(-1, 0)),
        ImportSettings(columns=ColumnMapping(False, 1)),
        ImportSettings(delimiter=",", decimal_separator=","),
        ImportSettings(encoding="utf-7"),  # type: ignore[arg-type]
        ImportSettings(delimiter=":"),  # type: ignore[arg-type]
        ImportSettings(plane="vertical"),  # type: ignore[arg-type]
        ImportSettings(measurement_type=IMPEDANCE, angle_deg=0),
        ImportSettings(angle_deg=float("inf")),
        ImportSettings(angle_deg=2**53 + 1),
    ],
)
def test_invalid_settings(settings: ImportSettings) -> None:
    assert failure(source("20 80"), settings).code == "configuration"


def test_invalid_mapping_location() -> None:
    error = failure(source("20 8"), ImportSettings(columns=ColumnMapping(0, 1, 2)))
    assert (error.code, error.line, error.column) == ("columns", 1, 3)


def test_strict_encoding_and_explicit_override() -> None:
    data = MeasurementSource("legacy.frd", b"* note\r\n* \x80\r\n20 85")
    error = failure(data)
    assert error.code == "encoding" and error.line == 2
    result = import_measurement(data, ImportSettings(encoding="cp1252"))
    assert result.source is data
    assert_array_equal(result.measurement.frequency_hz, [20.0])


def test_file_access_error(tmp_path: Path) -> None:
    with pytest.raises(MeasurementImportError) as caught:
        import_measurement(tmp_path / "absent.zma")
    assert caught.value.diagnostic.code == "access"
    assert caught.value.diagnostic.filename == "absent.zma"
    assert isinstance(caught.value.__cause__, OSError)


def test_import_without_desktop_or_application_services() -> None:
    program = """
import sys
from loudspeakerstudio.io import MeasurementSource, import_measurement
import_measurement(MeasurementSource('case.zma', b'20 8'))
print(*sys.modules, sep='\\n')
"""
    result = subprocess.run(
        [sys.executable, "-I", "-c", program],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    forbidden = {
        "PySide6",
        "pyqtgraph",
        "sqlite3",
        "loudspeakerstudio.ui",
        "loudspeakerstudio.application",
        "loudspeakerstudio.persistence",
        "loudspeakerstudio.simulation",
    }
    assert not forbidden.intersection(result.stdout.splitlines())


def test_marked_header_is_checked_and_replayable() -> None:
    data = source(
        "* Frequency response measurement\n* SPL trace\n"
        "# Freq(Hz) SPL(dB) Phase(degrees)\n"
        "22,5;83,2;0\n50,5;86,1;-75"
    )
    preview = preview_measurement(data)
    assert preview.header is not None and preview.header.line == 3
    assert preview.settings.decimal_separator == ","
    assert preview.candidate_columns == ColumnMapping(0, 1, 2)
    result = import_measurement(preview.source)
    again = import_measurement(result.source, result.settings)
    assert again.settings == result.settings
    assert_array_equal(again.measurement.frequency_hz, [22.5, 50.5])
    assert_array_equal(again.measurement.phase_deg, [0.0, -75.0])


@pytest.mark.parametrize(
    "text",
    [
        "* Data: Frequency (Hertz), SPL (dB), Phase (degrees)\n20 86",
        "# Hz SPL\n20 86 0",
        "20 86\n# Hz SPL\n40 88",
        "20 86\n\t\t",
    ],
)
def test_malformed_structure_after_declaration(text: str) -> None:
    assert failure(source(text)).code == "structure"


def test_header_setting_cannot_discard_a_numeric_row() -> None:
    options = ImportSettings(
        header=True, measurement_type=ACOUSTIC, columns=ColumnMapping(0, 1)
    )
    for row in ("20;NaN", "20;86", "NaN;Inf", "Hz;dBV"):
        assert failure(source(row + "\n30;87"), options).line == 1
    assert failure(source("Hz SPL\n30 87"), ImportSettings(header=False)).line == 1


def test_wrong_suffix_and_empty_source() -> None:
    assert failure(source("1 2", "unrelated.bin")).code == "format"
    with pytest.raises(TypeError, match="bytes"):
        MeasurementSource("test.frd", bytearray(b"1 2"))  # type: ignore[arg-type]


def test_preview_does_not_force_decimal_for_integers() -> None:
    data = source("1 7\n2 8\n3 7\n4 6\n5 7\n6 8,25", "x.zma")
    preview = preview_measurement(data)
    assert preview.settings.decimal_separator is None
    result = import_measurement(data, preview.settings)
    assert result.settings.decimal_separator == ","
    assert isinstance(result.measurement, ImpedanceMeasurement)
    assert_array_equal(result.measurement.magnitude_ohm, [7, 8, 7, 6, 7, 8.25])


def test_reject_generic_grouping_until_confirmed() -> None:
    data = source("Hz;Ohm\n1.000;5", "x.txt")
    assert "grouping" in failure(data).message
    m = import_measurement(data, ImportSettings(decimal_separator=".")).measurement
    assert_array_equal(m.frequency_hz, [1.0])


def test_preview_reports_bad_phase_without_replacing_it() -> None:
    data = source("20;79;0\n40;72;")
    preview = preview_measurement(data)
    assert preview.diagnostic == failure(data)
    assert preview.rows[-1].fields == ("40", "72", "")
    assert preview.diagnostic is not None and preview.diagnostic.column == 3


@pytest.mark.parametrize(
    "heading",
    [
        "# Frequency (Hz) Amplitude",
        "* Freq (Hz) Power (W)",
        "// Hz,Gain",
        "* Amplitude;Frequency_Hz",
    ],
)
def test_marked_incompatible_header_cannot_be_a_comment(heading: str) -> None:
    data = source(heading + "\n250 0.02")
    issue = failure(data)
    assert issue.code == "format" and issue.line == 1
    assert preview_measurement(data).diagnostic == issue


@pytest.mark.parametrize("row", ["20 85,", "20 85,e2", "1 000 85", "1 234 70"])
def test_suspicious_spacing_or_commas_require_review(row: str) -> None:
    assert failure(source(row)).line == 1


def test_confirm_conventional_integer_spl() -> None:
    data = source("20 100 0")
    result = import_measurement(data, ImportSettings(delimiter="whitespace"))
    assert isinstance(result.measurement, AcousticMeasurement)
    assert_array_equal(result.measurement.spl_db, [100.0])
    assert_array_equal(result.measurement.phase_deg, [0.0])


# Exact inputs from the independent Phase 2.1 review, including the five
# failures outside the preview window. Each case must fail the full import.
_MANUAL = ImportSettings(ACOUSTIC, ColumnMapping(0, 1), header=True)
_LATE = "11 83 0\n12 84 1\n13 85 2\n14 86 3\n15 87 4\n"
_DECIMALS = "Hz;SPL\n11;80.1\n12;81.2\n13;82.3\n14;83.4\n15;84.5\n"
_INTEGERS = "Hz;SPL\n11;80\n12;81\n13;82\n14;83\n15;84\n"


@pytest.mark.parametrize(
    ("raw", "options", "name", "code", "line"),
    [
        (b"13e+ 89\n30 83", None, "probe.frd", "number", 1),
        (b"12 77\n15 -..2", None, "probe.frd", "number", 2),
        (b"12 80\n13 8#3", None, "probe.frd", "number", 2),
        (b"12* 78\n13 82", None, "probe.frd", "number", 1),
        (b"12 8//2\n13 82", None, "probe.frd", "number", 1),
        (b"// Freq(kHz) SPL(dB)\n1 80", None, "probe.frd", "format", 1),
        (b"# Normalized response\n10 1.1", None, "probe.frd", "format", 1),
        (b"* Relative SPL\n17 1.2", None, "probe.frd", "format", 1),
        (
            b"* Frequency (Hz) SPL (dB) Phase (rad)\n17 1.2 0.1",
            None,
            "probe.frd",
            "format",
            1,
        ),
        (b"# Hz;Ohm\n31;7.2", None, "probe.frd", "format", 1),
        (b"Hz;Ohm\n31;7.2", _MANUAL, "probe.frd", "format", 1),
        (b"SPL;Hz\n31;7.2", _MANUAL, "probe.frd", "format", 1),
        (b"Hz;dB\n31;7.2", _MANUAL, "probe.frd", "format", 1),
        (b"25,4;86.3", None, "probe.frd", "number", 1),
        (
            b"25,4,86,3",
            ImportSettings(delimiter=",", decimal_separator=","),
            "probe.frd",
            "configuration",
            None,
        ),
        (b"2,300;78", None, "probe.frd", "number", 1),
        (b"2 345 86", None, "probe.frd", "format", 1),
        (b"14;89;\n17;88;1", None, "probe.frd", "number", 1),
        (b"14;89;0\n17;;-1", None, "probe.frd", "number", 2),
        (
            b"120.000000000000001 88\n120.000000000000002 89",
            None,
            "probe.frd",
            "domain",
            2,
        ),
        (b"32 86\n30 88", None, "probe.frd", "domain", 2),
        (b"37 1e350", None, "probe.frd", "number", 1),
        (b"37 -1e-500", None, "probe.frd", "number", 1),
        (b"37 88 1.2e-345", None, "probe.frd", "number", 1),
        (b"12 81\n# \xff\n25 90", None, "probe.frd", "encoding", 2),
        (b"15 89\n20 90 2", None, "probe.frd", "structure", 2),
        (b"Hz;mV\n40;12", _MANUAL, "probe.frd", "format", 1),
        (b"# F (Hz);Impedance (Ohm)\n40;6.8", None, "probe.frd", "format", 1),
        (b"# FrequencyHz;ImpedanceOhm\n40;6.8", None, "probe.frd", "format", 1),
        (b'# "Hz","Ohm"\n40,6.8', None, "probe.frd", "format", 1),
        (b"# F (Hz);Pressure (Pa)\n40;0.12", None, "probe.frd", "format", 1),
        (b"* F(Hz) SPL(dB)\n120 87.6", None, "conflict.zma", "format", 1),
        (
            b"# F(Hz) Z(Ohm)\n40 6.8",
            replace(_MANUAL, header=False),
            "probe.frd",
            "format",
            1,
        ),
        (b"Hz;mPa\n40;6.8", _MANUAL, "probe.frd", "format", 1),
        ((_LATE + "16 88 5 1").encode(), None, "probe.frd", "structure", 6),
        ((_LATE + "16 99# 0").encode(), None, "probe.frd", "number", 6),
        ((_LATE + "16 100 1").encode(), None, "probe.frd", "format", 6),
        ((_LATE + "# Hz Ohm deg\n16 88 1").encode(), None, "probe.frd", "structure", 6),
        ((_LATE + "15 82 1").encode(), None, "probe.frd", "domain", 6),
    ],
)
def test_adversarial_review(
    raw: bytes, options: ImportSettings | None, name: str, code: str, line: int | None
) -> None:
    data = MeasurementSource(name, raw)
    if line == 6:
        preview = preview_measurement(data)
        assert preview.diagnostic is None
        assert failure(preview.source, preview.settings) == failure(data)
    issue = failure(data, options or ImportSettings())
    assert (issue.code, issue.line) == (code, line)


@pytest.mark.parametrize(
    ("text", "filename", "line", "code"),
    [
        (_LATE + "16 100 1", "late.frd", 6, "format"),
        (_DECIMALS + "1.000;85.6", "late.csv", 7, "domain"),
        (_INTEGERS + "100.000;85", "review.csv", 7, "number"),
        ("1 83 0\n2 84 1\n3 85 2\n4 86 3\n5 87 4\n6 000 85", "review.frd", 6, "format"),
    ],
)
def test_preview_preserves_ambiguity(
    text: str, filename: str, line: int, code: str
) -> None:
    data = source(text, filename)
    preview = preview_measurement(data)
    assert preview.diagnostic is None and preview.source is data
    direct = failure(data)
    assert (direct.line, direct.code) == (line, code)
    assert failure(preview.source, preview.settings) == direct
    assert (
        failure(
            data,
            replace(preview.settings, metadata=MeasurementMetadata(notes="checked")),
        )
        == direct
    )


@pytest.mark.parametrize("marker", ["", "# ", "* ", "// "])
@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("x.frd", "F(Hz) Z(Ohm)\n40 6.8"),
        ("x.zma", "F(Hz) SPL(dB)\n40 85"),
        ("x.frd", "F(Hz) Level(dB rel.)\n40 -6"),
        ("x.frd", "F (Hz);Pressure (Pa)\n40;0.2"),
        ("x.frd", "F(Hz) Level(dB rel.)\n100 -3.2"),
    ],
)
def test_conflicting_header_markers(marker: str, name: str, text: str) -> None:
    data = source("# notes\n\n" + marker + text, name)
    issue = failure(data)
    assert (issue.code, issue.line) == ("format", 3)


@pytest.mark.parametrize("marker", ["", "// "])
@pytest.mark.parametrize(
    ("label", "kind"),
    [
        ("mV", ACOUSTIC),
        ("Pa", ACOUSTIC),
        ("mPa", ACOUSTIC),
        ("μPa", ACOUSTIC),
        ("A", ACOUSTIC),
        ("mA", IMPEDANCE),
        ("Current", IMPEDANCE),
        ("dBV", IMPEDANCE),
        ("Z [dB]", IMPEDANCE),
        ("Voltage", ACOUSTIC),
        ("Pressure", ACOUSTIC),
        ("dB rel.", ACOUSTIC),
        ("Relative SPL", ACOUSTIC),
        ("Normalized", ACOUSTIC),
        ("kΩ", IMPEDANCE),
        ("Z [Ω]", ACOUSTIC),
        ("SPL ( dB )", IMPEDANCE),
        ("dB SPL", IMPEDANCE),
    ],
)
def test_selected_units(marker: str, label: str, kind: MeasurementType) -> None:
    settings = replace(
        _MANUAL, measurement_type=kind, delimiter=";", decimal_separator="."
    )
    data = source(f"{marker}Hz;{label}\n40;12", "x.csv")
    issue = failure(data, settings)
    assert (issue.code, issue.line) == ("format", 1)


@pytest.mark.parametrize(
    "header",
    [
        "kHz;SPL;deg",
        "Hz;SPL;mrad",
        "Hz;SPL;turns",
        "MHz;SPL;°",
        "Hz;SPL;[rad]",
        "Hz;SPL;ms",
    ],
)
def test_explicit_frequency_and_phase(header: str) -> None:
    settings = ImportSettings(
        ACOUSTIC, ColumnMapping(0, 1, 2), delimiter=";", header=True
    )
    for marker in ("", "* "):
        assert failure(source(f"{marker}{header}\n40;86;0"), settings).code == "format"


@pytest.mark.parametrize(
    "first,second",
    [
        ("# F(Hz) Z(Ohm)", "Hz SPL"),
        ("* Hz SPL", "// F(Hz) Z(Ohm)"),
        ("Hz SPL", "# Hz Ohm"),
        ("// F(Hz) Z(Ohm)", "# F(Hz) SPL(dB)"),
    ],
)
def test_extra_declarations(first: str, second: str) -> None:
    issue = failure(source(f"# run 41\n{first}\n{second}\n40 86"))
    assert issue.line in (2, 3) and issue.code in ("format", "structure")


@pytest.mark.parametrize("marker", ["# ", "* ", "// "])
def test_compatible_declaration_and_prose(marker: str) -> None:
    data = source(
        "# Frequency response measurement\n* SPL trace\n// impedance test bench\n"
        "# Frequency Step: 0.25 Hz\n* Start Frequency: 10 Hz\n"
        f"{marker}F (Hz);Z [Ω];Phase (°)\n40;6.8;0",
        "valid.zma",
    )
    preview = preview_measurement(data)
    assert preview.header is not None and preview.header.line == 6
    m = import_measurement(data, preview.settings).measurement
    assert isinstance(m, ImpedanceMeasurement)
    assert_array_equal(m.magnitude_ohm, [6.8])


def test_generic_numbered_labels() -> None:
    data = source("Column 1;Column 2\n40;86", "test.csv")
    m = import_measurement(data, _MANUAL).measurement
    assert isinstance(m, AcousticMeasurement)
    assert_array_equal(m.spl_db, [86])


def test_confirm_only_delimiter_with_captured_source(tmp_path: Path) -> None:
    path = tmp_path / "test.frd"
    original = (_LATE + "16 100 1").encode()
    path.write_bytes(original)
    preview = preview_measurement(path)
    path.write_bytes(b"100 80")
    options = preview.settings
    assert options.explicit == ImportSettings()
    assert options.inferred == {"delimiter", "header", "columns", "measurement_type"}
    direct = failure(preview.source)
    for partial in (
        replace(options.explicit, decimal_separator="."),
        replace(options.explicit, columns=options.columns),
        replace(options.explicit, measurement_type=ACOUSTIC),
        replace(options, decimal_separator="."),
        replace(options, columns=ColumnMapping(0, 1)),
    ):
        assert failure(preview.source, partial) == direct
    confirmed = replace(options.explicit, delimiter=options.delimiter)
    result = import_measurement(preview.source, confirmed)
    assert result.source is preview.source
    assert result.source.content == original and path.read_bytes() == b"100 80"
    assert result.settings.explicit == confirmed
    assert "delimiter" not in result.settings.inferred
    assert isinstance(result.measurement, AcousticMeasurement)
    assert_array_equal(result.measurement.spl_db, [83, 84, 85, 86, 87, 100])


def test_confirm_only_decimal_and_revalidate_domain() -> None:
    data = source(_DECIMALS + "100.000;85.6", "a.csv")
    options = ImportSettings(measurement_type=ACOUSTIC)
    preview = preview_measurement(data, options)
    detected = preview.settings
    assert detected.explicit == options
    assert detected.inferred == {"columns", "header", "decimal_separator", "delimiter"}
    assert preview_measurement(data, detected).settings == detected
    assert import_measurement(data, detected).measurement.frequency_hz[-1] == 100
    assert failure(data, replace(detected, decimal_separator=",")).line == 2
    confirmed = replace(detected.explicit, decimal_separator=".")
    result = import_measurement(preview.source, confirmed)
    assert result.measurement.frequency_hz[-1] == 100
    assert result.settings.explicit == confirmed
    assert (
        failure(source(_DECIMALS + "1.000;85.6", "a.csv"), confirmed).code == "domain"
    )
    assert failure(source("Hz;mV\n40;12", "a.csv"), confirmed).code == "format"


@pytest.mark.parametrize(
    "suffix",
    [
        "# F(Hz) Z(Ohm)\n16 88 0",
        "16 88# 1",
        "// Units: mPa",
        "* Measurement type: Impedance",
    ],
)
def test_verify_late_issues_even_after_confirmation(suffix: str) -> None:
    data = source(_LATE + suffix)
    preview = preview_measurement(data)
    assert preview.diagnostic is None
    direct = failure(data)
    assert direct.line == 6
    assert failure(data, preview.settings) == direct
    assert (
        failure(data, replace(preview.settings.explicit, delimiter="whitespace"))
        == direct
    )


@pytest.mark.parametrize(
    "text,name",
    [
        ("20 85\n30 87", "valid.frd"),
        ("20.00\t6.89\t-90\n37.21\t7.03\t180", "valid.zma"),
        ("// F ( Hz ) SPL [ dB ] Phase ( deg )\n20 86 0", "valid.frd"),
        ('# "Hz","Ohm"\n20,7.2', "valid.csv"),
        ("* Type: Impedance\n# Units: Hz;Ohm\n12;8", "valid.zma"),
    ],
)
def test_valid_reuse(text: str, name: str) -> None:
    data = source(text, name)
    preview = preview_measurement(data)
    assert preview.diagnostic is None
    direct = import_measurement(data)
    reused = import_measurement(preview.source, preview.settings)
    assert reused.source is data
    assert reused.settings == direct.settings
    assert_array_equal(reused.measurement.frequency_hz, direct.measurement.frequency_hz)
    assert_array_equal(reused.measurement.phase_deg, direct.measurement.phase_deg)


@pytest.mark.parametrize(
    "label",
    [
        "Units: mV",
        "Type: Impedance",
        "Measurement type: Impedance",
        "Quantity: Z (Ohm)",
        "Pressure (mPa)",
        "Phase (rad)",
    ],
)
def test_incompatible_standalone_declaration(label: str) -> None:
    data = source(f"# notes\n// {label}\nHz;SPL\n40;88")
    issue = failure(data, replace(_MANUAL, delimiter=";"))
    assert (issue.code, issue.line) == ("format", 2)


@pytest.mark.parametrize(
    "heading",
    [
        "Freq Z [kΩ]",
        "Frequency |Z| (mΩ)",
        "[Hz] [ V ]",
        "F ( Hz ) Z [dB re 1 Ω]",
        "F(Hz),|Z| (mΩ)",
        "F dB FS",
        "Frequency: Hz, SPL: Pa",
        "Freq_kHz Z_mOhm",
        "SPL in Pa",
        "Gain: dB",
        "Units: dB re 1 V",
        "Magnitude in mV",
    ],
)
def test_marked_physical_variants(heading: str) -> None:
    data = source(f"// {heading}\n40;6.8")
    issue = failure(data, replace(_MANUAL, header=False, delimiter=";"))
    assert (issue.code, issue.line) == ("format", 1)


@pytest.mark.parametrize(
    "heading", ["Run F(Hz) Z(Ohm)", "SPL(dB) F(Hz) Run", "Z(Ω) Hz Note"]
)
def test_marked_reordered_columns_with_extra_field(heading: str) -> None:
    data = source(f"# {heading}\n40 90 1")
    assert failure(data).line == 1


def test_descriptive_comments_and_mapped_generic_header() -> None:
    data = source(
        "# SPL response, on axis\n* Impedance trace, reference speaker\n"
        "# Frequency and SPL measured outdoors\n// X;Column 2;Run\n34;81;A",
        "x.csv",
    )
    preview = preview_measurement(data, _MANUAL)
    assert preview.header is not None and preview.header.line == 4
    result = import_measurement(data, preview.settings)
    assert isinstance(result.measurement, AcousticMeasurement)
    assert_array_equal(result.measurement.spl_db, [81])


def test_exclude_unrelated_unit_without_relabeling() -> None:
    data = source("# Run;Hz;Voltage (V);SPL (dB)\nA;40;2.83;89", "valid.csv")
    options = replace(_MANUAL, columns=ColumnMapping(1, 3))
    result = import_measurement(data, options)
    assert isinstance(result.measurement, AcousticMeasurement)
    assert_array_equal(result.measurement.spl_db, [89])
    assert failure(data, replace(options, columns=ColumnMapping(1, 2))).column == 3


@pytest.mark.parametrize(
    "heading",
    [
        "",
        "* Data: Frequency (Hertz), Impedance (ohms), Phase (degrees)",
        "* Data: Impedance (ohms), Phase (degrees)",
        "# DATA: Z [Ω];Phase [°]",
    ],
)
def test_zma_response_metadata(heading: str) -> None:
    data = source(
        f"* INFO: test\r\n{heading}\r\n10 7.1179 25.2241\r\n20 8.25 -1.5", "test.ZMA"
    )
    preview = preview_measurement(data)
    m = import_measurement(data, preview.settings).measurement
    assert isinstance(m, ImpedanceMeasurement)
    assert_array_equal(m.frequency_hz, [10, 20])
    assert_array_equal(m.magnitude_ohm, [7.1179, 8.25])
    assert_array_equal(m.phase_deg, [25.2241, -1.5])


@pytest.mark.parametrize(
    "heading",
    [
        "* Data: SPL (dB), Phase (degrees)",
        "* Data: Impedance (ohms), Phase (radians)",
        "* Data: Phase (degrees), Impedance (ohms)",
        "* Data: Impedance, Phase",
        "* Columns: Impedance (ohms), Phase (degrees)",
        "* Data: Impedance (ohms), Phase (degrees)\n# kHz, Z (ohm), Phase (deg)",
    ],
)
def test_zma_conflicting_or_ambiguous_metadata(heading: str) -> None:
    failure(source(heading + "\n10 7 30", "test.zma"))


@pytest.mark.parametrize(
    "body", ["10 7", "10 7 30 1", "10 -2 4", "10 7 30\n9 8 20", "10 7 NaN"]
)
def test_zma_pair_preserves_validation(body: str) -> None:
    heading = "* Data: Impedance (ohms), Phase (degrees)\n"
    failure(source(heading + body, "test.zma"))


@pytest.mark.parametrize(
    "delimiter, decimal, suffix",
    [
        (" ", ".", "txt"),
        ("\t", ",", "txt"),
        (" ", ",", "txt"),
        (";", ",", "csv"),
        (",", ".", "csv"),
        ("\t", ".", "frd"),
    ],
)
def test_file_wide_decimal_scale(delimiter: str, decimal: str, suffix: str) -> None:
    rows = [
        "Freq[Hz] dBSPL Phase[Deg]",
        "6.00000 +43.987 -153.123",
        "6.5 4.3987e+1 -15.3123",
        "100.000 .043987 +1.53123",
    ]
    text = "\n".join(row.replace(".", decimal).replace(" ", delimiter) for row in rows)
    data = source(text, "fixture." + suffix)
    result = import_measurement(data)
    assert result.settings.decimal_separator == decimal
    m = result.measurement
    assert isinstance(m, AcousticMeasurement)
    assert_array_equal(m.frequency_hz, [6, 6.5, 100])
    assert_array_equal(m.spl_db, [43.987, 43.987, 0.043987])
    assert_array_equal(m.phase_deg, [-153.123, -15.3123, 1.53123])
    other: Literal[".", ","] = "." if decimal == "," else ","
    assert failure(data, ImportSettings(decimal_separator=other)).code == (
        "format" if delimiter == "," else "number"
    )


@pytest.mark.parametrize("mark", [".", ","])
def test_only_three_places_and_late_evidence(mark: str) -> None:
    data = source("Hz;Ohm\n25;7.123\n26;8.456".replace(".", mark), "z.txt")
    m = import_measurement(data).measurement
    assert isinstance(m, ImpedanceMeasurement)
    assert_array_equal(m.magnitude_ohm, [7.123, 8.456])
    prefix = "Hz;SPL\n1;100.000\n2;80\n3;81\n4;82\n5;83".replace(".", mark)
    data = source(prefix + "\n6;8" + mark + "51e1", "later.csv")
    sample = preview_measurement(data)
    assert not sample.diagnostic
    result = import_measurement(data, sample.settings).measurement
    assert isinstance(result, AcousticMeasurement)
    assert_array_equal(result.spl_db, [100, 80, 81, 82, 83, 85.1])
    assert failure(source(prefix, "ambiguous.csv")).line == 2


@pytest.mark.parametrize(
    "bad", ["1,000,000", "1.000.000", "1.000,25", "1,000.25", "1,25"]
)
def test_never_strip_grouping_or_mix_marks(bad: str) -> None:
    data = source(_DECIMALS + f"16;{bad}", "mixed.txt")
    issue = failure(data)
    assert (issue.code, issue.line, issue.column, issue.token) == ("number", 7, 2, bad)
    assert failure(data, ImportSettings(decimal_separator=".")).line == 7


def test_apparent_thousands_need_a_decision() -> None:
    data = source("Hz;Ohm\n1,000;7\n2,000;8", "units.txt")
    assert failure(data).line == 2
    assert_array_equal(
        import_measurement(
            data, ImportSettings(decimal_separator=",")
        ).measurement.frequency_hz,
        [1, 2],
    )
