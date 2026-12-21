"""Aligned Crossover splitters on a single spanning Qt grid."""

from PySide6.QtCore import QRect, QSettings, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QGridLayout, QWidget

from .arrangements import Arrangement

PROPORTIONS = "diagrams/layout/proportions"
_TOTAL = 10_000
_MARGIN = 3


def _weights(store: QSettings, key: str, defaults: list[int]) -> list[int]:
    raw = store.value(key)
    if isinstance(raw, str) and len(raw) <= 24:
        fields = raw.split()
        if len(fields) == len(defaults) and all(f.isdecimal() for f in fields):
            values = [int(f) for f in fields]
            if min(values) > 0 and sum(values) == _TOTAL:
                return values
    return defaults


class Separator(QWidget):
    """The one-pixel grid gap has a wider, transparent mouse target."""

    def __init__(self, parent: QWidget, grid: "DiagramGrid", columns: bool, index: int):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.grid = grid
        self.columns = columns
        self.index = index
        self.start: tuple[int, list[int]] | None = None
        self.setCursor(
            Qt.CursorShape.SplitHCursor if columns else Qt.CursorShape.SplitVCursor
        )
        self.setToolTip(
            "Drag to resize columns." if columns else "Drag to resize rows."
        )

    def _coordinate(self, event: QMouseEvent) -> int:
        point = event.globalPosition().toPoint()
        return point.x() if self.columns else point.y()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.start = self._coordinate(event), self.grid.sizes(self.columns)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self.start and event.buttons() & Qt.MouseButton.LeftButton:
            origin, sizes = self.start
            self.grid.adjust(self, sizes, self._coordinate(event) - origin)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self.start and event.button() == Qt.MouseButton.LeftButton:
            origin, sizes = self.start
            self.start = None
            self.grid.adjust(self, sizes, self._coordinate(event) - origin)
            if sizes != self.grid.sizes(self.columns):
                self.grid.save(self.columns)


class DiagramGrid(QGridLayout):
    """Share one column boundary across all split rows, including mixed layouts."""

    def __init__(
        self, parent: QWidget, store: QSettings, prefix: str = PROPORTIONS
    ) -> None:
        super().__init__(parent)
        self.prefix = prefix
        self.store = store
        self.arrangement = Arrangement.SINGLE
        self.setContentsMargins(0, 0, 0, 0)
        self.setSpacing(1)
        self.columns = Separator(parent, self, True, 0)
        self.rows = [Separator(parent, self, False, i) for i in range(2)]

    def _key(self, columns: bool) -> str:
        axis = "columns" if columns else "rows"
        return f"{self.prefix}/{self.arrangement.name}/{axis}"

    def configure(self, layout: Arrangement) -> None:
        self.arrangement = layout
        self._restore(False)
        self._restore(True)
        for i in range(len(layout.rows), 3):
            self.setRowStretch(i, 0)
        for handle in [self.columns, *self.rows]:
            handle.start = None
            handle.setVisible(
                any(n == 2 for n, _ in layout.rows)
                if handle.columns
                else handle.index + 1 < len(layout.rows)
            )
            handle.raise_()

    def _restore(self, columns: bool) -> None:
        defaults = (
            [1, 1] if columns else [weight for _, weight in self.arrangement.rows]
        )
        self._apply(columns, _weights(self.store, self._key(columns), defaults))

    def _apply(self, columns: bool, values: list[int]) -> None:
        stretch = self.setColumnStretch if columns else self.setRowStretch
        for i, value in enumerate(values):
            stretch(i, value)

    def save(self, columns: bool) -> None:
        sizes = self.sizes(columns)
        weights = [round(size * _TOTAL / sum(sizes)) for size in sizes]
        weights[-1] += _TOTAL - sum(weights)
        self.store.setValue(self._key(columns), " ".join(map(str, weights)))

    def sizes(self, columns: bool) -> list[int]:
        if columns:
            return [self.cellRect(0, i).width() for i in range(2)]
        return [self.cellRect(i, 0).height() for i in range(len(self.arrangement.rows))]

    def _limits(self, columns: bool) -> list[int]:
        limits = (
            [self.columnMinimumWidth(j) for j in range(2)]
            if columns
            else [0] * len(self.arrangement.rows)
        )
        for row, (count, _) in enumerate(self.arrangement.rows):
            if columns and count == 1:
                continue
            for col in range(count):
                item = self.itemAtPosition(row, col)
                assert item is not None
                minimum = item.minimumSize()
                index = col if columns else row
                size = minimum.width() if columns else minimum.height()
                limits[index] = max(limits[index], size)
        return limits

    def adjust(self, handle: Separator, initial: list[int], delta: int) -> None:
        """Only resize the adjacent pair. Qt enforces individual widget minima."""
        i = handle.index
        limits = self._limits(handle.columns)
        delta = max(limits[i] - initial[i], min(delta, initial[i + 1] - limits[i + 1]))
        sizes = initial.copy()
        sizes[i] += delta
        sizes[i + 1] -= delta
        if sizes != self.sizes(handle.columns):
            self._apply(handle.columns, sizes)
            self.activate()

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        for i, handle in enumerate(self.rows):
            if not handle.isHidden():
                y = self.cellRect(i, 0).bottom() + 1
                handle.setGeometry(
                    rect.left(), y - _MARGIN, rect.width(), 2 * _MARGIN + 1
                )
        if not self.columns.isHidden():
            split = [i for i, (n, _) in enumerate(self.arrangement.rows) if n == 2]
            first = self.cellRect(split[0], 0)
            last = self.cellRect(split[-1], 0)
            self.columns.setGeometry(
                first.right() + 1 - _MARGIN,
                first.top(),
                2 * _MARGIN + 1,
                last.bottom() - first.top() + 1,
            )
