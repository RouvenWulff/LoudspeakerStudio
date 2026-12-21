"""Transient geometry painted above the stored scene, never serialized."""

from typing import TYPE_CHECKING
from uuid import UUID

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QTransform

from loudspeakerstudio import models as m
from loudspeakerstudio.application import component_fields, wiring
from loudspeakerstudio.application.contacts import degrees, locally_open
from loudspeakerstudio.application.schematic import MoveFeedback, move, proposed_part
from loudspeakerstudio.models.schematic import Layout, Placement, Point, Target

from .driver_assignment import driver_names
from .schematic_symbols import GRID, SymbolItem, oriented_path

if TYPE_CHECKING:
    from .schematic_editor import EditorView


def scene_point(point: Point) -> QPointF:
    return QPointF(point[0] * GRID, point[1] * GRID)


def line(painter: QPainter, path: tuple[Point, ...]) -> None:
    stroke = QPainterPath(scene_point(path[0]))
    for p in path[1:]:
        stroke.lineTo(scene_point(p))
    painter.drawPath(stroke)


class Preview:
    """Draw the prospective change and mark removed paths separately."""

    def __init__(self, view: "EditorView", painter: QPainter):
        self.view = view
        self.paint = painter
        self.theme = view.theme
        self.scale = view.transform().m11()
        self.color = QColor(self.theme.symbol_accent)
        self.canvas = view.canvas

    def pen(self, width: float = 2.1, *, dashed: bool = False) -> None:
        pen = QPen(self.color, max(width, 1.6 / self.scale))
        if dashed:
            pen.setStyle(Qt.PenStyle.DashLine)
        self.paint.setPen(pen)

    def ring(self, pos: Point) -> None:
        radius = max(4.0, 4.5 / self.scale)
        self.paint.drawEllipse(scene_point(pos), radius, radius)

    def badge(
        self, message: str, *, error: bool = False, warning: bool = False
    ) -> None:
        """Queue one instruction for painting above all temporary artwork."""
        self.message = message
        self.ink = (
            self.theme.accent_hover
            if error
            else self.theme.open_pin
            if warning
            else self.theme.symbol_accent
        )

    def _feedback(self) -> None:
        p = self.paint
        p.save()
        p.setWorldTransform(self.view.viewportTransform().inverted()[0], True)
        area = QRectF(self.view.viewport().rect()).adjusted(12, 9, -12, -9)
        text = self.view.feedback
        # Cache just the current label. Constrain its width only when wrapping.
        key = (self.message, area.width(), p.font(), self.view.logicalDpiY())
        if key != self.view.feedback_key:
            self.view.feedback_key = key
            text.setText(self.message)
            text.setTextWidth(-1)
            text.prepare(p.worldTransform(), p.font())
            if text.size().width() > area.width():
                text.setTextWidth(area.width())
                text.prepare(p.worldTransform(), p.font())
        bounds = QRectF(QPointF(), text.size())
        bounds.moveBottomLeft(area.bottomLeft())
        p.fillRect(bounds.adjusted(-6, -3, 6, 3), QColor(self.theme.header))
        p.setPen(QColor(self.ink))
        p.drawStaticText(bounds.topLeft(), text)
        p.restore()

    def guides(self, positions: list[Point], exclude: set[UUID]) -> None:
        if not self.canvas.tools.guides.isChecked():
            return
        lines = self.canvas.grid.aligned(positions, exclude)
        if not lines:
            return
        p = self.paint
        p.save()
        ink = QColor(self.theme.symbol_accent)
        ink.setAlpha(155)
        pen = QPen(ink, 1.15 / self.scale)
        pen.setDashPattern([4.0, 4.0])
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for a, b in lines:
            p.drawLine(scene_point(a), scene_point(b))
        ink.setAlpha(190)
        p.setPen(QPen(ink, 1.15 / self.scale))
        radius = max(4.5, 4 / self.scale)
        for point in {pos for pair in lines for pos in pair}:
            p.drawEllipse(scene_point(point), radius, radius)
        p.restore()

    def place(
        self,
        kind: type[m.Component] | None,
        point: Point,
        angle: int,
        slot: wiring.Insertion | None,
    ) -> None:
        if self.view.session and self.canvas.tools.guides.isChecked():
            owner = (
                self.view.moving or self.view.session.project.active_version.version_id
            )
            if max(map(abs, point)) <= 90000:
                part_preview = Placement(owner, point, slot.rotation if slot else angle)
                positions = (
                    [point]
                    if kind is None
                    else [part_preview.anchor(True), part_preview.anchor(False)]
                )
                self.guides(positions, {owner} if self.view.moving else set())
        self.pen()
        prefix = "Keep connections · " if self.view.moving else ""
        needs_driver = False
        if kind is m.DriverElement and self.view.tool and self.view.session:
            driver = component_fields.proposal(self.view.session.project)
            needs_driver = driver is None
            name = (
                driver_names(self.view.session.project, electrical=True)[
                    driver.driver_id
                ]
                if driver
                else "Choose driver…"
            )
            prefix = name + " · "
        if slot:
            a, b = wiring.points(slot.route, self.canvas.anchors)[
                slot.index : slot.index + 2
            ]
            if a != slot.first:
                line(self.paint, (a, slot.first))
            if b != slot.last:
                line(self.paint, (slot.last, b))
            self.paint.setPen(QPen(QColor(self.theme.canvas), max(4.0, 3 / self.scale)))
            line(self.paint, (slot.first, slot.last))
            self.pen()
            for end in (slot.first, slot.last):
                if end in slot.open_ends:
                    self.paint.setPen(QPen(QColor(self.theme.open_pin), 1.8))
                self.ring(end)
                self.pen()
            self.badge(prefix + "Insert in wire")
            angle = slot.rotation
        elif hits := self.view.hits():
            for hit in hits:
                self.ring(hit.point)
            if kind is None:
                self.badge(prefix + "Connect ground")
            elif any(isinstance(h.destination, tuple) for h in hits):
                self.badge(prefix + "Branch on wire")
            else:
                self.badge(prefix + "Connect terminals")
        else:
            if kind is None:
                self.paint.setPen(QPen(QColor(self.theme.open_pin), 1.8))
                self.ring(point)
                self.pen()
            if kind is None:
                self.badge(prefix + "Place ground")
            elif kind is m.DriverElement:
                self.badge(prefix + "Place driver", warning=needs_driver)
            else:
                self.badge(prefix + "Place open · Right-click to rotate")
        transform = QTransform.fromTranslate(point[0] * GRID, point[1] * GRID)
        if self.view.session and kind is not None:
            project = self.view.session.project
            version = project.active_version
            if self.view.moving:
                part = component_fields.component(version, self.view.moving)
            elif self.view.tool and kind is not m.DriverElement:
                part = proposed_part(self.view.tool, version.circuit)
            else:
                part = None
            if part is not None:
                symbol = SymbolItem(part, project, angle, self.theme)
                symbol.paint_annotations(
                    self.paint, scene_point(point), self.view.viewport()
                )
                self.paint.drawPath(transform.map(symbol.path()))
                return
        self.paint.drawPath(transform.map(oriented_path(kind, angle)))

    def movement(
        self,
        version: m.CrossoverVersion,
        owners: set[UUID],
        disconnect: bool,
        feedback: MoveFeedback,
    ) -> None:
        layout = version.layout or Layout.inventory(version.circuit)
        original = self.canvas.layout_data
        anchors = layout.anchors(version.circuit)
        previous = self.canvas.anchors
        if self.canvas.tools.guides.isChecked() and feedback.moved:
            self.guides(
                list(feedback.moved.values()),
                owners | {t.owner for t in feedback.moved},
            )
        routes = {r.route_id: r for r in layout.routes}
        self.pen(dashed=True)
        old = {r.route_id: r for r in original.routes}
        counts = degrees(layout, anchors)
        prior_counts = degrees(original, previous)
        for uid, r in routes.items():
            path = wiring.points(r, anchors)
            if uid not in old or path != wiring.points(old[uid], previous):
                line(self.paint, path)
            elif disconnect and (r.start, r.end) != (old[uid].start, old[uid].end):
                self.paint.setPen(
                    QPen(QColor(self.theme.open_pin), 2, Qt.PenStyle.DashLine)
                )
                line(self.paint, path)
                self.pen(dashed=True)
        slot = feedback.insertion
        removed = (slot.first, slot.last) if slot else feedback.trimmed
        if removed:
            self.paint.setPen(QPen(QColor(self.theme.canvas), max(4.0, 3 / self.scale)))
            line(self.paint, removed)
        self.pen()
        for part in (*layout.parts, *layout.grounds):
            item = self.canvas.symbols[part.owner]
            dest = scene_point(part.position)
            if part.owner in owners or dest != item.pos():
                self.paint.drawPath(item.path().translated(dest))
                if not item.protected:
                    item.paint_annotations(self.paint, dest, self.view.viewport())
        for t, (pos, node) in anchors.items():
            if (pos, node) == previous.get(t) and counts[t] == prior_counts.get(t):
                continue
            if locally_open(t, node, counts[t]):
                self.paint.setPen(QPen(QColor(self.theme.open_pin), 1.8))
                self.ring(pos)
                self.pen()
            elif counts[t] >= 3:
                self.paint.setBrush(self.color)
                self.paint.drawEllipse(scene_point(pos), 2.7, 2.7)
                self.paint.setBrush(Qt.BrushStyle.NoBrush)
        if feedback.cuts:
            self.paint.setPen(
                QPen(QColor(self.theme.open_pin), 1.8, Qt.PenStyle.DashLine)
            )
            for point in feedback.cuts:
                self.ring(point)
        label = "Disconnect on move" if disconnect else "Keep connections"
        if feedback.contacts:
            self.pen()
            for point in feedback.contacts:
                self.ring(point)
                # Cover the stored amber end under the pending connection.
                self.paint.setBrush(self.color)
                self.paint.drawEllipse(scene_point(point), 2.0, 2.0)
                self.paint.setBrush(Qt.BrushStyle.NoBrush)
        if feedback.insertion:
            label += " · Insert in wire"
        elif feedback.contacts:
            label += " · Reconnect"
        self.badge(label)

    def draw(self) -> None:
        self.message = ""
        self.view.offered = None
        self._draw()
        if self.view.failure:
            self.badge(self.view.failure, error=True)
        if self.message:
            self._feedback()

    def _draw(self) -> None:
        v = self.view
        self.pen()
        if v.marquee is not None:
            fill = QColor(self.color)
            fill.setAlpha(30)
            self.paint.setBrush(fill)
            self.pen(1, dashed=True)
            self.paint.drawRect(v.rectangle())
            return
        if not v.viewport().rect().contains(v.pointer):
            return
        if v.tool:
            self.place(v.tool.value, v._grid(), v.angle, v.slot())
        elif v.dragging and v.moving and v.session:
            slot = v.slot()
            if slot or v.hits():
                self.place(v.moving_kind(), v._grid(), v.moving_angle(), slot)
            else:
                try:
                    feedback = MoveFeedback()
                    candidate = move(
                        v.session.project.active_version,
                        v.selected(),
                        v.delta(),
                        disconnect=v.detaching,
                        wire_ids=v.wires,
                        feedback=feedback,
                    )
                except ValueError as exc:
                    self.badge(str(exc), error=True)
                else:
                    self.movement(candidate, v.selected(), v.detaching, feedback)
        elif v.start:
            start = v.origin_point()
            point = self.canvas.snapped(v.pointer)
            path: tuple[Point, ...] = ()
            try:
                point, end = v.destination()
                self.guides([point], {end.owner} if isinstance(end, Target) else set())
                path = wiring.orthogonal((start, *v.via, point))
                if len(path) == 1:
                    self.ring(start)
                    self.badge("Move to draw a wire · Esc to cancel")
                    return
                offer = v.suggestion(path) if end is None else None
                plan = (
                    offer.plan
                    if offer
                    else wiring.wire_plan(
                        self.canvas.grid,
                        v.start,
                        end if end is not None else point,
                        v.via,
                        open_start=v.open_start,
                        open_end=end is None,
                    )
                )
            except ValueError as exc:
                self.color = QColor(self.theme.accent)
                self.pen(dashed=True)
                if path:
                    line(self.paint, path)
                self.pen()
                self.ring(point)
                self.badge(str(exc), error=True)
                return
            self.pen(dashed=True)
            line(self.paint, path)
            self.pen()
            if offer:
                v.offered = offer
                goal = self.canvas.anchors[offer.end][0]
                self.pen(1.7)
                line(self.paint, (point, goal))
                self.ring(point)
                self.pen(2.4)
                radius = max(6.5, 6.5 / self.scale)
                self.paint.drawEllipse(scene_point(goal), radius, radius)
                self.pen()
            for target in plan.intermediate:
                contact = self.canvas.anchors[target][0]
                radius = max(6.0, 6.0 / self.scale)
                self.paint.drawEllipse(scene_point(contact), radius, radius)
                self.paint.drawPoint(scene_point(contact))
            if offer:
                self.badge("Right-click or press Enter to complete connection")
            elif end is not None:
                self.ring(point)
                self.badge("Click to connect · Esc to cancel")
            else:
                self.badge("Click to add a waypoint · Esc to cancel")
            if v.open_start:
                self.paint.setPen(
                    QPen(QColor(self.theme.open_pin), max(1.8, 1.6 / self.scale))
                )
            self.ring(start)
        elif isinstance(v.hover, Target):
            self.pen(1.8)
            self.ring(self.canvas.anchors[v.hover][0])
