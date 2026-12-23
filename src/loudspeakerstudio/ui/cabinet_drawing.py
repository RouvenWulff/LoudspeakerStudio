"""Native scale drawing and volume readout for one rectangular chamber."""

from dataclasses import dataclass
from math import hypot

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPen,
    QPolygonF,
    QResizeEvent,
)
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.models.cabinet import Cabinet, Geometry
from loudspeakerstudio.models.volume import Balance, VolumeIssue

from .appearance import DARK, Theme, secondary_font, title_font
from .driver_assignment import Choice
from .enclosure_form import litres, number

_CENTER = Qt.AlignmentFlag.AlignCenter


@dataclass(frozen=True)
class Projection:
    outline: QRectF
    air: QRectF
    labels: tuple[str, ...]
    floor: float


def projection(
    area: QRectF,
    cabinet: Cabinet,
    geometry: Geometry,
    view: int,
    *,
    scale: float | None = None,
) -> Projection:
    """Apply one uniform transform. Rear elevation reverses left and right."""
    outer, clear = geometry.outer, geometry.clear
    assert outer and clear
    width = outer.width if view else outer.depth
    span = clear.width if view else clear.depth
    near = cabinet.panel(("front", "left", "right")[view])
    top = cabinet.panel("top")
    assert near is not None and top is not None
    if scale is None:
        scale = min(area.width() / width, area.height() / outer.height)
    rect = QRectF(0, 0, width * scale, outer.height * scale)
    rect.moveCenter(area.center())
    air = QRectF(
        rect.left() + near * scale,
        rect.top() + top * scale,
        span * scale,
        clear.height * scale,
    )
    labels = tuple(
        f"{number(length * 1000, 0)} mm"
        for length in (width, outer.height, span, clear.height)
    )
    return Projection(rect, air, labels, rect.bottom() - scale * cabinet.recess)


class Drawing(QWidget):
    dimension = Signal(str, bool)

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.theme = DARK
        self.cabinet = Cabinet()
        self.geometry_data = Geometry()
        self.view = 0
        self.shared_scale: float | None = None
        self.targets: list[tuple[QRectF, str, bool]] = []
        self.setToolTip("Double-click a dimension to edit its value.")
        self.setAccessibleName("Dimensioned cabinet drawing")
        self.setFont(secondary_font())

    def layout_data(self) -> Projection | None:
        if not self.geometry_data.outer:
            return None
        margin = self.fontMetrics().height() + 28
        area = QRectF(self.rect()).adjusted(margin, margin, -margin, -margin)
        if self.shared_scale is not None:
            # Outer margins reserve the two shared height dimensions.
            left = margin if self.view == 1 else 0
            right = margin if self.view == 2 else 0
            area = QRectF(self.rect()).adjusted(
                left, margin + self.fontMetrics().height() + 6, -right, -margin
            )
        return projection(
            area, self.cabinet, self.geometry_data, self.view, scale=self.shared_scale
        )

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            for rect, key, internal in self.targets:
                if rect.contains(event.position()):
                    self.dimension.emit(key, internal)
                    return
        super().mouseDoubleClickEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        self.targets.clear()
        t = self.theme
        with QPainter(self) as p:
            p.fillRect(self.rect(), QColor(t.canvas))
            data = self.layout_data()
            if not data:
                p.setPen(QColor(t.muted if self.geometry_data.missing else t.accent))
                p.drawText(
                    self.rect().adjusted(12, 10, -12, -10),
                    _CENTER | Qt.TextFlag.TextWordWrap,
                    self.geometry_data.error,
                )
                return
            p.setPen(QPen(QColor(t.minor), 1.5))
            for x in range(10, self.width(), 20):
                for y in range(10, self.height(), 20):
                    p.drawPoint(x, y)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            r, a = data.outline, data.air
            if self.shared_scale is not None:
                p.setPen(QColor(t.muted))
                height = self.fontMetrics().height()
                title = ("Side Section", "Front", "Rear")[self.view]
                width = self.fontMetrics().horizontalAdvance(title) + 6
                p.drawText(
                    QRectF(
                        r.center().x() - width / 2,
                        r.top() - 2 * height - 30,
                        width,
                        height,
                    ),
                    _CENTER,
                    title,
                )
            p.setPen(QPen(QColor(t.text), 1.2))
            p.setBrush(QColor(t.header))
            p.drawRect(r)
            if not self.view:
                hatch = QBrush(QColor(t.muted), Qt.BrushStyle.BDiagPattern)
                p.fillRect(r, hatch)
                p.fillRect(a, QColor(t.canvas))
                if self.cabinet.recess:
                    void = QRectF(
                        a.left(), data.floor, a.width(), r.bottom() - data.floor
                    )
                    p.fillRect(void, QColor(t.canvas))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawPolyline(
                        QPolygonF(
                            [
                                void.bottomLeft(),
                                void.topLeft(),
                                void.topRight(),
                                void.bottomRight(),
                            ]
                        )
                    )
                    p.setPen(QPen(QColor(t.canvas), 2))
                    p.drawLine(void.bottomLeft(), void.bottomRight())
            outline = QPen(QColor(t.symbol_accent), 1.2)
            if self.view:
                outline.setStyle(Qt.PenStyle.DashLine)
                if self.cabinet.recess:
                    p.setPen(outline)
                    p.drawLine(
                        QPointF(a.left(), data.floor), QPointF(a.right(), data.floor)
                    )
            tint = QColor(t.symbol_accent)
            tint.setAlpha(17)
            p.setBrush(tint)
            p.setPen(outline)
            p.drawRect(a)
            for i, (start, end, offset) in enumerate(
                (
                    (r.topLeft(), r.topRight(), QPointF(0, -17)),
                    (r.topLeft(), r.bottomLeft(), QPointF(-17, 0)),
                    (
                        a.bottomLeft(),
                        a.bottomRight(),
                        QPointF(0, r.bottom() - a.bottom() + 17),
                    ),
                    (
                        a.topRight(),
                        a.bottomRight(),
                        QPointF(r.right() - a.right() + 17, 0),
                    ),
                )
            ):
                # Front carries external width/height, rear the clear pair.
                # Both depths belong to the side section.
                if (
                    self.shared_scale is not None
                    and i not in ((0, 2), (0, 1), (2, 3))[self.view]
                ):
                    continue
                self._dimension(
                    p,
                    start,
                    end,
                    offset,
                    data.labels[i],
                    t.text if i < 2 else t.symbol_accent,
                )

    def _dimension(
        self,
        p: QPainter,
        start: QPointF,
        end: QPointF,
        offset: QPointF,
        label: str,
        color: str,
    ) -> None:
        p.save()
        p.setPen(QPen(QColor(color), 1))
        vertical = bool(offset.x())
        side = 1 if (offset.x() if vertical else offset.y()) > 0 else -1
        for anchor in (start, end):
            p.drawLine(
                anchor,
                anchor + offset + QPointF(4 * side, 0)
                if vertical
                else anchor + offset + QPointF(0, 4 * side),
            )
        center = (start + end) * 0.5 + offset
        p.translate(center)
        if vertical:
            p.rotate(-90)
        half = hypot(end.x() - start.x(), end.y() - start.y()) / 2
        p.drawLine(QPointF(-half, 0), QPointF(half, 0))
        p.setBrush(QColor(color))
        for sign in (-1, 1):
            x = half * sign
            tail = x + sign * (6 if half < 10 else -6)
            p.drawPolygon(
                QPolygonF([QPointF(x, 0), QPointF(tail, -2), QPointF(tail, 2)])
            )
        height = self.fontMetrics().height()
        # Unequal panels can put a very short inside dimension near an edge.
        extent = self.height() if vertical else self.width()
        at = center.y() if vertical else center.x()
        radius = self.fontMetrics().horizontalAdvance(label) / 2 + 3
        shift = min(extent - radius - 3, max(radius + 3, at)) - at
        x = (-shift if vertical else shift) - radius
        label_box = QRectF(x, side * (height / 2 + 3) - height / 2, 2 * radius, height)
        p.drawText(label_box, _CENTER, label)
        key = "height" if vertical else ("width" if self.view else "depth")
        self.targets.append(
            (p.transform().mapRect(label_box).adjusted(-2, -2, 2, 2), key, side > 0)
        )
        p.restore()


class CabinetDrawings(QWidget):
    """Allocate three horizontal spans at one scale, or one full-size view."""

    def __init__(self) -> None:
        super().__init__()
        self.drawings = (Drawing(self), Drawing(self), Drawing(self))
        self.drawings[2].view = 2
        self.setMinimumHeight(216)
        self.combined = False

    def arrange(self, index: int) -> None:
        front, side, rear = self.drawings
        front.view = (1, 1, 0, 2)[index]
        self.combined = index == 0 and front.geometry_data.outer is not None
        side.setVisible(self.combined)
        rear.setVisible(self.combined)
        self._place()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._place()

    def _place(self) -> None:
        front, side, rear = self.drawings
        outer = front.geometry_data.outer
        if not self.combined or not outer:
            self.setMinimumWidth(210)
            front.shared_scale = None
            front.setGeometry(self.rect())
            front.update()
            return
        metrics = front.fontMetrics()
        margin = metrics.height() + 28
        # The surrounding scroll area provides a fallback below the label minimum.
        minimum = (
            max(
                metrics.horizontalAdvance("Side Section"),
                metrics.horizontalAdvance("0000.00 mm"),
            )
            + 18
        )
        self.setMinimumWidth(2 * margin + 3 * minimum)
        available = max(3 * minimum, self.width() - 2 * margin)
        height = max(1, self.height() - 2 * margin - metrics.height() - 6)
        gap = max(14, min(40, available // 24))
        # Reserve a minimum cell for very shallow or narrow faces. Whichever
        # constraint binds, the same pixels per metre apply to all three.
        scale = min(
            height / outer.height,
            (available - 3 * gap) / (2 * outer.width + outer.depth),
            (available - minimum - 2 * gap) / (2 * outer.width),
            (available - 2 * minimum - gap) / outer.depth,
        )
        face = max(minimum, outer.width * scale + gap)
        section = max(minimum, outer.depth * scale + gap)
        spare = max(0.0, available - 2 * face - section)
        split = margin + round(face + spare / 3)
        for drawing, x, width in (
            (front, 0, split),
            (side, split, self.width() - 2 * split),
            (rear, self.width() - split, split),
        ):
            drawing.shared_scale = scale
            drawing.setGeometry(x, 0, width, self.height())
            drawing.update()


class CabinetView(QWidget):
    """Keep warnings and the volume balance visible below the projection."""

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        header = QWidget()
        header.setObjectName("cabinetBar")
        controls = QHBoxLayout(header)
        controls.setContentsMargins(9, 0, 4, 0)
        self.title = QLabel("Cabinet drawing")
        self.title.setFont(title_font())
        controls.addWidget(self.title, 1)
        self.views = Choice("Cabinet view")
        self.views.addItems(["Combined", "Front", "Side Section", "Rear"])
        self.views.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.views.setMinimumWidth(164)
        controls.addWidget(self.views)
        layout.addWidget(header)
        self.strip = CabinetDrawings()
        self.drawing, self.side, self.rear = self.strip.drawings
        # Pan only the drawings. The selector and totals remain accessible even
        # when the user gives most of the window to the configuration pane.
        self.drawing_scroll = QScrollArea()
        self.drawing_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.drawing_scroll.setWidgetResizable(True)
        self.drawing_scroll.setMinimumHeight(
            self.strip.minimumHeight()
            + self.drawing_scroll.horizontalScrollBar().sizeHint().height()
        )
        self.drawing_scroll.setWidget(self.strip)
        layout.addWidget(self.drawing_scroll, 1)
        self.views.currentIndexChanged.connect(self._view)
        self._view(0)
        self.legend = QLabel()
        self.legend.setAlignment(_CENTER)
        self.legend.setFont(secondary_font())
        self.legend.setContentsMargins(6, 5, 6, 6)
        self.legend.setWordWrap(True)
        layout.addWidget(self.legend)
        self.metrics = QWidget()
        self.metrics.setObjectName("cabinetBar")
        grid = QGridLayout(self.metrics)
        grid.setContentsMargins(8, 8, 8, 8)
        grid.setSpacing(4)
        self.values = []
        self.names = []
        for idx, name in enumerate(
            (
                "Gross volume",
                "Drivers",
                "Radiators",
                "Additional",
                "Tuning",
                "Net volume",
            )
        ):
            title = QLabel(name)
            title.setFont(secondary_font())
            title.setObjectName("driverHint")
            value = QLabel("—")
            value.setFont(title_font())
            grid.addWidget(title, 2 * (idx // 3), idx % 3, _CENTER)
            grid.addWidget(value, 2 * (idx // 3) + 1, idx % 3, _CENTER)
            grid.setColumnStretch(idx % 3, 1)
            self.values.append(value)
            self.names.append(title)
        self.columns = 3
        self.grid = grid
        self.names[3].setToolTip("Bracing, crossover and additional displacement")
        self.warning = QLabel()
        self.warning.setWordWrap(True)
        self.warning.setAlignment(_CENTER)
        grid.addWidget(self.warning, 4, 0, 1, 3)
        layout.addWidget(self.metrics)

    def _view(self, index: int) -> None:
        self.strip.arrange(index)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.title.setVisible(self.width() >= 390)
        cols = 6 if self.width() >= 740 else 3
        if cols == self.columns:
            return
        self.columns = cols
        for i, (name, value) in enumerate(zip(self.names, self.values, strict=True)):
            self.grid.addWidget(name, 2 * (i // cols), i % cols, _CENTER)
            self.grid.addWidget(value, 2 * (i // cols) + 1, i % cols, _CENTER)
            self.grid.setColumnStretch(i, int(i < cols))
        self.grid.addWidget(self.warning, 4, 0, 1, cols)

    def apply_theme(self, theme: Theme) -> None:
        for drawing in self.strip.drawings:
            drawing.theme = theme
            drawing.update()
        for label in self.values[-2:]:
            label.setStyleSheet(f"color:{theme.symbol_accent};")
        self._legend()

    def _legend(self) -> None:
        c = self.drawing.cabinet
        theme = self.drawing.theme
        self.legend.setText(
            f'External　 ·　<span style="color:{theme.symbol_accent}">'
            f"Internal clear</span>　 ·　Recess {number(c.recess * 1000, 0)} mm"
        )
        self.legend.setVisible(self.drawing.geometry_data.outer is not None)

    def show_balance(self, cabinet: Cabinet, result: Balance) -> None:
        for drawing in self.strip.drawings:
            drawing.cabinet = cabinet
            drawing.geometry_data = result.geometry
        self._view(self.views.currentIndex())
        self._legend()
        self.names[2].setText("Ports" if result.port else "Radiators")
        for label, amount in zip(
            self.values,
            (
                result.geometry.gross,
                result.drivers,
                result.port.displacement_m3 if result.port else result.radiators,
                result.additional,
                None,
                result.net,
            ),
            strict=True,
        ):
            label.setText(
                litres(
                    amount,
                    places=1 if label in (self.values[0], self.values[-1]) else 2,
                )
            )
            label.setToolTip("" if amount is None else litres(amount, full=True))
        if result.omission_note:
            for label in (*self.values[1:4], self.values[-1]):
                label.setToolTip(
                    (label.toolTip() + "\n" + result.omission_note).strip()
                )
        messages = list(result.warnings)
        invalid = bool(
            set(result.issues)
            & {
                VolumeIssue.INVALID_PORT,
                VolumeIssue.NONPOSITIVE,
                VolumeIssue.ASSIGNMENT_CONFLICT,
            }
        )
        if VolumeIssue.MISSING_RADIATOR in result.issues:
            messages.append("Assign a passive radiator.")
        self.warning.setText(" ".join(messages))
        self.warning.setVisible(bool(messages))
        color = self.drawing.theme.accent if invalid else self.drawing.theme.muted
        self.warning.setStyleSheet(f"color:{color};")
