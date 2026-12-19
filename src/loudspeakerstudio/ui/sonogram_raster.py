"""Bounded, device-independent image preparation. No Qt objects on the worker."""

from dataclasses import dataclass
from math import ceil, log10

import numpy as np
from numpy.typing import NDArray

from loudspeakerstudio.simulation.sonogram import Sonogram
from loudspeakerstudio.simulation.spatial import Real

SPANS = (15, 20, 25, 30, 40, 50, 60)
INTERVALS = (3, 6, 10)
CLASSIC = (
    "180B65",
    "173CA5",
    "0084DC",
    "00D8CC",
    "36DC67",
    "D4E92C",
    "FFC21C",
    "F55C0E",
    "B40924",
)


@dataclass(frozen=True)
class Options:
    normalized: bool = True
    classic: bool = False
    span: int = 30
    relative_top: int = 0
    raw_top: int = 100
    interpolate: bool = True
    contours: bool = False
    interval: int = 6

    def __post_init__(self) -> None:
        if (
            any(
                type(x) is not bool
                for x in (
                    self.normalized,
                    self.classic,
                    self.interpolate,
                    self.contours,
                )
            )
            or any(
                type(x) is not int
                for x in (self.span, self.relative_top, self.raw_top, self.interval)
            )
            or self.span not in SPANS
            or self.interval not in INTERVALS
            or not -150 <= self.relative_top <= 150
            or not -150 <= self.raw_top <= 150
        ):
            raise ValueError("Invalid sonogram preferences")

    @property
    def top(self) -> int:
        return self.relative_top if self.normalized else self.raw_top


@dataclass(frozen=True, slots=True)
class Raster:
    rgba: NDArray[np.uint8]
    segments: Real
    left: float
    right: float


def isobars(
    z: Real,
    levels: range,
    *,
    bands: Real | None = None,
    reuse: dict[int, Real] | None = None,
) -> Real:
    """March only finite cells. At a saddle keep the high corners separate."""
    if reuse is None:
        reuse = {}
    missing = [level for level in levels if level not in reuse]
    if not missing:
        return (
            np.concatenate([reuse[level] for level in levels])
            if levels
            else np.empty((0, 2))
        )
    a, b, c, d = z[:-1, :-1], z[:-1, 1:], z[1:, 1:], z[1:, :-1]
    low = np.minimum(np.minimum(a, b), np.minimum(c, d))
    high = np.maximum(np.maximum(a, b), np.maximum(c, d))
    valid = np.isfinite(low) & np.isfinite(high)
    if bands is not None:
        valid &= (bands[:-1] == bands[1:])[:, None]
    for level in missing:
        indices = np.flatnonzero(valid & (low < level) & (high >= level))
        y, x = np.divmod(indices, low.shape[1])
        if not len(x):
            reuse[level] = np.empty((0, 2))
            continue
        corners = np.stack([q[y, x] for q in (a, b, c, d)], axis=1)
        # Rotate alternating cells so edges 0 and 1 enclose the high corner.
        flip = (
            (corners[:, 0] >= level)
            & (corners[:, 2] >= level)
            & (corners[:, 1] < level)
            & (corners[:, 3] < level)
        )
        above = corners >= level
        cell, edge = np.nonzero(above != np.roll(above, -1, axis=1))
        offset = flip[cell]
        edge = (edge + offset) % 4
        start = corners[cell, edge]
        t = (level - start) / (corners[cell, (edge + 1) % 4] - start)
        dx = np.choose(edge, (t, 1.0, 1 - t, 0.0))
        dy = np.choose(edge, (0.0, t, 1.0, 1 - t))
        reuse[level] = np.column_stack((x[cell] + dx, y[cell] + dy))
    return np.concatenate([reuse[level] for level in levels])


def colors(z: Real, options: Options, palette: NDArray[np.uint8]) -> NDArray[np.uint8]:
    """Clip exclusively for color lookup. Missing cells stay transparent."""
    # Index a packed RGBA word instead of copying four channels per pixel.
    index = np.clip(z, options.top - options.span, options.top)
    index -= options.top - options.span
    index *= 255 / options.span
    index[np.isnan(index)] = 256
    lut = np.append(palette.view(np.uint32), np.uint32(0))
    return lut[np.rint(index).astype(np.intp)].view(np.uint8).reshape(*z.shape, 4)


type Key = tuple[Sonogram, Options]


@dataclass(slots=True)
class Samples:
    """A single worker populates one original level grid per active field and mode."""

    raw: Real | None = None


type Grids = dict[tuple[Sonogram, bool], Samples]


def prepare(
    jobs: dict[Key, NDArray[np.uint8]], samples: Grids | None = None
) -> dict[Key, Raster]:
    """Share resampling among compatible active views in this publication."""
    if samples is None:
        samples = {}
    rasters = {}
    grids: dict[tuple[Sonogram, bool, bool], Real] = {}
    contours: dict[tuple[Sonogram, bool, bool], dict[int, Real]] = {}
    angles = np.arange(-180.0, 181.0)
    for key, palette in jobs.items():
        field, o = key
        left, right = map(log10, field.band)
        if left >= right:
            raise ValueError("No frequency span")
        raw = field, o.interpolate, False
        cache = samples.setdefault((field, o.interpolate), Samples())
        if cache.raw is None:
            hz = np.geomspace(*field.band, 960)
            cache.raw = field.levels(
                hz, angles, normalized=False, interpolate=o.interpolate
            )
        grids[raw] = cache.raw
        grid = field, o.interpolate, o.normalized
        if grid not in grids:
            grids[grid] = field.normalize(grids[raw], grids[raw][180])
        z = grids[grid]
        paths = np.empty((0, 2))
        if o.contours:
            bottom = o.top - o.span
            levels = range(
                ceil((bottom + 1) / o.interval) * o.interval, o.top + 1, o.interval
            )
            bands = None
            if o.interpolate:
                # A failed sub-degree direction may lie between two finite rows.
                gaps = [a for a in field.angles if a not in field.rows]
                if gaps:
                    bands = np.searchsorted(gaps, angles).astype(float)
            else:
                bands = np.array(
                    [
                        p.lower if (p := field.support(float(x), False)) else np.nan
                        for x in angles
                    ]
                )
            paths = isobars(z, levels, bands=bands, reuse=contours.setdefault(grid, {}))
        rasters[key] = Raster(colors(z, o, palette), paths, left, right)
    return rasters
