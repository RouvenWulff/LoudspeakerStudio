"""One immutable project proposal per cursor position, outside project history."""

from dataclasses import replace
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen

from loudspeakerstudio.application.bracing import default_brace, propose
from loudspeakerstudio.application.cabinet_edit import (
    conflict,
    install,
    internal_size,
    propose_internal,
)
from loudspeakerstudio.application.chambers import ledger, split, structure, sync
from loudspeakerstudio.application.construction import components
from loudspeakerstudio.models import Project
from loudspeakerstudio.models.braces import Brace, Stock
from loudspeakerstudio.models.enclosure import Mount, Role
from loudspeakerstudio.models.mounting import Part, surface
from loudspeakerstudio.models.partitions import Cell, interior
from loudspeakerstudio.models.partitions import project as project_bounds
from loudspeakerstudio.models.ports import Port

from . import brace_drawing
from .cabinet_canvas import Interactive
from .enclosure_form import litres

if TYPE_CHECKING:
    from .cabinet_components import Components


class Proposal:
    def __init__(
        self,
        panel: "Components",
        kind: str,
        project: Project,
        uid: UUID | None = None,
        other: UUID | None = None,
        anchor: Part | None = None,
    ) -> None:
        self.panel = panel
        self.kind = kind
        self.project = project
        self.uid = uid
        self.other = other
        self.anchor = anchor
        self.rotatable = True
        self.rotated = False
        self.style = "Window"
        self.template: Brace | None = None
        self.stock: Stock | None = None
        self.axis = 1
        self.driver: UUID | None = None
        self.role = Role.DRIVER
        self.back = False
        self.templates: dict[UUID, Port] = {}
        self.cursor: Interactive | None = None
        self.sheet_point = QPointF()
        self.snap = True
        self.target: UUID | None = None
        self.result: Project | None = None
        self.label = ""
        self.error = ""
        self.rect = QRectF()
        self.host = QRectF()
        self.round = False
        self.guides: list[tuple[QPointF, QPointF]] = []
        self.prior = {
            i: check.collisions for i, check in panel.scene.checks.items() if i != uid
        }
        self.geometry: Cell | None = None
        self.preview: Part | None = None
        self.fixed = tuple(p.mount for p in panel.scene.parts if p.id != uid)

    def update(self, d: Interactive, point: QPointF, snap: bool = True) -> None:
        self.cursor = d
        self.sheet_point = point + QPointF(d.pos())
        self.snap = snap
        self.round = False
        self.guides.clear()
        self.label = self.error = ""
        self.result = None
        self.preview = None
        self.geometry = None
        self.stock = None
        self.rect = QRectF(point.x() - 6, point.y() - 6, 12, 12)
        self.host = QRectF()
        try:
            self.calculate(d, point, snap)
        except ValueError as exc:
            self.error = str(exc)
        self.panel.scene.changed.emit()

    def calculate(self, d: Interactive, point: QPointF, snap: bool) -> None:
        if not d.scale:
            raise ValueError("Define the cabinet dimensions first.")
        box = self.panel.box
        v = self.project.enclosures.variant
        assert v and v.chamber
        scene = self.panel.scene
        pos = (point - d.frame.topLeft()) / d.scale
        x, y = round(pos.x()), round(pos.y())
        tol = max(1, round(5 / d.scale)) if snap else 0
        if self.kind == "brace":
            bays = scene.layout.cells or {v.chamber.id: interior(box)}
            candidates = [
                uid for uid, cell in bays.items() if d.rect_for(cell).contains(point)
            ]
            if not candidates:
                raise ValueError("Point inside the intended clear space.")
            room = min(candidates, key=lambda uid: bays[uid].gross)
            cell = bays[room]
            self.host = d.rect_for(cell)
            bounds = project_bounds(box, cell.bounds, d.face)
            depth = sum(bounds[2], Decimal()) / 2
            world = project_bounds(
                box,
                tuple((a, a) for a in (Decimal(x), Decimal(y), depth)),
                d.face,
                inverse=True,
            )
            coords = tuple(round(a) for a, _ in world)
            if self.template:
                b = replace(self.template, room=room, axis=self.axis, point=coords)
                if b.kind == "Bar":
                    u, w = b.plane
                    b = b.at(u, coords[u] - b.width // 2).at(
                        w, coords[w] - b.thickness // 2
                    )
            else:
                b = default_brace(room, cell, box, self.style, self.axis, coords)
            self.target = b.id
            proposal = propose(self.project, b)
            self.stock = proposal.assembly.stock.get(b.id)
            if proposal.error:
                raise ValueError(proposal.error)
            assert self.stock
            name = next(c.name for c in v.chambers if c.id == b.room)
            self.label = f"{name} · {self.stock.volume * 1000:.2f} L"
            self.label += f" · Net {litres(proposal.net)}"
            if box.bracing and not v.braces:
                self.label += " · Manual bracing retained but excluded"
            self.result = proposal.project
            return
        if self.kind in ("partition", "inner"):
            rooms = scene.layout.cells
            possible = [
                k
                for k, bay in rooms.items()
                if d.rect_for(bay).contains(point) and k not in scene.layout.envelopes
            ]
            current = v.chamber.id
            if rooms:
                if (
                    self.kind == "inner"
                    and current in scene.layout.envelopes
                    and current != self.other
                ):
                    possible.insert(0, current)
                if not possible:
                    raise ValueError("Point inside the intended clear space.")
                current = current if current in possible else possible[0]
            elif v.shell:
                current = v.chambers[0].id
            parent = rooms.get(current) or interior(box)
            self.host = d.rect_for(parent)
            if not self.host.contains(point):
                raise ValueError("Point inside the intended clear space.")
            base = replace(
                self.project, enclosures=self.project.enclosures.select_chamber(current)
            )
            if self.kind == "partition":
                if (
                    self.rotated
                    and d.view in (0, 3, 4)
                    or not self.rotated
                    and d.view in (5, 6)
                ):
                    raise ValueError("Use Front or Rear for this orientation.")
                n = (
                    round((box.width or 0) * 1000 - x)
                    if self.rotated and d.face == "rear"
                    else x
                    if self.rotated
                    else y
                )
                thick = max(1, round((box.thickness or 0) * 1000))
                self.rect = QRectF(self.host)
                if self.rotated:
                    self.rect.setWidth(thick * d.scale)
                    self.rect.moveLeft(
                        d.frame.left()
                        + (x - (thick if d.face == "rear" else 0)) * d.scale
                    )
                else:
                    self.rect.setHeight(thick * d.scale)
                    self.rect.moveTop(d.frame.top() + n * d.scale)
                self.label = f"{n} mm"
                result = split(base, not self.rotated, self.other, position=n)
                updated = result.variant
                assert updated
                wall = updated.partitions[-1]
                self.target = wall.id
                self.geometry = structure(updated).boards[wall.id]
                accounts = ledger(base, updated)
                size = (
                    self.geometry.bottom - self.geometry.top
                    if self.rotated
                    else self.geometry.right - self.geometry.left
                )
                self.label += (
                    f" · {float(size):g} × {float(parent.depth):g} × {thick} mm"
                )
                self.label += (
                    " · "
                    + litres(accounts[wall.other].net)
                    + " / "
                    + litres(accounts[wall.source].net)
                )
            else:
                if not d.view:
                    raise ValueError("Choose a mounting face, e.g. Front.")
                cx, cy, span_x, span_y, _, fw, fh = internal_size(
                    box, parent, d.face, x, y, self.anchor, self.rotated, tol
                )
                self.rect = QRectF(0, 0, span_x * d.scale, span_y * d.scale)
                self.rect.moveCenter(d.frame.topLeft() + QPointF(cx, cy) * d.scale)
                if fw:
                    self.rect.setLeft(self.host.left())
                    self.rect.setRight(self.host.right())
                if fh:
                    self.rect.setTop(self.host.top())
                    self.rect.setBottom(self.host.bottom())
                result = propose_internal(
                    base, box, d.face, x, y, self.other, self.anchor, self.rotated, tol
                )
                updated = result.variant
                assert updated and updated.chamber
                self.target = updated.chamber.id
                self.geometry = structure(updated).envelopes[self.target]
                item = updated.internals[-1]
                sizes = " × ".join(f"{float(b - a):g}" for a, b in self.geometry.bounds)
                net = ledger(base, updated)[self.target].net
                self.label = f"{item.x}, {item.y} · {sizes} mm · {litres(net)}"
            self.rect = d.rect_for(self.geometry)
        else:
            if not d.view:
                raise ValueError("Choose a mounting face, e.g. Front.")
            assert self.uid
            s = surface(box, d.face)
            if tol:
                peers = [m for m in self.fixed if m.face == d.face]
                sx = min(
                    [round(s.width / 2), *(a.x for a in peers)],
                    key=lambda n: abs(n - x),
                )
                sy = min(
                    [round(s.height / 2), *(a.y for a in peers)],
                    key=lambda n: abs(n - y),
                )
                if abs(x - sx) <= tol:
                    x = sx
                    self.guides.append((QPointF(x, 0), QPointF(x, s.height)))
                if abs(y - sy) <= tol:
                    y = sy
                    self.guides.append((QPointF(0, y), QPointF(s.width, y)))
            mount = Mount(self.uid, d.face, x, y, self.rotated)
            result = install(
                self.project,
                mount,
                self.fixed,
                self.driver,
                self.role,
                self.back,
                self.templates,
            )
            updated = result.variant
            assert updated
            if updated.constructed:
                updated = sync(self.project, updated, require_air=True)
                result = result._update(updated)
            self.target = self.uid
        proposed = replace(self.project, enclosures=result)
        parts = components(proposed, updated, box)
        if self.uid:
            part = next(p for p in parts if p.id == self.uid)
            self.preview = part
            if part.chamber and part.chamber in scene.layout.cells:
                self.host = d.rect_for(scene.layout.cells[part.chamber])
            self.rotatable = not part.round or part.rectangular_cut
            self.round = part.round
            width, height = part.width or part.cut, part.height or part.cut_height
            self.rect = QRectF(0, 0, (width or 0) * d.scale, (height or 0) * d.scale)
            self.rect.moveCenter(d.centre(part.mount))
            self.label = f"X {part.mount.x} · Y {part.mount.y} mm"
            if updated.chamber and updated.constructed:
                self.label += f" · {updated.chamber.name}"
            if width and height:
                panel = surface(box, d.face)
                gap = min(
                    min(part.mount.x, panel.width - part.mount.x) - width / 2,
                    min(part.mount.y, panel.height - part.mount.y) - height / 2,
                )
                self.label += f" · {width:g} × {height:g} mm · edge {gap:g} mm"
            else:
                self.label += " · size unknown"
        issue = conflict(box, updated, parts, self.prior)
        if issue:
            raise ValueError(issue)
        self.result = proposed

    def paint(self, d: Interactive, p: QPainter) -> None:
        if not self.cursor or not d.scale:
            return
        if self.stock:
            brace_drawing.paint(d, p, self.stock, True, bool(self.error), True)
            return
        if self.cursor != d and not self.geometry:
            return
        color = QColor(d.theme.accent if self.error else d.theme.symbol_accent)
        p.save()
        p.setPen(QPen(color, 1, Qt.PenStyle.DashLine))
        for a, b in self.guides:
            p.drawLine(d.frame.topLeft() + a * d.scale, d.frame.topLeft() + b * d.scale)
        if self.cursor == d and not self.host.isEmpty():
            host = QColor(color)
            host.setAlpha(17)
            p.fillRect(self.host, host)
        r = d.rect_for(self.geometry) if self.geometry else self.rect
        tint = QColor(color)
        tint.setAlpha(48)
        p.setBrush(tint)
        p.setPen(QPen(color, 1.8))
        if self.round:
            p.drawEllipse(r)
        else:
            p.drawRect(r)
        if self.preview:
            part = self.preview
            if part.cut and part.cut_height:
                p.setPen(QPen(color, 1, Qt.PenStyle.DashLine))
                hole = QRectF(0, 0, part.cut * d.scale, part.cut_height * d.scale)
                hole.moveCenter(r.center())
                if part.rectangular_cut or not part.round and not part.driver:
                    p.drawRect(hole)
                else:
                    p.drawEllipse(hole)
            for vec in (QPointF(5, 0), QPointF(0, 5)):
                p.drawLine(r.center() - vec, r.center() + vec)
        if self.cursor == d and self.label and d.width() > 72:
            text = self.label.split(" · ")[0]
            if self.preview:
                text = f"{self.preview.mount.x}, {self.preview.mount.y} mm"
            metrics = p.fontMetrics()
            width_px = metrics.horizontalAdvance(text) + 12
            height_px = metrics.height() + 5
            if width_px < d.width() - 4:
                anchor = self.sheet_point - QPointF(d.pos())
                left = max(2.0, min(anchor.x() + 12, d.width() - width_px - 2.0))
                top = anchor.y() - height_px - 12
                if top < 0:
                    top = anchor.y() + 12
                rect = QRectF(left, top, width_px, height_px)
                p.fillRect(rect, QColor(d.theme.canvas))
                p.setPen(color)
                p.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)
        p.restore()
