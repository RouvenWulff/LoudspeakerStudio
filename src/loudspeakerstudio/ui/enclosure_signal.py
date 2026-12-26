"""Per-design terminal voltage with project undo and local text drafts."""

from dataclasses import replace
from decimal import Decimal, DecimalException
from functools import partial
from uuid import UUID

from PySide6.QtCore import QSignalBlocker, Signal
from PySide6.QtWidgets import QCheckBox, QGridLayout, QLabel, QWidget

from loudspeakerstudio.application.driver_fields import NumericField
from loudspeakerstudio.models.enclosure import Capacitor, Variant

from .appearance import title_font
from .enclosure_form import detail, number, numeric_row
from .enclosure_selection import EnclosureEdits
from .numeric_edit import NumericEdit

_FIELD = NumericField("voltage", "Input voltage", "V", optional=False)


class SignalInput(QWidget):
    preview = Signal()

    def __init__(self, edits: EnclosureEdits) -> None:
        super().__init__()
        self.edits = edits
        self.uid: UUID | None = None
        self.voltage: float | None = None
        layout = QGridLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        title = QLabel("Signal")
        title.setObjectName("driverSection")
        title.setFont(title_font())
        layout.addWidget(title, 0, 0, 1, 3)
        self.shared = QCheckBox("Common RMS voltage")
        self.shared.setToolTip(
            "Use one comparison voltage without changing saved design values."
        )
        self.common: float | None = None
        self.simulation = True
        self.shared.toggled.connect(self.share)
        layout.addWidget(self.shared, 1, 0, 1, 3)
        self.field = NumericEdit()
        self.field.setAccessibleName("Input voltage V RMS")
        numeric_row(layout, 2, "Input voltage (RMS)", self.field, "V")
        self.resistance = NumericEdit()
        self.resistance.setAccessibleName("Series resistance")
        self.resistance.setToolTip(
            "Additional series resistance representing crossover "
            "inductor DCR, speaker cables and amplifier output resistance."
        )
        numeric_row(layout, 3, "Series resistance", self.resistance, "Ω")
        self.ohms = 0.0
        self.resistance.stepped.connect(self._step_rs)
        self.resistance.boundary.connect(edits.gesture_boundary)
        self.resistance.textEdited.connect(self._preview_rs)
        self.resistance.editingFinished.connect(self.finish)
        self.capacitor = Capacitor()
        self.issue = ""
        self.enabled = QCheckBox("Series capacitor")
        self.enabled.setToolTip(
            "One capacitor ahead of the array. Alignment excludes this filter."
        )
        layout.addWidget(self.enabled, 4, 0, 1, 3)
        self.enabled.toggled.connect(self._toggle)
        self.panel = QWidget()
        layout.addWidget(self.panel, 5, 0, 1, 3)
        grid = QGridLayout(self.panel)
        grid.setContentsMargins(0, 0, 0, 0)
        self.capacitance = NumericEdit()
        self.esr = NumericEdit()
        for row, (editor, caption, unit) in enumerate(
            ((self.capacitance, "Capacitance", "µF"), (self.esr, "ESR", "Ω"))
        ):
            numeric_row(grid, row, caption, editor, unit)
            editor.setAccessibleName(caption)
            editor.textEdited.connect(self._preview)
            editor.editingFinished.connect(self.finish)
            editor.stepped.connect(partial(self._step_cap, row))
            editor.boundary.connect(edits.gesture_boundary)
        self.capacitance.setPlaceholderText("Enter µF")
        self.title = title
        self.field.stepped.connect(self.step)
        self.field.boundary.connect(edits.gesture_boundary)
        self.field.textEdited.connect(self.typed)
        self.field.editingFinished.connect(self.finish)

    def share(self, on: bool) -> None:
        self.common = self.voltage if on else None
        self.bind(self.edits.project.enclosures.variant)
        self.preview.emit()

    def reset_shared(self) -> None:
        with QSignalBlocker(self.shared):
            self.shared.setChecked(False)
        self.common = None

    def bind(self, v: Variant | None, *, simulation: bool | None = None) -> None:
        if simulation is not None:
            self.simulation = simulation
        self.shared.setVisible(self.simulation)
        uid = v.id if v else None
        if uid != self.uid:
            self.field.disarm()
            self.resistance.disarm()
            self.capacitance.disarm()
            self.esr.disarm()
            self.uid = uid
        self.issue = ""
        self.capacitance.setToolTip(
            "Use arrows or the wheel for 10 µF, Shift for 100 µF."
        )
        self.esr.setToolTip("Series loss in ohms. Step 0.01 Ω, Shift for 0.1 Ω.")
        self.capacitor = v.capacitor if v else Capacitor()
        with QSignalBlocker(self.enabled):
            self.enabled.setChecked(self.capacitor.enabled)
        self.panel.setVisible(self.capacitor.enabled)
        self.capacitance.setText(
            detail(Decimal(str(self.capacitor.farads)) * 1000000)
            if self.capacitor.farads
            else ""
        )
        self.esr.setText(detail(self.capacitor.esr) if self.capacitor.esr else "0.0")
        self.esr.end_draft()
        self.capacitance.end_draft()
        self.ohms = v.resistance_ohm if v else 0
        self.resistance.setText(detail(self.ohms))
        self.resistance.end_draft()
        self.voltage = (
            self.common
            if self.simulation and self.common is not None
            else v.voltage_rms_v
            if v
            else None
        )
        self.field.setText(number(self.voltage, 2) if self.voltage is not None else "")
        self.field.setToolTip(
            "RMS at the input, before any series elements. "
            "Use arrows or the wheel for 0.01 V, Shift for 0.1 V."
        )
        self.field.end_draft()

    def _preview_rs(self, text: str) -> None:
        try:
            if len(text) > 64 or "_" in text:
                raise ValueError
            value = float(text.strip().replace(",", "."))
            if not 0 <= value <= 1e6 or 0 < value < 1e-15:
                raise ValueError
            self.ohms = value
            self.issue = ""
        except ValueError:
            self.issue = "Enter non-negative series resistance."
        self.preview.emit()

    def _step_rs(self, count: int, coarse: bool) -> None:
        designs = self.edits.project.enclosures
        if not designs.variant or designs.selected != self.uid or self.issue:
            return
        value = float(
            Decimal(str(self.ohms)) + count * Decimal("1" if coarse else ".1")
        )
        if 0 <= value <= 1e6:
            self.edits.edit_enclosure(
                designs.set_resistance(value),
                "Edit Series Resistance",
                (self.uid, "resistance"),
            )
            self.resistance.confirmed()

    def typed(self, text: str) -> None:
        try:
            v = _FIELD.parse(text)
            self.voltage = v if v and v > 0 else None
        except ValueError:
            self.voltage = None
        self.preview.emit()

    def _toggle(self, enabled: bool) -> None:
        designs = self.edits.project.enclosures
        if designs.variant and designs.selected == self.uid:
            self.edits.edit_enclosure(
                designs.set_capacitor(
                    replace(designs.variant.capacitor, enabled=enabled)
                ),
                "Toggle Series Capacitor",
            )

    def _preview(self) -> None:
        try:
            field = self.capacitance.text().strip().replace(",", ".")
            esr = self.esr.text().strip().replace(",", ".")
            if max(len(field), len(esr)) > 64 or "_" in field + esr:
                raise ValueError
            cap = self.capacitor
            if self.capacitance.isModified():
                cap = replace(
                    cap, farads=float(Decimal(field).scaleb(-6)) if field else None
                )
            if self.esr.isModified():
                cap = replace(cap, esr=float(esr or "0"))
            self.capacitor = cap
            self.issue = ""
        except (ValueError, DecimalException, OverflowError):
            self.issue = "Enter positive capacitance and non-negative ESR."
        self.preview.emit()

    def _step_cap(self, row: int, count: int, coarse: bool) -> None:
        designs = self.edits.project.enclosures
        if not designs.variant or designs.selected != self.uid or self.issue:
            return
        c = self.capacitor
        step = Decimal("0.01" if row else "0.00001") * count * (10 if coarse else 1)
        value = float(Decimal(str(c.esr if row else c.farads or 0)) + step)
        if value > 1e6 or value < 0 or (not row and not value):
            return
        changed = replace(c, esr=value) if row else replace(c, farads=value)
        self.edits.edit_enclosure(
            designs.set_capacitor(changed),
            "Edit Series Capacitor",
            (self.uid, "capacitor", row),
        )
        (self.esr if row else self.capacitance).confirmed()

    def finish(self) -> None:
        if self.resistance.isModified():
            designs = self.edits.project.enclosures
            if not self.issue and designs.selected == self.uid:
                self.edits.edit_enclosure(
                    designs.set_resistance(self.ohms), "Edit Series Resistance"
                )
            self.bind(self.edits.project.enclosures.variant)
            self.resistance.confirmed()
            self.preview.emit()
            return
        if self.capacitance.isModified() or self.esr.isModified():
            designs = self.edits.project.enclosures
            if not self.issue and designs.selected == self.uid:
                self.edits.edit_enclosure(
                    designs.set_capacitor(self.capacitor), "Edit Series Capacitor"
                )
            previous = self.issue
            self.bind(self.edits.project.enclosures.variant)
            if previous:
                for control in (self.capacitance, self.esr):
                    control.setToolTip(previous + " Previous value restored.")
            else:
                for control in (self.capacitance, self.esr):
                    control.confirmed()
            self.preview.emit()
            return
        if not self.field.isModified():
            return
        designs = self.edits.project.enclosures
        if designs.selected == self.uid and self.voltage is not None:
            if self.simulation and self.shared.isChecked():
                self.common = self.voltage
            else:
                self.edits.edit_enclosure(
                    designs.set_voltage(self.voltage), "Edit Input Voltage"
                )
        self.bind(self.edits.project.enclosures.variant)
        self.field.confirmed()
        self.preview.emit()

    def step(self, count: int, coarse: bool) -> None:
        designs = self.edits.project.enclosures
        if self.voltage is None or designs.selected != self.uid:
            return
        new = float(
            Decimal(str(self.voltage)) + count * Decimal("0.1" if coarse else "0.01")
        )
        if new > 0 and self.simulation and self.shared.isChecked():
            self.common = new
            self.bind(designs.variant)
            self.field.confirmed()
            self.preview.emit()
        elif new > 0:
            self.edits.edit_enclosure(
                designs.set_voltage(new), "Edit Input Voltage", (self.uid, "voltage")
            )
            self.field.confirmed()
