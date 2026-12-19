"""Engineering viewports with logarithmic frequency grids."""

from math import log10

import pyqtgraph as pg  # type: ignore[import-untyped]
from PySide6.QtCore import QLocale, QRect, Qt
from PySide6.QtGui import (
    QColor,
    QFontMetrics,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import (
    QGraphicsPathItem,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QStyleOptionGraphicsItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .appearance import Theme, title_font
from .diagram_axes import FrequencyAxis, OrdinateAxis, frequency_labels, ordinate_width
from .diagram_selector import DiagramHeader, SelectorBar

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


class _PlotBox(QGridLayout):
    """Fit the entire chart including axes and legend below the fixed header."""

    single = False

    def setGeometry(self, rect: QRect) -> None:
        if self.single:
            minimum = self.minimumSize()
            width = min(
                rect.width(), max(minimum.width(), round(rect.height() * 4 / 3))
            )
            height = min(
                rect.height(), max(minimum.height(), round(rect.width() * 3 / 4))
            )
            rect = QRect(
                rect.x() + (rect.width() - width) // 2,
                rect.y() + (rect.height() - height) // 2,
                width,
                height,
            )
        super().setGeometry(rect)


class Diagram(QWidget):
    """Reusable empty plot with a logarithmic frequency viewport in Hz."""

    def __init__(
        self,
        title: str,
        unit: str,
        scale: tuple[int, int, int] | None,
        *,
        selectable: bool = False,
    ) -> None:
        super().__init__()
        self.setAccessibleName(title)
        self.setToolTip("Simulation results are unavailable in this development build.")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.title: QLabel | QToolButton
        self.header: DiagramHeader
        if selectable:
            self.selector = SelectorBar(title, unit)
            self.header = self.selector
            self.title = self.selector.title
            self.unit = self.selector.unit
        else:
            self.header = DiagramHeader()
            header = QHBoxLayout(self.header)
            header.setContentsMargins(10, 0, 10, 0)
            header.setSpacing(6)
            self.title = QLabel(title)
            self.title.setFont(title_font())
            header.addWidget(self.title)
            self.unit = QLabel(unit)
            header.addWidget(self.unit, 1, Qt.AlignmentFlag.AlignRight)
        layout.addWidget(self.header)

        self.frequency = FrequencyAxis()
        self.plot = pg.PlotWidget(
            enableMenu=False,
            axisItems={
                "bottom": self.frequency,
                "left": OrdinateAxis("left"),
                "right": OrdinateAxis("right"),
            },
        )
        self.plot.setAccessibleName(f"{title} — no data")
        self.plot.setMinimumSize(180, 90)
        self.plot.setInteractive(False)
        self.plot.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        item = self.plot.getPlotItem()
        item.hideAxis("right")
        self.metrics = QFontMetrics(self.font())
        self.overhang = self.metrics.horizontalAdvance("20k") // 2 + 5
        self._plot_margins(secondary=False)
        item.hideButtons()
        item.setMouseEnabled(x=False, y=False)
        item.setLogMode(x=True, y=False)
        item.setXRange(_X_MIN, _X_MAX, padding=0)
        self.frequency.configure(self.font(), self.overhang)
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

        self.plot_box = box = _PlotBox()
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
        self.frequency.set_labels(
            frequency_labels(
                (20, 20000),
                [log10(hz) for hz in _MAJOR_HZ],
                self.view.width(),
                [self.font()],
            )
        )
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
        self.header.apply_theme(theme)
        self.plot.setBackground(theme.canvas)
        self.unit.setStyleSheet(f"color: {theme.muted}")
        self.empty.setStyleSheet(
            f"background: {theme.canvas}; color: {theme.muted};"
            "padding: 3px 8px; margin: 0 0 32px 24px"
        )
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
