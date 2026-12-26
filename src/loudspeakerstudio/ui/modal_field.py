"""Placement-only cabinet projections and frozen mounting centres."""

from uuid import UUID

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QToolButton, QVBoxLayout, QWidget

from loudspeakerstudio.application.construction import components
from loudspeakerstudio.models.enclosure import Mount
from loudspeakerstudio.models.project import Project
from loudspeakerstudio.models.volume import bracing

from .appearance import Theme, symbol, title_font
from .cabinet_drawing import CabinetDrawings, Drawing
from .curve_styles import driver
from .driver_assignment import Choice


class SectionDrawing(Drawing):
    owner: "Shape"

    def mousePressEvent(self, event: QMouseEvent) -> None:
        # Never enter construction tools or move an internal wall in this view.
        self.origin = event.position()
        self.start_point = event.globalPosition()
        self.before_pan = QPointF(self.pan)
        self.started = False
        part = self.hit(self.origin)
        if (
            event.button() == Qt.MouseButton.LeftButton
            and part
            and part.chamber == self.owner.chamber
        ):
            self.scene.selected.emit(part.id)
            if self.view:
                self.drag = part.mount
        elif event.button() in (Qt.MouseButton.MiddleButton, Qt.MouseButton.LeftButton):
            self.panning = self.zoom > 1
        self.setFocus()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self.drag or self.panning:
            super().mouseMoveEvent(event)
            return
        part = self.hit(event.position())
        active = bool(part and part.chamber == self.owner.chamber)
        self.setCursor(
            Qt.CursorShape.OpenHandCursor if active else Qt.CursorShape.ArrowCursor
        )
        tip = "Wheel to zoom · Drag to pan"
        if part:
            tip = part.name + " · " + part.mount.face.title() + "\n" + tip
            if active:
                tip += "\nDrag on the mounting face · Alt disables snapping"
        self.setToolTip(tip + "\nDashed construction envelopes are schematic.")

    def paint_rooms(self, p: QPainter) -> None:
        super().paint_rooms(p)
        if not self.view:
            return
        p.save()
        for mount in self.owner.references:
            part = self.scene.part(mount.id)
            if not part or part.mount == mount or mount.face != self.face:
                continue
            center = self.centre(mount)
            p.setPen(QPen(driver(1, self.theme), 1.5, Qt.PenStyle.DashLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(center, 7, 7)
            p.drawLine(center - QPointF(10, 0), center + QPointF(10, 0))
            p.drawLine(center - QPointF(0, 10), center + QPointF(0, 10))
        p.restore()


class Shape(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.references: tuple[Mount, ...] = ()
        self.chamber: UUID | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        header = QWidget()
        header.setObjectName("cabinetBar")
        head = QHBoxLayout(header)
        head.setContentsMargins(9, 0, 4, 0)
        title = QLabel("Cabinet drawing")
        title.setFont(title_font())
        head.addWidget(title)
        layout.addWidget(header)
        self.plane = Choice("Cabinet view")
        self.plane.addItems(
            [
                "Combined",
                "Front",
                "Side Section",
                "Rear",
                "Left",
                "Right",
                "Top",
                "Bottom",
            ]
        )
        head.addWidget(self.plane, 1)
        self.fit = QToolButton()
        self.fit.setToolTip("Fit to View")
        self.fit.setAutoRaise(True)
        self.fit.clicked.connect(self.reset)
        head.addWidget(self.fit)
        self.caption = QLabel()
        self.caption.setWordWrap(True)
        self.caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.caption, 1)
        self.canvas = CabinetDrawings(SectionDrawing)
        self.canvas.setToolTip("Drag a component on its mounting face")
        for d in self.canvas.drawings:
            assert isinstance(d, SectionDrawing)
            d.owner = self
        self.field = self.canvas.drawings[0]
        self.scene = self.canvas.scene
        layout.addWidget(self.canvas, 1)
        self.plane.currentIndexChanged.connect(self.canvas.arrange)
        self.canvas.hide()

    def apply_theme(self, t: Theme) -> None:
        self.fit.setIcon(symbol("cabinet-fit", t))
        for d in self.canvas.drawings:
            d.theme = t
            d.update()

    def reset(self) -> None:
        self.canvas.camera(1.0, QPointF())

    def construct(self, p: Project | None, message: str) -> None:
        self.caption.setText(message)
        self.caption.setVisible(p is None)
        for widget in (self.canvas, self.fit, self.plane):
            widget.setVisible(p is not None)
        if not p:
            self.scene.parts = []
            self.scene.uid = None
            self.chamber = None
            return
        v, c = p.enclosures.variant, p.enclosures.chamber
        assert v and c
        changed = self.chamber != c.id
        self.chamber = c.id
        box = v.shell or c.cabinet
        for d in self.canvas.drawings:
            d.cabinet = box
            d.geometry_data = box.geometry()
        self.scene.assembly = bracing(v, box)
        self.scene.bind(box, components(p, v, box), None, v.partitions, v.internals)
        if changed:
            self.reset()
        self.canvas.arrange(self.plane.currentIndex())
