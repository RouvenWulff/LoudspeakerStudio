"""A separate camera for the resolved brace. Shared native and vector drawing."""

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QContextMenuEvent,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QWheelEvent,
)
from PySide6.QtWidgets import QMenu, QWidget

from loudspeakerstudio.models.braces import Stock, extent
from loudspeakerstudio.models.partitions import Span

from .appearance import DARK, Theme
from .modal_views import exports


def paint_stock(p: QPainter, area: QRectF, s: Stock, t: Theme) -> None:
    b = s.brace
    u, v = b.plane if b.kind != "Bar" else (b.axis, b.plane[0])
    x, y = s.span(u), s.span(v)
    w, h = float(extent(x)), float(extent(y))
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    f = p.font()
    f.setPixelSize(13 if area.width() < 700 else 17)
    p.setFont(f)
    line = p.fontMetrics().height() + 4
    details = [f"{b.title} · Thickness {b.thickness} mm"]
    if b.kind == "Window":
        edges = b.edges or (b.width,) * 4
        details.append("L / R / T / B   " + " / ".join(map(str, edges)))
        if b.pattern != "1":
            details.append(f"Web {b.web or b.width} mm")
    if b.kind in ("Cross", "T", "Bar"):
        axes = b.plane if b.kind == "Bar" else (b.axis,)
        position = " / ".join(f"{'XYZ'[i]} {b.point[i]}" for i in axes)
        details.append(f"Bar {b.width} mm · {position} mm")
        if b.kind != "Bar":
            details.append(f"Offset {b.dx:+d} / {b.dy:+d} mm")
            details.append(
                f"Lengths {float(extent(s.blocks[0][v])):g} / "
                f"{float(extent(s.blocks[1][u])):g} mm"
            )
    top = area.top() + line * len(details) + 8
    scale = min(max(1, area.width() - 85) / w, max(1, area.bottom() - top - 52) / h)
    frame = QRectF(0, 0, w * scale, h * scale)
    frame.moveCenter(QPointF(area.center().x() + 15, (top + area.bottom() - 30) / 2))

    def rect(a: Span, c: Span) -> QRectF:
        return QRectF(
            frame.left() + float(a[0] - x[0]) * scale,
            frame.top() + float(c[0] - y[0]) * scale,
            float(extent(a)) * scale,
            float(extent(c)) * scale,
        )

    mid = Qt.AlignmentFlag.AlignCenter
    p.setPen(QColor(t.text))
    for j, text in enumerate(details):
        p.drawText(
            QRectF(area.left(), area.top() + j * line, area.width(), line), mid, text
        )
    path = QPainterPath()
    for block in s.blocks:
        bar = QPainterPath()
        bar.addRect(rect(block[u], block[v]))
        path = path.united(bar)
    for hole in s.openings:
        cut = QPainterPath()
        r = float(hole.r) * scale
        box = rect(hole.x, hole.y)
        cut.addRoundedRect(box, r, r)
        path = path.subtracted(cut)
        label = f"{float(extent(hole.x)):g} × {float(extent(hole.y)):g}"
        if hole.r:
            label += f"\nR {float(hole.r):g}"
        if b.kind == "Shelf":
            cx = float((hole.x[0] + hole.x[1]) / 2 - x[0])
            cy = float((hole.y[0] + hole.y[1]) / 2 - y[0])
            label += f"\n@ {cx:g}, {cy:g}"
        if box.contains(QRectF(p.boundingRect(box, mid, label))):
            p.drawText(box, mid, label)
    p.setPen(QPen(QColor(t.symbol_accent), 1.5))
    p.fillPath(path, QColor(t.hover))
    p.drawPath(path)
    p.setPen(QPen(QColor(t.muted), 1))
    for vertical, value in ((False, w), (True, h)):
        p.save()
        p.translate(frame.bottomLeft())
        if vertical:
            p.rotate(-90)
        length = value * scale
        side = -1 if vertical else 1
        p.drawLine(QPointF(0, side * 9), QPointF(length, side * 9))
        for end in (0, length):
            p.drawLine(QPointF(end, side * 4), QPointF(end, side * 14))
        p.setPen(QColor(t.text))
        p.drawText(
            QRectF(length / 2 - 60, -line - 13 if vertical else 12, 120, line),
            mid,
            f"{value:g} mm",
        )
        p.restore()
    p.restore()


class BraceDetail(QWidget):
    scaled = Signal(float)

    def __init__(self) -> None:
        super().__init__()
        self.stock: Stock | None = None
        self.theme = DARK
        self.zoom = 1.0
        self.pan = QPointF()
        self.start = QPointF()
        self.setMinimumSize(230, 235)
        self.setToolTip(
            "Millimetres · Wheel to zoom · Drag to pan · Right-click to export"
        )
        self.hide()

    def camera(self, zoom: float = 1.0) -> None:
        factor = min(16.0, max(1.0, zoom))
        self.pan = self.pan * (factor / self.zoom) if factor > 1 else QPointF()
        self.zoom = factor
        self.scaled.emit(factor)
        self.update()

    def wheelEvent(self, event: QWheelEvent) -> None:
        self.camera(self.zoom * (1.2 if event.angleDelta().y() > 0 else 1 / 1.2))

    def mousePressEvent(self, event: QMouseEvent) -> None:
        self.start = event.position() - self.pan

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if event.buttons() & Qt.MouseButton.LeftButton:
            self.pan = event.position() - self.start
            self.update()

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:
        menu = QMenu(self)
        exports(self, menu)
        menu.exec(event.globalPos())
        menu.deleteLater()

    def paintEvent(self, event: QPaintEvent) -> None:
        if self.stock:
            with QPainter(self) as p:
                p.fillRect(self.rect(), QColor(self.theme.canvas))
                center = QRectF(self.rect()).center()
                p.translate(center + self.pan)
                p.scale(self.zoom, self.zoom)
                p.translate(-center)
                paint_stock(p, QRectF(self.rect()), self.stock, self.theme)
