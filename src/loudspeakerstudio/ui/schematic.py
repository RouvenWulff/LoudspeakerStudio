"""Project one immutable version into a scene with reusable value captions."""

from dataclasses import replace
from uuid import UUID

from PySide6.QtCore import (
    QPoint,
    QPointF,
    QRectF,
    QSettings,
    QSignalBlocker,
    Qt,
    Signal,
)
from PySide6.QtGui import QColor, QPainterPath, QPen
from PySide6.QtWidgets import (
    QGraphicsPathItem,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.application.component_fields import FIELDS, PASSIVES
from loudspeakerstudio.application.contacts import degrees, locally_open
from loudspeakerstudio.application.route_contacts import Grid
from loudspeakerstudio.models import (
    ACVoltageSource,
    Circuit,
    Component,
    DriverElement,
    Inductor,
    Project,
)
from loudspeakerstudio.models.schematic import Anchors, Layout, Point, Target

from .appearance import DARK, Theme
from .schematic_editor import ComponentBar, EditorView
from .schematic_preview import scene_point as scene_point
from .schematic_symbols import GRID, SymbolItem

_WIRE_WIDTH = 1.3
_MOVEMENT_MODE = "schematic/movementMode"


def _view_key(project: Project, version_id: UUID) -> str:
    return f"schematic/views/{project.project_id}/{version_id}"


def _view_keys(project: Project) -> set[str]:
    return {
        _view_key(project, v.version_id) for v in project.crossover_versions.versions
    }


class SchematicCanvas(QWidget):
    """Keep simulation feedback accessible outside the moving scene."""

    selection = Signal(str)

    def __init__(self, settings: QSettings | None = None) -> None:
        super().__init__()
        self.settings = settings
        self._views: dict[str, str] = {}
        self._view_key = ""
        self._saved_views: set[str] = set()
        self.theme = DARK
        self.view = EditorView(self)
        if settings is not None:
            mode = settings.value(_MOVEMENT_MODE)
            if isinstance(mode, str) and mode in ("keep", "disconnect"):
                self.view.disconnect_mode = mode == "disconnect"
        self.grid = Grid({}, Layout(), Circuit())
        self.tools = ComponentBar(self.view)
        guides = self.tools.guides
        if settings is not None:
            guides.setChecked(
                settings.value("schematic/smartGuides") not in (False, "false")
            )
        guides.clicked.connect(self._remember_guides)
        # A click also records an explicit choice of the already active default.
        for button in self.tools.modes.values():
            button.clicked.connect(self._remember_mode)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.tools)
        layout.addWidget(self.view, 1)
        self.hint = QLabel()
        self.hint.setTextFormat(Qt.TextFormat.PlainText)
        self.hint.setWordWrap(True)
        self.hint.setMinimumWidth(0)
        self.hint.setContentsMargins(8, 3, 8, 3)
        self.hint.hide()
        layout.addWidget(self.hint)
        self._marker_bounds = QRectF()
        self.lines: dict[UUID, QGraphicsPathItem] = {}
        self.symbols: dict[UUID, SymbolItem] = {}
        self.layout_data = Layout()
        self.anchors: Anchors = {}
        self.targets: dict[Target, QPointF] = {}
        self._project: Project | None = None
        self._key: tuple[object, ...] = ()
        self.view.scene().selectionChanged.connect(self._selection)

    def _remember_guides(self, enabled: bool) -> None:
        if self.settings is not None:
            self.settings.setValue("schematic/smartGuides", enabled)
        self.view.viewport().update()

    def _remember_mode(self) -> None:
        # A modifier only changes the current drag, never this toolbar choice.
        if self.settings is not None:
            self.settings.setValue(
                _MOVEMENT_MODE, "disconnect" if self.view.disconnect_mode else "keep"
            )

    def style_wire(self, uid: UUID) -> None:
        """Update only this route, keeping its markers above the stroke."""
        selected = uid in self.view.wires
        hovered = uid == self.view.hover
        ink = self.theme.symbol_accent if selected or hovered else self.theme.text
        self.lines[uid].setPen(
            QPen(QColor(ink), 2.5 if selected else 1.8 if hovered else _WIRE_WIDTH)
        )

    def select_symbol(self, uid: UUID) -> None:
        """Publish a single selection without transient empty properties."""
        self.view.wires.clear()
        with QSignalBlocker(self.view.scene()):
            self.view.scene().clearSelection()
            self.symbols[uid].setSelected(True)
        self._selection()
        self.view.viewport().update()

    def _selection(self) -> None:
        for uid in self.lines:
            self.style_wire(uid)
        self._selection_summary()

    def _selection_summary(self) -> None:
        selected = [
            s for s in self.view.scene().selectedItems() if isinstance(s, SymbolItem)
        ]
        wires = len(self.view.wires)
        if wires and selected:
            symbols = "1 symbol" if len(selected) == 1 else f"{len(selected)} symbols"
            lines = "1 wire" if wires == 1 else f"{wires} wires"
            text = f"{symbols} · {lines}"
        elif wires:
            text = "Wire selected" if wires == 1 else f"{wires} wires selected"
        elif len(selected) == 1:
            item = selected[0]
            text = f"{item.label}\n{item.value}".strip()
        elif selected:
            text = f"{len(selected)} selected"
        else:
            text = "No component selected"
        self.selection.emit(text)

    def content_bounds(self) -> QRectF:
        """Measure only persistent artwork, independent of hover and selection."""
        bounds = QRectF(self._marker_bounds)
        for symbol in self.symbols.values():
            bounds |= symbol.sceneBoundingRect()
            for caption, _ in symbol.captions:
                bounds |= caption.sceneBoundingRect()
        half = _WIRE_WIDTH / 2
        for line in self.lines.values():
            # Include the normal wire stroke even for a straight, zero-width path.
            bounds |= line.path().boundingRect().adjusted(-half, -half, half, half)
        return bounds

    def targets_at(self, position: QPoint) -> tuple[Target, ...]:
        """Return all nearby candidates, including distinct overlapping terminals."""
        x, y = self.snapped(position)
        radius = 1 + int(11 / (GRID * self.view.transform().m11()))
        return tuple(
            t
            for i in range(x - radius, x + radius + 1)
            for j in range(y - radius, y + radius + 1)
            for t in self.grid.at.get((i, j), ())
            if (self.view.mapFromScene(self.targets[t]) - position).manhattanLength()
            <= 10
        )

    def snapped(self, position: QPoint) -> Point:
        p = self.view.mapToScene(position)
        return round(p.x() / GRID), round(p.y() / GRID)

    def remember_view(self) -> None:
        """Retain unsaved views in memory and saved views on this computer."""
        if self._view_key:
            state = self.view.view_state()
            self._views[self._view_key] = state
            if self._view_key in self._saved_views and self.settings is not None:
                self.settings.setValue(self._view_key, state)

    def capture_saved_views(self) -> None:
        """A successful first save associates all visited versions at once."""
        assert self._project is not None
        self._saved_views = _view_keys(self._project)
        self.remember_view()
        if self.settings is not None:
            for name, state in self._views.items():
                if name != self._view_key:
                    self.settings.setValue(name, state)

    def _value_edits(
        self, before: Circuit, after: Circuit
    ) -> list[tuple[Component, Component]] | None:
        """Check the whole edit before touching any item, including after undo."""
        if (
            before.nodes != after.nodes
            or before.ground_node_id != after.ground_node_id
            or len(before.components) != len(after.components)
            or not self.view._navigation_ready()
            or self.view.menu.isVisible()
        ):
            return None
        edits: list[tuple[Component, Component]] = []
        for old, new in zip(before.components, after.components, strict=True):
            if old == new:
                continue
            if (
                isinstance(old, DriverElement)
                and isinstance(new, DriverElement)
                and replace(old, extension=new.extension) == new
            ):
                edits.append((old, new))
                continue
            if (
                type(old) is not type(new)
                or not isinstance(new, (*PASSIVES, ACVoltageSource))
                or old.component_id != new.component_id
                or new.component_id not in self.symbols
                or old.reference != new.reference
                or old.positive_node_id != new.positive_node_id
                or old.negative_node_id != new.negative_node_id
                or getattr(old, "state", None) != getattr(new, "state", None)
            ):
                return None
            edits.append((old, new))
        return edits

    def _update_values(
        self, project: Project, edits: list[tuple[Component, Component]]
    ) -> None:
        selected = False
        for old, part in edits:
            item = self.symbols[part.component_id]
            selected |= item.isSelected()
            if isinstance(part, DriverElement):
                continue
            nominal = FIELDS[type(part)][0].key
            changed = getattr(old, nominal) != getattr(part, nominal)
            if changed:
                item.update_value(part, project)
            if (
                isinstance(old, Inductor)
                and isinstance(part, Inductor)
                and (old.dcr_ohm != part.dcr_ohm or old.coil != part.coil)
            ):
                item.update_coil(part)
                changed = True
            if changed:
                for caption, _ in item.captions:
                    self._extend_scene(caption.sceneBoundingRect())
        if selected:
            self._selection_summary()

    def display(self, project: Project, *, reset: bool = False) -> None:
        v = project.active_version
        key = (
            v.version_id,
            v.circuit,
            v.driver_polarities,
            v.layout,
            tuple((d.driver_id, d.name, d.definition.passive) for d in project.drivers),
            self.theme,
        )
        name = _view_key(project, v.version_id)
        if self._project and self._project.project_id != project.project_id:
            reset = True
        if reset or self._view_key != name:
            self.remember_view()
            if (
                reset
                or self._project is None
                or self._project.project_id != project.project_id
            ):
                self._views.clear()
                self._saved_views.clear()
            else:
                # Deleted drafts must not accumulate or reach the next save.
                for obsolete in self._views.keys() - _view_keys(project):
                    del self._views[obsolete]
            self._view_key = name
        previous = self._project
        self._project = project
        if key == self._key and not reset:
            # Enclosure edits and undo can change the selected symbol's
            # design list without changing anything in the schematic.
            if (
                previous
                and previous.enclosures.variants is not project.enclosures.variants
            ):
                self._selection_summary()
            return
        same = not reset and self._key and self._key[0] == v.version_id
        if same and previous is not None and self._key[2:] == key[2:]:
            before = previous.active_version.circuit
            edits = self._value_edits(before, v.circuit)
            if edits is not None:
                self._key = key
                self._update_values(project, edits)
                return
        selected = {uid for uid, s in self.symbols.items() if same and s.isSelected()}
        self.view.cancel()
        if not same:
            self.view.wires.clear()
        self.view.menu.close()
        self._key = key
        scene = self.view.scene()
        self.lines.clear()
        self.symbols.clear()
        with QSignalBlocker(scene):
            scene.clear()
        layout = v.layout or Layout.inventory(v.circuit)
        parts = {c.component_id: c for c in v.circuit.components}
        anchors = layout.anchors(v.circuit)
        self.view.wires.intersection_update(r.route_id for r in layout.routes)
        self.layout_data = layout
        self.anchors = anchors
        self.grid = Grid(anchors, layout, v.circuit)
        self.targets = {t: scene_point(p) for t, (p, _) in anchors.items()}
        for route in layout.routes:
            path = QPainterPath(self.targets[route.start])
            for bend in route.bends:
                path.lineTo(scene_point(bend))
            path.lineTo(self.targets[route.end])
            line = scene.addPath(path, QPen(QColor(self.theme.text), _WIRE_WIDTH))
            line.setData(0, str(route.route_id))
            self.lines[route.route_id] = line
        for placement in (*layout.parts, *layout.grounds):
            uid = placement.owner
            symbol = SymbolItem(parts.get(uid), project, placement.rotation, self.theme)
            symbol.setData(0, str(uid))
            symbol.setPos(scene_point(placement.position))
            self.symbols[uid] = symbol
            scene.addItem(symbol)
            with QSignalBlocker(scene):
                symbol.setSelected(uid in selected)
        # Suppress the seam only for a Ground already sharing the source node.
        # Both interaction targets survive. Position alone conveys no connection.
        bottoms: dict[tuple[Point, UUID | None], float] = {}
        for g in layout.grounds:
            anchor = anchors[Target(g.owner, "ground")]
            bottom = self.symbols[g.owner].sceneBoundingRect().bottom()
            bottoms[anchor] = max(bottoms.get(anchor, bottom), bottom)
        direct = set()
        for t, anchor in anchors.items():
            if (
                t.role == "negative"
                and isinstance(parts[t.owner], ACVoltageSource)
                and anchor in bottoms
            ):
                direct.add(anchor)
                self.symbols[t.owner].position_voltage(bottoms[anchor])
        # Keep the voltage clear of short vertical returns, including legacy ones.
        for route in layout.routes:
            pin, ground = route.start, route.end
            if pin.role == "ground":
                pin, ground = ground, pin
            if (
                pin.role == "negative"
                and ground.role == "ground"
                and isinstance(parts[pin.owner], ACVoltageSource)
                and not route.bends
                and self.targets[ground].x() == self.targets[pin].x()
                and 0 < self.targets[ground].y() - self.targets[pin].y() <= 3 * GRID
            ):
                self.symbols[pin.owner].position_voltage(bottoms[anchors[ground]])
        counts = degrees(layout, anchors)
        self._marker_bounds = QRectF()
        drawn = set()
        for t, point in self.targets.items():
            if anchors[t] in drawn:
                continue
            if counts[t] == 2 and anchors[t] in direct:
                continue
            if t.role == "junction" and counts[t] in (0, 2):
                continue
            drawn.add(anchors[t])
            junction = counts[t] >= 3
            connected = not locally_open(t, anchors[t][1], counts[t])
            radius = 2.7 if junction else 1.2 if connected else 2.1
            marker = scene.addEllipse(
                -radius,
                -radius,
                2 * radius,
                2 * radius,
                QPen(
                    QColor(self.theme.text if connected else self.theme.open_pin),
                    1.2 if connected else 1.8,
                ),
                QColor(self.theme.text if connected else self.theme.canvas),
            )
            marker.setData(0, t.role)
            marker.setPos(point)
            self._marker_bounds |= marker.sceneBoundingRect()
            marker.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        if not same:
            if (
                direct
                and len(parts) == 1
                and len(bottoms) == 1
                and not layout.routes
                and not layout.junctions
            ):
                self.view.start_layout(scene_point(layout.parts[0].position))
            else:
                self.view.start_layout()
            state = self._views.get(name)
            if state is None and self.settings is not None:
                state = str(self.settings.value(name, ""))
            if state:
                self.view.restore_view(state)
        else:
            self._extend_scene(scene.itemsBoundingRect())
        self._selection()

    def _extend_scene(self, bounds: QRectF) -> None:
        """Make overhanging leads and captions reachable without recentering."""
        area = self.view.sceneRect()
        if bounds.left() < area.left() or bounds.top() < area.top():
            area.setLeft(min(area.left(), bounds.left() - GRID))
            area.setTop(min(area.top(), bounds.top() - GRID))
            self.view.setSceneRect(area)

    def apply_theme(self, theme: Theme) -> None:
        hovering = self.view.hover is not None
        self.theme = theme
        self.tools.apply_theme(theme)
        self.view.apply_theme(theme)
        self.hint.setStyleSheet(f"color: {theme.muted}")
        if self._project:
            self.display(self._project)
            if hovering:
                self.view.refresh_hover()
