"""Bounded, geometry-aware image preparation. No Qt objects on the worker."""

import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from math import ceil, log10
from typing import TYPE_CHECKING

import numpy as np
from numpy.typing import NDArray

from loudspeakerstudio.simulation.sonogram import Sonogram

if TYPE_CHECKING:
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
    segments: "Real"
    left: float
    right: float


def isobars(
    z: "Real",
    levels: range,
    *,
    bands: "Real | None" = None,
    breaks: list[tuple[slice, NDArray[np.intp]]] | None = None,
    reuse: "dict[int, Real] | None" = None,
) -> "Real":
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
    if breaks:
        for rows, columns in breaks:
            valid[rows, columns] = False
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


def colors(
    z: "Real", options: Options, palette: NDArray[np.uint8]
) -> NDArray[np.uint8]:
    """Clip exclusively for color lookup. Missing cells stay transparent."""
    # Index a packed RGBA word instead of copying four channels per pixel.
    index = np.clip(z, options.top - options.span, options.top)
    index -= options.top - options.span
    index *= 255 / options.span
    index[np.isnan(index)] = 256
    lut = np.append(palette.view(np.uint32), np.uint32(0))
    np.rint(index, out=index)
    return lut[index.astype(np.intp)].view(np.uint8).reshape(*z.shape, 4)


type Size = tuple[int, int]
BASE: Size = (960, 361)
type Key = tuple[Sonogram, Options, Size]


def resolution(
    field: Sonogram,
    width: float,
    height: float,
    ratio: float,
    log_frequency: tuple[float, float],
    angles: tuple[float, float],
) -> Size:
    """Choose nested full-field grids from physical pixels per decade and degree."""
    left, right = map(log10, field.band)
    columns = width * ratio * (right - left) / (log_frequency[1] - log_frequency[0])
    rows = height * ratio * 360 / (angles[1] - angles[0])
    # Subdivide existing intervals so the original grid remains represented.
    # Cap the cost even at extreme zoom or on very large displays.
    nx = 2 if columns > BASE[0] else 1
    ny = 3 if rows > 720 else 2 if rows > 360 else 1
    return (BASE[0] - 1) * nx + 1, (BASE[1] - 1) * ny + 1


@dataclass(slots=True)
class Samples:
    """A single worker populates one original level grid per active field and mode."""

    raw: "Real | None" = None


type GridKey = tuple[Sonogram, bool, Size]
type Grids = dict[GridKey, Samples]


def _null_breaks(
    field: Sonogram, options: Options, angles: "Real", width: int
) -> list[tuple[slice, NDArray[np.intp]]]:
    """Break contours even if a narrow spectral null falls between columns."""
    breaks = []
    for i, angle in enumerate(field.angles):
        source = field.rows.get(angle)
        if source is None:
            continue
        nulls = source.frequency_hz[np.isneginf(source.level_db)]
        if not nulls.size:
            continue
        # A null invalidates the adjacent frequency intervals. At the
        # reference angle this also affects every normalized direction.
        hz = np.geomspace(*field.band, width)
        columns = np.unique(np.searchsorted(hz, nulls).clip(1, width - 1) - 1)
        rows = slice(None)
        if angle != 0 or not options.normalized:
            lo = field.angles[max(0, i - 1)]
            hi = field.angles[min(len(field.angles) - 1, i + 1)]
            if not options.interpolate:
                lo, hi = (lo + angle) / 2, (hi + angle) / 2
            start = max(0, int(np.searchsorted(angles, lo, side="right")) - 1)
            rows = slice(start, int(np.searchsorted(angles, hi)))
        breaks.append((rows, columns))
    return breaks


def prepare(
    jobs: dict[Key, NDArray[np.uint8]], samples: Grids | None = None
) -> dict[Key, Raster]:
    """Share resampling among compatible active views in this publication."""
    if samples is None:
        samples = {}
    # Two independent, uncached planes dominate the large Retina layout.
    # Never split compatible views, contour work or difference fields.
    if len(jobs) == 2 and all(
        type(field) is Sonogram
        and options.interpolate
        and not options.contours
        and width * height >= 960 * 721
        for field, options, (width, height) in jobs
    ):
        first, second = jobs
        a = first[0], first[1].interpolate, first[2]
        b = second[0], second[1].interpolate, second[2]
        left = samples.setdefault(a, Samples())
        right = samples.setdefault(b, Samples())
        if left is not right and left.raw is None and right.raw is None:
            # One writer per sample and no shared scratch dictionaries.
            # Join before returning or propagating an error to the publisher.
            with ThreadPoolExecutor(max_workers=1, thread_name_prefix="raster") as pool:
                try:
                    pending = pool.submit(_prepare, {second: jobs[second]}, {b: right})
                except RuntimeError:
                    logging.warning(
                        "No extra raster worker, rendering serially", exc_info=True
                    )
                else:
                    try:
                        result = _prepare({first: jobs[first]}, {a: left})
                    except Exception:
                        if (error := pending.exception()) is not None:
                            logging.error("Second raster also failed", exc_info=error)
                        raise
                    result.update(pending.result())
                    return result
    return _prepare(jobs, samples)


def _prepare(jobs: dict[Key, NDArray[np.uint8]], samples: Grids) -> dict[Key, Raster]:
    rasters = {}
    normalized: dict[GridKey, Real] = {}
    contours: dict[tuple[GridKey, bool], dict[int, Real]] = {}
    for key, palette in jobs.items():
        field, o, size = key
        width, height = size
        angles = np.linspace(-180.0, 180.0, height)
        left, right = map(log10, field.band)
        if left >= right:
            raise ValueError("No frequency span")
        grid = field, o.interpolate, size
        cache = samples.setdefault(grid, Samples())
        if cache.raw is None:
            hz = np.geomspace(*field.band, width)
            cache.raw = field.levels(
                hz, angles, normalized=False, interpolate=o.interpolate
            )
        z = cache.raw
        if o.normalized:
            if grid not in normalized:
                normalized[grid] = field.normalize(z, z[height // 2])
            z = normalized[grid]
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
            paths = isobars(
                z,
                levels,
                bands=bands,
                breaks=_null_breaks(field, o, angles, width),
                reuse=contours.setdefault((grid, o.normalized), {}),
            )
        rasters[key] = Raster(colors(z, o, palette), paths, left, right)
    return rasters
