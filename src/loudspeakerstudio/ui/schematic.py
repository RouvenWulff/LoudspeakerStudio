"""Project a single immutable version into a disposable graphics scene."""

from uuid import UUID

from PySide6.QtCore import QPoint, QPointF, Qt, Signal
from PySide6.QtGui import QColor, QPainterPath, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from loudspeakerstudio.models import ACVoltageSource, Project
from loudspeakerstudio.models.schematic import Layout, Point, Target

from .appearance import DARK, Theme
from .schematic_symbols import GRID, SymbolItem
from .schematic_view import SchematicView


def scene_point(point: Point) -> QPointF:
    return QPointF(point[0] * GRID, point[1] * GRID)


class SchematicCanvas(QWidget):
    """Keep feedback and reference review accessible outside the moving scene."""

    selection = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.theme = DARK
        self.view = SchematicView()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.view, 1)
        self.footer = QHBoxLayout()
        self.footer.setContentsMargins(8, 3, 8, 3)
        self.hint = QLabel()
        self.hint.setTextFormat(Qt.TextFormat.PlainText)
        self.hint.setWordWrap(True)
        self.hint.setMinimumWidth(0)
        self.footer.addWidget(self.hint, 1)
        layout.addLayout(self.footer)
        self.symbols: dict[UUID, SymbolItem] = {}
        self.targets: dict[Target, QPointF] = {}
        self._project: Project | None = None
        self._key: tuple[object, ...] = ()
        self.view.scene().selectionChanged.connect(self._selection)

    def _selection(self) -> None:
        selected = [
            s for s in self.view.scene().selectedItems() if isinstance(s, SymbolItem)
        ]
        if len(selected) == 1:
            item = selected[0]
            text = f"{item.label}\n{item.value}".strip()
        elif selected:
            text = f"{len(selected)} selected"
        else:
            text = "No component selected"
        self.selection.emit(text)

    def targets_at(self, position: QPoint) -> tuple[Target, ...]:
        """Return all nearby candidates, including distinct overlapping terminals."""
        return tuple(
            t
            for t, p in self.targets.items()
            if (self.view.mapFromScene(p) - position).manhattanLength() <= 10
        )

    def snapped(self, position: QPoint) -> Point:
        p = self.view.mapToScene(position)
        return round(p.x() / GRID), round(p.y() / GRID)

    def display(self, project: Project, *, reset: bool = False) -> None:
        v = project.active_version
        key = (
            v.version_id,
            v.circuit,
            v.layout,
            tuple(d.name for d in project.drivers),
            self.theme,
        )
        self._project = project
        if key == self._key and not reset:
            return
        same = not reset and self._key and self._key[0] == v.version_id
        selected = {uid for uid, s in self.symbols.items() if same and s.isSelected()}
        self._key = key
        scene = self.view.scene()
        self.symbols.clear()
        scene.clear()
        layout = v.layout or Layout.inventory(v.circuit)
        parts = {c.component_id: c for c in v.circuit.components}
        anchors = layout.anchors(v.circuit)
        self.targets = {t: scene_point(p) for t, (p, _) in anchors.items()}
        for route in layout.routes:
            path = QPainterPath(self.targets[route.start])
            for bend in route.bends:
                path.lineTo(scene_point(bend))
            path.lineTo(self.targets[route.end])
            line = scene.addPath(path, QPen(QColor(self.theme.text), 1.3))
            line.setData(0, str(route.route_id))
        for placement in (*layout.parts, *layout.grounds):
            uid = placement.owner
            symbol = SymbolItem(parts.get(uid), project, placement.rotation, self.theme)
            symbol.setPos(scene_point(placement.position))
            self.symbols[uid] = symbol
            scene.addItem(symbol)
            symbol.setSelected(uid in selected)
        # Suppress the seam only for a Ground already sharing the source node.
        # Both interaction targets survive. Position alone conveys no connection.
        grounds = {anchors[t] for t in anchors if t.role == "ground"}
        direct = {
            anchor
            for t, anchor in anchors.items()
            if t.role == "negative"
            and isinstance(parts[t.owner], ACVoltageSource)
            and anchor in grounds
        }
        for t, point in self.targets.items():
            if t.role in ("negative", "ground") and anchors[t] in direct:
                continue
            junction = t.role == "junction"
            connected = anchors[t][1] is not None
            radius = 2.7 if junction else 1.2 if connected else 2.1
            marker = scene.addEllipse(
                -radius,
                -radius,
                2 * radius,
                2 * radius,
                QPen(QColor(self.theme.text), 1.2),
                QColor(self.theme.text if connected else self.theme.canvas),
            )
            marker.setPos(point)
            marker.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        if not same:
            if (
                direct
                and len(parts) == 1
                and len(grounds) == 1
                and not layout.routes
                and not layout.junctions
            ):
                self.view.start_layout(scene_point(layout.parts[0].position))
            else:
                self.view.start_layout()
        self._selection()

    def apply_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.view.apply_theme(theme)
        self.hint.setStyleSheet(f"color: {theme.muted}")
        if self._project:
            self.display(self._project)
