"""Shared design and chamber selection, and live simulation comparisons."""

from dataclasses import replace
from functools import partial
from typing import TYPE_CHECKING
from uuid import UUID

from PySide6.QtCore import (
    QModelIndex,
    QPersistentModelIndex,
    QPoint,
    QSignalBlocker,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import QColor, QIcon, QKeyEvent, QPainter, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QColorDialog,
    QFrame,
    QLabel,
    QMenu,
    QStyleOptionViewItem,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
)

from loudspeakerstudio.application.enclosure_response import Response
from loudspeakerstudio.application.studies import custom_name
from loudspeakerstudio.application.study import Comparison
from loudspeakerstudio.models.enclosure import Chamber, Variant
from loudspeakerstudio.models.project import Project
from loudspeakerstudio.models.volume import effective_volume

from .appearance import DARK, Theme, secondary_font
from .curve_styles import driver
from .driver_images import picture
from .drivers import DriverDelegate, ProjectColumn
from .enclosure_form import litres
from .enclosure_layout import Trace
from .enclosure_selection import PRINCIPLES, DesignRow

if TYPE_CHECKING:
    from loudspeakerstudio.simulation.resonances import Band


def detail() -> QLabel:
    label = QLabel()
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    label.setFont(secondary_font())
    return label


def conditions(v: Variant, c: Chamber) -> str:
    wire = c.wiring(None)
    cap = v.capacitor
    extra = (
        f" · {cap.farads * 1e6:g} µF / {cap.esr:g} Ω ESR"
        if cap.enabled and cap.farads
        else ""
    )
    return (
        f"{v.voltage_rms_v:g} V RMS · {v.resistance_ohm:g} Ω · "
        f"{wire.series or '–'}S × {wire.parallel or '–'}P" + extra
    )


class DesignTree(QTreeWidget):
    """Match the Cabinet Designer stripe while preserving native check targets."""

    theme = DARK

    command_requested = Signal(str)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        mod = event.modifiers()
        key = event.key()
        if mod == Qt.KeyboardModifier.NoModifier and key in (
            Qt.Key.Key_F2,
            Qt.Key.Key_Delete,
        ):
            self.command_requested.emit("rename" if key == Qt.Key.Key_F2 else "delete")
            event.accept()
            return
        if mod == Qt.KeyboardModifier.ControlModifier and key == Qt.Key.Key_D:
            self.command_requested.emit("duplicate")
            event.accept()
            return
        # QTreeWidget's Return activation depends on the platform style.
        row = self.currentItem()
        if row and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if row.childCount():
                row.setExpanded(not row.isExpanded())
            else:
                self.itemActivated.emit(row, 0)
            event.accept()
            return
        super().keyPressEvent(event)

    def drawRow(
        self,
        painter: QPainter,
        options: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        super().drawRow(painter, options, index)
        row = self.itemFromIndex(index)
        if row and row.data(0, 257):
            rect = options.rect
            rect.setLeft(0)
            rect.setWidth(4 if self.hasFocus() else 2)
            painter.fillRect(rect, QColor(self.theme.accent))


class DesignBrowser(ProjectColumn):
    """Chamber tree, independent visibility and frozen snapshots for both pages."""

    chosen = Signal(object)
    color_changed = Signal(object, str)
    reorder = Signal(object, int)
    visibility = Signal()

    def __init__(self, *, physical: bool = False) -> None:
        super().__init__(designs=True, physical=physical)
        self.physical = physical
        self.toolbar.setVisible(not physical)
        self.theme = DARK
        self.key: object = None
        self.selected: UUID | None = None
        self.visible: set[UUID] = set()
        self.ranks: dict[UUID, int] = {}
        self.rows: dict[UUID, QTreeWidgetItem] = {}
        self.systems: dict[UUID, tuple[Variant, Chamber]] = {}
        self.labels: dict[UUID, str] = {}
        self.check_click = False
        self.cache = Comparison()
        self.bands: dict[UUID, tuple[Band, ...]] = {}
        layout = self.layout_column
        self.tree = DesignTree()
        self.delegate = DriverDelegate(self.tree)
        self.tree.setItemDelegate(self.delegate)
        self.tree.setAccessibleName("Enclosure Designs" if physical else "Simulations")
        if not physical:
            self.tree.command_requested.connect(self.shortcut)
        self.tree.setHeaderHidden(True)
        self.order: list[UUID] = []
        self.tree.setIconSize(QSize(26, 26))
        self.images: dict[UUID, tuple[object, QPixmap]] = {}
        self._icon_keys: dict[UUID, tuple[int, int]] = {}
        self.tree.setUniformRowHeights(False)
        self.tree.setIndentation(14)
        self.tree.setFrameShape(QFrame.Shape.NoFrame)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.tree.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.tree.setMinimumWidth(186)
        self.tree.itemPressed.connect(self.pressed)
        self.tree.itemChanged.connect(self.checked)
        self.tree.itemClicked.connect(self.click)
        self.tree.itemActivated.connect(self.activate)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.context_menu)
        layout.addWidget(self.tree, 1)
        self.hint = detail()
        self.hint.setContentsMargins(8, 3, 8, 4)
        layout.addWidget(self.hint)
        self.tree.setMinimumHeight(72)

    def clear(self) -> None:
        self.key = None
        self.bands.clear()
        self.selected = None
        self.visible.clear()
        self.ranks.clear()
        self.rows.clear()
        self.systems.clear()
        self.labels.clear()
        self.cache = Comparison()
        self.tree.clear()
        self.images.clear()
        self._icon_keys.clear()

    def apply_theme(self, t: Theme) -> None:
        super().apply_theme(t)
        self.theme = t
        self.delegate.theme = self.tree.theme = t
        self.tree.setStyleSheet(
            f"QTreeWidget{{background:{t.canvas};}}"
            f" QTreeWidget::item{{"
            f"border-bottom:1px solid {t.border};}}"
            f" QTreeWidget::item:hover{{background:{t.hover};}}"
        )
        self.paint_rows()

    def ink(self, uid: UUID) -> QColor:
        state = (
            self.systems[uid][0].simulation
            if uid in self.systems and not self.physical
            else None
        )
        return (
            QColor(state.color)
            if state and state.color
            else driver(self.ranks[uid], self.theme)
        )

    def choose_color(self, uid: UUID) -> None:
        v = self.systems[uid][0]
        color = QColorDialog.getColor(self.ink(uid), self, "Curve Color")
        if color.isValid():
            self.color_changed.emit(v.id, color.name())

    def paint_rows(self) -> None:
        with QSignalBlocker(self.tree):
            for uid, row in self.rows.items():
                active = uid == self.selected
                row.setData(0, 257, active)
                row.setBackground(
                    0, QColor(self.theme.hover if active else self.theme.canvas)
                )
                ink = self.ink(uid)
                image = self.images.get(uid)
                # Replacing an identical QIcon repaints the entire tree. The pixmap
                # key includes a newly rasterized photo after display-scale changes.
                key = (image[1].cacheKey() if image else 0, ink.rgba())
                if self._icon_keys.get(uid) == key:
                    continue
                self._icon_keys[uid] = key
                if uid in self.images:
                    pix = self.images[uid][1].copy()
                    if not self.physical:
                        with QPainter(pix) as painter:
                            painter.fillRect(18, 18, 8, 8, ink)
                elif self.physical:
                    row.setIcon(0, QIcon())
                    continue
                else:
                    pix = QPixmap(10, 10)
                    pix.fill(ink)
                row.setIcon(0, QIcon(pix))

    def bind(self, p: Project, entries: list[DesignRow], selected: UUID | None) -> None:
        variants = {v.id: v for v in p.enclosures.variants}
        self.order = [item.variant for item in entries if item.variant]
        ratio = self.tree.devicePixelRatioF()
        images: dict[UUID, tuple[object, QPixmap]] = {}
        leaves: list[tuple[UUID, Variant | None, str, str]] = []
        self.cache.results = {
            u: value for u, value in self.cache.results.items() if u in self.visible
        }
        self.systems = {}
        self.labels = {}
        self.ranks = (
            {k: n for k, n in self.ranks.items() if k in self.rows}
            if self.physical
            else {}
        )
        for entry in entries:
            v = variants.get(entry.variant) if entry.variant else None
            if self.physical and not v:
                continue
            if not v or not v.chambers:
                key = entry.variant or entry.driver
                if key:
                    leaves.append((key, None, entry.title, entry.text))
                continue
            for c in v.chambers:
                self.systems[c.id] = v, c
                parent = v if len(v.chambers) > 1 else None
                label = entry.title
                name = c.name if parent else label
                lines = [name]
                if c.drivers:
                    model = p.get_driver(c.drivers[0].driver_id).name
                    lines.append(
                        f"{len(c.drivers)} × {model}" if len(c.drivers) > 1 else model
                    )
                elif entry.model:
                    lines.append(entry.model)
                volume = litres(effective_volume(c, p).net_m3)
                lines.append(f"{PRINCIPLES[c.principle]} · {volume}")
                if not self.physical and v.acoustic:
                    state = p.enclosures.state(v)
                    self.ranks[c.id] = state.rank
                    if state.visible:
                        self.visible.add(c.id)
                    else:
                        self.visible.discard(c.id)
                    item_driver = p.get_driver(c.drivers[0].driver_id)
                    model = (
                        " ".join(
                            filter(
                                None,
                                (
                                    item_driver.definition.manufacturer,
                                    item_driver.definition.model,
                                ),
                            )
                        )
                        or item_driver.name
                    )
                    label = custom_name(v.name) or model
                    lines = [f"{state.rank + 1} · {label}"]
                    if label != model:
                        lines.append(f"{len(c.drivers)} × {model}")
                    else:
                        lines[0] = f"{state.rank + 1} · {len(c.drivers)} × {model}"
                    summary = entry.summary.replace("Passive Radiator", "PR")
                    if c.targeting and c.sealed.qtc:
                        summary = (
                            summary.replace("Closed Box", "CB")
                            + f" · Qtc {c.sealed.qtc:.3f}"
                        )
                    lines.append(summary)
                self.labels[c.id] = label + (f" / {c.name}" if parent else "")
                leaves.append(
                    (
                        c.id,
                        parent,
                        label,
                        "\n".join(" ".join(line.splitlines()) for line in lines),
                    )
                )
        for key, _, _, _ in leaves:
            if key in self.systems:
                chamber = self.systems[key][1]
                if not chamber.drivers:
                    continue
                model_id = chamber.drivers[0].driver_id
            elif key not in variants:
                model_id = key
            else:
                continue
            d = p.get_driver(model_id).definition
            photo = d.specifications.photo
            identity = (d.classification, photo, ratio)
            previous_image = self.images.get(key)
            images[key] = (
                previous_image
                if previous_image and previous_image[0] == identity
                else (identity, picture(d.classification, photo, 26, ratio))
            )
        self.images = images
        structure = tuple(
            (uid, parent.id if parent else None) for uid, parent, _, _ in leaves
        )
        rebuild = self.key != structure
        if self.physical:
            self.visible = {selected} if selected else set()
        self.key = structure
        changed_selection = selected != self.selected
        self.selected = selected
        folded = {
            item.data(0, 256)
            for i in range(self.tree.topLevelItemCount())
            if (item := self.tree.topLevelItem(i)) and not item.isExpanded()
        }
        with QSignalBlocker(self.tree):
            if rebuild:
                self.tree.clear()
                self.rows.clear()
                self._icon_keys.clear()
            parent_item = None
            for uid, parent, label, text in leaves:
                self.ranks.setdefault(uid, len(self.ranks))
                if rebuild:
                    if parent and (
                        not parent_item or parent_item.data(0, 256) != parent.id
                    ):
                        parent_item = QTreeWidgetItem(self.tree)
                        parent_item.setData(0, 256, parent.id)
                        parent_item.setExpanded(parent.id not in folded)
                    self.rows[uid] = row = QTreeWidgetItem(
                        parent_item if parent and parent_item else self.tree
                    )
                    row.setData(0, 256, uid)
                row = self.rows[uid]
                if not self.physical and uid in self.systems:
                    row.setCheckState(
                        0,
                        Qt.CheckState.Checked
                        if uid in self.visible
                        else Qt.CheckState.Unchecked,
                    )
                if parent:
                    node = row.parent()
                    assert node
                    node.setText(0, label)
                    node.setToolTip(0, label)
                row.setText(0, text)
                row.setToolTip(
                    0,
                    text.replace("PR · ", "Passive Radiator · ").replace(
                        "CB · ", "Closed Box · "
                    ),
                )
            self.visible.intersection_update(self.rows)
            if selected and selected in self.rows and (rebuild or changed_selection):
                self.tree.setCurrentItem(self.rows[selected])
        self.paint_rows()
        self.tree.setVisible(bool(leaves))
        self.hint.setText(
            ""
            if leaves
            else "Create a cabinet in Cabinet Designer."
            if self.physical
            else "Use + to add a design."
        )
        self.hint.setVisible(not leaves)

    def shortcut(self, key: str) -> None:
        item = self.tree.currentItem()
        if item and item.data(0, 256) in self.rows:
            self.command(item, self.buttons[key])

    def context_menu(self, point: QPoint) -> None:
        item = self.tree.itemAt(point)
        if not item:
            return
        uid = item.data(0, 256)
        menu = QMenu(self.tree)
        if uid in self.rows:
            menu.addAction("Select", partial(self.activate, item))
        if not self.physical and uid in self.systems:
            checked = item.checkState(0) == Qt.CheckState.Checked
            menu.addAction(
                "Hide curve" if checked else "Show curve",
                lambda: item.setCheckState(
                    0, Qt.CheckState.Unchecked if checked else Qt.CheckState.Checked
                ),
            )
            menu.addAction("Show only this system", partial(self.solo, item))
            if not self.physical:
                menu.addAction("Curve Color…", partial(self.choose_color, uid))
                menu.addAction(
                    "Reset Curve Color",
                    partial(self.color_changed.emit, self.systems[uid][0].id, ""),
                )
        if not self.physical and uid in self.rows:
            menu.addSeparator()
            for key, button in self.buttons.items():
                if key == "new" or uid in self.systems:
                    menu.addAction(
                        button.toolTip(), partial(self.command, item, button)
                    )
        owner = self.systems[uid][0].id if uid in self.systems else uid
        if not self.physical and owner in self.order:
            menu.addSeparator()
            for text, step in (("Move design up", -1), ("Move design down", 1)):
                action = menu.addAction(text, partial(self.reorder.emit, uid, step))
                action.setEnabled(0 <= self.order.index(owner) + step < len(self.order))
        menu.exec(self.tree.viewport().mapToGlobal(point))
        menu.deleteLater()

    def command(self, item: QTreeWidgetItem, button: QToolButton) -> None:
        self.activate(item)
        button.click()

    def solo(self, item: QTreeWidgetItem) -> None:
        with QSignalBlocker(self.tree):
            for uid, row in self.rows.items():
                if uid not in self.systems:
                    continue
                row.setCheckState(
                    0, Qt.CheckState.Checked if item is row else Qt.CheckState.Unchecked
                )
        self.checked(item)
        self.check_click = False

    def pressed(self) -> None:
        self.check_click = False

    def checked(self, item: QTreeWidgetItem) -> None:
        if self.physical:
            return
        self.check_click = True
        self.visible = {
            uid
            for uid, row in self.rows.items()
            if row.checkState(0) == Qt.CheckState.Checked
        }
        self.visibility.emit()

    def click(self, item: QTreeWidgetItem) -> None:
        if not self.check_click:
            self.activate(item)
        self.check_click = False

    def activate(self, item: QTreeWidgetItem) -> None:
        uid = item.data(0, 256)
        if uid not in self.rows or uid == self.selected:
            return
        self.chosen.emit(uid)

    def traces(
        self, p: Project, result: Response, voltage: float | None, common: bool = False
    ) -> tuple[Trace, ...]:
        lines = []
        conditions_seen = set()
        problems = []
        if self.selected and self.selected not in self.systems:
            lines.append(Trace("Preview", self.ranks.get(self.selected, 0), result))
        for uid, (v, c) in self.systems.items():
            selected = uid == self.selected
            if not selected and uid not in self.visible:
                continue
            project_drive = p.enclosures.drive if v.acoustic else v.voltage_rms_v
            live = (
                result
                if selected
                else self.cache.solve(p, v, c, voltage if common else project_drive)
            )
            if (
                not self.physical
                and live.prediction
                and live.prediction.qtc is not None
                and not c.targeting
            ):
                row = self.rows[uid]
                with QSignalBlocker(self.tree):
                    title = (
                        row.text(0)
                        .split(" · Qtc ")[0]
                        .replace("Closed Box · ", "CB · ")
                    )
                    row.setText(0, title + f" · Qtc {live.prediction.qtc:.3f}")
            rank = self.ranks[uid]
            trace = Trace(
                str(rank + 1),
                rank,
                live,
                uid=str(uid),
                label=self.labels[uid],
                bands=self.bands.get(uid, ()),
                principle=c.principle,
                ink=v.simulation.color if v.simulation and not self.physical else "",
            )
            drive = voltage if common or selected else project_drive
            condition = conditions(replace(v, voltage_rms_v=drive) if drive else v, c)
            if uid in self.visible:
                lines.append(trace)
                if live.message:
                    problems.append(trace.name + " · " + live.message)
                conditions_seen.add(condition)
        if self.rows:
            notes = problems if len(lines) > 1 else []
            if self.selected in self.systems and self.selected not in self.visible:
                notes.insert(0, "Selected simulation hidden")
            if len(conditions_seen) > 1:
                notes.append("Different electrical conditions")
            self.hint.setText("\n".join(notes))
            self.hint.setToolTip("\n".join(sorted(conditions_seen)))
            self.hint.setVisible(bool(notes))
        return tuple(lines)
