"""Adaptive engineering grids for interactive logarithmic frequency views."""

from math import ceil, floor, log10
from sys import float_info

from PySide6.QtGui import QPainterPath

from .diagram_view import Limits


def frequency_grid(bounds: Limits) -> tuple[list[float], list[float]]:
    """Return log10 positions, without constructing powers outside float64."""
    low, high = bounds
    major: list[float] = []
    minor: list[float] = []
    stride = max(1, ceil((high - low) / 12))
    for decade in range(floor(low), floor(high) + 1, stride):
        for factor in range(1, 10):
            x = decade + log10(factor)
            if low <= x <= high:
                (major if factor in (1, 2, 5) else minor).append(x)
    return major, minor


def linear_grid(bounds: Limits) -> tuple[list[float], list[float]]:
    low, high = bounds
    extent = high - low
    step = 5.0
    if extent < 10 or extent > 100:
        base = 10.0 ** floor(log10(extent / 10))
        step = next(m * base for m in (1, 2, 5, 10, 20) if m * base >= extent / 10)
    indices = range(ceil(low / step - 0.5), floor(high / step) + 1)
    return (
        [i * step for i in indices if low <= i * step <= high],
        [(i + 0.5) * step for i in indices if low <= (i + 0.5) * step <= high],
    )


def grid_path(xs: list[float], ys: list[float], x: Limits, y: Limits) -> QPainterPath:
    path = QPainterPath()
    for pos in xs:
        path.moveTo(pos, y[0])
        path.lineTo(pos, y[1])
    for pos in ys:
        path.moveTo(x[0], pos)
        path.lineTo(x[1], pos)
    return path


def ticks(
    bounds: Limits, positions: list[float], available: int, log: bool = False
) -> list[tuple[float, str]]:
    """Space labels independently of grid lines, including narrow custom ranges."""
    low, high = bounds
    labels: list[float] = []
    for pos in positions:
        if (
            low < pos < high
            and pos - (labels[-1] if labels else low) >= (high - low) / available
            and high - pos >= (high - low) / available
        ):
            labels.append(pos)

    def format_tick(pos: float, precision: int) -> str:
        value = pos
        if log:
            value = float_info.max if pos >= log10(float_info.max) else 10.0**pos
            if 1000 <= value < 1e6:
                return f"{value / 1000:.{precision}g}k"
        return f"{value:.{precision}g}"

    # Do not label different limits identically on narrow custom ranges.
    for precision in (6, 9, 12, 15, 17):
        result = [(pos, format_tick(pos, precision)) for pos in [low, *labels, high]]
        if len({text for _, text in result}) == len(result):
            break
    return result
