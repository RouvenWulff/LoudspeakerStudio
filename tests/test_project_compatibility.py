"""Writer features, overwrite policy and recoverable editing boundaries."""

import json
from dataclasses import replace
from pathlib import Path
from zipfile import ZipFile

import pytest
from acceptance_examples import constructions
from test_extension import setup
from test_interactive_cabinet import example
from test_project_files import _json, _read, _seal, _write

from loudspeakerstudio.application.chambers import add_internal, change_internal, split
from loudspeakerstudio.application.construction import add_airspace
from loudspeakerstudio.application.project_files import PersistenceError, load_project
from loudspeakerstudio.application.recovery import Journal
from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import (
    AcousticMeasurement,
    ComponentState,
    DriverDefinition,
    ImpedanceMeasurement,
    MeasurementMetadata,
    MeasurementOrigin,
    Project,
    ProjectDriver,
)
from loudspeakerstudio.models.braces import Brace
from loudspeakerstudio.models.enclosure import Enclosures, Mount, Principle, Variant
from loudspeakerstudio.models.ports import Port, Shape
from loudspeakerstudio.models.specifications import Specifications
from loudspeakerstudio.persistence import project as storage
from loudspeakerstudio.persistence.library import Library
from loudspeakerstudio.persistence.project import needs_upgrade


def schema(path: Path) -> int:
    with ZipFile(path) as archive:
        return int(json.loads(archive.read("manifest.json"))["schema"])


def feature(number: int) -> Project:
    s = ProjectSession()
    if number == 4:
        uid = s.place_symbol(Tool.R, (10, 10))
        s.set_component_state(uid, ComponentState.BYPASSED)
    if number in (5, 6):
        uid = s.add_driver()
        if number == 6:
            s.edit_driver_field(uid, "nominal_ohm", "8")
    if number == 8:
        uid = s.place_symbol(Tool.L, (12, 6))
        s.edit_component(uid, "inductance_h", "10")
    if number == 9:
        s, uid, link, _ = setup()
        s.set_extension(uid, link)
    if number <= 6 or number in (8, 9):
        return s.project
    if number == 17:
        return constructions(31).project
    p = example()
    e = p.enclosures
    c = e.chamber
    v = e.variant
    assert c and v
    if number == 10:
        e = e.place(Mount(c.drivers[0].id, "rear", 118, 290))
    elif number == 11:
        e = split(p, True)
    elif number in (12, 14):
        e = add_internal(p)
        if number == 14:
            assert e.variant
            wall = e.variant.internals[0]
            e = change_internal(replace(p, enclosures=e), replace(wall, x=wall.x + 0.5))
    elif number == 13:
        port = Port(
            shape=Shape.RECT,
            width_m=0.060,
            height_m=0.020,
            wall_m=0.002,
            length_m=0.085,
        )
        room = replace(c, principle=Principle.REFLEX, port=port)
        e = e._edit(room).place(Mount(room.openings[0], "front", 120, 70, True))
    elif number == 15:
        brace = Brace(c.id, "Window", 1, (118, 185, 158), 18)
        e = e._update(replace(v, braces=(brace,), include_manual=True))
    elif number == 16:
        e = replace(e, simulation_voltage=1.2)
    else:
        assert number == 7
    return replace(p, enclosures=e)


def test_manifest_and_overwrite_matrix(tmp_path: Path) -> None:
    targets = {i: feature(i) for i in range(3, 18)}
    for old in range(1, 18):
        path = tmp_path / f"{old}.lss"
        ProjectSession(targets[max(old, 3)]).save(path)
        if old < 3:
            # Empty legacy circuit. Schema 1 predates the layout field.
            files = _read(path)
            body = json.loads(files["project.json"])
            if old == 1:
                for v in body["versions"]:
                    del v["layout"]
                _seal(files, body, json.loads(files["references.json"]))
            _json(
                files,
                "manifest.json",
                {**json.loads(files["manifest.json"]), "schema": old},
            )
            _write(path, files)
        assert schema(path) == old
        original = path.read_bytes()
        restored = ProjectSession()
        assert restored.open_project(path)
        if old == 13:
            e = restored.project.enclosures
            assert e.variant and e.chamber and not e.chamber.port_ids
            (mount,) = e.variant.mounts
            assert mount.rotated and mount.id == e.chamber.openings[0]
            assert restored.project == targets[13]
        for target, project in targets.items():
            assert needs_upgrade(path, project) == (target >= 6 and target > old), (
                old,
                target,
            )
        assert path.read_bytes() == original


@pytest.mark.parametrize("linked", [False, True])
def test_plain_definitions(tmp_path: Path, linked: bool) -> None:
    path = tmp_path / "old.lss"
    copy = tmp_path / "new.lss"
    s = ProjectSession()
    s.add_driver()
    s.save(path)
    if linked:
        lib = Library(tmp_path / "synthetic.db")
        lib.save(DriverDefinition(model="A"))
        (entry,) = lib.entries()
        uid = s.add_from_library(lib.load(entry), source_key=entry.key)
        s.edit_driver_field(uid, "fs_hz", "35")
        s.edit_driver_field(uid, "nominal_ohm", "8")
        s.edit_driver_field(uid, "nominal_ohm", "")
    else:
        s.edit_enclosure(Enclosures(simulation_voltage=1.2), "Set drive")
    expected = s.project
    assert needs_upgrade(path, expected)
    journal = Journal(tmp_path / "session-a")
    journal.write(s.state(), path)
    point = journal.latest()
    assert point and point.state.project == expected
    s.save()
    s.save(copy)
    for saved in (path, copy):
        assert schema(saved) == 16
        assert load_project(saved)[0] == expected
        definitions = json.loads(_read(saved)["project.json"])["definitions"]
        assert all(d["specifications"]["nominal_ohm"] is None for d in definitions)


@pytest.mark.parametrize("drivers", [True, False])
def test_collection_limit(tmp_path: Path, drivers: bool) -> None:
    path = tmp_path / "limit.lss"
    if drivers:
        s = ProjectSession(
            Project(
                drivers=tuple(
                    ProjectDriver(name="Test", definition=DriverDefinition())
                    for _ in range(511)
                )
            )
        )
        uid = s.project.drivers[0].driver_id
        s.library_sources[uid] = uid
    else:
        s = ProjectSession()
        for _ in range(254):
            s.duplicate_version()
    s.save(path)
    assert load_project(path)[0] == s.project
    if drivers:
        s.add_driver()
    else:
        s.create_version()
    expected = s.project
    s.save()
    assert load_project(path)[0] == expected
    revision = s.history.revision
    sources = s.library_sources.copy()
    if drivers:
        with pytest.raises(ValueError, match="512"):
            s.add_driver()
        with pytest.raises(ValueError, match="512"):
            s.duplicate_driver(uid)
        with pytest.raises(ValueError, match="512"):
            s.add_from_library(DriverDefinition())
    else:
        with pytest.raises(ValueError, match="256"):
            s.create_version()
        with pytest.raises(ValueError, match="256"):
            s.duplicate_version()
    assert s.project is expected and not s.modified
    assert s.history.revision == revision and s.library_sources == sources
    s.undo()
    assert s.modified
    s.redo()
    assert not s.modified and s.project is expected


def test_large_design_collection(tmp_path: Path) -> None:
    path = tmp_path / "designs.lss"
    variants = tuple(Variant("A", (), None) for _ in range(255))
    s = ProjectSession(Project(enclosures=Enclosures(variants, variants[0].id)))
    for n in (255, 256, 257):
        if n > 255:
            s.edit_enclosure(s.project.enclosures.add_variant(), "Add")
        assert needs_upgrade(path, s.project) == (n == 257)
        s.save(path)
        assert schema(path) == (7 if n <= 256 else 16)
        assert load_project(path)[0] == s.project
    journal = Journal(tmp_path / "session-a")
    journal.write(s.state(), path)
    point = journal.latest()
    assert point and point.state.project == s.project
    files = _read(path)
    _json(files, "manifest.json", {**json.loads(files["manifest.json"]), "schema": 15})
    _write(path, files)
    with pytest.raises(PersistenceError) as error:
        load_project(path)
    assert error.value.code == "limit"


@pytest.mark.parametrize("counts", [(129,), (1, 127), (1, 128), (0, 129)])
def test_legacy_ports(tmp_path: Path, counts: tuple[int, ...]) -> None:
    p = example()
    shared = len(counts) == 2
    designs = add_airspace(p) if shared else p.enclosures
    v = designs.variant
    assert v
    rooms = tuple(
        replace(c, principle=Principle.REFLEX, port=Port(count=n)) if n else c
        for c, n in zip(v.chambers, counts, strict=True)
    )
    old = replace(p, enclosures=designs._update(replace(v, chambers=rooms)))
    path = tmp_path / "legacy.lss"
    ProjectSession(old).save(path)
    assert load_project(path)[0] == old
    assert schema(path) == (10 if shared else 7)
    raw = path.read_bytes()
    s = ProjectSession()
    current = tmp_path / "current.lss"
    s.save(current)
    s.rename_project("Editing")
    state, owner, history = s.state(), s.simulation, s.history
    if shared and sum(counts) > 128:
        with pytest.raises(PersistenceError) as error:
            s.open_project(
                path, lambda: pytest.fail("Asked before validating migration")
            )
        assert error.value.code == "geometry" and isinstance(
            error.value.__cause__, ValueError
        )
        assert s.state() == state and s.path == current and s.modified
        assert s.simulation is owner and s.history is history
        editing = ProjectSession(p)
        with pytest.raises(ValueError, match="ports"):
            editing.edit_enclosure(old.enclosures, "Invalid shared cabinet")
        assert editing.project is p and not editing.history.past
        journal = Journal(tmp_path / "session-old")
        journal.write(state, current)
        journal.write(ProjectSession(old).state(), path)
        point = journal.latest()
        assert point and point.state == state and point.original == current
        s.undo()
        assert not s.modified
    else:
        assert s.open_project(path)
        assert s.geometry_original == (path if shared else None)
        if shared:
            with pytest.raises(OSError):
                s.save()
        s.save(tmp_path / "copy.lss")
        assert load_project(tmp_path / "copy.lss")[0] == s.project
    assert path.read_bytes() == raw


def test_total_design_limit(tmp_path: Path) -> None:
    variants = tuple(Variant("A", (), None) for _ in range(8191))
    e = Enclosures(variants, variants[0].id)
    with pytest.raises(ValueError, match="Too many enclosure"):
        e.add_variant()  # A design and its first chamber consume two IDs.
    full = e.add_variant(duplicate=True)
    assert len(full.variants) == 8192
    path = tmp_path / "maximum.lss"
    project = Project(enclosures=full)
    ProjectSession(project).save(path)
    assert schema(path) == 16 and load_project(path)[0] == project
    with pytest.raises(ValueError, match="8192"):
        full.add_variant(duplicate=True)


def test_shared_measurements_and_limit(tmp_path: Path) -> None:
    measurements = tuple(AcousticMeasurement([50], [80]) for _ in range(4095))
    s = ProjectSession()
    uid = s.add_from_library(DriverDefinition(acoustic_measurements=measurements))
    s.duplicate_driver(uid)
    extra = DriverDefinition(impedance_measurement=ImpedanceMeasurement([50], [8]))
    s.add_from_library(extra)
    path = tmp_path / "measurements.lss"
    s.save(path)
    assert len(json.loads(_read(path)["project.json"])["measurements"]) == 4096
    restored = load_project(path)[0]
    a, b, _ = restored.drivers
    assert a.definition.acoustic_measurements == b.definition.acoustic_measurements
    prior, sources = s.project, s.library_sources.copy()
    with pytest.raises(ValueError, match="4096"):
        s.add_from_library(
            DriverDefinition(acoustic_measurements=[AcousticMeasurement([50], [80])])
        )
    assert s.project is prior and s.library_sources == sources and not s.modified


def test_embedded_media_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    source = MeasurementOrigin("file", b"sample")
    recording = AcousticMeasurement(
        [50], [80], [90], metadata=MeasurementMetadata(origin=source)
    )
    definition = DriverDefinition(
        acoustic_measurements=[recording],
        specifications=Specifications(photo=b"photo"),
    )
    s = ProjectSession()
    monkeypatch.setattr(storage, "MAX_ENTRY", 23)
    with pytest.raises(ValueError, match="too large"):
        s.add_from_library(definition)
    monkeypatch.setattr(storage, "MAX_ENTRY", 24)
    monkeypatch.setattr(storage, "MAX_ENTRIES", 6)
    uid = s.add_from_library(definition)
    # Three JSON files, samples, original bytes and one photo. Duplicating
    # a definition shares measurements but serializes a second photograph.
    with pytest.raises(ValueError, match="embedded files"):
        s.duplicate_driver(uid)
    monkeypatch.setattr(storage, "MAX_ENTRIES", 7)
    monkeypatch.setattr(storage, "MAX_FILE", 40)
    with pytest.raises(ValueError, match="embedded files"):
        s.duplicate_driver(uid)
    assert len(s.project.drivers) == 1 and len(s.library_sources) == 1
