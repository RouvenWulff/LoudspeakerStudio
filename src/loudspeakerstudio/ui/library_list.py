"""Shared Library row formatting and bounded visible thumbnails."""

from collections import Counter
from html import escape
from uuid import UUID

from PySide6.QtCore import (
    QAbstractListModel,
    QModelIndex,
    QPersistentModelIndex,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QListView,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QWidget,
)

from loudspeakerstudio.models.drivers import PASSIVE_RADIATOR, is_radiator
from loudspeakerstudio.persistence.library import Entry

from .driver_images import FILES, picture


def display_names(entries: list[Entry]) -> dict[UUID, str]:
    titles = [e.title for e in entries]
    counts = Counter(titles)
    seen: Counter[str] = Counter()
    names = {}
    for e, title in zip(entries, titles, strict=True):
        seen[title] += 1
        names[e.id] = title if counts[title] == 1 else f"{title} · #{seen[title]}"
    return names


class DriverRows(QAbstractListModel):
    """Expose the current result set without constructing a widget item per hit."""

    def __init__(self, parent: QListView) -> None:
        super().__init__(parent)
        self.items: list[Entry] = []
        self.names: dict[UUID, str] = {}
        self.empty = False
        self.preview = QIcon()
        self.preview_row = -1

    def reset_rows(
        self, items: list[Entry], names: dict[UUID, str], *, empty: bool = False
    ) -> None:
        self.beginResetModel()
        self.items, self.names, self.empty = items, names, empty
        self.preview_row = -1
        self.endResetModel()

    def rowCount(
        self, parent: QModelIndex | QPersistentModelIndex = QModelIndex()
    ) -> int:
        return 0 if parent.isValid() else len(self.items) or int(self.empty)

    def flags(self, index: QModelIndex | QPersistentModelIndex) -> Qt.ItemFlag:
        return super().flags(index) if self.items else Qt.ItemFlag.NoItemFlags

    def data(
        self,
        index: QModelIndex | QPersistentModelIndex,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> object:
        if not index.isValid():
            return None
        if not self.items:
            return (
                "No matching drivers" if role == Qt.ItemDataRole.DisplayRole else None
            )
        row = index.row()
        e = self.items[row]
        if role == Qt.ItemDataRole.UserRole:
            return e
        if role == Qt.ItemDataRole.DecorationRole:
            return self.preview if row == self.preview_row else None
        if role == Qt.ItemDataRole.ToolTipRole:
            return escape(self.names[e.id])
        if role == Qt.ItemDataRole.DisplayRole:
            line = f"{e.classification or 'Unclassified'} · " + (
                f"{e.nominal:g} Ω" if e.nominal is not None else "—"
            )
            if is_radiator(e.classification):
                line = PASSIVE_RADIATOR
            return self.names[e.id].replace("\n", " ") + "\n" + line
        return None

    def show_preview(self, row: int, icon: QIcon) -> None:
        self.preview_row, self.preview = row, icon
        index = self.index(row)
        self.dataChanged.emit(index, index, [Qt.ItemDataRole.DecorationRole])


class DriverList(QListView):
    selected = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.rows = DriverRows(self)
        self.setModel(self.rows)
        self.selectionModel().selectionChanged.connect(lambda: self.selected.emit())

    def count(self) -> int:
        return self.rows.rowCount()

    def currentRow(self) -> int:
        return self.currentIndex().row()

    def setCurrentRow(self, row: int) -> None:
        self.setCurrentIndex(self.rows.index(row))


class Thumbnails(QStyledItemDelegate):
    """Decode only visible, pre-scaled thumbnails. Retain at most 128 icons."""

    def __init__(self, parent: QListView) -> None:
        super().__init__(parent)
        self.icons: dict[tuple[str, bytes | None, float], QIcon] = {}

    def initStyleOption(
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> None:
        super().initStyleOption(option, index)
        e = index.data(Qt.ItemDataRole.UserRole)
        if (
            not option.icon.isNull()
            or not isinstance(e, Entry)
            or option.widget is None
        ):
            return
        category = e.classification if e.classification in FILES else ""
        if is_radiator(e.classification):
            category = PASSIVE_RADIATOR
        ratio = option.widget.devicePixelRatioF()
        key = category, e.thumbnail, ratio
        if key not in self.icons:
            if len(self.icons) >= 128:
                del self.icons[next(iter(self.icons))]
            self.icons[key] = QIcon(picture(category, e.thumbnail, 48, ratio))
        option.icon = self.icons[key]
        option.decorationSize = QSize(48, 48)
        option.features |= QStyleOptionViewItem.ViewItemFeature.HasDecoration
