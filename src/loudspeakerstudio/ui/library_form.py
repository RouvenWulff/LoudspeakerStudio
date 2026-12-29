"""Reusable controls for an explicit, unsaved catalog draft."""

from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.application.driver_fields import (
    ELECTRICAL,
    PARAMETERS,
    NumericField,
)
from loudspeakerstudio.application.library_fields import (
    GEOMETRY,
    LIMITS,
    MECHANICAL,
    NOMINAL,
)
from loudspeakerstudio.models import DriverDefinition, ThieleSmallParameters
from loudspeakerstudio.models.drivers import is_radiator
from loudspeakerstudio.models.specifications import (
    DATASETS,
    Origin,
    Setup,
    Source,
)

from .appearance import Theme, header_height, symbol, title_font
from .datasheets import Sources
from .driver_drawing import Drawing
from .driver_images import FILES, load_photo
from .dropdown import Dropdown
from .numeric_edit import NumericDraft

if TYPE_CHECKING:
    from loudspeakerstudio.persistence.library import Entry, Library


def label(text: str = "", role: str = "") -> QLabel:
    result = QLabel(text)
    result.setTextFormat(Qt.TextFormat.PlainText)
    result.setObjectName(role)
    if role in ("driverSection", "driverHeader"):
        result.setFont(title_font())
    return result


def combo(name: str, choices: list[str]) -> Dropdown:
    box = Dropdown(fit_choices=name == "Classification")
    box.setAccessibleName(name)
    box.addItems(choices)
    box.setMinimumHeight(header_height())
    box.setMinimumWidth(76)
    box.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
    box.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    return box


def scrolling() -> tuple[QScrollArea, QVBoxLayout]:
    panel = QScrollArea()
    panel.setFrameShape(QFrame.Shape.NoFrame)
    panel.setWidgetResizable(True)
    body = QWidget()
    panel.setWidget(body)
    layout = QVBoxLayout(body)
    layout.setContentsMargins(12, 6, 12, 10)
    layout.setSpacing(6)
    return panel, layout


class Form(QWidget):
    """Keep edits across tabs until a save or explicit discard."""

    edited = Signal()
    image_changed = Signal()

    def __init__(self, store: "Library") -> None:
        super().__init__()
        self.numeric_cells: dict[str, tuple[QWidget, ...]] = {}
        self.parameter_groups: list[tuple[QGridLayout, tuple[NumericField, ...]]] = []
        self.lines: dict[str, QLineEdit] = {}
        self.photo: bytes | None = None
        self.loading = False
        self.general, g = scrolling()
        info = self._section(g, "Driver Information")
        info.setColumnStretch(1, 3)
        info.setColumnStretch(4, 2)
        self._field(info, 0, "manufacturer", "Manufacturer")
        self._field(info, 1, "model", "Model")
        self.category = combo(
            "Classification", ["Unclassified", *[x for x in FILES if x]]
        )
        self._pair(info, 2, "Classification", self.category)
        self.category.currentTextChanged.connect(self._image)
        self._number(info, 3, NOMINAL)
        row = QHBoxLayout()
        g.addLayout(row)
        choose = QPushButton("Choose Photo…")
        choose.clicked.connect(self._choose)
        self.remove = QPushButton("Remove Photo")
        self.remove.clicked.connect(self._remove)
        row.addWidget(choose)
        row.addWidget(self.remove)
        row.addStretch()
        self._numbers(g, "Thiele-Small Parameters", PARAMETERS[:-1])
        self._numbers(g, "Power & Limits", LIMITS)
        self.category.currentTextChanged.connect(self._visibility)
        source = self._section(g, "Source")
        self.origin = combo("TSP origin", list(Origin))
        self._pair(source, 0, "TSP origin", self.origin, wide=True)
        self.sources_panel = Sources(store)
        self.sources_panel.edited.connect(self._changed)
        source.addWidget(self.sources_panel, 1, 0, 1, 6)
        self._field(source, 4, "remarks", "Source remarks", wide=True)
        self.notes_toggle = QPushButton("Notes")
        g.addWidget(self.notes_toggle)
        self.notes = QPlainTextEdit()
        self.notes.setAccessibleName("Personal notes")
        self.notes.setFixedHeight(header_height() * 3)
        g.addWidget(self.notes)
        self._collapse(self.notes_toggle, self.notes)
        self.notes.textChanged.connect(self._changed)
        g.addStretch()
        self.mechanical, m = scrolling()
        self._numbers(m, "Mounting Dimensions", MECHANICAL)
        m.addWidget(label("Dimensional Drawing", "driverSection"))
        drawing = Drawing(self.lines)
        m.addWidget(drawing, 1)
        for f in MECHANICAL:
            self.lines[f.key].textChanged.connect(drawing.update)
        hint = label(
            "Illustration only · Not to scale",
            "driverHint",
        )
        hint.setWordWrap(True)
        m.addWidget(hint)
        self.details = QWidget()
        dl = QVBoxLayout(self.details)
        dl.setContentsMargins(0, 0, 0, 0)
        dl.setSpacing(4)
        dl.addWidget(label("Measurement Details", "driverSection"))
        self.groups: list[QWidget] = []
        self.setups: list[Dropdown] = []
        self.sources: list[Dropdown] = []
        self.baffles: list[QWidget] = []
        for key in DATASETS:
            page = QWidget()
            self.groups.append(page)
            dl.addWidget(page)
            grid = QGridLayout(page)
            grid.setContentsMargins(0, 0, 0, 0)
            grid.setVerticalSpacing(4)
            grid.setColumnStretch(1, 1)
            grid.setColumnStretch(4, 1)
            setup = combo("Measurement setup", list(Setup))
            self.setups.append(setup)
            self._pair(grid, 0, "Setup", setup)
            source_box = combo("Measurement source", list(Source))
            self.sources.append(source_box)
            self._pair(grid, 1, "Data source", source_box)
            if key == "impedance":
                continue
            self._number(grid, 2, GEOMETRY[-1], key)
            baffle = QWidget()
            self.baffles.append(baffle)
            grid.addWidget(baffle, 2, 0, 1, 6)
            dims = QGridLayout(baffle)
            dims.setContentsMargins(0, 0, 0, 0)
            dims.setVerticalSpacing(4)
            dims.setColumnStretch(1, 1)
            dims.setColumnStretch(4, 1)
            for i, field in enumerate(GEOMETRY[:-1]):
                self._number(dims, i, field, key)
            baffle.setToolTip("Front view from top left. X right, Y down.")
            setup.currentTextChanged.connect(self._baffle_visibility)
        self.unassigned = label("No measurement plane assigned.", "driverHint")
        dl.addWidget(self.unassigned)
        self._baffle_visibility()
        self.dataset(0)

    def _baffle_visibility(self) -> None:
        for index, panel in enumerate(self.baffles):
            panel.setVisible(self.setups[index].currentText() == Setup.CUSTOM.value)

    def dataset(self, index: int) -> None:
        self.unassigned.setVisible(index >= len(DATASETS))
        for i, page in enumerate(self.groups):
            page.setVisible(i == index)

    def _collapse(self, toggle: QPushButton, target: QWidget) -> None:
        target.hide()
        toggle.setCheckable(True)
        toggle.toggled.connect(target.setVisible)
        toggle.toggled.connect(self._arrows)

    def apply_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.sources_panel.apply_theme(theme)
        self.notes_toggle.setStyleSheet(
            f"QPushButton {{text-align:left;background:{theme.header}; padding:5px;}}"
        )
        self._arrows()

    def _arrows(self) -> None:
        self.notes_toggle.setIcon(
            symbol("down" if self.notes_toggle.isChecked() else "right", self.theme)
        )

    def _section(self, layout: QVBoxLayout, title: str) -> QGridLayout:
        heading = label(title, "driverSection")
        if title == "Power & Limits":
            self.limits_heading = heading
        layout.addWidget(heading)
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(4)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(4, 1)
        layout.addLayout(grid)
        return grid

    def _pair(
        self,
        grid: QGridLayout,
        index: int,
        title: str,
        control: QWidget,
        wide: bool = False,
    ) -> None:
        r, c = divmod(index, 2)
        caption = label(title)
        caption.setBuddy(control)
        grid.addWidget(caption, r, c * 3)
        grid.addWidget(control, r, c * 3 + 1, 1, 5 if wide else 2)
        if isinstance(control, Dropdown):
            control.currentIndexChanged.connect(self._changed)

    def _field(
        self, grid: QGridLayout, i: int, key: str, title: str, *, wide: bool = False
    ) -> None:
        line = QLineEdit()
        line.setMaxLength(2**31 - 1)
        self.lines[key] = line
        self._pair(grid, i, title, line, wide)
        self._setup(line, title)

    def _setup(self, line: QLineEdit, title: str) -> None:
        line.setAccessibleName(title)
        line.setMinimumHeight(header_height())
        line.setMinimumWidth(64)
        line.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        line.textEdited.connect(self._changed)

    def _number(
        self, grid: QGridLayout, i: int, f: NumericField, prefix: str = ""
    ) -> None:
        line = NumericDraft()
        line.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.lines[prefix + f.key] = line
        self._setup(line, f.label + " " + f.unit)
        if f.tooltip:
            line.setToolTip(f.tooltip)
        r, c = divmod(i, 2)
        name = label(f.label)
        name.setBuddy(line)
        grid.addWidget(name, r, c * 3)
        grid.addWidget(line, r, c * 3 + 1)
        unit = label(f.unit, "driverUnit")
        grid.addWidget(unit, r, c * 3 + 2)
        self.numeric_cells[prefix + f.key] = (name, line, unit)

    def _numbers(
        self, layout: QVBoxLayout, title: str, fields: tuple[NumericField, ...]
    ) -> None:
        grid = self._section(layout, title)
        self.parameter_groups.append((grid, fields))
        for i, f in enumerate(fields):
            self._number(grid, i, f)

    def _visibility(self) -> None:
        passive = is_radiator(self.category.currentText())
        self.limits_heading.setText("Excursion Limits" if passive else "Power & Limits")
        for control in self.numeric_cells[NOMINAL.key]:
            control.setVisible(not passive)
        for grid, fields in self.parameter_groups:
            index = 0
            for field in fields:
                visible = not passive or field.key not in ELECTRICAL
                row, column = divmod(index, 2)
                for offset, widget in enumerate(self.numeric_cells[field.key]):
                    widget.setVisible(visible)
                    if visible:
                        grid.addWidget(widget, row, 3 * column + offset)
                index += int(visible)

    def _image(self) -> None:
        if not self.loading:
            self.remove.setEnabled(self.photo is not None)
            self.image_changed.emit()
            self.edited.emit()

    def _changed(self) -> None:
        if not self.loading:
            self.edited.emit()

    def _remove(self) -> None:
        self.photo = None
        self._image()

    def _choose(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Choose Driver Photo",
            "",
            "Raster images (*.png *.jpg *.jpeg *.webp *.bmp *.gif "
            "*.tif *.tiff *.heic *.avif)",
        )
        if path:
            try:
                self.photo = load_photo(Path(path))
                self._image()
            except (ValueError, OSError) as exc:
                QMessageBox.warning(self, "Photograph", str(exc))

    def load(self, d: DriverDefinition, entry: "Entry | None" = None) -> None:
        self.loading = True
        s = d.specifications
        self.photo = s.photo
        self.remove.setEnabled(self.photo is not None)
        # Keep a literal imported label distinct from the first (unset) item.
        category = d.classification
        self.category.setItemText(
            0, "Unclassified (none)" if category == "Unclassified" else "Unclassified"
        )
        if self.category.count() > len(FILES):
            self.category.removeItem(len(FILES))
        if category and self.category.findText(category) < 0:
            self.category.addItem(category)
        self.category.setCurrentIndex(
            self.category.findText(category) if category else 0
        )
        self.notes.setPlainText(d.notes or "")
        # Qt normalizes whitespace and paragraph separators for display.
        self.displayed_notes = self.notes.document().toRawText()
        self.origin.setCurrentText(s.origin.value)
        self.sources_panel.load(s, entry)
        for key in ("manufacturer", "model", "remarks"):
            self.lines[key].setText(getattr(d, key, None) or getattr(s, key, ""))
        for f in (*PARAMETERS, NOMINAL, *LIMITS[:2], LIMITS[-1], *MECHANICAL):
            self.lines[f.key].setText(
                f.display(
                    getattr(d.thiele_small if f in PARAMETERS else s, f.key, None)
                )
            )
        for i, key in enumerate(DATASETS):
            details = getattr(s, key)
            self.setups[i].setCurrentText(details.setup.value)
            self.sources[i].setCurrentText(details.source.value)
            if key != "impedance":
                for f in GEOMETRY:
                    self.lines[key + f.key].setText(f.display(getattr(details, f.key)))
        self.loading = False

    def _parse(
        self, fields: tuple[NumericField, ...], prefix: str = ""
    ) -> dict[str, Any]:
        values: dict[str, Any] = {}
        for f in fields:
            try:
                values[f.key] = f.parse(self.lines[prefix + f.key].text())
            except ValueError as exc:
                raise ValueError(f"{prefix} {f.label} · {exc}") from exc
        return values

    def read(self, d: DriverDefinition) -> DriverDefinition:
        ts = self._parse(PARAMETERS)
        spec = self._parse((NOMINAL, *LIMITS[:2], LIMITS[-1], *MECHANICAL))
        for i, key in enumerate(DATASETS):
            # Preserve legacy axis, notes and any electrical geometry verbatim.
            spec[key] = replace(
                getattr(d.specifications, key),
                setup=Setup(self.setups[i].currentText()),
                source=Source(self.sources[i].currentText()),
                **(self._parse(GEOMETRY, key) if key != "impedance" else {}),
            )
        reference, url = self.sources_panel.references()
        s = replace(
            d.specifications,
            photo=self.photo,
            origin=Origin(self.origin.currentText()),
            datasheet=reference,
            datasheet_url=url,
            remarks=self.lines["remarks"].text(),
            **spec,
        )

        def optional(text: str, original: str | None) -> str | None:
            return original if text == (original or "") else text or None

        category = self.category.currentText() if self.category.currentIndex() else ""
        notes = self.notes.document().toRawText()
        return replace(
            d,
            manufacturer=optional(self.lines["manufacturer"].text(), d.manufacturer),
            model=optional(self.lines["model"].text(), d.model),
            classification=optional(category, d.classification),
            notes=d.notes
            if notes == self.displayed_notes
            else notes.replace("\u2029", "\n") or None,
            specifications=s,
            thiele_small=ThieleSmallParameters(**ts)
            if any(v is not None for v in ts.values())
            or d.thiele_small == ThieleSmallParameters()
            else None,
        )
