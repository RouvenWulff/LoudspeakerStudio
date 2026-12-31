"""Live legend above the cached plot, independent of layout and simulation."""

from dataclasses import dataclass
from math import ceil, isfinite
from typing import TYPE_CHECKING

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, QSize, Qt
from PySide6.QtGui import (
    QActionGroup,
    QColor,
    QContextMenuEvent,
    QEnterEvent,
    QFontMetricsF,
    QIcon,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPen,
    QPixmap,
    QWheelEvent,
)
from PySide6.QtWidgets import QListWidget, QListWidgetItem, QWidget, QWidgetAction

from .appearance import Theme
from .export_output import wrap
from .submenus import add_submenu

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
class Entry:
    text: str
    color: QColor
    style: Qt.PenStyle
    width: float
    long_dash: bool = False
    phase_overlay: bool = False

    def pen(self) -> QPen:
        pen = QPen(self.color, self.width, self.style)
        if self.long_dash:
            pen.setDashPattern([8, 3])
        if self.style != Qt.PenStyle.SolidLine and not self.phase_overlay:
            pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        return pen


def entry(curve: "Curve", title: str, theme: Theme, phase: bool = False) -> Entry:
    if phase:
        return Entry(
            title + " · Phase",
            curve.color(theme),
            curve.pen_style if curve.slot else Qt.PenStyle.DashLine,
            1.3,
            phase_overlay=True,
        )
    return Entry(
        title,
        curve.color(theme),
        curve.pen_style,
        curve.width(theme),
        curve.long_dash,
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
        self.panel = panel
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
        self._signature: object = None
        self.drag: QPoint | None = None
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
        listing_action = QWidgetAction(self.details)
        listing_action.setDefaultWidget(self.listing)
        self.details.addAction(listing_action)
        self.details.aboutToShow.connect(self._details)
        self.menu.aboutToShow.connect(self.check)
        self.setCursor(Qt.CursorShape.SizeAllCursor)
        self.setAccessibleDescription("Click for all curves · Drag to move")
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
                p.setPen(item.pen())
                p.drawLine(1, 8, 31, 8)
            QListWidgetItem(QIcon(image), item.text, self.listing)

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
                (c.style, c.owner, name, left, right) for c, name, left, right in lines
            ),
        )
        if self._signature == signature:
            return
        self._signature = signature
        analysis = p.state.sensitivity or any(
            c.band or c.faint or c.tolerance for c, *_ in lines
        )
        self.has_overlay = analysis or any(
            c.slot and (left or right) for c, _, left, right in lines
        )
        visible = [
            (c, entry(c, name, p.theme, phase))
            for c, name, left, right in lines
            for phase, show in ((False, left), (True, right))
            if show
        ]
        if analysis:
            example = next((c for c, _ in visible if c.faint), None)
            visible = [(c, item) for c, item in visible if not c.faint or c is example]
        self.items = tuple(item for _, item in visible)
        self.sources = (
            sources(visible, p.active_label)
            if self.has_overlay and self.group_sources and not analysis
            else []
        )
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
        self.cells = arrange(keys, area, fm, self.step)
        if self.cells:
            width = max(c.rect.right() for c in self.cells) + 2
            height = self.cells[-1].rect.bottom() + 4
        else:
            height = self.step + 6
            self.summary = f"{len(self.items)} curves ▸"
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

    def _position(self, area: QRect) -> None:
        # QWidget.move schedules damage for both uncovered and occupied
        # regions. Reuse the measured cells throughout a drag.
        x, y = self.anchor
        self.move(
            area.x() + round(x * (area.width() - self.width())),
            area.y() + round(y * (area.height() - self.height())),
        )

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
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
        if not self.cells:
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.summary)
        for cell in self.cells:
            x, y = cell.rect.x() + 2, cell.rect.y()
            samples = cell.key.samples
            for j, item in enumerate(samples):
                mid = y + self.step // 2 + 4 * j - 2 * (len(samples) - 1)
                painter.setPen(item.pen())
                painter.drawLine(x, mid, x + 23, mid)
            painter.setPen(QColor(theme.text))
            for text in cell.lines:
                painter.drawText(x + 29, y + 1 + self.fontMetrics().ascent(), text)
                y += self.step
        painter.end()

    def enterEvent(self, event: QEnterEvent) -> None:
        self.panel.inspection.clear()
        super().enterEvent(event)

    def wheelEvent(self, event: QWheelEvent) -> None:
        # Keep the same trackpad gesture accumulator as the underlying view.
        self.panel.controls.eventFilter(self.panel.plot.viewport(), event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if self.panel.controls.eventFilter(self.panel.plot.viewport(), event):
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag = event.position().toPoint()
            self.moved = False
            self.panel.inspection.clear()
        event.accept()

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
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self.panel.controls.eventFilter(self.panel.plot.viewport(), event):
            return
        if self.drag is not None:
            self.drag = None
            if self.moved:
                self.place(self.anchor)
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
