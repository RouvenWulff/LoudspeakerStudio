"""Workspace-local frequency inspection over independent original grids."""

from dataclasses import dataclass
from math import isfinite, isnan, log10
from sys import float_info
from typing import TYPE_CHECKING

import numpy as np
from PySide6.QtCore import QEvent, QObject, QSettings, QSignalBlocker
from PySide6.QtGui import QColor, QMouseEvent

from .appearance import APP_NAME, Theme
from .diagram_view import Samples
from .inspection_overlay import Overlay, frequency, number

if TYPE_CHECKING:
    from .interactive_diagram import InteractiveDiagram


@dataclass(frozen=True)
class Reading:
    name: str
    color: QColor
    preferred: bool
    magnitude: float
    phase: float | None
    exact: bool


@dataclass(eq=False)
class Series:
    name: str
    color: QColor
    preferred: bool
    hz: Samples
    values: Samples
    phase: Samples | None
    primary_phase: bool = False

    def read(self, f: float, phase_enabled: bool) -> Reading | None:
        """Follow the log-axis magnitude segment. Never bridge a gap or wrap."""
        i = int(np.searchsorted(self.hz, f))
        if i == len(self.hz):
            return None
        exact = bool(self.hz[i] == f)
        value = float(self.values[i])
        if isnan(value) or (self.primary_phase and not isfinite(value)):
            return None
        angle = None
        if phase_enabled and self.phase is not None and isfinite(self.phase[i]):
            angle = float(self.phase[i])
        if not exact:
            if not i or not isfinite(value) or not isfinite(self.values[i - 1]):
                return None
            a, b = float(self.hz[i - 1]), float(self.hz[i])
            width = log10(b) - log10(a)
            if not width:
                return None
            t = (log10(f) - log10(a)) / width
            previous = float(self.values[i - 1])
            if self.primary_phase:
                if abs(value - previous) >= 180:
                    return None
                t = (f - a) / (b - a)
            value = (1 - t) * previous + t * value
            if angle is not None and self.phase is not None:
                start = float(self.phase[i - 1])
                angle = (
                    start + (angle - start) * ((f - a) / (b - a))
                    if abs(angle - start) < 180
                    else None
                )
        if not isfinite(value):
            angle = None
        return Reading(self.name, self.color, self.preferred, value, angle, exact)


class Inspection(QObject):
    """Workspace panels share one frequency, retaining their own axes and data."""

    def __init__(self, diagram: "InteractiveDiagram") -> None:
        super().__init__(diagram)
        self.diagram = diagram
        self.group: tuple[Inspection, ...] = (self,)
        self.readout: tuple[Inspection, ...] = (self,)
        self.anchor: tuple[float, float] | None = None
        self.selection: str | None = None
        self.simulated = False
        self.series: list[Series] = []
        self.overlay = Overlay(diagram)
        menu = diagram.controls.menu
        self.cursor = menu.addAction("Measurement Cursor")
        self.cursor.setCheckable(True)
        self.cursor.toggled.connect(self.enable)
        self.extrema = menu.addAction("Show Min/Max")
        self.extrema.setCheckable(True)
        self.extrema.setVisible(diagram.state.impedance)
        self.extrema.toggled.connect(self.update_extrema)
        viewport = diagram.plot.viewport()
        viewport.setMouseTracking(True)
        viewport.installEventFilter(self)

    def link(self, impedance: "Inspection", *others: "Inspection") -> None:
        """Keep the compact SPL/impedance readout within a wider marker group."""
        group = (self, impedance, *others)
        for panel in group:
            panel.group = group
        self.readout = impedance.readout = (self, impedance)

    def apply_theme(self, theme: Theme) -> None:
        self.overlay.theme = theme
        self.refresh()

    def enable(self, enabled: bool) -> None:
        for panel in self.group:
            with QSignalBlocker(panel.cursor):
                panel.cursor.setChecked(enabled)
            panel.selection = None
        self.clear()

    def clear(self) -> None:
        for panel in self.group:
            panel.anchor = None
            panel.overlay.clear_cursor()

    def refresh(self) -> None:
        d = self.diagram
        old = self.series
        self.series = [
            Series(*key, *row, d.primary_phase)
            for key, row in zip(d.inspection_keys(), d.samples(), strict=True)
        ]
        if not any(
            s.name == self.selection
            and any(s.values is previous.values for previous in old)
            for s in self.series
        ):
            self.selection = None
        self.update_extrema()
        for panel in self.group:
            if panel.anchor is not None:
                f, fraction = panel.anchor
                low, high = panel.diagram.state.magnitude
                panel._show(f, low + fraction * (high - low))
                break

    def update_extrema(self) -> None:
        overlay = self.overlay
        overlay.extrema.clear()
        if self.diagram.state.impedance and self.extrema.isChecked() and self.series:
            s = self.series[0]
            valid = np.flatnonzero(~np.isnan(s.values))
            if valid.size:
                values = s.values[valid]
                for label, i in (
                    ("Min", np.argmin(values)),
                    ("Max", np.argmax(values)),
                ):
                    index = valid[i]
                    overlay.extrema.append(
                        (label, float(s.hz[index]), float(s.values[index]), s.color)
                    )
        if self.diagram.state.impedance:
            text = "\n".join(
                f"{label}: {number(value)} Ω · {frequency(hz)}"
                + ("" if overlay.in_view(hz, value) else " · Outside view")
                for label, hz, value, _ in overlay.extrema
            )
            self.diagram.unit.setToolTip(text)
            self.diagram.unit.setAccessibleDescription(text)
            overlay.setAccessibleDescription(text)
        overlay.invalidate_labels()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() in (QEvent.Type.Resize, QEvent.Type.Show, QEvent.Type.Move):
            self.overlay.setGeometry(self.diagram.plot.geometry())
            self.overlay.raise_()
        elif event.type() in (QEvent.Type.Leave, QEvent.Type.Hide):
            if self.overlay.text:
                self.clear()
        elif (
            event.type() == QEvent.Type.MouseMove
            and isinstance(event, QMouseEvent)
            and self.cursor.isChecked()
        ):
            d = self.diagram
            pos = d.view.mapSceneToView(d.plot.mapToScene(event.position().toPoint()))
            self.inspect(pos.x(), pos.y(), snap=True)
        return False

    def _frequency(self, x: float, snap: bool) -> float:
        # Capture actual points within half a logical pixel on the hovered plot.
        d = self.diagram
        low, high = d.state.log_frequency
        radius = (high - low) * 0.51 / max(1, d.view.width()) if snap else 0
        f = float_info.max if x >= log10(float_info.max) else 10.0**x
        best = float("inf")
        result = max(d.state.frequency[0], min(f, d.state.frequency[1]))
        for s in self.series:
            i = int(np.searchsorted(s.hz, f))
            for sample in s.hz[max(0, i - 1) : i + 1]:
                delta = abs(log10(sample) - x)
                if (
                    delta <= radius
                    and delta < best
                    and d.state.frequency[0] <= sample <= d.state.frequency[1]
                ):
                    best, result = delta, float(sample)
        return result

    def _select(self, f: float, y: float | None) -> Reading | None:
        state = self.diagram.state
        options = [r for s in self.series if (r := s.read(f, state.show_phase))]
        if not options:
            return None
        lo, hi = state.magnitude
        if y is None:
            return min(
                options,
                key=lambda r: (
                    not lo <= r.magnitude <= hi,
                    r.name != self.selection,
                    not r.preferred,
                ),
            )
        chosen = min(
            options,
            key=lambda r: (
                not lo <= r.magnitude <= hi,
                abs(r.magnitude - y),
                not r.preferred,
            ),
        )
        self.selection = chosen.name
        return chosen

    def inspect(self, x: float, y: float, *, snap: bool = False) -> None:
        state = self.diagram.state
        low, high = state.log_frequency
        if not (
            self.cursor.isChecked()
            and low <= x <= high
            and state.magnitude[0] <= y <= state.magnitude[1]
        ):
            self.clear()
            return
        f = self._frequency(x, snap)
        self._show(f, y)

    def _show(self, f: float, y: float) -> None:
        state = self.diagram.state
        if not state.frequency[0] <= f <= state.frequency[1]:
            self.clear()
            return
        readings = {}
        for panel in self.group:
            panel.anchor = None
            d = panel.diagram
            overlay = panel.overlay
            if panel is not self and overlay.text:
                overlay.clear_cursor()
            overlay.hz = None
            overlay.dot = None
            if d.state.frequency[0] <= f <= d.state.frequency[1]:
                overlay.hz = f
                reading = panel._select(f, y if panel is self else None)
                if reading:
                    readings[panel] = reading
                    if overlay.in_view(f, reading.magnitude):
                        overlay.dot = (reading.magnitude, reading.color)
            overlay.update()

        low, high = state.magnitude
        self.anchor = (f, (y - low) / (high - low))
        lines = [("Sim · " if self.simulated else "") + frequency(f)]
        for panel in self.readout:
            if (r := readings.get(panel)) is None:
                continue
            d = panel.diagram
            if not d.state.impedance:
                label = " ".join(r.name.split())
                if self.simulated and len(self.readout) == 1:
                    lines.append(label)
                else:
                    lines[0] += " · " + label
            if d.primary_phase:
                lines.append(number(r.magnitude, significant=4) + "°")
            else:
                phase = (
                    "" if r.phase is None else f"  {number(r.phase, significant=4)}°"
                )
                lines.append(f"{number(r.magnitude)} {d.unit.text()}{phase}")
        self.overlay.pointer = (log10(f), y)
        self.overlay.text = "\n".join(lines)
        self.overlay.setAccessibleName(self.overlay.text)
        self.overlay.update()


def link_extrema(
    first: Inspection, second: Inspection, settings: QSettings | None = None
) -> None:
    """One user preference, independent of projects and their dirty state."""
    store = settings if settings is not None else QSettings(APP_NAME, APP_NAME)
    key = "diagrams/impedanceExtrema"

    def change(enabled: bool) -> None:
        store.setValue(key, enabled)
        store.sync()
        for panel in (first, second):
            panel.extrema.setChecked(enabled)

    for panel in (first, second):
        panel.extrema.setChecked(bool(store.value(key, False, type=bool)))
        panel.extrema.triggered.connect(change)
