"""Search the in-memory collection without changing either selected driver."""

from uuid import UUID

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QAction, QFocusEvent, QKeyEvent, QResizeEvent
from PySide6.QtWidgets import QLineEdit, QListWidget, QListWidgetItem, QWidget

from loudspeakerstudio.persistence.library import Entry

from .appearance import header_height
from .library_list import Thumbnails, add_row, display_names


class DriverSearch(QLineEdit):
    chosen = Signal()

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.show_choices = QAction("Show comparison drivers", self)
        self.show_choices.triggered.connect(self._toggle)
        self.addAction(self.show_choices, QLineEdit.ActionPosition.TrailingPosition)
        self.setClearButtonEnabled(True)
        self.setMinimumHeight(header_height())
        self.setMinimumWidth(80)
        self.setAccessibleName("Search comparison drivers")
        self.setToolTip("Search manufacturer, model or classification. Down shows all.")
        self.results = QListWidget(parent)
        self.results.setAccessibleName("Comparison matches")
        self.results.setUniformItemSizes(True)
        self.results.setIconSize(QSize(48, 48))
        self.results.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.results.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.results.setItemDelegate(Thumbnails(self.results))
        self.results.hide()
        self.results.itemClicked.connect(self._choose)
        self.textChanged.connect(self._filter)
        self.names: dict[UUID, str] = {}
        self.selected: Entry | None = None
        self.entries: list[Entry] = []

    def bind(self, entries: list[Entry], primary: UUID) -> None:
        self.results.hide()
        self.clear()
        self.names = display_names(entries)
        self.entries = [e for e in entries if e.id != primary]
        previous = self.selected
        self.selected = next(
            (e for e in self.entries if previous and e.id == previous.id),
            self.entries[0] if self.entries else None,
        )
        self.setEnabled(bool(self.entries))
        self._caption()

    def _caption(self) -> None:
        self.setPlaceholderText(
            self.names[self.selected.id] if self.selected else "No other drivers"
        )

    def _toggle(self) -> None:
        self.setFocus()
        if self.results.isVisible():
            self.results.hide()
        else:
            self._matches()

    def _filter(self) -> None:
        if not self.text():
            self.results.hide()
            return
        self._matches()

    def _matches(self) -> None:
        query = self.text().strip().casefold()
        self.results.clear()
        for e in self.entries:
            if query in f"{e.title} {e.classification or 'Unclassified'}".casefold():
                add_row(self.results, e, self.names[e.id])
        if self.results.count():
            self.results.setCurrentRow(0)
        else:
            empty = QListWidgetItem("No matching drivers", self.results)
            empty.setFlags(Qt.ItemFlag.NoItemFlags)
        self._position()
        self.results.show()
        self.results.raise_()

    def _position(self) -> None:
        h = self.results.sizeHintForRow(0)
        self.results.setGeometry(
            self.x(),
            self.y() + self.height(),
            max(260, self.width()),
            min(self.results.count(), 4) * max(26, h) + 4,
        )

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if self.results.isVisible():
            self._position()

    def _choose(self, item: QListWidgetItem) -> None:
        entry = item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(entry, Entry):
            return
        self.results.hide()
        self.clear()
        if entry != self.selected:
            self.selected = entry
            self._caption()
            self.chosen.emit()

    def focusOutEvent(self, event: QFocusEvent) -> None:
        self.results.hide()
        self.clear()
        super().focusOutEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        if key in (Qt.Key.Key_Down, Qt.Key.Key_Up):
            if not self.results.isVisible():
                self._matches()
            else:
                index = self.results.currentRow() + (
                    1 if key == Qt.Key.Key_Down else -1
                )
                self.results.setCurrentRow(max(0, min(self.results.count() - 1, index)))
        elif self.results.isVisible() and key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if item := self.results.currentItem():
                self._choose(item)
        elif key == Qt.Key.Key_Escape:
            self.clear()
            self.results.hide()
        else:
            super().keyPressEvent(event)
