"""Crossover-only commands."""

from functools import partial
from typing import TYPE_CHECKING
from uuid import UUID

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QHBoxLayout, QMenu, QToolButton, QWidget

from .appearance import ICON_SIZE, Theme, symbol
from .comparison import version_label
from .diagram_selector import DropdownButton
from .driver_assignment import driver_names
from .spatial_details import METRICS, NAMES

if TYPE_CHECKING:
    from .main_window import MainWindow


class ComparisonControls(QWidget):
    def __init__(self, window: "MainWindow") -> None:
        super().__init__()
        self.shell = window
        self.session = window.session
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(1)
        self.buttons = []
        for title, tip in (
            ("Compare", "Compare up to three crossover versions."),
            ("Set Reference", "Keep the current crossover as a temporary reference."),
            ("Restore", "Restore the reference state and end the comparison."),
            ("Clear", "Keep current changes and remove the temporary reference."),
        ):
            b = DropdownButton() if title == "Compare" else QToolButton()
            b.setAutoRaise(True)
            b.setIconSize(QSize(ICON_SIZE, ICON_SIZE))
            b.setText(title)
            b.setAccessibleName(title)
            b.setToolTip(title + " — " + tip)
            b.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            self.buttons.append(b)
        compare, set_ref, restore, clear = self.buttons
        for button in (set_ref, restore, clear, compare):
            row.addWidget(button)
        self.menu = QMenu(compare)
        self.menu.setToolTipsVisible(True)
        compare.setMenu(self.menu)
        compare.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.menu.aboutToShow.connect(self.populate)
        set_ref.clicked.connect(lambda: self.command("set"))
        restore.clicked.connect(lambda: self.command("restore"))
        clear.clicked.connect(lambda: self.command("clear"))
        self._key: object = None

    def command(self, name: str) -> None:
        self.shell._finish_edits()
        operation = {
            "set": self.session.set_reference,
            "restore": self.session.restore_reference,
            "clear": self.session.clear_reference,
        }[name]
        self.shell._edit(operation)
        self.shell.drivers.refresh()

    def populate(self) -> None:
        for child in self.menu.findChildren(QMenu):
            child.deleteLater()
        self.menu.clear()
        s = self.session
        ids = s.comparisons
        self.menu.addSection(f"Versions   {1 + len(ids)} / 3")
        for version in s.project.crossover_versions.versions:
            uid = version.version_id
            active = uid == s.project.active_version.version_id
            name = self.fontMetrics().elidedText(
                version_label(s.project, uid), Qt.TextElideMode.ElideMiddle, 260
            )
            action = self.menu.addAction(
                name.replace("&", "&&") + ("  (active)" if active else "")
            )
            action.setToolTip(version_label(s.project, uid))
            action.setCheckable(True)
            action.setChecked(active or uid in ids)
            action.setEnabled(not active and (uid in ids or len(ids) < 2))
            action.toggled.connect(partial(self.toggle, uid))
        self.menu.addAction(
            "Clear comparison selection", lambda: s.compare(())
        ).setEnabled(bool(ids))
        curves = self.menu.addMenu("SPL, Phase and Group Delay")
        overlay = self.shell.results.overlays
        for driver, name in [
            (None, "System"),
            *driver_names(s.project, electrical=True).items(),
        ]:
            action = curves.addAction(
                self.fontMetrics()
                .elidedText(name, Qt.TextElideMode.ElideRight, 260)
                .replace("&", "&&")
            )
            action.setCheckable(True)
            action.setChecked(driver == overlay.driver)
            action.triggered.connect(partial(overlay.select, driver))

        metrics = self.menu.addMenu("Spinorama")
        for metric in METRICS:
            action = metrics.addAction(NAMES.get(metric, metric))
            action.setCheckable(True)
            action.setChecked(overlay.metric == metric)
            action.triggered.connect(partial(overlay.choose_metric, metric))
        angles = self.menu.addMenu("Directivity angles")
        choices = set(overlay.angles)
        for trace in self.shell.results.direction_menus.values():
            choices.update(trace.available)
        for angle in sorted(choices):
            action = angles.addAction(f"{angle:g}°")
            action.setCheckable(True)
            action.setChecked(angle in overlay.angles)
            action.toggled.connect(partial(overlay.choose_angle, angle))

    def toggle(self, uid: UUID, checked: bool) -> None:
        ids = self.session.comparisons
        self.session.compare(
            (*ids, uid) if checked else tuple(i for i in ids if i != uid)
        )

    def sync(self, theme: Theme) -> None:
        s = self.session
        ref = s.reference is not None
        key = (theme, ref)
        if self._key == key:
            return
        self._key = key
        for i, (button, icon) in enumerate(
            zip(self.buttons, ("compare", "reference", "restore", "clear"), strict=True)
        ):
            button.setIcon(symbol(icon, theme))
            button.setVisible(i == 0 or (i == 1) != ref)
