"""Inline editor for the selected chamber's construction."""

from dataclasses import replace
from typing import TYPE_CHECKING

from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import (
    QCheckBox,
    QDoubleSpinBox,
    QGridLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.application.chambers import change_internal
from loudspeakerstudio.models.cabinet import PANELS
from loudspeakerstudio.models.enclosure import Variant
from loudspeakerstudio.models.partitions import Internal, project

from .appearance import title_font
from .driver_assignment import Choice
from .enclosure_form import choice_row, hint_label, litres, numeric_row
from .wheel import bind_wheel, wheel_on_focus

if TYPE_CHECKING:
    from .cabinet_components import Components


class InternalForm(QWidget):
    def __init__(self, parent: "Components") -> None:
        super().__init__()
        self.panel = parent
        self.e = parent.owner
        self.inner: Internal | None = None
        form = QVBoxLayout(self)
        form.setContentsMargins(0, 0, 0, 0)
        name = QLabel("Internal chamber")
        name.setFont(title_font())
        form.addWidget(name)
        self.face = Choice("Internal mounting surface")
        self.face.addItems([s.title() for s in PANELS])
        self.face.currentIndexChanged.connect(self.rotate)
        form.addLayout(choice_row("Mounting surface", self.face))
        grid = QGridLayout()
        form.addLayout(grid)
        self.sizes = []
        self.full = []
        for i, key in enumerate(
            ("Position X", "Position Y", "Width", "Height", "Depth", "Panel thickness")
        ):
            field = wheel_on_focus(QDoubleSpinBox())
            field.setDecimals(1 if i < 2 else 0)
            field.setSingleStep(0.5 if i < 2 else 1)
            field.setRange(1, 10**9)
            field.setKeyboardTracking(False)
            field.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)
            field.setAccessibleName("Internal " + key)
            field.setToolTip(
                "Centre from the outside left/top of the viewed face."
                if i < 2
                else "Outer size in mm. Depth starts at the parent's inner surface."
            )
            numeric_row(grid, i, key, field, "mm")
            field.setFixedWidth(72)
            self.sizes.append(field)
            field.valueChanged.connect(self.edit)
            if 2 <= i <= 4:
                full = QCheckBox("Full")
                full.setAccessibleName("Full " + key.lower())
                full.setToolTip("Use the full clear " + key.lower() + " of the parent.")
                full.toggled.connect(self.edit)
                self.full.append(full)
                grid.addWidget(full, i, 3)
        self.note = hint_label("")
        form.addWidget(self.note)
        self.remove = QPushButton("Remove internal chamber")
        self.remove.setToolTip("Merge the air volumes and retain mounted components.")
        self.remove.clicked.connect(self.drop)
        form.addWidget(self.remove)
        self.error = hint_label("")
        self.error.setObjectName("cabinetError")
        form.addWidget(self.error)
        parent.scene.inner_error.connect(self.message)
        parent.scene.inner_commit.connect(self.commit)
        parent.scene.inner_preview.connect(self.preview)
        self.hide()

    def message(self, text: str) -> None:
        self.error.setText(text)
        self.error.setVisible(bool(text))

    def bind(self, v: Variant) -> None:
        for field in self.sizes:
            bind_wheel(field, v.selected)
        self.inner = next((w for w in v.internals if w.other == v.selected), None)
        self.setVisible(bool(self.inner))
        self.error.hide()
        if self.inner:
            self.preview(self.inner)

    def preview(self, w: Internal) -> None:
        scene = self.panel.scene
        box = self.panel.box
        layout = scene.layout
        outer = project(box, layout.envelopes[w.other].bounds, w.face)
        clear = project(box, layout.cells[w.other].bounds, w.face)
        values = (
            [float((a + b) / 2) for a, b in outer[:2]]
            + [round(b - a) for a, b in outer]
            + [w.thickness]
        )
        for field, value, locked in zip(
            self.sizes, values, (*w.full[:2], *w.full, False), strict=True
        ):
            with QSignalBlocker(field):
                field.setValue(value)
                field.setEnabled(not locked)
        for option, full in zip(self.full, w.full, strict=True):
            with QSignalBlocker(option):
                option.setChecked(full)
        with QSignalBlocker(self.face):
            self.face.setCurrentIndex(PANELS.index(w.face))
        dims = " × ".join(f"{b - a:.0f}" for a, b in clear)
        self.note.setText(f"Clear · {dims} mm · {litres(layout.gross(w.other))} gross")
        v = self.e.designs.variant
        if v and scene.internals != v.internals:
            self.e.partition_balance(replace(v, internals=scene.internals))

    def drop(self) -> None:
        self.panel.tools.delete()

    def rotate(self, index: int) -> None:
        w = self.inner
        if not w:
            return
        face = PANELS[index]
        (a, b), (c, d), _ = project(
            self.panel.box, self.panel.scene.layout.cells[w.source].bounds, face
        )
        self.commit(replace(w, face=face, x=round((a + b) / 2), y=round((c + d) / 2)))

    def edit(self) -> None:
        w = self.inner
        if not w:
            return
        x, y = [s.value() for s in self.sizes[:2]]
        if x * 2 % 1 or y * 2 % 1:
            self.preview(w)
            self.message("Enter the centre in whole or half millimetres.")
            return
        b, h, d, t = [round(s.value()) for s in self.sizes[2:]]
        fw, fh, fd = [f.isChecked() for f in self.full]
        # A shell shrink can invalidate the saved free size while Full is on.
        # Restore it when possible, otherwise unlock at the largest fitting size.
        bounds = project(
            self.panel.box, self.panel.scene.layout.cells[w.source].bounds, w.face
        )
        dims = [b, h, d]
        centres = [x, y]
        for j, (lo, hi) in enumerate(bounds):
            if not w.full[j]:
                continue
            dims[j] = (w.width, w.height, w.depth)[j]
            if j == 2:
                if not fd:
                    dims[j] = min(w.depth, max(1, int(hi - lo)))
                continue
            centres[j] = (w.x, w.y)[j]
            limit = 2 * min(centres[j] - float(lo), float(hi) - centres[j])
            if not (fw, fh)[j] and dims[j] > limit:
                centres[j] = round((lo + hi) / 2)
                dims[j] = max(
                    1, int(2 * min(centres[j] - float(lo), float(hi) - centres[j]))
                )
        self.commit(
            replace(
                w,
                x=centres[0],
                y=centres[1],
                width=dims[0],
                height=dims[1],
                depth=dims[2],
                thickness=t,
                full_width=fw,
                full_height=fh,
                full_depth=fd,
            )
        )

    def commit(self, w: Internal) -> None:
        try:
            designs = change_internal(self.e.edits.project, w)
            self.e.edits.edit_enclosure(designs, "Edit Internal Chamber")
        except ValueError as exc:
            if self.inner:
                self.preview(self.inner)
            self.error.setText(str(exc))
            self.error.show()
