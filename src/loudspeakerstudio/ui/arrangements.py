"""Local arrangements of the six stable Crossover positions."""

from enum import StrEnum

from PySide6.QtCore import QSettings

from .diagram_layout import DEFAULTS, LEGACY_DEFAULTS, Kind, Position, assignment


class Arrangement(StrEnum):
    GRID = "2 × 3"
    FOUR = "2 × 2"
    ONE_FOUR = "1 + 4"
    ONE_TWO = "1 + 2"
    TWO_ONE = "2 + 1"
    THREE = "1 × 3"
    TWO = "1 × 2"
    SINGLE = "1 × 1"

    @property
    def rows(self) -> tuple[tuple[int, int], ...]:
        """Number of plots and relative height per row, in reading order."""
        return _ROWS[self]

    def cells(self, maximum: Position | None) -> dict[Position, tuple[int, int, int]]:
        """Map visible slots to row, column and column span."""
        if maximum is not None:
            return {maximum: (0, 0, 2)}
        slots = iter(Position)
        return {
            next(slots): (row, column, 2 // count)
            for row, (count, _) in enumerate(self.rows)
            for column in range(count)
        }


_ROWS = {
    Arrangement.GRID: ((2, 1), (2, 1), (2, 1)),
    Arrangement.FOUR: ((2, 1), (2, 1)),
    Arrangement.ONE_FOUR: ((1, 4), (2, 3), (2, 3)),
    Arrangement.ONE_TWO: ((1, 3), (2, 2)),
    Arrangement.TWO_ONE: ((2, 2), (1, 3)),
    Arrangement.THREE: ((1, 1), (1, 1), (1, 1)),
    Arrangement.TWO: ((1, 1), (1, 1)),
    Arrangement.SINGLE: ((1, 1),),
}


DEFAULT_LAYOUT = Arrangement.ONE_TWO
LAYOUT_KEY = "diagrams/layout/selection"


def restore_layout(store: QSettings) -> tuple[Arrangement, dict[Position, Kind]]:
    """Recognize sparse historical layouts without writing fresh preferences."""
    choices = {}
    for pos in Position:
        value = store.value(assignment(pos))
        if isinstance(value, str) and value in Kind:
            choices[pos] = Kind(value)
    name = store.value(LAYOUT_KEY)
    if store.contains(LAYOUT_KEY):
        # A damaged selection in a modern profile still has modern defaults.
        if isinstance(name, str) and name in Arrangement.__members__:
            return Arrangement[name], DEFAULTS | choices
        return DEFAULT_LAYOUT, DEFAULTS | choices

    # Before layout selection was saved, a single explicit type could be
    # the only difference from the six-cell grid. Also preserve evidence
    # of edits to legacy plots which would otherwise move or disappear.
    previous = tuple(
        f"diagrams/positions/{pos}/{kind}/"
        for pos, kind in LEGACY_DEFAULTS.items()
        if DEFAULTS[pos] != kind
    )
    if choices or any(
        key.startswith((*previous, "spinorama/", "directivity/"))
        for key in store.allKeys()
    ):
        for pos, kind in LEGACY_DEFAULTS.items():
            if pos not in choices and DEFAULTS[pos] != kind:
                store.setValue(assignment(pos), kind.value)
        store.setValue(LAYOUT_KEY, Arrangement.GRID.name)
        return Arrangement.GRID, LEGACY_DEFAULTS | choices
    return DEFAULT_LAYOUT, DEFAULTS.copy()
