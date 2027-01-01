"""Mouse-transparent annotations in logical pixels, outside the plot layout."""

from dataclasses import dataclass
from math import isfinite, isnan, log10
from typing import TYPE_CHECKING

import numpy as np
import pyqtgraph as pg  # type: ignore[import-untyped]
from numpy.typing import NDArray
from PySide6.QtCore import (
    QByteArray,
    QDataStream,
    QIODevice,
    QLocale,
    QPointF,
    QRectF,
    Qt,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QImage,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
)
from PySide6.QtWidgets import QWidget

from .appearance import DARK
from .curve_highlight import CurveHighlight
from .tolerance_peak import caption, label_rect

if TYPE_CHECKING:
    from .interactive_diagram import InteractiveDiagram


def extrema_indices(
    values: NDArray[np.float64], valid: NDArray[np.intp]
) -> tuple[int, int]:
    """First measured or calculated sample attaining each supported extreme."""
    subset = values[valid]
    return int(valid[np.argmin(subset)]), int(valid[np.argmax(subset)])


def _regional(locale: QLocale | None = None) -> QLocale:
    """Use regional punctuation without changing application or input defaults."""
    regional = QLocale.system() if locale is None else QLocale(locale)
    regional.setNumberOptions(
        regional.numberOptions() & ~QLocale.NumberOption.OmitGroupSeparator
    )
    return regional


def number(value: float, *, significant: int | None = None) -> str:
    """Use two fixed decimals for magnitudes and significant digits for angles."""
    if isnan(value):
        return "—"
    if not isfinite(value):
        return "∞" if value > 0 else "−∞"
    if significant is not None:
        return _regional().toString(float(value), "g", significant)
    return _regional().toString(float(value), "f", 2)


def frequency(hz: float, locale: QLocale | None = None) -> str:
    """Format display text only, independent of the UI language."""
    return _regional(locale).toString(float(hz), "f", 1) + " Hz"


def _free_label(
    mask: NDArray[np.uint8],
    bounds: QRectF,
    width: int,
    height: int,
    marker: QPointF | None,
    right: bool,
    *,
    guide: bool = False,
) -> QRectF:
    """Search clear rows near the marker or the preferred upper corner."""
    area = bounds.toRect()
    xmax, ymax = area.width() - width, area.height() - height
    if min(xmax, ymax) < 0:
        return QRectF()
    x = xmax if right else 0
    y = 0
    if marker is not None:
        x = max(0, min(xmax, round(marker.x() - area.left() - width / 2)))
        y = max(
            0, min(ymax, round(marker.y() - area.top() - height - (7 if guide else 12)))
        )
    region = mask[area.top() : area.bottom() + 1, area.left() : area.right() + 1]
    # A clear preferred rectangle is the unique zero-cost placement.
    if not region[y : y + height, x : x + width].any():
        return QRectF(area.left() + x, area.top() + y, width, height)
    if guide and marker is not None:
        below = round(marker.y() - area.top() + 6)
        if below <= ymax and not region[below : below + height, x : x + width].any():
            return QRectF(area.left() + x, area.top() + below, width, height)
    # One cumulative count per column makes each candidate row independent
    # of the number of samples in the plotted curves.
    rows = np.cumsum(region != 0, axis=0, dtype=np.int32)
    rows[height:] -= rows[:-height]
    best = QRectF()
    cost = float("inf")
    for row in sorted(range(ymax + 1), key=lambda j: abs(j - y)):
        if abs(row - y) >= cost:
            break
        counts = np.cumsum(rows[row + height - 1] != 0, dtype=np.int32)
        counts[width:] -= counts[:-width]
        free = np.flatnonzero(counts[width - 1 :] == 0)
        if not free.size:
            continue
        col = int(free[np.argmin(abs(free - x))])
        score = abs(row - y) + abs(col - x)
        if score < cost:
            cost = score
            best = QRectF(area.left() + col, area.top() + row, width, height)
    return best


def _place(
    bounds: QRectF, anchor: QPointF, width: int, height: int, occupied: list[QRectF]
) -> QRectF:
    """Try nearby quadrants first, then free corners for coincident points."""
    choices = []
    for x in (
        anchor.x() + 10,
        anchor.x() - width - 10,
        bounds.left(),
        bounds.right() - width,
    ):
        for y in (
            anchor.y() - height - 9,
            anchor.y() + 9,
            bounds.top(),
            bounds.bottom() - height,
            *(other.bottom() + 1 for other in occupied if other.width() > 14),
        ):
            rect = QRectF(
                max(bounds.left(), min(x, bounds.right() - width)),
                max(bounds.top(), min(y, bounds.bottom() - height)),
                width,
                height,
            )
            area = 0.0
            for other in occupied:
                overlap = other.intersected(rect)
                area += (
                    overlap.width()
                    * overlap.height()
                    * (5 if other.width() < 14 else 1)
                )
            distance = (rect.center() - anchor).manhattanLength()
            choices.append((area, distance, rect))
    # Retain the original collision scoring for horizontal placement only.
    rect = min(choices, key=lambda c: c[:2])[2]
    rect.moveTop(max(bounds.top(), anchor.y() - height - 9))
    return rect


@dataclass(frozen=True)
class Annotation:
    """One point, or a horizontal guide when no frequency is specified."""

    text: str
    hz: float | None
    value: float | None
    color: QColor
    exceeded: bool = False
    series: str = ""


class _ReservedPaths:
    """One bounded union of unchanged strokes, in logical overlay coordinates."""

    def __init__(self) -> None:
        self.previous: set[bytes] = set()
        self.stable: set[bytes] = set()
        self.mask = QImage()

    def draw(self, painter: QPainter, image: QImage, paths: list[QPainterPath]) -> None:
        # Only the solid, opaque, nine-pixel clearance strokes can be combined.
        # Include every transformed point, subpath and curve type. Qt path
        # equality alone is fuzzy and could incorrectly reuse a raster.
        if (
            len(paths) < 4
            or image.sizeInBytes() + sum(p.elementCount() for p in paths) * 24 > 2**21
        ):
            self.previous.clear()
            self.stable.clear()
            self.mask = QImage()
            for path in paths:
                painter.drawPath(path)
            return
        current = {}
        for path in paths:
            raw = QByteArray()
            stream = QDataStream(raw, QIODevice.OpenModeFlag.WriteOnly)
            stream << path
            current[bytes(raw.data())] = path
        common = self.previous.intersection(current)
        self.previous = set(current)
        if common != self.stable or self.mask.size() != image.size():
            self.stable = common
            self.mask = QImage(image.size(), image.format())
            self.mask.fill(0)
            with QPainter(self.mask) as static:
                static.setPen(painter.pen())
                for key in common:
                    static.drawPath(current[key])
        if common:
            painter.save()
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Lighten)
            painter.drawImage(0, 0, self.mask)
            painter.restore()
        for key in current.keys() - common:
            painter.drawPath(current[key])


class Overlay(QWidget):
    """Project cached values on each paint so resize cannot displace markers."""

    def __init__(self, diagram: "InteractiveDiagram") -> None:
        super().__init__(diagram)
        self.diagram = diagram
        self.highlight = CurveHighlight(diagram)
        self._reserved = _ReservedPaths()
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.theme = DARK
        self.annotations: list[Annotation] = []
        self.extrema: list[tuple[str, float, float, QColor]] = []
        self._layout_key: tuple[object, ...] | None = None
        self.labels: list[tuple[str, QRectF, QPointF | None]] = []
        self.hz: float | None = None
        self.dot: tuple[float, QColor] | None = None
        self.text = ""
        self.tip_color: QColor | None = None
        self.pointer = (0.0, 0.0)
        self.panel = QRectF()
        diagram.view.sigResized.connect(self.update)

    def clear_cursor(self) -> None:
        self.set_cursor(None, None)

    def set_cursor(
        self,
        hz: float | None,
        dot: tuple[float, QColor] | None,
        pointer: tuple[float, float] = (0.0, 0.0),
        text: str = "",
        color: QColor | None = None,
        item: pg.PlotDataItem | None = None,
    ) -> None:
        """Invalidate only when the projected marker or the active tip changes."""
        if self.highlight.current is item and (hz, dot, pointer, text, color) == (
            self.hz,
            self.dot,
            self.pointer,
            self.text,
            self.tip_color,
        ):
            return
        self.highlight.current = item
        self.hz, self.dot, self.pointer, self.tip_color = hz, dot, pointer, color
        if self.text != text:
            self.text = text
            self.setAccessibleName(text)
        if not text:
            self.panel = QRectF()
        self.update()

    def point(self, x: float, y: float) -> QPointF:
        d = self.diagram
        return QPointF(d.plot.mapFromScene(d.view.mapViewToScene(QPointF(x, y))))

    def in_view(self, hz: float, value: float) -> bool:
        state = self.diagram.state
        return (
            state.frequency[0] <= hz <= state.frequency[1]
            and state.ordinate[0] <= value <= state.ordinate[1]
        )

    def invalidate_labels(self) -> None:
        self.labels.clear()
        self._layout_key = None
        self.update()

    def _layout_labels(
        self,
        bounds: QRectF,
        font: QFont,
        metrics: QFontMetrics,
        positions: list[QPointF | None],
        marks: list[Annotation],
        legend: QRectF,
    ) -> None:
        """Reserve the rendered traces once per plot change, never per mouse move."""
        key = (
            bounds,
            metrics.height(),
            metrics.horizontalAdvance("0"),
            tuple(positions),
            legend,
            tuple(m.text for m in marks),
        )
        if self._layout_key == key:
            return
        self._layout_key = key
        self.labels.clear()
        # Rasterize open paths without filling them. A wide pen reserves
        # clearance around segments, including the spaces in dashed phase.
        image = QImage(self.size(), QImage.Format.Format_Grayscale8)
        image.fill(0)
        with QPainter(image) as p:
            p.setPen(QPen(Qt.GlobalColor.white, 9))
            if not legend.isEmpty():
                p.fillRect(legend.adjusted(-4, -4, 4, 4), Qt.GlobalColor.white)
            strokes: list[QPainterPath] = []
            views = [self.diagram.view]
            if self.diagram.phase_overlay:
                views.append(self.diagram.phase_view)
            for view in views:
                for item in view.childGroup.childItems():
                    if not isinstance(item, pg.PlotDataItem) or not item.isVisible():
                        continue
                    if item.opts["pen"] is not None:
                        curve = item.curve
                        path = curve.sceneTransform().map(curve.getPath())
                        # Leave room between closely spaced horizontal limits.
                        if self.annotations and path.boundingRect().height() == 0:
                            p.strokePath(path, QPen(Qt.GlobalColor.white, 3))
                        else:
                            strokes.append(path)
                    if item.scatter.isVisible():
                        # Isolated samples and points-only plots have no line.
                        xs, ys = item.getData()
                        size = np.broadcast_to(item.opts["symbolSize"], xs.shape)
                        visible = np.isfinite(ys) & (size > 0)
                        transform = item.sceneTransform()
                        for x, y in zip(xs[visible], ys[visible], strict=True):
                            p.drawPoint(transform.map(QPointF(x, y)))
            self._reserved.draw(p, image, strokes)
            for pos, mark in zip(positions, marks, strict=True):
                if pos is not None and mark.hz is not None:
                    p.drawEllipse(pos, 3, 3)
        mask = np.frombuffer(image.bits(), dtype=np.uint8).reshape(
            image.height(), image.bytesPerLine()
        )
        grouped: dict[int, QRectF] = {}
        if (
            self.annotations
            and all(m.hz is not None for m in marks)
            and any(p is not None for p in positions)
        ):
            from .marker_rows import rows

            def blocked_area(r: QRectF) -> bool:
                q = r.toAlignedRect().intersected(image.rect())
                return bool(
                    mask[q.top() : q.bottom() + 1, q.left() : q.right() + 1].any()
                )

            if self.diagram.state.sensitivity and (point := positions[0]) is not None:
                text = marks[0].text
                rect = label_rect(point, bounds, text, font, legend, blocked_area)
                self.labels = [(text, rect, point)]
                return

            width = (
                max(
                    metrics.horizontalAdvance(line)
                    for m in marks
                    for line in m.text.splitlines()
                )
                + 16
            )
            height = max(len(m.text.splitlines()) for m in marks) * metrics.height() + 6
            boxes = rows(
                bounds.adjusted(3, 3, -3, -3),
                [p for p in positions if p is not None],
                width,
                height,
                blocked_area,
            )
            # Reserve the visible group first. On a partial zoom the
            # out-of-view notices may only use the remaining clear space.
            grouped = dict(
                zip(
                    (i for i, p in enumerate(positions) if p is not None),
                    boxes,
                    strict=True,
                )
            )
            if len(grouped) == len(marks):
                self.labels = [
                    (m.text, grouped[i], positions[i]) for i, m in enumerate(marks)
                ]
                return
            for r in boxes:
                if not r.isEmpty():
                    q = (
                        r.adjusted(-3, -3, 3, 3)
                        .toAlignedRect()
                        .intersected(image.rect())
                    )
                    mask[q.top() : q.bottom() + 1, q.left() : q.right() + 1] = 255
        # If one label consumes the only space for its neighbor, retry
        # with the other one first, then try opposite corners on narrow plots.
        orderings = [(tuple(range(len(marks))), False)]
        if self.extrema:
            orderings.extend([((1, 0), False), ((0, 1), True)])
        for order, corners in orderings:
            blocked = mask.copy()
            placed = []
            for index in order:
                mark = marks[index]
                pos = positions[index]
                text = mark.text
                if index in grouped:
                    placed.append((text, grouped[index], pos))
                    continue
                if pos is None:
                    text += "\nOutside view"
                lines = text.splitlines()
                width = max(map(metrics.horizontalAdvance, lines)) + (16)
                height = metrics.height() * len(lines) + 6
                right = index == 1
                if corners and pos is not None:
                    right = pos.x() > bounds.center().x()
                anchor = None if corners else pos
                if self.annotations and pos is not None and mark.hz is not None:
                    # Spread nearby roots on either side of the response knee.
                    side = 1 if index == 0 else -1
                    anchor = pos + QPointF(
                        side * (width / 2 + 12), height + 24 if index == 2 else 0
                    )
                box = QRectF()
                if self.annotations and anchor is not None:
                    # Search locally before scanning a potentially maximized plot.
                    nearby = bounds.intersected(
                        QRectF(
                            anchor.x() - width * 1.5,
                            anchor.y() - 3 * height,
                            width * 3,
                            5 * height,
                        )
                    )
                    box = _free_label(
                        blocked,
                        nearby,
                        width,
                        height,
                        anchor,
                        right,
                        guide=mark.hz is None,
                    )
                if box.isEmpty():
                    box = _free_label(
                        blocked,
                        bounds,
                        width,
                        height,
                        anchor,
                        right,
                        guide=mark.hz is None,
                    )
                if box.isEmpty() and mark.exceeded and " · " in text:
                    text = text.replace(" · ", "\n")
                    lines = text.splitlines()
                    width = max(map(metrics.horizontalAdvance, lines)) + 16
                    height = metrics.height() * len(lines) + 6
                    box = _free_label(
                        blocked, bounds, width, height, anchor, right, guide=True
                    )

                if not box.isEmpty():
                    reserved = (
                        box.adjusted(-3, -3, 3, 3).toRect().intersected(image.rect())
                    )
                    blocked[
                        reserved.top() : reserved.bottom() + 1,
                        reserved.left() : reserved.right() + 1,
                    ] = 255
                placed.append((text, box, pos))
            complete = all(not box.isEmpty() for _, box, _ in placed)
            if not self.labels or complete:
                self.labels = [placed[i] for i in order]
            if complete:
                break

    def paintEvent(self, event: QPaintEvent) -> None:
        if (
            not self.annotations
            and not self.extrema
            and self.hz is None
            and self.highlight.current is None
        ):
            return
        state = self.diagram.state
        left, right = state.log_frequency
        low, high = state.ordinate
        view = QRectF(self.point(left, high), self.point(right, low))
        bounds = view.intersected(QRectF(self.rect())).adjusted(2, 2, -2, -2)
        if bounds.width() < 40 or bounds.height() < 20:
            return
        with QPainter(self) as painter:
            self.highlight.paint(painter)
            if (
                not self.annotations
                and not self.extrema
                and self.hz is None
                and not self.text
            ):
                return
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            font = QFont(self.font())
            font.setPixelSize(max(10, round(self.fontMetrics().height() * 0.68)))
            painter.setFont(font)
            metrics = painter.fontMetrics()
            occupied: list[QRectF] = []

            def dot(pos: QPointF, color: QColor) -> None:
                painter.setPen(QPen(QColor(self.theme.canvas), 1.2))
                painter.setBrush(color)
                painter.drawEllipse(pos, 3.8, 3.8)
                occupied.append(QRectF(pos.x() - 5, pos.y() - 5, 10, 10))

            cursor_dot = None
            if self.hz is not None:
                x = log10(self.hz)
                guides = [(self.point(x, low), self.point(x, high))]
                ink = QColor(self.theme.muted)
                if state.angular:
                    if self.text:
                        guides.append(
                            (
                                self.point(left, self.pointer[1]),
                                self.point(right, self.pointer[1]),
                            )
                        )
                    # Keep the cursor visible over both bright colors and gaps.
                    painter.setPen(QPen(QColor(0, 0, 0, 110), 1))
                    for start, end in guides:
                        painter.drawLine(start, end)
                    ink = QColor(255, 255, 255, 215)
                painter.setPen(QPen(ink, 1, Qt.PenStyle.DashLine))
                for start, end in guides:
                    painter.drawLine(start, end)
                if self.dot:
                    cursor_dot = self.point(x, self.dot[0])
            marks = self.annotations or [
                Annotation(
                    f"{label}: {number(value)} Ω\n{frequency(hz)}", hz, value, color
                )
                for label, hz, value, color in self.extrema
            ]
            legend = QRectF()
            key = getattr(self.diagram, "plot_legend", None)
            if marks and key is not None and key.isVisible():
                legend = QRectF(key.geometry().translated(-self.pos()))
                occupied.append(legend)
            if self.annotations and self.highlight.layers:
                # The highest priority warning is first. Paint its stroke last.
                for mark in reversed(marks):
                    if mark.exceeded and mark.value is not None:
                        item = self.highlight.layers[0][0]
                        y = self.point(left, mark.value).y()
                        if item.isVisible() and y > view.top():
                            painter.save()
                            clip = QRectF(view)
                            clip.setBottom(min(y, view.bottom()))
                            painter.setClipRect(clip)
                            painter.setPen(QPen(mark.color, 2.1))
                            painter.setBrush(Qt.BrushStyle.NoBrush)
                            painter.drawPath(
                                item.curve.sceneTransform().map(item.curve.getPath())
                            )
                            painter.restore()
            positions: list[QPointF | None] = []
            for mark in marks:
                pos = None
                if mark.value is None:
                    positions.append(None)
                    continue
                if mark.hz is None:
                    y = self.point(left, mark.value).y()
                    if low <= mark.value <= high:
                        pos = QPointF(bounds.right() - 12, y)
                elif self.in_view(mark.hz, mark.value):
                    pos = self.point(log10(mark.hz), mark.value)
                    dot(pos, mark.color)
                positions.append(pos)
            if positions:
                self._layout_labels(bounds, font, metrics, positions, marks, legend)
            for (_, rect, pos), mark in zip(self.labels, marks, strict=True):
                color = mark.color
                if rect.isEmpty():
                    continue
                if pos is not None:
                    end = QPointF(
                        max(rect.left(), min(pos.x(), rect.right())),
                        max(rect.top(), min(pos.y(), rect.bottom())),
                    )
                    ink = QColor(color)
                    ink.setAlpha(155)
                    painter.setPen(QPen(ink, 1))
                    painter.drawLine(pos, end)
                occupied.append(rect.adjusted(-3, -3, 3, 3))
            for (text, rect, _), mark in zip(self.labels, marks, strict=True):
                if state.sensitivity:
                    caption(painter, rect, text, mark.color, self.theme)
                elif not rect.isEmpty():
                    self._draw(painter, text, rect, mark.color)
            if cursor_dot is not None and self.dot:
                dot(cursor_dot, self.dot[1])
            if self.text:
                mouse = (
                    self.point(*self.pointer)
                    if self.hz is not None
                    else QPointF(*self.pointer)
                )
                occupied.append(QRectF(mouse.x() - 7, mouse.y() - 7, 14, 14))
                self.panel = self._box(self.text, metrics, bounds, mouse, occupied)
                self._draw(painter, self.text, self.panel, self.tip_color)

    @staticmethod
    def _box(
        text: str,
        metrics: QFontMetrics,
        bounds: QRectF,
        anchor: QPointF,
        occupied: list[QRectF],
    ) -> QRectF:
        lines = text.splitlines()
        width = max(map(metrics.horizontalAdvance, lines)) + 15
        height = metrics.height() * len(lines) + 6
        return _place(
            bounds,
            anchor,
            min(width, int(bounds.width())),
            min(height, int(bounds.height())),
            occupied,
        )

    def _draw(
        self, painter: QPainter, text: str, rect: QRectF, color: QColor | None = None
    ) -> None:
        painter.setBrush(QColor(self.theme.header))
        painter.setPen(QPen(QColor(self.theme.border), 1))
        painter.drawRoundedRect(rect, 4, 4)
        painter.setPen(QColor(self.theme.text))
        lines = text.splitlines()
        step = (rect.height() - 4) / len(lines)
        if color is not None:
            # Keep text contrast independent of the selected curve hue.
            skip = step if len(lines) > 1 and text == self.text else 0.0
            painter.fillRect(
                QRectF(
                    rect.left() + 4, rect.top() + 3 + skip, 3, rect.height() - 6 - skip
                ),
                color,
            )
        metrics = painter.fontMetrics()
        for i, line in enumerate(lines):
            inset = (
                5
                if color is not None and (i or len(lines) == 1 or text != self.text)
                else 0
            )
            row = QRectF(
                rect.left() + 4 + inset,
                rect.top() + 2 + step * i,
                rect.width() - 8 - inset,
                step,
            )
            # Fit units and phase even when the right axis leaves little
            # horizontal room. Only long names may be elided.
            painter.save()
            width = metrics.horizontalAdvance(line)
            if (
                len(lines) > 1
                and (self.diagram.state.angular or " · " not in line)
                and width > row.width()
            ):
                font = painter.font()
                font.setStretch(max(1, int(99 * row.width() / width)))
                painter.setFont(font)
            short = painter.fontMetrics().elidedText(
                line, Qt.TextElideMode.ElideRight, int(row.width())
            )
            painter.drawText(
                row, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, short
            )
            painter.restore()
