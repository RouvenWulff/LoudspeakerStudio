"""Integration of captured measurement sources with immutable project state."""

from dataclasses import FrozenInstanceError, replace
from pathlib import Path
from typing import Any

import pytest

from loudspeakerstudio.application.measurement_import import ImportPlan
from loudspeakerstudio.application.measurement_target import Group, MeasurementTarget
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import (
    AcousticMeasurement,
    Circuit,
    DriverDefinition,
    DriverElement,
    DriverSimulationSettings,
    ImpedanceMeasurement,
    MeasurementMetadata,
    MeasurementOrigin,
    MeasurementPlane,
    Polarity,
    Project,
    ProjectDriver,
    ThieleSmallParameters,
)

H = Group.HORIZONTAL
V = Group.VERTICAL
Z = Group.IMPEDANCE
SAMPLE = b"11 81 0\n12 82 1\n13 83 2\n14 84 3\n15 85 4\n"


def _file(root: Path, name: str, data: bytes = SAMPLE) -> Path:
    path = root / name
    path.write_bytes(data)
    return path


def _session(definition: DriverDefinition | None = None) -> ProjectSession:
    driver = ProjectDriver(name="Monitor", definition=definition or DriverDefinition())
    return ProjectSession(Project(drivers=[driver]))


def _target(session: ProjectSession) -> MeasurementTarget:
    return session.measurement_target(session.project.drivers[0].driver_id)


def _origin(m: AcousticMeasurement | ImpedanceMeasurement) -> MeasurementOrigin:
    assert m.metadata and m.metadata.origin
    assert m.metadata.original_filename == m.metadata.origin.filename
    return m.metadata.origin


def test_source_is_immutable_and_optional() -> None:
    assert MeasurementMetadata().origin is None
    original = MeasurementOrigin("a.txt", b"secret.data")
    assert "secret.data" not in repr(original)
    unsafe: Any = bytearray(b"changed")
    with pytest.raises(TypeError):
        MeasurementOrigin("a", unsafe)
    with pytest.raises(TypeError):
        MeasurementOrigin("a", b"", unsafe)
    with pytest.raises(TypeError):
        MeasurementMetadata(origin=unsafe)
    with pytest.raises(ValueError):
        MeasurementOrigin("", b"")
    with pytest.raises(FrozenInstanceError):
        setattr(original, "filename", "b.txt")


@pytest.mark.parametrize("group", [H, V])
@pytest.mark.parametrize("folder", [True, False])
def test_capture_and_restore_selection(
    tmp_path: Path, group: Group, folder: bool
) -> None:
    session = _session()
    contents = {
        "Vertical_3.frd": b"10 90\r\n20 89",
        "Horizontal_-9.FRD": b"9 88 421\n10 77 -721",
        "Z_unknown.frd": SAMPLE,
    }
    paths = [_file(tmp_path, name, data) for name, data in contents.items()]
    other = _file(tmp_path, "ignored.zma")
    plan = ImportPlan(
        _target(session), group, [tmp_path] if folder else paths, folder=folder
    )
    assert plan.skipped == ((other,) if folder else ())
    assert not plan.ready and not session.modified
    for p in paths:
        p.write_bytes(b"corrupted")
        p.unlink()
    indices = {r.filename: r.index for r in plan.rows}
    bad = indices["Z_unknown.frd"]
    assert plan.rows[bad].issues[0].code == "unresolved_angle"
    plan.include(bad, False)
    assert plan.ready
    plan.include(indices["Vertical_3.frd"], False)
    plan.include(bad, True)
    plan.set_angle(bad, "-9.0")
    assert not plan.ready
    plan.set_angle(bad, "-1,25")
    plan.include(indices["Vertical_3.frd"], True)
    plan.configure(None, reference="measured", distance="2,50")
    plan.configure(bad, notes="test", distance="", reference="")
    session.import_measurements(plan)
    assert session.modified
    m = _target(session).driver.definition.acoustic_measurements
    assert [r.angle_deg for r in m] == [-9, -1.25, 3]
    assert all(r.plane is group.plane for r in m)
    assert {_origin(r).filename: _origin(r).content for r in m} == contents
    assert m[0].phase_deg is not None and m[0].phase_deg.tolist() == [421, -721]
    assert m[2].phase_deg is None
    assert m[0].metadata and m[0].metadata.distance_m == 2.5
    assert m[0].metadata.reference == "measured"
    assert m[1].metadata and m[1].metadata.notes == "test"
    assert m[1].metadata.distance_m is None and m[1].metadata.reference is None
    assert dict(_origin(m[0]).interpretation)["angle"] == "auto"
    assert dict(_origin(m[1]).interpretation)["angle"] == "-1.25"


@pytest.mark.parametrize(
    "text", ["nan", "1e9999", "-1e-9999", "9007199254740993", "7°"]
)
def test_invalid_angle_blocks_inferred_fallback(tmp_path: Path, text: str) -> None:
    session = _session()
    p = ImportPlan(_target(session), H, [_file(tmp_path, "a_10.frd")])
    p.set_angle(0, text)
    assert not p.ready
    with pytest.raises(ValueError):
        session.import_measurements(p)
    assert not session.modified
    p.set_angle(0, "")
    assert p.rows[0].angle == 10 and p.ready


def test_shared_and_local_provenance(tmp_path: Path) -> None:
    s = _session()
    first = _file(tmp_path, "a_1.frd", SAMPLE + b"16 100 1")
    second = _file(tmp_path, "b_2.csv", b"Hz;SPL\n1;81\n2;1.000")
    p = ImportPlan(_target(s), H, [first, second])
    p.configure(None, delimiter="whitespace")
    p.configure(1, delimiter="")
    assert p.rows[1].preview and "delimiter" in p.rows[1].preview.settings.inferred
    assert not p.ready
    p.configure(1, decimal_separator=".")
    assert p.ready
    p.configure(1, delimiter=None)
    assert not p.ready
    p.configure(1, delimiter=";")
    p.configure(None, delimiter="")
    assert p.ready and p.rows[0].preview
    assert "delimiter" in p.rows[0].preview.settings.inferred
    with pytest.raises(ValueError, match="Full validation"):
        s.import_measurements(p)
    assert not s.modified and not p.ready
    assert p.rows[0].issues[0].line == 6
    p.set_angle(0, "4.5")
    p.configure(None, reference="on axis")
    assert not p.ready
    p.configure(0, delimiter="whitespace")
    assert p.rows[0].preview and "columns" in p.rows[0].preview.settings.inferred
    s.import_measurements(p)
    a, b = _target(s).driver.definition.acoustic_measurements
    assert a.spl_db.tolist() == [81, 1]
    assert b.spl_db[-1] == 100
    assert dict(_origin(b).interpretation)["columns"] == "auto"


@pytest.mark.parametrize(
    "group,header",
    [
        (H, b"kHz;SPL"),
        (V, b"Hz;Impedance (ohm)"),
        (Z, b"Hz;SPL"),
        (H, b"Hz;Voltage (V)"),
    ],
)
def test_explicit_choices_cannot_relabel_units(
    tmp_path: Path, group: Group, header: bytes
) -> None:
    s = _session()
    p = ImportPlan(_target(s), group, [_file(tmp_path, "x_0.csv", header + b"\n10;8")])
    p.configure(
        None,
        header="yes",
        mapping="manual",
        frequency="1",
        magnitude="2",
        phase="-",
        delimiter=";",
    )
    assert not p.ready and p.rows[0].issues[0].line == 1
    with pytest.raises(ValueError):
        s.import_measurements(p)
    assert not s.modified


@pytest.mark.parametrize(
    "line", [b"16 nan 0", b"10 87 0", b"16 9e-999 0", b"16 81", b"16 82 1e999"]
)
def test_failed_full_validation_cannot_replace(tmp_path: Path, line: bytes) -> None:
    old = AcousticMeasurement([33], [82], plane=H.plane, angle_deg=0)
    vertical = AcousticMeasurement([33], [91], plane=V.plane, angle_deg=0)
    s = _session(DriverDefinition(acoustic_measurements=(old, vertical)))
    original = s.project
    replacement = _file(tmp_path, "new_0.frd")
    broken = _file(tmp_path, "bad_20.frd", SAMPLE + line)
    plan = ImportPlan(_target(s), H, [broken, replacement])
    assert not plan.ready and plan.rows[1].conflict is old
    plan.replace_existing(1, True)
    assert plan.ready
    with pytest.raises(ValueError, match="Full validation"):
        s.import_measurements(plan)
    assert s.project is original and not s.modified
    assert plan.rows[0].issues[0].line == 6
    plan.include(0, False)
    plan.include(1, False)
    assert not plan.ready
    plan.include(1, True)
    assert not plan.rows[1].replacing and not plan.ready
    plan.replace_existing(1, True)
    plan.set_angle(1, "20")
    assert not plan.rows[1].replacing and plan.ready
    plan.set_angle(1, "")
    assert not plan.ready
    plan.replace_existing(1, True)
    s.import_measurements(plan)
    updated, kept = _target(s).driver.definition.acoustic_measurements
    assert _origin(updated).content == SAMPLE and kept is vertical
    assert replacement.read_bytes() == SAMPLE


def test_electrical_requires_consent_and_full_domain_validation(tmp_path: Path) -> None:
    s = _session(
        DriverDefinition(impedance_measurement=ImpedanceMeasurement([40], [5]))
    )
    before = s.project
    path = _file(tmp_path, "z.zma", SAMPLE + b"16 0 0")
    p = ImportPlan(_target(s), Z, [path])
    assert not p.ready
    p.replace_existing(0, True)
    assert p.ready
    path.write_bytes(b"10 7.5 -81")
    with pytest.raises(ValueError, match="Full validation"):
        s.import_measurements(p)
    issue = p.rows[0].issues[0]
    assert (issue.code, issue.line, issue.column) == ("domain", 6, 2)
    assert s.project is before and not s.modified
    p = ImportPlan(_target(s), Z, [path])
    p.replace_existing(0, True)
    path.unlink()
    s.import_measurements(p)
    z = _target(s).driver.definition.impedance_measurement
    assert z and z.magnitude_ohm.tolist() == [7.5]
    assert _origin(z).content == b"10 7.5 -81"


@pytest.mark.parametrize("group", [H, Z])
def test_identical_replacement_is_a_no_op(tmp_path: Path, group: Group) -> None:
    s = _session()
    path = _file(tmp_path, "a_0.frd" if group is H else "a.zma")
    s.import_measurements(ImportPlan(_target(s), group, [path]))
    before = s.project
    s._modified = False
    s.remove_measurements(_target(s), frozenset())
    p = ImportPlan(_target(s), group, [path])
    p.replace_existing(0, True)
    s.import_measurements(p)
    assert s.project is before and not s.modified
    p.configure(None, notes="new notes")
    s.import_measurements(p)
    assert s.modified


def test_unknown_occurrences_and_invalid_slots() -> None:
    m = AcousticMeasurement([30], [82])
    middle = AcousticMeasurement([60], [88], plane=V.plane)
    s = _session(DriverDefinition(acoustic_measurements=[m, middle, m]))
    t = _target(s)
    assert list(t.records(Group.UNKNOWN)) == [0, 2]
    for slot in (False, -1, 3):
        with pytest.raises(ValueError):
            s.remove_measurements(t, frozenset([slot]))
    assert not s.modified
    s.remove_measurements(t, frozenset([0]))
    assert _target(s).driver.definition.acoustic_measurements == (middle, m)
    with pytest.raises(ValueError):
        s.remove_measurements(t, frozenset([0]))


def test_duplicate_isolation_references_and_lifecycle(tmp_path: Path) -> None:
    s = _session()
    driver = replace(
        _target(s).driver,
        settings=DriverSimulationSettings(level_adjustment_db=-3, time_offset_s=-0.2),
        definition=DriverDefinition(
            manufacturer="Test",
            notes="retain",
            thiele_small=ThieleSmallParameters(fs_hz=31),
        ),
    )
    key = driver.driver_id
    project = Project(drivers=[driver]).create_version()
    first, second = project.crossover_versions.versions
    project = project.set_circuit(
        first.version_id,
        Circuit(components=[DriverElement(reference="D1", driver_id=key)]),
    )
    s = ProjectSession(project.set_polarity(second.version_id, key, Polarity.INVERTED))
    before = s.project
    for group, name in [(H, "h_0.frd"), (V, "v_0.frd"), (Z, "z.zma")]:
        s.import_measurements(ImportPlan(_target(s), group, [_file(tmp_path, name)]))
    t = _target(s)
    copy = s.duplicate_driver(key)
    assert s.measurement_target(copy).records() == t.records()
    s.remove_measurements(t, frozenset(t.records()))
    assert not _target(s).records() and _target(s).driver == driver
    assert s.project.crossover_versions == before.crossover_versions
    assert all(
        _origin(m).content == SAMPLE
        for m in s.measurement_target(copy).records().values()
    )
    s.remove_driver(copy)
    assert s.project == before
    s.new_project()
    assert not s.project.drivers and not s.modified


@pytest.mark.parametrize("change", ["edit", "remove", "project", "during_validation"])
def test_expired_review(
    tmp_path: Path, change: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    s = _session(DriverDefinition(impedance_measurement=ImpedanceMeasurement([2], [8])))
    t = _target(s)
    p = ImportPlan(t, H, [_file(tmp_path, "x_1.frd")])
    if change == "edit":
        s.rename_driver(t.driver.driver_id, "edited")
    elif change == "remove":
        s.remove_driver(t.driver.driver_id)
    elif change == "project":
        s._project = Project(drivers=[t.driver])
    else:
        validate = p.validate

        def delayed() -> DriverDefinition:
            s.new_project()
            return validate()

        monkeypatch.setattr(p, "validate", delayed)
    before = s.project
    with pytest.raises(ValueError, match="changed"):
        s.import_measurements(p)
    with pytest.raises(ValueError, match="changed"):
        s.remove_measurements(t, frozenset([-1]))
    if change == "during_validation":
        assert not s.project.drivers and not s.modified
    else:
        assert s.project is before


def test_invalid_sources_and_alias_conflict(tmp_path: Path) -> None:
    t = _target(_session())
    file = _file(tmp_path, "x_0.frd")
    alias = tmp_path / "y_1.frd"
    alias.hardlink_to(file)
    p = ImportPlan(
        t, H, [file, alias, tmp_path / "missing.frd", tmp_path / "other.zma"]
    )
    assert [r.issues[0].code for r in p.rows] == [
        "duplicate_source",
        "duplicate_source",
        "access",
        "unsupported_type",
    ]
    for i in [3, 2, 1]:
        p.include(i, False)
    assert p.ready
    for group, paths, folder in [
        (Z, [tmp_path], True),
        (Z, [file], False),
        (Z, [tmp_path / "missing.zma"], False),
        (H, [file], True),
        (Group.UNKNOWN, [file], False),
        (H, [], False),
    ]:
        with pytest.raises(ValueError):
            ImportPlan(t, group, paths, folder=folder)


def test_incomplete_mapping_preserves_other_choices(tmp_path: Path) -> None:
    s = _session()
    p = ImportPlan(
        _target(s),
        V,
        [_file(tmp_path, "export_3.csv", b"Hz;SPL;Phase (\xb0)\n21;82;22")],
    )
    p.configure(None, encoding="cp1252", mapping="manual", distance="-1")
    row = p.rows[0]
    assert not p.ready and row.preview and row.preview.settings.encoding == "cp1252"
    assert row.preview.header and row.preview.header.fields[-1] == "Phase (°)"
    assert len(row.issues) == 2 and all(d.code == "configuration" for d in row.issues)
    p.configure(None, frequency="1", magnitude="2", phase="-", distance=None)
    s.import_measurements(p)
    record = _target(s).driver.definition.acoustic_measurements[0]
    assert record.phase_deg is None and _origin(record).content.endswith(b"82;22")


def test_review_subset_keeps_stable_slots(tmp_path: Path) -> None:
    from loudspeakerstudio.io import ImportSettings, preview_batch

    paths = [_file(tmp_path, f"r_{i}.frd") for i in range(3)]
    preview = preview_batch(paths, plane=MeasurementPlane.HORIZONTAL)
    for invalid in [True, -1, 3]:
        with pytest.raises(IndexError):
            preview.review_selection({invalid: ImportSettings()}, existing=())
    reviewed = preview.review_selection(
        {2: ImportSettings(), 0: ImportSettings()}, existing=()
    )
    assert [r.index for r in reviewed.files] == [0, 2]
    assert reviewed.files[1].source is preview.files[2].source


@pytest.mark.parametrize("group", [H, V])
def test_default_angle_is_scoped_and_undoable(tmp_path: Path, group: Group) -> None:
    s = ProjectSession()
    s.add_from_library(DriverDefinition(model="Monitor"))
    ref = _file(tmp_path, "ref.frd")
    plan = ImportPlan(_target(s), group, [ref])
    assert plan.ready and plan.rows[0].angle == 0
    plan.set_angle(0, "-4.5")
    assert plan.ready and plan.rows[0].angle == -4.5
    plan.set_angle(0, "")
    s.import_measurements(plan)
    (m,) = _target(s).driver.definition.acoustic_measurements
    assert m.angle_deg == 0 and m.plane == group.plane
    conflict = ImportPlan(_target(s), group, [ref])
    assert not conflict.ready and conflict.rows[0].conflict is m
    conflict.replace_existing(0, True)
    conflict.set_angle(0, "3")
    conflict.set_angle(0, "")
    assert not conflict.ready and not conflict.rows[0].replacing
    s.undo()
    assert not _target(s).driver.definition.acoustic_measurements
    s.redo()
    assert _target(s).driver.definition.acoustic_measurements == (m,)
    batch = ImportPlan(_target(s), group, [ref, _file(tmp_path, "more.frd")])
    assert all(r.angle is None for r in batch.rows)
    batch.include(1, False)
    assert not batch.ready and batch.rows[0].issues[0].code == "unresolved_angle"
    zma = _file(
        tmp_path,
        "test.zma",
        b"* Data: Impedance (ohms), Phase (degrees)\n10 7 30\n20 8 -1",
    )
    s.import_measurements(ImportPlan(_target(s), Z, [zma]))
    s.undo()
    assert _target(s).driver.definition.impedance_measurement is None
    s.redo()
    path = tmp_path / "saved.lss"
    s.save(path)
    assert s.open_project(path)
    d = _target(s).driver.definition
    assert d.acoustic_measurements[0].angle_deg == 0
    assert (
        d.impedance_measurement
        and _origin(d.impedance_measurement).content == zma.read_bytes()
    )


def test_native_impedance_keeps_parameters_and_original(tmp_path: Path) -> None:
    ts = ThieleSmallParameters(fs_hz=31)
    s = _session(DriverDefinition(thiele_small=ts))
    data = (
        b"* This data was exported from the Dayton Audio Test System: DATS\n"
        b"Fs 0 [Hz]\nFreq Impedance Phase\n10\t7\t-5\n20\t8\t3"
    )
    source = _file(tmp_path, "load.TXT", data)
    plan = ImportPlan(_target(s), Z, [source])
    assert plan.ready and not s.modified
    s.import_measurements(plan)
    s.undo()
    assert _target(s).driver.definition.impedance_measurement is None
    s.redo()
    saved = tmp_path / "test.lss"
    s.save(saved)
    assert s.open_project(saved)
    definition = _target(s).driver.definition
    assert definition.thiele_small == ts
    assert (
        definition.impedance_measurement
        and _origin(definition.impedance_measurement).content == data
    )
