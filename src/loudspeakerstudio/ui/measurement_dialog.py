"""Review one captured selection and its explicit replacement decisions."""

from collections.abc import Callable
from dataclasses import replace
from html import escape

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtGui import QColor, QIcon
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStyle,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.application.measurement_import import ImportPlan, ReviewRow
from loudspeakerstudio.application.measurement_target import Group
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import DriverDefinition

from .appearance import Theme, header_height, symbol, title_font
from .measurement_settings import ImportSettingsPanel

_USE, _FILE, _ANGLE, _SOURCE, _REPLACE = range(5)


class ReviewRequired(ValueError):
    """Show the existing import review before accepting a new measurement warning."""


def import_checked(
    parent: QWidget,
    plan: ImportPlan,
    session: ProjectSession,
    active: Callable[[], bool],
) -> bool:
    """Share validation and progress between direct and reviewed imports."""
    size = sum(
        len(row.preview.source.content)
        for row in plan.rows
        if row.included and row.preview
    )
    from .library_exchange import Cancelled, run

    def validate(work: Callable[[], DriverDefinition]) -> DriverDefinition:
        previous = plan.advice
        result = work() if size < 256 * 1024 else background(work)
        if plan.advice and plan.advice != previous:
            raise ReviewRequired(plan.advice)
        return result

    def background(work: Callable[[], DriverDefinition]) -> DriverDefinition:
        reviewed = plan.rows
        result = run(
            parent,
            lambda _: work(),
            title="Import Measurements",
            label="Checking measurements",
            discard_on_cancel=True,
        )
        if not active() or reviewed is not plan.rows:
            raise ValueError("The target changed. Select the files again.")
        return result

    try:
        session.import_measurements(plan, run_validation=validate)
    except Cancelled:
        return False
    return True


def _problem(row: ReviewRow) -> str:
    messages = []
    for issue in row.issues:
        message = issue.message
        for key, label in (
            ("frequency_hz", "Frequency"),
            ("magnitude_ohm", "Impedance"),
            ("spl_db", "SPL"),
            ("phase_deg", "Phase"),
            ("angle_deg", "Angle"),
            ("distance_m", "Distance"),
        ):
            message = message.replace(key, label)
        messages.append(str(replace(issue, message=message)))
    return "\n".join(messages)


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
        self.setMinimumWidth(min(680, self.screen().availableGeometry().width() - 48))
        screen = self.screen().availableGeometry()
        self.resize(
            min(
                max(780, self.fontMetrics().horizontalAdvance("M") * 60),
                screen.width() - 48,
            ),
            min(780, screen.height() - 70),
        )
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 12, 16, 12)
        outer.setSpacing(8)
        # Keep the action row reachable even when one table row, diagnostics
        # and the parsing panel cannot fit together at the current font size.
        self.review_scroll: QScrollArea | None = None
        layout = outer
        if (
            screen.height() - 70 < 270 + 15 * self.fontMetrics().height()
            or self.width() < 680
        ):
            self.review_scroll = QScrollArea()
            self.review_scroll.setFrameShape(QScrollArea.Shape.NoFrame)
            self.review_scroll.setWidgetResizable(True)
            body = QWidget()
            body.setMinimumWidth(640)
            layout = QVBoxLayout(body)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(8)
            self.review_scroll.setWidget(body)
            outer.addWidget(self.review_scroll)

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
        self.table = QTableWidget(len(plan.rows), 5)
        t = self.table
        t.setAccessibleName("Import selection")
        t.setHorizontalHeaderLabels(
            [
                "Use",
                "Source file",
                "Angle (°)",
                "Angle from",
                "Replace",
            ]
        )
        t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        t.setWordWrap(False)
        t.setAlternatingRowColors(True)

        t.verticalHeader().hide()
        t.verticalHeader().setDefaultSectionSize(header_height() + 4)
        head = t.horizontalHeader()
        head.setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        head.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        head.setSectionResizeMode(_FILE, QHeaderView.ResizeMode.Stretch)
        head.setMinimumSectionSize(
            max(54, self.fontMetrics().horizontalAdvance("Use   "))
        )
        self.warning = self.style().standardIcon(
            QStyle.StandardPixmap.SP_MessageBoxWarning
        )
        for col in (_ANGLE, _SOURCE, _USE):
            t.setColumnHidden(col, electrical)
        for row in plan.rows:
            for column in range(t.columnCount()):
                t.setItem(row.index, column, QTableWidgetItem())
        t.setCurrentCell(0, _FILE)
        layout.addWidget(t, 1)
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
        layout.addWidget(self.advanced)
        self.toggle.toggled.connect(self._expand)
        self.advanced.hide()
        self.advanced.changed.connect(self.refresh)
        footer = QHBoxLayout()
        outer.addLayout(footer)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        if self.review_scroll:
            layout.addWidget(self.summary)
            footer.addStretch()
        else:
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
        self.apply_theme(theme)
        self._select()
        self.refresh()
        self.ensurePolished()
        self._expand(False)
        self._show_problem()

    def _show_problem(self) -> None:
        for row in self.plan.rows:
            if any(
                issue.code in {"columns", "encoding", "format", "structure", "number"}
                for issue in row.issues
            ):
                self.table.setCurrentCell(row.index, _FILE)
                self.toggle.setChecked(True)
                return
        failed = next((r for r in self.plan.rows if r.issues), None)
        if failed:
            self.table.setCurrentCell(failed.index, _FILE)

    def apply_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.toggle.setIcon(
            symbol("down" if self.toggle.isChecked() else "right", theme)
        )
        # Keep active editors and the user's uncommitted input intact.
        with QSignalBlocker(self.table):
            for row in self.plan.rows:
                color = QColor(theme.text if row.included else theme.muted)
                for col in range(self.table.columnCount()):
                    item = self.table.item(row.index, col)
                    if item:
                        item.setForeground(color)
        self.setStyleSheet(
            f"QDialog {{background:{theme.background};}}"
            f"QTableWidget, QPlainTextEdit, QLineEdit "
            f"{{background:{theme.canvas};"
            f"border: 1px solid {theme.border}; color:{theme.text};}}"
            f"QTableWidget {{alternate-background-color:{theme.background};"
            f"gridline-color:{theme.border};}}"
            f"QHeaderView::section {{background:{theme.header};"
            "border:none;padding:6px;}"
            f"QPushButton {{padding:3px 10px; background:{theme.header};"
            f"border:1px solid {theme.border};}}"
            f"QPushButton#advanced {{text-align:left;}}"
            f"QPushButton:hover:enabled {{background:{theme.hover};}}"
            f"QPushButton#submit:enabled {{border-color:{theme.accent};}}"
            f"QPushButton:disabled,QLineEdit:disabled {{color:{theme.disabled};}}"
            f"QLineEdit:focus,QPushButton:focus,QTableWidget:focus "
            f"{{border:1px solid {theme.accent};}}"
        )

    def _bulk(self, included: bool | None) -> None:
        if included is None:
            self.plan.replace_all_conflicts()
        else:
            self.plan.include_all(included)
        self.advanced.load()
        self.refresh()

    def _expand(self, expanded: bool) -> None:
        self.toggle.setIcon(symbol("down" if expanded else "right", self.theme))
        screen = self.screen().availableGeometry()
        layout = self.layout()
        assert layout is not None
        table = self.table
        row = table.verticalHeader().defaultSectionSize()
        base = table.horizontalHeader().sizeHint().height() + 2 * table.frameWidth()
        table.setMinimumHeight(base + row)
        self.advanced.setVisible(expanded)
        layout.activate()
        limit = screen.height() - 70
        # Ask Qt to include wrapped labels and the actual font and style metrics.
        rows = min(4 if self.review_scroll else 8, table.rowCount())
        table_max = table.maximumHeight()
        panel_max = self.advanced.maximumHeight()
        table.setFixedHeight(base + row * rows)
        if expanded:
            content = self.advanced.widget()
            assert content is not None
            self.advanced.setFixedHeight(min(360, content.sizeHint().height() + 4))
        layout.invalidate()
        height = layout.totalHeightForWidth(self.width())
        if self.review_scroll:
            body = self.review_scroll.widget()
            assert body is not None
            width = max(body.minimumWidth(), self.width() - 52)
            body.setMinimumHeight(0)
            body.setMinimumHeight(body.heightForWidth(width))
            height = body.minimumHeight() + self.submit.sizeHint().height() + 52
        else:
            table.setMinimumHeight(base + row)
            table.setMaximumHeight(table_max)
            self.advanced.setMinimumHeight(100)
            self.advanced.setMaximumHeight(panel_max)
        layout.activate()
        self.resize(self.width(), min(limit, height))
        if self.review_scroll and expanded:
            self.review_scroll.ensureWidgetVisible(self.toggle)
        if self.isVisible():
            self.move(
                self.x(),
                max(screen.top(), min(self.y(), screen.bottom() - self.height() - 52)),
            )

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
        details = (
            [self.plan.advice, row.filename] if self.plan.advice else [row.filename]
        )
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
                provenance = "—"
                if manual:
                    provenance = "Edited"
                elif angle:
                    provenance = "Default" if self.plan.default_zero else "Filename"
                problem = _problem(row)
                values = ["", row.filename, angle, provenance, ""]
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
                    description = value
                    if col == _FILE:
                        item.setIcon(self.warning if problem else QIcon())
                        if problem:
                            description = f"{value} — Review required: {problem}"
                        item.setData(Qt.ItemDataRole.AccessibleTextRole, description)
                    item.setToolTip(f"<p>{escape(description)}</p>")
                    color = self.theme.text if row.included else self.theme.muted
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
            if not import_checked(
                self,
                self.plan,
                self.session,
                lambda: self.isVisible() and self.active(),
            ):
                self.refresh()
                return
        except ReviewRequired:
            self.refresh()
            return
        except ValueError as exc:
            self.refresh()
            self._show_problem()
            if self.plan.ready:
                self.submit.setEnabled(False)
            self.info.appendPlainText(str(exc))
            return
        super().accept()
