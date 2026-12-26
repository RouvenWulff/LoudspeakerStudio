"""Independent harmonic roots and bounds of the frequency-only overview."""

from dataclasses import replace
from math import sqrt

import numpy as np
import pytest

from loudspeakerstudio.models.ports import Ends, Port, Shape
from loudspeakerstudio.simulation.resonances import (
    cabinet_bands,
    duct_band,
    end_ratio,
    envelope,
    first_transverse,
)

ROUND = Port(diameter_m=0.068, length_m=0.158)


@pytest.mark.parametrize(
    ("ends", "expected"),
    [
        (Ends.FREE, (867.87389059766, 1776.21227466537, 2728.72303457533)),
        (Ends.MIXED, (846.24141052915, 1757.86198456839, 2721.10069481419)),
        (Ends.BAFFLED, (825.01396698784, 1739.07687726159, 2713.31991374503)),
    ],
)
def test_circular_phase(ends: Ends, expected: tuple[float, ...]) -> None:
    # Separate scalar Brent solution in Hz, Silva et al. table 1.
    port = replace(ROUND, ends=ends)
    branch = duct_band(port, 0.158, 20000)
    assert branch.hz == pytest.approx(expected, abs=1e-8, rel=0)
    assert duct_band(replace(port, count=3), 0.158, 20000) == branch
    assert duct_band(port, 0.158, 1500).hz == branch.hz[:1]
    assert not duct_band(port, 0.158, 500).hz
    assert branch.hz[1] > 2 * branch.hz[0]
    assert branch.hz[0] < 343.2 / 0.316
    # Similar geometry at half scale doubles every frequency.
    assert duct_band(
        replace(port, diameter_m=0.034, length_m=0.079), 0.079, 20000
    ).hz == pytest.approx(np.array(expected) * 2, abs=1e-8, rel=0)


def test_end_limits() -> None:
    assert first_transverse() == pytest.approx(1.84118378134, abs=1e-10)
    x = np.linspace(0, first_transverse(), 1025)
    for flange, eta in ((False, 0.6133), (True, 0.8216)):
        y = end_ratio(x, flange)
        assert y[0] == eta and np.all(y > 0) and np.all(np.diff(y) < 0)
        assert np.all(np.diff(x * y) > 0)
    for length in (0, -1, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            duct_band(ROUND, length, 2000)


def test_open_reference() -> None:
    slot = Port(shape=Shape.RECT, width_m=0.1, height_m=0.04, length_m=0.4)
    branch = duct_band(slot, 0.4, 10000)
    # Fourth longitudinal order at the first transverse cut-on is excluded.
    assert branch.hz == pytest.approx((429, 858, 1287), abs=1e-10)
    assert "Ideal" in branch.note
    assert duct_band(replace(slot, height_m=0.1, width_m=0.04), 0.4, 10000) == branch
    tube = replace(ROUND, ends=Ends.MANUAL, correction_m=0.02)
    assert duct_band(tube, 0.158, 2000).hz == pytest.approx([343.2 / 0.316], abs=1e-10)
    assert duct_band(tube, 0.158, 2000) == duct_band(
        replace(tube, correction_m=0.04), 0.158, 2000
    )
    with pytest.raises(ValueError):
        duct_band(Port(), 0.25, 1000)


def test_normalized_peaks() -> None:
    groups = {b.group: b.hz for b in cabinet_bands((0.3, 0.9, 0.45), 1200)}
    assert groups["Height"][2] == pytest.approx(groups["Width"][0])
    assert groups["Depth"][0] == pytest.approx(groups["Height"][1])
    assert groups["Tangential"][0] == pytest.approx(171.6 * sqrt(0.9**-2 + 0.45**-2))
    assert groups["Oblique"][0] == pytest.approx(
        171.6 * sqrt(0.9**-2 + 0.45**-2 + 0.3**-2)
    )
    roots = (190.0, 190.0, 190.2, 380.0, 570.0)
    f, m = envelope(roots, 140.0, 690.0)
    assert np.all(np.diff(f) > 0)
    np.testing.assert_array_equal(f[m == 1], np.unique(roots))
    # Direct complex transfer H(s)=s/(20s²+s+20) at normalized frequency.
    z = 1j * f[:, None] / np.array(roots)
    independent = np.max(np.abs(z / (20 * (1 + z * z) + z)), axis=1)
    np.testing.assert_allclose(m, independent, rtol=2e-14)
    assert np.all((0 < m) & (m <= 1))
    for bad in ((), (-1.0,), (0.0,), (float("nan"),)):
        with pytest.raises(ValueError):
            envelope(bad, 10.0, 200.0)
