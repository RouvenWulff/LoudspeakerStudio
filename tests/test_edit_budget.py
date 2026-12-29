"""Cross-check incremental edit budgets against real archives, including media."""

from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import pytest
from simulation_examples import example
from test_extension import setup

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import ImpedanceMeasurement
from loudspeakerstudio.persistence import _archive, _project
from loudspeakerstudio.persistence import project as storage


@pytest.mark.parametrize("measured", [False, True])
def test_cached_budget_matches_written_archive(tmp_path: Path, measured: bool) -> None:
    s = setup()[0] if measured else example(27)
    # Reopen the factory input first. Some fixture fields use integer
    # literals for floats, which the reader normalizes on first import.
    fixture = tmp_path / "fixture.lss"
    s.save(fixture)
    s = ProjectSession()
    assert s.open_project(fixture)
    path = tmp_path / "saved.lss"
    s.rename_project("München Ω,[{}]")
    s.save(path)
    size = path.stat().st_size
    with ZipFile(path) as archive:
        limit = archive.getinfo("project.json").file_size
    before = s.project
    with patch.object(storage, "driver_data", wraps=_project.driver_data) as encode:
        with patch.object(storage, "MAX_FILE", size):
            s.rename_project("München Ω,[{}A")
            with pytest.raises(ValueError, match="too large"):
                s.rename_project("München Ω,[{}]ü")
        with patch.object(_archive, "MAX_JSON", limit):
            with pytest.raises(ValueError, match="Project limit"):
                s.rename_project("München Ω,[{}]A")
        encode.assert_not_called()
        s.save()
        assert encode.call_count == 1
    s.undo()
    assert s.project == before
    s.redo()
    assert s.project.name.endswith("A")
    restored = ProjectSession()
    assert restored.open_project(path)
    # Recordings use identity equality. Compare every serialized member,
    # including the sample buffers and references, across reconstruction.
    copy = tmp_path / "roundtrip.lss"
    restored.save(copy)
    with ZipFile(path) as first, ZipFile(copy) as second:
        assert first.namelist() == second.namelist()
        for name in first.namelist():
            assert first.read(name) == second.read(name)


def test_cache_requires_driver_identity_and_schema() -> None:
    s = ProjectSession()
    uid = s.add_driver()
    p = s.project
    cache = storage.SizeCache()
    with patch.object(storage, "driver_data", wraps=_project.driver_data) as encode:
        storage.validate_size(storage.Snapshot(p), cache)
        storage.validate_size(storage.Snapshot(p.rename("Another")), cache)
        encode.assert_called_once()
        extended = replace(p, enclosures=replace(p.enclosures, simulation_voltage=2.83))
        assert extended.drivers is p.drivers
        storage.validate_size(storage.Snapshot(extended), cache)
        assert encode.call_count == 2
        driver = p.get_driver(uid)
        definition = replace(
            driver.definition,
            impedance_measurement=ImpedanceMeasurement([100, 200], [6, 7], [0, 0]),
        )
        changed = extended.update_driver(replace(driver, definition=definition))
        storage.validate_size(storage.Snapshot(changed), cache)
        assert encode.call_count == 3
        assert cache._payload and len(cache._payload.records) == 1
        cache.retain(p)
        assert cache._payload is None
    s.rename_project("Budget")
    assert s._sizes._payload
    s.new_project()
    assert s._sizes._payload is None


def test_cache_counts_complexity_across_driver_and_document() -> None:
    s = ProjectSession()
    uid = s.add_driver()
    s.edit_driver_field(uid, "notes", "," * 150000)
    s.rename_project("Warm")
    before = s.state()
    with pytest.raises(ValueError, match="Project limit"):
        s._apply(s.project.with_notes("[" * 100000))
    assert s.state() == before


@pytest.mark.parametrize("labels", [True, False])
def test_shared_measurement_list_budget(labels: bool) -> None:
    from loudspeakerstudio.models import (
        AcousticMeasurement,
        MeasurementMetadata,
        MeasurementOrigin,
    )

    session = ProjectSession()
    uid = session.add_driver()
    driver = session.project.get_driver(uid)
    initial = session.state()
    for count in (8193, 8192):
        origin = MeasurementOrigin(
            "source.frd", b"data", (("key", "value"),) * count if labels else ()
        )
        record = AcousticMeasurement(
            [100], [80], [0], metadata=MeasurementMetadata(origin=origin)
        )
        definition = replace(
            driver.definition,
            acoustic_measurements=(record,) * (1 if labels else count),
        )
        project = session.project.update_driver(replace(driver, definition=definition))
        if count == 8193:
            with pytest.raises(ValueError, match="Too many"):
                session._apply(project)
            assert session.state() == initial
        else:
            session._apply(project)
            assert session.project == project
