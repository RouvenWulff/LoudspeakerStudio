"""Native cabinet previews. Only the explicit adoption command writes geometry."""

from decimal import Decimal
from functools import partial

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPaintEvent, QPen, QPolygonF, QResizeEvent
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.models.enclosure import Chamber, Principle
from loudspeakerstudio.models.ports import Shape
from loudspeakerstudio.models.project import Project
from loudspeakerstudio.models.proposals import (
    GAP,
    PRESETS,
    Proposal,
    frequency,
    proposals,
)

from .appearance import DARK, Theme, secondary_font, title_font
from .cabinet_drawing import projection
from .driver_assignment import Choice
from .enclosure_form import detail, litres, number


class Comparison(QWidget):
    """One viewport for all elevations, with one scale and common baseline."""

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumHeight(113)
        self.theme = DARK
        self.view = 0
        self.single: int | None = None
        self.options: tuple[Proposal, ...] = ()
        self.chamber: Chamber | None = None
        self.sizes: list[float] = []

    def paintEvent(self, event: QPaintEvent) -> None:
        perspective = self.view == 0
        section = self.view == 2
        cell = self.width() / (3 if self.single is None else 1)
        height = self.height() - 16
        with QPainter(self) as painter:
            t = self.theme
            painter.fillRect(self.rect(), QColor(t.canvas))
            painter.setPen(QColor(t.dots))
            for y in range(8, self.height(), 16):
                for x in range(8, self.width(), 16):
                    painter.drawPoint(x, y)
            painter.setPen(QColor(t.border))
            for k in (1, 2):
                painter.drawLine(round(k * cell), 0, round(k * cell), self.height())
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            scale = float("inf")
            for p in self.options:
                dims = p.result.geometry.outer if p.result else None
                if dims:
                    width = dims.depth if section else dims.width
                    scale = min(
                        scale,
                        (cell - 16)
                        / (width + (0.34 * dims.depth if perspective else 0)),
                        height
                        / (dims.height + (0.21 * dims.depth if perspective else 0)),
                    )
            visible = (
                self.options
                if self.single is None
                else self.options[self.single : self.single + 1]
            )
            for index, p in enumerate(visible):
                cabinet = p.cabinet
                geometry = p.result.geometry if p.result else None
                area = QRectF(index * cell, 8, cell, height)
                if not cabinet or not geometry or not geometry.outer:
                    painter.setPen(QColor(t.muted))
                    painter.drawText(area, Qt.AlignmentFlag.AlignCenter, "Check inputs")
                    continue
                dims = geometry.outer
                dx = 0.34 * dims.depth * scale if perspective else 0.0
                dy = 0.21 * dims.depth * scale if perspective else 0.0
                area.translate(-dx / 2, (height - dims.height * scale) / 2)
                model = projection(
                    area, cabinet, geometry, 0 if section else 1, scale=scale
                )
                r = model.outline
                painter.setPen(QPen(QColor(t.muted), 1))
                if perspective:
                    offset = QPointF(dx, -dy)
                    a, b, d = r.topLeft(), r.topRight(), r.bottomRight()
                    painter.setBrush(QColor(t.header))
                    painter.drawPolygon(QPolygonF([a, a + offset, b + offset, b]))
                    painter.setBrush(QColor(t.major))
                    painter.drawPolygon(QPolygonF([b, b + offset, d + offset, d]))
                painter.setBrush(QColor(t.hover))
                painter.drawRect(r)
                painter.setBrush(QColor(t.canvas))
                if section:
                    painter.drawRect(model.air)
                if cabinet.recess:
                    painter.drawRect(
                        QRectF(
                            model.air.left(),
                            model.floor,
                            model.air.width(),
                            r.bottom() - model.floor,
                        )
                    )
                if self.chamber:
                    self._openings(painter, p, model.air, scale, section)

    def _openings(
        self, painter: QPainter, p: Proposal, air: QRectF, scale: float, section: bool
    ) -> None:
        c = self.chamber
        assert c
        t = self.theme
        gap = GAP * scale
        bottom = air.bottom() - gap
        painter.setBrush(QColor(t.text))
        if c.principle == Principle.REFLEX and p.result and p.result.port:
            port = c.port
            circular = port.shape == Shape.ROUND
            width = port.diameter_m if circular else port.width_m
            height = port.diameter_m if circular else port.height_m
            if width and height:
                w, h = width * scale, height * scale
                wall = (port.wall_m or 0) * scale
                bottom -= h + wall
                if section:
                    length = float(p.result.port.inside_m or 0) * scale
                    painter.drawRect(QRectF(air.left(), bottom, length, h))
                else:
                    pitch = w + 2 * wall + gap
                    for i in range(min(port.count, 512)):
                        x = air.center().x() + (i - (port.count - 1) / 2) * pitch
                        rect = QRectF(x - w / 2, bottom, w, h)
                        if circular:
                            painter.drawEllipse(rect)
                        else:
                            painter.drawRect(rect)
                bottom -= gap + wall
        if section:
            return
        across = p.name == "Low Profile"
        span = sum(self.sizes) * scale + gap * (len(self.sizes) - 1)
        x = air.center().x() - span / 2 if across else air.center().x()
        y = (air.top() + gap + bottom) / 2
        if not across:
            y -= span / 2
        for size in self.sizes:
            d = size * scale
            centre = QPointF(x + d / 2 if across else x, y if across else y + d / 2)
            for ratio, color in ((0.5, t.text), (0.41, t.muted), (0.22, t.text)):
                painter.setBrush(QColor(color))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawEllipse(centre, d * ratio, d * ratio)
            if across:
                x += d + gap
            else:
                y += d + gap


class CabinetProposals(QWidget):
    requested = Signal(int)

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumWidth(222)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 5, 6, 6)
        layout.setSpacing(5)
        bar = QHBoxLayout()
        self.heading = QLabel("Cabinet Proposals")
        self.heading.setFont(title_font())
        self.target = QLabel()
        self.target.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.views = Choice("Proposal view")
        self.views.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.views.setFixedWidth(134)
        self.views.addItems(["Perspective", "Front", "Side section"])
        self.views.currentIndexChanged.connect(self._view)
        bar.addWidget(self.heading)
        bar.addStretch()
        bar.addWidget(self.views)
        layout.addLayout(bar)
        self.selector = Choice("Cabinet proposal")
        self.selector.addItems(list(PRESETS))
        self.selector.currentIndexChanged.connect(self._arrange)
        layout.addWidget(self.selector)
        layout.addWidget(self.target)
        self.names: list[QLabel] = []
        self.art = Comparison()
        self.grid = grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(6)
        grid.setVerticalSpacing(4)
        layout.addLayout(grid, 1)
        grid.addWidget(self.art, 1, 0, 1, 3)
        grid.setRowStretch(1, 1)
        self.buttons: list[QPushButton] = []
        self.labels: list[list[QLabel]] = []
        for i, name in enumerate(PRESETS):
            grid.setColumnStretch(i, 1)
            label = QLabel(name)
            self.names.append(label)
            label.setFont(title_font())
            grid.addWidget(label, 0, i, Qt.AlignmentFlag.AlignCenter)
            lines = []
            for row in range(2, 7):
                line = QLabel()
                line.setFont(secondary_font() if row != 3 else title_font())
                line.setAlignment(Qt.AlignmentFlag.AlignCenter)
                line.setWordWrap(True)
                line.setSizePolicy(
                    QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum
                )
                grid.addWidget(line, row, i)
                lines.append(line)
            self.labels.append(lines)
            button = QPushButton("Use this design")
            button.setAccessibleName("Use " + name + " design")
            button.clicked.connect(partial(self.requested.emit, i))
            self.buttons.append(button)
            grid.addWidget(button, 7, i)
        self.note = QLabel(
            "Shared scale · Outside H × W × D in mm. "
            "Illustrative only. Check cutouts and clearances."
        )
        self.note.setFont(secondary_font())
        self.note.setWordWrap(True)
        self.note.setObjectName("driverHint")
        layout.addWidget(self.note)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._arrange()

    def _arrange(self) -> None:
        compact = self.width() < 485
        self.selector.setVisible(compact)
        self.heading.setText("Proposal" if compact else "Cabinet Proposals")
        self.art.single = self.selector.currentIndex() if compact else None
        for i, button in enumerate(self.buttons):
            show = not compact or self.art.single == i
            self.grid.setColumnStretch(i, int(show))
            self.names[i].setVisible(not compact)
            for widget in self.labels[i]:
                widget.setVisible(show)
            button.setVisible(show)
        self.art.update()

    def _view(self, index: int) -> None:
        self.art.view = index
        self.art.update()

    def apply_theme(self, theme: Theme) -> None:
        self.art.theme = theme
        self.art.update()
        for p, lines in zip(self.art.options, self.labels, strict=False):
            lines[-1].setStyleSheet(
                "color:" + (theme.accent if p.error else theme.muted)
            )

    def show_options(self, c: Chamber | None, project: Project) -> None:
        self.art.chamber = c
        self.art.options = proposals(c, project) if c else ()
        self.art.sizes = []
        self.art.update()
        if not c or not c.volume or not c.volume.manual_m3:
            self.target.setText("Enter net volume")
            self.target.setToolTip("")
            for button, lines in zip(self.buttons, self.labels, strict=True):
                button.setEnabled(False)
                for line in lines:
                    line.clear()
                    line.setToolTip("")
            return
        target = c.volume.manual_m3
        self.target.setText("Target " + litres(target))
        self.target.setToolTip(litres(target, full=True))
        for instance in c.drivers:
            diameter = project.get_driver(
                instance.driver_id
            ).definition.specifications.diameter_m
            if diameter:
                self.art.sizes.append(diameter)
        fb = frequency(c, project)
        for i, p in enumerate(self.art.options):
            dims, net, delta, tuning, status = self.labels[i]
            self.buttons[i].setEnabled(not p.error)
            status.setObjectName("cabinetError" if p.error else "driverHint")
            status.setStyleSheet(
                "color:" + (self.art.theme.accent if p.error else self.art.theme.muted)
            )
            status.setText(p.error or " ".join(p.notes) or "Basic checks passed")
            status.setToolTip(status.text())
            for line in (dims, net, delta, tuning):
                line.clear()
                line.setToolTip("")
            if not p.result or not p.result.geometry.outer or not p.resolved:
                continue
            dims.setText(
                " × ".join(number(x * 1000, 0) for x in p.result.geometry.outer)
            )
            dims.setToolTip(
                "Before rounding, mm\n"
                + " × ".join(detail(x * 1000) for x in p.resolved)
            )
            net.setText(litres(p.result.net) + " net")
            net.setToolTip(litres(p.result.net, full=True))
            if p.result.net is not None:
                difference = (p.result.net - target) * 1000
                delta.setText(
                    "Δ "
                    + (
                        f"{difference:+.3f}"
                        if abs(difference) >= Decimal(".0005")
                        else "<0.001"
                        if difference
                        else "0"
                    )
                    + " L"
                )
            if p.frequency is not None:
                tuning.setText("Fb " + number(p.frequency, 2) + " Hz")
                if fb and number(fb, 2) != number(p.frequency, 2):
                    tuning.setText(
                        number(fb, 2) + " → " + number(p.frequency, 2) + " Hz"
                    )
