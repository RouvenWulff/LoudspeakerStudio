"""Reusable controls for an explicit, unsaved catalog draft."""

from dataclasses import replace
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPainter, QPaintEvent, QPen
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

from loudspeakerstudio.application.driver_fields import PARAMETERS, NumericField
from loudspeakerstudio.application.library_fields import (
    GEOMETRY,
    LIMITS,
    MECHANICAL,
    NOMINAL,
)
from loudspeakerstudio.models import DriverDefinition, ThieleSmallParameters
from loudspeakerstudio.models.specifications import (
    DATASETS,
    MeasurementDetails,
    Origin,
    Setup,
    Source,
)

from .appearance import Theme, header_height, symbol, title_font
from .driver_images import FILES, load_photo
from .dropdown import Dropdown
from .numeric_edit import NumericDraft


def label(text: str = "", role: str = "") -> QLabel:
    result = QLabel(text)
    result.setTextFormat(Qt.TextFormat.PlainText)
    result.setObjectName(role)
    if role in ("driverSection", "driverHeader"):
        result.setFont(title_font())
    return result


def combo(name: str, choices: list[str]) -> Dropdown:
    box = Dropdown()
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


class Drawing(QWidget):
    """Illustrative circular example. Dimension captions use the current draft."""

    def __init__(self, lines: dict[str, QLineEdit]) -> None:
        super().__init__()
        self.lines = lines
        self.setMinimumHeight(232)
        self.setAccessibleName("Illustrative mounting dimensions")

    def paintEvent(self, event: QPaintEvent) -> None:
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            color = self.palette().windowText().color()
            p.setPen(QPen(color, 1.3))
            left = self.width() // 4
            right = self.width() * 3 // 4
            p.drawEllipse(left - 78, 20, 156, 156)
            p.setPen(QPen(color, 1, Qt.PenStyle.DashLine))
            p.drawEllipse(left - 56, 42, 112, 112)
            p.drawEllipse(left - 68, 30, 136, 136)
            p.setPen(QPen(color, 1))
            for x in (-48, 48):
                for y in (-48, 48):
                    p.drawEllipse(left + x - 3, 95 + y, 6, 6)

            def caption(x: int, y: int, text: str) -> None:
                clean = p.fontMetrics().elidedText(
                    text, Qt.TextElideMode.ElideRight, 144
                )
                p.drawText(x - 76, y, 152, 22, Qt.AlignmentFlag.AlignCenter, clean)

            for radius, y, key in ((78, 91, "diameter_m"), (50, 121, "cutout_m")):
                p.drawLine(left - radius, y, left + radius, y)
                for x in (left - radius, left + radius):
                    p.drawLine(x, y - 4, x, y + 4)
                caption(left, y - 22, "Ø " + (self.lines[key].text() or "—"))
            p.drawRect(right - 75, 25, 130, 10)
            p.drawLine(right - 68, 35, right - 40, 114)
            p.drawLine(right + 48, 35, right + 20, 114)
            p.drawRect(right - 40, 114, 60, 44)
            p.drawLine(right + 68, 25, right + 68, 158)
            for y in (25, 158):
                p.drawLine(right + 60, y, right + 76, y)
            caption(right - 10, 74, self.lines["depth_m"].text() or "—")
            caption(left, 188, "Front · mm")
            caption(right, 188, "Side · mm")


class Form(QWidget):
    """Keep edits across tabs until a save or explicit discard."""

    edited = Signal()
    image_changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.lines: dict[str, QLineEdit] = {}
        self.photo: bytes | None = None
        self.loading = False
        self.general, g = scrolling()
        info = self._section(g, "Driver Information")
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
        source = self._section(g, "Source")
        self.origin = combo("TSP origin", list(Origin))
        self._pair(source, 0, "TSP origin", self.origin)
        self._field(source, 1, "datasheet", "Datasheet")
        self._field(source, 2, "remarks", "Source remarks", wide=True)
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
        m.addWidget(label("Mounting Reference", "driverSection"))
        drawing = Drawing(self.lines)
        m.addWidget(drawing)
        for f in MECHANICAL:
            self.lines[f.key].textChanged.connect(drawing.update)
        hint = label(
            "Circular example only · Not to scale or for "
            "manufacturing. Leave inapplicable dimensions blank.",
            "driverHint",
        )
        hint.setWordWrap(True)
        m.addWidget(hint)
        m.addStretch()
        self.details = QWidget()
        dl = QVBoxLayout(self.details)
        dl.setContentsMargins(0, 0, 0, 0)
        self.toggle = QPushButton("Measurement Details")
        dl.addWidget(self.toggle)
        self.content = QWidget()
        dl.addWidget(self.content)
        self._collapse(self.toggle, self.content)
        self.groups: list[QWidget] = []
        self.setups: list[Dropdown] = []
        self.sources: list[Dropdown] = []
        groups = QVBoxLayout(self.content)
        groups.setContentsMargins(0, 0, 0, 0)
        for key in DATASETS:
            page = QWidget()
            self.groups.append(page)
            groups.addWidget(page)
            grid = QGridLayout(page)
            setup = combo("Measurement setup", list(Setup))
            self.setups.append(setup)
            self._pair(grid, 0, "Setup", setup)
            source_box = combo("Measurement source", list(Source))
            self.sources.append(source_box)
            self._pair(grid, 1, "Data source", source_box)
            for i, f in enumerate(GEOMETRY, 2):
                self._number(grid, i, f, key)
            self._field(grid, 7, key + "axis", "Mic / axis")
            self._field(grid, 8, key + "notes", "Source notes", wide=True)
            help_text = label(
                "Descriptive only · Front view, origin at top left. "
                "X right, Y down. No automatic corrections.",
                "driverHint",
            )
            help_text.setWordWrap(True)
            grid.addWidget(help_text, 5, 0, 1, 6)
        self.dataset(0)

    def dataset(self, index: int) -> None:
        self.details.setVisible(0 <= index < len(DATASETS))
        for i, page in enumerate(self.groups):
            page.setVisible(i == index)

    def _collapse(self, toggle: QPushButton, target: QWidget) -> None:
        target.hide()
        toggle.setCheckable(True)
        toggle.toggled.connect(target.setVisible)
        toggle.toggled.connect(self._arrows)

    def apply_theme(self, theme: Theme) -> None:
        self.theme = theme
        for button in (self.notes_toggle, self.toggle):
            button.setStyleSheet(
                f"QPushButton {{text-align:left;background:{theme.header};"
                " padding:5px;}"
            )
        self._arrows()

    def _arrows(self) -> None:
        for button in (self.notes_toggle, self.toggle):
            button.setIcon(
                symbol("down" if button.isChecked() else "right", self.theme)
            )

    def _section(self, layout: QVBoxLayout, title: str) -> QGridLayout:
        layout.addWidget(label(title, "driverSection"))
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
        r, c = divmod(i, 2)
        name = label(f.label)
        name.setBuddy(line)
        grid.addWidget(name, r, c * 3)
        grid.addWidget(line, r, c * 3 + 1)
        grid.addWidget(label(f.unit, "driverUnit"), r, c * 3 + 2)

    def _numbers(
        self, layout: QVBoxLayout, title: str, fields: tuple[NumericField, ...]
    ) -> None:
        grid = self._section(layout, title)
        for i, f in enumerate(fields):
            self._number(grid, i, f)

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

    def load(self, d: DriverDefinition) -> None:
        self.loading = True
        s = d.specifications
        self.photo = s.photo
        self.remove.setEnabled(self.photo is not None)
        category = d.classification or "Unclassified"
        if self.category.count() > len(FILES):
            self.category.removeItem(len(FILES))
        if self.category.findText(category) < 0:
            self.category.addItem(category)
        self.category.setCurrentText(category)
        self.notes.setPlainText(d.notes or "")
        self.origin.setCurrentText(s.origin.value)
        for key in ("manufacturer", "model", "datasheet", "remarks"):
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
            for f in GEOMETRY:
                self.lines[key + f.key].setText(f.display(getattr(details, f.key)))
            for name in ("notes", "axis"):
                self.lines[key + name].setText(getattr(details, name))
        self.loading = False

    def _parse(
        self, fields: tuple[NumericField, ...], prefix: str = ""
    ) -> dict[str, Any]:
        values: dict[str, Any] = {}
        for f in fields:
            try:
                n = f.parse(self.lines[prefix + f.key].text())
                if f.key == "holes" and n is not None:
                    if not n.is_integer():
                        raise ValueError("Enter a whole number.")
                    values[f.key] = int(n)
                else:
                    values[f.key] = n
            except ValueError as exc:
                raise ValueError(f"{prefix} {f.label} · {exc}") from exc
        return values

    def read(self, d: DriverDefinition) -> DriverDefinition:
        ts = self._parse(PARAMETERS)
        spec = self._parse((NOMINAL, *LIMITS[:2], LIMITS[-1], *MECHANICAL))
        for i, key in enumerate(DATASETS):
            spec[key] = MeasurementDetails(
                setup=Setup(self.setups[i].currentText()),
                source=Source(self.sources[i].currentText()),
                axis=self.lines[key + "axis"].text(),
                notes=self.lines[key + "notes"].text(),
                **self._parse(GEOMETRY, key),
            )
        s = replace(
            d.specifications,
            photo=self.photo,
            origin=Origin(self.origin.currentText()),
            datasheet=self.lines["datasheet"].text(),
            remarks=self.lines["remarks"].text(),
            **spec,
        )
        return replace(
            d,
            manufacturer=self.lines["manufacturer"].text() or None,
            model=self.lines["model"].text() or None,
            classification=self.category.currentText()
            if self.category.currentIndex()
            else None,
            notes=self.notes.toPlainText() or None,
            specifications=s,
            thiele_small=ThieleSmallParameters(**ts)
            if any(v is not None for v in ts.values())
            else None,
        )
