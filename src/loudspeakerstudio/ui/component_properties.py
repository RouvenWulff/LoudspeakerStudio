"""Selection-bound editing of one schematic component."""

from collections.abc import Callable
from uuid import UUID

from PySide6.QtCore import QEvent, QLocale, QObject, QSettings, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QGridLayout,
    QLabel,
    QLineEdit,
    QSizePolicy,
    QToolButton,
    QWidget,
)

from loudspeakerstudio import models as m
from loudspeakerstudio.application import component_fields as fields
from loudspeakerstudio.application.driver_fields import NumericField
from loudspeakerstudio.application.session import ProjectSession

from .appearance import Theme
from .driver_assignment import Choice
from .schematic import SchematicCanvas

_PREFERENCE = "schematic/preferredSeries"
_PRESETS = (1, 2, 5, 10, 20)


def _display(field: NumericField, part: m.Component) -> str:
    value = field.display(getattr(part, field.key))
    separator = QLocale.system().decimalPoint()
    return value.replace(".", ",") if separator == "," else value


class ComponentProperties(QWidget):
    """Keep edits local until Return or focus loss, and discard them on Escape."""

    def __init__(
        self, canvas: SchematicCanvas, session: ProjectSession, settings: QSettings
    ) -> None:
        super().__init__()
        self.canvas = canvas
        self.session = session
        self.owner: UUID | None = None
        self.version: UUID | None = None
        self.summary = QLabel("No component selected")
        self.summary.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.summary.setTextFormat(Qt.TextFormat.PlainText)
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(10, 6, 10, 6)
        self.grid.setHorizontalSpacing(6)
        self.grid.setVerticalSpacing(4)
        self.grid.setColumnStretch(1, 1)
        self.grid.addWidget(self.summary, 0, 0, 6, 5)
        self.grid.setRowStretch(5, 1)
        self.rows: dict[QWidget, QLabel] = {}
        self.keys: dict[QLineEdit, str] = {}
        self.reference = self._entry("Designation", 0)
        self.series = Choice("Preferred series")
        self.series.addItems(list(fields.SERIES))
        self.series.setToolTip("Preferred values for wheel and arrow steps")
        self.series.setFixedWidth(
            self.series.fontMetrics().horizontalAdvance("E24") + 38
        )
        self.grid.addWidget(self.series, 0, 2, 1, 3, Qt.AlignmentFlag.AlignRight)
        preferred = str(settings.value(_PREFERENCE, "E12"))
        self.series.setCurrentText(preferred if preferred in fields.SERIES else "E12")
        canvas.view.series = self.series.currentText()

        def prefer(name: str) -> None:
            canvas.view.series = name
            settings.setValue(_PREFERENCE, name)

        self.series.currentTextChanged.connect(prefer)
        self.nominal = self._entry("Value", 1)
        self.loss = self._entry("Series resistance", 2)
        self.loss.setPlaceholderText("Unset")
        self.loss.setToolTip(
            "Leave blank for unspecified resistance (assumed zero). "
            "Enter 0 for an explicit zero."
        )
        self.tolerance = Choice("Tolerance")
        self.tolerance.addItems(
            ["Not specified", *[f"±{n}%" for n in _PRESETS], "Custom"]
        )
        self._row(self.tolerance, "Tolerance", 3)
        self.tolerance.activated.connect(self._tolerance)
        self.custom = self._entry("Custom", 4)
        self.units = {
            editor: QLabel() for editor in (self.nominal, self.loss, self.custom)
        }
        for row, unit in zip((1, 2, 4), self.units.values(), strict=True):
            self.grid.addWidget(unit, row, 2)
        self.minus = self._button("−", -1, 3)
        self.plus = self._button("+", 1, 4)
        self.driver = Choice("Project driver")
        self._row(self.driver, "Driver", 1)
        self.driver.activated.connect(self._assign)
        self.polarity = Choice("Polarity")
        self.polarity.addItems(["Normal", "Inverted"])
        self._row(self.polarity, "Polarity", 2)
        self.polarity.activated.connect(self._polarity)
        canvas.selection.connect(self.show_selection)
        self.show_selection(self.summary.text())

    def _button(self, label: str, step: int, column: int) -> QToolButton:
        button = QToolButton()
        button.setText(label)
        button.setAccessibleName("Increase value" if step > 0 else "Decrease value")
        button.setToolTip(button.accessibleName())
        button.setFixedSize(
            button.fontMetrics().height() + 6, button.fontMetrics().height() + 6
        )
        button.clicked.connect(lambda: self.canvas.view.step_selected(step))
        self.grid.addWidget(button, 1, column)
        return button

    def _row(self, widget: QWidget, label: str, row: int) -> None:
        title = QLabel(label)
        title.setBuddy(widget)
        self.rows[widget] = title
        self.grid.addWidget(title, row, 0)
        self.grid.addWidget(
            widget, row, 1, 1, 1 if isinstance(widget, QLineEdit) else 4
        )

    def _entry(self, label: str, row: int) -> QLineEdit:
        editor = QLineEdit()
        editor.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        editor.installEventFilter(self)
        editor.editingFinished.connect(lambda: self._commit(editor))
        self._row(editor, label, row)
        return editor

    def text(self) -> str:
        """Return the selection description even while the form is visible."""
        return self.summary.text()

    def _visible(self, widget: QWidget, show: bool) -> None:
        self.rows[widget].setVisible(show)
        widget.setVisible(show)
        if isinstance(widget, QLineEdit) and widget in self.units:
            self.units[widget].setVisible(show)

    def _value(self, editor: QLineEdit, field: NumericField, part: m.Component) -> None:
        self.keys[editor] = field.key
        editor.setText(_display(field, part))
        self.rows[editor].setText(field.label if editor != self.custom else "Custom")
        editor.setAccessibleName(f"{field.label} ({field.unit})")
        self.units[editor].setText(field.unit)

    def show_selection(self, summary: str) -> None:
        """Rebind after a scene rebuild, including after a version switch."""
        self.summary.setText(summary)
        view = self.canvas.view
        selected = view.selected()
        project = self.session.project
        version = project.active_version
        part = next(
            (
                p
                for p in version.circuit.components
                if len(selected) == 1 and not view.wires and p.component_id in selected
            ),
            None,
        )
        self.owner = part.component_id if part else None
        self.version = version.version_id
        self.keys.clear()
        visible: list[QWidget] = []
        self.summary.setVisible(part is None)
        passive = isinstance(part, fields.PASSIVES)
        self.series.setVisible(passive)
        self.minus.setVisible(passive)
        self.plus.setVisible(passive)
        if part is not None:
            if not isinstance(part, m.ACVoltageSource):
                self.keys[self.reference] = "reference"
                self.reference.setText(part.reference)
                visible.append(self.reference)
            for editor, field in zip(
                (self.nominal, self.loss),
                fields.FIELDS.get(type(part), ()),
                strict=False,
            ):
                self._value(editor, field, part)
                visible.append(editor)
            if isinstance(part, fields.PASSIVES):
                percent = part.tolerance_percent
                index = (
                    0
                    if percent is None
                    else next(
                        (i for i, n in enumerate(_PRESETS, 1) if percent == n),
                        len(_PRESETS) + 1,
                    )
                )
                self.tolerance.setCurrentIndex(index)
                visible.append(self.tolerance)
                self._value(self.custom, fields.TOLERANCE, part)
                if index > len(_PRESETS):
                    visible.append(self.custom)
            if isinstance(part, m.DriverElement):
                self.driver.drivers(project, part.driver_id)
                inverted = version.element_polarity(part) is m.Polarity.INVERTED
                self.polarity.setCurrentIndex(int(inverted))
                visible.extend((self.driver, self.polarity))
        for widget in self.rows:
            self._visible(widget, widget in visible)

    def _apply(self, change: Callable[[UUID], None]) -> None:
        if (
            self.owner is None
            or self.version != self.session.project.active_version.version_id
        ):
            return
        before = self.session.project
        try:
            change(self.owner)
        except ValueError as exc:
            self.canvas.view.rejected.emit(str(exc))
        if before is self.session.project:
            self.show_selection(self.text())

    def _commit(self, editor: QLineEdit) -> None:
        if editor not in self.keys or not editor.isModified():
            return
        editor.setModified(False)
        text = editor.text()
        key = self.keys[editor]
        if editor == self.custom and not text.strip():
            self.show_selection(self.text())
            return
        self._apply(lambda owner: self.session.edit_component(owner, key, text))

    def finish(self) -> None:
        """Finish a pending field before saving from a menu or shortcut."""
        for editor in tuple(self.keys):
            self._commit(editor)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if (
            isinstance(watched, QLineEdit)
            and isinstance(event, QKeyEvent)
            and event.type() == QEvent.Type.KeyPress
        ):
            if event.key() == Qt.Key.Key_Escape:
                self.show_selection(self.text())
                self.canvas.view.setFocus()
                return True
            if (
                watched == self.nominal
                and self.series.isVisible()
                and event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down)
                and not event.modifiers()
                and not watched.isModified()
            ):
                self.canvas.view.step_selected(
                    1 if event.key() == Qt.Key.Key_Up else -1
                )
                return True
        return super().eventFilter(watched, event)

    def _tolerance(self, index: int) -> None:
        if index > len(_PRESETS):
            self._visible(self.custom, True)
            self.custom.setFocus()
            self.custom.selectAll()
            return
        text = str(_PRESETS[index - 1]) if index else ""
        self._apply(
            lambda owner: self.session.edit_component(owner, fields.TOLERANCE.key, text)
        )

    def _assign(self, index: int) -> None:
        driver_id = self.driver.itemData(index)
        self._apply(lambda owner: self.session.assign_driver(owner, driver_id))

    def _polarity(self, index: int) -> None:
        polarity = m.Polarity.INVERTED if index else m.Polarity.NORMAL
        self._apply(lambda owner: self.session.set_component_polarity(owner, polarity))

    def apply_theme(self, theme: Theme) -> None:
        self.setAutoFillBackground(True)
        self.setStyleSheet(
            theme.button_style() + f"QLabel {{color: {theme.muted};}}"
            f"QLineEdit, QComboBox {{color: {theme.text};background: {theme.canvas};"
            f"border: 1px solid {theme.border};padding: 3px 4px;}}"
            f"QLineEdit:focus,QComboBox:focus {{border-color: {theme.accent};}}"
        )
