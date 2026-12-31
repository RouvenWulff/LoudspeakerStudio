"""One position's time axis, local selections and interactive delay traces."""

from collections.abc import Callable
from functools import partial
from typing import TYPE_CHECKING
from uuid import UUID

import numpy as np
import pyqtgraph as pg  # type: ignore[import-untyped]
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import QDialog, QToolButton

from loudspeakerstudio.application.delay import Path, Source

from .appearance import Theme
from .curve_styles import REFERENCE, driver, themed
from .result_plots import ResultDiagram
from .spatial_details import result_dialog

if TYPE_CHECKING:
    from loudspeakerstudio.simulation.group_delay import Delay, Mask
    from loudspeakerstudio.simulation.spatial import Real


def _token(path: Path) -> str:
    return f"{path or 'system'}/GROUP"


def _selection(saved: set[str]) -> set[str]:
    """The system token means hidden. Driver tokens mean shown."""
    choices: set[str] = set()
    for token in saved:
        path, _, quantity = token.partition("/")
        if quantity != "GROUP":
            continue
        try:
            choices.add(_token(None if path == "system" else UUID(path)))
        except ValueError:
            continue
    # A formerly derived-only selection would leave the panel blank.
    # An explicit all-hidden selection contains just the system token.
    if choices == {_token(None)} and any(
        item.endswith(("/MINIMUM", "/EXCESS")) for item in saved
    ):
        choices.clear()
    return choices


def _ranges(f: "Real", flag: "Mask") -> str:
    edges = np.flatnonzero(np.diff(np.r_[False, flag, False]))
    spans = [
        f"{f[i]:.5g} Hz" if j == i + 1 else f"{f[i]:.5g}–{f[j - 1]:.5g} Hz"
        for i, j in edges[:12].reshape(-1, 2)
    ]
    if len(edges) > 12:
        spans.append(f"and {len(edges) // 2 - 6} more intervals")
    return ", ".join(spans)


def describe(source: Source, result: "Delay") -> str:
    valid = np.isfinite(result.seconds)
    lines = ["Complex acoustic response"]
    if valid.any():
        lines.append("Available · " + _ranges(source.hz, valid))
    if not valid.all():
        lines.append("Unavailable · " + _ranges(source.hz, ~valid))
        lines.append("A derivative needs valid neighbors on both sides.")
    if result.reduced.any():
        lines.append("Reduced reliability · " + _ranges(source.hz, result.reduced))
    return "\n".join((*lines, "", *source.notes, *result.notes))


class DelayDiagram(ResultDiagram):
    def __init__(self, title: str, unit: str, scale: tuple[int, int, int]) -> None:
        super().__init__(title, unit, scale)
        self.zero = pg.InfiniteLine(pos=0, angle=0, movable=False)
        self.zero.setZValue(-1)
        self.view.addItem(self.zero, ignoreBounds=True)
        self.choices: set[str] = set()
        self.labels: dict[Path, tuple[str, int]] = {}
        self.reports: dict[Path, str] = {}
        self.unavailable: dict[Path, str] = {}
        self.changed: Callable[[], None] | None = None

    def bind(self, button: QToolButton, changed: Callable[[], None]) -> None:
        self.selector.install(button)
        self.menu = button.menu()
        self._menu_key: tuple[object, ...] | None = None
        self.changed = changed
        self.choices = _selection(self.preferences.names())
        self.menu.aboutToShow.connect(self.inspection.clear)
        self.menu.aboutToShow.connect(self.populate)

    def selected(self, key: Path) -> bool:
        # Store deviations from the default, so new drivers start hidden.
        return (key is None) != (_token(key) in self.choices)

    def select(self, key: Path, visible: bool) -> None:
        if self.selected(key) != visible:
            self.choices.symmetric_difference_update({_token(key)})
            self._save()

    def _save(self) -> None:
        self._menu_key = None
        self.preferences.save_hidden(self.choices)
        if self.changed:
            self.changed()

    def show_all(self) -> None:
        for path in self.labels:
            if not self.selected(path):
                self.choices.symmetric_difference_update({_token(path)})
        self._save()

    def populate(self) -> None:
        menu = self.menu
        key = (
            self.theme,
            tuple(self.labels.items()),
            tuple(self.unavailable.items()),
            frozenset(self.choices),
        )
        if self._menu_key == key:
            return
        self._menu_key = key
        menu.clear()
        if self.labels:
            menu.addAction("Show All").triggered.connect(self.show_all)
            menu.addSeparator()
        for path, (name, rank) in self.labels.items():
            icon = QPixmap(16, 5 if path is None else 3)
            icon.fill(
                themed(REFERENCE, self.theme)
                if path is None
                else driver(rank, self.theme)
            )
            label = name.replace("&", "&&")
            if path in self.unavailable:
                label += f" · {self.unavailable[path]}"
            action = menu.addAction(QIcon(icon), label)
            action.setCheckable(True)
            action.setChecked(self.selected(path))
            action.toggled.connect(partial(self.select, path))
        if self.labels:
            menu.addSeparator()
            menu.addAction("Result details…").triggered.connect(self.details)

    def details(self) -> None:
        entries = []
        for path, (label, _) in self.labels.items():
            text = self.reports.get(
                path,
                self.unavailable.get(path, "Select this curve to calculate its delay."),
            )
            entries.append(
                (
                    label,
                    text + "\n\nCheck measurement window, time reference, "
                    "calibration and frequency resolution. Numerical availability "
                    "alone cannot validate a recording.",
                )
            )
        if entries:
            result_dialog(self, "Group Delay result details", "delayDetails", entries)

    def release_results(self) -> None:
        self.dismiss_details()
        self._menu_key = None
        # A standalone workspace can switch types before controller binding.
        if self.selector.curves:
            self.menu.clear()
        self.labels.clear()
        self.unavailable.clear()
        self.reports.clear()
        super().release_results()

    def dismiss_details(self) -> None:
        for dialog in self.findChildren(QDialog, "delayDetails"):
            dialog.close()

    def apply_theme(self, theme: Theme) -> None:
        super().apply_theme(theme)
        ink = QColor(theme.muted)
        ink.setAlpha(145)
        self.zero.setPen(pg.mkPen(ink, width=1))
