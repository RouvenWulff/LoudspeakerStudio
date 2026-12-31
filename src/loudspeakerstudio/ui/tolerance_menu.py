"""Crossover SPL overlays, shared by a version's Curves menus."""

import json
from collections.abc import Callable
from dataclasses import asdict, dataclass
from functools import partial
from secrets import randbelow
from typing import Self

from PySide6.QtCore import QSettings
from PySide6.QtGui import QActionGroup
from PySide6.QtWidgets import QMenu, QStyle

from loudspeakerstudio.application.tolerance import DEFAULT_SEED, SAMPLES

from .submenus import add_submenu

DISPLAY = {50: "50%", 95: "95%", 100: "Sample Min/Max", 0: "Individual curves"}
MODEL = (
    "Independent component values, each fixed across frequency. "
    "Uniform covers the full interval. Truncated normal rejects draws outside "
    "±3σ (the tolerance before truncation). Manufacturer limits alone do not "
    "specify a probability distribution. DCR and ESR stay fixed."
)
POINTWISE = (
    "Pointwise central percentiles or observed sample extrema. "
    "No guarantee for an entire curve or a worst case."
)


@dataclass(frozen=True)
class Options:
    selected: bool = False
    monte: bool = False
    worst: bool = False
    samples: int = 1000
    normal: bool = False
    display: int = 95
    seed: int = DEFAULT_SEED

    @classmethod
    def load(cls, store: QSettings, key: str) -> Self:
        try:
            values = json.loads(str(store.value(key, "{}")))
            if not isinstance(values, dict):
                return cls()
            if "shown" in values:
                # The original menu could show only one overlay. Never infer
                # consent for a continuous search from the old corners mode.
                shown = values.pop("shown")
                fill = values.pop("fill", True)
                selected = values.get("selected", False)
                monte = values.get("monte", True)
                if "worst" in values or any(
                    type(v) is not bool for v in (shown, fill, selected, monte)
                ):
                    return cls()
                values["selected"] = shown and selected
                values["monte"] = shown and not selected and monte
            settings = cls(**values)
            if (
                any(
                    type(v) is not bool
                    for v in (
                        settings.selected,
                        settings.monte,
                        settings.worst,
                        settings.normal,
                    )
                )
                or type(settings.samples) is not int
                or settings.samples not in SAMPLES
                or type(settings.display) is not int
                or settings.display not in DISPLAY
                or type(settings.seed) is not int
                or not 0 <= settings.seed < 2**63
            ):
                return cls()
            return settings
        except (ValueError, TypeError):
            return cls()

    def save(self, store: QSettings, key: str) -> None:
        store.setValue(key, json.dumps(asdict(self)))


def _section(menu: QMenu, title: str) -> None:
    if menu.style().styleHint(QStyle.StyleHint.SH_Menu_SupportsSections):
        menu.addSection(title)
    else:
        # Some native styles paint addSection as an unlabeled separator.
        if not menu.isEmpty():
            menu.addSeparator()
        menu.addAction(title).setEnabled(False)


def add_tolerances(
    menu: QMenu,
    current: Callable[[], Options],
    apply: Callable[[Options], None],
) -> None:
    """Append independent toggles below the regular SPL traces."""

    def change(name: str, value: int | bool, _checked: bool = False) -> None:
        state = current()
        if getattr(state, name) == value:
            return
        values = asdict(state)
        values[name] = value
        apply(Options(**values))

    def resample() -> None:
        change("seed", (current().seed + 1 + randbelow(2**63 - 1)) % (2**63))

    menu.setToolTipsVisible(True)
    state = current()
    _section(menu, "Component Tolerances")
    for title, field, tip in (
        (
            "Selected Component",
            "selected",
            "Vary only the selected R, L or C. The dashed lines follow its "
            "component limits and may cross. DCR and ESR remain fixed.",
        ),
        ("Monte Carlo", "monte", MODEL),
        (
            "Estimated Worst Case",
            "worst",
            "Continuous search across all active positive tolerances. "
            "Numerical estimates at each frequency, without guaranteed bounds. "
            "DCR and ESR remain fixed. Uncheck to stop the search.",
        ),
    ):
        action = menu.addAction(title)
        action.setCheckable(True)
        action.setChecked(getattr(state, field))
        action.setToolTip(tip)
        action.toggled.connect(partial(change, field))

    if not state.monte:
        return
    settings = add_submenu(menu, f"Monte Carlo · {state.samples:,} samples")
    settings.setToolTipsVisible(True)
    for group, field, choices, tip in (
        ("Samples", "samples", tuple((n, f"{n:,}") for n in SAMPLES), MODEL),
        (
            "Distribution",
            "normal",
            ((False, "Uniform"), (True, "Truncated normal")),
            MODEL,
        ),
        ("Display", "display", tuple(DISPLAY.items()), POINTWISE),
    ):
        _section(settings, group)
        exclusive = QActionGroup(settings)
        for value, label in choices:
            option = settings.addAction(label)
            exclusive.addAction(option)
            option.setCheckable(True)
            option.setChecked(value == getattr(state, field))
            option.setToolTip(tip)
            option.triggered.connect(partial(change, field, value))
    settings.addSeparator()
    settings.addAction("New sample", resample).setToolTip(
        f"Change the current seed ({state.seed} · PCG64)."
    )
