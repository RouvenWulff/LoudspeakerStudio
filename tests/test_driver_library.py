"""Isolated personal libraries, portable definitions and failure boundaries."""

import json
import sqlite3
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np
import pytest
from test_measurement_management import SAMPLE

from loudspeakerstudio import models as m
from loudspeakerstudio.application.library_fields import (
    MECHANICAL,
    NOMINAL,
    value,
    warnings,
)
from loudspeakerstudio.application.measurement_import import ImportPlan
from loudspeakerstudio.application.measurement_target import Group
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models.specifications import (
    MeasurementDetails,
    Origin,
    Setup,
    Source,
    Specifications,
)
from loudspeakerstudio.persistence import PersistenceError
from loudspeakerstudio.persistence.library import DRIVER, LIBRARY, Library, read_drivers


def populated(tmp_path: Path) -> m.DriverDefinition:
    s = ProjectSession()
    uid = s.add_driver()
    for name, group in [
        ("sample_0.frd", Group.HORIZONTAL),
        ("sample_15.frd", Group.VERTICAL),
        ("load.zma", Group.IMPEDANCE),
    ]:
        path = tmp_path / name
        path.write_bytes(SAMPLE)
        plan = ImportPlan(s.measurement_target(uid), group, [path])
        if group != Group.IMPEDANCE:
            plan.set_angle(0, "0" if group == Group.HORIZONTAL else "15")
        s.import_measurements(plan)
        path.unlink()
    spec = Specifications(
        nominal_ohm=8,
        depth_m=0.081,
        holes=6,
        displacement_m3=0.0007,
        origin=Origin.OWN,
        horizontal=MeasurementDetails(
            setup=Setup.CUSTOM,
            source=Source.TRACED,
            width_m=0.32,
            x_m=0.11,
            y_m=0.28,
            notes="Independent",
            axis="Centre",
        ),
        vertical=MeasurementDetails(setup=Setup.STANDARD, source=Source.MAKER),
        impedance=MeasurementDetails(setup=Setup.FREE, source=Source.OWN),
        photo=b"opaque photo bytes",
    )
    return replace(
        s.project.get_driver(uid).definition,
        manufacturer="Test",
        model="A",
        classification="Midwoofer",
        specifications=spec,
        notes="Private",
        thiele_small=m.ThieleSmallParameters(fs_hz=33, xmax_m=0, le_h=0),
    )


def same(d: m.DriverDefinition, other: m.DriverDefinition) -> None:
    assert (
        replace(
            other,
            definition_id=d.definition_id,
            acoustic_measurements=d.acoustic_measurements,
            impedance_measurement=d.impedance_measurement,
        )
        == d
    )
    for a, b in zip(d.acoustic_measurements, other.acoustic_measurements, strict=True):
        assert (
            a.metadata == b.metadata
            and a.plane == b.plane
            and a.angle_deg == b.angle_deg
        )
        np.testing.assert_array_equal(a.frequency_hz, b.frequency_hz)
        np.testing.assert_array_equal(a.spl_db, b.spl_db)
        np.testing.assert_array_equal(a.phase_deg, b.phase_deg)
    z = d.impedance_measurement
    y = other.impedance_measurement
    assert z and y and z.metadata == y.metadata
    np.testing.assert_array_equal(z.magnitude_ohm, y.magnitude_ohm)
    np.testing.assert_array_equal(z.phase_deg, y.phase_deg)


def test_restart_exchange_copy_and_portable_project(tmp_path: Path) -> None:
    path = tmp_path / "local.db"
    db = Library(path)
    assert db.entries() == []
    d = populated(tmp_path)
    db.save(d)
    (entry,) = db.entries()
    assert entry.id == d.definition_id
    same(d, Library(path).load(entry))
    db.save(replace(d, model="B"), entry.revision)
    with pytest.raises(PersistenceError):
        db.delete(entry)
    with pytest.raises(PersistenceError):
        db.save(d, entry.revision)
    (entry,) = db.entries()
    assert entry.model == "B"
    d = db.load(entry)
    one = tmp_path / "one.lssd"
    all_entries = tmp_path / "all.lssl"
    db.export(one, entry)
    (added,) = db.import_file(one, DRIVER)
    assert added != entry.id
    db.export(all_entries)
    imported = Library(tmp_path / "second.db")
    assert set(imported.import_file(all_entries, LIBRARY)) == {entry.id, added}
    for item in imported.entries():
        same(d, imported.load(item))
    s = ProjectSession()
    start = s.project
    uid = s.add_from_library(d)
    assert s.modified
    s.undo()
    assert s.project == start and not s.modified
    s.redo()
    assert s.project.get_driver(uid).definition.definition_id != entry.id
    uid2 = s.add_from_library(d)
    assert s.project.get_driver(uid2).name != s.project.get_driver(uid).name
    s.edit_driver_field(uid2, "model", "Project only")
    assert db.load(entry).model == "B"
    db.delete(entry)
    db.delete(next(iter(db.entries())))
    assert Library(path).entries() == []
    project = tmp_path / "new.lss"
    s.save(project)
    with ZipFile(project) as z:
        assert json.loads(z.read("manifest.json"))["schema"] == 6
        assert z.read("photos/0.bin") == d.specifications.photo
    loaded = ProjectSession()
    loaded.open_project(project)
    same(d, loaded.project.get_driver(uid).definition)
    assert loaded.project.get_driver(uid2).definition.model == "Project only"


def test_partial_units_and_checks() -> None:
    d = m.DriverDefinition()
    assert value(d, NOMINAL) == "—"
    assert MECHANICAL[0].parse("170,5") == 0.1705
    assert MECHANICAL[-1].parse("0.72") == 0.00072
    for bad in (
        {"nominal_ohm": 0},
        {"depth_m": -1},
        {"holes": 1.1},
        {"holes": False},
        {"peak_w": float("inf")},
        {"photo": b""},
    ):
        with pytest.raises((ValueError, TypeError)):
            Specifications(**bad)
    spec = Specifications(holes=0, xmech_m=0, rated_w=80, peak_w=50)
    d = replace(
        d, specifications=spec, thiele_small=m.ThieleSmallParameters(qts=0.42, qes=0.4)
    )
    assert spec.holes == 0
    assert value(d, MECHANICAL[-1]) == "—"
    assert "Qts" in warnings(d) and "power" in warnings(d)
    assert d.thiele_small and d.thiele_small.qts == 0.42


def test_legacy_and_project_copies(tmp_path: Path) -> None:
    s = ProjectSession()
    uid = s.add_driver()
    legacy = tmp_path / "old.lss"
    s.save(legacy)
    with ZipFile(legacy) as z:
        assert json.loads(z.read("manifest.json"))["schema"] == 5
    s.open_project(legacy)
    d = s.project.get_driver(uid)
    assert d.definition.specifications == Specifications()
    assert d.settings == m.DriverSimulationSettings()


def test_atomic_failures(tmp_path: Path) -> None:
    db = Library(tmp_path / "x.db")
    db.save(m.DriverDefinition(model="Original"))
    initial = db.entries()
    src = Library(tmp_path / "source.db")
    src.save(m.DriverDefinition())
    src.save(m.DriverDefinition())
    path = tmp_path / "valid.lssl"
    src.export(path)
    old = path.read_bytes()
    with (
        patch(
            "loudspeakerstudio.persistence._archive.os.replace",
            side_effect=OSError("interrupted"),
        ),
        pytest.raises(PersistenceError),
    ):
        db.export(path)
    assert path.read_bytes() == old
    with (
        patch(
            "loudspeakerstudio.persistence.library._payload",
            side_effect=[b"first row", sqlite3.OperationalError("disk full")],
        ),
        pytest.raises(PersistenceError),
    ):
        db.import_file(path, LIBRARY)
    assert db.entries() == initial
    with pytest.raises(PersistenceError):
        db.export(db.path)
    for payload in (b"not an archive", old[:-15]):
        path.write_bytes(payload)
        with pytest.raises(PersistenceError):
            db.import_file(path, LIBRARY)
    assert db.entries() == initial


def test_strict_member_and_reference_validation(tmp_path: Path) -> None:
    db = Library(tmp_path / "library.db")
    source = populated(tmp_path)
    db.save(source)
    (entry,) = db.entries()
    path = tmp_path / "test.lssd"
    db.export(path, entry)
    with ZipFile(path) as z:
        original = {n: z.read(n) for n in z.namelist()}
    for key, payload in (
        ("../test", b"x"),
        ("photos/0.bin", b"modified"),
        ("samples/0.f64", b""),
        (
            "manifest.json",
            b'{"format":"LoudspeakerStudio Driver","schema":98,"sha256":"x"}',
        ),
        ("drivers.json", b"{}"),
    ):
        with ZipFile(path, "w") as out:
            for name, data in (original | {key: payload}).items():
                out.writestr(name, data)
        with pytest.raises(PersistenceError):
            db.import_file(path, DRIVER)
        assert db.entries() == [entry]
    with ZipFile(path, "a") as out, pytest.warns(UserWarning):
        out.writestr("manifest.json", b"{}")
    with pytest.raises(PersistenceError):
        read_drivers(path, DRIVER)


def test_database_schema_and_corruption(tmp_path: Path) -> None:
    db = tmp_path / "unsupported.db"
    connection = sqlite3.connect(db)
    connection.execute("PRAGMA user_version=20")
    connection.close()
    for path in (db, tmp_path / "corrupt.db"):
        if path != db:
            path.write_bytes(b"damaged")
        original = path.read_bytes()
        with pytest.raises(PersistenceError):
            Library(path)
        assert path.read_bytes() == original
