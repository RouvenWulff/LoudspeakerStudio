"""Original driver measurements on the fixed engineering viewports."""

from dataclasses import dataclass
from html import escape

import numpy as np
import pyqtgraph as pg  # type: ignore[import-untyped]
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QPixmap, QResizeEvent
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy

from loudspeakerstudio.application.measurement_target import Group, Measurement
from loudspeakerstudio.models import AcousticMeasurement

from .appearance import DARK, Theme
from .diagrams import Diagram


def _on_axis(record: Measurement) -> bool:
    return isinstance(record, AcousticMeasurement) and record.angle_deg == 0


def _color(record: Measurement, rank: int, theme: Theme) -> QColor:
    """Assign hues before filtering. Reserve amber for measured zero degrees."""
    if _on_axis(record):
        return QColor("#FFC260" if theme == DARK else "#AC5500")
    # Spread adjacent inventory rows around the hue circle, skipping amber.
    hue = (70 + (135 + rank * 137) % 310) % 360
    if not isinstance(record, AcousticMeasurement):
        hue = 174
    return QColor.fromHsl(hue, 185, 175 if theme == DARK else 92)


def swatch(record: Measurement, rank: int, theme: Theme) -> QIcon:
    """Use the same line key in normal and selected table rows."""
    pixmap = QPixmap(16, 5 if _on_axis(record) else 3)
    pixmap.fill(_color(record, rank, theme))
    icon = QIcon(pixmap)
    icon.addPixmap(pixmap, QIcon.Mode.Selected)
    return icon


@dataclass
class _Trace:
    record: Measurement
    item: pg.PlotDataItem
    rank: int
    visible_sample: bool
    points_only: bool

    def style(self, theme: Theme) -> None:
        zero = _on_axis(self.record)
        color = _color(self.record, self.rank, theme)
        pen = None if self.points_only else pg.mkPen(color, width=2.2 if zero else 1.35)
        self.item.setPen(pen)
        self.item.setZValue(2 if zero else 1)
        if self.item.opts["symbol"] is not None:
            self.item.setSymbolBrush(color)


class _Caption(QLabel):
    """Shorten the plane label before sacrificing the axis unit or title."""

    def describe(self, group: Group, value: str) -> None:
        self._options = (
            (f"{group.value} · {value}", f"{group.value[0]} · {value}", group.value[0])
            if value
            else ()
        )
        self._fit()

    def _fit(self) -> None:
        for text in self._options:
            if self.fontMetrics().horizontalAdvance(text) <= self.width():
                self.setText(text)
                return
        self.clear()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._fit()


class MeasurementDiagram(Diagram):
    """Filter original series by inventory slot while preserving the grid."""

    def __init__(self, title: str, unit: str, scale: tuple[int, int, int]) -> None:
        super().__init__(title, unit, scale)
        self._traces: dict[int, _Trace] = {}
        self._theme = DARK
        self.caption = _Caption()
        self.caption.describe(Group.HORIZONTAL, "")
        self.caption.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
        )
        self.caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header = self.header.layout()
        assert isinstance(header, QHBoxLayout)
        header.setStretch(1, 0)
        header.insertWidget(1, self.caption, 1)
        self.setToolTip("Original measured values. No project adjustments applied.")

    def _add(self, record: Measurement, rank: int) -> _Trace:
        hz = record.frequency_hz
        name = record.metadata.original_filename if record.metadata else None
        label = name or "Unknown file"
        if isinstance(record, AcousticMeasurement):
            values = record.spl_db
            angle = (
                "Unknown angle" if record.angle_deg is None else f"{record.angle_deg}°"
            )
            label = f"{angle} · {label}"
        else:
            values = record.magnitude_ohm
        # Count actual samples, not intersections of lines joining off-screen data.
        mask = (
            (hz >= 20)
            & (hz <= 20000)
            & (values >= self.levels[0])
            & (values <= self.levels[-1])
        )
        inside = np.count_nonzero(mask)
        # Extreme finite ordinates can overflow the graphics item's bounding
        # rectangle. Keep only actual visible points in that case, without
        # joining across omitted samples. This is purely a rendering guard.
        points_only = bool(np.any(np.abs(values) > np.finfo(np.float32).max))
        if points_only:
            hz, values = hz[mask], values[mask]
        item = pg.PlotDataItem(name=label, antialias=True, dynamicRangeLimit=None)
        # PlotItem sets log mode on insertion. Supply unmodified Hz exactly once.
        self.plot.getPlotItem().addItem(item, ignoreBounds=True)
        item.setData(
            hz,
            values,
            symbol="o" if inside == 1 or points_only else None,
            symbolSize=6,
            symbolPen=None,
        )
        item.setVisible(bool(inside))
        trace = _Trace(record, item, rank, bool(inside), points_only)
        trace.style(self._theme)
        return trace

    def display(
        self, group: Group, records: dict[int, Measurement], selected: frozenset[int]
    ) -> None:
        """Retain unchanged curves and discard stale records even when slots repeat."""
        for slot, trace in tuple(self._traces.items()):
            if records.get(slot) is not trace.record or (
                selected and slot not in selected
            ):
                self.plot.removeItem(trace.item)
                del self._traces[slot]
        for rank, (slot, record) in enumerate(records.items()):
            if selected and slot not in selected:
                continue
            if slot not in self._traces:
                self._traces[slot] = self._add(record, rank)
            elif self._traces[slot].rank != rank:
                self._traces[slot].rank = rank
                self._traces[slot].style(self._theme)
        count = len(self._traces)
        outside = sum(not t.visible_sample for t in self._traces.values())
        message = "No data" if not count else "Outside view" if outside == count else ""
        self.empty.setText(message)
        self.empty.setVisible(bool(message))
        caption = ""
        if group is not Group.IMPEDANCE:
            caption = str(count)
            if count == 1:
                only = next(iter(self._traces.values())).record
                if isinstance(only, AcousticMeasurement) and only.angle_deg is not None:
                    caption = f"{only.angle_deg}°"
        self.caption.describe(group, caption)
        detail = f"{group.value} · {count} measurements · {outside} outside view"
        if count == 1:
            detail += " · " + next(iter(self._traces.values())).item.name()
        if any(t.points_only for t in self._traces.values()):
            detail += (
                " · Extreme values outside view. Showing visible samples as points."
            )
        self.caption.setToolTip(f"<p>{escape(detail)}</p>")
        self.plot.setAccessibleName(f"{self.title.text()} — {detail}")
        self.plot.setToolTip(f"<p>Original measurements · {escape(detail)}</p>")

    def apply_theme(self, theme: Theme) -> None:
        super().apply_theme(theme)
        self._theme = theme
        self.caption.setStyleSheet(f"color: {theme.muted}")
        for trace in self._traces.values():
            trace.style(theme)
