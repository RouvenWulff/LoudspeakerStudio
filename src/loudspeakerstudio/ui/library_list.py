"""Shared Library row formatting and bounded visible thumbnails."""

from collections import Counter
from html import escape
from uuid import UUID

from PySide6.QtCore import QModelIndex, QPersistentModelIndex, QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QListWidget,
    QListWidgetItem,
    QStyledItemDelegate,
    QStyleOptionViewItem,
)

from loudspeakerstudio.persistence.library import Entry

from .driver_images import FILES, picture


def display_names(entries: list[Entry]) -> dict[UUID, str]:
    counts = Counter(e.title for e in entries)
    seen: Counter[str] = Counter()
    names = {}
    for e in entries:
        seen[e.title] += 1
        names[e.id] = (
            e.title if counts[e.title] == 1 else f"{e.title} · #{seen[e.title]}"
        )
    return names


def add_row(view: QListWidget, e: Entry, name: str) -> None:
    line = f"{e.classification or 'Unclassified'} · " + (
        f"{e.nominal:g} Ω" if e.nominal is not None else "—"
    )
    item = QListWidgetItem(name.replace("\n", " ") + "\n" + line, view)
    item.setData(Qt.ItemDataRole.UserRole, e)
    item.setToolTip(escape(name))


class Thumbnails(QStyledItemDelegate):
    """Decode only visible, pre-scaled thumbnails. Retain at most 128 icons."""

    def __init__(self, parent: QListWidget) -> None:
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
        ratio = option.widget.devicePixelRatioF()
        key = category, e.thumbnail, ratio
        if key not in self.icons:
            if len(self.icons) >= 128:
                del self.icons[next(iter(self.icons))]
            self.icons[key] = QIcon(picture(category, e.thumbnail, 48, ratio))
        option.icon = self.icons[key]
        option.decorationSize = QSize(48, 48)
        option.features |= QStyleOptionViewItem.ViewItemFeature.HasDecoration
