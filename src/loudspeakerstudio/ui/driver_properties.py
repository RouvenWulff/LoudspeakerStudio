"""Scrollable editor for the selected project driver."""

from functools import partial
from html import escape
from uuid import UUID

from PySide6.QtCore import QEvent, QObject, QSignalBlocker, Qt, Signal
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
    NumericField,
    display_fields,
)
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import ProjectDriver
from loudspeakerstudio.models.drivers import PASSIVE_RADIATOR, is_radiator

from .appearance import DARK, Theme, header_height, symbol, title_font
from .dropdown import Dropdown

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

    def __init__(self, session: ProjectSession) -> None:
        super().__init__()
        self.session = session
        self._theme = DARK
        self.driver_id: UUID | None = None
        self._shown: dict[str, str] = {}
        self.notes = QPlainTextEdit()
        self.fields: dict[str, QLineEdit] = {}
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(12, 8, 12, 12)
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
            grid.setHorizontalSpacing(7)
            grid.setVerticalSpacing(4)
            grid.setColumnStretch(1, 1)
            layout.addLayout(grid)
            return grid

        info = section("Driver Information")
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
        self._parameters = (*PARAMETERS, NOMINAL, RATED)
        self._cells = [self._numeric(field) for field in self._parameters]
        self._arrange(1)
        mechanical = section("Mechanical")
        for row, field in enumerate(RADIATOR_SPECS):
            for column, widget in enumerate(self._numeric(field)):
                if field.key not in ("xmech_m", "displacement_m3"):
                    self._mechanical.append(widget)
                mechanical.addWidget(widget, row, column)
        settings = section("Project Adjustments", self._settings)
        for row, field in enumerate(ADJUSTMENTS):
            for column, widget in enumerate(self._numeric(field)):
                self._settings.append(widget)
                settings.addWidget(widget, row, column)
        self._visibility(False)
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
        layout.addStretch()
        self._show_notes(True)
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
        line.setMinimumWidth(64)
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
        line.setAlignment(Qt.AlignmentFlag.AlignRight)
        unit = QLabel(field.unit)
        unit.setObjectName("driverUnit")
        return QLabel(field.label), line, unit

    def _visibility(self, passive: bool) -> None:
        self._passive = passive
        for widget in self._settings:
            widget.setVisible(not passive)
        for widget in self._mechanical:
            widget.setVisible(passive)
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
            for control in cell:
                control.setVisible(visible)
            if not visible:
                continue
            row, column = divmod(index, columns)
            index += 1
            cell[0].setContentsMargins(_COLUMN_GAP if column else 0, 0, 0, 0)
            for offset, widget in enumerate(cell):
                self._grid.addWidget(widget, row, 3 * column + offset)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        # Reflow whole label/value/unit groups without rebuilding the editors.
        pair = self.fontMetrics().horizontalAdvance("Xmax  mm/N") + 96
        self._arrange(
            2 if self.viewport().width() >= 2 * pair + 24 + _COLUMN_GAP else 1
        )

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
                for before, control, after in (
                    (self.fields["model"], self.classification, self.fields["fs_hz"]),
                    (
                        self.fields[
                            "displacement_m3" if self._passive else "target_distance_m"
                        ],
                        self.notes_toggle,
                        self.notes,
                    ),
                ):
                    if watched is (after if backwards else before):
                        control.setFocus(
                            Qt.FocusReason.BacktabFocusReason
                            if backwards
                            else Qt.FocusReason.TabFocusReason
                        )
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
                if watched is not self.notes:
                    return False
                self._set("notes", self._shown["notes"])
                return True
        if watched is self.notes:
            if event.type() == QEvent.Type.FocusIn:
                # The scroll area's default focus handling reveals only the caret.
                self.ensureVisible(self.notes.x(), self.notes.geometry().bottom(), 0, 6)
            elif event.type() == QEvent.Type.FocusOut and self.notes_toggle.isChecked():
                self._finish_field("notes")
        return super().eventFilter(watched, event)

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
        for key in (*self.fields, "classification", "notes"):
            self._set(key, values.get(key, ""))
        self.driver_id = driver.driver_id if driver else None
        self.verticalScrollBar().setValue(0)

    def finish(self) -> None:
        """Finish all drafts, including folded notes, before changing context."""
        for key in self._shown:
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
            self.session.edit_driver_field(driver_id, key, text)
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
            current = self.session.project.get_driver(driver_id)
            self._set(key, display_fields(current)[key])
            self.edited.emit()
