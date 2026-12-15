"""Review one captured selection and its explicit replacement decisions."""

from collections.abc import Callable
from html import escape

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.application.measurement_import import ImportPlan, ReviewRow
from loudspeakerstudio.application.measurement_target import Group
from loudspeakerstudio.application.session import ProjectSession

from .appearance import Theme, header_height, symbol, title_font
from .measurement_settings import ImportSettingsPanel

_USE, _FILE, _ANGLE, _SOURCE, _REPLACE, _STATE, _DETAIL = range(7)


def _problem(row: ReviewRow) -> str:
    return "\n".join(
        f"{d.code.replace('_', ' ').capitalize()} · {d}" for d in row.issues
    )


class MeasurementDialog(QDialog):
    """Only explicit acceptance after complete validation can change the project."""

    def __init__(
        self,
        parent: QWidget,
        theme: Theme,
        plan: ImportPlan,
        session: ProjectSession,
        active: Callable[[], bool],
    ) -> None:
        super().__init__(parent)
        self.plan = plan
        self.session = session
        self.active = active
        self.theme = theme
        self.setWindowTitle(plan.target.import_title(plan.group))
        self.setMinimumSize(680, max(500, 300 + 13 * self.fontMetrics().height()))
        screen = self.screen().availableGeometry()
        self.resize(min(1080, screen.width() - 48), min(780, screen.height() - 70))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(8)
        target = QLabel(self.windowTitle())
        target.setTextFormat(Qt.TextFormat.PlainText)
        target.setToolTip(f"<p>{escape(target.text())}</p>")
        target.setFont(title_font(brand=True))
        target.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        layout.addWidget(target)
        electrical = plan.group is Group.IMPEDANCE
        hint = QLabel(
            "Check impedance in ohms. Select Replace to overwrite existing data."
            if electrical
            else "Edit angles or clear to restore detection. "
            "Uncheck Use to keep existing data."
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.select_all = QPushButton("Select All", self)
        self.deselect_all = QPushButton("Deselect All", self)
        self.replace_all = QPushButton("Replace All Conflicts", self)
        actions = QHBoxLayout()
        for button in (self.select_all, self.deselect_all, self.replace_all):
            button.setAutoDefault(False)
            button.setVisible(not electrical)
            actions.addWidget(button)
        actions.addStretch()
        layout.addLayout(actions)
        self.select_all.clicked.connect(lambda: self._bulk(True))
        self.deselect_all.clicked.connect(lambda: self._bulk(False))
        self.replace_all.clicked.connect(lambda: self._bulk(None))
        self.table = QTableWidget(len(plan.rows), 7)
        t = self.table
        t.setAccessibleName("Import selection")
        t.setHorizontalHeaderLabels(
            [
                "Use",
                "Source file",
                "Angle (°)",
                "Angle from",
                "Replace",
                "Preview",
                "Details",
            ]
        )
        t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        t.setWordWrap(False)
        t.setAlternatingRowColors(True)
        t.setMinimumHeight(110)
        t.verticalHeader().hide()
        t.verticalHeader().setDefaultSectionSize(header_height() + 4)
        head = t.horizontalHeader()
        head.setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        head.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        head.setSectionResizeMode(_FILE, QHeaderView.ResizeMode.Interactive)
        head.resizeSection(_FILE, 225)
        head.setSectionResizeMode(_ANGLE, QHeaderView.ResizeMode.Interactive)
        head.resizeSection(_ANGLE, 105)
        head.setSectionResizeMode(_DETAIL, QHeaderView.ResizeMode.Stretch)
        head.setMinimumSectionSize(50)
        for col in (_ANGLE, _SOURCE, _USE):
            t.setColumnHidden(col, electrical)
        for row in plan.rows:
            for column in range(t.columnCount()):
                t.setItem(row.index, column, QTableWidgetItem())
        t.setCurrentCell(0, _FILE)
        layout.addWidget(t, 3)
        self.info = QPlainTextEdit()
        self.info.setAccessibleName("Selected file diagnostics")
        self.info.setReadOnly(True)
        self.info.setFixedHeight(self.fontMetrics().lineSpacing() * 3 + 16)
        layout.addWidget(self.info)
        self.toggle = QPushButton("Advanced settings")
        self.toggle.setCheckable(True)
        self.toggle.setObjectName("advanced")
        self.toggle.setFont(title_font())
        layout.addWidget(self.toggle)
        self.advanced = ImportSettingsPanel(plan)
        layout.addWidget(self.advanced, 4)
        self.toggle.toggled.connect(self._expand)
        self._expand(False)
        self.advanced.changed.connect(self.refresh)
        footer = QHBoxLayout()
        layout.addLayout(footer)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        footer.addWidget(self.summary, 1)
        self.cancel = QPushButton("Cancel")
        self.submit = QPushButton("Validate and Import")
        self.submit.setObjectName("submit")
        for button in (self.cancel, self.submit):
            footer.addWidget(button)
        for button in (self.cancel, self.submit, self.toggle):
            button.setAutoDefault(False)
            button.setMinimumHeight(header_height() + 4)
        self.cancel.clicked.connect(self.reject)
        self.submit.clicked.connect(self.accept)
        t.itemChanged.connect(self._edit)
        t.currentCellChanged.connect(self._select)
        self.setStyleSheet(
            f"QDialog {{background:{theme.background};}}"
            f"QTableWidget, QPlainTextEdit, QLineEdit, QComboBox "
            f"{{background:{theme.canvas};"
            f"border: 1px solid {theme.border}; color:{theme.text};}}"
            f"QTableWidget {{alternate-background-color:{theme.background};"
            f"gridline-color:{theme.border};}}"
            f"QTableWidget::indicator:unchecked {{border:1px solid {theme.muted};"
            f"background:{theme.canvas};}}"
            f"QHeaderView::section {{background:{theme.header};"
            "border:none;padding:6px;}"
            f"QPushButton {{padding:3px 10px; background:{theme.header};"
            f"border:1px solid {theme.border};}}"
            f"QPushButton#advanced {{text-align:left;}}"
            f"QPushButton:hover:enabled {{background:{theme.hover};}}"
            f"QPushButton#submit:enabled {{border-color:{theme.accent};}}"
            f"QPushButton:disabled,QLineEdit:disabled {{color:{theme.disabled};}}"
            f"QLineEdit:focus,QComboBox:focus,QPushButton:focus,QTableWidget:focus "
            f"{{border:1px solid {theme.accent};}}"
        )
        self._select()
        self.refresh()

    def _bulk(self, included: bool | None) -> None:
        if included is None:
            self.plan.replace_all_conflicts()
        else:
            self.plan.include_all(included)
        self.advanced.load()
        self.refresh()

    def _expand(self, expanded: bool) -> None:
        self.toggle.setIcon(symbol("down" if expanded else "right", self.theme))
        self.advanced.setVisible(expanded)

    def _edit(self, item: QTableWidgetItem) -> None:
        index = item.row()
        checked = item.checkState() == Qt.CheckState.Checked
        if item.column() == _ANGLE:
            self.plan.set_angle(index, item.text())
        elif item.column() == _USE:
            self.plan.include(index, checked)
        elif item.column() == _REPLACE:
            self.plan.replace_existing(index, checked)
        self.advanced.load()
        self.refresh()

    def _select(self) -> None:
        if self.table.currentRow() >= 0:
            self.advanced.row = self.table.currentRow()
            self.advanced.load()
            self._details()

    def _details(self) -> None:
        row = self.plan.rows[self.advanced.row]
        details = [row.filename]
        if row.conflict:
            metadata = row.conflict.metadata
            name = metadata.original_filename if metadata else None
            details.append(
                ("Replacing " if row.replacing else "Existing file — ")
                + (name or "Unknown")
            )
        details.append(
            _problem(row)
            or (
                "Preview only. All rows will be checked on import."
                if row.included
                else "Excluded from import."
            )
        )
        if self.plan.skipped:
            details.append(
                "Skipped entries — " + ", ".join(p.name for p in self.plan.skipped)
            )
        self.info.setPlainText("\n".join(details))

    def refresh(self) -> None:
        flags = Qt.ItemFlag
        with QSignalBlocker(self.table):
            for row in self.plan.rows:
                i = row.index
                manual = i in self.plan.angles
                angle = self.plan.angles.get(
                    i, "" if row.angle is None else str(row.angle)
                )
                provenance = "Edited" if manual else "Filename" if angle else "—"
                status = (
                    "Excluded"
                    if not row.included
                    else "Review"
                    if row.issues
                    else "Sample OK"
                )
                detail = " · ".join(issue.message for issue in row.issues)
                values = [
                    "",
                    row.filename,
                    angle,
                    provenance,
                    "",
                    status,
                    detail or ("Replace existing" if row.replacing else ""),
                ]
                for col, value in enumerate(values):
                    item = self.table.item(i, col)
                    assert item is not None
                    mode = flags.ItemIsSelectable | flags.ItemIsEnabled
                    if col == _ANGLE and row.included:
                        mode |= flags.ItemIsEditable
                    if col == _USE or (col == _REPLACE and row.conflict is not None):
                        mode |= flags.ItemIsUserCheckable
                        checked = row.included if col == _USE else row.replacing
                        item.setCheckState(
                            Qt.CheckState.Checked
                            if checked
                            else Qt.CheckState.Unchecked
                        )
                    elif col == _REPLACE:
                        item.setData(Qt.ItemDataRole.CheckStateRole, None)
                    item.setFlags(mode)
                    item.setText(value)
                    item.setToolTip(
                        f"<p>{escape(_problem(row) if col == _DETAIL else value)}</p>"
                    )
                    color = self.theme.text if row.included else self.theme.muted
                    if col == _STATE and row.issues:
                        color = self.theme.accent
                    item.setForeground(QColor(color))
        count = sum(row.included for row in self.plan.rows)
        problems = sum(len(row.issues) for row in self.plan.rows)
        replaced = sum(row.replacing for row in self.plan.rows)
        excluded = len(self.plan.rows) - count
        self.select_all.setEnabled(bool(excluded))
        self.deselect_all.setEnabled(bool(count))
        eligible = len(self.plan.eligible_replacements)
        self.replace_all.setEnabled(bool(eligible))
        self.replace_all.setToolTip(
            f"Approve {eligible} existing positions. Full validation still applies."
        )
        self.summary.setText(
            f"{count} included · {excluded} excluded · "
            f"{problems} unresolved issue{'s' if problems != 1 else ''} · "
            f"{replaced} replacement{'s' if replaced != 1 else ''} · "
            f"{len(self.plan.skipped)} skipped"
        )
        self.submit.setEnabled(self.plan.ready)
        self._details()

    def accept(self) -> None:
        if not self.isVisible() or not self.active():
            self.info.setPlainText(
                "The selected target changed. Close this review and start again."
            )
            self.submit.setEnabled(False)
            return
        if not self.plan.ready:
            return
        try:
            self.session.import_measurements(self.plan)
        except ValueError as exc:
            self.refresh()
            failed = next((r for r in self.plan.rows if r.issues), None)
            if failed:
                self.table.setCurrentCell(failed.index, _FILE)
            else:
                self.submit.setEnabled(False)
            self.info.appendPlainText(str(exc))
            return
        super().accept()
