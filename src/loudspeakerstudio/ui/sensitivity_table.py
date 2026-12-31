"""Edit crossover tolerances and inspect one-at-a-time SPL deviations."""

from math import isfinite, isnan
from typing import TYPE_CHECKING
from uuid import UUID

from PySide6.QtCore import (
    QAbstractItemModel,
    QLocale,
    QModelIndex,
    QPersistentModelIndex,
    QSignalBlocker,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import QAction, QColor, QKeyEvent, QPainter
from PySide6.QtWidgets import (
    QAbstractItemDelegate,
    QAbstractItemView,
    QFrame,
    QHeaderView,
    QLabel,
    QMenu,
    QSizePolicy,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio import models as m
from loudspeakerstudio.application import component_fields as fields
from loudspeakerstudio.application.session import ProjectSession

from .appearance import DARK, Theme
from .curve_styles import driver
from .numeric_edit import NumericDraft
from .schematic import SchematicCanvas

if TYPE_CHECKING:
    from loudspeakerstudio.application.simulation import WorkspaceSimulation
    from loudspeakerstudio.application.tolerance import SensitivityRow

type Index = QModelIndex | QPersistentModelIndex
type Part = m.Resistor | m.Inductor | m.Capacitor

_VALUE = Qt.ItemDataRole.UserRole
_COLOR = _VALUE + 1
_BAR = _VALUE + 2


class _Ranking(QTableWidget):
    """Provide one explicit edit shortcut across native platform conventions."""

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_F2 and self.currentRow() >= 0:
            self.setCurrentCell(self.currentRow(), 1)
            item = self.currentItem()
            if item is not None:
                self.editItem(item)
            return
        super().keyPressEvent(event)


class _Peak(QStyledItemDelegate):
    """Use a separate strip so a long bar cannot obscure the peak label."""

    def paint(
        self, painter: QPainter, option: QStyleOptionViewItem, index: Index
    ) -> None:
        super().paint(painter, option, index)
        width = index.data(_BAR)
        if width:
            rect = option.rect.adjusted(5, 0, -5, -2)
            rect.setTop(rect.bottom() - 2)
            rect.setWidth(max(1, round(rect.width() * width)))
            painter.fillRect(rect, QColor(index.data(_COLOR)))


class _Percent(QStyledItemDelegate):
    """Bind a pending percentage edit to its original component and version."""

    def __init__(self, owner: "SensitivityTable") -> None:
        super().__init__(owner.table)
        self.owner = owner
        self.editor: NumericDraft | None = None

    def createEditor(
        self, parent: QWidget, option: QStyleOptionViewItem, index: Index
    ) -> NumericDraft:
        editor = NumericDraft()
        editor.setParent(parent)
        editor.setAccessibleName("Tolerance (%)")
        editor.setPlaceholderText("Unset")
        self.editor = editor
        return editor

    def setEditorData(self, editor: QWidget, index: Index) -> None:
        assert isinstance(editor, NumericDraft)
        editor.setText(index.data(_VALUE))
        editor.selectAll()

    def setModelData(
        self, editor: QWidget, model: QAbstractItemModel, index: Index
    ) -> None:
        assert isinstance(editor, NumericDraft)
        if editor.isModified():
            self.owner.commit(index.row(), editor.text())

    def destroyEditor(self, editor: QWidget, index: Index) -> None:
        if self.editor is editor:
            self.editor = None
            self.owner.resume()
        super().destroyEditor(editor, index)


class SensitivityTable(QWidget):
    """Reflect the active circuit and keep the latest complete ranking while editing."""

    requested = Signal()

    def __init__(self, canvas: SchematicCanvas, session: ProjectSession) -> None:
        super().__init__()
        self.canvas = canvas
        self.session = session
        self._active = False
        self._selecting = False
        self._theme = DARK
        self._version = session.project.active_version.version_id
        self._model: WorkspaceSimulation | None = None
        self._circuit: m.Circuit | None = None
        self._parts: list[Part] = []
        self._rows: tuple[SensitivityRow, ...] = ()
        self._resume = QTimer(self)
        self._resume.setSingleShot(True)
        self._resume.timeout.connect(self._populate)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        table = self.table = _Ranking(0, 4)
        table.setAccessibleName("Component sensitivity")
        table.setHorizontalHeaderLabels(
            ["Component", "Tolerance", "Peak |ΔSPL|", "Frequency"]
        )
        table.setFrameShape(QFrame.Shape.NoFrame)
        table.setShowGrid(False)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        trigger = QAbstractItemView.EditTrigger
        table.setEditTriggers(trigger.EditKeyPressed | trigger.AnyKeyPressed)
        table.verticalHeader().hide()
        table.verticalHeader().setDefaultSectionSize(table.fontMetrics().height() + 10)
        header = table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setMinimumSectionSize(
            table.fontMetrics().horizontalAdvance("Component  ")
        )
        header.setToolTip(
            "Estimated peak absolute level change at the specified tolerance. "
            "One component varies at a time. Click a tolerance to edit it."
        )
        table.setItemDelegateForColumn(2, _Peak(table))
        self._percent = _Percent(self)
        table.setItemDelegateForColumn(1, self._percent)
        self.menu = QMenu(table)
        self._menu_row = -1
        self.menu.triggered.connect(self._choose)
        self.menu.aboutToHide.connect(self.resume)
        self.status = QLabel()
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setMargin(4)
        self.status.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.status.hide()
        layout.addWidget(self.status)
        layout.addWidget(table)
        table.currentCellChanged.connect(self._select)
        table.cellClicked.connect(self._click)
        canvas.selection.connect(self._follow)

    def enabled_for_analysis(self) -> bool:
        return self._active

    def activate(self, active: bool) -> None:
        if self._active == active:
            return
        if not active:
            self.menu.close()
            self.finish()
        self._active = active
        self._rows = ()
        if active:
            self._populate()
        else:
            self._model = self._circuit = None
            self._parts.clear()
            self.table.setRowCount(0)
        self.requested.emit()

    def apply_theme(self, theme: Theme) -> None:
        self._theme = theme
        self.table.setStyleSheet(
            f"QTableWidget {{color: {theme.text};background: {theme.canvas};"
            f"selection-background-color: {theme.hover};"
            f"selection-color: {theme.text};}}"
            f"QHeaderView::section {{background: {theme.header};color: {theme.muted};"
            f"border: 0;padding: 3px 4px;border-bottom: 1px solid {theme.border};}}"
            f"QLineEdit {{color: {theme.text};background: {theme.canvas};"
            f"border: 1px solid {theme.accent};}}"
        )
        self.status.setStyleSheet(f"color: {theme.muted};")
        self._populate()

    def set_results(self, rows: tuple["SensitivityRow", ...], status: str) -> None:
        if not self._active:
            return
        self.status.setText(status)
        self.status.setToolTip(status)
        self.status.setVisible(bool(status))
        # A selection-only redraw reuses the same immutable circuit and ranking.
        if (
            self._rows is rows
            and self._bound()
            and self._circuit is self.session.project.active_version.circuit
        ):
            return
        self._rows = rows
        self._populate()

    def resume(self) -> None:
        # Let Qt finish closing the popup or editor before reordering its row.
        self._resume.start(0)

    def finish(self) -> None:
        if editor := self._percent.editor:
            self.table.commitData(editor)
            self.table.closeEditor(editor, QAbstractItemDelegate.EndEditHint.NoHint)

    def _bound(self) -> bool:
        return (
            self._model is self.session.simulation
            and self._version == self.session.project.active_version.version_id
        )

    def _populate(self) -> None:
        if not self._active:
            return
        if not self._bound():
            self.menu.close()
            if editor := self._percent.editor:
                self.table.closeEditor(
                    editor, QAbstractItemDelegate.EndEditHint.RevertModelCache
                )
        if self._percent.editor or self.menu.isVisible():
            return
        self._model = self.session.simulation
        version = self.session.project.active_version
        self._version = version.version_id
        self._circuit = version.circuit
        parts = [
            p for p in version.circuit.components if isinstance(p, fields.PASSIVES)
        ]
        results = {r.component_id: r for r in self._rows if not isnan(r.peak)}

        def score(part: Part) -> float:
            result = results.get(part.component_id)
            return result.peak if result else -1.0

        self._parts = sorted(parts, key=score, reverse=True)
        peak = max((r.peak for r in results.values()), default=0.0)
        table = self.table
        with QSignalBlocker(table):
            table.setRowCount(len(parts))
            for i, part in enumerate(self._parts):
                row = results.get(part.component_id)
                percent = part.tolerance_percent
                text = fields.TOLERANCE.display(
                    None if percent is None else float(percent)
                )
                if QLocale.system().decimalPoint() == ",":
                    text = text.replace(".", ",")
                tolerance = f"±{text}%" if text else "Not specified"
                value = frequency = "—"
                if row:
                    value = f"{row.peak:.3g} dB" if isfinite(row.peak) else "∞ dB"
                    if isfinite(row.frequency):
                        hz = row.frequency
                        frequency = (
                            f"{hz / 1000:.4g} kHz" if hz >= 1000 else f"{hz:.4g} Hz"
                        )
                for col, label in enumerate(
                    (part.reference, tolerance, value, frequency)
                ):
                    item = QTableWidgetItem(label)
                    if col == 1:
                        item.setData(_VALUE, text)
                        item.setToolTip(
                            "Click to set tolerance. Press F2 to type a percentage."
                        )
                    else:
                        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    if col >= 2:
                        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    if row and col == 2:
                        color = driver(row.rank, self._theme)
                        item.setData(_COLOR, color)
                        fraction = (
                            row.peak / peak
                            if 0 < peak < float("inf")
                            else float(not isfinite(row.peak))
                        )
                        item.setData(_BAR, fraction)
                    table.setItem(i, col, item)
        self._follow()

    def _follow(self) -> None:
        if self._selecting or not self._active or not self._bound():
            return
        selected = self.canvas.view.selected()
        table = self.table
        with QSignalBlocker(table):
            if len(selected) == 1 and not self.canvas.view.wires:
                for i, part in enumerate(self._parts):
                    if part.component_id in selected:
                        if table.currentRow() != i:
                            table.setCurrentCell(i, 0)
                        return
            table.setCurrentCell(-1, -1)

    def _select(self, row: int) -> None:
        if not self._bound() or row < 0:
            return
        uid = self._parts[row].component_id
        if item := self.canvas.symbols.get(uid):
            if self.canvas.view.selected() == {uid} and not self.canvas.view.wires:
                return
            self._selecting = True
            try:
                self.canvas.view.clear_selection()
                item.setSelected(True)
            finally:
                self._selecting = False

    def _click(self, row: int, column: int) -> None:
        if column != 1 or not self._bound():
            return
        part = self._parts[row]
        options = (
            fields.COIL_PRESETS if isinstance(part, m.Inductor) else fields.PRESETS
        )
        menu = self.menu
        menu.clear()
        for value in (None, *options):
            action = menu.addAction("Not specified" if value is None else f"±{value}%")
            action.setCheckable(True)
            action.setChecked(value == part.tolerance_percent)
            action.setData("" if value is None else str(value))
        menu.addSeparator()
        menu.addAction("Custom…")
        self._menu_row = row
        item = self.table.item(row, column)
        assert item is not None
        where = self.table.visualItemRect(item).bottomLeft()
        menu.popup(self.table.viewport().mapToGlobal(where))

    def _choose(self, choice: QAction) -> None:
        if not self._bound() or not self._active:
            return
        if choice.data() is None:
            item = self.table.item(self._menu_row, 1)
            if item is not None:
                self.table.editItem(item)
        else:
            self.commit(self._menu_row, str(choice.data()))

    def commit(self, row: int, text: str) -> None:
        if not self._bound():
            return
        uid: UUID = self._parts[row].component_id
        try:
            self.session.edit_component(
                uid,
                fields.TOLERANCE.key,
                text.strip().removesuffix("%").removeprefix("±"),
            )
        except ValueError as error:
            self.canvas.view.rejected.emit(str(error))
