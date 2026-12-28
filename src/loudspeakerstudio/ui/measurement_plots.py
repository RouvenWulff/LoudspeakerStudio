"""Original driver measurements on the interactive engineering viewports."""

from collections.abc import Iterator
from dataclasses import dataclass, replace
from html import escape

import numpy as np
import pyqtgraph as pg  # type: ignore[import-untyped]
from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QColor, QIcon, QPixmap, QResizeEvent
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy

from loudspeakerstudio.application.measurement_target import Group, Measurement
from loudspeakerstudio.models import AcousticMeasurement
from loudspeakerstudio.models.measurement_evidence import canonical

from .appearance import DARK, Theme
from .curve_highlight import Layer
from .curve_styles import IMPEDANCE_RANK, angular, driver, themed
from .diagram_layout import read_range, save_range
from .diagram_view import DiagramView, Samples
from .inspection_overlay import number
from .interactive_diagram import InteractiveDiagram


def _on_axis(record: Measurement) -> bool:
    return (
        isinstance(record, AcousticMeasurement)
        and record.angle_deg is not None
        and canonical(record.angle_deg) == 0
    )


def _color(record: Measurement, rank: int, theme: Theme) -> QColor:
    """Assign hues before filtering. Reserve amber for measured zero degrees."""
    if not isinstance(record, AcousticMeasurement):
        return driver(IMPEDANCE_RANK, theme)
    if _on_axis(record):
        return themed(("#AC5500", "#FFC260"), theme)
    if record.angle_deg is not None:
        return angular(canonical(record.angle_deg), theme, inventory=True)
    return driver(rank, theme)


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
    visible_sample: bool = False
    points_only: bool = False
    phase_item: pg.PlotDataItem | None = None
    phase_points: bool = False

    def style(self, theme: Theme, ratio: float, comparison: bool = False) -> None:
        zero = _on_axis(self.record)
        color = (
            driver(self.rank, theme)
            if comparison
            else _color(self.record, self.rank, theme)
        )
        pen = (
            None
            if self.points_only
            else pg.mkPen(color, width=(1.8 if zero else 1.2) * ratio)
        )
        self.item.setPen(pen)
        self.item.setZValue(2 if zero else 1)
        if self.item.opts["symbol"] is not None:
            self.item.setSymbolBrush(color)
        if self.phase_item is not None:
            self.phase_item.setPen(
                None
                if self.phase_points
                else pg.mkPen(color, width=1.3 * ratio, style=Qt.PenStyle.DashLine)
            )
            self.phase_item.setSymbolBrush(color)


class _Caption(QLabel):
    """Shorten the plane label before sacrificing the axis unit or title."""

    def describe(self, group: Group, value: str) -> None:
        self._options = (
            (
                f"{group.value} · {value}",
                f"{group.value[0]} · {value}",
                value.replace(" of ", "/"),
            )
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


class MeasurementDiagram(InteractiveDiagram):
    """Filter original series by inventory slot while preserving the grid."""

    def __init__(self, title: str, unit: str, scale: tuple[int, int, int]) -> None:
        super().__init__(title, unit, scale)
        self.comparison: dict[int, str] = {}
        self._traces: dict[int, _Trace] = {}
        self._theme = DARK
        self._group = Group.HORIZONTAL
        self._total = 0
        from .modal_views import exports

        exports(self, self.controls.menu)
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
        self.setToolTip("")

    _level_store: tuple[QSettings, str] | None = None

    def remember_spl(self, store: QSettings, key: str) -> None:
        """Keep project, library and comparison level preferences independent."""
        magnitude = read_range(store, key)
        if magnitude:
            super().apply_view(replace(self.state, magnitude=magnitude))
        self._level_store = store, key

    def apply_view(self, state: DiagramView) -> None:
        before = self.state.magnitude
        super().apply_view(state)
        if self._level_store and before != self.state.magnitude:
            store, key = self._level_store
            if self.state.magnitude == self.defaults.magnitude:
                store.remove(key)
            else:
                save_range(store, key, self.state.magnitude)

    def _add(self, record: Measurement, rank: int) -> _Trace:
        name = record.metadata.original_filename if record.metadata else None
        label = name or "Unknown file"
        if isinstance(record, AcousticMeasurement):
            angle = (
                "Unknown angle" if record.angle_deg is None else f"{record.angle_deg}°"
            )
            label = f"{angle} · {label}"
        item = pg.PlotDataItem(name=label, antialias=True, dynamicRangeLimit=None)
        self.plot.getPlotItem().addItem(item, ignoreBounds=True)
        return _Trace(record, item, rank)

    @staticmethod
    def _values(record: Measurement) -> Samples:
        return (
            record.spl_db
            if isinstance(record, AcousticMeasurement)
            else record.magnitude_ohm
        )

    def inspection_layers(self) -> Iterator[Layer]:
        for trace in self._traces.values():
            yield trace.item, trace.phase_item

    def identification(self, index: int, name: str) -> str:
        if self.comparison:
            return self.comparison[tuple(self._traces)[index]]
        if self._group == Group.IMPEDANCE:
            return "Impedance"
        trace = tuple(self._traces.values())[index]
        record = trace.record
        if isinstance(record, AcousticMeasurement) and record.angle_deg is None:
            return f"Measurement {trace.rank + 1} · {name}"
        sign = (
            "+"
            if isinstance(record, AcousticMeasurement) and (record.angle_deg or 0) > 0
            else ""
        )
        return f"{self._group.value} · {sign}{name}".replace("-", "−")

    def inspection_keys(
        self, theme: Theme | None = None
    ) -> Iterator[tuple[str, QColor, bool]]:
        theme = theme or self._theme
        for slot, trace in self._traces.items():
            record = trace.record
            if self.comparison:
                yield self.comparison[slot], driver(slot, theme), False
                continue
            label = "Unknown angle"
            if isinstance(record, AcousticMeasurement) and record.angle_deg is not None:
                label = f"{number(record.angle_deg, significant=6)}°"
            yield label, _color(record, trace.rank, theme), _on_axis(record)

    def samples(self) -> Iterator[tuple[Samples, Samples, Samples | None]]:
        for trace in self._traces.values():
            record = trace.record
            yield record.frequency_hz, self._values(record), record.phase_deg

    def _render(
        self, item: pg.PlotDataItem, hz: Samples, values: Samples, phase: bool
    ) -> tuple[bool, bool]:
        # Count actual samples, never intersections with an extrapolated segment.
        low, high = self.state.phase if phase else self.state.magnitude
        start, end = self.state.frequency
        mask = (hz >= start) & (hz <= end) & (values >= low) & (values <= high)
        inside = np.count_nonzero(mask)
        # Keep the existing renderer guard. Never bridge omitted samples.
        points_only = bool(np.any(np.abs(values) > np.finfo(np.float32).max))
        if points_only:
            hz, values = hz[mask], values[mask]
        item.setData(
            hz,
            values,
            symbol="o" if inside == 1 or points_only else None,
            symbolSize=5 if phase else 6,
            symbolPen=None,
        )
        item.setVisible(bool(inside))
        return bool(inside), points_only

    def _remove_phase(self, trace: _Trace) -> None:
        if trace.phase_item is not None:
            self.phase_view.removeItem(trace.phase_item)
            trace.phase_item = None
            trace.phase_points = False

    def display(
        self, group: Group, records: dict[int, Measurement], selected: frozenset[int]
    ) -> None:
        """Retain unchanged curves and discard stale records even when slots repeat."""
        for slot, trace in tuple(self._traces.items()):
            if records.get(slot) is not trace.record or (
                selected and slot not in selected
            ):
                self._remove_phase(trace)
                self.plot.removeItem(trace.item)
                del self._traces[slot]
        for rank, (slot, record) in enumerate(records.items()):
            if selected and slot not in selected:
                continue
            if self.comparison:
                rank = slot
            if slot not in self._traces:
                self._traces[slot] = self._add(record, rank)
            elif self._traces[slot].rank != rank:
                self._traces[slot].rank = rank
        self._group = group
        self._total = len(records)
        self.update_display()

    def refresh_curves(self) -> None:
        group = self._group
        phase_visible = False
        for trace in self._traces.values():
            record = trace.record
            hz = record.frequency_hz
            trace.visible_sample, trace.points_only = self._render(
                trace.item, hz, self._values(record), False
            )
            if self.state.show_phase and record.phase_deg is not None:
                if trace.phase_item is None:
                    trace.phase_item = pg.PlotDataItem(
                        antialias=True, dynamicRangeLimit=None
                    )
                    trace.phase_item.setLogMode(True, False)
                    self.phase_view.addItem(trace.phase_item, ignoreBounds=True)
                visible, trace.phase_points = self._render(
                    trace.phase_item, hz, record.phase_deg, True
                )
                phase_visible |= visible
            else:
                self._remove_phase(trace)
            trace.style(self._theme, self.devicePixelRatioF(), bool(self.comparison))
        count = len(self._traces)
        outside = sum(not t.visible_sample for t in self._traces.values())
        message = (
            "No data"
            if not count
            else "Outside view"
            if outside == count and not phase_visible
            else ""
        )
        self.empty.setText(message)
        self.empty.setVisible(bool(message))
        caption = ""
        if group is not Group.IMPEDANCE:
            caption = str(count)
            if count < self._total:
                caption += f" of {self._total}"
        self.caption.describe(group, caption)
        detail = f"{group.value} · {count} measurements · {outside} outside view"
        if count == 1:
            detail += " · " + next(iter(self._traces.values())).item.name()
        if self.state.show_phase:
            missing = sum(t.record.phase_deg is None for t in self._traces.values())
            detail += f" · {missing} missing phase"
        if any(t.points_only or t.phase_points for t in self._traces.values()):
            detail += (
                " · Extreme values outside view. Showing visible samples as points."
            )
        self.caption.setToolTip(f"<p>{escape(detail)}</p>")
        self.plot.setAccessibleName(f"{self.title.text()} — {detail}")

    def apply_theme(self, theme: Theme) -> None:
        self._theme = theme
        super().apply_theme(theme)
        self.caption.setStyleSheet(f"color: {theme.muted}")
        self.style_curves()

    def style_curves(self) -> None:
        for trace in self._traces.values():
            trace.style(self._theme, self.devicePixelRatioF(), bool(self.comparison))
