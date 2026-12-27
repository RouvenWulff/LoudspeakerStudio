"""One composition for bounded previews, PNG and vector PDF output."""

from collections.abc import Callable
from dataclasses import dataclass
from math import ceil, isfinite

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QImage, QPainter, QPen

from loudspeakerstudio.models import Project
from loudspeakerstudio.models.braces import Stock

from .appearance import Theme, title_font
from .brace_detail import paint_stock
from .export_chart import Chart, Plan, label, paint_chart, plan_chart
from .export_dialog import SizeError
from .export_legend import AUTO
from .export_output import page, pdf, png, wordmark
from .export_width import DEFAULT_WIDTH, MAX_HEIGHT, check_pixels, parse_width
from .schematic import SchematicCanvas
from .schematic_symbols import GRID
from .sonogram import palette
from .sonogram_raster import Key, Raster, prepare


def resolve(key: Key, diff: bool) -> Raster:
    return prepare({key: palette(key[1].classic, diff)})[key]


@dataclass(frozen=True)
class Graphic:
    theme: Theme
    charts: tuple[Chart, ...] = ()
    title: str = ""
    grid: bool = False
    values: bool = True
    legend: bool = True
    transparent: bool = False
    width: int = DEFAULT_WIDTH
    paper: str = "A4"
    landscape: bool = True
    brand: bool = True
    position: str = AUTO
    always: bool = False
    minimum: bool = True
    maximum: bool = True
    proportion: tuple[int, int] | None = None
    stock: Stock | None = None


class Composition:
    def __init__(
        self, options: Graphic, project: Project, canvas: SchematicCanvas | None
    ) -> None:
        self.options = options
        self.canvas: SchematicCanvas | None = None
        self.bounds = QRectF()
        if options.stock:
            self.bounds = QRectF(0, 0, 900, 650)
        elif options.charts:
            for chart in options.charts:
                self.bounds |= chart.rect
            if not any(c.traces or c.raster for c in options.charts):
                raise ValueError(
                    "No visible scientific results · " + options.charts[0].message
                )
        else:
            assert canvas is not None
            self.canvas = canvas
            canvas.apply_theme(options.theme)
            canvas.display(project)
            for symbol in canvas.symbols.values():
                for caption, _ in symbol.captions:
                    caption.setVisible(
                        options.values
                        or bool(symbol.label and caption is symbol.captions[0][0])
                    )
            self.bounds = canvas.content_bounds()
        if self.bounds.isEmpty():
            raise ValueError("No occupied content")
        self.page = page(options.paper, options.landscape)
        self.title_font = QFont()
        self.title_font.setPixelSize(21)
        self.header = 37 if options.title or options.brand else 0
        self.title_top = 8
        if options.title and options.brand:
            mark = title_font(brand=True)
            mark.setPixelSize(22)
            ink = QFontMetricsF(mark)
            left = (
                1182
                - ink.horizontalAdvance("Loudspeaker")
                - ink.horizontalAdvance("Studio")
            )
            if (
                600
                + QFontMetricsF(self.title_font).horizontalAdvance(options.title) / 2
                + 16
                > left
            ):
                self.header += 32
                self.title_top += 32
        self.aspect = self.bounds.height() / self.bounds.width()

        self._layouts: dict[bool, tuple[QSize, list[Plan]]] = {}

    def layout(self, as_pdf: bool) -> tuple[QSize, list[Plan]]:
        if as_pdf not in self._layouts:
            self._layouts[as_pdf] = self._plan(as_pdf)
        return self._layouts[as_pdf]

    def logical_height(self, size: QSize, as_pdf: bool) -> float:
        shape = self.options.proportion
        if as_pdf and shape:
            return 1200 * shape[1] / shape[0]
        return 1200 * size.height() / size.width()

    def _plan(self, as_pdf: bool) -> tuple[QSize, list[Plan]]:
        o = self.options
        width = parse_width(o.width) if not as_pdf else DEFAULT_WIDTH
        shape = o.proportion
        if shape and any(type(v) is not int or v <= 0 for v in shape):
            raise SizeError("Enter a positive width and height.")
        if as_pdf:
            size = self.page.paintRectPixels(96).size()
        elif shape:
            # Round half up once for the complete graphic, including the header.
            w, h = shape
            pixels = (width * h + w // 2) // w
            check_pixels(width, pixels)
            size = QSize(width, pixels)
        else:
            height_px = width * (1168 * self.aspect + self.header + 32) / 1200
            if not isfinite(height_px) or height_px <= 0 or height_px > MAX_HEIGHT:
                raise SizeError(
                    "PNG too tall. Reduce width or select one plot (24,000 px max)."
                )
            size = QSize(width, ceil(height_px))
        source = self.bounds
        dx = 1168 / source.width()
        height = self.logical_height(size, as_pdf)
        scale = min(size.width() / 1200, size.height() / height)
        available = height - self.header - 32
        if shape and (available < 120 or scale < 0.25):
            raise SizeError(
                "Too little room for readable output. "
                "Choose a less extreme aspect ratio or larger paper."
            )
        dy = available / source.height()
        plans = []
        offset = 0.0
        # Add each row's largest outside legend once so paired plots and
        # subsequent rows keep their original axes and horizontal alignment.
        for top in sorted({chart.rect.y() for chart in o.charts}):
            extra = 0.0
            for chart in o.charts:
                r = chart.rect
                if r.y() != top:
                    continue
                area = QRectF(
                    16 + (r.x() - source.x()) * dx,
                    16 + self.header + offset + (top - source.y()) * dy,
                    r.width() * dx,
                    r.height() * dy,
                )
                plan = plan_chart(
                    chart,
                    area,
                    o.position if o.legend else None,
                    o.always,
                    as_pdf or shape is not None,
                    o.minimum,
                    o.maximum,
                )
                if shape:
                    # Reject tiny panels or forced keys before allocating the image.
                    text_size = (
                        12
                        * scale
                        * plan.scale
                        * (plan.legend.scale if plan.legend else 1)
                    )
                    if text_size < 5:
                        raise SizeError(
                            "Diagram labels would be too small. Increase the output "
                            "size, change the ratio or export a single diagram."
                        )
                extra = max(extra, plan.target.height() - area.height())
                plans.append(plan)
            offset += extra
        if not as_pdf and not shape:
            total = size.height() + ceil(offset * width / 1200)
            check_pixels(width, total)
            size.setHeight(total)
        return size, plans

    def dimensions(self, as_pdf: bool) -> QSize:
        return QSize(self.layout(as_pdf)[0])

    def image(
        self,
        preview: bool = False,
        as_pdf: bool = False,
        raster: Callable[[Key, bool], Raster] = resolve,
    ) -> QImage:
        size = self.dimensions(as_pdf)
        if preview:
            size.scale(1280, 1000, Qt.AspectRatioMode.KeepAspectRatio)
        image = QImage(size, QImage.Format.Format_ARGB32_Premultiplied)
        if image.isNull():
            raise MemoryError("Insufficient memory for this image")
        image.fill(Qt.GlobalColor.transparent)
        p = QPainter(image)
        try:
            self.paint(p, size, raster, as_pdf)
        finally:
            p.end()
        return image

    def encode(self, as_pdf: bool) -> bytes:
        if as_pdf:
            return pdf(
                self.page,
                lambda p, d: self.paint(p, QSize(d.width(), d.height()), resolve, True),
            )
        return png(self.image())

    def paint(
        self,
        p: QPainter,
        size: QSize,
        raster: Callable[[Key, bool], Raster],
        as_pdf: bool,
    ) -> None:
        o = self.options
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        final, plans = self.layout(as_pdf)
        height = self.logical_height(final, as_pdf)
        # Reflow in document coordinates, then center one uniform transform
        # on both the preview device and the final printable page.
        scale = min(size.width() / 1200, size.height() / height)
        if as_pdf:
            p.fillRect(0, 0, size.width(), size.height(), Qt.GlobalColor.white)
        p.translate(
            (size.width() - 1200 * scale) / 2, (size.height() - height * scale) / 2
        )
        p.scale(scale, scale)
        box = QRectF(0, 0, 1200, height)
        if not o.transparent:
            p.fillRect(box, QColor(o.theme.canvas))
        if o.title:
            p.setFont(self.title_font)
            p.setPen(QColor(o.theme.text))
            label(p, QRectF(18, self.title_top, 1164, 37), o.title)
        if o.brand:
            wordmark(p, o.theme, QRectF(852, 10, 330, 32))
        box.adjust(16, 16 + self.header, -16, -16)
        source = self.bounds
        if o.stock:
            paint_stock(p, box, o.stock, o.theme)
        elif self.canvas:
            scale = min(box.width() / source.width(), box.height() / source.height())
            frame = QRectF(0, 0, source.width() * scale, source.height() * scale)
            frame.moveCenter(box.center())
            if o.grid:
                p.setPen(
                    QPen(
                        QColor(o.theme.dots),
                        max(0.8, scale * 1.25),
                        Qt.PenStyle.SolidLine,
                        Qt.PenCapStyle.RoundCap,
                    )
                )
                if GRID * scale >= 3:
                    for i in range(
                        ceil(source.left() / GRID), ceil(source.right() / GRID)
                    ):
                        for j in range(
                            ceil(source.top() / GRID), ceil(source.bottom() / GRID)
                        ):
                            p.drawPoint(
                                QPointF(
                                    frame.left() + (i * GRID - source.left()) * scale,
                                    frame.top() + (j * GRID - source.top()) * scale,
                                )
                            )
            self.canvas.view.scene().render(p, frame, source)
        else:
            for plan in plans:
                paint_chart(p, plan, o.theme, raster)
