"""Vector chart presentation from already published samples and display ranges."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np
import pyqtgraph as pg  # type: ignore[import-untyped]
from PySide6.QtCore import QLineF, QLocale, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QImage,
    QLinearGradient,
    QPainter,
    QPdfWriter,
    QPen,
)

from .appearance import Theme
from .diagram_axes import frequency_grid, frequency_labels, linear_grid, ticks
from .diagram_legend import Entry, entry, legend_indices
from .diagram_view import DiagramView, Limits, Samples
from .export_extrema import Annotation, Peak, annotate, extrema
from .export_legend import AUTO, Legend, Stroke, placement
from .measurement_plots import MeasurementDiagram
from .result_plots import SensitivityDiagram, SolvedDiagram, SpinoramaDiagram, _samples
from .sonogram import SonogramDiagram, palette
from .sonogram_raster import Key, Options, Raster, resolution
from .tolerance_bands import BAND_Z, band_path
from .tolerance_peak import label_rect, wash

if TYPE_CHECKING:
    from loudspeakerstudio.simulation.sonogram import Sonogram


@dataclass(frozen=True)
class Trace:
    key: Entry
    hz: Samples
    values: Samples
    phase: bool
    secondary: bool
    redundant: bool = False
    primary_impedance: bool = False
    markers: tuple[Peak, ...] = ()
    band: str = ""
    faint: bool = False
    emphasis: bool = False
    tolerance: bool = False
    nominal: bool = False


@dataclass(frozen=True)
class Chart:
    title: str
    rect: QRectF
    state: DiagramView
    traces: tuple[Trace, ...]
    di: float | None = None
    raster: "tuple[Sonogram, Options, bool] | None" = None
    message: str = ""


def capture(
    panel: SolvedDiagram | MeasurementDiagram, title: str, theme: Theme, slots: set[int]
) -> Chart:
    if panel.inspection.paused:
        raise ValueError(f"{title} is updating or unavailable")
    simple = title in ("Impedance", "SPL")
    title += "  ·  " + panel.unit.text()
    rect = QRectF(panel.geometry())
    state = panel.state
    if isinstance(panel, MeasurementDiagram):
        measured: list[Trace] = []
        for index, (
            (name, ink, primary),
            (hz, level, phase),
            (left, right),
        ) in enumerate(
            zip(
                panel.inspection_keys(theme),
                panel.samples(),
                panel.inspection_layers(),
                strict=True,
            )
        ):
            title_key = panel.identification(index, name)
            if left.isVisible():
                measured.append(
                    Trace(
                        Entry(
                            title_key,
                            ink,
                            Qt.PenStyle.SolidLine,
                            1.8 if primary else 1.2,
                        ),
                        hz,
                        level,
                        False,
                        False,
                        primary_impedance=state.impedance and index == 0,
                    )
                )
            if phase is not None and state.show_phase and right and right.isVisible():
                measured.append(
                    Trace(
                        Entry(
                            title_key + " · Phase",
                            ink,
                            Qt.PenStyle.DashLine,
                            1.3,
                            phase_overlay=True,
                        ),
                        hz,
                        phase,
                        True,
                        True,
                    )
                )
        return Chart(
            title, rect, state, tuple(measured), message="No visible measurements"
        )
    if isinstance(panel, SonogramDiagram):
        if panel.mode != "Current" and 3 not in slots:
            raise ValueError(f"{panel.mode} requires Include Reference")
        return Chart(
            title + "  ·  " + panel.mode,
            rect,
            state,
            (),
            raster=(panel.field, panel.render_options, panel.mode == "Difference")
            if panel.field is not None and panel.resolution and not panel.message
            else None,
            message=panel.message or "No data",
        )
    if state.sensitivity:
        title += "  ·  Estimated |ΔSPL|"
    lines = []
    di = None
    focus = panel.persistent_focus if isinstance(panel, SensitivityDiagram) else None
    for i, (c, (left, right)) in enumerate(
        zip(panel.curves, panel.layers, strict=True)
    ):
        if c.slot not in slots:
            continue
        name = panel.legend_name(i)
        if left.isVisible():
            markers = []
            annotations = panel.inspection.overlay.annotations
            if isinstance(panel, SensitivityDiagram):
                # Export the persistent selection even during a transient preview.
                c = c.focused(focus)
                marker = panel.peak_marker(c, theme) if c.emphasis else None
                annotations = [marker] if marker else []
            for mark in annotations:
                if mark.value is None or mark.series != c.name:
                    continue
                if mark.hz is None:
                    # Keep guide labels near the visible right edge.
                    index = (
                        int(np.searchsorted(c.hz, state.frequency[1], side="right")) - 1
                    )
                else:
                    index = int(np.searchsorted(c.hz, mark.hz))
                if 0 <= index < len(c.hz) and panel.inspection.overlay.in_view(
                    float(c.hz[index]), mark.value
                ):
                    markers.append(Peak(mark.text, index, float(c.hz[index])))
            lines.append(
                Trace(
                    entry(c, name, theme),
                    c.hz,
                    panel.ordinate_values(c),
                    panel.primary_phase,
                    False,
                    simple
                    and not c.slot
                    and c.path is None
                    and not c.metric
                    and c.angle is None
                    and c.name in ("Sum", "System"),
                    primary_impedance=state.impedance and c.slot == 0,
                    markers=tuple(markers),
                    band=c.band,
                    faint=c.faint,
                    emphasis=c.emphasis,
                    tolerance=c.tolerance,
                    nominal=c.total and not c.slot,
                )
            )
            if isinstance(panel, SpinoramaDiagram) and c.index and not state.di_only:
                di = panel._index_zero()
        if right is not None and state.show_phase and right.isVisible():
            lines.append(Trace(entry(c, name, theme, True), c.hz, c.phase, True, True))
    if di is not None:
        title += "  ·  DI (dB)"
    if state.show_phase:
        title += "  ·  Phase (°)"
    return Chart(
        title,
        rect,
        state,
        tuple(lines),
        di,
        message=panel.empty.text() or "No visible samples",
    )


def label(
    p: QPainter,
    rect: QRectF,
    text: str,
    align: Qt.AlignmentFlag = Qt.AlignmentFlag.AlignCenter,
) -> None:
    font = p.font()
    length = QFontMetricsF(font).horizontalAdvance(text)
    if length > rect.width():
        p.save()
        p.translate(rect.left(), rect.top())
        p.scale(rect.width() / length, 1)
        p.drawText(QRectF(0, 0, length + 1, rect.height()), align, text)
        p.restore()
    else:
        p.drawText(rect, align, text)


@dataclass(frozen=True)
class Plan:
    chart: Chart
    target: QRectF
    scale: float
    box: QRectF
    strokes: tuple[Stroke, ...]
    legend: Legend | None
    font: QFont
    annotations: tuple[Annotation, ...]


def project(trace: Trace, state: DiagramView, box: QRectF) -> Stroke:
    """Share coordinates, gaps and isolated markers with collision checks."""
    xl, xh = state.log_frequency
    bottom, top = state.phase if trace.secondary else state.ordinate
    samples = _samples(trace.values, trace.phase)
    edges = np.asarray(samples["connect"], dtype=bool)
    x = box.left() + (np.log10(trace.hz) - xl) * (box.width() / (xh - xl))
    y = box.bottom() - (np.asarray(samples["y"]) - bottom) * (
        box.height() / (top - bottom)
    )
    dots = np.flatnonzero(np.isfinite(y) & ~edges & ~np.roll(edges, 1))
    return Stroke(trace.key, x, y, edges, dots)


def legend_strokes(strokes: tuple[Stroke, ...]) -> tuple[Stroke, ...]:
    indices = legend_indices(tuple(s.key for s in strokes))
    return tuple(strokes[i] for i in indices)


def plan_chart(
    chart: Chart,
    target: QRectF,
    position: str | None,
    always: bool,
    fixed: bool,
    minimum: bool = True,
    maximum: bool = True,
) -> Plan:
    """Lay out the final document once. Only automatic PNG can grow."""
    font = QFont()
    font.setPixelSize(12)
    font.setBold(False)
    fm = QFontMetricsF(font)
    scale = min(target.width() / 400, target.height() / 165, 1.35)
    secondary = (
        chart.state.show_phase or chart.di is not None or chart.raster is not None
    )
    width = target.width() / scale
    box = QRectF(
        49, 31, width - (105 if secondary else 68), target.height() / scale - 58
    )
    strokes = tuple(project(t, chart.state, box) for t in chart.traces)
    primary = next((i for i, t in enumerate(chart.traces) if t.primary_impedance), None)

    def marks(obstacle: QRectF | None = None) -> tuple[Annotation, ...]:
        if primary is None:
            from .marker_rows import rows

            group = [
                (m, s)
                for line, s in zip(chart.traces, strokes, strict=True)
                for m in line.markers
            ]
            if group and chart.state.sensitivity:
                peak, stroke = group[0]
                point = QPointF(stroke.x[peak.index], stroke.y[peak.index])
                rect = label_rect(
                    point,
                    box,
                    peak.text,
                    font,
                    obstacle or QRectF(),
                    lambda r: any(s.crosses(r, box) for s in strokes),
                )
                return (
                    Annotation(peak, point, rect, stroke.key.color, component=True),
                )
            if group and all(
                len(m.text.splitlines()) == 2 and "Hz" in m.text for m, _ in group
            ):
                points = [QPointF(s.x[m.index], s.y[m.index]) for m, s in group]
                w = (
                    max(
                        fm.horizontalAdvance(t)
                        for m, _ in group
                        for t in m.text.splitlines()
                    )
                    + 16
                )

                def blocked(r: QRectF) -> bool:
                    return bool(obstacle and r.intersects(obstacle)) or any(
                        s.crosses(r, box) for s in strokes
                    )

                boxes = rows(
                    box.adjusted(3, 3, -3, -3), points, w, 2 * fm.height() + 8, blocked
                )
                if any(not r.isEmpty() for r in boxes):
                    return tuple(
                        Annotation(m, p, r, s.key.color)
                        for (m, s), p, r in zip(group, points, boxes, strict=True)
                        if not r.isEmpty()
                    )
            labels: tuple[Annotation, ...] = ()
            for line, stroke in zip(chart.traces, strokes, strict=True):
                if line.markers:
                    labels += annotate(
                        list(line.markers),
                        stroke,
                        strokes,
                        box,
                        fm,
                        obstacle,
                        tuple(r for item in labels for r in item.reserved()),
                    )
            return labels
        trace = chart.traces[primary]
        peaks = extrema(trace.hz, trace.values, chart.state, minimum, maximum)
        return annotate(peaks, strokes[primary], strokes, box, fm, obstacle)

    annotations = marks()
    key = None
    trivial = len(strokes) == 1 and chart.traces[0].redundant
    legend_fm = fm
    if chart.state.sensitivity:
        bold = QFont(font)
        bold.setBold(True)
        legend_fm = QFontMetricsF(bold)
    if strokes and position and (position != AUTO or always or not trivial):
        key = placement(
            legend_strokes(strokes),
            box,
            legend_fm,
            position,
            width,
            target if fixed else None,
            tuple(area for annotation in annotations for area in annotation.reserved()),
            obstacles=strokes,
        )
        if (
            key.outside
            and position == AUTO
            and (
                chart.state.sensitivity
                or any(t.band or t.faint or t.tolerance for t in chart.traces)
            )
        ):
            corner = "Inside — Top Right"
            if (
                chart.state.sensitivity
                and annotations
                and annotations[0].point.x() > box.center().x()
            ):
                corner = "Inside — Top Left"
            key = placement(
                legend_strokes(strokes),
                box,
                legend_fm,
                corner,
                width,
                max_fraction=0.45,
            )
        if not key.outside and (position != AUTO or chart.state.sensitivity):
            annotations = marks(key.rect)
        if key.outside:
            if fixed:
                scale = min(scale, key.page_scale(target))
                width = target.width() / scale
                box.setWidth(width - (105 if secondary else 68))
                key.rect.moveLeft((width - key.rect.width()) / 2)
                box.setHeight(target.height() / scale - 62 - key.rect.height())
                key.rect.moveTop(box.bottom() + 27)
                strokes = tuple(project(t, chart.state, box) for t in chart.traces)
                annotations = marks()
            else:
                target = target.adjusted(0, 0, 0, (key.rect.height() + 4) * scale)
    return Plan(chart, target, scale, box, strokes, key, font, annotations)


def _sonogram(
    p: QPainter,
    chart: Chart,
    box: QRectF,
    theme: Theme,
    scale: float,
    resolve: Callable[[Key, bool], Raster],
) -> None:
    assert chart.raster
    field, opts, diff = chart.raster
    state = chart.state
    xl, xh = state.log_frequency
    yl, yh = state.ordinate
    size = resolution(
        field, box.width(), box.height(), scale, state.log_frequency, state.ordinate
    )
    raster = resolve((field, opts, size), diff)
    h, w, _ = raster.rgba.shape
    image = QImage(raster.rgba.tobytes(), w, h, 4 * w, QImage.Format.Format_RGBA8888)
    dx = box.width() / (xh - xl)
    dy = box.height() / (yh - yl)
    x = box.left() + (raster.left - xl) * dx
    y = box.bottom() + (yl + 180) * dy
    sx = (raster.right - raster.left) * dx / (w - 1)
    sy = 360 * dy / (h - 1)
    p.save()
    p.setClipRect(box)
    p.translate(x, y)
    p.scale(1, -1)
    p.drawImage(QRectF(-sx / 2, -sy / 2, sx * w, sy * h), image)
    segments = raster.segments
    if segments.size:
        p.setPen(QPen(QColor(255, 255, 255, 165), 0.85))
        p.drawPath(
            pg.arrayToQPath(segments[:, 0] * sx, segments[:, 1] * sy, connect="pairs")
        )
    p.restore()
    grad = QLinearGradient(0, box.bottom(), 0, box.top())
    for i, (r, g, b, _) in enumerate(palette(opts.classic, diff)):
        grad.setColorAt(i / 255, QColor(int(r), int(g), int(b)))
    p.fillRect(QRectF(box.right() + 6, box.top(), 10, box.height()), grad)
    p.setPen(QColor(theme.text))
    step = next(
        i
        for i in (3, 5, 10, 15, 20, 25, 30, 40, 50, 60)
        if opts.span % i == 0 and opts.span // i <= max(1, int(box.height() / 20))
    )
    for delta in range(0, opts.span + 1, step):
        label(
            p,
            QRectF(
                box.right() + 17,
                box.top() + box.height() * delta / opts.span - 10,
                36,
                20,
            ),
            str(opts.top - delta),
        )


def paint_chart(
    p: QPainter,
    plan: Plan,
    theme: Theme,
    resolve: Callable[[Key, bool], Raster],
) -> None:
    chart, target, box, scale = plan.chart, plan.target, plan.box, plan.scale
    p.save()
    try:
        p.setClipRect(target)
        p.translate(target.topLeft())
        p.scale(scale, scale)
        width = target.width() / scale
        font = QFont(plan.font)
        font.setPixelSize(14)
        font.setBold(True)
        p.setFont(font)
        p.setPen(QColor(theme.text))
        label(p, QRectF(4, 0, width - 8, 22), chart.title)
        font.setPixelSize(12)
        font.setBold(False)
        p.setFont(font)
        state = chart.state
        if chart.raster:
            density = 300 / 96 if isinstance(p.device(), QPdfWriter) else 1.0
            _sonogram(p, chart, box, theme, p.transform().m11() * density, resolve)
        xl, xh = state.log_frequency
        yl, yh = state.ordinate
        dx = box.width() / (xh - xl)
        dy = box.height() / (yh - yl)
        major, minor = frequency_grid(state.log_frequency)
        levels, half = linear_grid(state.ordinate, state.step)
        if state.angular and state.ordinate == (-180, 180):
            levels = list(range(-180, 181, 15))
        for xs, ys, color in ((minor, half, theme.minor), (major, levels, theme.major)):
            if chart.raster and xs is minor:
                continue
            p.setPen(
                QPen(QColor(148, 159, 172, 78) if chart.raster else QColor(color), 0.75)
            )
            for hz in xs:
                x = box.left() + (hz - xl) * dx
                p.drawLine(QLineF(x, box.top(), x, box.bottom()))
            for v in ys:
                y = box.bottom() - (v - yl) * dy
                p.drawLine(QLineF(box.left(), y, box.right(), y))
        p.setPen(QColor(theme.muted))
        p.drawRect(box)
        for pos, text in frequency_labels(state.frequency, major, box.width(), [font]):
            x = box.left() + dx * (pos - xl)
            size = min(box.width() / 2, QFontMetricsF(font).horizontalAdvance(text) + 4)
            label(
                p,
                QRectF(
                    min(width - size, max(0.0, x - size / 2)),
                    box.bottom() + 3,
                    size,
                    22,
                ),
                text,
            )

        def vertical(
            bounds: Limits, grid: list[float], right: bool, degree: bool
        ) -> None:
            for v, text in ticks(bounds, grid, max(1, int(box.height() / 20))):
                y = box.bottom() - (v - bounds[0]) * box.height() / (
                    bounds[1] - bounds[0]
                )
                text = text.replace(".", QLocale.system().decimalPoint()) + (
                    "°" if degree else ""
                )
                label(p, QRectF(box.right() + 4 if right else 0, y - 10, 45, 20), text)

        vertical(state.ordinate, levels, False, state.angular)
        if state.show_phase:
            vertical(state.phase, [0.0], True, True)
        elif chart.di is not None:
            bounds = (yl - chart.di, yh - chart.di)
            vertical(bounds, linear_grid(bounds, state.step)[0], True, False)
        p.save()
        p.setClipRect(box)

        def draw_stroke(stroke: Stroke) -> None:
            p.setPen(stroke.key.pen())
            p.drawPath(pg.arrayToQPath(stroke.x, stroke.y, connect=stroke.edges))
            for i in stroke.dots:
                p.drawEllipse(QPointF(stroke.x[i], stroke.y[i]), 1.8, 1.8)

        pairs = list(zip(chart.traces, plan.strokes, strict=True))
        if state.sensitivity:
            zero = box.bottom() + yl * dy
            for trace, stroke in pairs:
                if trace.emphasis:
                    p.fillPath(
                        band_path(stroke.x, stroke.y, np.full_like(stroke.y, zero)),
                        wash(stroke.key.color),
                    )
        for band in BAND_Z:
            edges = [s for t, s in pairs if t.band == band]
            if len(edges) == 2:
                first, second = edges
                fill = first.key.fill
                if fill is not None:
                    p.fillPath(band_path(first.x, first.y, second.y), fill)
            for edge in edges:
                draw_stroke(edge)
        order = sorted(
            (pair for pair in pairs if not pair[0].band),
            key=lambda pair: (pair[0].emphasis, pair[0].nominal, not pair[0].faint),
        )
        for _, stroke in order:
            draw_stroke(stroke)
        p.restore()
        for annotation in plan.annotations:
            annotation.draw(p, theme)
        if plan.legend:
            plan.legend.draw(p, theme, legend_strokes(plan.strokes))
        elif not chart.traces and not chart.raster:
            label(p, box, chart.message)
    finally:
        p.restore()
