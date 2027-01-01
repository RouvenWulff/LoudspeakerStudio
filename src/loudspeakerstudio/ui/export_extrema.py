"""Sample-based curve annotations in final plot coordinates."""

from dataclasses import dataclass

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPen

from .appearance import Theme
from .diagram_view import DiagramView, Samples
from .export_legend import Stroke
from .inspection_overlay import extrema_indices, frequency, number
from .tolerance_peak import caption


@dataclass(frozen=True)
class Peak:
    name: str
    index: int
    hz: float
    ohm: float | None = None

    @property
    def text(self) -> str:
        if self.ohm is None:
            return self.name
        return f"{self.name}: {number(self.ohm)} Ω\n{frequency(self.hz)}"


def extrema(
    hz: Samples, values: Samples, state: DiagramView, minimum: bool, maximum: bool
) -> list[Peak]:
    """Filter only by frequency and validity, then check vertical visibility."""
    low, high = state.frequency
    valid = np.flatnonzero(
        (hz >= low) & (hz <= high) & np.isfinite(values) & (values >= 0)
    )
    if not valid.size or not (minimum or maximum):
        return []
    lo, hi = extrema_indices(values, valid)
    candidates = []
    if minimum:
        candidates.append(("Min", lo))
    if maximum:
        if minimum and values[lo] == values[hi]:
            candidates = [("Min/Max", lo)]
        elif (
            not minimum
            or number(values[lo]) != number(values[hi])
            or frequency(hz[lo]) != frequency(hz[hi])
        ):
            candidates.append(("Max", hi))
    return [
        Peak(name, i, float(hz[i]), float(values[i]))
        for name, i in candidates
        if state.ordinate[0] <= values[i] <= state.ordinate[1]
    ]


@dataclass(frozen=True)
class Annotation:
    peak: Peak
    point: QPointF
    rect: QRectF
    ink: QColor
    component: bool = False

    def endpoint(self) -> QPointF:
        r = self.rect
        return QPointF(
            max(r.left(), min(r.right(), self.point.x())),
            max(r.top(), min(r.bottom(), self.point.y())),
        )

    def reserved(self) -> tuple[QRectF, ...]:
        return self.rect.adjusted(-2, -2, 2, 2), QRectF(
            self.point, self.endpoint()
        ).normalized().adjusted(-5, -5, 5, 5)

    def draw(self, p: QPainter, theme: Theme) -> None:
        p.save()
        if self.component:
            if not self.rect.isEmpty():
                leader = QColor(self.ink)
                leader.setAlpha(155)
                p.setPen(QPen(leader, 1))
                p.drawLine(self.point, self.endpoint())
            p.setPen(QPen(QColor(theme.canvas), 1.2))
            p.setBrush(self.ink)
            p.drawEllipse(self.point, 3.8, 3.8)
            caption(p, self.rect, self.peak.text, self.ink, theme)
            p.restore()
            return
        p.setPen(QPen(self.ink, 1))
        p.drawLine(self.point, self.endpoint())
        p.setBrush(self.ink)
        p.drawEllipse(self.point, 3, 3)
        p.setPen(QPen(QColor(theme.muted), 0.75))
        p.setBrush(QColor(theme.canvas))
        p.drawRoundedRect(self.rect, 3, 3)
        p.setPen(QColor(theme.text))
        p.fillRect(
            QRectF(self.rect.x() + 3, self.rect.y() + 3, 3, self.rect.height() - 6),
            self.ink,
        )
        p.drawText(
            self.rect.adjusted(6, 0, 0, 0), Qt.AlignmentFlag.AlignCenter, self.peak.text
        )
        p.restore()


def annotate(
    peaks: list[Peak],
    main: Stroke,
    strokes: tuple[Stroke, ...],
    box: QRectF,
    fm: QFontMetricsF,
    legend: QRectF | None,
    reserved: tuple[QRectF, ...] = (),
) -> tuple[Annotation, ...]:
    """Prefer nearby clear labels, then the least crowded in-bounds option."""
    labels: list[Annotation] = []
    points = [QPointF(main.x[v.index], main.y[v.index]) for v in peaks]
    obstacles = [QRectF(p.x() - 5, p.y() - 5, 10, 10) for p in points]
    obstacles.extend(reserved)
    if legend is not None:
        obstacles.append(legend)
    for peak, point in zip(peaks, points, strict=True):
        w = max(fm.horizontalAdvance(s) for s in peak.text.splitlines()) + 12
        h = 2 * fm.height() + 8
        inside = box.adjusted(3, 3, -3, -3)
        if w > inside.width() or h > inside.height():
            continue
        best = None
        score = None
        for distance in (9, 25, 48):
            for dx, dy in (
                (1, -1),
                (-1, -1),
                (1, 1),
                (-1, 1),
                (1, 0),
                (-1, 0),
                (0, 1),
                (0, -1),
            ):
                x = point.x() + dx * (w / 2 + distance) - w / 2
                y = point.y() + dy * (h / 2 + distance) - h / 2
                rect = QRectF(
                    max(inside.left(), min(x, inside.right() - w)),
                    max(inside.top(), min(y, inside.bottom() - h)),
                    w,
                    h,
                )
                area = rect.adjusted(-2, -2, 2, 2)
                if any(area.intersects(o) for o in obstacles):
                    continue
                candidate = Annotation(peak, point, rect, main.key.color)
                leader = candidate.reserved()[1]
                crossings = sum(s.crosses(rect, box) for s in strokes)
                rank = (
                    sum(
                        leader.intersects(o) for o in obstacles if not o.contains(point)
                    ),
                    crossings,
                    distance,
                )
                if score is None or rank < score:
                    best, score = candidate, rank
            if score and score[:2] == (0, 0):
                break
        if best:
            labels.append(best)
            obstacles.extend(best.reserved())
    return tuple(labels)
