"""Independent fixtures for acoustic selection, correction and atomic import."""

import math
from dataclasses import FrozenInstanceError, replace
from pathlib import Path

import pytest
from numpy.testing import assert_array_equal

from loudspeakerstudio.io import (
    BatchImportError,
    BatchPreview,
    ColumnMapping,
    ImportSettings,
    MeasurementType,
    angle_from_filename,
    import_batch,
    preview_batch,
    preview_directory,
)
from loudspeakerstudio.models import (
    AcousticMeasurement,
    DriverDefinition,
    MeasurementMetadata,
    MeasurementPlane,
)

H = MeasurementPlane.HORIZONTAL
V = MeasurementPlane.VERTICAL
PAIR = ImportSettings(MeasurementType.ACOUSTIC, ColumnMapping(0, 1))


def write(folder: Path, name: str, raw: bytes = b"21 84\n92 89") -> Path:
    path = folder / name
    path.write_bytes(raw)
    return path


def rejected(batch: BatchPreview) -> BatchImportError:
    with pytest.raises(BatchImportError) as caught:
        import_batch(batch)
    error = caught.value
    assert error.diagnostics == error.preview.diagnostics
    assert len(error.preview.files) == len(batch.files)
    assert error.diagnostics and not hasattr(error, "measurements")
    return error


@pytest.mark.parametrize(
    ("filename", "expected"),
    [
        ("HT 00.txt", 0),
        ("MT 15.txt", 15),
        ("Project 27 TMT 030.frd", 30),
        ("TT 45.txt", 45),
        ("HT 90.txt", 90),
        ("woofer -15.txt", -15),
        ("Test_HT +15.txt", 15),
        ("HT 120.txt", 120),
        ("HT 181.txt", None),
        ("HT 2026.txt", None),
        ("HT 50 Hz.txt", None),
        ("HT 15cm.txt", None),
        ("HT v2 15.txt", None),
        ("Model 015.txt", None),
        ("SN 120.txt", None),
        ("HT 15 30.txt", None),
        ("HT_0.frd", 0),
        ("HT_00.frd", 0),
        ("HT_005.frd", 5),
        ("HT_15.frd", 15),
        ("HT_-30.frd", -30),
        ("HT_+45.frd", 45),
        ("Tweeter_01_Horizontal_120.frd", 120),
        ("HT_final.frd", None),
        ("HT15.frd", None),
        ("HT_15_extra.frd", None),
        ("driver.v2_00001234.CsV", 1234),
        ("30__-0005.TXT", -5),
        ("HT_15.25.frd", None),
        ("HT_-3,5.frd", None),
        ("HT_1e2.frd", None),
        ("HT_--33.frd", None),
        ("HT_+.frd", None),
        ("HT_.frd", None),
        ("HT_ 20.frd", None),
        ("HT_20 .frd", None),
        ("HT_10.frd.csv", None),
        ("HT_12deg.frd", None),
        ("HT_１２.frd", None),
        ("HT_9007199254740993.frd", None),
        ("HT_9007199254740994.frd", 9007199254740994),
        ("HT_" + "0" * 5000 + "17.frd", 17),
        ("HT_" + "9" * 5000 + ".frd", None),
    ],
)
def test_suffix(filename: str, expected: float | None) -> None:
    assert angle_from_filename(filename) == expected


def test_signed_zero_collisions_and_provenance(tmp_path: Path) -> None:
    paths = [write(tmp_path, "HT_" + token + ".frd") for token in ("0", "00", "-0")]
    original = preview_batch(paths, plane=H)
    assert [d.code for d in rejected(original).diagnostics] == ["duplicate_angle"] * 3
    negative_zero = original.files[2].angle_deg
    assert negative_zero is not None and math.copysign(1, negative_zero) == -1
    corrected = original.with_angle(0, 5).with_angle(1, -12.5)
    assert corrected.files[0].inferred_angle_deg == 0
    assert corrected.files[0].explicit_angle_deg == 5
    assert original.files[0].explicit_angle_deg is None
    assert corrected.with_angle(0, None).diagnostics[0].code == "duplicate_angle"
    result = import_batch(corrected)
    assert result.has_zero and result.angles_deg == (-12.5, 0, 5)
    assert math.copysign(1, result.angles_deg[1]) == -1
    assert [entry.index for entry in result.entries] == [1, 2, 0]
    assert result.entries[1].settings.explicit.angle_deg is None
    assert "angle_deg" in result.entries[1].settings.inferred
    assert result.entries[0].settings.explicit.angle_deg == -12.5
    assert "angle_deg" not in result.entries[0].settings.inferred
    assert (
        corrected.with_settings(2, result.entries[1].settings)
        .files[2]
        .explicit_angle_deg
        is None
    )


@pytest.mark.parametrize(
    "value", [float("nan"), float("inf"), float("-inf"), True, 2**53 + 1, 10**400]
)
def test_bad_manual_angle_never_falls_back(tmp_path: Path, value: float) -> None:
    batch = preview_batch([write(tmp_path, "ok_57.frd")], plane=H).with_angle(0, value)
    assert batch.files[0].angle_deg is None
    assert rejected(batch).diagnostics[0].code == "configuration"


def test_endpoints_and_unbounded_degrees(tmp_path: Path) -> None:
    angles = (360, -180, 180, -361, 0, 721)
    paths = [write(tmp_path, f"x_{a}.frd") for a in angles]
    result = import_batch(preview_batch(paths, plane=V))
    assert result.angles_deg == (-361, -180, 0, 180, 360, 721)
    assert all(m.plane is V for m in result.measurements)


def test_driver_integration_preserves_each_source_and_grid(tmp_path: Path) -> None:
    one = write(
        tmp_path,
        "Horizontal_100.fRd",
        b"* note\r\n16.25 -1.5 179\r\n81.7 87 -179\r\n122 90 721",
    )
    two = write(tmp_path, "Vertical_9.CSV", b"Hz,SPL\n43,88\n360,82")
    three = write(tmp_path, "Sub_01_-22.TxT", b"Hz;SPL;deg\n80;77;0")
    meta = MeasurementMetadata("lab.txt", 2, reference="B", notes="kept")
    batch = preview_batch([one, two, three], plane=V)
    batch = batch.with_settings(
        0, ImportSettings(metadata=MeasurementMetadata(distance_m=1, reference="A"))
    )
    batch = batch.with_settings(2, ImportSettings(metadata=meta))
    result = import_batch(batch)
    assert not result.has_zero and result.angles_deg == (-22, 9, 100)
    assert result.distances_m == {1, 2, None} and result.references == {"A", "B", None}
    assert [e.source.filename for e in result.entries] == [
        three.name,
        two.name,
        one.name,
    ]
    for e in result.entries:
        assert e.source is batch.files[e.index].source
        assert e.source.content == batch.files[e.index].path.read_bytes()
        assert e.measurement.plane is V
        assert not e.measurement.frequency_hz.flags.writeable
    driver = DriverDefinition(acoustic_measurements=result.measurements)
    a, b, c = driver.acoustic_measurements
    assert a.metadata is meta
    assert_array_equal(a.phase_deg, [0.0])
    assert b.phase_deg is None and b.metadata == MeasurementMetadata(two.name)
    assert_array_equal(b.frequency_hz, [43.0, 360.0])
    assert_array_equal(c.frequency_hz, [16.25, 81.7, 122.0])
    assert_array_equal(c.phase_deg, [179.0, -179.0, 721.0])
    assert_array_equal(c.spl_db, [-1.5, 87.0, 90.0])
    assert c is result.entries[2].measurement
    with pytest.raises(FrozenInstanceError):
        setattr(batch.files[0], "angle_deg", 7)
    with pytest.raises(FrozenInstanceError):
        setattr(result, "entries", ())


def test_existing_positions_are_checked_without_merging(tmp_path: Path) -> None:
    path = write(tmp_path, "Tweeter_-0.frd")
    existing = AcousticMeasurement([25], [88], plane=H, angle_deg=0)
    unknown = AcousticMeasurement([32], [80], angle_deg=0)
    partial = AcousticMeasurement([32], [80], plane=V)
    supplied = [existing, unknown, partial]
    conflict = preview_batch([path], plane=H, existing=supplied)
    other = preview_batch([path], plane=V, existing=supplied)
    supplied.clear()
    assert rejected(conflict).diagnostics[0].code == "existing_angle"
    assert conflict.existing == (existing, unknown, partial)
    assert import_batch(conflict.with_angle(0, 15)).angles_deg == (15,)
    accepted = import_batch(other)
    assert accepted.angles_deg == (0,)
    assert accepted.measurements[0].plane is V
    assert DriverDefinition(acoustic_measurements=(existing, *accepted.measurements))
    assert existing.angle_deg == 0
    assert_array_equal(existing.spl_db, [88.0])


def test_explicit_plane_and_conflicts(tmp_path: Path) -> None:
    path = write(tmp_path, "Vertical_90.frd")
    with pytest.raises(TypeError):
        preview_batch([path], plane=None)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        preview_directory(tmp_path, plane="horizontal")  # type: ignore[arg-type]
    batch = preview_directory(tmp_path, plane=H, settings=ImportSettings(plane=V))
    assert rejected(batch).diagnostics[0].code == "plane_conflict"
    corrected = batch.with_settings(0, ImportSettings(plane=H))
    assert import_batch(corrected).measurements[0].plane is H
    assert (
        rejected(corrected.with_settings(0, ImportSettings(plane=V)))
        .diagnostics[0]
        .code
        == "plane_conflict"
    )


def test_directory_order_and_exclusions(tmp_path: Path) -> None:
    nested = tmp_path / "nested_8.frd"
    nested.mkdir()
    write(nested, "ignored_6.frd")
    skip = write(tmp_path, "Bass_1.ZmA")
    note = write(tmp_path, "photo_89.png", b"\xff")
    last = write(tmp_path, "zc_005.frd")
    first = write(tmp_path, "a_15.TxT", b"Hz SPL\n20 86")
    middle = write(tmp_path, "B_10.cSv", b"Hz,SPL\n20,82")
    batch = preview_directory(tmp_path, plane=H)
    assert tuple(f.path for f in batch.files) == (first, middle, last)
    assert batch.skipped == (skip, nested, note)
    assert import_batch(batch).angles_deg == (5, 10, 15)
    explicit = preview_batch([skip, note, nested], plane=H)
    assert not explicit.skipped
    assert [d.code for d in rejected(explicit).diagnostics] == [
        "unsupported_type",
        "unsupported_type",
        "access",
    ]


def test_empty_and_inaccessible_selection(tmp_path: Path) -> None:
    assert rejected(preview_batch([], plane=H)).diagnostics[0].code == "empty"
    write(tmp_path, "other.zma")
    assert rejected(preview_directory(tmp_path, plane=H)).diagnostics[0].code == "empty"
    assert (
        rejected(preview_directory(tmp_path / "absent", plane=V)).diagnostics[0].code
        == "access"
    )
    path = tmp_path / "missing_17.frd"
    batch = preview_batch([path], plane=H)
    assert batch.files[0].source is None
    write(tmp_path, path.name)
    assert rejected(batch).diagnostics[0].code == "access"
    assert import_batch(preview_batch([path], plane=H)).angles_deg == (17,)


def test_read_failure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = write(tmp_path, "test_1.frd")

    def denied(self: Path) -> bytes:
        raise PermissionError("test denial")

    monkeypatch.setattr(Path, "read_bytes", denied)
    batch = preview_directory(tmp_path, plane=H)
    assert batch.files[0].path == path
    assert "test denial" in str(rejected(batch))


def test_duplicate_source_independent_of_angle(tmp_path: Path) -> None:
    path = write(tmp_path, "run_10.frd")
    batch = preview_batch([path, path], plane=H).with_angle(1, 15)
    assert [d.code for d in rejected(batch).diagnostics] == ["duplicate_source"] * 2
    assert import_batch(batch.excluding(0)).entries[0].index == 1
    assert rejected(batch.excluding(0, 1)).diagnostics[0].code == "empty"
    with pytest.raises(IndexError):
        batch.excluding(0).with_angle(0, 32)
    with pytest.raises(IndexError):
        batch.excluding(-1)


def test_distinct_files_with_same_basename(tmp_path: Path) -> None:
    other = tmp_path / "other"
    other.mkdir()
    paths = [write(d, "same_10.frd") for d in (tmp_path, other)]
    batch = preview_batch(paths, plane=H)
    assert {d.code for d in batch.diagnostics} == {"duplicate_angle"}
    assert import_batch(batch.with_angle(0, 20)).angles_deg == (10, 20)


def test_shared_and_replaced_settings_and_snapshot(tmp_path: Path) -> None:
    one = write(tmp_path, "run_10.txt", b"43;82,1")
    two = write(tmp_path, "run_2.5.csv", b"81,3;38")
    settings = replace(PAIR, delimiter=";", decimal_separator=",")
    original = preview_batch([one, two], plane=H, settings=settings)
    assert rejected(original).diagnostics[0].code == "unresolved_angle"
    one.write_bytes(b"43;2,1")
    two.write_bytes(b"malformed")
    edited = original.with_angle(1, -2.5)
    edited = edited.with_settings(
        1, replace(edited.files[1].settings, columns=ColumnMapping(1, 0))
    )
    assert edited.files[0].settings == settings
    assert edited.files[1].inferred_angle_deg is None
    assert edited.files[1].source is original.files[1].source
    result = import_batch(edited)
    assert result.angles_deg == (-2.5, 10.0)
    a, b = result.entries
    assert a.source.content == b"81,3;38" and a.source.filename == two.name
    assert a.source is original.files[1].source and b.source is original.files[0].source
    assert_array_equal(a.measurement.frequency_hz, [38])
    assert_array_equal(a.measurement.spl_db, [81.3])
    assert_array_equal(b.measurement.spl_db, [82.1])
    assert one.read_bytes() == b"43;2,1" and two.read_bytes() == b"malformed"


def test_retain_all_invalid_and_late_diagnostics(tmp_path: Path) -> None:
    good = write(tmp_path, "good_0.frd")
    bad = write(tmp_path, "late_5.frd", b"1 80\n2 81\n3 82\n4 83\n5 84\n# note\n6 8*")
    invalid = write(tmp_path, "invalid_10.frd", b"20 82\n20 80")
    wrong = write(tmp_path, "electric_15.csv", b"Hz;Ohm\n12;7")
    malformed = write(tmp_path, "bad_20.frd", b"\xff")
    missing = tmp_path / "missing_25.frd"
    batch = preview_batch([good, bad, invalid, wrong, malformed, missing], plane=V)
    assert not batch.files[1].diagnostics and not batch.files[2].diagnostics
    error = rejected(batch)
    assert [(d.filename, d.code) for d in error.diagnostics] == [
        (bad.name, "number"),
        (invalid.name, "domain"),
        (wrong.name, "unsupported_type"),
        (malformed.name, "encoding"),
        (missing.name, "access"),
    ]
    issue = error.diagnostics[0]
    assert (issue.line, issue.column, issue.token) == (7, 2, "8*")
    assert len(error.preview.files) == 6
    assert rejected(batch.excluding(3, 4, 5)).diagnostics == error.diagnostics[:2]
    single = import_batch(error.preview.excluding(1, 2, 3, 4, 5))
    assert (
        len(single.entries) == 1 and single.entries[0].source is batch.files[0].source
    )


def test_directory_candidate_failure_is_blocking(tmp_path: Path) -> None:
    write(tmp_path, "A_10.frd")
    note = write(tmp_path, "Notes.txt", b"notes only")
    batch = preview_directory(tmp_path, plane=V)
    assert not batch.skipped and batch.files[1].path == note
    assert {d.code for d in rejected(batch).diagnostics} == {
        "format",
        "unresolved_angle",
    }
    assert import_batch(batch.excluding(1)).angles_deg == (10,)


@pytest.mark.parametrize(
    "heading",
    [
        "# F(Hz) Z(Ohm)",
        '* "Hz","Ohm"',
        "// F (Hz);Pressure (Pa)",
        "Hz;mV",
        "Hz;mPa",
        "Hz;dB rel.",
        "# FrequencyHz;ImpedanceOhm",
        "F(Hz);Normalized SPL",
        "Hz;Impedance (dB)",
    ],
)
def test_no_explicit_unit_bypass(tmp_path: Path, heading: str) -> None:
    path = write(tmp_path, "test_05.frd", f"{heading}\n40;6.8".encode())
    settings = replace(PAIR, header=True, delimiter=";", decimal_separator=".")
    original = preview_batch([path], plane=H, settings=settings)
    for batch in (original, preview_batch([path], plane=H).with_settings(0, settings)):
        issue = rejected(batch.with_angle(0, 13)).diagnostics[0]
        assert issue.code == "format" and issue.line == 1


def test_invalid_settings_and_electrical_configuration(tmp_path: Path) -> None:
    path = write(tmp_path, "ok_3.frd")
    batch = preview_batch([path], plane=V)
    for options in (
        ImportSettings(columns=ColumnMapping(0, 0)),
        ImportSettings(delimiter=",", decimal_separator=","),
    ):
        assert (
            rejected(batch.with_settings(0, options)).diagnostics[0].code
            == "configuration"
        )
    electrical = ImportSettings(MeasurementType.IMPEDANCE)
    assert (
        rejected(batch.with_settings(0, electrical)).diagnostics[0].code
        == "unsupported_type"
    )


@pytest.mark.parametrize(
    ("name", "content", "code", "line"),
    [
        (
            "late_1.frd",
            b"1 83 0\n2 84 1\n3 85 2\n4 86 3\n5 87 4\n6 000 85",
            "format",
            6,
        ),
        (
            "late_1.csv",
            b"Hz;SPL\n11;80\n12;81\n13;82\n14;83\n15;84\n100.000;85",
            "number",
            7,
        ),
        (
            "late_1.frd",
            b"1 83\n2 84\n3 85\n4 86\n5 87\n# F(Hz) Z(Ohm)\n6 88",
            "structure",
            6,
        ),
    ],
)
def test_inferred_settings_do_not_authorize_late_ambiguity(
    tmp_path: Path, name: str, content: bytes, code: str, line: int
) -> None:
    path = write(tmp_path, name, content)
    batch = preview_batch(
        [path],
        plane=V,
        settings=ImportSettings(measurement_type=MeasurementType.ACOUSTIC),
    )
    preview = batch.files[0].preview
    assert preview is not None and not batch.diagnostics
    assert "delimiter" in preview.settings.inferred
    expected = rejected(batch).diagnostics
    assert (expected[0].code, expected[0].line) == (code, line)
    for retry in (
        batch.with_settings(0, preview.settings),
        preview_batch([path], plane=V, settings=preview.settings),
        batch.with_angle(0, 15),
        batch.with_settings(
            0, replace(preview.settings, metadata=MeasurementMetadata(notes="test"))
        ),
    ):
        assert rejected(retry).diagnostics == expected
    if code == "format":
        unrelated = replace(preview.settings.explicit, decimal_separator=".")
        confirmed = replace(preview.settings.explicit, delimiter="whitespace")
    elif code == "number":
        unrelated = replace(preview.settings.explicit, delimiter=";")
        confirmed = replace(preview.settings.explicit, decimal_separator=".")
    else:
        return
    assert rejected(batch.with_settings(0, unrelated)).diagnostics == expected
    corrected = batch.with_settings(0, confirmed)
    result = import_batch(corrected)
    assert len(result.measurements[0].frequency_hz) == 6
    assert result.entries[0].settings.explicit == replace(confirmed, plane=V)


@pytest.mark.parametrize("invalid", ["angle", "mapping", "header"])
def test_invalid_settings_cannot_equal_inferred_zero(
    tmp_path: Path, invalid: str
) -> None:
    original = preview_batch([write(tmp_path, "zero_0.frd")], plane=H)
    inferred = import_batch(original).entries[0].settings
    if invalid == "angle":
        changed = replace(inferred, angle_deg=False)
    elif invalid == "mapping":
        changed = replace(inferred, columns=ColumnMapping(False, 1))
    else:
        changed = replace(inferred, header=0)  # type: ignore[arg-type]
    invalid_batch = original.with_settings(0, changed)
    assert rejected(invalid_batch).diagnostics[0].code == "configuration"


def test_invalid_settings_and_unresolved_filename(tmp_path: Path) -> None:
    path = write(tmp_path, "unresolved.frd")
    batch = preview_batch([path], plane=V, settings=None)  # type: ignore[arg-type]
    assert "configuration" in {d.code for d in rejected(batch).diagnostics}


def test_configuration_failure_keeps_angle_and_plane_diagnostics(
    tmp_path: Path,
) -> None:
    options = ImportSettings(plane=V, angle_deg=7.5, columns=ColumnMapping(0, 0))
    path = write(tmp_path, "sample_15.frd")
    batch = preview_batch([path], plane=H, settings=options)
    item = batch.files[0]
    assert item.inferred_angle_deg == 15 and item.angle_deg == 7.5
    assert {d.code for d in rejected(batch).diagnostics} == {
        "plane_conflict",
        "configuration",
    }
    corrected = batch.with_settings(
        0, replace(options, plane=H, columns=ColumnMapping(0, 1))
    )
    assert import_batch(corrected).angles_deg == (7.5,)
