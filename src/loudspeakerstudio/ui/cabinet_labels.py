"""Position callouts share a small candidate set across cabinet projections."""

from PySide6.QtCore import QPointF, QRectF


def area(rect: QRectF) -> float:
    return max(0.0, rect.width()) * max(0.0, rect.height())


def place_label(
    start: QPointF,
    end: QPointF,
    text: QRectF,
    vertical: bool,
    viewport: QRectF,
    obstacles: list[QRectF],
    last: int | None,
) -> tuple[QRectF, int, QPointF]:
    """Prefer a clear label close to the witness line. Retain a stable drag slot."""
    direction = QPointF(1, 0) if vertical else QPointF(0, 1)
    gap = (text.width() if vertical else text.height()) / 2 + 4
    candidates: list[tuple[float, int, QRectF, QPointF]] = []
    near = [r for r in obstacles if viewport.intersects(r)]
    for level in (1, 2, 3):
        for fraction in (0.5, 0.32, 0.68, 0.18, 0.82, 0.08, 0.92):
            for side in (1, -1) if vertical else (-1, 1):
                slot = len(candidates)
                point = start + (end - start) * fraction
                rect = QRectF(text)
                rect.moveCenter(point + direction * (side * gap * level))
                clipped = rect.intersected(viewport)
                cost = 100 * (area(rect) - area(clipped))
                if not viewport.contains(rect):
                    rect.moveLeft(
                        max(
                            viewport.left(),
                            min(rect.left(), viewport.right() - rect.width()),
                        )
                    )
                    rect.moveTop(
                        max(
                            viewport.top(),
                            min(rect.top(), viewport.bottom() - rect.height()),
                        )
                    )
                cost += sum(
                    area(rect.intersected(r)) for r in near if r.intersects(rect)
                )
                candidates.append(
                    (
                        cost + slot * 0.25 - (10 if last == slot else 0),
                        slot,
                        rect,
                        point,
                    )
                )
    _, slot, rect, point = min(candidates, key=lambda v: v[0])
    return rect, slot, point
