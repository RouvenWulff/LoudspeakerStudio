"""Adaptive engineering grids for interactive logarithmic frequency views."""

from collections.abc import Iterable
from decimal import Decimal
from functools import lru_cache
from math import ceil, floor, log10

import pyqtgraph as pg  # type: ignore[import-untyped]
from PySide6.QtCore import QPointF
from PySide6.QtGui import QFont, QFontMetricsF, QPainter, QPainterPath, QPen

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
    bounds: Limits, positions: list[float], available: int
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

    # Do not label different limits identically on narrow custom ranges.
    for precision in (6, 9, 12, 15, 17):
        result = [(pos, f"{pos:.{precision}g}") for pos in [low, *labels, high]]
        if len({text for _, text in result}) == len(result):
            break
    return result


def _boundary(hz: float, first: bool) -> str:
    """Format the actual limit, avoiding a round trip through log10."""
    kilo = hz >= 1000
    value = Decimal(str(hz))
    if kilo:
        value = value.scaleb(-3)
    text = format(value, "f" if -4 <= value.adjusted() < 12 else "g")
    if "." in text and "e" not in text:
        text = text.rstrip("0").rstrip(".")
    if first:
        return text + (" kHz" if kilo else " Hz")
    return text + ("k" if kilo else "")


def _offset(metrics: QFontMetricsF, label: str, overhang: float) -> float:
    # Center the number alone on its tick. Long limits extend into the plot.
    return min(metrics.horizontalAdvance(label.split()[0]) / 2, overhang - 2)


def frequency_labels(
    hz: Limits,
    positions: list[float],
    width: float,
    fonts: Iterable[QFont],
) -> list[tuple[float, str]]:
    """Reserve both limits, then fit major labels independently of grid lines."""
    low, high = map(log10, hz)
    first, last = _boundary(hz[0], True), _boundary(hz[1], False)
    metrics = [QFontMetricsF(font) for font in fonts]

    def inside(label: str) -> float:
        return max(
            m.horizontalAdvance(label)
            - _offset(m, label, m.horizontalAdvance("20k") / 2 + 4)
            for m in metrics
        )

    result = [(low, first)]
    edge = inside(first) + 6
    end = width - inside(last) - 6
    for pos in positions:
        x = (pos - low) / (high - low) * width
        if not edge < x < end:
            continue
        # The grid contains only 1, 2 and 5 times powers of ten.
        exponent = floor(pos)
        factor = round(10 ** (pos - exponent))
        value = Decimal(factor).scaleb(exponent)
        text = (
            f"{value.scaleb(-3):f}k"
            if 3 <= exponent < 6
            else format(value, "f" if -4 <= exponent < 6 else "g")
        )
        radius = max(m.horizontalAdvance(text) for m in metrics) / 2
        if edge <= x - radius and x + radius <= end:
            result.append((pos, text))
            edge = x + radius + 6
    result.append((high, last))
    return result


class OrdinateAxis(pg.AxisItem):  # type: ignore[misc]
    """Keep vertical-scale tick marks on the same row with or without PlotCache."""

    def drawPicture(
        self,
        painter: QPainter,
        axis: object,
        ticks: list[tuple[QPen, QPointF, QPointF]],
        texts: object,
    ) -> None:
        # A local y just below an integer can round up when the header offset
        # is added. Stabilize only paint coordinates, as for the grid paths.
        for _, start, end in ticks:
            y = round(start.y(), 10)
            start.setY(y)
            end.setY(y)
        super().drawPicture(painter, axis, ticks, texts)


class FrequencyAxis(pg.AxisItem):  # type: ignore[misc]
    """Use one text row and keep both boundary labels inside the chart."""

    def __init__(self) -> None:
        super().__init__("bottom")
        self.labels: list[tuple[float, str]] = []
        # PyQtGraph centers the entire string and omits overhanging labels.
        # Let it draw the line and ticks, and place the labels in the same picture.
        self.setStyle(showValues=False)

    def configure(self, font: QFont, overhang: int) -> None:
        self.setStyle(tickFont=font, hideOverlappingLabels=overhang)
        # Leave clearance below the lowest ordinate and its descending glyphs.
        metrics = QFontMetricsF(font)
        gap = ceil(metrics.height() / 3)
        self.baseline = gap + metrics.ascent()
        self.setHeight(ceil(metrics.height()) + gap + 2)

    def set_labels(self, labels: list[tuple[float, str]]) -> None:
        if labels != self.labels:
            self.labels = labels
            self.setTicks([labels])

    def label_spans(self) -> list[tuple[float, float, str]]:
        """Return the painted left edge, width and text for each logarithmic tick."""
        if not self.labels or self.width() <= 0:
            return []
        metrics = QFontMetricsF(self.style["tickFont"])
        overhang = self.style["hideOverlappingLabels"]
        low, first = self.labels[0]
        high, last = self.labels[-1]
        left = -_offset(metrics, first, overhang)
        right = self.width() + _offset(metrics, last, overhang)
        start = metrics.horizontalAdvance(first)
        stop = metrics.horizontalAdvance(last)
        # Only unusually long, close endpoints need horizontal compression.
        scale = max(0.0, min(1.0, (right - left - 6) / (start + stop)))
        spans = [(left, start * scale, first)]
        for pos, text in self.labels[1:-1]:
            x = self.width() * (pos - low) / (high - low)
            width = metrics.horizontalAdvance(text)
            spans.append((x - width / 2, width, text))
        spans.append((right - stop * scale, stop * scale, last))
        return spans

    def drawPicture(
        self, painter: QPainter, axis: object, ticks: object, texts: object
    ) -> None:
        super().drawPicture(painter, axis, ticks, texts)
        metrics = QFontMetricsF(self.style["tickFont"])
        for x, width, text in self.label_spans():
            painter.save()
            painter.translate(x, self.baseline)
            painter.scale(width / metrics.horizontalAdvance(text), 1)
            painter.drawText(QPointF(0, 0), text)
            painter.restore()
