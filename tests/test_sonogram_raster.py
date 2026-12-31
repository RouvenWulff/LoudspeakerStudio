"""Independent contour masks and exact color thresholds for dense sonograms."""

import numpy as np
import pytest
from test_sonogram import row

from loudspeakerstudio.simulation.sonogram import Difference, Sonogram
from loudspeakerstudio.ui.sonogram_raster import BASE, Options, colors, isobars, prepare

PALETTE = np.zeros((256, 4), dtype=np.uint8)
PALETTE[:, 0] = np.arange(256)
PALETTE[:, 3] = 255


def sweep(
    level: float,
    null: float | None = None,
    band: tuple[float, float] = (100.0, 1000.0),
) -> Sonogram:
    hz = [band[0], band[1]]
    axis = [80.0, 80.0]
    if null:
        hz[1:1] = [null - 0.01, null, null + 0.01]
        axis[1:1] = [80.0, -np.inf, 80.0]
    return Sonogram({0: row(0, axis, hz), 10: row(10, [level] * len(hz), hz)}, 10)


def crossings(field: Difference, column: int) -> int:
    key = field, Options(contours=True, relative_top=6), BASE
    segments = prepare({key: PALETTE})[key].segments.reshape(-1, 2, 2)
    x = segments[:, :, 0]
    return int(
        np.count_nonzero((x.min(axis=1) == column - 1) & (x.max(axis=1) == column))
    )


@pytest.mark.parametrize(
    "a,b,count", [(None, None, 2), (200.0, None, 0), (None, 200.0, 0)]
)
def test_unresolved_axis_null_in_either_difference_operand(
    a: float | None, b: float | None, count: int
) -> None:
    field = Difference(sweep(70.0, a), sweep(80.0, b))
    read = field.read(200.0, 6.0, normalized=True, interpolate=True)
    assert (read is None) == (count == 0)
    assert crossings(field, 289) == count


@pytest.mark.parametrize("swap", [False, True])
def test_difference_breaks_use_only_the_shared_band(swap: bool) -> None:
    narrow = sweep(70.0)

    def difference(null: float | None) -> Difference:
        wide = sweep(80.0, null, (50.0, 2000.0))
        return Difference(wide, narrow) if swap else Difference(narrow, wide)

    assert crossings(difference(None), 289) > 0
    assert crossings(difference(200.0), 289) == 0
    for null, column in [(75.0, 1), (1500.0, 959)]:
        expected = crossings(difference(None), column)
        assert expected > 0
        assert crossings(difference(null), column) == expected


@pytest.mark.parametrize("level,step", [(47.2148678488092, 5), (64.53948944893044, 6)])
def test_log_domain_rounding_at_color_and_contour_boundaries(
    level: float, step: int
) -> None:
    field = sweep(level)
    hz = np.geomspace(*field.band, 960)
    angles = np.arange(11.0)
    actual = field.levels(hz, angles, normalized=True, interpolate=True)
    # Compare against a separate scalar query on the same platform. The side
    # of each rounding boundary can depend on the platform math library.
    expected = np.vstack(
        [
            field.levels(hz, np.array([a]), normalized=True, interpolate=True)
            for a in angles
        ]
    )
    assert actual.tobytes() == expected.tobytes()
    for z in [actual, expected]:
        assert abs(z[step, 0] - (-30 + 205.5 * 30 / 255 if step == 5 else -6)) < 3e-14
    assert (
        colors(actual, Options(), PALETTE).tobytes()
        == colors(expected, Options(), PALETTE).tobytes()
    )
    assert (
        isobars(actual, range(-6, -5)).tobytes()
        == isobars(expected, range(-6, -5)).tobytes()
    )
