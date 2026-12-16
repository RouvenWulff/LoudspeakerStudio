"""Reference cases for simulation coordinates and required input coverage."""

import math
import subprocess
import sys
from sys import float_info

import numpy as np
import pytest
from numpy.testing import assert_allclose, assert_array_equal

from loudspeakerstudio.models import (
    AcousticMeasurement,
    ImpedanceMeasurement,
    MeasurementMetadata,
)
from loudspeakerstudio.simulation import (
    MAX_GRID_POINTS,
    CoverageLimit,
    common_frequency_coverage,
    frequency_grid,
)


def test_default_frequency_grid() -> None:
    grid = frequency_grid()
    assert grid.dtype == np.float64 and grid.shape == (958,)
    assert grid[0] == 20 and grid[-1] == 20000
    assert_array_equal(grid[::96], [20, 40, 80, 160, 320, 640, 1280, 2560, 5120, 10240])
    assert np.all(np.diff(grid) > 0)
    assert_allclose(grid[1:-1] / grid[:-2], 2 ** (1 / 96), rtol=8e-16, atol=0)
    assert 1 < grid[-1] / grid[-2] < 2 ** (1 / 96)
    assert_array_equal(grid, frequency_grid(), strict=True)


def test_configured_octaves_and_short_final_step() -> None:
    assert_array_equal(frequency_grid(30, 260, 1), [30, 60, 120, 240, 260])
    assert_allclose(
        frequency_grid(1, 4, 2),
        [1, math.sqrt(2), 2, math.sqrt(8), 4],
        rtol=3e-16,
        atol=0,
    )
    assert_array_equal(frequency_grid(123.25, 123.5, 12), [123.25, 123.5])
    # Endpoints one representable step either side of an octave are distinct.
    below = math.nextafter(2.0, 0)
    above = math.nextafter(2.0, math.inf)
    assert_array_equal(frequency_grid(1, below, 1), [1, below])
    assert_array_equal(frequency_grid(1, above, 1), [1, 2, above])


def test_last_regular_point_one_ulp_below_upper_limit() -> None:
    regular = frequency_grid(20, 40)[15]
    high = math.nextafter(float(regular), math.inf)
    grid = frequency_grid(20, high)
    assert grid[-2] == regular and grid[-1] == high


def test_extreme_grid_and_spacing_collapse() -> None:
    tiny = math.ulp(0.0)
    maximum = float_info.max
    with np.errstate(all="raise"):
        grid = frequency_grid(tiny, maximum, 1)
        assert grid[0] == tiny and grid[-1] == maximum
        assert np.all(np.isfinite(grid)) and np.all(grid[1:] > grid[:-1])
        assert grid[1074] == 1 and grid[-2] == 2.0**1023
        low = math.nextafter(maximum, 0)
        assert_array_equal(frequency_grid(low, maximum), [low, maximum])
        with pytest.raises(ValueError, match="distinguished"):
            frequency_grid(tiny, 8 * tiny, 96)


@pytest.mark.parametrize(
    ("low", "high"),
    [
        (0, 1),
        (-1, 1),
        (3, 3),
        (4, 2),
        (math.nan, 4),
        (1, math.inf),
        (1, -math.inf),
        (True, 2),
        (1, 2**53 + 1),
    ],
)
def test_bad_limits(low: float, high: float) -> None:
    with pytest.raises(ValueError):
        frequency_grid(low, high)


@pytest.mark.parametrize(
    "resolution", [0, -1, False, True, 0.5, 1.0, math.nan, math.inf, "96", 10**500]
)
def test_bad_resolution(resolution: object) -> None:
    with pytest.raises(ValueError, match="intervals_per_octave"):
        frequency_grid(intervals_per_octave=resolution)  # type: ignore[arg-type]


def test_resource_limit() -> None:
    with pytest.raises(ValueError, match=str(MAX_GRID_POINTS)):
        frequency_grid(1, 2, MAX_GRID_POINTS)
    with pytest.raises(ValueError, match=str(MAX_GRID_POINTS)):
        frequency_grid(1e-300, 1e300, 2**52)


def _record(*hz: float, name: str = "same.zma") -> ImpedanceMeasurement:
    return ImpedanceMeasurement(
        hz, [8] * len(hz), metadata=MeasurementMetadata(original_filename=name)
    )


def test_default_and_contained_requests() -> None:
    broad = _record(1, 30000)
    exact = _record(20, 20000)
    coverage = common_frequency_coverage([broad, exact, exact])
    assert (
        coverage.requested_hz == coverage.common_hz == coverage.actual_hz == (20, 20000)
    )
    assert coverage.status == "full" and not coverage.diagnostics
    assert_array_equal(coverage.grid(), frequency_grid())
    narrow = common_frequency_coverage([broad], 100, 200)
    assert narrow.common_hz == (1, 30000)
    assert narrow.status == "full" and narrow.actual_hz == (100, 200)
    assert_array_equal(narrow.grid(1), [100, 200])


def test_only_required_inputs_and_tied_boundaries() -> None:
    a = _record(10, 12000)
    b = _record(40, 30000)
    c = _record(40, 6000, name="c.zma")
    coverage = common_frequency_coverage([a, b])
    assert coverage.actual_hz == coverage.common_hz == (40, 12000)
    assert coverage.status == "partial"
    assert coverage.diagnostics == (
        CoverageLimit(0, "same.zma", "upper", 12000),
        CoverageLimit(1, "same.zma", "lower", 40),
    )
    limited = common_frequency_coverage([a, b, c], 25, 16000)
    assert limited.requested_hz == (25, 16000) and limited.actual_hz == (40, 6000)
    assert limited.diagnostics == (
        CoverageLimit(1, "same.zma", "lower", 40),
        CoverageLimit(2, "c.zma", "lower", 40),
        CoverageLimit(2, "c.zma", "upper", 6000),
    )
    for report in (coverage, limited):
        with pytest.raises(ValueError, match="allow_reduction"):
            report.grid()
        assert report.actual_hz is not None
        assert_array_equal(
            report.grid(allow_reduction=True), frequency_grid(*report.actual_hz)
        )


def test_disjoint_or_outside_request() -> None:
    a = _record(10, 100)
    b = _record(101, 500)
    disjoint = common_frequency_coverage([a, b])
    assert disjoint.common_hz is None and len(disjoint.diagnostics) == 2
    outside = common_frequency_coverage([a], 200, 300)
    assert outside.common_hz == (10, 100)
    for report in (disjoint, outside):
        assert report.status == "none" and report.actual_hz is None
        with pytest.raises(ValueError, match="No common"):
            report.grid(allow_reduction=True)


def test_single_coordinate_coverage() -> None:
    a = _record(10, 100)
    b = _record(100, 300)
    cases: list[list[ImpedanceMeasurement | AcousticMeasurement]] = [
        [a, b],
        [a, _record(100)],
        [b, AcousticMeasurement([100], [80])],
    ]
    for required in cases:
        report = common_frequency_coverage(required)
        assert report.status == "single" and report.actual_hz == (100, 100)
        with pytest.raises(ValueError, match="allow_reduction"):
            report.grid()
        assert_array_equal(report.grid(allow_reduction=True), [100.0], strict=True)


def test_invalid_coverage_inputs() -> None:
    with pytest.raises(ValueError, match="required"):
        common_frequency_coverage([])
    with pytest.raises(TypeError, match="measurement"):
        common_frequency_coverage([None])  # type: ignore[list-item]


def test_grid_and_interpolation_import_boundary() -> None:
    script = """
import sys
from loudspeakerstudio.models import ImpedanceMeasurement, Resistor
from loudspeakerstudio.simulation import (
    component_impedance, common_frequency_coverage, interpolate_impedance,
)
m=ImpedanceMeasurement([100,400],[3,5],[0,0])
grid=common_frequency_coverage([m]).grid(1,allow_reduction=True)
assert interpolate_impedance(m,grid)[1]==4
assert component_impedance(Resistor(reference="R",resistance_ohm=4),grid)[1]==4
print(*sys.modules,sep='\\n')
"""
    modules = subprocess.check_output(
        [sys.executable, "-I", "-c", script], text=True
    ).splitlines()
    assert not set(modules).intersection(
        {
            "PySide6",
            "PyQt6",
            "pyqtgraph",
            "sqlite3",
            "loudspeakerstudio.ui",
            "loudspeakerstudio.application",
            "loudspeakerstudio.io",
            "loudspeakerstudio.persistence",
        }
    )
