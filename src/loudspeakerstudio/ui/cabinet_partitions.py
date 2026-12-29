"""Context editors for physical subdivisions and displacement owners."""

from dataclasses import replace
from functools import partial
from typing import TYPE_CHECKING
from uuid import UUID

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import (
    QGridLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.application.chambers import (
    add_internal,
    change_wall,
    ledger,
    split,
    structure,
)
from loudspeakerstudio.models.cabinet import EXTRAS
from loudspeakerstudio.models.enclosure import Variant, VolumeMode
from loudspeakerstudio.models.partitions import Partition

from .cabinet_internal import InternalForm
from .driver_assignment import Choice
from .enclosure_form import choice_row, hint_label, litres, numeric_row
from .submenus import add_submenu
from .wheel import bind_wheel, wheel_on_focus

if TYPE_CHECKING:
    from .cabinet_components import Components


class Structures(QWidget):
    def __init__(self, parent: "Components") -> None:
        super().__init__()
        self.panel = parent
        self.scene = parent.scene
        self.e = parent.owner
        self.wall: Partition | None = None
        self.bound: UUID | None = None
        form = QVBoxLayout(self)
        form.setContentsMargins(0, 0, 0, 0)
        self.room = QWidget()
        grid = QGridLayout(self.room)
        grid.setContentsMargins(0, 0, 0, 0)
        self.name = QLineEdit()
        self.name.setAccessibleName("Chamber name")
        self.name.editingFinished.connect(self.rename)
        numeric_row(grid, 0, "Chamber name", self.name)
        self.space = hint_label("")
        grid.addWidget(self.space, 1, 0, 1, 3)
        self.e.context_layout.addWidget(self.room)
        self.inner = InternalForm(parent)
        self.e.inputs.inner_layout.addWidget(self.inner)
        self.editor = QWidget()
        wall = QVBoxLayout(self.editor)
        wall.setContentsMargins(0, 0, 0, 0)
        self.title = QLabel()
        self.title.setWordWrap(True)
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        wall.addWidget(self.title)
        self.orientation = Choice("Orientation")
        self.orientation.addItems(["Horizontal", "Vertical"])
        self.orientation.currentIndexChanged.connect(self.edit)
        wall.addLayout(choice_row("Orientation", self.orientation))
        numbers = QGridLayout()
        wall.addLayout(numbers)
        self.position = wheel_on_focus(QSpinBox())
        self.thickness = wheel_on_focus(QSpinBox())
        for i, (label, control) in enumerate(
            (("Position", self.position), ("Thickness", self.thickness))
        ):
            control.setRange(1, 10**9)
            control.setKeyboardTracking(False)
            control.setAccessibleName(label)
            numeric_row(numbers, i, label, control, "mm")
            control.valueChanged.connect(self.edit)
        self.position.setToolTip(
            "Leading edge from cabinet top or left, viewed from front."
        )
        self.remove = QPushButton("Remove partition")
        self.remove.setToolTip(
            "Unite both air volumes and preserve the installed hardware."
        )
        self.remove.clicked.connect(self.drop)
        wall.addWidget(self.remove)
        form.addWidget(self.editor)
        self.error = hint_label("")
        self.error.setObjectName("cabinetError")
        form.addWidget(self.error)
        self.error.hide()
        self.targets = QWidget()
        rows = QVBoxLayout(self.targets)
        rows.setContentsMargins(0, 0, 0, 0)
        self.owners = []
        for i, key in enumerate(EXTRAS):
            choice = Choice(key.title() + " allocation")
            label = "Manual bracing" if key == "bracing" else key.title()
            rows.addLayout(choice_row(label + " in", choice))
            choice.currentIndexChanged.connect(partial(self.assign, i))
            self.owners.append(choice)
        self.breakdown = hint_label("")
        self.breakdown.setTextFormat(Qt.TextFormat.PlainText)
        rows.addWidget(self.breakdown)
        self.e.inputs.allocation.addWidget(self.targets)
        self.scene.wall_commit.connect(self.commit)
        self.scene.wall_preview.connect(self.drag_preview)

    def options(self, menu: QMenu, v: Variant) -> None:
        c = v.chamber
        if not c or (not v.shell and c.volume_mode == VolumeMode.NET):
            return
        box = v.shell or c.cabinet
        cells = structure(v).cells
        if not box.geometry().clear:
            return
        if cells and c.id not in cells:
            parents = add_submenu(menu, "Add internal chamber")
            for item in v.chambers:
                if item.id in cells:
                    parents.addAction("Inside " + item.name).triggered.connect(
                        partial(self.attach_here, item.id, c.id)
                    )
            return
        group = add_submenu(menu, "Add partition")
        free = [room for room in v.chambers if room.id != c.id and room.id not in cells]
        if c.id in structure(v).envelopes:
            group.setEnabled(False)
        if free:
            chamber_menu = add_submenu(menu, "Add internal chamber")
            for room in free:
                chamber_menu.addAction(room.name).triggered.connect(
                    partial(self.enclose, room.id)
                )
            chamber_menu.addAction("New chamber").triggered.connect(
                partial(self.enclose, None)
            )
        else:
            menu.addAction("Add internal chamber").triggered.connect(
                partial(self.enclose, None)
            )
        for horizontal, title in ((True, "Horizontal"), (False, "Vertical")):
            if free:
                sub = add_submenu(group, title)
                for room in free:
                    sub.addAction(room.name).triggered.connect(
                        partial(self.add, horizontal, room.id)
                    )
                sub.addAction("New chamber").triggered.connect(
                    partial(self.add, horizontal, None)
                )
            else:
                group.addAction(title).triggered.connect(
                    partial(self.add, horizontal, None)
                )

    def attach_here(self, parent: UUID, other: UUID) -> None:
        self.enclose(other, parent=parent)

    def enclose(self, other: UUID | None, *, parent: UUID | None = None) -> None:
        old = self.e.designs
        project = self.e.edits.project
        if parent:
            project = replace(project, enclosures=old.select_chamber(parent))
        self.e._edit("Add Internal Chamber", lambda: add_internal(project, other))
        if old != self.e.designs and self.e.designs.chamber:
            room = self.e.designs.chamber
            self.panel.select(room.id)
            if other and old.variant:
                prev = next(c for c in old.variant.chambers if c.id == other)
                if prev.volume and prev.volume.manual_m3 and room.volume:
                    prior = litres(prev.volume.manual_m3)
                    actual = litres(room.volume.manual_m3)
                    if prior != actual:
                        self.inner.message(
                            f"Previous target {prior} · check actual {actual}."
                        )
            self.e.viewport_scroll.verticalScrollBar().setValue(0)

    def add(self, horizontal: bool, other: UUID | None) -> None:
        e = self.e
        old = e.designs
        e._edit("Add Partition", lambda: split(e.edits.project, horizontal, other))
        v = e.designs.variant
        if v and v.partitions and e.designs != old:
            self.panel.select(v.partitions[-1].id)

    def rename(self) -> None:
        c = self.e.designs.chamber
        v = self.e.designs.variant
        if not v or not c or self.bound != c.id or not self.name.isModified():
            return
        name = self.name.text().strip()
        if not name or any(
            k.id != c.id and k.name.casefold() == name.casefold() for k in v.chambers
        ):
            self.name.setText(c.name)
            self.message("Enter a unique chamber name.")
            return
        self.e._edit("Rename Chamber", lambda: self.e.designs.rename_chamber(name))

    def message(self, text: str) -> None:
        self.error.setText(text)
        self.error.setVisible(bool(text))
        if text:
            self.show()

    def assign(self, index: int) -> None:
        v = self.e.designs.variant
        if v and v.owners:
            ids = list(v.owners)
            ids[index] = self.owners[index].currentData()
            self.e._edit(
                "Assign Displacement",
                lambda: self.e.designs._update(replace(v, owners=tuple(ids))),
            )

    def drop(self) -> None:
        self.panel.tools.delete()

    def drag_preview(self, w: Partition) -> None:
        self.preview(w)
        v = self.e.designs.variant
        if v and v.partitions:
            self.e.partition_balance(replace(v, partitions=self.scene.walls))

    def preview(self, w: Partition) -> None:
        bind_wheel(self.position, w.id)
        bind_wheel(self.thickness, w.id)
        with (
            QSignalBlocker(self.position),
            QSignalBlocker(self.thickness),
            QSignalBlocker(self.orientation),
        ):
            self.position.setValue(w.position)
            self.thickness.setValue(w.thickness)
            self.orientation.setCurrentIndex(int(not w.horizontal))

    def edit(self) -> None:
        if self.wall:
            self.commit(
                replace(
                    self.wall,
                    position=self.position.value(),
                    thickness=self.thickness.value(),
                    horizontal=self.orientation.currentIndex() == 0,
                )
            )

    def commit(self, w: Partition) -> None:
        try:
            d = change_wall(self.e.edits.project, w)
            self.e.edits.edit_enclosure(d, "Edit Partition")
        except ValueError as exc:
            self.message(str(exc))
            if self.wall:
                self.preview(self.wall)

    def bind(self, v: Variant) -> None:
        c = v.chamber
        self.message("")
        self.wall = next((w for w in v.partitions if w.id == self.scene.uid), None)
        self.editor.setVisible(bool(self.wall))
        names = {k.id: k.name for k in v.chambers}
        cells = self.scene.layout.cells
        self.room.setVisible(bool(c and len(names) > 1 and not self.wall))
        self.inner.bind(v)
        self.targets.setVisible(bool(cells))
        self.e.inputs.displacement_hint.setText(
            (f"{c.name} · " if c and cells else "")
            + "Clear overrides to use driver data. Missing values count as zero."
            + (" Extras apply to the shared cabinet." if v.shell and not cells else "")
        )
        if cells:
            records = []
            layout = self.scene.layout
            accounts = ledger(self.e.edits.project, v)
            for i, board in enumerate(layout.boards.values(), 1):
                records.append(f"Partition {i} · {litres(board.gross)}")
            for inner in v.internals:
                records.append(
                    f"{names[inner.source]} → {names[inner.other]} · "
                    f"{litres(layout.envelopes[inner.other].gross)} incl. "
                    f"{litres(layout.material(inner.other))} panels"
                )
            for uid, account in accounts.items():
                groups = [
                    f"{label} {litres(amount)}"
                    for label, amount in (
                        ("Drivers", account.drivers),
                        ("Radiators", account.radiators),
                        ("Ports", account.ducts),
                        ("Braces", self.scene.assembly.material(uid)),
                        ("Extras", account.extras - self.scene.assembly.material(uid)),
                    )
                    if amount
                ]
                if account.missing:
                    groups.append("Incomplete")
                if groups:
                    records.append(names[uid] + " · " + " · ".join(groups))
            self.breakdown.setText(
                "Calculated · already deducted\n" + "\n".join(records)
            )
            if c and c.id in accounts:
                self.e.inputs.show_port_volume(accounts[c.id].ducts)
            self.owners[0].setEnabled(not v.braces or v.include_manual)
            for choice, owner in zip(self.owners, v.owners, strict=True):
                with QSignalBlocker(choice):
                    choice.clear()
                    for uid in cells:
                        choice.addItem(names[uid], uid)
                    choice.setCurrentIndex(choice.findData(owner))
        if self.wall:
            w = self.wall
            affected = [
                names[k] for k in cells if w.id in self.scene.layout.adjacent(k)
            ]
            board = self.scene.layout.boards[w.id]
            accounts = ledger(self.e.edits.project, v)
            size = (
                (board.right - board.left)
                if w.horizontal
                else (board.bottom - board.top)
            )
            air = " · ".join(
                f"{names[k]} {litres(accounts[k].net)}"
                for k in cells
                if names[k] in affected
            )
            self.title.setText(f"Partition · {size:g} × {board.depth:g} mm\n" + air)
            self.preview(w)
        if c:
            self.bound = c.id
            if self.name.text() != c.name:
                self.name.setText(c.name)
            cell = cells.get(c.id)
            self.space.setVisible(
                bool(cell and c.id not in self.scene.layout.envelopes)
            )
            self.space.setText(
                f"{cell.right - cell.left:.0f} × {cell.bottom - cell.top:.0f}"
                f" × {cell.depth:.0f} mm · "
                f"{litres(self.scene.layout.gross(c.id))} gross"
                if cell
                else ""
            )
        self.setVisible(bool(self.wall or not self.error.isHidden()))
