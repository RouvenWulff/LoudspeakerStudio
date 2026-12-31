"""Plot-local actions for a version's shared statistical experiment."""

import json
from collections.abc import Callable
from dataclasses import asdict, dataclass
from functools import partial
from secrets import randbelow
from typing import Self

from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import QMenu

from loudspeakerstudio.application.tolerance import DEFAULT_SEED, SAMPLES

from .diagram_selector import DropdownButton
from .submenus import add_submenu, clear_commands

DISPLAY = {50: "50 %", 95: "95 %", 100: "Min/Max", 0: "Individual curves"}
MODEL = (
    "Independent component values, each fixed across frequency. "
    "Uniform covers the full interval. Truncated normal rejects draws outside "
    "±3σ (the tolerance before truncation). Manufacturer limits alone do not "
    "specify a probability distribution. DCR and ESR stay fixed."
)
POINTWISE = (
    "Central pointwise percentiles or observed sample extrema. "
    "No guarantee for an entire curve or a worst case."
)


@dataclass(frozen=True)
class Options:
    shown: bool = False
    selected: bool = False
    monte: bool = True
    samples: int = 1000
    normal: bool = False
    display: int = 95
    fill: bool = True
    seed: int = DEFAULT_SEED

    @classmethod
    def load(cls, store: QSettings, key: str) -> Self:
        try:
            settings = cls(**json.loads(str(store.value(key, "{}"))))
            if (
                any(
                    type(v) is not bool
                    for v in (
                        settings.shown,
                        settings.selected,
                        settings.monte,
                        settings.normal,
                        settings.fill,
                    )
                )
                or type(settings.samples) is not int
                or settings.samples not in SAMPLES
                or type(settings.display) is not int
                or settings.display not in DISPLAY
                or type(settings.seed) is not int
                or not 0 <= settings.seed < 2**63
            ):
                raise ValueError
            return settings
        except (ValueError, TypeError):
            return cls()

    def save(self, store: QSettings, key: str) -> None:
        store.setValue(key, json.dumps(asdict(self)))


class ToleranceButton(DropdownButton):
    def __init__(
        self,
        options: Callable[[], Options],
        apply: Callable[[Options], None],
        extent: Callable[[], str],
    ) -> None:
        super().__init__()
        self.options = options
        self.apply = apply
        self.extent = extent
        self.setObjectName("tolerancePicker")
        self.setText("Tolerances")
        self.setAccessibleName("Tolerances")
        self.setToolTip(MODEL)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setPopupMode(self.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(self)
        self.setMenu(menu)
        menu.setToolTipsVisible(True)
        menu.aboutToShow.connect(self.populate)

    def set_option(self, name: str, value: int | bool, _checked: bool = False) -> None:
        values = asdict(self.options())
        values[name] = value
        self.apply(Options(**values))

    def _choice(
        self,
        title: str,
        name: str,
        choices: tuple[tuple[int | bool, str], ...],
        tip: str = "",
    ) -> None:
        menu = add_submenu(self.menu(), title)
        menu.setToolTipsVisible(True)
        for value, text in choices:
            action = menu.addAction(text)
            action.setCheckable(True)
            action.setChecked(value == getattr(self.options(), name))
            if tip:
                action.setToolTip(tip)
            action.triggered.connect(partial(self.set_option, name, value))

    def populate(self) -> None:
        menu = self.menu()
        clear_commands(menu)
        state = self.options()
        show = menu.addAction("Show tolerances")
        show.setCheckable(True)
        show.setChecked(state.shown)
        show.setToolTip("Vary principal values only. DCR and ESR remain fixed.")
        show.toggled.connect(partial(self.set_option, "shown"))
        menu.addSeparator()
        self._choice(
            "Scope",
            "selected",
            ((True, "Selected component"), (False, "All components")),
        )
        if state.selected:
            fill = menu.addAction("Shade between endpoints")
            fill.setCheckable(True)
            fill.setChecked(state.fill)
            fill.setToolTip("Traces follow component values and can cross.")
            fill.toggled.connect(partial(self.set_option, "fill"))
            return
        self._choice(
            "Method",
            "monte",
            ((False, "Limit combinations"), (True, "Monte Carlo")),
            "Limit combinations includes the nominal case and all corners. "
            "Interior extrema may lie outside this envelope.",
        )
        if not state.monte:
            menu.addAction(self.extent()).setEnabled(False)
            return
        self._choice("Samples", "samples", tuple((n, f"{n:,}") for n in SAMPLES))
        self._choice(
            "Distribution",
            "normal",
            ((False, "Uniform"), (True, "Truncated normal")),
            MODEL,
        )
        self._choice("Display", "display", tuple(DISPLAY.items()), POINTWISE)
        menu.addSeparator()
        menu.addAction("New sample", self._resample)
        menu.addAction(f"Seed {state.seed} · PCG64").setEnabled(False)

    def _resample(self) -> None:
        self.set_option(
            "seed", (self.options().seed + 1 + randbelow(2**63 - 1)) % (2**63)
        )
