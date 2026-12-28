"""On-axis bass extension controls and a screen-only transition editor."""

from dataclasses import replace
from functools import partial
from math import log10
from uuid import UUID

import pyqtgraph as pg  # type: ignore[import-untyped]
from PySide6.QtCore import QEvent, QLocale, QObject, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QHelpEvent,
    QMouseEvent,
    QPainter,
    QPainterPathStroker,
    QPaintEvent,
    QPen,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QGridLayout,
    QPushButton,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.application.driver_fields import NumericField
from loudspeakerstudio.application.extension import designs, initial_limits, target
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import recordings, reference_axis
from loudspeakerstudio.models import DriverElement
from loudspeakerstudio.models.circuits import BassExtension

from .curve_styles import driver
from .driver_assignment import Choice
from .enclosure_form import SECTION_SPACING, choice_row, hint_label, numeric_row
from .numeric_edit import NumericEdit
from .result_plots import ResultDiagram


class ExtensionEditor(QWidget):
    changed = Signal()
    rejected = Signal(str)
    navigate = Signal()

    def __init__(self, session: ProjectSession) -> None:
        super().__init__()
        self.session = session
        self.owner: UUID | None = None
        self.link = BassExtension()
        self.dragging = False
        self._options: list[tuple[UUID, UUID | None]] = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.enable = QCheckBox("Extend bass response")
        self.enable.setToolTip(
            "Extend the measured frequency response at low frequencies "
            "using the simulated enclosure response."
        )
        layout.addWidget(self.enable)
        self.enable.clicked.connect(self._enable)
        self.controls = QWidget()
        form = QVBoxLayout(self.controls)
        form.setSpacing(SECTION_SPACING)
        form.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.controls)
        self.controls.hide()
        self.design = Choice("Enclosure Design")
        self.design.activated.connect(self._select)
        form.addLayout(choice_row("Enclosure Design", self.design))
        self.scope = hint_label("Half-space model · no baffle correction")
        self.scope.setToolTip(
            "A finite baffle can change bass level and phase even with a close "
            "match in the transition. Verify against a full-range measurement. "
            "Avoid applying baffle correction twice."
        )
        self.scope.setAccessibleDescription(self.scope.toolTip())
        form.addWidget(self.scope)
        grid = QGridLayout()
        form.addLayout(grid)
        self.fields = (NumericEdit(), NumericEdit())
        for i, editor in enumerate(self.fields):
            label = ("Transition start", "Transition end")[i]
            numeric_row(grid, i, label, editor, "Hz")
            editor.setAccessibleName(label + " (Hz)")
            editor.setToolTip("20–1000 Hz. Step by 1 Hz, or 10 Hz with Shift.")
            editor.editingFinished.connect(partial(self._finish, i))
            editor.stepped.connect(partial(self._step, i))
            editor.boundary.connect(session.gesture_boundary)
        self.open = QPushButton("Open in Enclosure")
        self.open.clicked.connect(self.navigate.emit)
        form.addWidget(self.open)
        self.hide()

    def bind(self, part: DriverElement | None) -> None:
        uid = part.component_id if part and part.driver_id else None
        if uid != self.owner:
            for field in self.fields:
                field.end_draft()
                field.disarm()
        self.owner = uid
        self.setVisible(uid is not None)
        if part is None or uid is None:
            self.link = BassExtension()
            self.changed.emit()
            return
        project = self.session.project
        link = part.extension
        if link is None:
            link = initial_limits(recordings(project, reference_axis(project)).get(uid))
        choices = designs(project)
        self._options = [(v.id, c.id if c else None) for v, c in choices]
        labels = [
            v.name if not c or len(v.chambers) == 1 else f"{v.name} · {c.name}"
            for v, c in choices
        ]
        if labels != [self.design.itemText(i) for i in range(self.design.count())]:
            self.design.clear()
            self.design.addItems(labels)
        if link.design is None and not link.enabled:
            matches = [
                (v.id, c.id)
                for v, c in choices
                if c and any(i.driver_id == part.driver_id for i in c.drivers)
            ]
            if len(matches) == 1:
                link = replace(link, design=matches[0][0], chamber=matches[0][1])
        index = next(
            (
                i
                for i, pair in enumerate(self._options)
                if pair == (link.design, link.chamber)
            ),
            -1,
        )
        self.design.setPlaceholderText(
            "Unavailable"
            if link.design
            else "Select design"
            if choices
            else "No enclosure designs"
        )
        self.design.setCurrentIndex(index)
        self.design.setToolTip(
            labels[index]
            if index >= 0
            else "Select a design or open Enclosure to create one."
        )
        self.design.setEnabled(bool(choices))
        self.scope.setVisible(link.enabled and target(project, link) is not None)
        self.enable.setChecked(link.enabled)
        self.controls.setVisible(link.enabled)
        self.link = link
        self._display()
        self.changed.emit()

    def _display(self) -> None:
        for field, value in zip(
            self.fields, (self.link.start_hz, self.link.end_hz), strict=True
        ):
            field.setEnabled(self.link.enabled)
            if not field.isModified():
                text = (
                    str(float(value))
                    .removesuffix(".0")
                    .replace(".", QLocale.system().decimalPoint())
                )
                if text != field.text():
                    cursor = field.cursorPosition()
                    field.setText(text)
                    if field.hasFocus():
                        field.setCursorPosition(min(cursor, len(text)))

    def _apply(self, link: BassExtension, gesture: str = "") -> None:
        if self.owner:
            try:
                self.session.set_extension(self.owner, link, gesture=gesture)
            except ValueError as exc:
                self.enable.setChecked(self.link.enabled)
                pair = (self.link.design, self.link.chamber)
                self.design.setCurrentIndex(
                    self._options.index(pair) if pair in self._options else -1
                )
                self._display()
                self.rejected.emit(str(exc))

    def _enable(self, on: bool) -> None:
        link = self.link
        if on and link.chamber and target(self.session.project, link) is None:
            link = replace(link, design=None, chamber=None)
        self._apply(replace(link, enabled=on))

    def _select(self, index: int) -> None:
        if 0 <= index < len(self._options):
            design, chamber = self._options[index]
            self._apply(replace(self.link, design=design, chamber=chamber))

    def _finish(self, i: int) -> None:
        field = self.fields[i]
        if not field.isModified():
            return
        field.end_draft()
        try:
            value = NumericField("frequency", "Frequency", "Hz", optional=False).parse(
                field.text()
            )
            assert value is not None
            self.move_limit(i, value)
            field.confirmed()
        except ValueError as exc:
            self.rejected.emit(str(exc))
        self._display()

    def _step(self, i: int, n: int, coarse: bool) -> None:
        current = (self.link.start_hz, self.link.end_hz)[i]
        self.move_limit(i, current + n * (10 if coarse else 1), "wheel")

    def move_limit(self, i: int, hz: float, source: str = "") -> None:
        if source:
            hz = max(20, min(1000, hz))
            if (i == 0 and hz >= self.link.end_hz) or (
                i == 1 and hz <= self.link.start_hz
            ):
                return
        new = (
            replace(self.link, start_hz=hz) if i == 0 else replace(self.link, end_hz=hz)
        )
        self._apply(new, source + str(i) if source else "")


class TransitionOverlay(QWidget):
    """Transparent viewport sibling of scene graphics, absent from chart export."""

    def __init__(self, plot: ResultDiagram, editor: ExtensionEditor) -> None:
        super().__init__(plot.plot.viewport())
        self.panel = plot
        self.editor = editor
        self.handle: int | None = None
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.guides = tuple(
            pg.PlotDataItem(antialias=True, dynamicRangeLimit=None) for _ in range(2)
        )
        self._shown: tuple[object, ...] | None = None
        for item in self.guides:
            item.hide()
            item.setZValue(2)
            # Keep edit aids out of PlotItem's data series and export inventory.
            item.setLogMode(True, False)
            plot.view.addItem(item, ignoreBounds=True)
        plot.presentation_changed.connect(self.sync)
        plot.plot.viewport().installEventFilter(self)
        plot.view.sigRangeChanged.connect(self.sync)
        plot.view.sigResized.connect(self.sync)
        editor.changed.connect(self.sync)
        self.sync()

    def sync(self) -> None:
        self.setGeometry(self.panel.plot.viewport().rect())
        link = self.editor.link
        owner = self.editor.owner
        result = self.editor.session.simulation.current
        active = (
            link.enabled
            and link.chamber is not None
            and owner in result.extended
            and any(c.total and not c.slot for c in self.panel.curves)
        )
        visible = active and any(
            c.total and not c.slot and left.isVisible()
            for c, (left, _) in zip(self.panel.curves, self.panel.layers, strict=True)
        )
        guides = result.guides.get(owner) if visible and owner is not None else None
        ratio = self.panel.devicePixelRatioF()
        key = (guides, self.panel.theme, ratio)
        changed = self._shown != key
        if changed:
            self._shown = key
            for index, item in enumerate(self.guides):
                guide = guides[index] if guides else None
                if guide is None:
                    item.hide()
                    continue
                pen = QPen(driver(index + 1, self.panel.theme))
                pen.setCosmetic(True)
                pen.setWidthF(1.35 * ratio)
                pen.setCapStyle(Qt.PenCapStyle.FlatCap)
                pen.setDashPattern([5, 3] if index == 0 else [9, 3, 2, 3])
                item.setData(guide.hz, guide.level_db, pen=pen, connect="finite")
                item.show()
        self.setVisible(active)
        self.panel.set_transition((link.start_hz, link.end_hz) if active else None)
        if changed:
            # Solved plots cache viewport pixels independently of scene changes.
            self.panel.inspection.cache.invalidate()
        if self.isHidden():
            self._release()
        self.update()

    def bounds(self) -> QRectF:
        return self.panel.plot_bounds()

    def position(self, hz: float) -> float:
        low, high = self.panel.state.log_frequency
        rect = self.bounds()
        return rect.left() + rect.width() * (log10(hz) - low) / (high - low)

    def _points(self) -> tuple[float, float]:
        link = self.editor.link
        return self.position(link.start_hz), self.position(link.end_hz)

    def paintEvent(self, event: QPaintEvent) -> None:
        rect = self.bounds()
        left, right = self._points()
        painter = QPainter(self)
        painter.setClipRect(rect)
        color = QColor(self.panel.theme.symbol_accent)
        painter.setPen(QPen(color, 1.6))
        height = self.fontMetrics().height() + 4
        link = self.editor.link
        for i, (x, hz) in enumerate(((left, link.start_hz), (right, link.end_hz))):
            if not rect.left() <= x <= rect.right():
                continue
            painter.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
            text = f"{hz:g} Hz"
            width = self.fontMetrics().horizontalAdvance(text) + 10
            label = QRectF(
                min(max(rect.left(), x - width / 2), rect.right() - width),
                rect.bottom() - (i + 1) * (height + 2),
                width,
                height,
            )
            painter.fillRect(label, QColor(self.panel.theme.canvas))
            painter.drawText(label, Qt.AlignmentFlag.AlignCenter, text)
        painter.end()

    def _release(self) -> None:
        if self.handle is not None:
            self.handle = None
            self.editor.dragging = False
            self.editor.session.end_gesture()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        kind = event.type()
        if kind == QEvent.Type.Resize:
            self.sync()
        if kind in (QEvent.Type.Hide, QEvent.Type.UngrabMouse):
            self._release()
        if (
            isinstance(event, QHelpEvent)
            and not self.isHidden()
            and self.bounds().contains(event.pos())
        ):
            hit = QPainterPathStroker()
            hit.setWidth(7)
            plot = self.panel.plot
            labels = ("Original measurement", "Aligned enclosure simulation")
            for item, label in zip(self.guides, labels, strict=True):
                if item.isVisible():
                    transform = item.curve.deviceTransform(plot.viewportTransform())
                    path = transform.map(item.curve.getPath())
                    if hit.createStroke(path).contains(QPointF(event.pos())):
                        QToolTip.showText(
                            event.globalPos(), label + " · system sum", plot
                        )
                        return True
        if self.isHidden() or not isinstance(event, QMouseEvent):
            return False
        p = event.position()
        rect = self.bounds()
        if (
            kind == QEvent.Type.MouseButtonPress
            and event.button() == Qt.MouseButton.LeftButton
            and rect.contains(p)
        ):
            x = self._points()
            i = min((0, 1), key=lambda j: abs(x[j] - p.x()))
            if abs(x[1] - x[0]) < 2:
                # The two handles can share a pixel at low zoom.
                i = 0 if p.y() >= rect.center().y() else 1
            if abs(x[i] - p.x()) <= 6:
                self.handle = i
                self.editor.dragging = True
                self.editor.session.gesture_boundary(True)
                self.panel.inspection.clear()
                return True
        if self.handle is None:
            return False
        if kind == QEvent.Type.MouseMove and rect.width() > 0:
            low, high = self.panel.state.log_frequency
            fraction = max(0.0, min(1.0, (p.x() - rect.left()) / rect.width()))
            hz = 10 ** (low + fraction * (high - low))
            self.editor.move_limit(self.handle, round(hz, 1), "drag")
            return True
        if (
            kind == QEvent.Type.MouseButtonRelease
            and event.button() == Qt.MouseButton.LeftButton
        ):
            self._release()
            return True
        return False
