"""Live legend above the cached plot, independent of layout and simulation."""

from dataclasses import dataclass
from math import ceil, isfinite, log10
from typing import TYPE_CHECKING
from uuid import UUID

from PySide6.QtCore import (
    QEvent,
    QLineF,
    QObject,
    QPoint,
    QPointF,
    QRect,
    QRectF,
    QSize,
    Qt,
)
from PySide6.QtGui import (
    QActionGroup,
    QColor,
    QContextMenuEvent,
    QEnterEvent,
    QFont,
    QFontMetricsF,
    QHideEvent,
    QIcon,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPen,
    QPixmap,
    QWheelEvent,
)
from PySide6.QtWidgets import QListWidget, QListWidgetItem, QWidget, QWidgetAction
from shiboken6.Shiboken import isValid

from .appearance import Theme
from .export_output import wrap
from .inspection_overlay import number
from .submenus import add_submenu
from .tolerance_bands import tint

if TYPE_CHECKING:
    from .diagram_layout import Presentation
    from .result_plots import Curve, SolvedDiagram

CORNERS = {
    "Top Left": (0.0, 0.0),
    "Top Right": (1.0, 0.0),
    "Bottom Left": (0.0, 1.0),
    "Bottom Right": (1.0, 1.0),
}


@dataclass(frozen=True)
class ComponentLabel:
    uid: UUID
    title: str
    peak: float
    level: str
    frequency: str
    selected: bool


@dataclass(frozen=True)
class Columns:
    name: float
    level: float
    frequency: float

    @property
    def width(self) -> float:
        return self.name + self.level + self.frequency + 20

    def draw(
        self, p: QPainter, row: ComponentLabel, x: float, y: float, fm: QFontMetricsF
    ) -> None:
        p.drawText(QPointF(x, y), row.title)
        p.drawText(
            QPointF(
                x + self.name + 10 + self.level - fm.horizontalAdvance(row.level), y
            ),
            row.level,
        )
        p.drawText(
            QPointF(x + self.width - fm.horizontalAdvance(row.frequency), y),
            row.frequency,
        )


@dataclass(frozen=True)
class Entry:
    text: str
    color: QColor
    style: Qt.PenStyle
    width: float
    long_dash: bool = False
    phase_overlay: bool = False
    family: str = ""
    fill: QColor | None = None
    component: ComponentLabel | None = None

    def highlight(self, p: QPainter, rect: QRectF) -> None:
        """Use the same selected row treatment on screen and in the export."""
        tint_color = QColor(self.color)
        tint_color.setAlpha(48)
        p.fillRect(rect, tint_color)
        p.fillRect(QRectF(rect.x(), rect.y(), 2, rect.height()), self.color)

    def sample(self, p: QPainter, x: float, y: float, length: float) -> None:
        p.setPen(self.pen())
        if self.fill is None:
            p.drawLine(QLineF(x, y, x + length, y))
            return
        p.fillRect(QRectF(x, y - 4, length, 8), self.fill)
        for offset in (-4, 4):
            p.drawLine(QLineF(x, y + offset, x + length, y + offset))

    def pen(self) -> QPen:
        pen = QPen(self.color, self.width, self.style)
        if self.long_dash:
            pen.setDashPattern([8, 3])
        if self.style != Qt.PenStyle.SolidLine and not self.phase_overlay:
            pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        return pen


def aligned(items: tuple[Entry, ...], fm: QFontMetricsF) -> Columns | None:
    rows = [item.component for item in items if item.component]
    if not rows or len(rows) != len(items):
        return None
    return Columns(
        max(fm.horizontalAdvance(r.title) for r in rows),
        max(fm.horizontalAdvance(r.level) for r in rows),
        max(fm.horizontalAdvance(r.frequency) for r in rows),
    )


def legend_indices(items: tuple[Entry, ...]) -> list[int]:
    """Keep distinct cursor traces but one sample for each envelope or family."""
    seen = set()
    indices = []
    for i, item in enumerate(items):
        if item.family:
            if item.family in seen:
                continue
            seen.add(item.family)
        indices.append(i)
    if indices and items[indices[0]].component:

        def magnitude(i: int) -> float:
            component = items[i].component
            return component.peak if component and isfinite(component.peak) else -1

        indices.sort(key=magnitude, reverse=True)
    return indices


def entry(curve: "Curve", title: str, theme: Theme, phase: bool = False) -> Entry:
    if phase:
        return Entry(
            title + " · Phase",
            curve.color(theme),
            curve.pen_style if curve.slot else Qt.PenStyle.DashLine,
            1.3,
            phase_overlay=True,
        )
    component = None
    if title and curve.tolerance and curve.path is not None:
        level = (
            number(curve.peak, significant=3) + " dB" if isfinite(curve.peak) else "—"
        )
        frequency = (
            number(curve.peak_hz / 1000, significant=4) + " kHz"
            if isfinite(curve.peak_hz)
            else "—"
        )
        component = ComponentLabel(
            curve.path, title, curve.peak, level, frequency, curve.emphasis
        )
        title = f"{title}  {level}  {frequency}"
    return Entry(
        title,
        curve.color(theme),
        curve.pen_style,
        curve.width(theme),
        curve.long_dash,
        family="individual" if curve.faint else curve.band,
        fill=tint(theme, curve.band, curve.coverage) if curve.band else None,
        component=component,
    )


@dataclass(frozen=True)
class Key:
    text: str
    samples: tuple[Entry, ...]


@dataclass(frozen=True)
class Cell:
    key: Key
    lines: list[str]
    rect: QRect


def sources(visible: list[tuple["Curve", Entry]], active: str) -> list[Key]:
    """Sample real colors within each source and channel, retaining distinct strokes."""
    comparing = any(c.slot in (1, 2) for c, _ in visible)
    signed = any(c.angle is not None and c.angle < 0 for c, _ in visible) and any(
        c.angle is not None and c.angle >= 0 for c, _ in visible
    )
    groups: dict[tuple[int, str], list[Entry]] = {}
    for c, item in visible:
        name = c.owner or (active if comparing else "Current")
        if item.phase_overlay:
            name += " · Phase"
        elif c.index:
            name += " · DI"
        elif signed and c.angle is not None:
            name += " · − angles" if c.angle < 0 else " · ≥0°"
        group = groups.setdefault((c.slot, name), [])
        if len(group) < 3 and all(sample.color != item.color for sample in group):
            group.append(item)
    return [Key(name, tuple(samples)) for (_, name), samples in groups.items()]


def arrange(keys: list[Key], area: QRect, fm: QFontMetricsF, step: int) -> list[Cell]:
    """Choose whole rows at the native font size. Leave plot space for inspection."""
    budget = area.width() * area.height() * (0.72 if len(keys) <= 7 else 0.48)
    if area.isEmpty() or len(keys) * 44 * step > budget:
        return []
    natural = max(fm.horizontalAdvance(key.text) for key in keys)
    best = float("inf")
    cells: list[Cell] = []
    for cols in range(1, min(len(keys), (area.width() - 4) // 44) + 1):
        available = (area.width() - 4) // cols - 37
        if available < natural and cols > 1 and available < min(natural, 65):
            continue
        labels = [
            wrap(key.text, available, fm)
            if fm.horizontalAdvance(key.text) > available or "\n" in key.text
            else [key.text]
            for key in keys
        ]
        width = 37 + ceil(
            max(
                max(fm.horizontalAdvance(t), fm.boundingRect(t).width())
                for lines in labels
                for t in lines
            )
        )
        heights = [
            step * max(map(len, labels[i : i + cols]))
            for i in range(0, len(keys), cols)
        ]
        w, h = cols * width + 4, sum(heights) + 6
        if w > area.width() or h > area.height() or w * h > budget:
            continue
        score = max(w / area.width(), h / area.height()) + w * h / budget
        if score >= best:
            continue
        best = score
        cells = []
        y = 3
        for i, key in enumerate(keys):
            row, col = divmod(i, cols)
            if row and not col:
                y += heights[row - 1]
            cells.append(
                Cell(key, labels[i], QRect(3 + col * width, y, width, heights[row]))
            )
    return cells


def ranked_cells(
    keys: list[Key], area: QRect, columns: Columns, step: int
) -> list[Cell]:
    """Keep the peak and frequency aligned, with a bounded plot footprint."""
    w = ceil(columns.width) + 37
    for cols in range(1, min(len(keys), (area.width() - 4) // w) + 1):
        h = 6 + step * ceil(len(keys) / cols)
        if (
            h > area.height()
            or h * (4 + cols * w) > area.width() * area.height() * 0.45
        ):
            continue
        return [
            Cell(
                key, [key.text], QRect(3 + i % cols * w, 3 + i // cols * step, w, step)
            )
            for i, key in enumerate(keys)
        ]
    return []


class PlotLegend(QWidget):
    def __init__(
        self,
        panel: "SolvedDiagram",
        prefs: "Presentation",
        *,
        group_sources: bool = True,
    ) -> None:
        # PlotCache captures the entire plot subtree. Like the inspection
        # overlay, stay outside it so moving the widget exposes cached pixels.
        super().__init__(panel)
        from .result_plots import SensitivityDiagram

        self.panel = panel
        self.analysis = panel if isinstance(panel, SensitivityDiagram) else None
        self._hover: UUID | None = None
        self.group_sources = group_sources
        self.store = prefs.store
        self.key = prefs.prefix + "legend/"
        self.mode = self.store.value(self.key + "visibility")
        if self.mode not in ("show", "hide"):
            self.mode = "auto"
        try:
            x, y = map(float, str(self.store.value(self.key + "position")).split(","))
            if not all(isfinite(v) and 0 <= v <= 1 for v in (x, y)):
                raise ValueError
            self.anchor = (x, y)
        except ValueError:
            self.anchor = (0.0, 0.0)
        self.items: tuple[Entry, ...] = ()
        self.columns: Columns | None = None
        self._signature: object = None
        self._focus: UUID | None = None
        self.drag: QPoint | None = None
        self._pressed: UUID | None = None
        self.cells: list[Cell] = []
        self.sources: list[Key] = []
        self.moved = False
        self.menu = add_submenu(panel.controls.menu, "Legend")
        group = QActionGroup(self.menu)
        self.auto, self.show_action, self.hide_action = (
            self.menu.addAction(title)
            for title in ("Automatic", "Always Show", "Always Hide")
        )
        for choice in (self.auto, self.show_action, self.hide_action):
            choice.setCheckable(True)
            group.addAction(choice)
        self.show_action.triggered.connect(lambda: self.toggle(True))
        self.hide_action.triggered.connect(lambda: self.toggle(False))
        self.auto.triggered.connect(self.automatic)
        self.menu.addSeparator()
        self.corners = {}
        for name, pos in CORNERS.items():
            action = self.menu.addAction(name)
            action.setCheckable(True)
            action.triggered.connect(lambda checked=False, p=pos: self.place(p))
            self.corners[name] = action
        self.details = add_submenu(self.menu, "All Curves")
        self.listing = QListWidget(self.details)
        self.listing.setAccessibleName("All Curves")
        self.listing.setIconSize(QSize(32, 16))
        self.listing.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.listing.itemClicked.connect(self._activate)
        self.listing.itemActivated.connect(self._activate)
        self._list_view = self.listing.viewport()
        if self.analysis:
            self.listing.setMouseTracking(True)
            self._list_view.installEventFilter(self)
            self.details.aboutToHide.connect(lambda: self._preview(None))
        listing_action = QWidgetAction(self.details)
        listing_action.setDefaultWidget(self.listing)
        self.details.addAction(listing_action)
        self.details.aboutToShow.connect(self._details)
        self.menu.aboutToShow.connect(self.check)
        self.setCursor(Qt.CursorShape.SizeAllCursor)
        self.setAccessibleDescription(
            "Click a component to select it · Drag to move · Legend menu for all curves"
            if panel.state.sensitivity
            else "Click for all curves · Drag to move"
        )
        self.setMouseTracking(True)
        self.hide()
        panel.plot.installEventFilter(self)
        panel.plot.viewport().installEventFilter(self)
        panel.view.sigResized.connect(self.fit)
        self.sync()

    def _details(self) -> None:
        self.listing.clear()
        if not self.items:
            return
        fm = self.listing.fontMetrics()
        screen = self.screen().availableGeometry()
        width = max(fm.horizontalAdvance(item.text) for item in self.items) + 85
        self.listing.setFixedSize(
            min(width, int(screen.width() * 0.8)),
            min(32 + len(self.items) * (fm.height() + 6), int(screen.height() * 0.65)),
        )
        for item in self.items:
            image = QPixmap(32, 16)
            image.fill(Qt.GlobalColor.transparent)
            with QPainter(image) as p:
                item.sample(p, 1, 8, 30)
            row = QListWidgetItem(QIcon(image), item.text, self.listing)
            if item.component and item.component.selected:
                font = self.listing.font()
                font.setBold(True)
                row.setFont(font)
                self.listing.setCurrentItem(row)

    def _activate(self, item: QListWidgetItem) -> None:
        i = self.listing.row(item)
        if self.details.isVisible() and 0 <= i < len(self.items):
            if component := self.items[i].component:
                self.details.hide()
                self.panel.component_clicked.emit(component.uid)

    def check(self) -> None:
        self.show_action.setChecked(self.mode == "show")
        self.hide_action.setChecked(self.mode == "hide")
        self.auto.setChecked(self.mode == "auto")
        for name, action in self.corners.items():
            action.setChecked(self.anchor == CORNERS[name])

    def toggle(self, show: bool) -> None:
        self.mode = "show" if show else "hide"
        self.store.setValue(self.key + "visibility", self.mode)
        self.fit()

    def automatic(self) -> None:
        self.mode = "auto"
        self.store.remove(self.key + "visibility")
        self.fit()

    def place(self, pos: tuple[float, float]) -> None:
        self.anchor = pos
        self.store.setValue(self.key + "position", f"{pos[0]},{pos[1]}")
        self.fit()

    def visible_by_choice(self) -> bool:
        return self.mode == "show" or (self.mode == "auto" and self.has_overlay)

    def sync(self) -> None:
        p = self.panel
        focus = self.analysis.focus if self.analysis else None
        lines = [
            (
                c,
                p.legend_name(i),
                left.isVisible(),
                bool(right is not None and p.state.show_phase and right.isVisible()),
            )
            for i, (c, (left, right)) in enumerate(zip(p.curves, p.layers, strict=True))
        ]
        signature = (
            p.theme,
            p.active_label,
            tuple(
                (c.style, c.owner, name, left, right, c.path, c.peak, c.peak_hz)
                for c, name, left, right in lines
            ),
        )
        changed = self._signature != signature
        if not changed and self._focus == focus:
            if self.analysis and self.isVisible() and self.drag is None:
                # Zoom can move the peak without changing the visible series.
                self._position(self.bounds())
            return
        self._signature = signature
        self._focus = focus
        analysis = p.state.sensitivity or any(
            c.band or c.faint or c.tolerance for c, *_ in lines
        )
        self.has_overlay = analysis or any(
            c.slot and (left or right) for c, _, left, right in lines
        )
        visible = [
            (c, entry(c.focused(focus) if self.analysis else c, name, p.theme, phase))
            for c, name, left, right in lines
            for phase, show in ((False, left), (True, right))
            if show
        ]
        self.items = tuple(item for _, item in visible)
        if analysis:
            self.items = tuple(self.items[i] for i in legend_indices(self.items))
        self.sources = (
            sources(visible, p.active_label)
            if self.has_overlay and self.group_sources and not analysis
            else []
        )
        if changed:
            self.details.hide()
        self.details.setEnabled(bool(self.items))
        self.setAccessibleName("\n".join(i.text for i in self.items))
        self.fit()

    def bounds(self) -> QRect:
        p = self.panel
        bounds: QRect = (
            p.plot.mapFromScene(p.view.sceneBoundingRect())
            .boundingRect()
            .intersected(p.plot.viewport().rect())
            .adjusted(5, 5, -5, -5)
        )

        return bounds.translated(p.plot.viewport().mapTo(p, QPoint()))

    def fit(self) -> None:
        # The legend lives outside the plot subtree. During deferred deletion
        # the viewport can still send layout events after its ViewBox is gone.
        if not isValid(self.panel.view):
            return
        area = self.bounds()
        if not self.items or not self.visible_by_choice():
            self.hide()
            # Maximizing can center the plot while comparison data is
            # pending. Keep the last measured rectangle at its plot anchor.
            if not area.isEmpty():
                self.resize(self.size().boundedTo(area.size()))
                self._position(area)
            return
        font = self.panel.font()
        font.setBold(False)
        font.setPixelSize(max(10, round(self.panel.fontMetrics().height() * 0.74)))
        self.setFont(font)
        fm = QFontMetricsF(font)
        self.step = max(14, ceil(fm.height()) + 2)
        keys = (
            self.sources
            if self.mode == "auto" and self.sources
            else [Key(i.text, (i,)) for i in self.items]
        )
        # Reserve bold metrics for every component, so the legend and its
        # hit targets stay stationary as the pointer moves between rows.
        self.bold = QFont(font)
        self.bold.setBold(True)
        self.columns = aligned(self.items, QFontMetricsF(self.bold))
        self.cells = (
            ranked_cells(keys, area, self.columns, self.step)
            if self.columns
            else arrange(keys, area, fm, self.step)
        )
        if self.cells:
            width = max(c.rect.right() for c in self.cells) + 2
            height = self.cells[-1].rect.bottom() + 4
        else:
            height = self.step + 6
            noun = "components" if self.columns else "curves"
            self.summary = f"{len(self.items)} {noun} ▸"
            if fm.horizontalAdvance(self.summary) + 12 > area.width():
                self.summary = "▸"
            width = ceil(fm.horizontalAdvance(self.summary)) + 12
        if width > area.width() or height > area.height():
            self.hide()
            return
        self.resize(width, height)
        self._position(area)
        self.show()
        self.raise_()
        self.update()
        if self.analysis:
            self.analysis.refresh_peak()

    def _position(self, area: QRect) -> None:
        # QWidget.move schedules damage for both uncovered and occupied
        # regions. Reuse the measured cells throughout a drag.
        x, y = self.anchor
        left = area.x() + round(x * (area.width() - self.width()))
        top = area.y() + round(y * (area.height() - self.height()))
        if (
            self.analysis
            and self.mode == "auto"
            and self.drag is None
            and not self.store.contains(self.key + "position")
            and (uid := self.analysis.persistent_focus)
        ):
            # Respect a user position. Only move the default corner for a
            # permanent selection, never in response to a transient hover.
            curve = next(c for c in self.analysis.curves if c.path == uid)
            overlay = self.analysis.inspection.overlay
            if overlay.in_view(curve.peak_hz, curve.peak):
                peak = overlay.point(log10(curve.peak_hz), curve.peak).toPoint()
                point = overlay.mapTo(self.panel, peak)
                rect = QRect(QPoint(left, top), self.size()).adjusted(-6, -6, 6, 6)
                if rect.contains(point):
                    left = area.right() - self.width() + 1
        self.move(left, top)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self._list_view:
            if event.type() == QEvent.Type.MouseMove and isinstance(event, QMouseEvent):
                index = self.listing.indexAt(event.position().toPoint()).row()
                item = self.items[index] if 0 <= index < len(self.items) else None
                self._preview(item.component.uid if item and item.component else None)
            elif event.type() == QEvent.Type.Leave:
                self._preview(None)
            return False
        if event.type() == QEvent.Type.Hide:
            self.hide()
        elif event.type() in (
            QEvent.Type.Move,
            QEvent.Type.Resize,
            QEvent.Type.Show,
            QEvent.Type.FontChange,
        ):
            self.fit()
        return False

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        theme = self.panel.theme
        bg = QColor(theme.canvas)
        bg.setAlpha(179)
        painter.setBrush(bg)
        painter.setPen(QColor(theme.border))
        painter.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 3, 3)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QColor(theme.text))
        fm = QFontMetricsF(self.font())
        if not self.cells:
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.summary)
        for cell in self.cells:
            x, y = cell.rect.x() + 2, cell.rect.y()
            samples = cell.key.samples
            component = samples[0].component
            if component and component.selected:
                samples[0].highlight(painter, QRectF(cell.rect))
                painter.setFont(self.bold)
            for j, item in enumerate(samples):
                mid = y + self.step // 2 + 4 * j - 2 * (len(samples) - 1)
                item.sample(painter, x, mid, 23)
            painter.setPen(QColor(theme.text))
            if component and self.columns:
                metrics = QFontMetricsF(self.bold) if component.selected else fm
                self.columns.draw(
                    painter, component, x + 29, y + 1 + fm.ascent(), metrics
                )
                if component.selected:
                    painter.setFont(self.font())
                continue
            for text in cell.lines:
                painter.drawText(x + 29, y + 1 + self.fontMetrics().ascent(), text)
                y += self.step
        painter.end()

    def enterEvent(self, event: QEnterEvent) -> None:
        self.panel.inspection.clear()
        if self.analysis and self.drag is None:
            self._preview(self._component_at(event.position().toPoint()))
        super().enterEvent(event)

    def _preview(self, uid: UUID | None) -> None:
        if self.analysis and uid != self._hover and isValid(self.panel.view):
            self._hover = uid
            self.analysis.preview_component(uid)

    def leaveEvent(self, event: QEvent) -> None:
        self._preview(None)
        super().leaveEvent(event)

    def hideEvent(self, event: QHideEvent) -> None:
        self._preview(None)
        super().hideEvent(event)
        if self.analysis and isValid(self.panel.view):
            self.analysis.refresh_peak()

    def wheelEvent(self, event: QWheelEvent) -> None:
        # Keep the same trackpad gesture accumulator as the underlying view.
        self.panel.controls.eventFilter(self.panel.plot.viewport(), event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if self.panel.controls.eventFilter(self.panel.plot.viewport(), event):
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self._preview(None)
            self.drag = event.position().toPoint()
            self._pressed = self._component_at(self.drag)
            self.moved = False
            self.panel.inspection.clear()
        event.accept()

    def _component_at(self, point: QPoint) -> UUID | None:
        for cell in self.cells:
            if cell.rect.contains(point) and (
                component := cell.key.samples[0].component
            ):
                return component.uid
        return None

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self.drag is not None:
            if (
                not self.moved
                and (event.position().toPoint() - self.drag).manhattanLength() < 4
            ):
                event.accept()
                return
            self.moved = True
            delta = self.pos() + event.position().toPoint() - self.drag
            area = self.bounds()
            self.anchor = relative_position(delta, area, self.width(), self.height())
            self._position(area)
            if self.analysis:
                self.analysis.refresh_peak()
        elif self.analysis:
            self._preview(self._component_at(event.position().toPoint()))
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self.panel.controls.eventFilter(self.panel.plot.viewport(), event):
            return
        if self.drag is not None:
            self.drag = None
            if self.moved:
                self.place(self.anchor)
            elif self._pressed:
                if self._pressed == self._component_at(event.position().toPoint()):
                    self.panel.component_clicked.emit(self._pressed)
            elif self.items:
                self.details.popup(self.mapToGlobal(self.rect().bottomLeft()))
        event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        event.accept()

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:
        self.panel.controls.eventFilter(self.panel.plot.viewport(), event)
        event.accept()


def relative_position(
    point: QPoint, area: QRect, width: int, height: int
) -> tuple[float, float]:
    def fraction(offset: int, span: int) -> float:
        return min(1.0, max(0.0, offset / max(1, span)))

    return fraction(point.x() - area.x(), area.width() - width), fraction(
        point.y() - area.y(), area.height() - height
    )
