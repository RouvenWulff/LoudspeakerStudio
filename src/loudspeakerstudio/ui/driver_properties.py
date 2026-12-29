"""Scrollable editor for the selected project driver."""

from decimal import Decimal
from functools import partial
from html import escape
from uuid import UUID

from PySide6.QtCore import QEvent, QObject, QSignalBlocker, Qt, QTimer, Signal
from PySide6.QtGui import QKeyEvent, QResizeEvent
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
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
    ADJUSTMENTS,
    ELECTRICAL,
    INFORMATION,
    NOMINAL,
    PARAMETERS,
    RADIATOR_SPECS,
    RATED,
    RECTANGLE,
    NumericField,
    display_fields,
)
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import ProjectDriver
from loudspeakerstudio.models.drivers import PASSIVE_RADIATOR, is_radiator

from .appearance import DARK, Theme, header_height, symbol, title_font
from .dropdown import Dropdown
from .enclosure_form import detail, number, section_toggle

_CLASSIFICATIONS = (
    "Tweeter",
    "Midrange",
    "Midwoofer",
    "Woofer",
    "Subwoofer",
    "Full Range",
    "Coaxial",
    PASSIVE_RADIATOR,
)
_COLUMN_GAP = 12


class DriverProperties(QScrollArea):
    """Keep edits bound to the displayed UUID until the editing boundary."""

    edited = Signal()
    rejected = Signal(str)

    def __init__(self, session: ProjectSession, *, enclosure: bool = False) -> None:
        super().__init__()
        self.session = session
        self._theme = DARK
        self.driver_id: UUID | None = None
        self.committing = False
        self._shown: dict[str, str] = {}
        self.enclosure = enclosure
        if not enclosure:
            self.notes = QPlainTextEdit()
        self.fields: dict[str, QLineEdit] = {}
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        body = QWidget()
        layout = QVBoxLayout(body)
        margin = 8 if enclosure else 12
        layout.setContentsMargins(margin, 8, margin, 12)
        layout.setSpacing(6)

        self._settings: list[QWidget] = []
        self._mechanical: list[QWidget] = []

        def section(title: str, group: list[QWidget] | None = None) -> QGridLayout:
            heading = QLabel(title)
            heading.setObjectName("driverSection")
            heading.setFont(title_font())
            heading.setWordWrap(True)
            layout.addWidget(heading)
            if group is not None:
                group.append(heading)
            grid = QGridLayout()
            grid.setHorizontalSpacing(5 if enclosure else 7)
            grid.setVerticalSpacing(4)
            grid.setColumnStretch(1, 1)
            layout.addLayout(grid)
            return grid

        info = section("Driver Parameters" if enclosure else "Driver Information")
        for row, (key, label) in enumerate(INFORMATION.items()):
            info.addWidget(QLabel(label), row, 0)
            if key == "classification":
                self.classification = self._classification(label)
                info.addWidget(self.classification, row, 1)
            else:
                info.addWidget(self._line(key, label), row, 1)

        self._grid = section("Thiele-Small Parameters")
        self._passive = False
        self._columns = 0
        advanced_keys = {
            "z1k_ohm",
            "z10k_ohm",
            "mms_kg",
            "cms_m_per_n",
            "rms_kg_per_s",
            "bl_n_per_a",
        }
        basic = (
            tuple(f for f in PARAMETERS if f.key not in advanced_keys | {"xmax_m"})
            if enclosure
            else PARAMETERS
        )
        self._parameters = (*basic, NOMINAL, RATED)
        self._cells = [self._numeric(field) for field in self._parameters]
        self._arrange(1)
        mechanics: tuple[NumericField, ...] = RADIATOR_SPECS
        numeric_grids = [self._grid]
        if enclosure:
            advanced = section("Advanced Parameters")
            numeric_grids.append(advanced)
            for row, field in enumerate(
                f for f in PARAMETERS if f.key in advanced_keys
            ):
                for column, widget in enumerate(self._numeric(field)):
                    advanced.addWidget(widget, row, column)
            xmax = next(f for f in PARAMETERS if f.key == "xmax_m")
            mechanics = (xmax, *RADIATOR_SPECS)
        mechanical = section("Mechanical")
        if not enclosure:
            self.mounting = section_toggle("Mounting dimensions")
            self.rectangle = section_toggle("Rectangular frame or cutout")
            for button in (self.mounting, self.rectangle):
                button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
                button.installEventFilter(self)
            self.mounting.toggled.connect(self.show_mounting)
            self.rectangle_panel = QWidget()
            self.rectangle_panel.hide()
            self.rectangle.toggled.connect(self.rectangle_panel.setVisible)
            self.rectangle.setToolTip(
                "Project dimensions. Clear the corresponding diameter first."
            )
        for row, field in enumerate(mechanics):
            for column, widget in enumerate(self._numeric(field)):
                if not enclosure and field.key not in ("xmech_m", "displacement_m3"):
                    self._mechanical.append(widget)
                mechanical.addWidget(widget, row, column)
        if not enclosure:
            layout.insertWidget(layout.count() - 1, self.mounting)
            layout.addWidget(self.rectangle)
            layout.addWidget(self.rectangle_panel)
            rectgrid = QGridLayout(self.rectangle_panel)
            rectgrid.setContentsMargins(0, 0, 0, 0)
            for n, entry in enumerate(RECTANGLE):
                for col, control in enumerate(self._numeric(entry)):
                    rectgrid.addWidget(control, n, col)
        if enclosure:
            numeric_grids.append(mechanical)
            for column in (0, 2):
                width = max(
                    self.fontMetrics().horizontalAdvance(
                        field.label if column == 0 else field.unit
                    )
                    for field in (*PARAMETERS, NOMINAL, RATED, *RADIATOR_SPECS)
                )
                for grid in numeric_grids:
                    grid.setColumnMinimumWidth(column, width)
        else:
            settings = section("Project Adjustments", self._settings)
            for row, field in enumerate(ADJUSTMENTS):
                for column, widget in enumerate(self._numeric(field)):
                    self._settings.append(widget)
                    settings.addWidget(widget, row, column)
            distance = self.fields["target_distance_m"]
            distance.setToolTip(
                "Optional target across versions. Original distances stay unchanged."
            )
            self.notes_toggle = QPushButton("Notes")
            self.notes_toggle.setAccessibleName("Notes")
            self.notes_toggle.setCheckable(True)
            self.notes_toggle.setChecked(True)
            self.notes_toggle.setFixedHeight(header_height())
            self.notes_toggle.setFont(title_font())
            # A click must not finish an in-progress edit before the section folds.
            self.notes_toggle.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            self.notes_toggle.installEventFilter(self)
            self.notes_toggle.toggled.connect(self._show_notes)
            layout.addWidget(self.notes_toggle)
            self.notes.setAccessibleName("Notes")
            self.notes.setTabChangesFocus(True)
            self.notes.setFixedHeight(5 * self.notes.fontMetrics().lineSpacing() + 16)
            self.notes.installEventFilter(self)
            layout.addWidget(self.notes)
            self._show_notes(True)
        layout.addStretch()
        self._visibility(False)
        self.setWidget(body)
        self.setMinimumWidth(
            max(
                210,
                body.minimumSizeHint().width()
                + self.verticalScrollBar().sizeHint().width(),
            )
        )

    def _line(self, key: str, label: str) -> QLineEdit:
        line = QLineEdit()
        line.setAccessibleName(label)
        line.setMinimumHeight(header_height())
        line.setMinimumWidth(56 if self.enclosure else 64)
        line.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        line.setMaxLength(2**31 - 1)
        line.installEventFilter(self)
        line.editingFinished.connect(partial(self._finish_field, key))
        self.fields[key] = line
        return line

    def _classification(self, label: str) -> QComboBox:
        combo = Dropdown(fit_choices=True)
        combo.setAccessibleName(label)
        combo.addItems(_CLASSIFICATIONS)
        combo.addItem("Clear classification")
        combo.setCurrentIndex(-1)
        combo.setMinimumHeight(header_height())
        combo.setMinimumWidth(84)
        combo.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        combo.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        combo.installEventFilter(self)
        combo.activated.connect(self._choose_classification)
        return combo

    def _choose_classification(self, index: int) -> None:
        if index == len(_CLASSIFICATIONS):
            self.classification.setCurrentIndex(-1)
        self._finish_field("classification")

    def _show_notes(self, expanded: bool) -> None:
        self.notes_toggle.setIcon(symbol("down" if expanded else "right", self._theme))
        self.notes_toggle.setToolTip("Collapse notes" if expanded else "Expand notes")
        if not expanded and self.notes.hasFocus():
            self.notes_toggle.setFocus()
        self.notes.setVisible(expanded)

    def apply_theme(self, theme: Theme) -> None:
        """Match the collapsible header and selector to the workspace."""
        self._theme = theme
        if self.enclosure:
            return
        self.notes_toggle.setIcon(
            symbol("down" if self.notes_toggle.isChecked() else "right", theme)
        )
        self.notes_toggle.setStyleSheet(
            f"QPushButton {{text-align: left; background: {theme.header};"
            f"color: {theme.text}; padding-left: 6px; border: 1px solid transparent;"
            f"border-bottom-color: {theme.border};}}"
            f"QPushButton:hover {{background: {theme.hover};}}"
            f"QPushButton:pressed {{background: {theme.border};}}"
            f"QPushButton:focus {{border-color: {theme.accent};}}"
            f"QPushButton:focus:hover {{border-color: {theme.accent_hover};}}"
        )

    def _numeric(self, field: NumericField) -> tuple[QLabel, QLineEdit, QLabel]:
        line = self._line(field.key, f"{field.label} {field.unit}".strip())
        if field.tooltip:
            line.setToolTip(field.tooltip)
        line.setAlignment(Qt.AlignmentFlag.AlignRight)
        unit = QLabel(field.unit)
        unit.setObjectName("driverUnit")
        return QLabel(field.label), line, unit

    def show_mounting(self, enabled: bool) -> None:
        for widget in self._mechanical:
            widget.setVisible(enabled)
        self.rectangle.setVisible(enabled)
        self.rectangle_panel.setVisible(enabled and self.rectangle.isChecked())

    def _visibility(self, passive: bool) -> None:
        self._passive = passive
        for widget in self._settings:
            widget.setVisible(not passive)
        if not self.enclosure:
            self.show_mounting(passive or self.mounting.isChecked())
        columns, self._columns = self._columns, 0
        self._arrange(columns)

    def _arrange(self, columns: int) -> None:
        if columns == self._columns:
            return
        self._columns = columns
        self._grid.setColumnStretch(4, int(columns == 2))
        index = 0
        for field, cell in zip(self._parameters, self._cells, strict=True):
            visible = not self._passive or field.key not in ELECTRICAL
            if not visible:
                for control in cell:
                    control.hide()
                continue
            row, column = divmod(index, columns)
            index += 1
            cell[0].setContentsMargins(_COLUMN_GAP if column else 0, 0, 0, 0)
            for offset, widget in enumerate(cell):
                # The grid must adopt new controls before they can be shown.
                # A parentless editor would briefly create a native window.
                self._grid.addWidget(widget, row, 3 * column + offset)
                widget.show()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        # Reflow whole label/value/unit groups without rebuilding the editors.
        self._arrange(2)
        # Measure actual translated labels and units, including nominal impedance.
        if self._grid.minimumSize().width() + 24 > self.viewport().width():
            self._arrange(1)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.Wheel and watched is self.classification:
            # Scroll the properties panel without selecting a classification.
            event.ignore()
            return True
        if isinstance(event, QKeyEvent) and event.type() == QEvent.Type.KeyPress:
            key_code = event.key()
            if key_code in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab) and not (
                event.modifiers() & ~Qt.KeyboardModifier.ShiftModifier
            ):
                # Native text-only traversal skips buttons and non-editable combos.
                backwards = key_code == Qt.Key.Key_Backtab or bool(
                    event.modifiers() & Qt.KeyboardModifier.ShiftModifier
                )
                # Match the displayed order, including folded sections and
                # layouts that move existing fields into a second column.
                fields: list[QWidget] = list(self.fields.values())
                fields.insert(fields.index(self.fields["fs_hz"]), self.classification)
                if not self.enclosure:
                    fields.insert(fields.index(self.fields["xmech_m"]), self.mounting)
                    fields.insert(
                        fields.index(self.fields["frame_width"]), self.rectangle
                    )
                    fields.extend((self.notes_toggle, self.notes))
                visible = [field for field in fields if field.isVisibleTo(self)]
                if backwards:
                    visible.reverse()
                for current, following in zip(visible, visible[1:]):
                    if watched is current:
                        following.setFocus(
                            Qt.FocusReason.BacktabFocusReason
                            if backwards
                            else Qt.FocusReason.TabFocusReason
                        )
                        # Explicit focus traversal bypasses QScrollArea's
                        # focusNextPrevChild. Notes reveal their full text
                        # area separately on FocusIn.
                        if self.enclosure or following is not self.notes:
                            self.ensureWidgetVisible(following, 0, 6)
                            if not self.enclosure and watched in (
                                self.mounting,
                                self.rectangle,
                            ):
                                # A just-expanded row can still have its
                                # collapsed geometry until Qt lays it out.
                                QTimer.singleShot(0, self, self._reveal_focus)
                        return True
            if watched is self.classification:
                if key_code in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
                    self.classification.setCurrentIndex(-1)
                    self._finish_field("classification")
                    return True
                if event.text().isprintable() and event.text().strip():
                    # Closed-list typeahead must not silently commit a prefix.
                    return True
            if key_code == Qt.Key.Key_Escape and self.driver_id is not None:
                for key, line in self.fields.items():
                    if watched is line:
                        self._set(key, self._shown[key])
                        return True
                if self.enclosure or watched is not self.notes:
                    return False
                self._set("notes", self._shown["notes"])
                return True
        if not self.enclosure and watched is self.notes:
            if event.type() == QEvent.Type.FocusIn:
                # The scroll area's default focus handling reveals only the caret.
                self.ensureVisible(self.notes.x(), self.notes.geometry().bottom(), 0, 6)
            elif event.type() == QEvent.Type.FocusOut and self.notes_toggle.isChecked():
                self._finish_field("notes")
        return super().eventFilter(watched, event)

    def _reveal_focus(self) -> None:
        field = self.focusWidget()
        if field and field.hasFocus() and self.isAncestorOf(field):
            self.ensureWidgetVisible(field, 0, 6)

    def _text(self, key: str) -> str:
        if key == "classification":
            return self.classification.currentText()
        return self.notes.toPlainText() if key == "notes" else self.fields[key].text()

    def _set(self, key: str, text: str) -> None:
        if key == "notes":
            self.notes.setPlainText(text)
        elif key == "classification":
            combo = self.classification
            with QSignalBlocker(combo):
                # Only expose a legacy value on the driver that owns it.
                if combo.count() > len(_CLASSIFICATIONS) + 1:
                    combo.removeItem(combo.count() - 1)
                if text and text not in _CLASSIFICATIONS:
                    combo.addItem(text)
                    combo.setCurrentIndex(combo.count() - 1)
                else:
                    combo.setCurrentIndex(combo.findText(text))
                combo.setToolTip(f"<p>{escape(text)}</p>" if text else "")
            self._visibility(is_radiator(text))
        else:
            if self.enclosure and key not in INFORMATION:
                value = Decimal(text) if text else None
                if key not in ("z1k_ohm", "z10k_ohm"):
                    self.fields[key].setToolTip(
                        detail(value) if value is not None else ""
                    )
                if value is not None:
                    text = (
                        number(value, 2)
                        if key in ("nominal_ohm", "displacement_m3")
                        else detail(value)
                    )
            self.fields[key].setText(text)
            self.fields[key].setCursorPosition(0)
        # Qt can normalize line endings in the notes editor.
        self._shown[key] = self._text(key)

    def show_driver(self, driver: ProjectDriver | None) -> None:
        """Replace all displayed values together after finishing the old edit."""
        self.driver_id = None
        self.classification.hidePopup()
        self._shown.clear()
        values = display_fields(driver) if driver else {}
        keys = [*self.fields, "classification"]
        if not self.enclosure:
            keys.append("notes")
        for key in keys:
            self._set(key, values.get(key, ""))
        self.driver_id = driver.driver_id if driver else None
        if not self.enclosure and driver:
            self.rectangle.setChecked(driver.frame.rectangular or driver.frame.slot)
            self.mounting.setChecked(
                driver.definition.passive or self.rectangle.isChecked()
            )
            self.show_mounting(self.mounting.isChecked())
        self.verticalScrollBar().setValue(0)

    def finish(self) -> None:
        """Finish all drafts, including folded notes, before changing context."""
        for key in tuple(self._shown):
            self._finish_field(key)

    def _finish_field(self, key: str) -> None:
        """Only the field leaving focus may complete its own edit."""
        driver_id = self.driver_id
        if driver_id is None:
            return
        previous = self._shown[key]
        text = self._text(key)
        if text == previous:
            return
        try:
            self.committing = True
            try:
                self.session.edit_driver_field(driver_id, key, text)
            finally:
                self.committing = False
        except ValueError as error:
            self._set(key, previous)
            if key == "classification":
                QMessageBox.warning(self, "Classification unchanged", str(error))
            label = (
                self.fields[key].accessibleName()
                if key in self.fields
                else key.capitalize()
            )
            reason = str(error).removeprefix(f"{key} ").rstrip(".")
            self.rejected.emit(f"{label} — {reason}. Previous value restored.")
        else:
            if self.driver_id != driver_id:
                return
            current = self.session.project.get_driver(driver_id)
            self._set(key, display_fields(current)[key])
            self.edited.emit()
