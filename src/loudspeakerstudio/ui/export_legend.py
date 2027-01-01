"""Plan legend geometry in final document coordinates, independently of live views."""

from dataclasses import dataclass
from math import sqrt

import numpy as np
from numpy.typing import NDArray
from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QColor, QFontMetricsF, QPainter

from .appearance import Theme
from .diagram_legend import CORNERS, Entry, aligned
from .diagram_view import Samples
from .export_output import wrap

AUTO = "Automatic"
OUTSIDE = "Outside — Below Diagram"
POSITIONS = (AUTO, *(f"Inside — {name}" for name in CORNERS), OUTSIDE)
# Prefer corners, then the edge centers and finally the center.
ANCHORS = (
    *CORNERS.values(),
    (0.5, 0.0),
    (0.5, 1.0),
    (0.0, 0.5),
    (1.0, 0.5),
    (0.5, 0.5),
)


@dataclass(frozen=True)
class Stroke:
    key: Entry
    x: Samples
    y: Samples
    edges: NDArray[np.bool_]
    dots: NDArray[np.intp]

    def crosses(self, rect: QRectF, clip: QRectF) -> bool:
        """Segment/box separating axes. A crossing needs no vertex in the box."""
        pad = self.key.width / 2 + 1.5
        if self.dots.size:
            for i in self.dots:
                point = QPointF(self.x[i], self.y[i])
                if clip.adjusted(-2, -2, 2, 2).contains(point) and rect.adjusted(
                    -pad - 2, -pad - 2, pad + 2, pad + 2
                ).contains(point):
                    return True
        box = clip.intersected(rect.adjusted(-pad, -pad, pad, pad))
        if box.isEmpty():
            return False
        x, y = self.x, self.y
        # The x and y axes reject segments wholly outside either interval.
        hits = (
            self.edges[:-1]
            & (np.minimum(x[:-1], x[1:]) <= box.right())
            & (np.maximum(x[:-1], x[1:]) >= box.left())
            & (np.minimum(y[:-1], y[1:]) <= box.bottom())
            & (np.maximum(y[:-1], y[1:]) >= box.top())
        )
        idx = np.flatnonzero(hits)
        if not idx.size:
            return False
        # On the normal of the segment, compare the distance to the center
        # with the support radius of the rectangle along that same normal.
        dx = x[idx + 1] - x[idx]
        dy = y[idx + 1] - y[idx]
        center = box.center()
        distance = np.abs((x[idx] - center.x()) * dy - (y[idx] - center.y()) * dx)
        radius = (box.width() * np.abs(dy) + box.height() * np.abs(dx)) / 2
        return bool(np.any(distance <= radius))


@dataclass(frozen=True)
class Legend:
    rect: QRectF
    columns: int
    cell_width: float
    row_heights: tuple[float, ...]
    labels: tuple[list[str], ...]
    scale: float = 1.0
    outside: bool = False

    def page_scale(self, target: QRectF) -> float:
        """Reserve the minimum chart height and side margins on a fixed page."""
        return min(
            target.width() / (self.rect.width() + 8),
            target.height() / (165 + self.rect.height() + 4),
        )

    def draw(self, p: QPainter, theme: Theme, lines: tuple[Stroke, ...]) -> None:
        p.save()
        p.translate(self.rect.topLeft())
        p.scale(self.scale, self.scale)
        if not self.outside:
            bg = QColor(theme.canvas)
            bg.setAlpha(223)
            p.fillRect(
                QRectF(
                    0,
                    0,
                    self.rect.width() / self.scale,
                    self.rect.height() / self.scale,
                ),
                bg,
            )
        font = p.font()
        fm = QFontMetricsF(font)
        bold = p.font()
        bold.setBold(True)
        strong = QFontMetricsF(bold)
        fields = aligned(tuple(line.key for line in lines), strong)
        step = (strong if fields else fm).height() + 2
        y = 4.0
        for i, line in enumerate(lines):
            row, col = divmod(i, self.columns)
            if row and not col:
                y += self.row_heights[row - 1]
            x = 6 + col * self.cell_width
            component = line.key.component
            selected = component and component.selected
            if selected:
                line.key.highlight(
                    p, QRectF(x - 4, y, self.cell_width, self.row_heights[row])
                )
                p.setFont(bold)
            line.key.sample(p, x, y + step / 2, 26)
            p.setPen(QColor(theme.text))
            if fields and component and fields.width + 42 <= self.cell_width:
                fields.draw(
                    p, component, x + 31, y + fm.ascent(), strong if selected else fm
                )
            else:
                for j, text in enumerate(self.labels[i]):
                    p.drawText(QPointF(x + 31, y + fm.ascent() + j * step), text)
            if selected:
                p.setFont(font)
        p.restore()


def placement(
    lines: tuple[Stroke, ...],
    box: QRectF,
    fm: QFontMetricsF,
    position: str,
    width: float,
    page_area: QRectF | None = None,
    reserved: tuple[QRectF, ...] = (),
    *,
    obstacles: tuple[Stroke, ...] = (),
    max_fraction: float = 1,
) -> Legend:
    """Try natural-size arrangements first. Never move a forced corner."""
    inside = box.adjusted(6, 6, -6, -6)
    fields = aligned(tuple(line.key for line in lines), fm)
    if fields and fields.width + 42 <= width - 14:
        labels = tuple([line.key.text] for line in lines)
        cell = fields.width + 42
    else:
        labels = tuple(
            wrap(line.key.text, max(135.0, inside.width() * 0.6), fm) for line in lines
        )
        cell = (
            max(fm.horizontalAdvance(text) for block in labels for text in block) + 42
        )
    step = fm.height() + 2
    n = len(lines)

    def layout(cols: int, anchor: tuple[float, float] | None) -> Legend:
        heights = tuple(
            max(map(len, labels[i : i + cols])) * step for i in range(0, n, cols)
        )
        w = cell * cols + 6
        h = sum(heights) + 8
        if anchor is None:
            return Legend(
                QRectF((width - w) / 2, box.bottom() + 27, w, h),
                cols,
                cell,
                heights,
                labels,
                outside=True,
            )
        # A forced inside fallback for dense tolerance charts still needs
        # to leave room for the response itself.
        footprint = sqrt(inside.width() * inside.height() * max_fraction / (w * h))
        scale = min(1.0, inside.width() / w, inside.height() / h, footprint)
        w *= scale
        h *= scale
        x = inside.left() + (inside.width() - w) * anchor[0]
        y = inside.top() + (inside.height() - h) * anchor[1]
        return Legend(QRectF(x, y, w, h), cols, cell, heights, labels, scale)

    if position == AUTO:
        max_cols = min(n, int((inside.width() - 6) / cell))
        for anchor in ANCHORS:
            for cols in range(1, max_cols + 1):
                choice = layout(cols, anchor)
                if choice.scale < 1:
                    continue
                if any(choice.rect.intersects(rect) for rect in reserved):
                    continue
                if not any(
                    line.crosses(choice.rect, box) for line in (obstacles or lines)
                ):
                    return choice
    elif position != OUTSIDE:
        anchor = CORNERS[position.removeprefix("Inside — ")]
        return max(
            (layout(cols, anchor) for cols in range(1, n + 1)),
            key=lambda choice: (
                choice.scale,
                -choice.rect.height(),
                -choice.rect.width(),
            ),
        )
    cols = max(1, min(n, int((width - 14) / cell)))
    best = layout(cols, None)
    if page_area is not None:
        # A long stack can leave most of the printable width empty. Trade
        # rows for columns while that improves the final type size.
        for count in range(cols + 1, n + 1):
            if page_area.width() / (cell * count + 14) <= best.page_scale(page_area):
                break
            candidate = layout(count, None)
            if candidate.page_scale(page_area) > best.page_scale(page_area):
                best = candidate
    return best
