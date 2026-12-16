"""Explicit import choices and the active file's provisional interpretation."""

from functools import partial

from PySide6.QtCore import QEvent, QObject, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.application.measurement_import import ImportPlan, ReviewRow
from loudspeakerstudio.application.measurement_target import Group

from .appearance import header_height
from .dropdown import Dropdown

_OPTIONS = {
    "delimiter": (
        "Delimiter",
        [
            ("Automatic", ""),
            ("Spaces", "whitespace"),
            ("Tab", "\t"),
            ("Comma", ","),
            ("Semicolon", ";"),
        ],
    ),
    "decimal_separator": (
        "Decimal",
        [("Automatic", ""), ("Point", "."), ("Comma", ",")],
    ),
    "encoding": (
        "Encoding",
        [("UTF-8", "utf-8"), ("Windows-1252", "cp1252"), ("Latin-1", "latin-1")],
    ),
    "header": (
        "Header",
        [("Automatic", ""), ("Header row", "yes"), ("No header", "no")],
    ),
    "mapping": ("Columns", [("Automatic", ""), ("Manual", "manual")]),
}
_COLUMNS = ("frequency", "magnitude", "phase")


def _sample(row: ReviewRow) -> str:
    sample = row.preview
    if not sample:
        return "No sample available. Check the selected file and its settings."
    settings = sample.settings
    parts = []
    for key in ("delimiter", "decimal_separator", "header", "columns"):
        value = getattr(settings, key)
        if key == "columns" and settings.columns:
            value = "/".join(str(i + 1) for i in settings.columns.indices)
        elif value == "\t":
            value = "Tab"
        source = "auto" if key in settings.inferred or value is None else "explicit"
        label = key.replace("_separator", "").capitalize()
        parts.append(f"{label} {value if value is not None else '?'} ({source})")
    lines = ["   ·   ".join(parts)]
    records = ([sample.header] if sample.header else []) + list(sample.rows)
    for record in records:
        cells = "    ".join(
            f"[{i}] {value}" for i, value in enumerate(record.fields, 1)
        )
        lines.append(f"Line {record.line}    {cells}")
    return "\n".join(lines)


class ImportSettingsPanel(QScrollArea):
    """Edit only deliberate choices. Switching rows or scopes never writes settings."""

    changed = Signal()

    def __init__(self, plan: ImportPlan) -> None:
        super().__init__()
        self.plan = plan
        self.row = 0
        self.loading = False
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setMinimumHeight(155)
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(2, 2, 6, 2)
        top = QHBoxLayout()
        self.scope = Dropdown()
        self.scope.setAccessibleName("Settings scope")
        self.scope.addItems(["Shared settings", "Selected file overrides"])
        self.scope.setVisible(plan.group is not Group.IMPEDANCE)
        self.scope.installEventFilter(self)
        top.addWidget(self.scope)
        top.addWidget(QLabel("Columns start at 1. Enter - to omit phase."), 1)
        layout.addLayout(top)
        grid = QGridLayout()
        layout.addLayout(grid)
        self.selectors: dict[str, QComboBox] = {}
        self.inputs: dict[str, QLineEdit] = {}
        magnitude = "Ohms" if plan.group is Group.IMPEDANCE else "SPL (dB)"
        labels = {
            "frequency": "Hz",
            "magnitude": magnitude,
            "phase": "Phase (°)",
            "distance": "Distance (m)",
            "reference": "Reference",
            "notes": "Notes",
        }
        for n, key in enumerate([*_OPTIONS, *labels]):
            row, col = divmod(n, 4)
            if key in _OPTIONS:
                label = _OPTIONS[key][0]
                combo = Dropdown()
                combo.setAccessibleName(label)
                combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
                combo.setMinimumWidth(
                    self.fontMetrics().horizontalAdvance("Use shared") + 32
                )
                combo.installEventFilter(self)
                combo.setMinimumHeight(header_height())
                combo.currentIndexChanged.connect(partial(self._choose, key))
                self.selectors[key] = combo
                grid.addWidget(combo, row, col * 2 + 1)
            else:
                label = labels[key]
                line = QLineEdit()
                line.setAccessibleName(label)
                line.setMinimumHeight(header_height())
                line.setMaxLength(2**31 - 1)
                line.textEdited.connect(partial(self._edit, key))
                self.inputs[key] = line
                grid.addWidget(line, row, col * 2 + 1, 1, 3 if key == "notes" else 1)
            grid.addWidget(QLabel(label), row, col * 2)
            grid.setColumnStretch(col * 2 + 1, 1)
        self.sample = QPlainTextEdit()
        self.sample.setAccessibleName("Source rows and detected settings")
        self.sample.setReadOnly(True)
        self.sample.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.sample.setMinimumHeight(5 * self.fontMetrics().height() + 16)
        layout.addWidget(self.sample, 1)
        self.setWidget(content)
        self.scope.currentIndexChanged.connect(self.load)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.Wheel and isinstance(watched, QComboBox):
            event.ignore()
            return True
        return super().eventFilter(watched, event)

    @property
    def index(self) -> int | None:
        return self.row if self.scope.currentIndex() else None

    def load(self) -> None:
        self.loading = True
        local = self.index is not None
        values = self.plan.overrides.get(self.row, {}) if local else self.plan.shared
        for key, combo in self.selectors.items():
            combo.clear()
            if local:
                combo.addItem("Use shared", None)
            for label, value in _OPTIONS[key][1]:
                combo.addItem(label, value)
            combo.setCurrentIndex(combo.findData(values[key]) if key in values else 0)
        manual = values.get("mapping") == "manual"
        for key, line in self.inputs.items():
            line.setEnabled(key not in _COLUMNS or manual)
            line.setText(values.get(key, ""))
            if key in _COLUMNS:
                line.setPlaceholderText("Index or -" if key == "phase" else "Index")
            else:
                line.setPlaceholderText(
                    self.plan.shared.get(key) or "Use shared" if local else "Optional"
                )
        self.loading = False
        self.sample.setPlainText(_sample(self.plan.rows[self.row]))

    def _choose(self, key: str, _index: int) -> None:
        if self.loading:
            return
        self.plan.configure(self.index, **{key: self.selectors[key].currentData()})
        self.load()
        self.changed.emit()

    def _edit(self, key: str, text: str) -> None:
        if self.loading:
            return
        self.plan.configure(self.index, **{key: text or None})
        self.sample.setPlainText(_sample(self.plan.rows[self.row]))
        self.changed.emit()
