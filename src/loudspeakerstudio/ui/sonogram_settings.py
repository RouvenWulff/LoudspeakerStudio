"""Local sonogram settings, shared by neither versions nor other plot positions."""

import json
from collections.abc import Callable
from dataclasses import asdict, replace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QSpinBox,
    QWidget,
)

from .diagram_layout import Presentation
from .diagram_view import Limits
from .dropdown import Dropdown
from .sonogram_raster import INTERVALS, SPANS, Options
from .wheel import wheel_on_focus

RANGES = ((-180, 180), (-90, 90), (-60, 60), (-45, 45), (0, 90), (-90, 0))


def read_options(prefs: Presentation) -> Options:
    raw = prefs.store.value(prefs.prefix + "sonogram")
    if isinstance(raw, str) and len(raw) < 1024:
        try:
            return Options(**json.loads(raw))
        except (ValueError, TypeError, RecursionError):
            pass
    return Options()


def save_options(prefs: Presentation, options: Options) -> None:
    prefs.store.setValue(prefs.prefix + "sonogram", json.dumps(asdict(options)))


class SonogramSettings(QDialog):
    """Apply a complete draft in one operation."""

    def __init__(
        self,
        parent: QWidget,
        options: Options,
        limits: Limits,
        apply: Callable[[Options, Limits], None],
    ) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle("Sonogram Settings")
        form = QFormLayout(self)
        self.reference = Dropdown()
        self.reference.addItems(["Normalized to 0°", "Unnormalized"])
        self.reference.setCurrentIndex(int(not options.normalized))
        self.reference.setToolTip("A missing or silent 0° reference leaves a gap.")
        form.addRow("&Reference", self.reference)
        self.palette_choice = Dropdown()
        self.palette_choice.addItems(["Turbo", "Classic"])
        self.palette_choice.setCurrentIndex(int(options.classic))
        form.addRow("&Palette", self.palette_choice)
        self.span = Dropdown()
        for span in SPANS:
            self.span.addItem(f"{span} dB", span)
        self.span.setCurrentIndex(SPANS.index(options.span))
        form.addRow("&Dynamic range", self.span)
        self.upper = wheel_on_focus(QSpinBox())
        self.upper.setRange(-150, 150)
        self.upper.setSuffix(" dB")
        self.upper.setValue(options.top)
        self.upper.setToolTip(
            "Use +3 or +6 dB to show positive deviations. The cursor is unclipped."
        )
        form.addRow("&Upper limit", self.upper)
        tops = [options.relative_top, options.raw_top]

        def switch(index: int) -> None:
            tops[1 - index] = self.upper.value()
            self.upper.setValue(tops[index])

        self.reference.currentIndexChanged.connect(switch)
        self.range_choice = Dropdown()
        ranges: list[Limits] = list(RANGES)
        if limits not in ranges:
            ranges.append(limits)
        for low, high in ranges:
            self.range_choice.addItem(
                f"±{high:g}°" if low == -high else f"{low:g}° to {high:g}°"
            )
        self.range_choice.setCurrentIndex(ranges.index(limits))
        self.range_choice.setToolTip("Use Axis Settings for custom angular limits.")
        form.addRow("&Angles", self.range_choice)
        self.interpolate = QCheckBox("Interpolate between directions")
        self.interpolate.setChecked(options.interpolate)
        self.interpolate.setToolTip(
            "Interpolate system magnitude across supported gaps up to 15°."
        )
        form.addRow(self.interpolate)
        self.contours = QCheckBox("Show isobars")
        self.contours.setChecked(options.contours)
        form.addRow(self.contours)
        self.interval = Dropdown()
        for interval in INTERVALS:
            self.interval.addItem(f"{interval} dB", interval)
        self.interval.setCurrentIndex(INTERVALS.index(options.interval))
        self.interval.setEnabled(options.contours)
        self.contours.toggled.connect(self.interval.setEnabled)
        form.addRow("Isobar &interval", self.interval)
        actions = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        actions.rejected.connect(self.reject)
        actions.accepted.connect(self.accept)
        form.addRow(actions)

        def commit() -> None:
            index = self.reference.currentIndex()
            tops[index] = self.upper.value()
            apply(
                replace(
                    options,
                    normalized=index == 0,
                    classic=self.palette_choice.currentIndex() == 1,
                    span=self.span.currentData(),
                    relative_top=tops[0],
                    raw_top=tops[1],
                    interpolate=self.interpolate.isChecked(),
                    contours=self.contours.isChecked(),
                    interval=self.interval.currentData(),
                ),
                ranges[self.range_choice.currentIndex()],
            )

        self.accepted.connect(commit)
