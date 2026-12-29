"""Progressive component list, assignment actions and selection inspector."""

from collections import Counter
from dataclasses import replace
from functools import partial
from typing import TYPE_CHECKING
from uuid import UUID

from PySide6.QtCore import QSignalBlocker, Qt, QTimer
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QSpinBox,
    QToolButton,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.application.bracing import inspect
from loudspeakerstudio.application.cabinet_edit import (
    drop_room,
    linked,
    primary,
    remove_port,
)
from loudspeakerstudio.application.construction import (
    components,
)
from loudspeakerstudio.application.rooms import destination
from loudspeakerstudio.models.cabinet import PANELS, Cabinet
from loudspeakerstudio.models.enclosure import (
    MAX_OPENINGS,
    Mount,
    Principle,
    Role,
    Variant,
    VolumeDefinition,
    VolumeMode,
)
from loudspeakerstudio.models.mounting import Check, check_room, surface
from loudspeakerstudio.models.volume import effective_volume

from .appearance import title_font
from .brace_editor import BraceForm
from .cabinet_partitions import Structures
from .cabinet_tools import CabinetTools
from .cabinet_tree import ComponentRow, ComponentTree
from .driver_assignment import Choice
from .enclosure_form import choice_row, litres, numeric_row, section_toggle
from .enclosure_selection import PRINCIPLES
from .submenus import add_submenu, clear_commands
from .wheel import bind_wheel, wheel_on_focus

if TYPE_CHECKING:
    from .enclosure import EnclosureWorkspace


class Components(QWidget):
    def __init__(self, owner: "EnclosureWorkspace") -> None:
        super().__init__()
        self.owner = owner
        self.scene = owner.view.strip.scene
        self.box = Cabinet()
        self.collapsed: set[UUID] = set()
        self.items: dict[UUID, QTreeWidgetItem] = {}
        self.cabinet: ComponentRow | None = None
        self.design_id: UUID | None = None
        self.positions: dict[UUID, int] = {}
        self.roots: dict[UUID, QTreeWidgetItem] = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 0, 10, 0)
        layout.setSpacing(4)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        head = QHBoxLayout()
        self.expand = section_toggle("Components")
        head.addWidget(self.expand)
        head.addStretch()
        self.add = QToolButton()
        self.add.setAccessibleName("Add component")
        self.add.setToolTip("Add component")
        self.add.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.menu = QMenu(self.add)
        self.menu.aboutToShow.connect(self.actions_for_selection)
        self.add.setMenu(self.menu)
        head.addWidget(self.add)
        layout.addLayout(head)
        self.tree = ComponentTree(self)
        self.tree.currentItemChanged.connect(self.pick_row)
        self.tree.itemCollapsed.connect(self.collapse)
        self.tree.itemExpanded.connect(self.expand_group)
        self.expand.toggled.connect(self.tree.setVisible)
        self.expand.toggled.connect(self.highlight)
        layout.addWidget(self.tree)
        self.details = QWidget()
        self.structures = Structures(self)
        self.structures.hide()
        self.brace_form = BraceForm(self)
        self.tree_key: object = None
        form = QVBoxLayout(self.details)
        form.setContentsMargins(0, 2, 0, 0)
        form.setSpacing(4)
        row = QHBoxLayout()
        self.photo = QLabel()
        row.addWidget(self.photo)
        self.name = QLabel()
        self.name.setWordWrap(True)
        self.name.setTextFormat(Qt.TextFormat.PlainText)
        self.name.setFont(title_font())
        row.addWidget(self.name, 1)
        self.remove = QToolButton()
        self.remove.setToolTip("Remove this instance")
        self.remove.clicked.connect(lambda: self.tools.delete())
        row.addWidget(self.remove)
        form.addLayout(row)
        self.face = Choice("Mounting surface")
        self.face.addItems([s.title() for s in PANELS])
        self.face.currentIndexChanged.connect(self.change_face)
        form.addLayout(choice_row("Mounting surface", self.face))
        grid = QGridLayout()
        form.addLayout(grid)
        self.axes = []
        for i, key in enumerate(("X", "Y")):
            field = wheel_on_focus(QSpinBox())
            field.setRange(-(10**9), 10**9)
            field.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
            field.setKeyboardTracking(False)
            field.setAccessibleName("Position " + key)
            field.valueChanged.connect(self.position)
            self.axes.append(field)
            numeric_row(grid, i, "Position " + key, field, "mm")
        centres = QHBoxLayout()
        for i, title in enumerate(("Center X", "Center Y")):
            button = QPushButton(title)
            button.clicked.connect(partial(self.center, i))
            centres.addWidget(button)
        form.addLayout(centres)
        self.info = QLabel()
        self.info.setWordWrap(True)
        self.info.setTextFormat(Qt.TextFormat.PlainText)
        form.addWidget(self.info)
        self.mechanical = QPushButton("Mechanical parameters…")
        self.mechanical.clicked.connect(self.parameters)
        form.addWidget(self.mechanical)
        self.scene.selected.connect(self.select)
        self.scene.moved.connect(self.move_part)
        self.scene.preview.connect(self.preview_move)
        self.scene.inner_preview.connect(self.restore_metrics)
        self.details.hide()
        self.tools: CabinetTools = CabinetTools(self)
        self.expand.setChecked(True)

    def restore_metrics(self) -> None:
        v = self.owner.designs.variant
        if v and self.scene.internals == v.internals:
            self.owner.partition_balance(v)

    def parameters(self) -> None:
        p = self.scene.part(self.scene.uid)
        if p and p.driver:
            self.owner.parameters_requested.emit(p.driver)

    def actions_for_selection(self) -> None:
        clear_commands(self.menu)
        e = self.owner
        c = e.designs.chamber
        v = e.designs.variant
        if not v or not c:
            return

        def add_group(title: str, role: Role, back: bool = False) -> None:
            group = add_submenu(self.menu, title)
            for label, action in (
                ("From Project…", "new"),
                ("From Library…", "library"),
                ("Quick Entry…", "quick"),
            ):
                group.addAction(label).triggered.connect(
                    partial(e.request_component, action, role, back)
                )

        if not c.drivers:
            add_group("Add driver", Role.DRIVER)
        elif not c.mixed:
            self.menu.addAction("Add identical driver").triggered.connect(
                lambda: e._edit(
                    "Add Identical Driver",
                    lambda: e.designs.quantity(len(c.drivers) + 1).keep_dimensions(),
                )
            )
        if v.shell or len(v.chambers) == 1:
            add_group("Add sealed-back driver", Role.DRIVER, True)
            if (
                c.volume_mode == VolumeMode.NET
                and not v.constructed
                and not v.independent
            ):
                self.menu.addAction("Add chamber").triggered.connect(self.new_chamber)
            self.structures.options(self.menu, v)
        if c.principle == Principle.REFLEX and c.port.count < MAX_OPENINGS:
            self.menu.addAction("Add bass reflex port").triggered.connect(
                self.more_ports
            )
        if c.principle == Principle.PASSIVE:
            if not c.radiators:
                add_group("Add passive radiator", Role.RADIATOR)
            elif c.radiators and not c.legacy_radiators:
                self.menu.addAction("Add identical radiator").triggered.connect(
                    partial(e._radiator_count, len(c.radiators) + 1)
                )
        if (
            v.shell
            and len(v.chambers) > 1
            and not c.instances
            and c.id != primary(v)
            and not linked(e.edits.project, c.id)
            and c.id not in self.scene.layout.cells
        ):
            self.menu.addAction("Remove empty chamber").triggered.connect(
                self.drop_chamber
            )

    def new_chamber(self) -> None:
        e = self.owner
        previous = e.session.project
        c = e.designs.chamber
        if not c or c.volume_mode != VolumeMode.NET:
            return
        e._edit(
            "Add Chamber",
            lambda: e.designs.add_chamber().set_volume(
                VolumeDefinition(VolumeMode.NET, None)
            ),
        )
        if e.session.project is not previous and e.designs.chamber:
            self.select(e.designs.chamber.id)

    def drop_chamber(self) -> None:
        e = self.owner
        e._edit("Remove Chamber", lambda: drop_room(e.edits.project))

    def more_ports(self) -> None:
        e = self.owner
        c = e.designs.chamber
        if c:
            e._edit(
                "Add Port",
                lambda: e.designs.set_tuning(
                    c.resize_ports(c.port.count + 1)
                ).keep_dimensions(),
            )

    def discard(self) -> None:
        e = self.owner
        p = self.scene.part(self.scene.uid)
        c = e.designs.chamber
        if not p or not c:
            return
        if p.driver is None:
            e._edit("Remove Port", lambda: remove_port(e.designs, p.id))
        elif p.chamber is None:
            e._edit(
                "Remove Sealed-back Driver",
                lambda: e.designs.remove_back(p.id).keep_dimensions(),
            )
        else:
            e._edit(
                "Unassign Instance", lambda: e.designs.unassign(p.id).keep_dimensions()
            )

    def fit_rows(self) -> None:
        # Resize the pinned pane before Qt can compress its header for one frame.
        self.tree.fit_rows()
        self.updateGeometry()
        self.owner.pinned.activate()

    def collapse(self, item: QTreeWidgetItem) -> None:
        self.collapsed.add(item.data(0, Qt.ItemDataRole.UserRole))
        self.fit_rows()

    def expand_group(self, item: QTreeWidgetItem) -> None:
        self.collapsed.discard(item.data(0, Qt.ItemDataRole.UserRole))
        self.fit_rows()

    def pick_row(self, item: QTreeWidgetItem | None) -> None:
        if item:
            self.select(item.data(0, Qt.ItemDataRole.UserRole))

    def selected_id(self) -> UUID | None:
        return self.scene.uid or self.scene.room or self.design_id

    def select(self, uid: UUID | None) -> None:
        e = self.owner
        v = e.designs.variant
        if not v:
            return
        if self.tools.active:
            self.tools.cancel()
        old = self.selected_id()
        scroll = e.viewport_scroll.verticalScrollBar()
        if old:
            self.positions[old] = scroll.value()
        p = self.scene.part(uid)
        wall = any(w.id == uid for w in self.scene.walls)
        brace = next((x for x in v.braces if x.id == uid), None)
        self.scene.uid = uid if p or wall or brace else None
        cabinet = uid in (None, v.id, primary(v))
        target = (
            brace.room
            if brace
            else p.chamber
            if p
            else None
            if wall
            else primary(v)
            if cabinet
            else uid
        )
        self.scene.room = None if cabinet or p or wall or brace else target
        if target and v.selected != target:
            # The synchronous workspace refresh rebinds and highlights the
            # new selection, including its properties and volume balance.
            e.session.select_enclosure(target, chamber=True)
        else:
            self.highlight()
        current = self.selected_id()
        if current and current != old:

            def restore() -> None:
                if self.selected_id() == current:
                    scroll.setValue(self.positions.get(current, 0))

            QTimer.singleShot(0, self, restore)
        if p and not e.view.isHidden():
            self.expand.setChecked(True)
            index = e.view.views.currentIndex()
            if index not in (0, 2) or (
                index == 0 and p.mount.face not in ("front", "rear")
            ):
                self.show_face(p.mount.face)

    def show_face(self, face: str) -> None:
        view = self.owner.view
        with QSignalBlocker(view.views):
            view.views.setCurrentIndex(
                {"front": 1, "rear": 3, "left": 4, "right": 5, "top": 6, "bottom": 7}[
                    face
                ]
            )
        view.strip.arrange(view.views.currentIndex())

    def bind(self, v: Variant, box: Cabinet) -> None:
        project = self.owner.edits.project
        if self.design_id != v.id:
            self.design_id = v.id
            self.scene.room = self.scene.uid = None
            self.positions.clear()
        if self.tools.active and self.tools.base is not self.owner.session.project:
            self.tools.cancel()
        self.box = box
        if (
            v.braces
            and not v.shell
            and v.chamber
            and v.chamber.volume_mode == VolumeMode.NET
        ):
            # Keep construction dormant in direct net plans.
            v = replace(v, braces=(), include_manual=False)
        parts = components(project, v, box)
        selected = next(
            (
                p.id
                for p in parts
                if p.id == self.scene.uid and p.chamber in (None, v.selected)
            ),
            None,
        )
        if any(w.id == self.scene.uid for w in v.partitions) or any(
            b.id == self.scene.uid for b in v.braces
        ):
            selected = self.scene.uid
        main = primary(v)
        if not selected and v.selected != main and (main or self.scene.room):
            self.scene.room = v.selected
        elif v.selected == main or selected:
            self.scene.room = None
        self.scene.assembly = inspect(v, box, parts)
        self.scene.bind(box, parts, selected, v.partitions, v.internals)
        key = (
            v.id,
            main,
            tuple(
                (c.id, c.name, c.principle, c.port.count, c.issue) for c in v.chambers
            ),
            v.partitions,
            v.braces,
            self.scene.assembly.errors,
            tuple((i.source, i.other) for i in v.internals),
            tuple(
                (p.id, p.driver, p.chamber, p.name, p.mount.face, p.round)
                for p in parts
            ),
            project.drivers,
            self.scene.checks,
        )
        if self.tree_key == key:
            for c in v.chambers:
                row = self.cabinet if c.id == main else self.roots.get(c.id)
                if isinstance(row, ComponentRow):
                    amount = litres(effective_volume(c, project).net_m3)
                    row.update_chamber(f"{PRINCIPLES[c.principle]} · {amount}")
            self.highlight()
            return
        self.tree_key = key
        scroll = self.tree.verticalScrollBar().value()
        with QSignalBlocker(self.tree):
            self.tree.clear()
            self.tree.photos.clear()
            self.tree.setRootIsDecorated(True)
            self.roots.clear()
            self.items.clear()

            def detail(room_id: UUID | None) -> str:
                chamber = next(
                    (room for room in v.chambers if room.id == room_id), None
                )
                if not chamber:
                    return ""
                amount = litres(effective_volume(chamber, project).net_m3)
                return f"{PRINCIPLES[chamber.principle]} · {amount}"

            cabinet = self.cabinet = ComponentRow(
                self.tree, v.id, "Cabinet", detail(main), icon="cabinet"
            )
            cabinet.setExpanded(v.id not in self.collapsed)
            for n, w in enumerate(v.partitions, 1):
                orient = "Horizontal" if w.horizontal else "Vertical"
                self.items[w.id] = ComponentRow(
                    cabinet,
                    w.id,
                    f"Partition {n}",
                    f"{orient} · {w.position} mm",
                    icon=orient.lower() + "-partition",
                )
            parents = {inner.other: inner.source for inner in v.internals}
            names = {
                room.id: room.name for room in v.chambers if v.shell or room.id == main
            }
            order = [uid for uid in names if uid != main and uid not in parents] + list(
                parents
            )
            for uid in order:
                root = ComponentRow(
                    self.roots.get(parents.get(uid, v.id), cabinet),
                    uid,
                    names[uid],
                    detail(uid),
                )
                root.setExpanded(uid not in self.collapsed)
                self.roots[uid] = root
            drivers = {d.driver_id: d for d in project.drivers}
            labels = [
                (drivers[p.driver].definition.model if p.driver else None) or p.name
                for p in parts
            ]
            totals = Counter(labels)
            seen: Counter[str] = Counter()
            for p, label in zip(parts, labels, strict=True):
                seen[label] += 1
                suffix = str(seen[label]) if totals[label] > 1 else ""
                parent = self.roots.get(p.chamber) if p.chamber else None
                status = self.scene.checks.get(p.id)
                problem = next(
                    (room.issue for room in v.chambers if room.id == p.chamber), ""
                )
                tip = [problem] if problem else []
                if p.name != label:
                    tip.append(p.name)
                tip.append(p.mount.face.title())
                if status and status.text:
                    tip.append(status.text)
                self.items[p.id] = ComponentRow(
                    parent if parent is not None else cabinet,
                    p.id,
                    label,
                    suffix,
                    driver=drivers[p.driver] if p.driver else None,
                    icon="" if p.driver else "round-port" if p.round else "slot-port",
                    conflict=bool(problem or status and status.collisions),
                    tip="\n".join(tip),
                )
            totals = Counter(b.title for b in v.braces)
            seen.clear()
            for b in v.braces:
                seen[b.title] += 1
                issue = self.scene.assembly.errors.get(b.id, "")
                self.items[b.id] = ComponentRow(
                    self.roots.get(b.room, cabinet),
                    b.id,
                    b.title,
                    str(seen[b.title]) if totals[b.title] > 1 else "",
                    icon=b.kind.lower() + "-brace",
                    conflict=bool(issue),
                    tip=issue,
                )
            # Keep principal hardware above nested boxes and sealed units below.
            for parent_row in (cabinet, *self.roots.values()):
                children = parent_row.takeChildren()

                def rank(child: QTreeWidgetItem) -> int:
                    part = self.scene.part(child.data(0, Qt.ItemDataRole.UserRole))
                    return (2 if part.chamber is None else 0) if part else 1

                parent_row.addChildren(sorted(children, key=rank))
            for uid, item in self.roots.items():
                item.setExpanded(uid not in self.collapsed)
            if any(
                c.port.count > MAX_OPENINGS and c.principle == Principle.REFLEX
                for c in v.chambers
            ):
                QTreeWidgetItem(
                    cabinet,
                    [f"Drawing limited to {MAX_OPENINGS} openings per chamber"],
                ).setDisabled(True)
            self.fit_rows()
        self.tree.verticalScrollBar().setValue(scroll)
        self.highlight()

    def highlight(self) -> None:
        p = self.scene.part(self.scene.uid)
        c = self.owner.designs.chamber
        with QSignalBlocker(self.tree):
            uid = self.scene.uid
            item = (
                self.items.get(uid)
                if uid
                else self.roots.get(c.id)
                if c and self.scene.room
                else self.cabinet
            )
            if item:
                self.tree.setCurrentItem(item)
            else:
                self.tree.clearSelection()
                self.tree.setCurrentIndex(self.tree.rootIndex())
            parent = item.parent() if item else None
            while parent:
                if not parent.isExpanded():
                    parent.setExpanded(True)
                    self.collapsed.discard(parent.data(0, Qt.ItemDataRole.UserRole))
                    self.fit_rows()
                parent = parent.parent()
            if item and not self.tree.viewport().rect().contains(
                self.tree.visualItemRect(item)
            ):
                self.tree.scrollToItem(item)
        self.scene.changed.emit()
        v = self.owner.designs.variant
        if v:
            self.structures.bind(v)
        self.details.setVisible(bool(p))
        if v and self.owner.tabs.currentIndex() == 1:
            self.tools.context(v, p)
            self.owner.partition_balance(v)
        if not p:
            return
        self.name.setText(p.name)
        self.remove.setVisible(self.tools.trash.isEnabled())
        self.photo.setVisible(bool(p.driver))
        if p.driver:
            driver = self.owner.edits.project.get_driver(p.driver)
            self.name.setText(driver.definition.model or driver.name)
            self.photo.setPixmap(self.tree._picture(driver))
        self.mechanical.setVisible(bool(p.driver))
        with QSignalBlocker(self.face):
            self.face.setCurrentIndex(PANELS.index(p.mount.face))
        self.display(p.mount)

        def size(n: float | None) -> str:
            return f"{n:g} mm" if n is not None else "Unspecified"

        lines: list[str] = [c.issue] if c and c.issue else []
        if v and len(v.chambers) > 1:
            room = next(
                (k.name for k in v.chambers if k.id == p.chamber), "Sealed back"
            )
            lines.append("Chamber · " + room)
        if c and (
            (p.radiator and len(c.radiators) > 1) or (not p.driver and c.port.count > 1)
        ):
            lines.append(
                "Shared tuning · individual position"
                if p.driver
                else "Individual port · shared tuning"
            )
        if p.driver:
            lines.extend(
                (
                    "Outer diameter   " + size(p.width)
                    if p.round
                    else "Frame   " + size(p.width) + " × " + size(p.height),
                    "Cutout diameter   " + size(p.cut)
                    if not p.rectangular_cut
                    else "Opening   " + size(p.cut) + " × " + size(p.cut_height),
                    "Mounting depth   " + size(p.depth),
                )
            )
        else:
            lines.extend(
                (
                    "Outer size   " + size(p.width) + " × " + size(p.height),
                    "Wall   " + size(p.wall),
                    "Length   " + size(p.depth),
                )
            )
        if not p.chamber:
            lines.append("Sealed back · no shared air volume")
        self.info.setText("\n".join(lines))
        check = self.scene.checks.get(p.id)
        self.info.setToolTip(check.text if check else "")

    def display(self, m: Mount) -> None:
        for field, n in zip(self.axes, (m.x, m.y), strict=True):
            bind_wheel(field, m.id)
            with QSignalBlocker(field):
                if field.value() != n:
                    field.setValue(n)

    def preview_move(self, m: Mount) -> None:
        self.display(m)
        v = self.owner.designs.variant
        if not v or not v.constructed:
            return
        if self.scene.pending:
            preview = self.owner.designs.place(m).variant
            if preview:
                self.owner.partition_balance(preview)
        else:
            self.owner.partition_balance(v)

    def move_part(self, m: Mount) -> None:
        part = self.scene.part(m.id)
        if not part:
            return
        designs = self.owner.designs.place(m, tuple(p.mount for p in self.scene.parts))
        v = designs.variant
        if v and v.constructed and part.chamber:
            moved = replace(part, mount=m)
            home = destination(self.box, self.scene.layout, moved)
            if not home:
                check = check_room(self.box, moved, self.scene.layout, Check((), ()))
                self.tools.hint(check.text or "Check the chamber opening.")
                with QSignalBlocker(self.face):
                    self.face.setCurrentIndex(PANELS.index(part.mount.face))
                self.display(part.mount)
                self.owner.partition_balance(self.owner.designs.variant or v)
                return
            designs = designs.select_chamber(home)
        self.owner._edit("Position Component", lambda: designs)
        self.select(m.id)

    def position(self) -> None:
        p = self.scene.part(self.scene.uid)
        if p:
            self.move_part(
                replace(p.mount, x=self.axes[0].value(), y=self.axes[1].value())
            )

    def change_face(self, index: int) -> None:
        p = self.scene.part(self.scene.uid)
        if p and index >= 0:
            self.move_part(replace(p.mount, face=PANELS[index]))
            self.select(p.id)
            if self.owner.view.views.currentIndex() != 0:
                self.show_face(PANELS[index])

    def center(self, index: int) -> None:
        p = self.scene.part(self.scene.uid)
        if p and self.box.geometry().outer:
            s = surface(self.box, p.mount.face)
            self.axes[index].setValue(round((s.width, s.height)[index] / 2))
