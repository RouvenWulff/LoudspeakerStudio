"""Engineering viewports with logarithmic frequency grids."""

from math import log10

import pyqtgraph as pg  # type: ignore[import-untyped]
from PySide6.QtCore import QLocale, Qt
from PySide6.QtGui import (
    QColor,
    QFontMetrics,
    QPainter,
    QPainterPath,
    QPen,
    QResizeEvent,
)
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsPathItem,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QStyleOptionGraphicsItem,
    QVBoxLayout,
    QWidget,
)

from .appearance import Theme, header_height, title_font
from .diagram_axes import ordinate_width

# Each scaled ordinate specifies its lower limit, upper limit and major step.
# Spinorama uses an additional independent index scale.
_PANELS = (
    ("SPL", "dB SPL", (60, 110, 5)),
    ("Spinorama", "dB", (60, 110, 5)),
    ("Impedance", "Ω", (0, 40, 5)),
    ("Acoustic Phase", "°", (-180, 180, 45)),
    ("Horizontal Directivity", "dB", (60, 110, 5)),
    ("Vertical Directivity", "dB", (60, 110, 5)),
)
_MAJOR_HZ = (20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000)
_MINOR_HZ = tuple(
    factor * decade for decade in (10, 100, 1000) for factor in (3, 4, 6, 7, 8, 9)
)
_X_MIN, _X_MAX = log10(_MAJOR_HZ[0]), log10(_MAJOR_HZ[-1])


class _GridItem(QGraphicsPathItem):
    """Rasterize cosmetic grid lines consistently across widget translations."""

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionGraphicsItem,
        widget: QWidget | None = None,
    ) -> None:
        # A ViewBox edge can map to 9.999999999999998 locally but exactly 38
        # under a 28 px header. Remove transform roundoff before Qt selects
        # the pixel row. Keep the data path and device scaling intact.
        path = painter.worldTransform().map(self.path())
        for index in range(path.elementCount()):
            point = path.elementAt(index)
            path.setElementPositionAt(index, round(point.x, 10), round(point.y, 10))
        painter.save()
        painter.resetTransform()
        painter.setPen(self.pen())
        painter.drawPath(path)
        painter.restore()


def _grid(
    frequencies: tuple[int, ...], levels: tuple[float, ...], low: int, high: int
) -> QGraphicsPathItem:
    """Draw grid geometry in ViewBox coordinates, outside the data series."""
    path = QPainterPath()
    for hz in frequencies:
        x = log10(hz)
        path.moveTo(x, low)
        path.lineTo(x, high)
    for level in levels:
        path.moveTo(_X_MIN, level)
        path.lineTo(_X_MAX, level)
    grid = _GridItem(path)
    grid.setZValue(-10)
    grid.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
    return grid


class _DiagramTitle(QLabel):
    """Keep the plane readable next to an angle selector at minimum width."""

    def __init__(self, title: str) -> None:
        super().__init__(title)
        self.full_title = title

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        name = self.full_title
        if name.endswith(" Directivity") or name == "Acoustic Phase":
            if self.fontMetrics().horizontalAdvance(name) > self.width():
                name = "Phase" if name == "Acoustic Phase" else name[0] + " Directivity"
            if (
                name.endswith(" Directivity")
                and self.fontMetrics().horizontalAdvance(name) > self.width()
            ):
                name = name[0] + " Dir."
            self.setText(name)
            self.setToolTip(self.full_title if name != self.full_title else "")


class Diagram(QWidget):
    """Reusable empty plot with a logarithmic frequency viewport in Hz."""

    def __init__(
        self, title: str, unit: str, scale: tuple[int, int, int] | None
    ) -> None:
        super().__init__()
        self.setAccessibleName(title)
        self.setToolTip("Simulation results are unavailable in this development build.")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.header = QFrame()
        self.header.setObjectName("diagramHeader")
        self.header.setFixedHeight(header_height())
        header = QHBoxLayout(self.header)
        header.setContentsMargins(10, 0, 10, 0)
        header.setSpacing(6)
        self.title = _DiagramTitle(title)
        self.title.setFont(title_font())
        header.addWidget(self.title)
        self.unit = QLabel(unit)
        header.addWidget(self.unit, 1, Qt.AlignmentFlag.AlignRight)
        layout.addWidget(self.header)

        self.plot = pg.PlotWidget(enableMenu=False)
        self.plot.setAccessibleName(f"{title} — no data")
        self.plot.setMinimumSize(180, 90)
        self.plot.setInteractive(False)
        self.plot.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        item = self.plot.getPlotItem()
        self.metrics = QFontMetrics(self.font())
        self.overhang = self.metrics.horizontalAdvance("20k") // 2 + 5
        self._plot_margins(secondary=False)
        item.hideButtons()
        item.setMouseEnabled(x=False, y=False)
        item.setLogMode(x=True, y=False)
        item.setXRange(_X_MIN, _X_MAX, padding=0)
        self.frequency = item.getAxis("bottom")
        self.frequency.enableAutoSIPrefix(False)
        self.ordinate = item.getAxis("left")
        for axis in (self.frequency, self.ordinate):
            axis.setStyle(
                tickLength=-3, tickFont=self.font(), hideOverlappingLabels=self.overhang
            )
        self.axis_text_width = self._reserve_ordinate("left")
        self.levels: tuple[int, ...] = ()
        if scale is None:
            # Use the empty ViewBox's unit interval only to span the grid height.
            low, high = 0, 1
            self.ordinate.setTicks([])
            self.setToolTip(
                "Sound power and directivity index require separate results."
            )
        else:
            low, high, step = scale
            self.levels = tuple(range(low, high + 1, step))
        item.setYRange(low, high, padding=0)
        midpoints = tuple((a + b) / 2 for a, b in zip(self.levels, self.levels[1:]))
        self.major_grid = _grid(_MAJOR_HZ, self.levels, low, high)
        self.minor_grid = _grid(_MINOR_HZ, midpoints, low, high)
        self.view = item.getViewBox()
        for grid in (self.minor_grid, self.major_grid):
            self.view.addItem(grid, ignoreBounds=True)
        self.view.sigResized.connect(self._label_ticks)
        self._label_ticks()

        box = QGridLayout()
        box.addWidget(self.plot, 0, 0)
        self.empty = QLabel("No data")
        self.empty.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        box.addWidget(self.empty, 0, 0, Qt.AlignmentFlag.AlignCenter)
        layout.addLayout(box, 1)

    def _reserve_ordinate(self, side: str, suffix: str = "") -> int:
        axis = self.plot.getAxis(side)
        width = ordinate_width(self.font(), QLocale.system().decimalPoint(), suffix)
        # Ticks point inwards. Allow the renderer's text offset and rounding.
        axis.setWidth(width + axis.style["tickTextOffset"][0] + 1)
        return width

    def _plot_margins(self, *, secondary: bool) -> None:
        # The secondary axis already clears the last frequency label.
        self.plot.getPlotItem().layout.setContentsMargins(
            4, self.metrics.height() // 2 + 3, 4 if secondary else self.overhang, 2
        )

    def _label_ticks(self) -> None:
        """Thin labels according to the actual plot area, retaining all grid lines."""
        width = self.view.width()
        # The shortest major interval is a factor of two on the log scale.
        gap = width * log10(2) / (_X_MAX - _X_MIN)
        ticks: tuple[int, ...] = _MAJOR_HZ
        if gap < self.metrics.horizontalAdvance("20k") + 8:
            ticks = (20, 100, 500, 2000, 20000)
        if width < 7 * self.metrics.horizontalAdvance("20k"):
            ticks = (20, 200, 2000, 20000)
        frequency_ticks = []
        for hz in _MAJOR_HZ:
            label = str(hz) if hz < 1000 else f"{hz // 1000}k"
            frequency_ticks.append((log10(hz), label if hz in ticks else ""))
        self.frequency.setTicks([frequency_ticks])
        if self.levels:
            intervals = len(self.levels) - 1
            available = max(1, int(self.view.height() / (self.metrics.height() + 2)))
            # Use an integral divisor so both ends remain labeled.
            stride = next(
                n
                for n in range(1, intervals + 1)
                if intervals % n == 0 and intervals // n <= available
            )
            self.ordinate.setTicks(
                [
                    [
                        (v, str(v) if i % stride == 0 else "")
                        for i, v in enumerate(self.levels)
                    ]
                ]
            )

    def apply_theme(self, theme: Theme) -> None:
        """Refresh plot and axis colors without replacing the view."""
        self.header.setStyleSheet(
            f"#diagramHeader {{background: {theme.header};"
            f"border-bottom: 1px solid {theme.border};}}"
        )
        self.plot.setBackground(theme.canvas)
        self.unit.setStyleSheet(f"color: {theme.muted}")
        self.empty.setStyleSheet(
            f"background: {theme.canvas}; color: {theme.muted};"
            "padding: 3px 8px; margin: 0 0 32px 24px"
        )
        self.frequency.setLabel("Frequency (Hz)", color=theme.muted)
        for axis in (self.frequency, self.ordinate):
            axis.setPen(theme.muted)
            axis.setTextPen(theme.muted)
        for grid, color in (
            (self.major_grid, theme.major),
            (self.minor_grid, theme.minor),
        ):
            pen = QPen(QColor(color))
            pen.setCosmetic(True)
            grid.setPen(pen)


class DiagramWorkspace(QWidget):
    """Six independent diagram instances in the initial row-major order."""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("diagrams")
        layout = QGridLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(1)
        from .result_plots import ResultDiagram, SpinoramaDiagram, TraceDiagram

        self.response = ResultDiagram("SPL", "dB SPL", (60, 110, 5))
        self.impedance = ResultDiagram("Impedance", "Ω", (0, 40, 5))
        self.phase = TraceDiagram(*_PANELS[3])
        self.horizontal = TraceDiagram(*_PANELS[4])
        self.vertical = TraceDiagram(*_PANELS[5])
        self.power = SpinoramaDiagram(*_PANELS[1])
        self.response.inspection.link(
            self.power.inspection,
            self.impedance.inspection,
            self.phase.inspection,
            self.horizontal.inspection,
            self.vertical.inspection,
        )
        self.panels = [
            self.response,
            self.phase,
            self.impedance,
            self.power,
            self.horizontal,
            self.vertical,
        ]
        for index, panel in enumerate(self.panels):
            row, column = divmod(index, 2)
            layout.addWidget(panel, row, column)
            layout.setRowStretch(row, 1)
            layout.setColumnStretch(column, 1)

    def reserve_headers(self, curves_width: int) -> None:
        """Keep both columns equal even when only one has wide controls."""
        layout = self.layout()
        assert isinstance(layout, QGridLayout)
        label = self.horizontal.title.fontMetrics().horizontalAdvance("H Dir.")
        unit = self.horizontal.unit.fontMetrics().horizontalAdvance("dB SPL")
        minimum = max(
            label
            + unit
            + curves_width
            + 2 * self.horizontal.controls.plus.width()
            + 24,
            self.response.header.minimumSizeHint().width(),
        )
        for column in range(2):
            layout.setColumnMinimumWidth(column, minimum)

    def apply_theme(self, theme: Theme) -> None:
        """Apply the theme to each diagram and its surrounding separators."""
        self.setStyleSheet(f"#diagrams {{background: {theme.border}}}")
        for panel in self.panels:
            panel.apply_theme(theme)
