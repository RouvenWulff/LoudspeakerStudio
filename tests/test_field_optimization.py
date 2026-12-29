"""Exact boundaries of the directional and measurement fast paths."""

from dataclasses import replace
from math import copysign
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
from test_live_spatial import BOTH, FRONT, changed, fixture, values
from test_sonogram import row

from loudspeakerstudio.application.measurement_import import ImportPlan
from loudspeakerstudio.application.measurement_target import Group
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import WorkspaceSimulation
from loudspeakerstudio.io import (
    ImportSettings,
    MeasurementImportError,
    MeasurementSource,
    import_measurement,
    preview_measurement,
)
from loudspeakerstudio.models import AcousticMeasurement
from loudspeakerstudio.models._numeric import finite_scalar
from loudspeakerstudio.simulation import summation
from loudspeakerstudio.simulation.acoustic import AcousticReference, prepare_recording
from loudspeakerstudio.simulation.sonogram import Sonogram
from loudspeakerstudio.simulation.topology import driven_branches


def test_binary64_scalar_keeps_checks_and_signed_zero() -> None:
    assert copysign(1, finite_scalar("angle", -0.0)) == -1
    assert finite_scalar("angle", np.float32(0.125)) == 0.125
    for value in (float("nan"), float("inf"), -float("inf"), np.float64("inf")):
        with pytest.raises(ValueError, match="only finite"):
            finite_scalar("angle", value)
    with pytest.raises(ValueError, match="integer precision"):
        finite_scalar("angle", 2**53 + 1)
    with pytest.raises(ValueError, match="real numbers"):
        finite_scalar("angle", True)


def test_prepared_phase_never_replaces_original_or_outlives_edit() -> None:
    hz = np.array([20.0, 100.0, 500.0, 2000.0])
    original = np.array([-720.0, -361.125, 0.0, 820.25])
    measurement = AcousticMeasurement(hz, np.zeros(4), original)
    item = prepare_recording(measurement, hz, AcousticReference())
    assert item.phase == original.tobytes()
    assert item.wrapped_phase == np.array([-0.0, -1.125, 0.0, 100.25]).tobytes()
    changed = replace(item, phase=np.array([0.0, 90.0, -180.0, 0.0]).tobytes())
    assert changed.wrapped_phase is changed.phase
    assert item.phase == original.tobytes()


def test_directional_reuse_after_driver_level_and_delay_changes() -> None:
    project = fixture(2, FRONT)
    driver = project.drivers[0]
    owner = WorkspaceSimulation()
    earlier = owner.spatial(project, BOTH)
    for level, delay in [(0.0, -0.00029), (1.5, 0.0), (-1.5, 0.00074)]:
        settings = replace(
            driver.settings, level_adjustment_db=level, time_offset_s=delay
        )
        updated = project.update_driver(replace(driver, settings=settings))
        warm = owner.spatial(updated, BOTH)
        fresh = WorkspaceSimulation().spatial(updated, BOTH)
        for direction in FRONT:
            actual = values(warm, direction).tobytes()
            assert actual == values(fresh, direction).tobytes()
            assert actual != values(earlier, direction).tobytes()
    assert (
        values(owner.spatial(project, BOTH), FRONT[-1]).tobytes()
        == values(earlier, FRONT[-1]).tobytes()
    )


def test_dense_sonogram_matches_individual_queries_across_batches() -> None:
    field = Sonogram(
        {0: row(0, [90.0, 42.0, -180.0]), 10: row(10, [2.4, 37.0, -44.0])},
        10,
    )
    hz = np.geomspace(100, 10000, 67)
    angles = np.linspace(0, 10, 89)
    actual = field.levels(hz, angles, normalized=True, interpolate=True)
    reference = np.vstack(
        [
            field.levels(hz, np.array([x]), normalized=True, interpolate=True)
            for x in angles
        ]
    )
    assert actual.tobytes() == reference.tobytes()


_PREFIX = b"20.5  77  -13\r\n21.5 78 0\r\n22 83 0\r\n23 90 2\r\n24 90 7\r\n"


def test_fixed_fields_keep_original_bytes_and_binary64_extremes() -> None:
    raw = _PREFIX + b"  25    +999999999999999  -0.00\n26 0.000000000000001 -5e-324"
    source = MeasurementSource("reference.frd", raw)
    preview = preview_measurement(source)
    result = import_measurement(source, preview.settings)
    assert result.source.content is raw
    m = result.measurement
    assert isinstance(m, AcousticMeasurement) and m.phase_deg is not None
    assert m.spl_db[-2:].tobytes() == np.array([999999999999999.0, 1e-15]).tobytes()
    assert m.phase_deg[-2:].tobytes() == np.array([-0.0, -5e-324]).tobytes()


@pytest.mark.parametrize(
    ("line", "code", "column", "token"),
    [
        (b"25  1,4 0", "number", 2, "1,4"),
        (b"25 9007199254740993 0", "number", 2, "9007199254740993"),
        (b"25 0 1e-324", "number", 3, "1e-324"),
        (b"25 0 1e340", "number", 3, "1e340"),
        (b"25 0 1_000", "number", 3, "1_000"),
        (b"25 0 1\x0b", "number", 3, "1\x0b"),
        (b"25 123 0", "format", 1, "25 123"),
        (b"23.5 8 0", "domain", 1, "23.5"),
    ],
)
def test_nonstandard_late_row_keeps_diagnostics(
    line: bytes, code: str, column: int, token: str
) -> None:
    src = MeasurementSource("late.frd", _PREFIX + b"\n" + line)
    preview = preview_measurement(src, ImportSettings())
    with pytest.raises(MeasurementImportError) as caught:
        import_measurement(src, preview.settings)
    d = caught.value.diagnostic
    assert (d.code, d.line, d.column, d.token) == (code, 7, column, token)


def test_one_spatial_graph_traversal_per_circuit() -> None:
    project = fixture(2, FRONT)
    owner = WorkspaceSimulation()
    with patch.object(summation, "driven_branches", wraps=driven_branches) as graph:
        for active in (project, changed(project, 0.002), project):
            owner.refresh(active)
            graph.reset_mock()
            snapshot = owner.spatial(active, BOTH)
            assert values(snapshot, FRONT[-1]).size > 0
            graph.assert_called_once()
            assert owner.spatial(active, BOTH) is snapshot
            graph.assert_called_once()


def test_reused_filenames_keep_captured_series_separate(tmp_path: Path) -> None:
    session = ProjectSession()
    drivers = [session.add_driver() for _ in range(3)]
    expected: list[dict[str, bytes]] = []
    for index, uid in enumerate(drivers):
        originals = {}
        for angle in range(0, 180, 15):
            path = tmp_path / f"Série_{angle}.frd"
            content = "".join(
                f"{hz}.5  {index + 80}.2  {angle}.1\n" for hz in range(20, 84)
            ).encode()
            path.write_bytes(content)
            originals[path.name] = content
        expected.append(originals)
        plan = ImportPlan(
            session.measurement_target(uid),
            Group.HORIZONTAL,
            [tmp_path / name for name in originals],
        )
        assert plan.ready
        for name in originals:
            (tmp_path / name).write_bytes(b"changed after preview")
        session.import_measurements(plan)
    for index, uid in enumerate(drivers):
        series = session.project.get_driver(uid).definition.acoustic_measurements
        assert {m.angle_deg for m in series} == set(range(0, 180, 15))
        for m in series:
            assert m.metadata is not None and m.metadata.origin is not None
            origin = m.metadata.origin
            assert origin.content == expected[index][origin.filename]
            np.testing.assert_array_equal(m.spl_db, index + 80.2)
