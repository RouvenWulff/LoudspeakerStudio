"""Selection-scoped construction controls and graphical brace gestures."""

from dataclasses import replace
from functools import partial
from typing import TYPE_CHECKING
from uuid import uuid4

from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent, QPainter
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.application.bracing import Proposal, host, propose, remove
from loudspeakerstudio.models import Project
from loudspeakerstudio.models.braces import KINDS, Brace, Cutout, automatic_hole, extent
from loudspeakerstudio.models.enclosure import Variant
from loudspeakerstudio.models.partitions import VIEWS

from . import brace_drawing
from .cabinet_canvas import Interactive
from .driver_assignment import Choice
from .enclosure_form import (
    choice_row,
    collapsible_section,
    hint_label,
    litres,
    numeric_row,
)

if TYPE_CHECKING:
    from .cabinet_components import Components


class BraceForm(QWidget):
    def __init__(self, panel: "Components") -> None:
        super().__init__()
        self.panel = panel
        self.session = panel.owner.session
        self.item: Brace | None = None
        self.drag: tuple[Project, Brace, QPointF, int] | None = None
        self.preview: Proposal | None = None
        self.busy = False
        form = QVBoxLayout(self)
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(5)
        self.name = QLineEdit()
        self.name.setMaxLength(100)
        self.name.setAccessibleName("Brace name")
        self.name.editingFinished.connect(self.rename)
        form.addWidget(self.name)
        self.kind = Choice("Brace type")
        self.kind.addItems([s + " brace" for s in KINDS])
        self.kind.currentIndexChanged.connect(self.change_kind)
        form.addLayout(choice_row("Type", self.kind))
        self.axis = Choice("Orientation")
        self.axis.currentIndexChanged.connect(self.orient)
        orientation = choice_row("Orientation", self.axis)
        first = orientation.itemAt(0)
        assert first
        self.orient_title = first.widget()
        form.addLayout(orientation)
        self.fields: dict[str, QSpinBox] = {}
        self.rows: dict[str, QWidget] = {}
        self.captions: dict[str, QLabel] = {}

        def field(layout: QVBoxLayout, key: str, title: str, low: int = 1) -> None:
            row = QWidget()
            grid = QGridLayout(row)
            grid.setContentsMargins(0, 0, 0, 0)
            control = QSpinBox()
            control.setRange(low, 10**9)
            control.setKeyboardTracking(False)
            control.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
            control.setAccessibleName(title)
            control.valueChanged.connect(partial(self.edit, key))
            numeric_row(grid, 0, title, control, "mm")
            self.fields[key] = control
            self.rows[key] = row
            entry = grid.itemAtPosition(0, 0)
            assert entry
            caption = entry.widget()
            assert isinstance(caption, QLabel)
            self.captions[key] = caption
            layout.addWidget(row)

        for coord in "XYZ":
            field(form, coord, "Position " + coord, 0)
        field(form, "thickness", "Thickness")
        field(form, "width", "Frame width")
        field(form, "radius", "Corner radius", 0)
        field(form, "dx", "Horizontal offset", -(10**9))
        field(form, "dy", "Vertical offset", -(10**9))
        self.individual = QWidget()
        edge_layout = QVBoxLayout(self.individual)
        edge_layout.setContentsMargins(0, 0, 0, 0)
        self.expand, edge_form = collapsible_section(
            edge_layout, "Individual frame widths"
        )
        for i, label in enumerate(("Left", "Right", "Top", "Bottom")):
            field(edge_form, str(i), label)
        reset = QPushButton("Use uniform width")
        reset.clicked.connect(self.uniform)
        edge_form.addWidget(reset)
        form.addWidget(self.individual)
        self.cut = QWidget()
        cut = QVBoxLayout(self.cut)
        cut.setContentsMargins(0, 0, 0, 0)
        self.index = Choice("Cutout")
        self.index.currentIndexChanged.connect(self.choose)
        cut.addLayout(choice_row("Cutout", self.index))
        buttons = QHBoxLayout()
        self.add = QPushButton("Add cutout")
        self.drop = QPushButton("Remove cutout")
        self.add.clicked.connect(self.add_cut)
        self.drop.clicked.connect(self.drop_cut)
        buttons.addWidget(self.add)
        buttons.addWidget(self.drop)
        cut.addLayout(buttons)
        self.shape = Choice("Shape")
        self.shape.addItems(["Round", "Rectangular"])
        self.shape.currentIndexChanged.connect(self.reshape)
        cut.addLayout(choice_row("Shape", self.shape))
        for key, label in (
            ("x", "Position X"),
            ("y", "Position Y"),
            ("width", "Width"),
            ("height", "Height"),
            ("radius", "Corner radius"),
        ):
            field(cut, "cut_" + key, label, 0 if key == "radius" else 1)
        form.addWidget(self.cut)
        self.detail = QPushButton("View plate face")
        self.detail.clicked.connect(self.show_plate)
        form.addWidget(self.detail)
        self.info = hint_label("")
        self.info.setTextFormat(Qt.TextFormat.PlainText)
        form.addWidget(self.info)
        self.warning = hint_label("")
        self.warning.setTextFormat(Qt.TextFormat.PlainText)
        self.warning.setObjectName("cabinetError")
        form.addWidget(self.warning)
        copy = QPushButton("Duplicate brace")
        copy.clicked.connect(self.duplicate)
        form.addWidget(copy)
        self.hide()

    def show_plate(self) -> None:
        if self.item:
            self.panel.owner.view.views.setCurrentIndex((5, 7, 1)[self.item.axis])

    def bind(self, v: Variant) -> None:
        b = next((x for x in v.braces if x.id == self.panel.scene.uid), None)
        changed = not self.item or not b or self.item.id != b.id
        if self.drag and (changed or self.drag[0] is not self.session.project):
            self.cancel()
        self.item = b
        self.setVisible(b is not None)
        if not b:
            return
        self.busy = True
        if changed:
            self.expand.setChecked(bool(b.edges))
        self.name.setPlaceholderText(b.kind + " brace")
        self.name.setToolTip("Optional brace name")
        self.name.setText(b.name)
        self.kind.setCurrentIndex(KINDS.index(b.kind))
        bar = b.kind == "Bar"
        window = b.kind == "Window"
        self.axis.clear()
        if isinstance(self.orient_title, QLabel):
            self.orient_title.setText("Direction" if bar else "Orientation")
        self.axis.addItems(
            ["Left to right", "Top to bottom", "Front to rear"]
            if bar
            else ["Vertical", "Horizontal", "Parallel to baffle"]
        )
        self.axis.setCurrentIndex(b.axis)

        def show(key: str, value: int, visible: bool, title: str = "") -> None:
            self.rows[key].setVisible(visible)
            self.fields[key].setValue(value)
            if title:
                self.fields[key].setAccessibleName(title)
                self.captions[key].setText(title)

        for i, key in enumerate("XYZ"):
            show(key, b.point[i], (i != b.axis) == bar)
        show("thickness", b.thickness, True)
        show(
            "width",
            b.width,
            b.kind != "Shelf" and not (window and b.edges),
            "Frame width" if window else "Width" if bar else "Bar width",
        )
        show("radius", b.radius, window)
        show("dx", b.dx, b.kind == "Cross")
        show("dy", b.dy, b.kind == "Cross")
        self.individual.setVisible(window)
        for i, value in enumerate(b.edges or (b.width,) * 4):
            show(
                str(i),
                value,
                True,
                (
                    ("Front", "Rear", "Top", "Bottom")
                    if b.axis == 0
                    else ("Left", "Right", "Front", "Rear")
                    if b.axis == 1
                    else ("Left", "Right", "Top", "Bottom")
                )[i],
            )
        self.detail.setVisible(window or b.kind == "Shelf")
        self.cut.setVisible(b.kind == "Shelf")
        index = 0 if changed else self.index.currentIndex()
        self.index.clear()
        self.index.addItems(
            [
                f"{i + 1} · " + ("Round" if h.circular else "Rectangle")
                for i, h in enumerate(b.holes)
            ]
        )
        self.index.setCurrentIndex(min(max(0, index), len(b.holes) - 1))
        self.drop.setEnabled(len(b.holes) > 1)
        self.add.setEnabled(len(b.holes) < 64)
        self.busy = False
        self.choose(self.index.currentIndex())
        assembly = self.panel.scene.assembly
        s = assembly.stock.get(b.id)
        lines = []
        if s:
            u, v_axis = b.plane
            if bar:
                lines.append(f"Length · {extent(s.bounds[b.axis]):.0f} mm")
            else:
                lines.append(
                    f"Outer dimensions · {extent(s.bounds[u]):.0f} × "
                    f"{extent(s.bounds[v_axis]):.0f} mm"
                )
                if window:
                    h = s.openings[0]
                    lines.append(f"Opening · {extent(h.x):.0f} × {extent(h.y):.0f} mm")
                area = (
                    extent(s.bounds[u]) * extent(s.bounds[v_axis])
                    - s.volume * 10**9 / b.thickness
                )
                lines.append(f"Open area · {area / 100:.2f} cm²")
            lines.append(f"Displacement · {s.volume * 1000:.2f} L")
        if self.panel.box.bracing and not v.include_manual:
            lines.append("Manual bracing excluded. See Displacement to add it.")
        if any(not p.bounds(self.panel.box) for p in self.panel.scene.parts):
            lines.append("Incomplete part dimensions · verify clearances.")
        self.info.setText("\n".join(lines))
        self.message(assembly.errors.get(b.id, ""))

    def message(self, msg: str) -> None:
        self.warning.setText(msg)
        self.warning.setVisible(bool(msg))

    def choose(self, i: int) -> None:
        if self.busy or not self.item or not 0 <= i < len(self.item.holes):
            return
        self.busy = True
        h = self.item.holes[i]
        self.shape.setCurrentIndex(0 if h.circular else 1)
        self.captions["cut_width"].setText("Diameter" if h.circular else "Width")
        self.fields["cut_width"].setAccessibleName(self.captions["cut_width"].text())
        for attr in ("x", "y", "width", "height", "radius"):
            self.fields["cut_" + attr].setValue(getattr(h, attr))
            self.rows["cut_" + attr].setVisible(
                not h.circular or attr not in ("height", "radius")
            )
        self.busy = False
        self.panel.scene.changed.emit()

    def commit(self, b: Brace) -> None:
        if self.busy or b == self.item:
            return
        proposal = propose(self.session.project, b)
        if proposal.error and not (self.item and replace(self.item, name=b.name) == b):
            raise ValueError(proposal.error)
        self.session.edit_enclosure(proposal.project.enclosures, "Edit Brace")

    def reject(self, exc: ValueError) -> None:
        v = self.session.project.enclosures.variant
        if v:
            self.bind(v)
        self.message(str(exc))

    def edit(self, key: str, value: int) -> None:
        b = self.item
        if not b or self.busy:
            return
        try:
            if key in "XYZ":
                b = b.at("XYZ".index(key), value)
            elif key.isdigit():
                widths = list(b.edges or (b.width,) * 4)
                widths[int(key)] = value
                b = replace(b, edges=tuple(widths))
            elif key.startswith("cut_"):
                i = self.index.currentIndex()
                if i < 0:
                    return
                h = b.holes[i]
                if key == "cut_width" and h.circular:
                    h = replace(h, width=value, height=value)
                else:
                    h = (
                        replace(h, x=value)
                        if key == "cut_x"
                        else replace(h, y=value)
                        if key == "cut_y"
                        else replace(h, width=value)
                        if key == "cut_width"
                        else replace(h, height=value)
                        if key == "cut_height"
                        else replace(h, radius=value)
                    )
                b = with_hole(b, i, h)
            else:
                b = (
                    replace(b, width=value)
                    if key == "width"
                    else replace(b, thickness=value)
                    if key == "thickness"
                    else replace(b, radius=value)
                    if key == "radius"
                    else replace(b, dx=value)
                    if key == "dx"
                    else replace(b, dy=value)
                )
            self.commit(b)
        except ValueError as exc:
            self.reject(exc)

    def uniform(self) -> None:
        if self.item:
            try:
                self.commit(replace(self.item, edges=()))
            except ValueError as exc:
                self.reject(exc)

    def rename(self) -> None:
        if self.item and not self.busy:
            try:
                self.commit(replace(self.item, name=self.name.text().strip()))
            except ValueError as exc:
                self.reject(exc)

    def add_cut(self) -> None:
        b = self.item
        v = self.session.project.enclosures.variant
        if b and v:
            try:
                hole = automatic_hole(host(v, self.panel.box, b.room), b)
                self.commit(replace(b, holes=(*b.holes, hole)))
                self.index.setCurrentIndex(len(b.holes))
            except ValueError as exc:
                self.reject(exc)

    def drop_cut(self) -> None:
        b = self.item
        if b and len(b.holes) > 1:
            i = self.index.currentIndex()
            try:
                self.commit(replace(b, holes=b.holes[:i] + b.holes[i + 1 :]))
            except ValueError as exc:
                self.reject(exc)

    def reshape(self, shape: int) -> None:
        b = self.item
        i = self.index.currentIndex()
        if b and not self.busy and i >= 0:
            h = b.holes[i]
            try:
                self.commit(
                    with_hole(
                        b,
                        i,
                        replace(h, circular=False)
                        if shape
                        else Cutout(h.x, h.y, h.width, h.width),
                    )
                )
            except ValueError as exc:
                self.reject(exc)

    def change_kind(self, i: int) -> None:
        b = self.item
        v = self.session.project.enclosures.variant
        if self.busy or not b or not v:
            return
        try:
            b = replace(b, kind=KINDS[i])
            if b.kind == "Shelf" and not b.holes:
                b = replace(
                    b, holes=(automatic_hole(host(v, self.panel.box, b.room), b),)
                )
            self.commit(b)
        except ValueError as exc:
            self.reject(exc)

    def orient(self, i: int) -> None:
        if self.item and not self.busy:
            try:
                self.commit(replace(self.item, axis=i))
            except ValueError as exc:
                self.reject(exc)

    def duplicate(self) -> None:
        if self.item:
            self.panel.tools.brace(self.item.kind, replace(self.item, id=uuid4()))

    def delete(self) -> None:
        d = self.session.project.enclosures
        v = d.variant
        if self.item and v:
            self.session.edit_enclosure(
                d._update(remove(v, self.item.id)), "Delete Brace"
            )
            self.panel.select(None)

    def nudge(self, d: Interactive, x: int, y: int) -> None:
        if self.item:
            try:
                self.commit(shift(self.item, d, x, y, -1))
            except ValueError as exc:
                self.reject(exc)

    def cancel(self) -> None:
        self.drag = None
        self.preview = None
        self.panel.scene.changed.emit()

    def gesture(self, d: Interactive, event: QMouseEvent) -> bool:
        kind = event.type()
        point = event.position()
        if self.drag:
            base, b, origin, index = self.drag
            if base is not self.session.project or not d.scale:
                self.cancel()
                return True
            if kind in (QEvent.Type.MouseMove, QEvent.Type.MouseButtonRelease):
                delta = (point - origin) / d.scale
                try:
                    candidate = shift(b, d, round(delta.x()), round(delta.y()), index)
                    self.preview = propose(base, candidate) if candidate != b else None
                    if self.preview:
                        s = self.preview.assembly.stock.get(b.id)
                        self.panel.tools.hint(
                            self.preview.error
                            or (
                                f"{s.volume * 1000:.2f} L · "
                                f"Net {litres(self.preview.net)}"
                                if s
                                else ""
                            )
                        )
                except ValueError as exc:
                    self.preview = None
                    self.panel.tools.hint(str(exc))
                self.panel.scene.changed.emit()
                if kind == QEvent.Type.MouseButtonRelease:
                    result = self.preview
                    self.cancel()
                    self.panel.owner.view._legend()
                    if result and not result.error:
                        self.session.edit_enclosure(
                            result.project.enclosures, "Move Brace"
                        )
                    elif result:
                        self.message(result.error)
                return True
        if (
            kind == QEvent.Type.MouseButtonPress
            and event.button() == Qt.MouseButton.LeftButton
        ):
            hit = brace_drawing.hit(d, point)
            if hit and (hit[0].brace == self.item or not d.hit(point)):
                stock, index = hit
                self.panel.select(stock.brace.id)
                d.setFocus()
                if index >= 0:
                    self.index.setCurrentIndex(index)
                if self.item:
                    self.drag = (self.session.project, self.item, point, index)
                return True
        return False

    def paint(self, d: Interactive, p: QPainter) -> None:
        if self.item:
            assembly = (
                self.preview.assembly if self.preview else self.panel.scene.assembly
            )
            stock = assembly.stock.get(
                self.item.id
            ) or self.panel.scene.assembly.stock.get(self.item.id)
            if stock:
                brace_drawing.paint(
                    d,
                    p,
                    stock,
                    True,
                    bool(self.preview.error)
                    if self.preview
                    else self.item.id in assembly.errors,
                    bool(self.preview),
                    self.index.currentIndex() if self.item.kind == "Shelf" else -1,
                )


def with_hole(b: Brace, i: int, h: Cutout) -> Brace:
    return replace(b, holes=(*b.holes[:i], h, *b.holes[i + 1 :]))


def shift(b: Brace, d: Interactive, x: int, y: int, index: int) -> Brace:
    delta = [0, 0, 0]
    for axis, value in zip(VIEWS[d.face][:2], (x, y), strict=True):
        delta[abs(axis) - 1] = value if axis > 0 else -value
    if index >= 0:
        u, v = b.plane
        h = b.holes[index]
        return with_hole(b, index, replace(h, x=h.x + delta[u], y=h.y + delta[v]))
    for i in b.plane if b.kind == "Bar" else (b.axis,):
        b = b.at(i, b.point[i] + delta[i])
    return b
