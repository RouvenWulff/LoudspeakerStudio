"""Presentation-only trailing delay for a diagram's current request."""

from time import monotonic_ns

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QLabel, QWidget

UPDATE_DELAY_MS = 500
UPDATING = "Updating…"
_NS_PER_MS = 1_000_000


class UpdateIndicator(QLabel):
    """Keep one deadline across worker, aggregate and raster stages."""

    def __init__(self, panel: QWidget, overlay: QWidget) -> None:
        super().__init__(UPDATING, overlay)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAutoFillBackground(True)
        self.move(6, 6)
        self.hide()
        self._panel = panel
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self._expire)
        self._deadline: int | None = None
        self.waiting = False
        self.intermediate = False

    def restart(self, start: int) -> None:
        """Only a new edit or a new context moves the deadline."""
        self.hide()
        self._timer.stop()
        self._deadline = start + UPDATE_DELAY_MS * _NS_PER_MS
        if self.waiting:
            self._arm()

    def wait(self) -> None:
        if self.waiting:
            return
        if self._deadline is None:
            self.restart(monotonic_ns())
        self.waiting = True
        self._panel.setAccessibleDescription(UPDATING)
        self._arm()

    def _arm(self) -> None:
        assert self._deadline is not None
        remaining = self._deadline - monotonic_ns()
        self._timer.start(max(0, (remaining + _NS_PER_MS - 1) // _NS_PER_MS))

    def _expire(self) -> None:
        if self.waiting and self._deadline is not None:
            if monotonic_ns() < self._deadline:
                self._arm()
                return
            self.adjustSize()
            self.show()

    def finish(self) -> None:
        self._deadline = None
        self.intermediate = False
        if self.waiting:
            self.waiting = False
            self._timer.stop()
            self.hide()
            self._panel.setAccessibleDescription("")
