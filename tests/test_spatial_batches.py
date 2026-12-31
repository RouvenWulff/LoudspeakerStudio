"""Verify dense filtering and cached spatial evidence against fresh scalar runs."""

from dataclasses import replace
from unittest.mock import patch

import numpy as np
import pytest
from test_live_spatial import ALL, BOTH, FRONT, H, changed, fixture, sample, system

from loudspeakerstudio.application.simulation import WorkspaceSimulation
from loudspeakerstudio.application.spatial import SpatialSnapshot
from loudspeakerstudio.models import HorizontalSymmetry, Project
from loudspeakerstudio.simulation.directional import Preparation
from loudspeakerstudio.simulation.spatial import energetic_average
from loudspeakerstudio.simulation.spinorama import SOUND_POWER_WEIGHTS


def _check(actual: SpatialSnapshot, project: Project) -> None:
    with patch.object(Preparation, "sum_exact", return_value=[]):
        fresh = WorkspaceSimulation().spatial(project, BOTH)
    assert actual.directions.keys() == fresh.directions.keys()
    for key, query in actual.directions.items():
        expected = fresh.directions[key]
        assert query.diagnostics == expected.diagnostics
        assert query.method == expected.method
        if query.spectrum is None:
            assert expected.spectrum is None
            continue
        assert expected.spectrum
        assert query.spectrum._db == expected.spectrum._db
        assert query._phase == expected._phase
        source = query.spectrum.source
        if source:
            other = expected.spectrum.source
            assert other
            assert source.conditions == other.conditions
            assert source.diagnostics == other.diagnostics
            assert source.references == other.references
            assert source.total and other.total
            assert source.total._values == other.total._values
            for component, path in source.individuals.items():
                ref = other.individuals[component]
                assert path._values == ref._values
                assert path._level == ref._level
                assert path.issues == ref.issues
                assert path.measurement is ref.measurement
    for name, result in actual.quality.items():
        reference = fresh.quality[name]
        assert result.available == reference.available
        assert result.origins == reference.origins
        if result.available:
            np.testing.assert_array_equal(
                result.curve.level_db, reference.curve.level_db
            )


@pytest.mark.parametrize("ways", [1, 2, 3, 4])
def test_new_transfer_reuses_only_recordings_and_coverage(ways: int) -> None:
    p = fixture(ways)
    owner = WorkspaceSimulation()
    first = owner.spatial(p, BOTH)
    layout = owner._spatial._layout
    rows = owner._spatial._prepared._rows.copy()
    assert layout and len(rows) == ways
    for index in range(2):
        q = changed(p, 0.00033 + 0.00005 * index)
        driver = q.drivers[0]
        settings = replace(
            driver.settings, level_adjustment_db=2.1, time_offset_s=-0.000123
        )
        q = q.update_driver(replace(driver, settings=settings))
        actual = owner.spatial(q, BOTH)
        assert owner._spatial._layout is layout
        assert all(
            owner._spatial._prepared._rows[k] is item for k, item in rows.items()
        )
        _check(actual, q)
    _check(first, p)
    power = first.quality["Sound Power"].curve.average
    assert power is not None
    original = energetic_average(
        SOUND_POWER_WEIGHTS, [r for r, _ in reversed(power.contributions)]
    )
    assert power._db == original._db
    assert power._correction == original._correction


def test_replan_after_scope_and_mirror_changes() -> None:
    p = fixture(2, FRONT)
    owner = WorkspaceSimulation()
    owner.directional_snapshot(p, BOTH, frozenset({H}))
    _check(owner.spatial(p, BOTH), p)
    for driver in p.drivers:
        settings = replace(
            driver.settings, horizontal_symmetry=HorizontalSymmetry.AUTOMATIC
        )
        p = p.update_driver(replace(driver, settings=settings))
        _check(owner.spatial(p, BOTH), p)


def test_one_extreme_recording_does_not_invalidate_other_directions() -> None:
    p = system([sample(d, 1e5 if i == 1 else 0) for i, d in enumerate(ALL)])
    owner = WorkspaceSimulation()
    actual = owner.spatial(p, BOTH)
    assert actual.directions[ALL[1].key].spectrum is None
    assert actual.directions[ALL[2].key].spectrum
    _check(actual, p)
