"""Numeric cabinet drafts. Preview before commit, keeping incomplete typing local."""

from dataclasses import replace
from decimal import Decimal, DecimalException, Inexact, localcontext
from functools import partial
from math import isfinite
from uuid import UUID

from PySide6.QtCore import QSignalBlocker, Qt, Signal
from PySide6.QtWidgets import (
    QGridLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.application.box_alignment import aligned
from loudspeakerstudio.models.cabinet import AXES, EXTRAS, PANELS, exact
from loudspeakerstudio.models.enclosure import (
    Chamber,
    Enclosures,
    Principle,
    Role,
    VolumeDefinition,
    VolumeMode,
)
from loudspeakerstudio.models.volume import (
    effective_volume,
    fit_net_volume,
    switch_volume,
)

from .appearance import secondary_font
from .driver_assignment import Choice
from .enclosure_form import (
    SECTION_SPACING,
    choice_row,
    collapsible_section,
    detail,
    litres,
    number,
    numeric_row,
    section_toggle,
    volume_number,
)
from .enclosure_selection import EnclosureEdits
from .numeric_edit import NumericEdit
from .tuning import TuningEdit

Key = str | UUID


NET = "net_volume"


def _display(value: float | None) -> str:
    if value is None:
        return ""
    return detail(exact(value) * 1000)


class CabinetInputs(QWidget):
    preview = Signal(object)
    history_changed = Signal()

    def __init__(self, session: EnclosureEdits) -> None:
        super().__init__()
        self.session = session
        self.inputs: dict[Key, NumericEdit] = {}
        self.bound: UUID | None = None
        self.driver_keys: tuple[UUID, ...] = ()
        self.pending: Key | None = None
        self.internal = False
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(SECTION_SPACING)
        self.volume_mode = Choice("Volume definition")
        self.volume_mode.addItems(["Dimensions", "Net Volume"])
        self.volume_mode.currentIndexChanged.connect(self._switch_volume)
        outer.addLayout(choice_row("Define by", self.volume_mode))
        self.manual = QWidget()
        manual = QVBoxLayout(self.manual)
        manual.setContentsMargins(0, 0, 0, 0)
        net = QGridLayout()
        manual.addLayout(net)
        self._field(net, 0, NET, "Net volume")
        self.info = QLabel("ⓘ")
        self.info.setAccessibleName("Net volume information")
        self.info.setCursor(Qt.CursorShape.WhatsThisCursor)
        net.addWidget(self.info, 0, 0, Qt.AlignmentFlag.AlignRight)
        self.inputs[NET].setPlaceholderText("Unspecified")
        outer.addWidget(self.manual)
        self.axes: dict[UUID, int] = {}
        self.last_mode: tuple[UUID, VolumeMode] | None = None
        self.axis = Choice("Adjustable cabinet dimension")
        self.axis.addItems([key.title() for key in AXES])
        self.axis.currentIndexChanged.connect(self._axis_changed)
        self.adjust = QWidget()
        self.adjust.setLayout(choice_row("Adjust", self.axis))
        self.axis.setToolTip("Only this dimension changes when fitting net volume.")
        outer.addWidget(self.adjust)
        self.simulation = False
        self.summary = QLabel()
        self.summary.setFont(secondary_font())
        self.summary.setObjectName("cabinetError")
        outer.addWidget(self.summary)
        self.expand = section_toggle("Cabinet dimensions")
        self.expand.toggled.connect(self._visibility)
        outer.addWidget(self.expand)
        self.dimensions = QWidget()
        outer.addWidget(self.dimensions)
        layout = QVBoxLayout(self.dimensions)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SECTION_SPACING)
        self.mode = Choice("Dimension convention")
        self.mode.addItems(["External", "Internal clear"])
        self.mode.currentIndexChanged.connect(self._mode)
        self.convention = QWidget()
        self.convention.setLayout(choice_row("Dimensions", self.mode))
        layout.addWidget(self.convention)
        self.sizes = QWidget()
        layout.addWidget(self.sizes)
        size_grid = QGridLayout(self.sizes)
        size_grid.setContentsMargins(0, 0, 0, 0)
        grid = QGridLayout()
        layout.addLayout(grid)
        for i, k in enumerate((*AXES, "thickness", "recess")):
            self._field(
                size_grid if k in AXES else grid,
                i,
                k,
                {"thickness": "Panel thickness", "recess": "Bottom recess"}.get(
                    k, k.title()
                ),
            )
        self.panels, advanced = collapsible_section(layout, "Individual panels")
        panel_grid = QGridLayout()
        advanced.addLayout(panel_grid)
        for i, k in enumerate(PANELS):
            self._field(panel_grid, i, k, k.title())
        self.displacement, extra = collapsible_section(layout, "Displacement")
        hint = QLabel(
            "Clear overrides to use driver data. Missing values count as zero."
        )
        hint.setWordWrap(True)
        hint.setObjectName("driverHint")
        hint.setFont(secondary_font())
        extra.addWidget(hint)
        self.rows = QGridLayout()
        extra.addLayout(self.rows)
        self.port_row = QWidget()
        port_grid = QGridLayout(self.port_row)
        port_grid.setContentsMargins(0, 0, 0, 0)
        self.port_volume = QLabel("—")
        numeric_row(port_grid, 0, "Port displacement", self.port_volume, "L")
        extra.addWidget(self.port_row)
        more = QGridLayout()
        extra.addLayout(more)
        for i, k in enumerate(EXTRAS):
            self._field(more, i, k, k.title())
        self.error = QLabel()
        self.error.setObjectName("cabinetError")
        self.error.setWordWrap(True)
        self.error.hide()
        outer.addWidget(self.error)

    def show_port_volume(self, value: Decimal | None) -> None:
        self.port_volume.setText(
            volume_number(value, places=2) if value is not None else "—"
        )
        self.port_volume.setToolTip(
            "Calculated from the geometry of all active ports.\n"
            + litres(value, full=True)
        )

    def _switch_volume(self, index: int) -> None:
        self.finish()
        mode = tuple(VolumeMode)[index]
        self.session.edit_enclosure(
            switch_volume(self.session.project, mode), "Change Volume Mode"
        )

    def presentation(self, simulation: bool) -> None:
        self.simulation = simulation
        self._visibility()

    def _visibility(self) -> None:
        calculated = self.volume_mode.currentIndex() == 0
        self.adjust.setVisible(calculated)
        self.expand.setVisible(calculated)
        self.dimensions.setVisible(calculated and self.expand.isChecked())

    def _axis_changed(self, index: int) -> None:
        if self.bound:
            self.axes[self.bound] = index
            designs = self.session.project.enclosures
            c = designs.chamber
            if c and c.linked:
                self.session.edit_enclosure(
                    designs.set_sealed(replace(c.sealed, axis=AXES[index])),
                    "Change Adjusted Dimension",
                )
            else:
                self.preview.emit(c)

    def _field(self, grid: QGridLayout, row: int, key: Key, caption: str) -> None:
        field = (
            TuningEdit()
            if key == NET or isinstance(key, UUID) or key in EXTRAS
            else NumericEdit()
        )
        self.inputs[key] = field
        field.setAccessibleName(caption)
        numeric_row(
            grid,
            row,
            caption,
            field,
            "L" if isinstance(key, UUID) or key in EXTRAS or key == NET else "mm",
        )
        field.textEdited.connect(partial(self._typed, key))
        field.editingFinished.connect(partial(self._commit, key))
        field.stepped.connect(partial(self._step, key))
        field.boundary.connect(self.session.gesture_boundary)
        field.history_changed.connect(self.history_changed.emit)

    def _mode(self, index: int) -> None:
        self.finish()
        self.internal = bool(index)
        self.refresh(self.session.project.enclosures.chamber)

    def _value(self, c: Chamber, key: Key) -> float | None:
        if isinstance(key, UUID):
            return next(i.displacement_m3 for i in c.instances if i.id == key)
        return c.cabinet.dimension(key, self.internal)

    def _updated(self, key: Key, value: float | None) -> Enclosures:
        designs = self.session.project.enclosures
        c = designs.chamber
        if not c or self.bound != c.id:
            raise ValueError("Select an enclosure first.")
        if isinstance(key, UUID):
            return designs.override(key, value)
        updated = c.cabinet.change(key, value, self.internal)
        if (
            c.linked
            and c.volume_mode == VolumeMode.DIMENSIONS
            and key == c.sealed.axis
            and updated != c.cabinet
        ):
            designs = designs.unlink()
        return designs.set_cabinet(updated)

    def _manual(self, value: Decimal | None) -> Enclosures:
        designs = self.session.project.enclosures
        c = designs.chamber
        if not c or self.bound != c.id:
            raise ValueError("Select an enclosure first.")
        if c.volume_mode == VolumeMode.DIMENSIONS:
            if value is None:
                raise ValueError("Enter the desired net volume.")
            fitted = fit_net_volume(
                self.session.project, value, AXES[self.axis.currentIndex()]
            )
            return fitted.unlink() if c.linked else fitted
        return designs.set_volume(VolumeDefinition(VolumeMode.NET, value))

    def _parse(self, key: Key) -> Enclosures:
        text = self.inputs[key].text().strip().replace(",", ".")
        if key == NET and not text:
            return self._manual(None)
        if not text:
            return self._updated(key, 0.0 if key == "recess" else None)
        if "_" in text or len(text) > 64:
            raise ValueError("Enter a number.")
        try:
            raw = Decimal(text)
            designs = self.session.project.enclosures
            chamber = designs.chamber
            if chamber and chamber.linked and raw.is_finite():
                if key == NET:
                    net = effective_volume(chamber, self.session.project).net_m3
                    if (
                        net is not None
                        and raw == Decimal(volume_number(net))
                        and not aligned(chamber, self.session.project).error
                    ):
                        return designs
                elif key == chamber.sealed.axis:
                    v = self._value(chamber, key)
                    if v is not None and raw == Decimal(f"{exact(v) * 1000:.0f}"):
                        return designs
            if key == NET:
                with localcontext(prec=64):
                    return self._manual(raw.scaleb(-3))
            number = float(text)
        except DecimalException as exc:
            raise ValueError("Enter a number.") from exc
        if not isfinite(number) or number < 0 or (number == 0 and raw != 0):
            raise ValueError("Enter a finite, non-negative quantity.")
        value = float(raw / 1000) if number else 0.0
        if number and not value:
            raise ValueError("Quantity is too small.")
        return self._updated(key, value)

    def _typed(self, key: Key, text: str) -> None:
        self.pending = key
        try:
            designs = self._parse(key)
        except ValueError as exc:
            self._message(str(exc))
            self.preview.emit(None)
        else:
            self._message("")
            self.preview.emit(designs.chamber)

    def _message(self, text: str) -> None:
        self.error.setText(text)
        self.error.setVisible(bool(text))

    def finish(self) -> None:
        if self.pending is not None:
            self._commit(self.pending)

    def _commit(self, key: Key) -> None:
        if self.pending != key:
            return
        self.pending = None
        field = self.inputs[key]
        try:
            designs = self._parse(key)
        except ValueError as exc:
            self.refresh(self.session.project.enclosures.chamber)
            self._message(f"{exc} Previous value restored.")
        else:
            self.session.edit_enclosure(
                designs, "Edit Net Volume" if key == NET else "Edit Cabinet"
            )
            self.refresh(self.session.project.enclosures.chamber)
        field.end_draft()
        field.confirmed()

    def _step(self, key: Key, count: int, coarse: bool) -> None:
        c = self.session.project.enclosures.chamber
        if not c or self.bound != c.id or self.pending is not None:
            return
        if key == NET:
            current = (
                None
                if c.linked and aligned(c, self.session.project).error
                else effective_volume(c, self.session.project).net_m3
            )
            with localcontext(prec=64) as context:
                context.traps[Inexact] = True
                try:
                    step_m3 = Decimal("0.001" if coarse else "0.0001")
                    target = (current or Decimal(0)) + count * step_m3
                except (ValueError, Inexact):
                    self._message(
                        "Step would exceed the positive volume range or precision."
                    )
                    return
            try:
                designs = self._manual(target)
            except ValueError as exc:
                self._message(str(exc))
                return
            self.session.edit_enclosure(designs, "Edit Net Volume", (c.id, key))
            self.inputs[key].confirmed()
            return
        value = self._value(c, key)
        if isinstance(key, UUID) or key in EXTRAS:
            step = "0.1" if coarse else "0.01"
            if isinstance(key, UUID) and value is None:
                item = next(i for i in c.instances if i.id == key)
                value = self.session.project.get_driver(
                    item.driver_id
                ).definition.specifications.displacement_m3
        else:
            step = (
                "1"
                if not coarse
                else "5"
                if key in PANELS or key == "thickness"
                else "10"
            )
            if key in PANELS and value is None:
                value = c.cabinet.thickness
        new = exact(value or 0) + count * Decimal(step) / 1000
        try:
            designs = self._updated(key, float(new))
        except ValueError as exc:
            self._message(str(exc))
            return
        self.session.edit_enclosure(designs, "Edit Cabinet", (c.id, key))
        self.inputs[key].confirmed()

    def refresh(self, c: Chamber | None) -> None:
        self.pending = None
        self._message("")
        bound = c.id if c else None
        if self.bound != bound:
            for field in self.inputs.values():
                field.disarm()
            self.bound = bound
        manual = bool(c and c.volume_mode == VolumeMode.NET)
        with QSignalBlocker(self.volume_mode):
            self.volume_mode.setCurrentIndex(int(manual))
        marker = (c.id, c.volume_mode) if c else None
        if marker != self.last_mode:
            self.last_mode = marker
            self.expand.setChecked(bool(c and not manual))
        self._visibility()
        with QSignalBlocker(self.axis):
            self.axis.setCurrentIndex(
                AXES.index(c.sealed.axis)
                if c and c.linked
                else self.axes.get(c.id, 0)
                if c
                else 0
            )
        self.port_row.setVisible(
            bool(c and c.principle == Principle.REFLEX and not manual)
        )
        if c:
            pending = c.linked and aligned(c, self.session.project).error
            value_m3 = (
                None if pending else effective_volume(c, self.session.project).net_m3
            )
            field = self.inputs[NET]
            text = volume_number(value_m3, full=True) if value_m3 is not None else ""
            assert isinstance(field, TuningEdit)
            field.bind(text, volume_number(value_m3) if value_m3 is not None else "")
            if c.linked:
                field.setToolTip(
                    text
                    + (
                        "\nEditing this value switches to Manual."
                        if c.automatic
                        else "\nEditing this value switches to Fixed Volume."
                    )
                )
        instances = c.active_instances if c else ()
        ids = tuple(i.id for i in instances)
        if self.driver_keys != ids:
            for uid in self.driver_keys:
                del self.inputs[uid]
            while self.rows.count():
                item = self.rows.takeAt(0)
                assert item is not None
                widget = item.widget()
                assert widget is not None
                widget.hide()
                widget.deleteLater()
            self.driver_keys = ids
            for n, uid in enumerate(ids):
                assert c
                name = "Radiator" if instances[n].role == Role.RADIATOR else "Driver"
                self._field(self.rows, n, uid, f"{n + 1} · {name}")
        if not c:
            return
        for key, field in self.inputs.items():
            if key == NET:
                continue
            value = self._value(c, key)
            display = (
                number(exact(value) * 1000, 2 if isinstance(field, TuningEdit) else 0)
                if value is not None
                else ""
            )
            if key == "recess" and not value:
                display = ""
            if field.text() != display:
                field.setText(display)
            field.setToolTip(_display(value))
            if isinstance(key, UUID):
                instance = next(i for i in c.instances if i.id == key)
                driver = self.session.project.get_driver(instance.driver_id)
                source = driver.definition.specifications.displacement_m3
                field.setPlaceholderText(
                    volume_number(exact(source), places=2)
                    if source is not None
                    else "Unknown"
                )
                inherited = _display(source) + " L" if source is not None else "unknown"
                field.setToolTip(
                    f"{driver.name} · Project value {inherited}"
                    + (f"\nOverride {display} L" if display else "")
                )
            elif key == "recess":
                field.setToolTip("Leave empty for no bottom recess (0 mm).")
            elif key in PANELS:
                field.setPlaceholderText(
                    number(c.cabinet.thickness * 1000, 0)
                    if c.cabinet.thickness is not None
                    else "Common"
                )
                field.setToolTip(
                    (_display(value) + " mm · " if value is not None else "")
                    + "Clear to inherit the common panel thickness."
                )
            elif key in EXTRAS:
                field.setPlaceholderText("Unknown")
            elif key in AXES:
                calculated = c.linked and key == c.sealed.axis and not manual
                label = next(
                    (x for x in self.sizes.findChildren(QLabel) if x.buddy() is field),
                    None,
                )
                if label:
                    label.setText(key.title() + (" (calculated)" if calculated else ""))
                if calculated:
                    field.setToolTip(
                        field.toolTip()
                        + "\nCalculated. Editing switches to Fixed Volume."
                    )
                field.setEnabled(
                    not self.internal or c.cabinet.allowance(key) is not None
                )
        self.preview.emit(c)
