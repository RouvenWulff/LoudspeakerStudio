"""Local native parameter draft and direct project assignment picker."""

from dataclasses import replace
from decimal import Decimal
from html import escape
from uuid import UUID

from PySide6.QtCore import QSignalBlocker, QSize, Qt
from PySide6.QtGui import QFocusEvent, QIcon
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.application.driver_fields import (
    ELECTRICAL,
    MECHANICAL,
    NOMINAL,
    PARAMETERS,
    RATED,
    XMECH,
    NumericField,
    edit_field,
)
from loudspeakerstudio.application.library_fields import warnings
from loudspeakerstudio.models import DriverDefinition, Project, ProjectDriver
from loudspeakerstudio.models.derivations import suggestions
from loudspeakerstudio.models.drivers import PASSIVE_RADIATOR
from loudspeakerstudio.models.enclosure import Role

from .appearance import Theme, secondary_font
from .driver_assignment import Choice, driver_names
from .driver_images import FILES, picture
from .enclosure_form import SECTION_SPACING, collapsible_section, number


class _VolumeDraft(QLineEdit):
    """Keep the original Quick Entry text authoritative across focus changes."""

    def __init__(self) -> None:
        super().__init__()
        self.raw = ""
        self.valid = False
        self.textChanged.connect(self._remember)

    def _remember(self, text: str) -> None:
        self.raw = text

    def focusInEvent(self, event: QFocusEvent) -> None:
        with QSignalBlocker(self):
            self.setText(self.raw)
        super().focusInEvent(event)

    def focusOutEvent(self, event: QFocusEvent) -> None:
        super().focusOutEvent(event)
        if self.raw.strip() and self.valid:
            # The field has passed the normal numeric and domain validation.
            rounded = number(Decimal(self.raw.strip().replace(",", ".")), 2)
            if len(rounded) <= self.maxLength():
                with QSignalBlocker(self):
                    self.setText(rounded)


class ProjectPicker(QDialog):
    def __init__(self, parent: QWidget, project: Project, role: Role) -> None:
        super().__init__(parent)
        self.setWindowTitle("Add from Project")
        layout = QVBoxLayout(self)
        self.list = QListWidget()
        self.list.setAccessibleName(
            "Project drivers" if role == Role.DRIVER else "Project passive radiators"
        )
        self.list.setIconSize(QSize(40, 40))
        names = driver_names(project)
        self.selected: UUID | None = None
        for d in project.drivers:
            if project.chamber_role(d.driver_id) != role:
                continue
            definition = d.definition
            specs = definition.specifications
            label = " ".join(filter(None, (definition.manufacturer, definition.model)))
            info = definition.classification or "Unclassified"
            if role == Role.DRIVER and specs.nominal_ohm:
                info += f" · {number(specs.nominal_ohm, 2)} Ω"
            title = names[d.driver_id]
            if label and label != title:
                title += f" · {label}"
            item = QListWidgetItem(
                QIcon(
                    picture(
                        definition.classification,
                        specs.photo,
                        40,
                        self.devicePixelRatioF(),
                    )
                ),
                f"{title}\n{info}",
            )
            item.setData(Qt.ItemDataRole.UserRole, d.driver_id)
            item.setToolTip(escape(item.text()))
            self.list.addItem(item)
        self.list.itemClicked.connect(self._choose)
        self.list.itemActivated.connect(self._choose)
        layout.addWidget(self.list)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.resize(450, min(420, 100 + 52 * self.list.count()))

    def _choose(self, item: QListWidgetItem) -> None:
        self.selected = item.data(Qt.ItemDataRole.UserRole)
        self.accept()


class QuickEntry(QDialog):
    """Offer explicit adoption of independent suggestions, retaining their origin."""

    def __init__(self, parent: QWidget, role: Role, theme: Theme) -> None:
        super().__init__(parent)
        passive = role == Role.RADIATOR
        self.setWindowTitle(
            ("Passive Radiator" if passive else "Driver") + " Quick Entry"
        )
        self.theme = theme
        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        body = QWidget()
        form = QVBoxLayout(body)
        form.setSpacing(SECTION_SPACING)
        form.setContentsMargins(2, 2, 2, 2)
        scroll.setWidget(body)
        outer.addWidget(scroll)
        info = QHBoxLayout()
        form.addLayout(info)
        self.fields: dict[str, QLineEdit] = {}
        for name in ("Manufacturer", "Model"):
            edit = QLineEdit()
            edit.setAccessibleName(name)
            edit.setPlaceholderText(name + " (optional)")
            self.fields[name.lower()] = edit
            info.addWidget(edit)
        self.classification = Choice("Classification")
        if passive:
            self.classification.setParent(self)
            self.classification.addItem(PASSIVE_RADIATOR)
        else:
            row = QHBoxLayout()
            row.addWidget(QLabel("Classification"))
            self.classification.addItem("Unclassified")
            self.classification.addItems(
                [s for s in FILES if s and s != PASSIVE_RADIATOR]
            )
            row.addWidget(self.classification, 1)
            form.addLayout(row)
        self.classification.setVisible(not passive)
        basic: tuple[NumericField, ...] = (
            NOMINAL,
            *PARAMETERS[:8],
            PARAMETERS[-1],
            RATED,
        )
        advanced: tuple[NumericField, ...] = (*PARAMETERS[8:-1], XMECH, MECHANICAL[-1])
        if passive:
            basic = tuple(f for f in (*basic, *advanced) if f.key not in ELECTRICAL)
            advanced = ()
        self.numeric = {f.key: f for f in (*basic, *advanced)}
        for group in (basic, advanced):
            if not group:
                continue
            target = form
            if group is advanced:
                self.advanced, target = collapsible_section(form, "Advanced Parameters")
            grid = QGridLayout()
            target.addLayout(grid)
            for i, field in enumerate(group):
                r, col = divmod(i, 2)
                editor = _VolumeDraft() if field.unit == "l" else QLineEdit()
                editor.setMaxLength(64)
                editor.setMinimumWidth(100)
                editor.setAlignment(Qt.AlignmentFlag.AlignRight)
                editor.setAccessibleName(field.label)
                label = QLabel(field.label)
                label.setBuddy(editor)
                label.setContentsMargins(12 if col else 0, 0, 0, 0)
                unit = QLabel(field.unit)
                unit.setFont(secondary_font())
                for j, widget in enumerate((label, editor, unit)):
                    grid.addWidget(widget, r, col * 3 + j)
                self.fields[field.key] = editor
        form.addStretch()
        self.use = QCheckBox("Include derived values and record them in Notes")
        outer.addWidget(self.use)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.setFont(secondary_font())
        outer.addWidget(self.message)
        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        outer.addWidget(self.buttons)
        self.buttons.rejected.connect(self.reject)
        self.buttons.accepted.connect(self.accept)
        for editor in self.fields.values():
            editor.textChanged.connect(self._validate)
        self.classification.currentIndexChanged.connect(self._validate)
        self.use.toggled.connect(self._validate)
        self.definition = DriverDefinition()
        self._validate()
        self.resize(
            620,
            min(
                360 if passive else 490, self.screen().availableGeometry().height() - 60
            ),
        )

    def _validate(self) -> None:
        name = self.classification.currentText()
        driver = ProjectDriver(
            name="Draft",
            definition=DriverDefinition(
                classification=None if name == "Unclassified" else name
            ),
        )
        invalid = {}
        for key, editor in self.fields.items():
            try:
                text = editor.raw if isinstance(editor, _VolumeDraft) else editor.text()
                driver = edit_field(driver, key, text.strip())
            except ValueError as exc:
                invalid[key] = str(exc)
        original = driver.definition
        result = suggestions(original.thiele_small)
        notes = []
        for key, field in self.numeric.items():
            editor = self.fields[key]
            color = self.theme.text
            state = "Entered" if editor.text().strip() else "Missing"
            hint = "—"
            if key in invalid:
                color = self.theme.accent
                state = invalid[key].replace(key, field.label)
            elif key in result.conflicts:
                state = "Conflicting data · check rounding and measurement conditions"
                color = self.theme.open_pin
            elif key in result.derived:
                number = result.derived[key]
                value = field.display(number)
                hint = f"≈ {Decimal(value):.6g}"
                state = f"Derived · {value} {field.unit}"
                notes.append(f"{field.label} {value} {field.unit}".strip())
            if isinstance(editor, _VolumeDraft):
                editor.valid = key not in invalid
            editor.setToolTip(
                f"{editor.raw} L"
                if isinstance(editor, _VolumeDraft) and editor.raw and editor.valid
                else "\n".join(filter(None, (field.tooltip, state)))
            )
            editor.setAccessibleDescription(state)
            editor.setPlaceholderText(hint)
            editor.setStyleSheet(f"color:{color}")
        warning = warnings(original)
        self.use.setEnabled(
            bool(notes) and not (invalid or result.conflicts or warning)
        )
        if invalid:
            key = next(iter(invalid))
            message = invalid[key].replace(key, self.fields[key].accessibleName())
        elif result.conflicts or warning:
            labels = ", ".join(self.numeric[k].label for k in sorted(result.conflicts))
            message = (
                (f"Check {labels} · conflicting values or rounding. " if labels else "")
                + warning
                + " Entered values retained."
            )
        elif notes:
            shown = [
                (
                    f"{self.numeric[k].label} "
                    f"{Decimal(self.numeric[k].display(v)):.6g} "
                    f"{self.numeric[k].unit}"
                ).strip()
                for k, v in result.derived.items()
            ]
            message = "Derived · " + ", ".join(shown)
            if self.use.isChecked():
                for key, number in result.derived.items():
                    driver = edit_field(driver, key, self.numeric[key].display(number))
                driver = replace(
                    driver,
                    definition=replace(
                        driver.definition,
                        notes="Derived at Quick Entry · " + ", ".join(notes),
                    ),
                )
        else:
            message = "Blank fields are unknown. Enter zero only when specified."
        self.definition = driver.definition
        self.message.setText(message)
        shade = (
            self.theme.accent
            if invalid
            else self.theme.open_pin
            if warning or result.conflicts
            else self.theme.muted
        )
        self.message.setStyleSheet(f"color:{shade}")
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(not invalid)
