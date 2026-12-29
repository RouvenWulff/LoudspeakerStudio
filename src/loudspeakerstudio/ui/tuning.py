"""Contextual tuning controls with native, undoable numeric drafts."""

from dataclasses import asdict, dataclass, replace
from decimal import Decimal, DecimalException
from functools import partial
from uuid import UUID

from PySide6.QtCore import QSignalBlocker, Qt, Signal
from PySide6.QtGui import QKeyEvent, QResizeEvent, QWheelEvent
from PySide6.QtWidgets import (
    QGridLayout,
    QLabel,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.application.box_alignment import bore_hint, port_advice
from loudspeakerstudio.application.enclosure_response import MassRequest, Response
from loudspeakerstudio.application.rooms import geometry_check
from loudspeakerstudio.models.enclosure import Chamber, Principle, VolumeMode
from loudspeakerstudio.models.ports import Ends, Port, PortResult, Shape, TuningMode
from loudspeakerstudio.models.tuning import radiator_result, switch_tuning
from loudspeakerstudio.models.volume import resolve_port
from loudspeakerstudio.simulation.port_design import BORES_MM

from .appearance import secondary_font, title_font
from .driver_assignment import Choice
from .enclosure_form import (
    SECTION_SPACING,
    choice_row,
    hint_label,
    litres,
    number,
    numeric_row,
    section_toggle,
)
from .enclosure_form import detail as precision
from .enclosure_selection import EnclosureEdits
from .numeric_edit import NumericEdit
from .recommendation import Recommendation

type Key = str
_LOSSES = {"ql": "Leakage Ql", "qa": "Absorption Qa", "qp": "Port Qp"}
_PR_LOSSES = {"radiator_ql": "Leakage Ql", "radiator_qa": "Absorption Qa"}
_ASSUMPTIONS = (*_LOSSES, *_PR_LOSSES, "velocity_limit")


def _number(value: float | Decimal | None, scale: int = 1) -> str:
    if value is None:
        return "—"
    return f"{float(value) * scale:.6g}"


def _port_value(value: Decimal | None, scale: int) -> str:
    return number(value * scale, 2) if value is not None else "—"


def _length(m: Decimal | None) -> str:
    return number(m * 1000, 0) if m is not None else "—"


def _mass(kg: float | None) -> str:
    return "—" if kg is None else number(kg * 1000, 1)


def _scale(key: Key) -> int:
    return (
        1
        if key in ("count", "target_hz", "radiator_target_hz", *_ASSUMPTIONS)
        else 1000
    )


def _value(c: Chamber, key: Key) -> float | None:
    if key == "added_kg":
        return c.radiators[0].added_kg
    if key == "radiator_target_hz":
        return c.radiator_target_hz
    value: float | None = getattr(c if key in _PR_LOSSES else c.port, key)
    return value


def _changed(c: Chamber, key: Key, raw: Decimal | None) -> Chamber:
    if raw is not None and (
        not raw.is_finite() or raw < 0 or raw > 1e9 or (raw and raw < Decimal("1e-15"))
    ):
        raise ValueError("Enter a finite, non-negative value within range.")
    if key == "count":
        if not raw or raw != int(raw):
            raise ValueError("Enter a positive whole port count.")
        return c.resize_ports(int(raw))
    value = None if raw is None else float(raw / _scale(key))
    if key == "added_kg":
        return c.with_added_mass(value)
    if key == "radiator_target_hz":
        return replace(c, radiator_target_hz=value, radiator_mode=TuningMode.TARGET)
    if key == "radiator_ql":
        return replace(c, radiator_ql=value)
    if key == "radiator_qa":
        return replace(c, radiator_qa=value)
    if key == "length_m":
        return replace(
            c.manual(), port=replace(c.port, mode=TuningMode.FIXED, length_m=value)
        )
    if key == "target_hz":
        return replace(
            c.manual(),
            port=replace(
                c.port, mode=TuningMode.TARGET, target_hz=value, whole_mm=True
            ),
        )
    data = asdict(c.port)
    if key in ("diameter_m", "width_m", "height_m"):
        data["auto_size"] = False
    data[key] = value
    return replace(c, port=Port(**data))


class TuningEdit(NumericEdit):
    """Focus changes never replace the displayed value or edit the model."""

    def bind(self, tooltip: str, display: str) -> None:
        self.setToolTip(tooltip)
        if self.text() != display:
            start, end, pos = (
                self.selectionStart(),
                self.selectionEnd(),
                self.cursorPosition(),
            )
            self.setText(display)
            if self.hasFocus():
                if start >= 0:
                    anchor = min(end if pos == start else start, len(display))
                    self.setSelection(anchor, min(pos, len(display)) - anchor)
                else:
                    self.setCursorPosition(min(pos, len(display)))


class BoreChoice(Choice):
    """Offer stock bores with exactly the same numeric editor as a custom size."""

    def __init__(self, editor: TuningEdit) -> None:
        super().__init__("Inner diameter")
        self.fit_choices = True
        self.addItems([str(n) for n in BORES_MM])
        self.setEditable(True)
        self.setInsertPolicy(self.InsertPolicy.NoInsert)
        self.setLineEdit(editor)
        # Qt accepts a null completer to disable prefix completion.
        self.setCompleter(None)  # type: ignore[arg-type]
        self.editor = editor
        editor.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.marker = Recommendation(self)

    def wheelEvent(self, event: QWheelEvent) -> None:
        self.editor.wheelEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if (
            event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down)
            and not self.view().isVisible()
        ):
            self.editor.keyPressEvent(event)
        else:
            super().keyPressEvent(event)


class PortReadout(QWidget):
    """Keep derived port dimensions together in the tuning controls."""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("cabinetBar")
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(6, 5, 6, 6)
        self.grid.setSpacing(4)
        self.cells = []
        self.columns = 0
        for label in (
            "Open area",
            "End correction",
            "Actual Fb",
            "Effective length",
            "Inside enclosure",
            "Displacement",
        ):
            title = QLabel(label)
            title.setObjectName("driverHint")
            title.setFont(secondary_font())
            value = QLabel()
            value.setFont(title_font())
            self.cells.append((title, value))
        self._arrange(2)

    def _arrange(self, columns: int) -> None:
        if columns == self.columns:
            return
        self.columns = columns
        for i, pair in enumerate(self.cells):
            for j, label in enumerate(pair):
                self.grid.addWidget(
                    label,
                    2 * (i // columns) + j,
                    i % columns,
                    Qt.AlignmentFlag.AlignCenter,
                )
            self.grid.setColumnStretch(i, int(i < columns))

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._arrange(6 if self.width() >= 800 else 3 if self.width() >= 320 else 2)

    def bind(self, values: tuple[str, ...]) -> None:
        for (_, label), text in zip(self.cells, values, strict=True):
            label.setText(text)


@dataclass(frozen=True)
class _TuningForm:
    """Retain one matching group of widgets per tuning principle."""

    structure: object
    panel: QWidget
    hardware: QWidget
    advanced: QToolButton
    losses: QWidget
    inputs: dict[Key, TuningEdit]
    mass_line: QLabel | None


class TuningInputs(QWidget):
    grid: QGridLayout
    preview = Signal(object)
    history_changed = Signal()

    def __init__(self, session: EnclosureEdits) -> None:
        super().__init__()
        self.session = session
        self.pending: Key | None = None
        self.bound: UUID | None = None
        self.structure: object = None
        self._forms: dict[Principle, _TuningForm] = {}
        self.inputs: dict[Key, TuningEdit] = {}
        self.outer = QVBoxLayout(self)
        self.outer.setContentsMargins(0, 0, 0, 0)
        self.outer.setSpacing(4)
        self.title = QLabel()
        self.title.setFont(title_font())
        self.outer.addWidget(self.title)
        self.alignment = Choice("Bass reflex alignment")
        self.alignment.addItems(["Maximally Flat", "Manual"])
        self.alignment.fit_choices = True
        self.alignment_row = QWidget()
        self.alignment_row.setLayout(choice_row("Alignment", self.alignment))
        self.outer.addWidget(self.alignment_row)
        self.alignment.setToolTip(
            "Maximally Flat approximates a fourth-order Butterworth shape "
            "with the selected losses and coil. The series capacitor is excluded. "
            "Manual keeps the current values."
        )
        self.alignment.currentIndexChanged.connect(self._align)
        self.proposed: object = None
        self.request: MassRequest | None = None
        self.last_request: MassRequest | None = None
        self.suggested: float | None = None
        self.mode = Choice("Tuning mode")
        self.mode.fit_choices = True
        self.mode_row = QWidget()
        self.mode_row.setLayout(choice_row("Tuning mode", self.mode))
        self.outer.addWidget(self.mode_row)
        self.mode.currentIndexChanged.connect(self._select_mode)
        self.panel = QWidget()
        self.outer.addWidget(self.panel)
        self.readout = PortReadout()
        self.result = QLabel()
        self.result.setWordWrap(True)
        self.result.setFont(secondary_font())
        self.result.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.setFont(secondary_font())
        self.outer.addWidget(self.message)
        self.duct: UUID | None = None
        self.apply_ports = QPushButton("Apply to all ports in this chamber")
        self.apply_ports.clicked.connect(self._apply_ports)
        self.apply_ports.hide()
        self.outer.addWidget(self.apply_ports)
        self.expanded = False
        self.mass_line: QLabel | None = None

    def _feedback(
        self, text: str, *, warning: bool = False, missing: bool = False
    ) -> None:
        self.message.setText(text)
        self.message.setVisible(bool(text))
        style = (
            "driverHint"
            if missing
            else "engineeringWarning"
            if warning
            else "cabinetError"
        )
        if text and self.message.objectName() != style:
            self.message.setObjectName(style)
            self.message.style().polish(self.message)

    def _field(self, key: Key, label: str, unit: str) -> None:
        row = self.grid.rowCount()
        editor = TuningEdit()
        self.inputs[key] = editor
        editor.setAccessibleName(label)
        if key == "diameter_m":
            self.bore = BoreChoice(editor)
            self.bore.activated.connect(self._bore)
            numeric_row(self.grid, row, label, self.bore, unit)
        else:
            numeric_row(self.grid, row, label, editor, unit)
        editor.textEdited.connect(partial(self._typed, key))
        editor.editingFinished.connect(partial(self._commit, key))
        editor.stepped.connect(partial(self._step, key))
        editor.boundary.connect(self.session.gesture_boundary)
        editor.history_changed.connect(self.history_changed)

    def _advanced(self, passive: bool = False) -> None:
        button = section_toggle("Advanced Loss Parameters")
        layout = self.panel.layout()
        assert layout
        layout.addWidget(button)
        panel = self.loss_panel = QWidget()
        layout.addWidget(panel)
        self.grid = QGridLayout(panel)
        self.grid.setVerticalSpacing(SECTION_SPACING)
        self.grid.setContentsMargins(0, 0, 0, 0)
        note = hint_label(
            "At ideal Fb. Leave blank to disable a loss."
            if passive
            else "Assumed at Fb. Clear all Q fields for ideal box and ports."
        )
        self.grid.addWidget(note, 0, 0, 1, 3)
        for key, label in (_PR_LOSSES if passive else _LOSSES).items():
            self._field(key, label, "")
            self.inputs[key].setPlaceholderText("Ideal")
        if not passive:
            self._field("velocity_limit", "Port velocity limit (peak)", "m/s")

        def toggle(opened: bool) -> None:
            self.expanded = opened
            panel.setVisible(opened)

        button.setChecked(self.expanded)
        toggle(self.expanded)
        button.toggled.connect(toggle)
        self.advanced = button

    def _choice(self, name: str, items: list[str]) -> Choice:
        box = Choice(name)
        box.addItems(items)
        box.fit_choices = True
        row = self.grid.rowCount()
        self.grid.addLayout(choice_row(name, box), row, 0, 1, 3)
        return box

    def _form(self, c: Chamber) -> None:
        self.panel.hide()
        for field in self.inputs.values():
            field.disarm()
            field.end_draft()
        # The parameter column includes hidden advanced captions. Parked forms
        # must not contribute the labels of the previous principle.
        for caption in self.panel.findChildren(QLabel, "enclosureParameter"):
            caption.setObjectName("inactiveParameter")
        if not self._forms:
            self.panel.deleteLater()
        reflex = c.principle == Principle.REFLEX
        self.title.setText("Bass Reflex" if reflex else "Passive Radiator Tuning")
        form = self._forms.get(c.principle)
        if form and form.structure == self.structure:
            self.panel = form.panel
            self.hardware = form.hardware
            self.advanced = form.advanced
            self.loss_panel = form.losses
            self.inputs = form.inputs
            self.mass_line = form.mass_line
            for caption in self.panel.findChildren(QLabel, "inactiveParameter"):
                caption.setObjectName("enclosureParameter")
            self.advanced.setChecked(self.expanded)
            self.panel.show()
            return
        if form:
            form.panel.deleteLater()
        self.inputs = {}
        self.mass_line = None
        self.panel = QWidget()
        self.outer.insertWidget(self.outer.indexOf(self.mode_row) + 1, self.panel)
        layout = QVBoxLayout(self.panel)
        layout.setContentsMargins(0, 0, 0, 0)
        self.hardware = QWidget()
        layout.addWidget(self.hardware)
        self.grid = QGridLayout(self.hardware)
        self.grid.setContentsMargins(0, 0, 0, 0)
        if c.principle == Principle.REFLEX:
            self.shape = self._choice("Port shape", ["Circular", "Rectangular"])
            self.shape.currentIndexChanged.connect(self._shape)
            self._field("count", "Ports", "")
            if c.port.shape == Shape.ROUND:
                self._field("diameter_m", "Inner diameter", "mm")
            else:
                self._field("width_m", "Inner width", "mm")
                self._field("height_m", "Inner height", "mm")
            self._field("wall_m", "Wall thickness", "mm")
            self.ends = self._choice(
                "Port ends",
                [
                    "Both unflanged",
                    "One flanged",
                    "Both flanged",
                    "Custom",
                ],
            )
            for index, description in enumerate(
                (
                    "Both openings are free, away from large surfaces (unflanged).",
                    "Typically one opening is flush with a baffle "
                    "(flanged) and the internal opening is free (unflanged).",
                    "Both openings are flush with large surrounding "
                    "surfaces (flanged).",
                    "Enter the total length correction for both ends of one port.",
                )
            ):
                self.ends.setItemData(
                    index,
                    description
                    + " A flange describes the mounting surface, not a flared profile.",
                    Qt.ItemDataRole.ToolTipRole,
                )
            self.ends.currentIndexChanged.connect(self._ends)
            if c.port.ends == Ends.MANUAL:
                self._field("correction_m", "Total correction", "mm")
            self._field("target_hz", "Target Fb", "Hz")
            self._field("length_m", "Physical length", "mm")
            self._advanced()
        else:
            self._field("radiator_target_hz", "Target Fb", "Hz")
            if c.radiators and not c.legacy_radiators:
                self._field("added_kg", "Added mass each", "g")
                line = self.mass_line = QLabel()
                line.setFont(secondary_font())
                line.setWordWrap(True)
                self.grid.addWidget(line, self.grid.rowCount(), 0, 1, 3)
            self._advanced(True)
        self._forms[c.principle] = _TuningForm(
            self.structure,
            self.panel,
            self.hardware,
            self.advanced,
            self.loss_panel,
            self.inputs,
            self.mass_line,
        )
        self.panel.show()

    def inspector(self, designer: bool, acoustic: bool, hardware: bool) -> None:
        if not self.bound or not self.structure:
            return
        c = self.session.project.enclosures.chamber
        if not c or c.principle == Principle.CLOSED:
            return
        reflex = c.principle == Principle.REFLEX
        self.alignment_row.setVisible(acoustic and reflex)
        self.mode_row.setVisible(hardware and not reflex)
        self.hardware.setVisible(hardware)
        self.advanced.setVisible(acoustic)
        self.loss_panel.setVisible(acoustic and self.expanded)
        self.title.setVisible(not designer or hardware)

    def _current(self) -> Chamber:
        c = self.session.project.enclosures.chamber
        if not c or self.bound != c.id:
            raise ValueError("Select the original enclosure.")
        return self._selected(c)

    def _selected(self, c: Chamber) -> Chamber:
        if c.individual and self.duct in c.openings:
            return replace(
                c, individual=(), port=c.individual[c.openings.index(self.duct)]
            )
        return c

    def _apply_ports(self) -> None:
        designs = self.session.project.enclosures
        c = designs.chamber
        if c and self.duct and self.duct in c.openings:
            updated = c.edit_duct(self.duct, self._selected(c).port, all_ports=True)
            self.session.edit_enclosure(designs._edit(updated), "Apply Port Dimensions")

    def _save(self, c: Chamber, key: Key | None = None) -> None:
        designs = self.session.project.enclosures
        current = designs.chamber
        if current and current.automatic and not c.automatic:
            designs = designs.set_reflex(False)
        if (
            current
            and current.id == c.id
            and c.port.count == current.port.count
            and self.duct
            and self.duct in current.openings
            and current.ducts
        ):
            base = designs.chamber
            assert base
            designs = designs._edit(base.edit_duct(self.duct, c.port))
        else:
            designs = designs.set_tuning(c)
        self.session.edit_enclosure(
            designs,
            "Edit Tuning",
            (self.duct or c.id, key) if key is not None else None,
        )

    def _align(self, index: int) -> None:
        self.finish()
        designs = self.session.project.enclosures
        self.session.edit_enclosure(
            designs.set_reflex(index == 0), "Change Reflex Alignment"
        )

    def offer(self, c: Chamber, result: Response) -> None:
        """Suggest once per assignment. Recalculate later only by explicit request."""
        pr = radiator_result(c, self.session.project)
        if not pr.can_target:
            self.request = None
            self.mode.setToolTip("Only identical, equally loaded units share a target.")
            if self.mode.count() > 2:
                with QSignalBlocker(self.mode):
                    self.mode.removeItem(2)
            return
        if self.pending is not None:
            return
        self.request = MassRequest.prepare(result, pr.rows[0])
        if self.request is None:
            if self.mode.count() > 2:
                with QSignalBlocker(self.mode):
                    self.mode.removeItem(2)
            self.mode.setToolTip(
                "A balanced proposal needs complete data including losses."
            )
            return
        key = (c.id, c.radiators[0].driver_id, c.drivers[0].driver_id)
        if self.mode.count() < 3:
            self.suggested = None
            self.mode.addItem("Find balanced mass")
        if key != self.proposed:
            self.proposed = key
            if (
                self.suggested is not None
                and self.last_request is not None
                and self.request.same_balance_inputs(self.last_request)
            ):
                self.last_request = self.request
                self._show_proposal(self.suggested)
            else:
                self._suggest()
        elif self.last_request != self.request or self.suggested is None:
            self.suggested = None
            self.mode.setItemText(2, "Find balanced mass")
            hint = "Calculate a new proposal at this volume and drive."
            self.mode.setToolTip(hint)
            self.mode.setItemData(2, hint, Qt.ItemDataRole.ToolTipRole)

    def _suggest(self) -> float | None:
        if not self.request:
            return None
        self.last_request = self.request
        mass = self.request.suggest()
        self.suggested = mass
        self._show_proposal(mass)
        return mass

    def _show_proposal(self, mass: float | None) -> None:
        label = (
            f"Balanced · +{_mass(mass)} g each"
            if mass is not None
            else "No feasible proposal"
        )
        self.mode.setItemText(2, label)
        tip = label + ". For this volume and input. Check trim and peak travel."
        self.mode.setToolTip(tip)
        self.mode.setItemData(2, tip, Qt.ItemDataRole.ToolTipRole)

    def _select_mode(self, index: int) -> None:
        self.finish()
        c = self._current()
        try:
            if index == 2:
                with QSignalBlocker(self.mode):
                    self.mode.setCurrentIndex(int(c.radiator_mode == TuningMode.TARGET))
                known = self.suggested is not None and self.request == self.last_request
                mass = self.suggested if known else self._suggest()
                if mass is None or not known:
                    self._feedback(self.mode.toolTip(), warning=True)
                    return
                if not radiator_result(c, self.session.project).can_target:
                    return
                self._save(c.with_added_mass(mass))
                return
            self._save(switch_tuning(c, self.session.project, tuple(TuningMode)[index]))
        except ValueError as exc:
            self.refresh(c)
            self._feedback(str(exc))

    def _bore(self, index: int) -> None:
        if index >= 0:
            self.pending = None
            c = self._current()
            value = BORES_MM[index]
            if c.port.diameter_m != value / 1000:
                self._save(_changed(c, "diameter_m", Decimal(value)))

    def _shape(self, index: int) -> None:
        self.finish()
        c = self._current()
        self._save(
            replace(c, port=replace(c.port, shape=tuple(Shape)[index], auto_size=False))
        )

    def _ends(self, index: int) -> None:
        self.finish()
        c = self._current()
        self._save(replace(c, port=replace(c.port, ends=tuple(Ends)[index])))

    def _independent(self, c: Chamber, key: Key) -> Decimal | None:
        """Seed direction changes from the resolved dimension."""
        if key == "length_m" and c.port.mode == TuningMode.TARGET:
            m = resolve_port(c, self.session.project).physical_m
            return m * 1000 if m else None
        if key == "target_hz" and c.port.mode == TuningMode.FIXED:
            hz = resolve_port(c, self.session.project).fb_hz
            return Decimal(str(hz)) if hz else None
        if key == "radiator_target_hz" and c.radiator_mode == TuningMode.FIXED:
            hz = radiator_result(c, self.session.project).fb_hz
            return Decimal(str(hz)) if hz else None
        if key == "added_kg" and c.radiator_mode == TuningMode.TARGET:
            c = switch_tuning(c, self.session.project, TuningMode.FIXED)
        v = _value(c, key)
        return Decimal(str(v)) * _scale(key) if v is not None else None

    def _parse(self, key: Key) -> Chamber:
        text = self.inputs[key].text().strip().replace(",", ".")
        if "_" in text or len(text) > 64:
            raise ValueError("Enter a number.")
        try:
            c = self._current()
            raw = Decimal(text) if text else None
            if raw is not None and raw.is_finite():
                if key in ("length_m", "target_hz"):
                    previous = self._independent(c, key)
                    if previous is not None and raw == Decimal(
                        number(previous, 2)
                        if key == "target_hz"
                        else precision(previous)
                        if c.port.mode == TuningMode.FIXED
                        else number(previous, 0)
                    ):
                        return c
                elif key == "added_kg" or key == "radiator_target_hz":
                    prior = self._independent(c, key)
                    if prior is not None and raw == Decimal(
                        number(prior, 1 if key == "added_kg" else 2)
                    ):
                        return c
                elif _value(c, key) is not None and raw == Decimal(
                    str(_value(c, key))
                ) * _scale(key):
                    return c
            if (
                key in ("diameter_m", "width_m", "height_m", "length_m", "wall_m")
                and raw is not None
                and raw.is_finite()
                and raw != raw.to_integral_value()
            ):
                raise ValueError("Enter whole millimetres.")
            return _changed(c, key, raw)
        except DecimalException as exc:
            raise ValueError("Enter a number.") from exc

    def _typed(self, key: Key, text: str) -> None:
        self.pending = key
        try:
            c = self._parse(key)
        except ValueError as exc:
            self.preview.emit(None)
            self._feedback(str(exc))
        else:
            current = self.session.project.enclosures.chamber
            if (
                current
                and self.duct
                and self.duct in current.openings
                and current.ducts
            ):
                c = current.edit_duct(self.duct, c.port)
            self.preview.emit(c)

    def finish(self) -> None:
        if self.pending is not None:
            self._commit(self.pending)

    def _commit(self, key: Key) -> None:
        if self.pending != key:
            return
        self.pending = None
        editor = self.inputs[key]
        try:
            parsed = self._parse(key)
            changed = parsed != self._current()
            self._save(parsed)
        except ValueError as exc:
            self.refresh(self._current())
            self.preview.emit(self._current())
            self._feedback(f"{exc} Previous value restored.")
        else:
            # Successful project changes have already refreshed both fields.
            if not changed:
                self.refresh(self._current())
                self.preview.emit(self._current())
        editor.end_draft()
        editor.confirmed()

    def _step(self, key: Key, count: int, coarse: bool) -> None:
        if self.pending is not None or (
            key == "count" and self.inputs[key].isReadOnly()
        ):
            return
        c = self._current()
        step = (
            Decimal(1)
            if key
            in ("count", "diameter_m", "width_m", "height_m", "length_m", "wall_m")
            else Decimal(".1")
        )
        value = self._independent(c, key) or Decimal(0)
        if key in ("diameter_m", "width_m", "height_m", "length_m", "wall_m"):
            value = value.to_integral_value()
        if key == "target_hz" and (c.automatic or c.port.mode == TuningMode.FIXED):
            value = Decimal(number(value, 2))
        try:
            updated = _changed(c, key, value + count * step * (10 if coarse else 1))
        except ValueError as exc:
            self._feedback(str(exc))
            return
        self._save(updated, key)
        self.inputs[key].confirmed()

    def refresh(self, c: Chamber | None) -> None:
        self.pending = None
        if not c or self.bound != c.id:
            for field in self.inputs.values():
                field.disarm()
        self.bound = c.id if c else None
        self.apply_ports.setVisible(
            bool(c and c.individual and self.duct in c.openings)
        )
        if c:
            c = self._selected(c)
        if not c or c.principle == Principle.CLOSED:
            self.hide()
            return
        reflex = c.principle == Principle.REFLEX
        self.alignment_row.setVisible(reflex)
        with QSignalBlocker(self.alignment):
            self.alignment.setCurrentIndex(int(not c.automatic))
        enabled = reflex or radiator_result(c, self.session.project).can_target
        target = (
            enabled
            and (c.port.mode if reflex else c.radiator_mode) == TuningMode.TARGET
        )
        structure = (
            c.principle,
            c.port.shape,
            c.port.ends == Ends.MANUAL,
            bool(c.radiators and not c.legacy_radiators) if not reflex else False,
        )
        if self.structure != structure:
            self.structure = structure
            self._form(c)
        self.mode_row.setVisible(not reflex)
        if not reflex:
            with QSignalBlocker(self.mode):
                if not self.mode.count():
                    self.mode.addItems(["Fixed added mass", "Target tuning frequency"])
                self.mode.setCurrentIndex(int(target))
                self.mode.setEnabled(enabled)
                self.inputs["radiator_target_hz"].setEnabled(enabled)
        if reflex:
            with QSignalBlocker(self.shape), QSignalBlocker(self.ends):
                self.shape.setCurrentIndex(tuple(Shape).index(c.port.shape))
                self.ends.setCurrentIndex(tuple(Ends).index(c.port.ends))
                self.ends.setToolTip(self.ends.currentData(Qt.ItemDataRole.ToolTipRole))
        v = self.session.project.enclosures.variant
        if reflex:
            self.inputs["count"].setReadOnly(
                bool(
                    v
                    and v.constructed
                    or c.volume_mode == VolumeMode.DIMENSIONS
                    and c.cabinet.geometry().clear
                )
            )
        self.panel.setEnabled(not c.individual or self.duct in c.openings)
        self.alignment.setEnabled(not c.individual)
        for key, editor in self.inputs.items():
            if reflex and (
                (key == "target_hz" and not target) or (key == "length_m" and target)
            ):
                continue
            value = _value(c, key)
            if key == "diameter_m":
                suggested = port_advice(c, self.session.project)
                with QSignalBlocker(self.bore):
                    self.bore.setCurrentIndex(
                        self.bore.findText(precision(Decimal(str(value)) * 1000))
                        if value
                        else -1
                    )
                    tip = (
                        "Maximally Flat · " + suggested.summary
                        if suggested
                        else bore_hint(c, self.session.project)
                    )
                    self.bore.setToolTip(tip)
                    for i, mm in enumerate(BORES_MM):
                        star = bool(
                            suggested and suggested.port.diameter_m == mm / 1000
                        )
                        self.bore.setItemData(
                            i,
                            "Recommended" if star else "",
                            Qt.ItemDataRole.AccessibleDescriptionRole,
                        )
                        self.bore.setItemData(
                            i, tip if star else f"{mm} mm", Qt.ItemDataRole.ToolTipRole
                        )
            places = (
                2
                if key in ("target_hz", "radiator_target_hz", *_ASSUMPTIONS)
                else 1
                if key == "added_kg" or key in ("wall_m", "correction_m")
                else 0
            )
            if value is None:
                editor.bind("", "")
            else:
                scaled = Decimal(str(value)) * _scale(key)
                editor.bind(
                    precision(scaled),
                    precision(scaled)
                    if key
                    in ("correction_m", "diameter_m", "width_m", "height_m", "length_m")
                    else number(scaled, places),
                )

            if key in _PR_LOSSES:
                editor.setToolTip("At blocked-driver Fb. Leave blank to disable.")
            elif key in _LOSSES:
                editor.setToolTip(
                    "Assumed Q at geometric Fb. Empty disables this loss. "
                    "Default Ql 7 estimates combined losses. Avoid double counting."
                )
            elif key == "velocity_limit":
                editor.setToolTip(
                    "m/s peak per port. A guide only. Noise depends on shape and drive."
                )

    def show_results(
        self, c: Chamber | None, geometry: PortResult | None = None
    ) -> str:
        """Return the short central caption while updating the detailed results."""
        self.result.clear()
        self._feedback("")
        if self.mass_line is not None:
            self.mass_line.clear()
            self.mass_line.setToolTip("")
        if not c or c.principle == Principle.CLOSED:
            return ""
        if c.principle == Principle.REFLEX:
            port = geometry or resolve_port(c, self.session.project)
            clearance = geometry_check(self.session.project, c)
            if clearance.collisions:
                port = replace(port, fb_hz=None, error=clearance.collisions[0])
            self.readout.setToolTip(clearance.text)
            length = (
                number(port.physical_m * 1000, 0)
                if port.physical_m is not None
                else "—"
            )
            fb = number(port.fb_hz, 2) if port.fb_hz else "—"
            if c.port.mode == TuningMode.TARGET and self.pending != "length_m":
                self.inputs["length_m"].bind(
                    "Edit to fix physical length.", length if not port.error else ""
                )
            if c.port.mode == TuningMode.FIXED and self.pending != "target_hz":
                self.inputs["target_hz"].bind(
                    "Edit to specify a target frequency.", fb if port.fb_hz else ""
                )
            self.readout.cells[-1][1].setToolTip(
                litres(port.displacement_m3, full=True)
            )
            self.readout.bind(
                (
                    f"{_port_value(port.area_m2, 10000)} cm²",
                    f"{_port_value(port.correction_m, 1000)} mm",
                    f"{fb} Hz",
                    f"{_length(port.effective_m)} mm",
                    f"{_length(port.inside_m)} mm",
                    litres(port.displacement_m3, places=2),
                )
            )
            if clearance.collisions:
                self._feedback(clearance.collisions[0])
            elif port.error:
                self._feedback(
                    port.error
                    + (
                        " Change the port area or tune manually."
                        if port.impossible
                        else ""
                    ),
                    missing=not port.impossible,
                )
            elif port.warnings:
                self._feedback("Note · " + " ".join(port.warnings), warning=True)
            elif clearance.uncertain and c.volume_mode == VolumeMode.DIMENSIONS:
                self._feedback(clearance.uncertain[0], missing=True)
            return f"Fb {fb} Hz  ·  Port {length} mm" if port.fb_hz else ""
        pr = radiator_result(c, self.session.project)
        if c.legacy_radiators:
            self._feedback(
                "Legacy radiators · Select one model or remove assignments.",
                warning=True,
            )
            return ""
        target = pr.can_target and c.radiator_mode == TuningMode.TARGET
        fb_field = self.inputs["radiator_target_hz"]
        if not target and self.pending != "radiator_target_hz":
            fb_field.bind(
                "Blocked driver, ideal chamber. Edit to set equal mass per unit.",
                number(pr.fb_hz, 2) if pr.can_target and pr.fb_hz else "",
            )
        if target:
            fb_field.setToolTip(
                pr.error or "Sets the required added mass per radiator."
            )
        if not pr.can_target:
            fb_field.setToolTip("Requires identical, equally loaded radiators.")
        line = self.mass_line
        if line is not None and pr.rows:
            row = pr.rows[0]
            i = c.radiators[0]
            d = self.session.project.get_driver(i.driver_id).definition
            ts = d.thiele_small
            detail = (
                f"Mms {_number(row.original_kg, 1000)} g  ·  "
                f"Total {_mass(row.total_kg)} g each"
            )
            if target and self.pending != "added_kg":
                self.inputs["added_kg"].bind(
                    "Edit to fix the added mass per unit.",
                    _mass(row.added_kg) if row.added_kg is not None else "",
                )
            detail += (
                f"\nSd {_number(row.area_m2, 10000)} cm²  ·  "
                f"Cms {_number(row.compliance, 1000)} mm/N"
            )
            detail += (
                f"\nXmax {_number(getattr(ts, 'xmax_m', None), 1000)} mm  ·  "
                f"Xmech {_number(d.specifications.xmech_m, 1000)} mm"
            )
            if row.resistance is None and row.loaded_fs:
                detail += "\nLossless reference · Rms unknown"
            line.setText(detail)
            original = replace(row, added_kg=0)
            line.setToolTip(
                "Project Mms includes air load. "
                f"Free-air Fs {_number(original.loaded_fs)} Hz · "
                f"Qms {_number(original.loaded_q)} · "
                f"Rms {_number(row.resistance)} kg/s"
                f"\nLoaded free Fs {_number(row.loaded_fs)} Hz "
                f"· Qms {_number(row.loaded_q)}"
                + ("\nDerived · " + ", ".join(row.derived) if row.derived else "")
                + (
                    "\nCheck redundant data · " + ", ".join(row.checks)
                    if row.checks
                    else ""
                )
            )
        if pr.error:
            self._feedback(
                pr.error,
                missing=pr.error.startswith(("Assign ", "Enter ", "Complete ")),
            )

        if pr.fb_hz is None:
            return ""
        caption = f"Fb {number(pr.fb_hz, 2)} Hz"
        if pr.can_target:
            caption += f"  ·  +{_mass(pr.rows[0].added_kg)} g each"
        return caption
