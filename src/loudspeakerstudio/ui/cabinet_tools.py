"""Drawing tools and object-scoped commands for the cabinet workspace."""

from dataclasses import replace
from functools import partial
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QSize, Qt, QTimer
from PySide6.QtGui import (
    QHideEvent,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QShortcut,
    QShowEvent,
)
from PySide6.QtWidgets import (
    QHBoxLayout,
    QMenu,
    QMessageBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.application.cabinet_edit import (
    drop_room,
    linked,
    primary,
)
from loudspeakerstudio.application.chambers import detach, remove_wall
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import DriverDefinition, Project
from loudspeakerstudio.models.braces import KINDS, Brace
from loudspeakerstudio.models.enclosure import (
    Principle,
    Role,
    Variant,
    VolumeMode,
)
from loudspeakerstudio.models.mounting import Part
from loudspeakerstudio.models.partitions import VIEWS

from . import brace_drawing
from .appearance import Theme, symbol
from .cabinet_canvas import Interactive
from .cabinet_placement import Proposal
from .schematic_editor import ComponentBar
from .submenus import add_submenu, clear_commands

if TYPE_CHECKING:
    from .cabinet_components import Components


class CabinetTools(QWidget):
    def __init__(self, panel: "Components") -> None:
        super().__init__()
        self.panel = panel
        self.e = panel.owner
        self.scene = panel.scene
        self.view = self.e.view
        self.base: Project | None = None
        self.source: tuple[UUID, UUID] | None = None
        self.choosing = False
        self.draft: Proposal | None = None
        self.menu = QMenu(self)
        self.buttons: dict[str, QToolButton] = {}
        self.icons = {
            "driver": "cabinet-driver",
            "port": "round-port",
            "radiator": "cabinet-radiator",
            "partition": "horizontal-partition",
            "inner": "cabinet-inner",
            "brace": "window-brace",
        }
        self.setObjectName("cabinetBar")
        row = QHBoxLayout(self)
        row.setContentsMargins(4, 0, 4, 3)
        row.setSpacing(0)

        def control(name: str, width: int = 28) -> QToolButton:
            button = QToolButton()
            ComponentBar._size(button, width)
            button.setAccessibleName(name)
            button.setToolTip(name)
            button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            row.addWidget(button)
            return button

        for key, title in zip(
            self.icons,
            (
                "Add driver",
                "Add bass reflex port",
                "Add passive radiator",
                "Add partition",
                "Add internal chamber",
                "Add brace",
            ),
            strict=True,
        ):
            btn = control(title, 36)
            btn.setIconSize(QSize(22, 22))
            btn.setCheckable(True)
            btn.clicked.connect(partial(self.choose, key))
            self.buttons[key] = btn
        row.addStretch()
        self.trash = control("Delete selected (Delete / Backspace)")
        self.trash.clicked.connect(self.delete)
        self.out = control("Zoom Out")
        self.out.setText("−")
        self.out.clicked.connect(lambda: self.zoom(1 / 1.2))
        self.percent = control("Reset Zoom to 100%", 60)
        self.percent.setFixedWidth(self.fontMetrics().horizontalAdvance("1600%") + 8)
        self.percent.clicked.connect(self.view.reset_view)
        self.plus = control("Zoom In")
        self.plus.setText("+")
        self.plus.clicked.connect(lambda: self.zoom(1.2))
        self.fit = self.view.fit
        self.fit.setText("")
        self.fit.setAccessibleName("Fit to View")
        ComponentBar._size(self.fit)
        self.fit.setIconSize(QSize(16, 16))
        row.addWidget(self.fit)
        self.fit.show()
        self.maximum = control("Maximize Drawing")
        self.maximum.setCheckable(True)
        self.maximum.toggled.connect(self.maximize)
        self.view.detail.scaled.connect(self.scale)
        layout = self.view.layout()
        assert isinstance(layout, QVBoxLayout)
        layout.insertWidget(1, self)
        self.scale(1)
        self.scene.zoom_changed.connect(self.scale)
        self.scene.overlay_paint.connect(self.paint)
        for obj in (*self.view.strip.drawings, panel.tree, panel.tree.viewport()):
            obj.installEventFilter(self)
        self.escape = QShortcut(Qt.Key.Key_Escape, self.e)
        self.escape.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.escape.activated.connect(self.escape_action)
        self.escape.setEnabled(False)
        self.apply_theme(self.e.theme)

    @property
    def active(self) -> bool:
        return self.draft is not None

    def hideEvent(self, event: QHideEvent) -> None:
        if self.active or self.panel.brace_form.drag:
            self.cancel()
        super().hideEvent(event)

    def showEvent(self, event: QShowEvent) -> None:
        self.choosing = False
        if self.active:
            self.view.drawing.setFocus()
        super().showEvent(event)

    def apply_theme(self, theme: Theme) -> None:
        self.setStyleSheet(
            theme.button_style() + f"QToolButton:checked {{background: {theme.hover};"
            f"border-bottom: 2px solid {theme.symbol_accent};}}"
        )
        for key, btn in self.buttons.items():
            btn.setIcon(symbol(self.icons[key], theme))
        self.trash.setIcon(symbol("delete", theme))
        self.fit.setIcon(symbol("cabinet-fit", theme))
        self.maximum.setIcon(
            symbol("restore-drawing" if self.maximum.isChecked() else "maximize", theme)
        )

    def escape_action(self) -> None:
        for d in self.view.strip.drawings:
            if d.drag or d.board or d.inner or d.panning:
                d.end_drag(False)
                return
        if self.active or self.panel.brace_form.drag:
            self.cancel()
        else:
            self.maximum.setChecked(False)

    def maximize(self, on: bool) -> None:
        self.e.panes.maximize(on)
        name = "Restore Drawing" if on else "Maximize Drawing"
        self.maximum.setToolTip(name)
        self.maximum.setAccessibleName(name)
        self.maximum.setIcon(
            symbol("restore-drawing" if on else "maximize", self.e.theme)
        )
        self.escape.setEnabled(on or self.active)

    def scale(self, value: float) -> None:
        self.percent.setText(f"{round(value * 100)}%")
        self.out.setEnabled(value > 1)
        self.plus.setEnabled(value < 16)
        if self.active:
            QTimer.singleShot(0, self, self.reproject)

    def zoom(self, factor: float) -> None:
        if not self.view.detail.isHidden():
            self.view.detail.camera(self.view.detail.zoom * factor)
            return
        d = self.view.drawing
        scale = min(16.0, max(1.0, d.zoom * factor))
        self.view.strip.camera(scale, d.pan * (scale / d.zoom))

    def context(self, v: Variant, p: Part | None) -> None:
        panel = self.panel
        e = self.e
        c = v.chamber
        if not c:
            return
        wall = panel.structures.wall
        panel.brace_form.bind(v)
        brace = panel.brace_form.item
        shell = not (p or wall or self.scene.room or brace)
        net = (
            not v.shell
            and c.volume_mode == VolumeMode.NET
            or bool(v.shell and not v.shell.geometry().clear)
        )
        self.setVisible(not net)
        panel.add.setVisible(net)
        for name, button in self.buttons.items():
            supported = bool(
                v.shell
                or len(v.chambers) == 1
                or name not in ("inner", "partition", "brace")
            )
            button.setEnabled(supported and bool(panel.box.geometry().clear))
        acoustic = (
            not brace and not p and not wall and (not shell or primary(v) is not None)
        )
        hardware = bool(p and (not p.driver or p.radiator))
        self.trash.setEnabled(
            not self.active and bool(p or wall or self.scene.room or brace)
        )
        e.cabinet_section.setVisible(
            not brace and not wall and (not p or bool(p.driver and p.chamber))
        )
        e.caption.setVisible(not p and not wall and not brace)
        e.caption.setText("Cabinet" if shell else "Acoustic chamber")
        e.kind_row.setVisible(acoustic)
        # Old independent volumes have no shared shell to derive assignments
        # from. Keep their explicit editor accessible after the workspace split.
        legacy = not v.shell and len(v.chambers) > 1
        assignments = net or legacy
        e.drivers.setVisible(
            acoustic and (legacy or (net and (not c.drivers or c.mixed)))
        )
        e.principle.setEnabled(assignments)
        e.closed.setVisible(acoustic and c.principle == Principle.CLOSED)
        inputs = e.inputs
        inputs.shell_context = shell
        inputs.acoustic_context = acoustic
        inputs.unit = p.id if p and p.driver and p.chamber else None
        inputs._visibility()
        panel.structures.room.setVisible(bool(self.scene.room))
        panel.structures.inner.setVisible(
            bool(self.scene.room and panel.structures.inner.inner)
        )
        panel.structures.targets.setVisible(shell and v.constructed)
        tuning = e.tuning
        uid = p.id if p and not p.driver else None
        if tuning.duct != uid:
            tuning.duct = uid
            tuning.refresh(c)
            tuning.show_results(c)
        tune = (acoustic or hardware) and c.principle != Principle.CLOSED
        tuning.setVisible(tune)
        tuning.inspector(True, acoustic, hardware or net)
        tuning.result.setVisible(tune and bool(tuning.result.text()))
        tuning.readout.setVisible(
            tune and c.principle == Principle.REFLEX and (hardware or net)
        )
        e.radiators.setVisible(
            assignments and acoustic and c.principle == Principle.PASSIVE
        )
        e.radiator_batch.setVisible(
            assignments
            and acoustic
            and bool(c.radiators)
            and c.principle == Principle.PASSIVE
        )

    def cancel(self) -> None:
        self.panel.brace_form.cancel()
        self.draft = None
        self.base = None
        self.source = None
        self.choosing = False
        self.escape.setEnabled(self.maximum.isChecked())
        for button in self.buttons.values():
            button.setChecked(False)
        self.view.legend.setToolTip("")
        self.view.legend.hide()
        self.scene.changed.emit()
        self.trash.setEnabled(bool(self.scene.uid or self.scene.room))

    def start(
        self,
        kind: str,
        project: Project,
        uid: UUID | None = None,
        *,
        other: UUID | None = None,
        anchor: Part | None = None,
    ) -> None:
        self.base = self.e.session.project
        self.panel.brace_form.detail.setChecked(False)
        self.panel.brace_form.show_plate()
        self.draft = Proposal(self.panel, kind, project, uid, other, anchor)
        self.choosing = False
        self.trash.setEnabled(False)
        self.buttons[kind].setChecked(True)
        self.escape.setEnabled(True)
        self.view.drawing.setFocus()
        rotation = " · Right-click to rotate" if self.draft.rotatable else ""
        self.hint(f"Click to place{rotation} · Esc to cancel")

    def hint(self, text: str) -> None:
        from html import escape

        color = (
            self.e.theme.accent
            if self.draft
            and self.draft.error
            or self.panel.brace_form.preview
            and self.panel.brace_form.preview.error
            else self.e.theme.symbol_accent
        )
        label = self.view.legend
        text_to_show = label.fontMetrics().elidedText(
            text, Qt.TextElideMode.ElideRight, max(80, label.width() - 16)
        )
        self.view.legend.setText(
            f'<span style="color:{color}">{escape(text_to_show)}</span>'
        )
        self.view.legend.setToolTip(text)
        self.view.legend.show()

    def choose(self, key: str) -> None:
        self.cancel()
        self.e.finish()
        p = self.e.session.project
        v = p.enclosures.variant
        c = p.enclosures.chamber
        if not v or not c:
            return
        button = self.buttons[key]
        menu = self.menu
        clear_commands(menu)
        if key == "brace":
            for kind in KINDS:
                menu.addAction(
                    "T-Brace" if kind == "T" else kind + " brace"
                ).triggered.connect(partial(self.brace, kind, None))
        elif key in ("driver", "radiator"):
            role = Role.DRIVER if key == "driver" else Role.RADIATOR
            group = c.drivers if role == Role.DRIVER else c.radiators
            if group:
                menu.addAction("Add identical " + key).triggered.connect(
                    partial(self.driver, group[0].driver_id, role, False)
                )
            for back in (False, True) if role == Role.DRIVER else (False,):
                group_menu = add_submenu(menu, "Sealed-back driver") if back else menu
                for label, action in (
                    ("From Project…", "new"),
                    ("From Library…", "library"),
                    ("Quick Entry…", "quick"),
                ):
                    group_menu.addAction(label).triggered.connect(
                        partial(self.pick, action, role, back)
                    )
        elif key == "port":
            self.port()
            return
        else:
            selected = self.scene.part(self.scene.uid)
            if (
                key == "inner"
                and selected
                and selected.driver
                and selected.chamber
                and not selected.radiator
            ):
                menu.addAction("Enclose selected driver").triggered.connect(
                    lambda: self.start(key, p, anchor=selected)
                )
                menu.addAction("New chamber").triggered.connect(
                    lambda: self.start(key, p)
                )
            else:
                self.start(key, p)
                return
        menu.popup(button.mapToGlobal(QPoint(0, button.height())))

    def brace(self, kind: str, template: Brace | None = None) -> None:
        self.start("brace", self.e.session.project)
        assert self.draft
        self.draft.style = kind
        self.draft.template = template
        self.draft.axis = template.axis if template else 1

    def pick(self, action: str, role: Role, back: bool) -> None:
        self.choosing = True
        self.e.request_component(action, role, back)
        if action != "library":
            self.choosing = False

    def driver(self, uid: UUID, role: Role, back: bool) -> bool:
        return self.prepare(self.e.session.project, uid, role, back)

    def copy(
        self, definition: DriverDefinition, role: Role, back: bool, library: bool
    ) -> bool:
        temp = ProjectSession(self.e.session.project)
        try:
            uid = temp.create_driver_copy(
                definition, "Prepare driver", role=None, to_chamber=False
            )
            ready = self.prepare(temp.project, uid, role, back)
            if ready and library:
                self.source = (uid, definition.definition_id)
            return ready
        except ValueError as exc:
            self.hint(str(exc))
            return False

    def prepare(self, p: Project, driver: UUID, role: Role, back: bool) -> bool:
        if p.chamber_role(driver) != role:
            self.hint("Select a matching chassis.")
            return False
        self.start("driver" if role == Role.DRIVER else "radiator", p, uuid4())
        assert self.draft
        self.draft.driver = driver
        self.draft.back = back
        self.draft.role = role
        frame = p.get_driver(driver).frame
        self.draft.rotatable = frame.rectangular or frame.slot
        return True

    def port(self) -> None:
        self.start("port", self.e.session.project, uuid4())

    def delete(self) -> None:
        if self.active or not self.trash.isEnabled():
            return
        e = self.e
        p = e.session.project
        v = e.designs.variant
        c = e.designs.chamber
        if not v or not c:
            return
        part = self.scene.part(self.scene.uid)
        wall = self.panel.structures.wall
        parent = None
        if self.panel.brace_form.item:
            self.panel.brace_form.delete()
            return
        if part:
            parent = part.chamber
            self.panel.discard()
        elif wall or self.scene.room in self.scene.layout.cells:
            inner = next((x for x in v.internals if x.other == self.scene.room), None)
            if not inner and not wall:
                adjacent = self.scene.layout.adjacent(c.id)
                if len(adjacent) != 1:
                    self.hint("Select the partition to remove.")
                    return
                wall = next(w for w in v.partitions if w.id == adjacent[0])
            construction = inner or wall
            assert construction
            detached = next(
                room for room in v.chambers if room.id == construction.other
            )
            if any(i.source == detached.id for i in v.internals) and inner:
                self.hint("Detach nested chambers first.")
                return
            parent = construction.source
            if inner:
                e._edit("Remove Construction", lambda: detach(p, inner))
            elif wall:
                e._edit("Remove Partition", lambda: remove_wall(p, wall))
        elif self.scene.room:
            if linked(p, c.id):
                self.hint("Resolve crossover links before deleting this chamber.")
                return
            else:
                if c.instances or c.principle != Principle.CLOSED:
                    if (
                        QMessageBox.question(
                            self,
                            "Delete chamber",
                            "Remove this chamber and its assignments? "
                            "Project drivers and measurements are retained.",
                            QMessageBox.StandardButton.Yes
                            | QMessageBox.StandardButton.Cancel,
                            QMessageBox.StandardButton.Cancel,
                        )
                        != QMessageBox.StandardButton.Yes
                    ):
                        return
                e._edit("Delete Chamber", lambda: drop_room(p))
        if e.session.project is not p:
            self.panel.select(parent)

    def rotate(self) -> None:
        form = self.panel.brace_form
        if form.item:
            if form.item.kind == "T":
                form.layout_choice((form.item.turn + 1) % 4)
            else:
                form.orient((form.item.axis + 1) % 3)
            return
        part = self.scene.part(self.scene.uid)
        if part and (not part.round or part.rectangular_cut):
            self.panel.move_part(replace(part.mount, rotated=not part.mount.rotated))
        elif self.panel.structures.wall:
            board = self.panel.structures.wall
            self.panel.structures.commit(
                replace(board, horizontal=not board.horizontal)
            )

    def popup(self, pos: QPoint) -> None:
        v = self.e.designs.variant
        if not v:
            return
        menu = self.menu
        clear_commands(menu)
        part = self.scene.part(self.scene.uid)
        if self.panel.brace_form.item:
            menu.addAction("Duplicate").triggered.connect(
                self.panel.brace_form.duplicate
            )
            menu.addAction("Rotate").triggered.connect(self.rotate)
            menu.addAction("Rename").triggered.connect(self.rename)
        elif part and self.panel.box.geometry().outer:
            menu.addAction("Center horizontally").triggered.connect(
                partial(self.panel.center, 0)
            )
            menu.addAction("Center vertically").triggered.connect(
                partial(self.panel.center, 1)
            )
            if not part.round or part.rectangular_cut:
                menu.addAction("Rotate").triggered.connect(self.rotate)
        elif self.scene.room:
            menu.addAction("Rename").triggered.connect(self.rename)
        elif self.panel.structures.wall:
            menu.addAction("Rotate").triggered.connect(self.rotate)
        if self.trash.isEnabled():
            menu.addAction(
                "Remove construction"
                if self.scene.room in self.scene.layout.cells
                else "Delete"
            ).triggered.connect(self.delete)
        if menu.actions():
            menu.popup(pos)

    def rename(self) -> None:
        field = (
            self.panel.brace_form.name
            if self.panel.brace_form.item
            else self.panel.structures.name
        )
        self.e.viewport_scroll.ensureWidgetVisible(field)
        field.setFocus()
        field.selectAll()

    def nudge(self, dx: int, dy: int, d: Interactive) -> None:
        part = self.scene.part(self.scene.uid)
        wall = self.panel.structures.wall
        if self.panel.brace_form.item:
            self.panel.brace_form.nudge(d, dx, dy)
            return
        inner = self.panel.structures.inner.inner if self.scene.room else None
        if part:
            m = part.mount
            if max(abs(m.x + dx), abs(m.y + dy)) <= 10**9:
                self.panel.move_part(replace(m, x=m.x + dx, y=m.y + dy))
        elif wall:
            n = wall.position + (
                dy if wall.horizontal else dx * (-1 if d.face == "rear" else 1)
            )
            if 0 < n <= 10**9 and n != wall.position:
                self.panel.structures.commit(replace(wall, position=n))
        elif inner:
            offsets = {
                abs(axis): value * (1 if axis > 0 else -1)
                for axis, value in zip(VIEWS[d.face][:2], (dx, dy), strict=True)
            }
            x, y = [
                offsets.get(abs(a), 0) * (1 if a > 0 else -1)
                for a in VIEWS[inner.face][:2]
            ]
            if inner.full_width:
                x = 0
            if inner.full_height:
                y = 0
            if 0 < inner.x + x <= 10**9 and 0 < inner.y + y <= 10**9 and (x or y):
                self.panel.structures.inner.commit(
                    replace(inner, x=inner.x + x, y=inner.y + y)
                )

    def key(self, event: QKeyEvent, d: Interactive) -> bool:
        k = event.key()
        if event.modifiers() & (
            Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.MetaModifier
        ):
            return False
        if d.drag or d.board or d.inner or d.panning:
            return False
        if k == Qt.Key.Key_Escape:
            if self.active or self.panel.brace_form.drag or self.maximum.isChecked():
                self.escape_action()
            else:
                self.panel.select(None)
            return True
        if k == Qt.Key.Key_F:
            self.view.reset_view()
            return True
        if self.active:
            return k in (
                Qt.Key.Key_Delete,
                Qt.Key.Key_Backspace,
                Qt.Key.Key_Up,
                Qt.Key.Key_Down,
                Qt.Key.Key_Left,
                Qt.Key.Key_Right,
            )
        if k in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.delete()
            return True
        arrows = {
            Qt.Key.Key_Left: (-1, 0),
            Qt.Key.Key_Right: (1, 0),
            Qt.Key.Key_Up: (0, -1),
            Qt.Key.Key_Down: (0, 1),
        }
        if k in arrows and (
            self.scene.uid is not None or self.scene.room in self.scene.layout.envelopes
        ):
            a, b = arrows[Qt.Key(k)]
            step = 10 if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1
            self.nudge(a * step, b * step, d)
            return True
        return False

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        kind = event.type()
        tree = obj is self.panel.tree or obj is self.panel.tree.viewport()
        d = obj if isinstance(obj, Interactive) else self.view.drawing
        if kind == QEvent.Type.KeyPress and isinstance(event, QKeyEvent):
            if tree and event.key() in (
                Qt.Key.Key_Up,
                Qt.Key.Key_Down,
                Qt.Key.Key_Left,
                Qt.Key.Key_Right,
            ):
                return False
            return self.key(event, d)
        if kind == QEvent.Type.Leave and self.draft and obj is self.draft.cursor:
            self.draft.cursor = None
            self.scene.changed.emit()
        if not isinstance(event, QMouseEvent):
            return False
        pos = event.position()
        if (
            not tree
            and not self.draft
            and not d.panning
            and self.panel.brace_form.gesture(d, event)
        ):
            return True
        if (
            kind == QEvent.Type.MouseButtonPress
            and event.button() == Qt.MouseButton.RightButton
        ):
            if self.draft:
                if self.draft.kind == "brace":
                    self.draft.axis = (self.draft.axis + 1) % 3
                elif self.draft.rotatable:
                    self.draft.rotated = not self.draft.rotated
                if not tree:
                    self.update_at(d, pos)
            else:
                if tree:
                    row = self.panel.tree.itemAt(pos.toPoint())
                    if row:
                        self.panel.tree.setCurrentItem(row)
                else:
                    part = d.hit(pos)
                    wall = d.wall_at(pos)
                    inside = d.internal_at(pos)
                    brace = brace_drawing.hit(d, pos)
                    self.panel.select(
                        brace[0].brace.id
                        if brace and (not part or brace[0].brace.id == self.scene.uid)
                        else part.id
                        if part
                        else wall.id
                        if wall
                        else inside[0].other
                        if inside
                        else d.room_at(pos)
                    )
                self.popup(event.globalPosition().toPoint())
            return True
        if self.draft and not tree and kind == QEvent.Type.MouseButtonDblClick:
            return True
        if tree or not self.draft or d.panning:
            return False
        if kind == QEvent.Type.MouseMove:
            self.update_at(
                d, pos, not bool(event.modifiers() & Qt.KeyboardModifier.AltModifier)
            )
            return True
        if (
            kind == QEvent.Type.MouseButtonPress
            and event.button() == Qt.MouseButton.LeftButton
        ):
            self.update_at(
                d, pos, not bool(event.modifiers() & Qt.KeyboardModifier.AltModifier)
            )
            self.place()
            return True
        return False

    def update_at(self, d: Interactive, pos: QPointF, snap: bool = True) -> None:
        draft = self.draft
        if not draft:
            return
        if self.base is not self.e.session.project:
            self.cancel()
            return
        draft.update(d, pos, snap)
        self.hint(draft.error or draft.label)

    def reproject(self) -> None:
        draft = self.draft
        if not draft or not draft.cursor:
            return
        for drawing in self.view.strip.drawings:
            if drawing.isVisible() and drawing.geometry().contains(
                draft.sheet_point.toPoint()
            ):
                drawing.refresh_projection()
                self.update_at(
                    drawing, draft.sheet_point - QPointF(drawing.pos()), draft.snap
                )
                return

    def place(self) -> None:
        draft = self.draft
        base = self.base
        if not draft or not base or not draft.result:
            return
        try:
            self.e.session.place_component(base, draft.result, self.source)
        except ValueError as exc:
            self.hint(str(exc))
            return
        self.cancel()
        if self.e.session.project is not base:
            self.panel.select(draft.target)
            if draft.cursor:
                draft.cursor.setFocus()

    def paint(self, d: Interactive, p: QPainter) -> None:
        self.panel.brace_form.paint(d, p)
        if self.draft:
            self.draft.paint(d, p)
