"""Orthographic stock contours, cut faces and cutout picking."""

from decimal import Decimal
from typing import TYPE_CHECKING

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QPainter,
    QPainterPath,
    QPainterPathStroker,
    QPen,
)

from loudspeakerstudio.models.braces import Stock, patch
from loudspeakerstudio.models.partitions import VIEWS, tuple_cell

if TYPE_CHECKING:
    from .cabinet_canvas import Interactive


def normal(d: "Interactive") -> int:
    return abs(VIEWS[d.face][2]) - 1


def paths(
    d: "Interactive", stock: Stock
) -> tuple[QPainterPath, list[QPainterPath], bool]:
    """Only material at the mid-width section gets a hatch."""
    b = stock.brace
    u, v = b.plane
    plane = Decimal(str(d.cabinet.width or 0)) * 500
    section = not d.view and stock.bounds[0][0] <= plane < stock.bounds[0][1]
    result = QPainterPath()
    holes = []
    for block in stock.blocks:
        if section and not block[0][0] <= plane < block[0][1]:
            continue
        shape = QPainterPath()
        shape.addRect(d.rect_for(tuple_cell(block)))
        result = result.united(shape)
    for opening in stock.openings:
        path = QPainterPath()
        if normal(d) == b.axis:
            bounds = patch(patch(stock.bounds, u, opening.x), v, opening.y)
            r = float(opening.r) * d.scale
            path.addRoundedRect(d.rect_for(tuple_cell(bounds)), r, r)
        elif section:
            chord = opening.chord(u == 0, plane)
            if not chord:
                continue
            path.addRect(
                d.rect_for(tuple_cell(patch(stock.bounds, v if u == 0 else u, chord)))
            )
        else:
            continue
        result = result.subtracted(path)
        holes.append(path)
    return result, holes, section


def paint(
    d: "Interactive",
    p: QPainter,
    s: Stock,
    selected: bool,
    error: bool,
    preview: bool = False,
    hole: int = -1,
) -> None:
    path, holes, section = paths(d, s)
    ink = QColor(
        d.theme.accent if error else d.theme.symbol_accent if selected else d.theme.text
    )
    p.save()
    if not selected and not error and not section:
        ink.setAlpha(145)
    tint = QColor(ink)
    tint.setAlpha(50 if preview else 32)
    if selected or error:
        p.fillPath(path, tint)
    if section:
        p.fillPath(path, QColor(d.theme.header))
        p.fillPath(path, QBrush(ink, Qt.BrushStyle.BDiagPattern))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(
        QPen(
            ink,
            1.8 if selected else 1,
            Qt.PenStyle.SolidLine if section or preview else Qt.PenStyle.DashLine,
        )
    )
    p.drawPath(path)
    u, v = s.brace.plane
    if normal(d) == s.brace.axis:
        if selected and 0 <= hole < len(holes):
            p.setPen(QPen(ink, 2))
            p.drawPath(holes[hole])
        if s.brace.kind in ("Cross", "T"):
            # Seam lines at the shared lap, never two opaque bars.
            joint = s.blocks[0]
            p.setPen(QPen(ink, 1, Qt.PenStyle.DashLine))
            p.drawRect(d.rect_for(tuple_cell(patch(joint, v, s.blocks[1][v]))))
    elif not section:
        p.setPen(QPen(ink, 1, Qt.PenStyle.DashLine))
        for opening in s.openings:
            i, span = (v, opening.y) if normal(d) == u else (u, opening.x)
            p.drawRect(d.rect_for(tuple_cell(patch(s.bounds, i, span))))
    p.restore()


def hit(d: "Interactive", point: QPointF) -> tuple[Stock, int] | None:
    items = sorted(
        d.scene.assembly.stock.values(),
        key=lambda s: s.brace.id == d.scene.uid,
        reverse=True,
    )
    stroke = QPainterPathStroker()
    stroke.setWidth(5)
    for stock in items:
        path, holes, _ = paths(d, stock)
        if (
            stock.brace.id == d.scene.uid
            and normal(d) == stock.brace.axis
            and stock.brace.kind == "Shelf"
        ):
            for index, hole in enumerate(holes):
                if hole.contains(point):
                    return stock, index
        if path.contains(point) or stroke.createStroke(path).contains(point):
            return stock, -1
    return None
