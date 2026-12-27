"""Place a group of solved crossings on one side of the response knee."""

from collections.abc import Callable

from PySide6.QtCore import QPointF, QRectF


def rows(
    bounds: QRectF,
    points: list[QPointF],
    width: float,
    height: float,
    blocked: Callable[[QRectF], bool],
) -> list[QRectF]:
    """Pack in frequency order. Prefer complete rows above, then below.

    Keep the largest clear subset if the viewport cannot hold every label.
    Missing boxes never remove the underlying samples or marker dots.
    """
    if not points or width > bounds.width() or height > bounds.height():
        return [QRectF() for _ in points]
    order = sorted(range(len(points)), key=lambda i: (points[i].x(), points[i].y()))
    best = [QRectF() for _ in points]
    score = 0
    pitch = width + 6
    cols = int((bounds.width() + 6) // pitch)
    center = sum(p.x() for p in points) / len(points)
    for above in (True, False):
        edge = (
            min(p.y() for p in points) - 10
            if above
            else max(p.y() for p in points) + 10
        )
        y = edge - height if above else edge
        step = (-1 if above else 1) * (height + 5)
        # Equal-width boxes with a minimum gap. Move a tight cluster as one
        # unit about its mean, without snapping it to the viewport grid.
        if len(points) <= cols:
            # Pool adjacent overlaps. Subtract the required pitch before
            # averaging so a change of frequency moves the row continuously.
            piles: list[tuple[float, int]] = []
            for j, i in enumerate(order):
                x = points[i].x() - width / 2 - j * pitch
                count = 1
                while piles and piles[-1][0] > x:
                    other, n = piles.pop()
                    x = (n * other + count * x) / (n + count)
                    count += n
                piles.append((x, count))
            right = bounds.right() - width - (len(order) - 1) * pitch
            origins = [
                min(right, max(bounds.left(), x)) for x, n in piles for _ in range(n)
            ]
            line_y = y
            while bounds.top() <= line_y and line_y + height <= bounds.bottom():
                line = [QRectF() for _ in points]
                for j, i in enumerate(order):
                    line[i] = QRectF(origins[j] + j * pitch, line_y, width, height)
                if not any(blocked(r) for r in line):
                    return line
                line_y += step
        slots: list[QRectF] = []
        while bounds.top() <= y and y + height <= bounds.bottom():
            start = min(
                max(bounds.left(), center - (cols * pitch - 6) / 2),
                bounds.right() - cols * pitch + 6,
            )
            candidates = [
                QRectF(start + i * pitch, y, width, height) for i in range(cols)
            ]
            clear = [r for r in candidates if not blocked(r)]
            count = min(len(clear), len(order) - len(slots))
            wanted = [points[i].x() for i in order[len(slots) : len(slots) + count]]
            for j, x in enumerate(wanted):
                end = len(clear) - (count - j) + 1
                nearest = min(range(end), key=lambda k: abs(clear[k].center().x() - x))
                slots.append(clear[nearest])
                clear = clear[nearest + 1 :]
            if len(slots) == len(points):
                break
            y += step
        if len(slots) > score:
            score = len(slots)
            best = [QRectF() for _ in points]
            for i, rect in zip(order, sorted(slots, key=lambda r: r.x())):
                best[i] = rect
            if score == len(points):
                return best
    return best
