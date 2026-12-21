"""Contextual tuning controls with native, undoable numeric drafts."""

from dataclasses import asdict, replace
from decimal import Decimal, DecimalException
from functools import partial
from uuid import UUID

from PySide6.QtCore import QSignalBlocker, Qt, Signal
from PySide6.QtGui import QFocusEvent, QResizeEvent
from PySide6.QtWidgets import (
    QGridLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models.enclosure import Chamber, Principle, Role
from loudspeakerstudio.models.ports import Ends, Port, Shape, TuningMode
from loudspeakerstudio.models.tuning import radiator_result, switch_tuning
from loudspeakerstudio.models.volume import resolve_port

from .appearance import secondary_font, title_font
from .driver_assignment import Choice
from .enclosure_form import choice_row, litres, numeric_row
from .numeric_edit import NumericEdit

type Key = str | UUID


def _number(value: float | Decimal | None, scale: int = 1) -> str:
    if value is None:
        return "—"
    return f"{float(value) * scale:.6g}"


def _scale(key: Key) -> int:
    return 1 if key in ("count", "target_hz", "radiator_target_hz") else 1000


def _value(c: Chamber, key: Key) -> float | None:
    if isinstance(key, UUID):
        return next(i.added_kg for i in c.instances if i.id == key)
    if key == "radiator_target_hz":
        return c.radiator_target_hz
    value: float | None = getattr(c.port, key)
    return value


def _changed(c: Chamber, key: Key, raw: Decimal | None) -> Chamber:
    if raw is not None and (
        not raw.is_finite() or raw < 0 or raw > 1e9 or (raw and raw < Decimal("1e-15"))
    ):
        raise ValueError("Enter a finite, non-negative value within range.")
    if key == "count":
        if not raw or raw != int(raw):
            raise ValueError("Enter a positive whole port count.")
        return replace(c, port=replace(c.port, count=int(raw)))
    value = None if raw is None else float(raw / _scale(key))
    if isinstance(key, UUID):
        return replace(
            c,
            radiator_mode=TuningMode.FIXED,
            instances=tuple(
                replace(i, added_kg=value) if i.id == key else i for i in c.instances
            ),
        )
    if key == "radiator_target_hz":
        return replace(c, radiator_target_hz=value)
    data = asdict(c.port)
    data[key] = value
    return replace(c, port=Port(**data))


class TuningEdit(NumericEdit):
    """Show the leading digits at rest. Edit the entire stored value on focus."""

    full = ""
    resting: str | None = None

    def bind(self, full: str, resting: str | None = None) -> None:
        self.full = full
        self.resting = resting
        self.setToolTip(full)
        display = full if self.hasFocus() or len(full) <= 9 else f"{Decimal(full):.7g}"
        if resting is not None and not self.hasFocus():
            display = resting
        if self.text() != display:
            self.setText(display)

    def focusInEvent(self, event: QFocusEvent) -> None:
        if not self.isModified():
            self.setText(self.full)
        super().focusInEvent(event)

    def focusOutEvent(self, event: QFocusEvent) -> None:
        super().focusOutEvent(event)
        if not self.isModified():
            if self.resting is None:
                self.bind(self.full)
            elif self.text() != self.resting:
                self.setText(self.resting)


class PortReadout(QWidget):
    """Keep derived dimensions together below the plots at both widths."""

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
            "Port length",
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
        self._arrange(3)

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
        self._arrange(6 if self.width() >= 800 else 3)

    def bind(self, values: tuple[str, ...]) -> None:
        for (_, label), text in zip(self.cells, values, strict=True):
            label.setText(text)


class TuningInputs(QWidget):
    preview = Signal(object)
    history_changed = Signal()

    def __init__(self, session: ProjectSession) -> None:
        super().__init__()
        self.session = session
        self.pending: Key | None = None
        self.bound: UUID | None = None
        self.structure: object = None
        self.inputs: dict[Key, TuningEdit] = {}
        self.outer = QVBoxLayout(self)
        self.outer.setContentsMargins(0, 0, 0, 0)
        self.outer.setSpacing(4)
        self.title = QLabel()
        self.title.setFont(title_font())
        self.outer.addWidget(self.title)
        self.mode = Choice("Tuning mode")
        self.mode.fit_choices = True
        self.mode_row = QWidget()
        self.mode_row.setLayout(choice_row("Tuning mode", self.mode))
        self.outer.addWidget(self.mode_row)
        self.design = False
        self.calculated_length: QLabel | None = None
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
        self.mass_lines: dict[UUID, QLabel] = {}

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
        numeric_row(self.grid, row, label, editor, unit)
        editor.textEdited.connect(partial(self._typed, key))
        editor.editingFinished.connect(partial(self._commit, key))
        editor.stepped.connect(partial(self._step, key))
        editor.boundary.connect(self.session.gesture_boundary)
        editor.history_changed.connect(self.history_changed.emit)

    def _choice(self, name: str, items: list[str]) -> Choice:
        box = Choice(name)
        box.addItems(items)
        box.fit_choices = True
        row = self.grid.rowCount()
        self.grid.addLayout(choice_row(name, box), row, 0, 1, 3)
        return box

    def _form(self, c: Chamber, target: bool) -> None:
        self.panel.hide()
        self.panel.deleteLater()
        self.inputs.clear()
        self.mass_lines.clear()
        self.calculated_length = None
        self.panel = QWidget()
        self.outer.insertWidget(2, self.panel)
        self.grid = QGridLayout(self.panel)
        self.grid.setContentsMargins(0, 0, 0, 0)
        if c.principle == Principle.REFLEX:
            self.title.setText("Bass Reflex")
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
            if target and self.design:
                self.calculated_length = QLabel("—")
                numeric_row(
                    self.grid,
                    self.grid.rowCount(),
                    "Physical length",
                    self.calculated_length,
                    "mm",
                )
            elif target:
                self._field("target_hz", "Target Fb", "Hz")
            else:
                self._field("length_m", "Physical length", "mm")
        else:
            self.title.setText("Passive Radiators · Tuning")
            if target:
                self._field("radiator_target_hz", "Target Fb", "Hz")
            for n, i in enumerate(c.active_instances, 1):
                if i.role != Role.RADIATOR:
                    continue
                if not target:
                    self._field(i.id, f"{n} · Added mass", "g")
                line = QLabel()
                line.setFont(secondary_font())
                line.setWordWrap(True)
                self.mass_lines[i.id] = line
                self.grid.addWidget(line, self.grid.rowCount(), 0, 1, 3)
        self.panel.show()

    def _current(self) -> Chamber:
        c = self.session.project.enclosures.chamber
        if not c or self.bound != c.id:
            raise ValueError("Select the original enclosure.")
        return c

    def _save(self, c: Chamber, key: Key | None = None) -> None:
        designs = self.session.project.enclosures.set_tuning(c)
        self.session.edit_enclosure(
            designs, "Edit Tuning", (c.id, key) if key is not None else None
        )

    def _select_mode(self, index: int) -> None:
        self.finish()
        c = self._current()
        try:
            self._save(switch_tuning(c, self.session.project, tuple(TuningMode)[index]))
        except ValueError as exc:
            self.refresh(c)
            self._feedback(str(exc))

    def _shape(self, index: int) -> None:
        self.finish()
        c = self._current()
        self._save(replace(c, port=replace(c.port, shape=tuple(Shape)[index])))

    def _ends(self, index: int) -> None:
        self.finish()
        c = self._current()
        self._save(replace(c, port=replace(c.port, ends=tuple(Ends)[index])))

    def _parse(self, key: Key) -> Chamber:
        text = self.inputs[key].text().strip().replace(",", ".")
        if "_" in text or len(text) > 64:
            raise ValueError("Enter a number.")
        try:
            return _changed(self._current(), key, Decimal(text) if text else None)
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
            self._save(self._parse(key))
        except ValueError as exc:
            self.refresh(self._current())
            self.preview.emit(self._current())
            self._feedback(f"{exc} Previous value restored.")
        else:
            self.refresh(self._current())
            self.preview.emit(self._current())
        editor.end_draft()
        editor.confirmed()

    def _step(self, key: Key, count: int, coarse: bool) -> None:
        if self.pending is not None:
            return
        c = self._current()
        step = (
            Decimal(1)
            if key in ("count", "diameter_m", "width_m", "height_m", "length_m")
            else Decimal(".1")
        )
        value = Decimal(str(_value(c, key) or 0)) * _scale(key)
        try:
            updated = _changed(c, key, value + count * step * (10 if coarse else 1))
        except ValueError as exc:
            self._feedback(str(exc))
            return
        self._save(updated, key)
        self.inputs[key].confirmed()

    def presentation(self, design: bool) -> None:
        self.design = design
        self.mode_row.setVisible(not design)
        self.title.setVisible(not design)

    def refresh(self, c: Chamber | None) -> None:
        self.pending = None
        if not c or self.bound != c.id:
            for field in self.inputs.values():
                field.disarm()
        self.bound = c.id if c else None
        if not c or c.principle == Principle.CLOSED:
            self.hide()
            return
        reflex = c.principle == Principle.REFLEX
        enabled = reflex or radiator_result(c, self.session.project).can_target
        target = (
            enabled
            and (c.port.mode if reflex else c.radiator_mode) == TuningMode.TARGET
        )
        structure = (
            c.principle,
            c.port.shape,
            c.port.ends == Ends.MANUAL,
            target,
            self.design and reflex and target,
            tuple(i.id for i in c.active_instances) if not reflex else (),
        )
        if self.structure != structure:
            self.structure = structure
            self._form(c, target)
        with QSignalBlocker(self.mode):
            fixed = "Fixed port length" if reflex else "Fixed added mass"
            if self.mode.itemText(0) != fixed:
                self.mode.clear()
                self.mode.addItems([fixed, "Target tuning frequency"])
            self.mode.setCurrentIndex(int(target))
            self.mode.setEnabled(enabled)
        if reflex:
            with QSignalBlocker(self.shape), QSignalBlocker(self.ends):
                self.shape.setCurrentIndex(tuple(Shape).index(c.port.shape))
                self.ends.setCurrentIndex(tuple(Ends).index(c.port.ends))
                self.ends.setToolTip(self.ends.currentData(Qt.ItemDataRole.ToolTipRole))
        for key, editor in self.inputs.items():
            value = _value(c, key)
            display = (
                ""
                if value is None
                else str((Decimal(str(value)) * _scale(key)).normalize())
            )
            if "E+" in display:
                display = format(Decimal(display), "f")
            editor.bind(display)

    def show_results(self, c: Chamber | None) -> str:
        """Return the short central caption while updating the detailed results."""
        self.result.clear()
        if self.calculated_length is not None:
            self.calculated_length.setText("—")
        self._feedback("")
        for label in self.mass_lines.values():
            label.clear()
            label.setToolTip("")
        if not c or c.principle == Principle.CLOSED:
            return ""
        if c.principle == Principle.REFLEX:
            port = resolve_port(c, self.session.project)
            length = _number(port.physical_m, 1000)
            fb = _number(port.fb_hz)
            if self.calculated_length is not None:
                self.calculated_length.setText(length if not port.error else "—")
                tip = (
                    "Length is determined by the target tuning frequency in Simulation."
                )
                self.calculated_length.setToolTip(
                    tip + ("\n" + port.error if port.error else "")
                )
            self.readout.cells[-1][1].setToolTip(
                litres(port.displacement_m3, full=True)
            )
            self.readout.bind(
                (
                    f"{_number(port.area_m2, 10000)} cm²",
                    f"{_number(port.correction_m, 1000)} mm",
                    f"{length} mm",
                    f"{_number(port.effective_m, 1000)} mm",
                    f"{_number(port.inside_m, 1000)} mm",
                    litres(port.displacement_m3),
                )
            )
            if port.error:
                self._feedback(port.error, missing=not port.impossible)
            elif port.warnings:
                self._feedback("Note · " + " ".join(port.warnings), warning=True)
            return f"Fb {fb} Hz  ·  Port {length} mm" if port.fb_hz else ""
        pr = radiator_result(c, self.session.project)
        installed = {i.id: (n, i) for n, i in enumerate(c.active_instances, 1)}
        for row in pr.rows:
            line = self.mass_lines.get(row.id)
            if line is None:
                continue
            number, i = installed[row.id]
            d = self.session.project.get_driver(i.driver_id).definition
            ts = d.thiele_small
            detail = (
                f"Mms {_number(row.original_kg, 1000)} g  ·  "
                f"Total {_number(row.total_kg, 1000)} g"
            )
            if pr.can_target and c.radiator_mode == TuningMode.TARGET:
                detail = (
                    f"{number} · Add {_number(row.added_kg, 1000)} g each\n" + detail
                )
            detail += (
                f"\nSd {_number(row.area_m2, 10000)} cm²  ·  "
                f"Cms {_number(row.compliance, 1000)} mm/N"
            )
            detail += (
                f"\nXmax {_number(getattr(ts, 'xmax_m', None), 1000)} mm  ·  "
                f"Xmech {_number(d.specifications.xmech_m, 1000)} mm"
            )
            line.setText(detail)
            line.setToolTip(
                "Project Mms includes air load. "
                f"Free-air Fs {_number(getattr(ts, 'fs_hz', None))} Hz · "
                f"Qms {_number(getattr(ts, 'qms', None))} · "
                f"Rms {_number(getattr(ts, 'rms_kg_per_s', None))} kg/s"
            )
        if pr.error:
            self._feedback(
                pr.error,
                missing=pr.error.startswith(("Assign ", "Enter ", "Complete ")),
            )
        elif not pr.can_target:
            self._feedback(
                "Target requires identical, equally loaded radiators.",
                warning=True,
            )
        if len(pr.modes_hz) > 1:
            self.result.setText(
                "Coupled modes (Hz) · " + ", ".join(_number(f) for f in pr.modes_hz)
            )
            return "Multiple coupled modes"

        if pr.fb_hz is None:
            return ""
        caption = f"Fb {_number(pr.fb_hz)} Hz"
        if pr.can_target:
            caption += f"  ·  +{_number(pr.rows[0].added_kg, 1000)} g each"
        return caption
