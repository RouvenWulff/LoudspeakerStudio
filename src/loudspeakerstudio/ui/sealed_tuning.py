"""Direct switching between fixed air volume and an ideal sealed alignment."""

from dataclasses import replace
from decimal import Decimal
from uuid import UUID

from PySide6.QtCore import QSignalBlocker, Signal
from PySide6.QtGui import QStandardItemModel
from PySide6.QtWidgets import QGridLayout, QLabel, QVBoxLayout, QWidget

from loudspeakerstudio.application.box_alignment import aligned
from loudspeakerstudio.models.enclosure import (
    Alignment,
    Chamber,
    Principle,
    SealedTuning,
)
from loudspeakerstudio.models.ports import quantity

from .appearance import title_font
from .driver_assignment import Choice
from .enclosure_form import choice_row, number, numeric_row
from .enclosure_selection import EnclosureEdits
from .tuning import TuningEdit


class ClosedTuning(QWidget):
    preview = Signal(object)

    def __init__(self, edits: EnclosureEdits) -> None:
        super().__init__()
        self.edits = edits
        self.uid: UUID | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        label = QLabel("Closed Box · Tuning")
        label.setFont(title_font())
        label.setObjectName("driverSection")
        layout.addWidget(label)
        self.mode = Choice("Closed box tuning mode")
        self.mode.addItems(["Fixed Volume", "Target Qtc"])
        layout.addLayout(choice_row("Tuning mode", self.mode))
        self.alignment = Choice("Alignment")
        self.alignment.fit_choices = True
        self.alignment.addItems(
            [
                "Critically Damped",
                "Bessel",
                "Butterworth",
                "User Defined",
            ]
        )
        layout.addLayout(choice_row("Alignment", self.alignment))
        grid = QGridLayout()
        layout.addLayout(grid)
        self.field = TuningEdit()
        self.field.setAccessibleName("Target Qtc")
        numeric_row(grid, 0, "Target Qtc", self.field)
        self.resonance = QLabel()
        self.resonance.setAccessibleName("Closed box resonance and damping")
        layout.addWidget(self.resonance)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.setObjectName("engineeringWarning")
        layout.addWidget(self.message)
        self.mode.currentIndexChanged.connect(self._mode)
        self.alignment.currentIndexChanged.connect(self._choose)
        self.alignment.activated.connect(self._choose)
        self.field.textEdited.connect(self._typed)
        self.field.editingFinished.connect(self.finish)
        self.field.stepped.connect(self._step)
        self.field.boundary.connect(edits.gesture_boundary)

    def bind(self, c: Chamber | None) -> None:
        self.setVisible(bool(c and c.principle == Principle.CLOSED))
        if not c or c.principle != Principle.CLOSED:
            self.uid = None
            return
        if self.uid != c.id:
            self.field.disarm()
        self.uid = c.id
        target = c.sealed.qtc
        result = aligned(c, self.edits.project)
        with QSignalBlocker(self.mode), QSignalBlocker(self.alignment):
            self.mode.setCurrentIndex(int(c.targeting))
            model = self.alignment.model()
            assert isinstance(model, QStandardItemModel)
            for i, a in enumerate(Alignment):
                item = model.item(i)
                assert item
                blocked = bool(result.qts and a.qtc and a.qtc <= result.qts)
                item.setEnabled(not blocked)
                item.setToolTip(
                    f"Target Qtc must exceed the driver's Qts of {result.qts:.6g}."
                    if blocked
                    else item.text()
                )
            self.alignment.setCurrentIndex(tuple(Alignment).index(c.sealed.alignment))
            self.alignment.setToolTip(
                "Butterworth (Maximally Flat) · Qtc ≈ 0.707"
                if c.sealed.alignment == Alignment.BUTTERWORTH
                else self.alignment.currentText()
            )
        self.field.setReadOnly(c.sealed.alignment != Alignment.USER)
        self.field.bind(
            "Classical resistive alignment. Select User Defined to edit.",
            number(target, 3) if target else "",
        )
        self.field.end_draft()
        self.warn(result.error)

    def warn(self, text: str) -> None:
        self.message.setText(text)
        self.message.setVisible(bool(text))

    def _save(self, tuning: SealedTuning, stepped: bool = False) -> None:
        designs = self.edits.project.enclosures
        if designs.chamber and designs.chamber.id == self.uid:
            self.edits.edit_enclosure(
                designs.set_sealed(tuning),
                "Change Closed Box Tuning",
                (self.uid, "qtc") if stepped else None,
            )

    def _mode(self, index: int) -> None:
        c = self.edits.project.enclosures.chamber
        if c:
            self._save(replace(c.sealed, target=bool(index)))

    def _choose(self, index: int) -> None:
        c = self.edits.project.enclosures.chamber
        if c and index >= 0:
            choice = tuple(Alignment)[index]
            custom = c.sealed.custom
            if choice == Alignment.USER and custom is None:
                custom = c.sealed.qtc
            self._save(replace(c.sealed, target=True, alignment=choice, custom=custom))

    def _draft(self, c: Chamber) -> SealedTuning:
        text = self.field.text().strip().replace(",", ".")
        if "_" in text or len(text) > 64:
            raise ValueError("Invalid target.")
        value = float(text)
        quantity(value)
        if c.sealed.custom and value == float(number(c.sealed.custom, 3)):
            return c.sealed
        return replace(c.sealed, target=True, custom=value)

    def _typed(self, text: str) -> None:
        c = self.edits.project.enclosures.chamber
        if c:
            try:
                draft = replace(c, sealed=self._draft(c))
            except ValueError:
                self.preview.emit(None)
                self.warn("Enter a positive target Qtc.")
            else:
                self.preview.emit(draft)

    def finish(self) -> None:
        c = self.edits.project.enclosures.chamber
        if (
            not c
            or c.id != self.uid
            or not self.field.isModified()
            or self.field.isReadOnly()
        ):
            return
        try:
            draft = self._draft(c)
        except ValueError:
            self.bind(c)
            self.preview.emit(c)
            self.warn("Invalid Qtc. Previous value restored.")
        else:
            self._save(draft)
            current = self.edits.project.enclosures.chamber
            self.bind(current)
            self.preview.emit(current)
        self.field.confirmed()

    def _step(self, count: int, coarse: bool) -> None:
        c = self.edits.project.enclosures.chamber
        if not c or c.sealed.alignment != Alignment.USER:
            return
        value = float(
            Decimal(str(c.sealed.custom or 0))
            + count * Decimal(".01" if coarse else ".001")
        )
        if 0 < value <= 1e6:
            self._save(replace(c.sealed, target=True, custom=value), True)
            self.field.confirmed()
