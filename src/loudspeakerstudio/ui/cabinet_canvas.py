"""Direct manipulation layer for the native cabinet projections."""

from dataclasses import replace
from math import ceil, floor
from uuid import UUID

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QWheelEvent,
)
from PySide6.QtWidgets import QApplication, QWidget

from loudspeakerstudio.application.rooms import destination
from loudspeakerstudio.models.braces import Assembly
from loudspeakerstudio.models.cabinet import Cabinet, Geometry
from loudspeakerstudio.models.enclosure import Mount
from loudspeakerstudio.models.mounting import (
    Check,
    Part,
    brace_check,
    check_part,
    check_room,
    surface,
    xyz,
)
from loudspeakerstudio.models.partitions import (
    VIEWS,
    Cell,
    Internal,
    Layout,
    Partition,
    project,
    subdivide,
    subtract,
    tuple_cell,
)

from . import brace_drawing
from .appearance import DARK
from .cabinet_labels import place_label

FACES = ("section", "front", "rear", "left", "right", "top", "bottom")


class Scene(QObject):
    changed = Signal()
    zoom_changed = Signal(float)
    overlay_paint = Signal(object, object)
    selected = Signal(object)
    moved = Signal(object)
    preview = Signal(object)
    camera = Signal(float, object)
    wall_commit = Signal(object)
    wall_preview = Signal(object)
    inner_commit = Signal(object)
    inner_preview = Signal(object)
    inner_error = Signal(str)
    internals: tuple[Internal, ...] = ()
    room: UUID | None = None
    walls: tuple[Partition, ...] = ()
    layout: Layout

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.layout = Layout({}, {})
        self.assembly = Assembly()
        self.parts: list[Part] = []
        self.uid: UUID | None = None
        self.checks: dict[UUID, Check] = {}
        self.pending: Mount | None = None
        self.preview_parts: list[Part] | None = None
        self.preview_checks: dict[UUID, Check] = {}

    def preview_geometry(self, box: Cabinet, parts: list[Part] | None) -> None:
        """Keep drag-time ownership and clearance checks outside the saved scene."""
        self.preview_parts = parts
        self.preview_checks = (
            {
                p.id: brace_check(
                    box,
                    p,
                    self.assembly,
                    check_room(box, p, self.layout, check_part(box, p, parts)),
                )
                for p in parts
            }
            if parts
            else {}
        )

    def bind(
        self,
        box: Cabinet,
        parts: list[Part],
        uid: UUID | None,
        walls: tuple[Partition, ...] = (),
        internals: tuple[Internal, ...] = (),
    ) -> None:
        self.walls = walls
        self.internals = internals
        self.layout = subdivide(box, walls, internals)
        self.parts = parts
        self.preview_geometry(box, None)
        self.pending = None
        self.uid = uid
        self.checks = (
            {
                p.id: brace_check(
                    box,
                    p,
                    self.assembly,
                    check_room(box, p, self.layout, check_part(box, p, parts)),
                )
                for p in parts
            }
            if box.geometry().outer
            else {}
        )
        self.changed.emit()

    def part(self, uid: UUID | None) -> Part | None:
        return next((p for p in self.parts if p.id == uid), None)


class Interactive(QWidget):
    def __init__(self, parent: QWidget, scene: Scene) -> None:
        super().__init__(parent)
        self.scene = scene
        self.theme = DARK
        self.view = 0
        self.cabinet = Cabinet()
        self.geometry_data = Geometry()
        self.zoom = 1.0
        self.pan = QPointF()
        self.origin = QPointF()
        self.start_point = QPointF()
        self.before_pan = QPointF()
        self.inner: tuple[Internal, int, int] | None = None
        self.original: tuple[Internal, ...] = ()
        self.invalid_inner = False
        self.board: Partition | None = None
        self.saved: tuple[Partition, ...] = ()
        self.clear_click = False
        self.started = False
        self.drag: Mount | None = None
        self.panning = False
        self.guides: list[tuple[QPointF, QPointF]] = []
        self.frame = QRectF()
        self.scale = 0.0
        self.targets: list[tuple[QRectF, str, bool]] = []
        self.callouts: list[QRectF] = []
        self.slots: dict[bool, int] = {}
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        scene.changed.connect(self.update)

    @property
    def face(self) -> str:
        return FACES[self.view]

    def fit(self) -> None:
        self.pan = QPointF()
        self.zoom = 1.0
        self.update()

    def centre(self, m: Mount) -> QPointF:
        return self.frame.topLeft() + QPointF(m.x, m.y) * self.scale

    def hit(self, point: QPointF) -> Part | None:
        if not self.scale:
            return None
        candidates = []
        for p in self.scene.parts:
            if self.view == 0:
                bounds = p.bounds(self.cabinet)
                if bounds:
                    _, (top, bottom), (left, right) = bounds
                else:
                    _, y, z = xyz(self.cabinet, p.mount)
                    _, y2, z2 = xyz(self.cabinet, p.mount, p.depth or 0)
                    left, right = sorted((z, z2))
                    top, bottom = sorted((y, y2))
                    if p.mount.face in ("front", "rear"):
                        radius = (p.height or p.cut_height or 0) / 2
                        top -= radius
                        bottom += radius
                rect = QRectF(
                    self.frame.topLeft() + QPointF(left, top) * self.scale,
                    self.frame.topLeft() + QPointF(right, bottom) * self.scale,
                )
                if rect.adjusted(-3, -3, 3, 3).contains(point):
                    candidates.append(((point - rect.center()).manhattanLength(), p))
                continue
            if p.mount.face != self.face:
                continue
            delta = point - self.centre(p.mount)
            w = max(8, (p.width or p.cut or 0) * self.scale / 2)
            h = max(8, (p.height or p.cut_height or 0) * self.scale / 2)
            if (
                (delta.x() / w) ** 2 + (delta.y() / h) ** 2 <= 1
                if p.round
                else abs(delta.x()) <= w and abs(delta.y()) <= h
            ):
                candidates.append((delta.manhattanLength(), p))
        return min(candidates, key=lambda pair: pair[0])[1] if candidates else None

    def internal_at(self, point: QPointF) -> tuple[Internal, int, int] | None:
        """Map edges to local axes. Resize depth only at the far edge."""
        if not self.scale:
            return None
        for inner in reversed(self.scene.internals):
            r = self.rect_for(self.scene.layout.envelopes[inner.other])
            if not r.adjusted(-3, -3, 3, 3).contains(point):
                continue
            local = VIEWS[inner.face]
            for j, (start, end, pos) in enumerate(
                ((r.left(), r.right(), point.x()), (r.top(), r.bottom(), point.y()))
            ):
                axis = VIEWS[self.face][j]
                i = next(n for n, v in enumerate(local) if abs(v) == abs(axis))
                side = (1 if end - pos < pos - start else -1) * (
                    1 if local[i] == axis else -1
                )
                if (
                    not inner.full[i]
                    and min(end - pos, pos - start) <= 5
                    and (i != 2 or side == 1)
                ):
                    return inner, i, side
            return inner, -1, 0
        return None

    def move_inner(self, delta: QPointF, snap: bool, symmetric: bool = False) -> None:
        assert self.inner
        w, axis, side = self.inner
        local = VIEWS[w.face]
        view = VIEWS[self.face]
        shift = {
            abs(n): (v if n > 0 else -v) / self.scale
            for n, v in zip(view[:2], (delta.x(), delta.y()), strict=True)
        }
        offsets = [round(shift.get(abs(n), 0) * (1 if n > 0 else -1)) for n in local]
        parent = self.scene.layout.cells[w.source]
        limits = project(self.cabinet, parent.bounds, w.face)
        self.guides.clear()
        pos = [w.x, w.y]
        sizes = [w.width, w.height, w.depth]
        for i in range(3):
            if w.full[i] or (axis != -1 and i != axis) or (axis == -1 and i == 2):
                continue
            a, b = map(float, limits[i])
            if i < 2 and axis != -1:
                anchored = pos[i] - sizes[i] / 2 == a or pos[i] + sizes[i] / 2 == b
                if anchored and symmetric:
                    continue
            if axis == -1:
                pos[i] += offsets[i]
                half = sizes[i] / 2
                candidates = [round((a + b) / 2), ceil(a + half), floor(b - half)]
                near = min(candidates, key=lambda k: abs(k - pos[i]))
                if snap and abs(pos[i] - near) * self.scale <= 5:
                    pos[i] = near
                    for j, n in enumerate(view[:2]):
                        if abs(n) == abs(local[i]):
                            rect = self.rect_for(parent)
                            coord = (
                                rect.center().x() if j == 0 else rect.center().y()
                            ) + (near - (a + b) / 2) * self.scale * (
                                1 if n == local[i] else -1
                            )
                            line = (
                                (
                                    QPointF(coord, rect.top()),
                                    QPointF(coord, rect.bottom()),
                                )
                                if j == 0
                                else (
                                    QPointF(rect.left(), coord),
                                    QPointF(rect.right(), coord),
                                )
                            )
                            self.guides.append(
                                (
                                    (line[0] - self.frame.topLeft()) / self.scale,
                                    (line[1] - self.frame.topLeft()) / self.scale,
                                )
                            )
            elif i != 2 and not symmetric:
                # Translate the centre by exactly half the signed edge motion.
                half = sizes[i] / 2
                edge = pos[i] + side * half
                limit = a if side < 0 else b
                if edge == limit:
                    continue
                motion = offsets[i]
                if snap and abs(edge + motion - limit) * self.scale <= 5:
                    motion = int(limit - edge)
                sizes[i] += motion * side
                pos[i] += motion / 2
            else:
                sizes[i] += offsets[i] * side * (1 if i == 2 else 2)
                maximum = floor(b - a if i == 2 else 2 * min(pos[i] - a, b - pos[i]))
                if snap and abs(sizes[i] - maximum) * self.scale <= 5:
                    sizes[i] = maximum
        try:
            candidate = replace(
                w, x=pos[0], y=pos[1], width=sizes[0], height=sizes[1], depth=sizes[2]
            )
            inners = tuple(
                candidate if v.other == w.other else v for v in self.original
            )
            layout = subdivide(self.cabinet, self.scene.walls, inners)
        except ValueError as exc:
            self.invalid_inner = True
            self.setToolTip(str(exc))
            self.scene.inner_error.emit(str(exc))
            return
        self.invalid_inner = False
        self.scene.inner_error.emit("")
        self.scene.layout = layout
        self.scene.internals = inners
        self.scene.inner_preview.emit(candidate)
        self.scene.changed.emit()

    def paint_internal(self, p: QPainter) -> None:
        scene = self.scene
        for uid, outer in scene.layout.envelopes.items():
            selected = uid == scene.room
            ink = QColor(self.theme.symbol_accent if selected else self.theme.muted)
            middle = (self.cabinet.width or 0) * 500
            cut = not self.view and float(outer.left) < middle < float(outer.right)
            rect = self.rect_for(outer)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(
                QPen(
                    ink,
                    1.6 if selected else 1,
                    Qt.PenStyle.SolidLine if cut else Qt.PenStyle.DashLine,
                )
            )
            clear = scene.layout.cells[uid]
            if cut:
                for slab in subtract(outer.bounds, clear.bounds):
                    if float(slab[0][0]) <= middle < float(slab[0][1]):
                        band = self.rect_for(tuple_cell(slab))
                        p.fillRect(band, QColor(self.theme.header))
                        p.fillRect(band, QBrush(ink, Qt.BrushStyle.BDiagPattern))
                        p.drawRect(band)
            p.drawRect(rect)
            if not cut:
                inside = self.rect_for(clear)
                if inside != rect:
                    p.drawRect(inside)
            if selected:
                for pt in (
                    QPointF(rect.left(), rect.center().y()),
                    QPointF(rect.right(), rect.center().y()),
                    QPointF(rect.center().x(), rect.top()),
                    QPointF(rect.center().x(), rect.bottom()),
                ):
                    hit = self.internal_at(pt)
                    if hit and hit[0].other == uid and hit[1] >= 0:
                        p.fillRect(QRectF(pt.x() - 2.5, pt.y() - 2.5, 5, 5), ink)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        self.origin = event.position()
        self.start_point = event.globalPosition()
        self.before_pan = QPointF(self.pan)
        self.started = False
        self.clear_click = False
        handle = self.internal_at(self.origin)
        p = None if handle and handle[1] >= 0 else self.hit(self.origin)
        w = self.wall_at(self.origin)
        if event.button() == Qt.MouseButton.MiddleButton:
            self.panning = self.zoom > 1
        elif event.button() == Qt.MouseButton.LeftButton:
            if w and not p and not (handle and handle[1] >= 0):
                self.scene.selected.emit(w.id)
                self.board = w
                self.saved = self.scene.walls
            elif p:
                self.scene.selected.emit(p.id)
                if self.view != 0:
                    self.drag = p.mount
            elif hit := self.internal_at(self.origin):
                self.scene.selected.emit(hit[0].other)
                self.invalid_inner = False
                self.inner = hit
                self.original = self.scene.internals
            else:
                self.clear_click = True
                self.panning = self.zoom > 1
            self.setFocus()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        point = event.position()
        delta_screen = event.globalPosition() - self.start_point
        if self.panning or self.drag or self.board or self.inner or self.clear_click:
            if (
                not self.started
                and delta_screen.manhattanLength() < QApplication.startDragDistance()
            ):
                return
            self.started = True
        if self.panning:
            self.scene.camera.emit(self.zoom, self.before_pan + delta_screen)
        elif self.inner and self.scale:
            self.move_inner(
                delta_screen,
                not bool(event.modifiers() & Qt.KeyboardModifier.AltModifier),
                bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier),
            )
        elif self.board and self.scale:
            w = self.board
            dist = (
                delta_screen.y()
                if w.horizontal
                else delta_screen.x() * (-1 if self.face == "rear" else 1)
            )
            position = round(w.position + dist / self.scale)
            if 0 < position <= 10**9:
                candidate = replace(w, position=position)
                walls = tuple(
                    candidate if other.id == w.id else other for other in self.saved
                )
                try:
                    self.scene.layout = subdivide(
                        self.cabinet, walls, self.scene.internals
                    )
                except ValueError:
                    return
                self.scene.walls = walls
                self.scene.wall_preview.emit(candidate)
                self.scene.changed.emit()
        elif self.drag and self.scale:
            delta = (point - self.origin) / self.scale
            m = self.drag
            x, y = round(m.x + delta.x()), round(m.y + delta.y())
            self.guides.clear()
            if not event.modifiers() & Qt.KeyboardModifier.AltModifier:
                peers = [
                    p.mount
                    for p in self.scene.parts
                    if p.id != m.id and p.mount.face == m.face
                ]
                s = surface(self.cabinet, m.face)
                sx = min(
                    [round(s.width / 2), *(a.x for a in peers)],
                    key=lambda n: abs(n - x),
                )
                sy = min(
                    [round(s.height / 2), *(a.y for a in peers)],
                    key=lambda n: abs(n - y),
                )
                if abs(sx - x) * self.scale <= 5:
                    x = sx
                    self.guides.append((QPointF(x, 0), QPointF(x, s.height)))
                if abs(sy - y) * self.scale <= 5:
                    y = sy
                    self.guides.append((QPointF(0, y), QPointF(s.width, y)))
            self.scene.pending = replace(
                m, x=max(-(10**9), min(10**9, x)), y=max(-(10**9), min(10**9, y))
            )
            self.scene.preview.emit(self.scene.pending)
            self.scene.changed.emit()
        else:
            p = self.hit(point)
            tip = "Wheel zoom · Drag to pan · Double-click dimensions to edit"
            if p:
                tip = (
                    p.name
                    + "\n"
                    + self.scene.checks.get(p.id, Check((), ())).text
                    + "\nAlt · Disable snapping"
                )
            if not p and (inside := self.internal_at(point)):
                self.setToolTip(
                    "Drag edge · Shift for symmetry · Alt disables snapping"
                )
                self.setCursor(
                    Qt.CursorShape.SizeAllCursor
                    if inside[1] == -1
                    else Qt.CursorShape.CrossCursor
                )
                return
            self.setToolTip(
                "Dashed baskets and magnets are schematic · wheel to zoom"
                if not self.view
                else tip
            )
            self.setCursor(
                Qt.CursorShape.OpenHandCursor if p else Qt.CursorShape.ArrowCursor
            )

    def room_at(self, point: QPointF) -> UUID | None:
        if not self.scene.walls or not self.scale:
            return None
        if self.view == 0:
            pos = (point - self.frame.topLeft()) / self.scale
            return self.scene.layout.locate(
                ((self.cabinet.width or 0) * 500, pos.y(), pos.x())
            )
        return next(
            (
                k
                for k, cell in self.scene.layout.cells.items()
                if k not in self.scene.layout.envelopes
                and self.rect_for(cell).contains(point)
            ),
            None,
        )

    def end_drag(self, commit: bool) -> None:
        if self.clear_click and not self.started and commit:
            self.scene.selected.emit(self.room_at(self.origin))
        self.clear_click = False
        self.scene.preview_geometry(self.cabinet, None)
        if self.inner:
            first = self.inner[0]
            self.inner = None
            candidate = next(
                (v for v in self.scene.internals if v.other == first.other), first
            )
            self.scene.internals = self.original
            self.scene.layout = subdivide(self.cabinet, self.scene.walls, self.original)
            self.scene.inner_preview.emit(first)
            if commit and first != candidate and not self.invalid_inner:
                self.scene.inner_commit.emit(candidate)
            elif not commit or not self.invalid_inner:
                self.scene.inner_error.emit("")
        if self.board:
            current = next(w for w in self.scene.walls if w.id == self.board.id)
            original = self.board
            self.board = None
            self.scene.walls = self.saved
            self.scene.layout = subdivide(
                self.cabinet, self.saved, self.scene.internals
            )
            self.scene.wall_preview.emit(original)
            if commit and current != original:
                self.scene.wall_commit.emit(current)
        old = self.drag
        target = self.scene.pending
        self.drag = None
        self.panning = False
        self.guides.clear()
        self.scene.pending = None
        if old:
            if commit and target and target != old:
                self.scene.moved.emit(target)
            else:
                self.scene.preview.emit(old)
        self.scene.changed.emit()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self.end_drag(True)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.end_drag(False)
            return
        super().keyPressEvent(event)

    def wheelEvent(self, event: QWheelEvent) -> None:
        if self.drag or self.board or self.inner or not event.angleDelta().y():
            return
        zoom = min(
            16.0,
            max(1.0, self.zoom * 1.2 ** max(-6, min(6, event.angleDelta().y() / 120))),
        )
        parent = self.parentWidget()
        assert parent
        offset = event.position() + QPointF(self.pos()) - QRectF(parent.rect()).center()
        self.scene.camera.emit(zoom, offset + (self.pan - offset) * (zoom / self.zoom))
        event.accept()

    def rect_for(self, c: Cell) -> QRectF:
        (left, r), (t, b), _ = [
            tuple(map(float, pair))
            for pair in project(self.cabinet, c.bounds, self.face)
        ]
        k = self.scale
        return QRectF(
            self.frame.left() + k * left,
            self.frame.top() + k * t,
            k * (r - left),
            k * (b - t),
        )

    def shown(self, w: Partition) -> bool:
        if self.view in (1, 2):
            return True
        if self.view in (5, 6):
            return not w.horizontal
        if self.view == 0:
            board = self.scene.layout.boards[w.id]
            middle = (self.cabinet.width or 0) * 500
            return w.horizontal and board.left <= middle <= board.right
        return w.horizontal

    def wall_at(self, point: QPointF) -> Partition | None:
        if self.scale:
            for w in reversed(self.scene.walls):
                if self.shown(w) and self.rect_for(
                    self.scene.layout.boards[w.id]
                ).adjusted(-3, -3, 3, 3).contains(point):
                    return w
        return None

    def paint_rooms(self, p: QPainter) -> None:
        scene = self.scene
        p.save()
        room = scene.room
        if not room and scene.uid is None:
            p.setPen(QPen(QColor(self.theme.symbol_accent), 1.4))
            p.drawRect(self.frame)
        if room and room in scene.layout.cells:
            tint = QColor(self.theme.symbol_accent)
            tint.setAlpha(29)
            cell = scene.layout.cells[room]
            if (
                self.view != 0
                or cell.left <= (self.cabinet.width or 0) * 500 <= cell.right
            ):
                if room in scene.layout.air:
                    region = QPainterPath()
                    for piece in scene.layout.air[room]:
                        if not self.view and not float(piece[0][0]) <= (
                            self.cabinet.width or 0
                        ) * 500 < float(piece[0][1]):
                            continue
                        region.addRect(self.rect_for(tuple_cell(piece)))
                    region.setFillRule(Qt.FillRule.WindingFill)
                    p.fillPath(region, tint)
                else:
                    p.fillRect(self.rect_for(cell), tint)
        self.paint_internal(p)
        for uid, stock in scene.assembly.stock.items():
            if uid != scene.uid:
                brace_drawing.paint(self, p, stock, False, uid in scene.assembly.errors)
        for i, w in enumerate(scene.walls, 1):
            if not self.shown(w):
                continue
            r = self.rect_for(scene.layout.boards[w.id])
            active = scene.uid == w.id
            pen = QColor(self.theme.symbol_accent if active else self.theme.text)
            p.setPen(
                QPen(
                    pen,
                    1.8 if active else 1,
                    Qt.PenStyle.DashLine if self.view else Qt.PenStyle.SolidLine,
                )
            )
            p.setBrush(Qt.BrushStyle.NoBrush)
            if not self.view:
                p.fillRect(r, QColor(self.theme.header))
                p.fillRect(r, QBrush(pen, Qt.BrushStyle.BDiagPattern))
            p.drawRect(r)
            if active:
                label = f"{w.position} mm · {w.thickness} mm"
                text = QRectF(self.fontMetrics().boundingRect(label)).adjusted(
                    -4, -2, 4, 2
                )
                text.moveCenter(r.center())
                p.fillRect(text, QColor(self.theme.canvas))
                p.drawText(text, Qt.AlignmentFlag.AlignCenter, label)
        p.restore()

    def overlay(self, p: QPainter) -> None:
        if not self.scale:
            return
        t = self.theme
        self.paint_rooms(p)
        selected = None
        for part in self.scene.preview_parts or self.scene.parts:
            pending = self.scene.pending
            active = part.id == self.scene.uid
            grouped = bool(part.chamber and part.chamber == self.scene.room)
            check = (self.scene.preview_checks or self.scene.checks).get(
                part.id, Check((), ())
            )
            if pending and pending.id == part.id and self.scene.preview_parts is None:
                part = replace(part, mount=pending)
                if self.scene.layout.cells and part.chamber:
                    part = replace(
                        part,
                        chamber=destination(self.cabinet, self.scene.layout, part)
                        or part.chamber,
                    )
                check = check_room(
                    self.cabinet,
                    part,
                    self.scene.layout,
                    check_part(self.cabinet, part, self.scene.parts),
                )
                check = brace_check(self.cabinet, part, self.scene.assembly, check)
            ink = QColor(
                t.accent
                if check.collisions
                else t.symbol_accent
                if active or grouped
                else t.text
            )
            p.setPen(QPen(ink, 2 if active else 1.2))
            if self.view == 0:
                self.section(p, part)
                continue
            if part.mount.face != self.face:
                continue
            centre = self.centre(part.mount)
            if active:
                selected = part
            draw = p.drawEllipse if part.round else p.drawRect
            k = self.scale
            p.setBrush(QColor(t.canvas))
            if not active:
                p.setBrush(Qt.BrushStyle.NoBrush)
            if part.width and part.height:
                w, h = part.width * k, part.height * k
                draw(QRectF(centre.x() - w / 2, centre.y() - h / 2, w, h))
            p.setBrush(Qt.BrushStyle.NoBrush)
            if part.driver:
                if part.cut and part.cut_height:
                    p.setPen(QPen(ink, 1, Qt.PenStyle.DashLine))
                    w, h = part.cut * k, part.cut_height * k
                    cut = p.drawRect if part.rectangular_cut else p.drawEllipse
                    cut(QRectF(centre.x() - w / 2, centre.y() - h / 2, w, h))
                if part.diaphragm:
                    p.setPen(QPen(QColor(t.muted), 1))
                    radius = part.diaphragm * k / 2
                    p.drawEllipse(centre, radius, radius)
            elif part.width and part.height and part.wall is not None:
                p.setBrush(QColor(t.header))
                w, h = (
                    (part.width - 2 * part.wall) * k,
                    (part.height - 2 * part.wall) * k,
                )
                draw(QRectF(centre.x() - w / 2, centre.y() - h / 2, w, h))
            p.setPen(QPen(ink, 1.5))
            for vec in (QPointF(5, 0), QPointF(0, 5)):
                p.drawLine(centre - vec, centre + vec)
            if part.radiator:
                p.drawText(centre + QPointF(7, -6), "PR")
            if check.collisions:
                p.setPen(QColor(t.accent if check.collisions else t.muted))
                p.drawText(centre + QPointF(7, 14), "!")
        p.setPen(QPen(QColor(t.symbol_accent), 1, Qt.PenStyle.DashLine))
        for a, b in self.guides:
            p.drawLine(
                self.frame.topLeft() + a * self.scale,
                self.frame.topLeft() + b * self.scale,
            )
        self.callouts.clear()
        if selected:
            self.dimensions(p, selected)

        self.scene.overlay_paint.emit(self, p)

    def dimensions(self, p: QPainter, part: Part) -> None:
        c = self.centre(part.mount)
        obstacles = [r for r, _, _ in self.targets]
        obstacles.append(
            QRectF(
                0,
                self.frame.top() - 2 * self.fontMetrics().height() - 32,
                self.width(),
                self.fontMetrics().height() + 4,
            )
        )
        for other in self.scene.parts:
            if other.mount.face != self.face:
                continue
            w = max(other.width or 0, other.cut or 0) * self.scale
            h = max(other.height or 0, other.cut_height or 0) * self.scale
            r = QRectF(0, 0, w + 6, h + 6)
            r.moveCenter(c if other.id == part.id else self.centre(other.mount))
            obstacles.append(r)
        layout = self.scene.layout
        obstacles.extend(self.rect_for(board) for board in layout.boards.values())
        for outer in layout.envelopes.values():
            rect = self.rect_for(outer)
            for x in (rect.left(), rect.right()):
                obstacles.append(QRectF(x - 1, rect.top(), 2, rect.height()))
            for y in (rect.top(), rect.bottom()):
                obstacles.append(QRectF(rect.left(), y - 1, rect.width(), 2))
        lines = (
            (QPointF(self.frame.left(), c.y()), part.mount.x),
            (QPointF(c.x(), self.frame.top()), part.mount.y),
        )
        for start, _ in lines:
            p.drawLine(start, c)
            obstacles.append(QRectF(start, c).normalized().adjusted(-1, -1, 1, 1))
        for vertical, (start, n) in zip((False, True), lines, strict=True):
            label = f"{n} mm"
            text = QRectF(self.fontMetrics().boundingRect(label)).adjusted(-3, -2, 3, 2)
            rect, slot, point = place_label(
                start,
                c,
                text,
                vertical,
                QRectF(self.rect()).adjusted(2, 2, -2, -2),
                obstacles,
                self.slots.get(vertical) if self.drag else None,
            )
            self.slots[vertical] = slot
            self.callouts.append(rect)
            obstacles.append(rect.adjusted(-2, -2, 2, 2))
            if slot >= 14:
                p.drawLine(point, rect.center())
            p.fillRect(rect, QColor(self.theme.canvas))
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, label)

    def schematic(self, p: QPainter, part: Part) -> None:
        """Only flange, frame, opening and axial extent can come from the driver."""
        assert part.depth
        _, y, z = xyz(self.cabinet, part.mount)
        p.save()
        p.translate(self.frame.topLeft() + QPointF(z, y) * self.scale)
        p.rotate({"front": 0, "rear": 180, "top": 90, "bottom": -90}[part.mount.face])
        k = self.scale
        radius = (part.height or part.cut_height or 0) * k / 2
        opening = part.cut_height * k / 2 if part.cut_height else radius * 0.84
        depth = part.depth * k
        flange = (part.flange or 0) * k
        ink = p.pen().color()
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(ink, 1))
        if part.height:
            p.drawLine(QPointF(0, -radius), QPointF(0, radius))
            if flange:
                p.drawRect(QRectF(-flange, -radius, flange, 2 * radius))
        if part.cut_height:
            for sign in (-1, 1):
                p.drawLine(
                    QPointF(0, sign * opening),
                    QPointF(
                        min(depth, surface(self.cabinet, part.mount.face).near * k),
                        sign * opening,
                    ),
                )
        p.setPen(QPen(ink, 1, Qt.PenStyle.DashLine))
        magnet = opening * 0.56
        p.drawPolyline(
            QPolygonF(
                [
                    QPointF(0, -opening),
                    QPointF(depth * 0.65, -magnet),
                    QPointF(depth * 0.65, magnet),
                    QPointF(0, opening),
                ]
            )
        )
        if not part.radiator:
            p.drawRect(QRectF(depth * 0.65, -magnet, depth * 0.35, 2 * magnet))
        else:
            p.drawLine(QPointF(depth, -magnet), QPointF(depth, magnet))
        p.restore()

    def section(self, p: QPainter, part: Part) -> None:
        if (
            part.driver
            and part.depth
            and (part.height or part.cut_height)
            and part.mount.face not in ("left", "right")
        ):
            self.schematic(p, part)
            return
        bounds = part.bounds(self.cabinet)
        if not bounds:
            if part.depth:
                # The depth is known even if the opening is not.
                p.setPen(QPen(QColor(self.theme.muted), 1, Qt.PenStyle.DashLine))
                line = []
                for depth in (0.0, part.depth):
                    _, y, z = xyz(self.cabinet, part.mount, depth)
                    line.append(self.frame.topLeft() + QPointF(z, y) * self.scale)
                p.drawLine(line[0], line[1])

            return
        _, (top, bottom), (front, rear) = bounds
        k = self.scale
        rect = QRectF(
            self.frame.left() + k * front,
            self.frame.top() + k * top,
            k * (rear - front),
            k * (bottom - top),
        )
        p.setBrush(Qt.BrushStyle.NoBrush)
        if part.driver:
            p.setPen(QPen(p.pen().color(), 1, Qt.PenStyle.DashLine))
        p.drawRect(rect)
        if not part.driver and part.wall:
            delta = part.wall * k
            dx = 0.0 if part.mount.face in ("front", "rear") else delta
            dy = 0.0 if part.mount.face in ("top", "bottom") else delta
            p.drawRect(rect.adjusted(dx, dy, -dx, -dy))
