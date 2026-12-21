"""Persist user-adjusted workspace proportions independently of projects."""

from PySide6.QtCore import QEvent, QObject, QSettings, Qt
from PySide6.QtWidgets import QSplitter, QStyle

from .driver_images import FILES
from .driver_toolbar import DriverToolbar


class SplitPreference(QObject):
    """Scale saved pane weights to the available span, letting Qt enforce minima."""

    def __init__(
        self,
        splitter: QSplitter,
        settings: QSettings,
        key: str,
        defaults: tuple[int, ...],
    ) -> None:
        super().__init__(splitter)
        self.splitter = splitter
        self.settings = settings
        self.defaults = defaults
        self.load(key)
        splitter.splitterMoved.connect(self._remember)
        splitter.installEventFilter(self)

    def load(self, key: str) -> None:
        self.key = f"workspace/{key}"
        self.preferred: tuple[int, ...] | None = None
        raw = str(self.settings.value(self.key, "")).split()
        if len(raw) == len(self.defaults) and all(
            0 < len(s) <= 7 and s.isascii() and s.isdigit() and int(s) > 0 for s in raw
        ):
            self.preferred = tuple(map(int, raw))

    def _remember(self) -> None:
        self.remember(tuple(self.splitter.sizes()))

    def remember(self, sizes: tuple[int, ...]) -> None:
        if all(sizes) and sizes != self.preferred:
            self.preferred = sizes
            self.settings.setValue(self.key, " ".join(map(str, sizes)))

    def restore(self) -> None:
        split = self.splitter
        weights = self.preferred or self.defaults
        span = (
            split.width()
            if split.orientation() == Qt.Orientation.Horizontal
            else split.height()
        )
        span -= split.handleWidth() * (len(weights) - 1)
        if span > 0:
            sizes = [round(span * w / sum(weights)) for w in weights[:-1]]
            split.setSizes([*sizes, span - sum(sizes)])

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        # A temporary clamp in a small window must not become the next preference.
        if self.preferred and event.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            self.restore()
        return False

    def reset(self) -> None:
        self.settings.remove(self.key)
        self.preferred = None
        self.restore()


class DriverColumns(SplitPreference):
    """One preference for the project splitter and the nested library splitters."""

    PANEL_MIN = 410
    DEFAULTS = (20, 38, 42)

    def __init__(self, splitter: QSplitter, settings: QSettings) -> None:
        self.list_min = DriverToolbar.library_width()
        self.last: tuple[int, tuple[int, ...] | None] | None = None
        super().__init__(splitter, settings, "drivers", self.DEFAULTS)

    def widths(self, width: int) -> list[int]:
        handle = self.splitter.handleWidth()
        span = width - 2 * handle
        weights = self.preferred or self.defaults
        left, middle = (round(span * w / sum(weights)) for w in weights[:2])
        if self.preferred is None and span >= self.list_min + 2 * self.PANEL_MIN:
            # The library uses three fifths of the free input space for
            # classification. Include the arrow, padding and both borders.
            metrics = self.splitter.fontMetrics()
            measure = metrics.horizontalAdvance
            field = max(map(measure, FILES)) + 22 + 2 * (6 + 1) + 6
            labels = max(measure("Manufacturer"), measure("Classification"))
            labels += measure("Nominal impedance") + measure("Ω")
            bar = self.splitter.style().pixelMetric(
                QStyle.PixelMetric.PM_ScrollBarExtent
            )
            middle = max(middle, labels + 24 + 4 * 8 + bar + round(field * 5 / 3))
        return self._fit(span, left, middle)

    def _fit(self, span: int, left: int, middle: int) -> list[int]:
        if span >= self.list_min + 2 * self.PANEL_MIN:
            properties = measurements = self.PANEL_MIN
        else:
            # At compact widths only the list is shared. Respect native
            # Project Drivers minima while the library stacks its editors.
            editor, plots = self.splitter.widget(1), self.splitter.widget(2)
            assert editor is not None and plots is not None
            properties = editor.minimumSizeHint().width()
            measurements = plots.minimumSizeHint().width()
        left = min(max(left, self.list_min), span - properties - measurements)
        middle = min(max(middle, properties), span - left - measurements)
        return [left, middle, span - left - middle]

    def _remember(self) -> None:
        split = self.splitter
        sizes = split.sizes()
        if sum(sizes) < self.list_min + 2 * self.PANEL_MIN:
            return
        adjusted = self._fit(sum(sizes), sizes[0], sizes[1])
        if adjusted != sizes:
            split.setSizes(adjusted)
        self.remember(tuple(adjusted))
        self.last = split.width(), self.preferred

    def restore(self) -> None:
        split = self.splitter
        state = split.width(), self.preferred
        if state != self.last:
            self.last = state
            sizes = self.widths(split.width())
            if sizes != split.sizes():
                split.setSizes(sizes)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            self.restore()
        return False

    def reset(self) -> None:
        self.last = None
        super().reset()


class MeasurementRows(SplitPreference):
    """Use one plot/inventory ratio and the project inventory's minimum height."""

    def __init__(self, project: QSplitter, settings: QSettings) -> None:
        self.library: QSplitter | None = None
        self.last: dict[QSplitter, tuple[int, tuple[int, ...] | None, int]] = {}
        super().__init__(project, settings, "measurements", (70, 30))

    def share(self, library: QSplitter) -> None:
        self.library = library
        library.splitterMoved.connect(self._remember)
        library.installEventFilter(self)

    def _remember(self) -> None:
        split = self.sender()
        if isinstance(split, QSplitter):
            self.remember(tuple(split.sizes()))
            self.last[split] = self._state(split)

    def _state(self, split: QSplitter) -> tuple[int, tuple[int, ...] | None, int]:
        inventory = self.splitter.widget(1)
        assert inventory
        return split.height(), self.preferred, inventory.minimumHeight()

    def _apply(self, split: QSplitter) -> None:
        state = self._state(split)
        if self.last.get(split) == state:
            return
        self.last[split] = state
        if split is self.library:
            lower = split.widget(1)
            assert lower
            lower.setMinimumHeight(state[2])
        span = split.height() - split.handleWidth()
        weights = self.preferred or self.defaults
        top = round(span * weights[0] / sum(weights))
        if span > 0 and split.sizes() != [top, span - top]:
            split.setSizes([top, span - top])

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if isinstance(watched, QSplitter) and event.type() in (
            QEvent.Type.Resize,
            QEvent.Type.Show,
        ):
            self._apply(watched)
        return False

    def restore(self) -> None:
        self.last.clear()
        self._apply(self.splitter)
        if self.library is not None:
            self._apply(self.library)
