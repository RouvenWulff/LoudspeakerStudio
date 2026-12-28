"""Portable native snapshots, including scientific and editing state."""

import json
import os
import subprocess
import sys
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from typing import Any
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
import pytest
from test_acoustic import CAL, crossover

from loudspeakerstudio import models as m
from loudspeakerstudio.application.measurement_import import ImportPlan
from loudspeakerstudio.application.measurement_target import Group
from loudspeakerstudio.application.project_files import (
    PersistenceError,
    load_project,
    save_project,
)
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import (
    AcousticReference,
    Confirmation,
    WorkspaceSimulation,
)
from loudspeakerstudio.dev_crossover import validation_project
from loudspeakerstudio.persistence import _archive

H = m.MeasurementPlane.HORIZONTAL


def test_empty(tmp_path: Path) -> None:
    p = m.Project()
    path = tmp_path / "空.lss"
    save_project(path, p)
    q, w = load_project(path)
    assert q == p and not w.metadata and not w.confirmed and w.direction is None
    with ZipFile(path) as z:
        assert set(z.namelist()) == {"manifest.json", "project.json", "references.json"}
        assert json.loads(z.read("manifest.json"))["schema"] == 3
    subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            "import sys;"
            "from loudspeakerstudio.application.project_files import load_project;"
            "from pathlib import Path;load_project(Path(sys.argv[1]));"
            "assert not {'PySide6','pyqtgraph','loudspeakerstudio.ui'}"
            " & sys.modules.keys()",
            str(path),
        ],
        check=True,
    )


def test_driver_graph(tmp_path: Path) -> None:
    f = np.array([20.0, np.nextafter(20.0, 21.0), 20000.0])
    meta = m.MeasurementMetadata(
        "ä.frd",
        1.25,
        "timing",
        "text",
        m.MeasurementOrigin("ä.frd", b"\x00\xff\r\n", (("x", "1"), ("x", "2"))),
    )
    measured = m.AcousticMeasurement(
        f,
        [-0.0, 75.13456789012345, -2.0],
        [170, -179, -720.5],
        plane=m.MeasurementPlane.VERTICAL,
        angle_deg=-10,
        metadata=meta,
    )
    unknown = m.AcousticMeasurement([55.0], [0.0])
    zero = m.AcousticMeasurement([55.0], [0.0], [0.0], angle_deg=0)
    ts = m.ThieleSmallParameters(
        fs_hz=35,
        re_ohm=4.2,
        le_h=0,
        qms=2,
        qes=0.4,
        qts=0.34,
        vas_m3=0.01,
        sd_m2=0.016,
        mms_kg=0.02,
        cms_m_per_n=0.0004,
        rms_kg_per_s=2,
        bl_n_per_a=8,
        xmax_m=0,
    )
    z = m.ImpedanceMeasurement(
        f, [3.0, 5.0, 8.0], metadata=m.MeasurementMetadata(reference="")
    )
    definition = m.DriverDefinition(
        manufacturer="Maker",
        model="W",
        notes="α\nβ",
        classification="Woofer",
        thiele_small=ts,
        acoustic_measurements=[measured, unknown, zero],
        impedance_measurement=z,
    )
    d = m.ProjectDriver(
        name="left",
        definition=definition,
        settings=m.DriverSimulationSettings(
            level_adjustment_db=-2.3, time_offset_s=-0.0002, target_distance_m=4
        ),
    )
    other = replace(definition, notes=None, acoustic_measurements=[measured])
    project = m.Project(
        name="試験",
        notes="",
        drivers=[
            d,
            m.ProjectDriver(name="right", definition=definition),
            m.ProjectDriver(name="edit", definition=other),
        ],
    )
    path = tmp_path / "box.lss"
    save_project(path, project)
    restored, _ = load_project(path)
    a, b, c = restored.drivers
    assert a.definition is b.definition and a.definition is not c.definition
    assert (
        a.definition.definition_id
        == c.definition.definition_id
        == definition.definition_id
    )
    assert c.definition.notes is None
    assert (
        restored.project_id == project.project_id
        and restored.name == project.name
        and restored.notes == ""
    )
    assert replace(a, definition=definition) == d
    assert (
        replace(
            a.definition,
            acoustic_measurements=definition.acoustic_measurements,
            impedance_measurement=z,
        )
        == definition
    )
    first, missing, explicit = a.definition.acoustic_measurements
    assert first is c.definition.acoustic_measurements[0]
    assert (
        first.metadata == meta
        and first.angle_deg == -10
        and first.plane is measured.plane
    )
    assert (
        missing.phase_deg is None
        and missing.plane is None
        and missing.angle_deg is None
    )
    assert (
        explicit.phase_deg is not None
        and explicit.phase_deg[0] == 0
        and explicit.angle_deg == 0
    )
    assert first.phase_deg is not None and measured.phase_deg is not None
    load = a.definition.impedance_measurement
    assert load and load.phase_deg is None and load.metadata == z.metadata
    for actual, expected in [
        (first.frequency_hz, f),
        (first.spl_db, measured.spl_db),
        (first.phase_deg, measured.phase_deg),
        (load.magnitude_ohm, z.magnitude_ohm),
    ]:
        assert actual.tobytes() == expected.tobytes()
        assert actual.dtype == np.float64 and not actual.flags.writeable
    with ZipFile(path) as archive:
        assert len(archive.namelist()) == 8
        assert archive.read("samples/0.f64") == b"".join(
            x.astype("<f8").tobytes() for x in [f, measured.spl_db, measured.phase_deg]
        )


def test_versions_and_incomplete_edits(tmp_path: Path) -> None:
    p = validation_project(
        ["--invert-tweeter", "--low-dcr", "0.23", "--high-esr", "0.1"]
    )
    v = p.active_version
    driver = p.drivers[1].driver_id
    p = p.duplicate_version(v.version_id)
    second = p.active_version.version_id
    p = p.set_polarity(second, driver, m.Polarity.NORMAL).rename_version(
        second, "Version A"
    )
    node = m.CircuitNode()
    circuit = m.Circuit(
        nodes=[node],
        components=[
            m.DriverElement(reference="D1", negative_node_id=node.node_id),
            m.Resistor(
                reference="R",
                resistance_ohm=4.7,
                tolerance_percent=0,
                adjustment_mode=m.ValueAdjustmentMode.E24,
            ),
            m.Inductor(reference="L", inductance_h=0.001, dcr_ohm=None),
            m.Capacitor(reference="C", capacitance_f=1e-6, esr_ohm=0),
            m.ACVoltageSource(reference="V", voltage_rms_v=0, phase_deg=-40),
        ],
    )
    p = p.create_version()
    p = p.set_circuit(p.active_version.version_id, circuit).create_version()
    p = p.delete_version(p.active_version.version_id).activate_version(second)
    path = tmp_path / "versions.lss"
    save_project(path, p)
    q, _ = load_project(path)
    assert q == p and q.create_version().active_version.number == 5
    assert q.active_version.polarity_for(driver) == m.Polarity.NORMAL
    assert (
        q.activate_version(v.version_id).active_version.polarity_for(driver)
        == m.Polarity.INVERTED
    )


@pytest.mark.parametrize("ways", [2, 3])
def test_simulation(tmp_path: Path, ways: int) -> None:
    p, parts = crossover(ways)
    w = WorkspaceSimulation()
    w.refresh(p)
    w.declare([r for d in p.drivers for r in d.definition.acoustic_measurements], CAL)
    w.confirm(p, Confirmation(compatible=True))
    w.direction = (H, 30)
    before = w.refresh(p)
    path = tmp_path / "simulation.lss"
    save_project(path, p, w)
    q, model = load_project(path)
    assert model.direction is None and model.current.electrical is None
    assert model.confirmation(q).compatible and set(model.metadata.values()) == {CAL}
    model.direction = (H, 30)
    after = model.refresh(q)
    a, b = before.acoustic, after.acoustic
    assert a and b and a.total and b.total and b.total.absolute
    assert before.electrical and after.electrical
    for x, y in [
        (a.total.values, b.total.values),
        (before.electrical.input_impedance_ohm, after.electrical.input_impedance_ohm),
        (before.electrical.frequency_hz, after.electrical.frequency_hz),
    ]:
        np.testing.assert_array_equal(x, y)
    for part in parts:
        key = part.component_id
        np.testing.assert_array_equal(
            a.individuals[key].values, b.individuals[key].values
        )
    assert w.current is before


def test_import_and_invalidation(tmp_path: Path) -> None:
    session = ProjectSession(validation_project([]))
    for driver in session.project.drivers:
        for group, name, data in [
            (Group.HORIZONTAL, "front_0.frd", b"20 80 170\r\n20000 90 -170"),
            (Group.IMPEDANCE, "load.zma", b"20 6 0\n20000 8 20"),
        ]:
            source = tmp_path / name
            source.write_bytes(data)
            session.import_measurements(
                ImportPlan(
                    session.measurement_target(driver.driver_id), group, [source]
                )
            )
            source.unlink()
    p = session.project
    w = WorkspaceSimulation()
    w.refresh(p)
    w.confirm(p, Confirmation(compatible=True))
    before = w.refresh(p)
    path = tmp_path / "source.lss"
    save_project(path, p, w)
    moved = tmp_path / "other" / "portable.lss"
    moved.parent.mkdir()
    path.rename(moved)
    q, model = load_project(moved)
    after = model.refresh(q)
    assert after.acoustic and after.acoustic.total and not after.acoustic.total.absolute
    assert before.acoustic and before.acoustic.total
    np.testing.assert_array_equal(
        before.acoustic.total.values, after.acoustic.total.values
    )
    assert not model.metadata and len(model.confirmed) == 2
    for d, e in zip(p.drivers, q.drivers, strict=True):
        a, b = d.definition, e.definition
        assert a.impedance_measurement and b.impedance_measurement
        assert a.impedance_measurement.metadata == b.impedance_measurement.metadata
        old = a.acoustic_measurements[0]
        assert (
            old.metadata and old.metadata.origin and old.metadata.origin.interpretation
        )
        assert old.metadata == b.acoustic_measurements[0].metadata
    selected = q.drivers[0]
    r = selected.definition.acoustic_measurements[0]
    replacement = m.AcousticMeasurement(
        r.frequency_hz,
        r.spl_db,
        r.phase_deg,
        angle_deg=r.angle_deg,
        plane=r.plane,
        metadata=r.metadata,
    )
    updated = q.update_driver(
        replace(
            selected,
            definition=replace(
                selected.definition, acoustic_measurements=[replacement]
            ),
        )
    )
    # Save before refresh. A byte-identical new recording still needs consent.
    save_project(moved, updated, model)
    restored, partial = load_project(moved)
    assert len(partial.confirmed) == 1 and not partial.confirmation(restored).compatible
    result = partial.refresh(restored)
    assert result.acoustic and result.acoustic.total
    assert not result.acoustic.total.absolute
    assert "assumed_timing" in {d.code for d in result.acoustic.diagnostics}
    assert not partial.confirmation(restored).compatible


def test_scoped_consent_and_conflicts(tmp_path: Path) -> None:
    p, _ = crossover(2)
    w = WorkspaceSimulation()
    w.refresh(p)
    for i, d in enumerate(p.drivers, 1):
        w.declare(
            [d.definition.acoustic_measurements[0]],
            AcousticReference(voltage_rms_v=float(i), phase_mode="unwrapped"),
        )
    w.confirm(p, Confirmation(True, True, True))
    path = tmp_path / "consent.lss"
    save_project(path, p, w)
    q, model = load_project(path)
    result = model.refresh(q)
    assert model.confirmation(q) == Confirmation(True, True, True)
    assert result.acoustic and not result.acoustic.total
    assert "incompatible_excitation" in {x.code for x in result.acoustic.diagnostics}
    model.direction = (H, 15)
    assert model.confirmation(q) == Confirmation(compatible=True)
    model.direction = (H, 0)
    assert model.confirmation(
        q.duplicate_version(q.active_version.version_id)
    ) == Confirmation(compatible=True)
    model.declare([q.drivers[0].definition.acoustic_measurements[0]], CAL)
    assert not model.confirmation(q).compatible
    changed = q.set_circuit(q.active_version.version_id, m.Circuit())
    save_project(path, changed, model)
    assert not load_project(path)[1].context_choices


def _read(path: Path) -> dict[str, bytes]:
    with ZipFile(path) as z:
        return {name: z.read(name) for name in z.namelist()}


def _write(path: Path, files: dict[str, bytes], compression: int = 0) -> None:
    with ZipFile(path, "w", compression=compression) as z:
        for name, value in files.items():
            z.writestr(name, value)


def _json(files: dict[str, bytes], name: str, obj: dict[str, Any]) -> None:
    files[name] = json.dumps(obj).encode()


def _seal(
    files: dict[str, bytes],
    project: dict[str, Any],
    refs: dict[str, Any],
    *,
    bind: bool = True,
) -> None:
    # Rebuild valid outer checksums so these tests exercise inner validation.
    _json(files, "project.json", project)
    digest = sha256(files["project.json"]).hexdigest()
    if bind:
        refs["project_sha256"] = digest
    _json(files, "references.json", refs)
    _json(
        files,
        "manifest.json",
        {
            "format": "LoudspeakerStudio",
            "schema": 3,
            "project_sha256": digest,
            "references_sha256": sha256(files["references.json"]).hexdigest(),
        },
    )


@pytest.fixture
def saved(tmp_path: Path) -> Path:
    p, _ = crossover(2)
    path = tmp_path / "test.lss"
    w = WorkspaceSimulation()
    w.refresh(p)
    w.confirm(p, Confirmation(compatible=True))
    save_project(path, p, w)
    return path


@pytest.mark.parametrize("version", [0, -1, 18, "1", None, True, 1.0])
def test_bad_version(saved: Path, version: object) -> None:
    files = _read(saved)
    _json(files, "manifest.json", {"format": "LoudspeakerStudio", "schema": version})
    _write(saved, files)
    with pytest.raises(PersistenceError) as error:
        load_project(saved)
    assert error.value.code == "schema"


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        b"[]",
        b'{"schema":1,"schema":1}',
        b'{"v":NaN}',
        b'{"v":1e9999}',
        b'{"v":1e-9999}',
        b'{"v":"\\ud800"}',
        b"\xff",
        b"[" * 2000 + b"]" * 2000,
    ],
)
def test_bad_json(saved: Path, raw: bytes) -> None:
    files = _read(saved)
    files["manifest.json"] = raw
    _write(saved, files)
    with pytest.raises(PersistenceError) as error:
        load_project(saved)
    assert error.value.code == "json"


@pytest.mark.parametrize(
    "case",
    [
        "dtype",
        "shape",
        "trailing",
        "short",
        "nan",
        "negative",
        "unsorted",
        "zero_z",
        "null_hash",
        "checksum",
        "unknown",
        "missing",
        "invalid_uuid",
        "unknown_driver",
        "component",
        "terminal",
        "active",
        "counter",
        "index",
        "boolean",
        "wrong_kind",
        "stale",
        "scope",
        "duplicate",
        "reference",
        "version_id",
    ],
)
def test_invalid_payload(saved: Path, case: str) -> None:
    files = _read(saved)
    project = json.loads(files["project.json"])
    refs = json.loads(files["references.json"])
    record = project["measurements"][0]
    version = project["versions"][0]
    match case:
        case "dtype":
            record["dtype"] = "object"
        case "shape":
            record["channels"] = 4
        case "trailing" | "short" | "nan" | "unsorted" | "negative" | "zero_z":
            index = 3 if case == "zero_z" else 0
            name = f"samples/{index}.f64"
            target = project["measurements"][index]
            data = np.frombuffer(files[name], dtype="<f8").copy()
            if case == "trailing":
                files[name] += b"!"
            elif case == "short":
                files[name] = files[name][:-8]
            else:
                if case == "nan":
                    data[0] = np.nan
                if case == "negative":
                    data[0] = -1
                if case == "unsorted":
                    data[0] = data[1]
                if case == "zero_z":
                    data[target["count"]] = 0
                files[name] = data.tobytes()
            target["sha256"] = sha256(files[name]).hexdigest()
        case "null_hash":
            record["sha256"] = None
        case "checksum":
            files["samples/0.f64"] = files["samples/0.f64"][::-1]
        case "unknown":
            project["drivers"][0]["settings"]["extra_gain"] = 5
        case "missing":
            del project["drivers"][0]["settings"]["time_offset_s"]
        case "invalid_uuid":
            project["id"] = None
        case "unknown_driver":
            part = next(x for x in version["components"] if x["kind"] == "driver")
            part["driver_id"] = str(uuid4())
        case "component":
            version["components"][0]["kind"] = "unknown"
        case "terminal":
            version["components"][0]["positive_node_id"] = str(uuid4())
        case "active":
            project["active"] = str(uuid4())
        case "counter":
            project["next_number"] = 1
        case "index":
            project["drivers"][0]["definition"] = -1
        case "boolean":
            project["drivers"][0]["settings"]["time_offset_s"] = True
        case "wrong_kind":
            project["definitions"][0]["impedance"] = 0
        case "stale":
            record["angle_deg"] = 33
        case "scope":
            refs["confirmed"] = [3]
        case "duplicate":
            refs["confirmed"] = [0, 0]
        case "reference":
            refs["declarations"] = [
                {
                    "record": 0,
                    "calibration": "absolute",
                    "voltage_rms_v": 0,
                    "phase_mode": "unknown",
                    "preserve_level": False,
                }
            ]
        case "version_id":
            refs["decisions"] = [
                {
                    "version": str(uuid4()),
                    "direction": ["horizontal", 0],
                    "repeated": True,
                    "reduced": False,
                }
            ]
    _seal(files, project, refs, bind=case != "stale")
    _write(saved, files)
    with pytest.raises(PersistenceError):
        load_project(saved)


@pytest.mark.parametrize(
    "case",
    [
        "missing",
        "sample",
        "truncated",
        "damaged",
        "duplicate",
        "compression",
        "../escape",
        "/absolute",
        "C:\\bad",
        "samples/1/../../bad",
        "samples/100.f64",
        "extra",
        "count",
        "size",
        "json",
    ],
)
def test_archive_rejected(
    saved: Path, case: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = _read(saved)
    if case == "duplicate":
        with ZipFile(saved, "a") as z, pytest.warns(UserWarning, match="Duplicate"):
            z.writestr("manifest.json", files["manifest.json"])
    elif case == "truncated":
        saved.write_bytes(saved.read_bytes()[:-7])
    elif case == "damaged":
        data = saved.read_bytes()
        saved.write_bytes(
            data.replace(files["samples/0.f64"], b"x" * len(files["samples/0.f64"]))
        )
    elif case == "compression":
        _write(saved, files, ZIP_DEFLATED)
    elif case in ("count", "size", "json"):
        limit = {"count": "MAX_ENTRIES", "size": "MAX_ENTRY", "json": "MAX_JSON"}[case]
        monkeypatch.setattr(_archive, limit, 4)
    else:
        if case in ("missing", "sample"):
            del files["manifest.json" if case == "missing" else "samples/0.f64"]
        else:
            files[case] = b""
        _write(saved, files)
    with pytest.raises(PersistenceError):
        load_project(saved)


@pytest.mark.parametrize("stage", ["serialization", "validation", "flush", "replace"])
def test_failed_save(saved: Path, stage: str, monkeypatch: pytest.MonkeyPatch) -> None:
    original = saved.read_bytes()
    project, w = load_project(saved)

    def denied(*args: object) -> None:
        raise PermissionError("test denial")

    if stage == "serialization":
        monkeypatch.setattr(_archive, "MAX_ENTRY", 10)
    elif stage == "validation":
        monkeypatch.setattr(_archive, "MAX_JSON", 10)
    else:
        monkeypatch.setattr(os, "fsync" if stage == "flush" else "replace", denied)
    with pytest.raises(PersistenceError) as error:
        save_project(saved, project.rename("different"), w)
    assert error.value.code in {"limit", "io"}
    assert saved.read_bytes() == original and list(saved.parent.iterdir()) == [saved]


def test_wrong_owner_and_missing_file(saved: Path) -> None:
    project, w = load_project(saved)
    with pytest.raises(PersistenceError, match="another project"):
        save_project(saved, m.Project(), w)
    with pytest.raises(PersistenceError) as error:
        load_project(saved.with_suffix(".missing"))
    assert error.value.code == "io"
    assert load_project(saved)[0].project_id == project.project_id


def test_repeated_radiators_and_reduced_range(tmp_path: Path) -> None:
    p, _ = crossover(2)
    driver = p.drivers[0]
    z = m.ImpedanceMeasurement([100.0, 10000.0], [6.0, 8.0], [0.0, 15.0])
    p = p.update_driver(
        replace(driver, definition=replace(driver.definition, impedance_measurement=z))
    )
    version = p.active_version
    parts = [
        replace(c, driver_id=driver.driver_id) if isinstance(c, m.DriverElement) else c
        for c in version.circuit.components
    ]
    p = p.set_circuit(version.version_id, replace(version.circuit, components=parts))
    w = WorkspaceSimulation()
    assert w.refresh(p).reduction == (100.0, 10000.0)
    w.declare(list(driver.definition.acoustic_measurements), CAL)
    w.confirm(p, Confirmation(compatible=True, reduced=True))
    blocked = w.refresh(p)
    assert blocked.acoustic and blocked.acoustic.total is None
    w.confirm(p, Confirmation(True, True, True))
    path = tmp_path / "repeated.lss"
    save_project(path, p, w)
    q, v = load_project(path)
    restored = v.refresh(q)
    assert restored.acoustic and restored.acoustic.total and restored.electrical
    np.testing.assert_array_equal(
        restored.electrical.frequency_hz[[0, -1]], [100.0, 10000.0]
    )
    v.direction = (H, 15)
    assert v.refresh(q).electrical is None
    v.direction = (H, 0)
    assert v.refresh(q).electrical is not None
    changed = q.update_driver(
        replace(
            q.drivers[0],
            definition=replace(q.drivers[0].definition, impedance_measurement=z),
        )
    )
    save_project(path, changed, v)
    q, v = load_project(path)
    assert v.refresh(q).electrical is None


def test_distinct_zero_phase_and_absent_phase(tmp_path: Path) -> None:
    p, _ = crossover(2)
    for d, angles in zip(p.drivers, ([0.0, -0.0], None), strict=True):
        load = m.ImpedanceMeasurement([20.0, 20000.0], [5.0, 7.0], angles)
        p = p.update_driver(
            replace(d, definition=replace(d.definition, impedance_measurement=load))
        )
    path = tmp_path / "phase.lss"
    save_project(path, p)
    q, w = load_project(path)
    zero = q.drivers[0].definition.impedance_measurement
    unknown = q.drivers[1].definition.impedance_measurement
    assert zero and zero.phase_deg is not None
    assert zero.phase_deg.tobytes() == np.array([0.0, -0.0]).tobytes()
    assert unknown and unknown.phase_deg is None
    result = w.refresh(q)
    assert result.electrical is None and "phase" in result.problem


def test_manifest_and_directory_counts(saved: Path) -> None:
    payload = saved.read_bytes()
    # Corrupt only the entry counts in the end-of-central-directory record.
    saved.write_bytes(payload[:-14] + b"\x01\x00" * 2 + payload[-10:])
    with pytest.raises(PersistenceError, match="entry count"):
        load_project(saved)


@pytest.mark.parametrize("case", ["missing", "unknown", "boolean", "legacy_extra"])
def test_symbol_polarity_schema(tmp_path: Path, case: str) -> None:
    path = tmp_path / "polarity.lss"
    ProjectSession(crossover(2)[0]).save(path)
    files = _read(path)
    obj = json.loads(files["project.json"])
    driver = next(c for c in obj["versions"][0]["components"] if c["kind"] == "driver")
    assert driver["polarity"] is None
    if case == "missing":
        del driver["polarity"]
    elif case == "unknown":
        driver["polarity"] = "reversed"
    elif case == "boolean":
        driver["polarity"] = True
    _seal(files, obj, json.loads(files["references.json"]))
    if case == "legacy_extra":
        manifest = json.loads(files["manifest.json"])
        manifest["schema"] = 2
        _json(files, "manifest.json", manifest)
    _write(path, files)
    with pytest.raises(PersistenceError):
        load_project(path)


def test_disk_full_and_unexpected_read_failure(tmp_path: Path) -> None:
    import errno
    from unittest.mock import patch

    s = ProjectSession(validation_project([]))
    target = tmp_path / "Sicherung #1.lss"
    s.save(target)
    original = target.read_bytes()
    s.rename_project("Keep unsaved work")
    before = s.state()
    with (
        patch.object(os, "fsync", side_effect=OSError(errno.ENOSPC, "full")),
        pytest.raises(PersistenceError),
    ):
        s.save()
    assert target.read_bytes() == original and list(tmp_path.iterdir()) == [target]
    with (
        patch(
            "loudspeakerstudio.application.project_files.load_project",
            side_effect=RuntimeError("unexpected"),
        ),
        pytest.raises(RuntimeError, match="unexpected"),
    ):
        s.open_project(target, lambda: pytest.fail("Unexpected save prompt"))
    assert s.state() == before and s.modified and s.path == target
    s.undo()
    assert not s.modified
    s.redo()
    assert s.modified and s.state() == before
