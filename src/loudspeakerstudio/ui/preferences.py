"""Local scientific choices, visual filters and desktop geometry."""

from collections.abc import Callable
from enum import StrEnum

from PySide6.QtCore import QRect, QSettings, QSize, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from loudspeakerstudio.application.spatial import SpatialSettings
from loudspeakerstudio.models import MeasurementPlane
from loudspeakerstudio.simulation.partial import LW_PARTIAL, PARTIAL_NAMES

_OPTIONAL = frozenset(PARTIAL_NAMES) - {LW_PARTIAL}


class Appearance(StrEnum):
    """The user's choice, independent of the current desktop colors."""

    SYSTEM = "system"
    LIGHT = "light"
    DARK = "dark"

    @classmethod
    def restore(cls, store: QSettings) -> "Appearance":
        value = store.value("appearance/preference")
        try:
            return cls(value) if isinstance(value, str) else cls.SYSTEM
        except ValueError:
            return cls.SYSTEM

    def save(self, store: QSettings) -> None:
        store.setValue("appearance/preference", self.value)


class Side(StrEnum):
    BOTH = "Both"
    POSITIVE = "Positive"
    NEGATIVE = "Negative"


def _enabled(store: QSettings, key: str) -> bool:
    value = store.value(key)
    return value is True or value == "true"


_OPTIONS = (
    (
        "horizontal",
        "Assume horizontal symmetry",
        "System reflection for legacy drivers only. "
        "Individual Horizontal Symmetry settings take priority.",
    ),
    (
        "vertical",
        "Assume vertical symmetry",
        "Mirror missing vertical directions from the opposite side of the system.",
    ),
    (
        "rearE90v1",
        "Estimate rear radiation",
        "Experimental E90 estimates rear energy for conventional, mostly "
        "forward-radiating loudspeakers with sufficient front coverage. "
        "It supplies no rear curves or phase.",
    ),
)


def _settings(horizontal: bool, vertical: bool, rear: bool) -> SpatialSettings:
    return SpatialSettings(horizontal=horizontal, vertical=vertical, estimate_rear=rear)


class Preferences:
    """One live configuration for all designs in this application window."""

    def __init__(
        self,
        store: QSettings,
        recalculate: Callable[[], None],
        redraw: Callable[[MeasurementPlane], None],
    ) -> None:
        self.store = store
        self.recalculate = recalculate
        self.redraw = redraw
        self.spatial = _settings(
            *(_enabled(store, "spatial/" + key) for key, *_ in _OPTIONS)
        )
        self.sides: dict[MeasurementPlane, Side] = {}
        for plane in MeasurementPlane:
            try:
                self.sides[plane] = Side(store.value("directivity/" + plane.name))
            except ValueError:
                self.sides[plane] = Side.POSITIVE

    def _names(self, key: str) -> set[str]:
        values = self.store.value(key)
        # QSettings INI stores a one-element string list as a scalar.
        if isinstance(values, str):
            return {values} if values else set()
        if isinstance(values, list) and all(isinstance(v, str) for v in values):
            return set(values)
        return set()

    def hidden_spinorama(self, prefix: str = "") -> set[str]:
        return self._names(prefix + "spinorama/hidden")

    def spinorama_selection(self, prefix: str = "") -> set[str]:
        # Old profiles contain only explicit hides. Missing optional keys
        # default off without changing any saved regular curve selection.
        return self.hidden_spinorama(prefix) | set(
            _OPTIONAL - self._names(prefix + "spinorama/shownOptional")
        )

    def save_spinorama_selection(self, hidden: set[str], prefix: str = "") -> None:
        self.save_hidden_spinorama(hidden - _OPTIONAL, prefix)
        self.store.setValue(
            prefix + "spinorama/shownOptional", sorted(_OPTIONAL - hidden)
        )

    def save_hidden_spinorama(self, hidden: set[str], prefix: str = "") -> None:
        self.store.setValue(prefix + "spinorama/hidden", sorted(hidden))

    def set_side(self, plane: MeasurementPlane, side: Side) -> None:
        if self.sides[plane] != side:
            self.sides[plane] = side
            self.store.setValue("directivity/" + plane.name, side.value)
            self.redraw(plane)

    def set_spatial(self, settings: SpatialSettings) -> None:
        if self.spatial == settings:
            return
        self.spatial = settings
        values = (settings.horizontal, settings.vertical, settings.estimate_rear)
        for (key, *_), value in zip(_OPTIONS, values, strict=True):
            self.store.setValue("spatial/" + key, value)
        self.recalculate()

    def edit(self, parent: QWidget) -> None:
        dialog = QDialog(parent)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.setWindowTitle("Spatial Calculation Settings")
        layout = QVBoxLayout(dialog)

        boxes = []
        s = self.spatial
        for (_, title, description), value in zip(
            _OPTIONS, (s.horizontal, s.vertical, s.estimate_rear), strict=True
        ):
            box = QCheckBox(title)
            box.setChecked(value)
            layout.addWidget(box)
            boxes.append(box)
            box.setToolTip(description)
            box.setAccessibleDescription(description)
        note = QLabel(
            "E90 estimates rear energy for mainly\nforward-radiating loudspeakers."
        )
        note.setToolTip(
            "Local to this app. See Curves → Result details for limitations."
        )
        layout.addWidget(note)
        actions = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        actions.accepted.connect(dialog.accept)
        actions.rejected.connect(dialog.reject)
        dialog.accepted.connect(
            lambda: self.set_spatial(_settings(*(b.isChecked() for b in boxes)))
        )
        layout.addWidget(actions)
        dialog.open()


def visible_rect(saved: QRect, screens: list[QRect], minimum: QSize) -> QRect:
    """Choose the largest intersection in device-independent desktop coordinates."""

    def area(screen: QRect) -> int:
        common = screen.intersected(saved)
        return common.width() * common.height() if common.isValid() else 0

    screen = max(screens, key=area)
    rect = QRect(saved)
    if not saved.isValid() or saved.size().expandedTo(minimum) != saved.size():
        rect = QRect(
            0,
            0,
            min(1560, int(screen.width() * 0.92)),
            min(980, int(screen.height() * 0.88)),
        )
    rect.setSize(rect.size().boundedTo(screen.size()).expandedTo(minimum))
    if not area(screen) or rect.size() != saved.size():
        rect.moveCenter(screen.center())
    rect.moveLeft(
        max(screen.left(), min(rect.left(), screen.right() - rect.width() + 1))
    )
    rect.moveTop(
        max(screen.top(), min(rect.top(), screen.bottom() - rect.height() + 1))
    )
    return rect


def restore_window(window: QWidget, store: QSettings) -> None:
    saved = store.value("window/normal")
    screens = [s.availableGeometry() for s in QGuiApplication.screens()]
    window.setGeometry(
        visible_rect(
            saved if isinstance(saved, QRect) else QRect(),
            screens,
            window.minimumSize(),
        )
    )
    if _enabled(store, "window/maximized"):
        window.setWindowState(Qt.WindowState.WindowMaximized)


def save_window(window: QWidget, store: QSettings) -> None:
    normal = window.normalGeometry()
    if normal.isValid():
        store.setValue("window/normal", normal)
    store.setValue("window/maximized", window.isMaximized())
