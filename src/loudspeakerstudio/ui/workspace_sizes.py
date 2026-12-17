"""Persist user-adjusted workspace proportions independently of projects."""

from PySide6.QtCore import QEvent, QObject, QSettings, Qt
from PySide6.QtWidgets import QSplitter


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
        self.key = f"workspace/{key}"
        self.defaults = defaults
        self.preferred: tuple[int, ...] | None = None
        raw = str(settings.value(self.key, "")).split()
        if len(raw) == len(defaults) and all(
            0 < len(s) <= 7 and s.isascii() and s.isdigit() and int(s) > 0 for s in raw
        ):
            self.preferred = tuple(map(int, raw))
        splitter.splitterMoved.connect(self._remember)
        splitter.installEventFilter(self)

    def _remember(self) -> None:
        sizes = tuple(self.splitter.sizes())
        if all(sizes):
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
