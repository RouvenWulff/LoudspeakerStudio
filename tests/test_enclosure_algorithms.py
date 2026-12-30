"""Independent boundaries for enclosure searches and face connectivity."""

from dataclasses import replace
from decimal import Decimal
from fractions import Fraction
from itertools import product
from math import inf, nextafter, sqrt, tau
from unittest.mock import patch

import numpy as np
import pytest
from test_closed_box import T

from loudspeakerstudio.models.partitions import connected, subtract
from loudspeakerstudio.simulation.bass_reflex import Network, Vent, network_for
from loudspeakerstudio.simulation.enclosure_grid import GRID
from loudspeakerstudio.simulation.modes import modes
from loudspeakerstudio.simulation.port_design import operating_point
from loudspeakerstudio.simulation.voice_coil import select_coil


def test_face_connectivity() -> None:
    # Every subset of a 2 × 2 × 2 voxel cube. One bit is one spatial axis.
    for mask in range(256):
        cells = [i for i in range(8) if mask & (1 << i)]
        pending = set(cells)
        todo = cells[:1]
        while todo:
            i = todo.pop()
            if i in pending:
                pending.remove(i)
                todo.extend([i ^ 1, i ^ 2, i ^ 4])
        pieces = [
            tuple(
                (Decimal(x), Decimal(x + 1))
                for x in ((i >> axis) & 1 for axis in range(3))
            )
            for i in cells
        ]
        assert connected(pieces) == (bool(cells) and not pending)


def test_partial_face_requires_positive_opening() -> None:
    zero, one, two = Decimal(0), Decimal(1), Decimal(2)
    span = (zero, one)
    cube = (span, span, span)
    half = Decimal("0.5")
    empty = ((one, two), (half, half), span)
    assert not connected([cube, empty])
    assert not connected([empty, cube])
    for lower in (one.next_minus(), one, one.next_plus()):
        neighbor = ((one, two), (lower, two), span)
        assert connected([cube, neighbor]) == (lower < one)
        assert connected([neighbor, cube]) == (lower < one)


def test_cutoff_inside_a_row_of_modes() -> None:
    # Exact rational squared frequencies. Twelve half waves on the longest
    # axis exceed every tested cutoff, independently of the production bound.
    lengths = (0.25, 0.4, 0.5)
    roots = []
    for order in product(range(13), repeat=3):
        if any(order):
            square = sum(
                (Fraction("171.6") * n / Fraction(str(length))) ** 2
                for n, length in zip(order, lengths, strict=True)
            )
            roots.append((sqrt(float(square)), order))
    boundary = next(f for f, order in roots if order == (2, 1, 4))
    for limit in (nextafter(boundary, 0), boundary, nextafter(boundary, inf)):
        expected = sorted((f, order) for f, order in roots if f <= limit)
        assert [(m.hz, m.order) for m in modes(lengths, limit)] == expected


def test_scalar_markers_are_local_to_each_network() -> None:
    ws = tau * 30
    first = network_for(
        Vent(35, 0.003, 1), ws, ws / 4, ws / (4 / 9), select_coil(T), 1.4, 0
    )
    other = replace(first, stiffness=first.stiffness * 1.4)
    # Compare every marker with the same search evaluating each point anew.
    with patch(
        "loudspeakerstudio.simulation.bass_reflex.lru_cache",
        return_value=lambda fn: fn,
    ):
        expected = first.markers(), other.markers()
    assert expected[0] != expected[1]
    assert (first.markers(), other.markers()) == expected
    assert first.markers() == expected[0]


@pytest.mark.parametrize(
    "tuning",
    [8.0, 10.0, float(GRID[120]), nextafter(float(GRID[120]), inf), 999.9],
)
def test_operating_point_includes_tuning_once(tuning: float) -> None:
    original = GRID.copy()
    with patch.object(
        Network, "evaluate", autospec=True, side_effect=Network.evaluate
    ) as run:
        operating_point(T, 50.0, 1, 1, 0.5, 0.035, Vent(tuning, 0.003, 1))
    expected = sorted({*np.geomspace(10, 1000, 1025), tuning})
    np.testing.assert_array_equal(run.call_args.args[1], expected)
    np.testing.assert_array_equal(GRID, original)
    assert not GRID.flags.writeable


def test_empty_cut_and_touching_surfaces() -> None:
    span = (Decimal(0), Decimal(2))
    bounds = (span, span, span)
    for start, end in [(1, 1), (2, 4), (-1, 0), (1, 0)]:
        cut = (span, (Decimal(start), Decimal(end)), span)
        assert subtract(bounds, cut) == [bounds]
        assert subtract(cut, bounds) == [cut]
    inside = Decimal(2).next_minus()
    cut = (span, (inside, Decimal(3)), span)
    assert subtract(bounds, cut) == [(span, (Decimal(0), inside), span)]
