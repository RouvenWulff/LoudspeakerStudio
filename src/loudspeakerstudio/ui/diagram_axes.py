"""Adaptive engineering grids for interactive logarithmic frequency views."""

from collections.abc import Iterable
from functools import lru_cache
from math import ceil, floor, log10
from sys import float_info

from PySide6.QtGui import QFont, QFontMetricsF, QPainterPath

from .diagram_view import IMPEDANCE_LIMITS, LEVEL_LIMITS, WRAPPED_PHASE_LIMITS, Limits


@lru_cache(maxsize=16)
def ordinate_width(font: QFont, decimal: str, suffix: str = "") -> int:
    """Share a stable width for signed ordinates with one fractional digit."""
    metrics = QFontMetricsF(font)
    limits = (LEVEL_LIMITS, IMPEDANCE_LIMITS, WRAPPED_PHASE_LIMITS)
    low = min(pair[0] for pair in limits)
    high = max(pair[1] for pair in limits)
    # With proportional digits the widest number can be inside the range.
    whole = max(metrics.horizontalAdvance(str(i)) for i in range(low, high + 1))
    fraction = max(
        metrics.horizontalAdvance(f"{decimal}{i}{suffix}") for i in range(10)
    )
    return ceil(whole + fraction)


def tick_font(font: QFont, labels: list[tuple[float, str]], width: int) -> QFont:
    """Keep the point size and fit extra precision without moving the plot."""

    def fits(candidate: QFont) -> bool:
        metrics = QFontMetricsF(candidate)
        return all(metrics.horizontalAdvance(text) <= width for _, text in labels)

    if fits(font):
        return font
    # Font substitution can make the requested stretch differ from the
    # rendered width. Check the actual glyphs, including regional punctuation.
    result = QFont(font)
    low, high = 1, 100
    while high - low > 1:
        middle = (low + high) // 2
        result.setStretch(middle)
        if fits(result):
            low = middle
        else:
            high = middle
    result.setStretch(low)
    return result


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


def linear_grid(bounds: Limits, step: float = 5.0) -> tuple[list[float], list[float]]:
    low, high = bounds
    extent = high - low
    if extent < 2 * step or extent > 20 * step:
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


def frequency_labels(
    bounds: Limits,
    positions: list[float],
    width: float,
    fonts: Iterable[QFont],
) -> list[tuple[float, str]]:
    """Keep both endpoints and as many major labels as fit between them."""
    low, high = bounds
    # At most one candidate per logical pixel before measuring the glyphs.
    candidates = ticks(bounds, positions, max(1, int(width)), True)
    metrics = [QFontMetricsF(font) for font in fonts]

    def half(text: str) -> float:
        return max(m.horizontalAdvance(text) for m in metrics) / 2

    final = candidates[-1]
    result = candidates[:1]
    edge = half(result[0][1]) + 6
    end = width - half(final[1]) - 6
    for pos, text in candidates[1:-1]:
        x = (pos - low) / (high - low) * width
        radius = half(text)
        if edge <= x - radius and x + radius <= end:
            result.append((pos, text))
            edge = x + radius + 6
    result.append(final)
    return result
