"""Deterministic bounded search for witnesses of pointwise pressure extrema."""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from .tolerance import Complex, Real, stationary


@dataclass(frozen=True)
class Extremes:
    lower: Real
    upper: Real
    low_offsets: Real
    high_offsets: Real


def observed(levels: Real, offsets: Real) -> Extremes:
    """Retain the entire realizing parameter vector for each frequency."""
    # argmin along the non-contiguous dimension can copy the full
    # levels matrix. Limit the transpose scratch space to 64 columns.
    lo = np.empty(levels.shape[1], dtype=np.intp)
    hi = np.empty_like(lo)
    for start in range(0, levels.shape[1], 64):
        block = slice(start, start + 64)
        rows = np.ascontiguousarray(levels[:, block].T)
        lo[block] = rows.argmin(axis=1)
        hi[block] = rows.argmax(axis=1)
    f = np.arange(levels.shape[1])
    return Extremes(levels[lo, f], levels[hi, f], offsets[:, lo], offsets[:, hi])


def include(a: Extremes, b: Extremes) -> Extremes:
    low = b.lower < a.lower
    high = b.upper > a.upper
    return Extremes(
        np.where(low, b.lower, a.lower),
        np.where(high, b.upper, a.upper),
        np.where(low, b.low_offsets, a.low_offsets),
        np.where(high, b.high_offsets, a.high_offsets),
    )


def _seeds(n: int, budget: int) -> tuple[Real, Real]:
    """Enumerate affordable vertices, then stratify the open box independently."""
    rng = np.random.default_rng(81471)
    if 2**n <= budget:
        ids = np.arange(2**n)
        vertices = 2.0 * ((ids >> np.arange(n)[:, None]) & 1) - 1
    else:
        vertices = 2.0 * rng.integers(2, size=(n, budget)) - 1
        vertices[:, :2] = (-1, 1)
    count = min(budget, max(32, 16 * n))
    interior = np.empty((n, count))
    for row in interior:
        row[:] = 2 * ((rng.permutation(count) + rng.random(count)) / count) - 1
    unit = np.eye(n)
    return np.asarray(vertices, dtype=np.float64), np.concatenate(
        (interior, unit, -unit), axis=1
    )


def estimate(
    n: int,
    nominal: Real,
    pressure: Callable[[Real], Complex],
    levels: Callable[[Complex], Real],
    batch: int,
    budget: int,
    progress: Callable[[int, int], None],
    known: Extremes | None = None,
) -> Extremes:
    """Independent optimization paths for each frequency, direction and start.

    Trial coordinates are feasible by construction. A fit only proposes
    a coordinate. It can never supply an accepted level or an outer bound.
    """
    zeros = np.zeros((n, len(nominal)))
    best = Extremes(nominal, nominal, zeros, zeros)
    if not n:
        return best
    vertices, interior = _seeds(n, budget)
    sweeps = 1 if n == 1 else 6
    # Relative work units account for the simultaneous min/max paths and
    # three to five solves per coordinate. This is not a convergence test.
    weight = 32
    total = vertices.shape[1] + interior.shape[1] + n * sweeps * weight
    done = 0

    def scan(points: Real) -> Extremes:
        nonlocal done
        result = None
        for start in range(0, points.shape[1], batch):
            block = points[:, start : start + batch]
            current = observed(levels(pressure(block[:, :, None])), block)
            result = current if result is None else include(result, current)
            done += block.shape[1]
            progress(done, total)
        assert result is not None
        return result

    corners = scan(vertices)
    inside = scan(interior)
    best = include(include(best, corners), inside)
    starts = [
        corners.low_offsets,
        corners.high_offsets,
        inside.low_offsets,
        inside.high_offsets,
        zeros,
        zeros,
    ]
    if known is not None:
        best = include(best, known)
        starts.extend((known.low_offsets, known.high_offsets))
    # A vertex on the other side of a valley can be more promising after
    # optimizing just one coordinate. Include both mixed directions.
    if n > 1:
        starts.extend((corners.high_offsets, corners.low_offsets))
    x = np.stack(starts, axis=1)
    maximize = (np.arange(x.shape[1]) % 2 == 1)[:, None]
    score = levels(pressure(x))
    for sweep in range(sweeps):
        before = score.copy()
        order = range(n) if sweep % 2 == 0 else reversed(range(n))
        for axis in order:
            chosen = x[axis].copy()

            def consider(proposal: float | Real, value: Complex) -> None:
                candidate = levels(value)
                accept = np.where(maximize, candidate > score, candidate < score)
                np.copyto(chosen, proposal, where=accept)
                np.copyto(score, candidate, where=accept)

            frame = []
            for pos in (-1.0, 0.0, 1.0):
                x[axis] = pos
                y = pressure(x)
                consider(pos, y)
                frame.append(y)
            for root in stationary(*frame):
                x[axis] = root
                consider(root, pressure(x))
            x[axis] = chosen
            done += weight
            progress(done, total)
        if np.array_equal(before, score):
            break
    f = np.arange(len(nominal))
    low = score.argmin(axis=0)
    high = score.argmax(axis=0)
    optimized = Extremes(score[low, f], score[high, f], x[:, low, f], x[:, high, f])
    progress(total, total)
    return include(best, optimized)
