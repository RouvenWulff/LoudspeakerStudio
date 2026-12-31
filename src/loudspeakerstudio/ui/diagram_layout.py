"""Stable crossover positions and local presentation settings."""

import json
from dataclasses import replace
from enum import StrEnum
from uuid import UUID

from PySide6.QtCore import QSettings

from .diagram_view import SPL_BOUNDS, DiagramView, Limits
from .preferences import Side


class Position(StrEnum):
    TOP_LEFT = "top-left"
    TOP_RIGHT = "top-right"
    MIDDLE_LEFT = "middle-left"
    MIDDLE_RIGHT = "middle-right"
    BOTTOM_LEFT = "bottom-left"
    BOTTOM_RIGHT = "bottom-right"


class Kind(StrEnum):
    SPL = "spl"
    PHASE = "acoustic-phase"
    IMPEDANCE = "impedance"
    SPINORAMA = "spinorama"
    HORIZONTAL = "horizontal-directivity"
    VERTICAL = "vertical-directivity"
    HORIZONTAL_SONOGRAM = "horizontal-sonogram"
    VERTICAL_SONOGRAM = "vertical-sonogram"
    DELAY = "group-delay"
    SENSITIVITY = "sensitivity"


DEFAULTS = {
    Position.TOP_LEFT: Kind.SPL,
    Position.TOP_RIGHT: Kind.HORIZONTAL,
    Position.MIDDLE_LEFT: Kind.IMPEDANCE,
    Position.MIDDLE_RIGHT: Kind.PHASE,
    Position.BOTTOM_LEFT: Kind.SPINORAMA,
    Position.BOTTOM_RIGHT: Kind.HORIZONTAL_SONOGRAM,
}

# These pairs own the historical, unscoped curve and direction settings.
LEGACY_DEFAULTS = {
    Position.TOP_LEFT: Kind.SPL,
    Position.TOP_RIGHT: Kind.PHASE,
    Position.MIDDLE_LEFT: Kind.IMPEDANCE,
    Position.MIDDLE_RIGHT: Kind.SPINORAMA,
    Position.BOTTOM_LEFT: Kind.HORIZONTAL,
    Position.BOTTOM_RIGHT: Kind.VERTICAL,
}


def assignment(position: Position) -> str:
    return f"diagrams/positions/{position}/type"


def _pair(value: object) -> Limits:
    if (
        not isinstance(value, list)
        or len(value) != 2
        or any(type(v) not in (int, float) for v in value)
    ):
        raise ValueError("Invalid range")
    return float(value[0]), float(value[1])


class Presentation:
    """One position and type. Never persist data-derived automatic limits."""

    def __init__(self, store: QSettings, position: Position, kind: Kind) -> None:
        self.store = store
        self.prefix = f"diagrams/positions/{position}/{kind}/"
        self.original = LEGACY_DEFAULTS[position] == kind

    def side(self) -> Side:
        try:
            return Side(self.store.value(self.prefix + "side"))
        except ValueError:
            return Side.POSITIVE

    def save_side(self, side: Side) -> None:
        self.store.setValue(self.prefix + "side", side.value)

    def names(self) -> set[str]:
        values = self.store.value(self.prefix + "hidden")
        if isinstance(values, str):
            return {values} if values else set()
        if isinstance(values, list):
            return {v for v in values if isinstance(v, str)}
        return set()

    def drivers(self) -> set[UUID | None]:
        hidden: set[UUID | None] = set()
        for value in self.names():
            try:
                hidden.add(None if value == "sum" else UUID(value))
            except ValueError:
                continue
        return hidden

    def angles(self) -> set[float]:
        hidden = set[float]()
        for value in self.names():
            try:
                angle = float(value)
            except ValueError:
                continue
            if -180 < angle <= 180:
                hidden.add(angle)
        return hidden

    def save_hidden[T](self, hidden: set[T]) -> None:
        self.store.setValue(
            self.prefix + "hidden",
            sorted("sum" if k is None else str(k) for k in hidden),
        )

    def save_view(self, state: DiagramView, automatic: bool) -> None:
        data = {
            "frequency": state.frequency,
            "magnitude": None if automatic else state.magnitude,
            "phase": None if state.auto_phase else state.phase,
            "show_phase": state.show_phase,
            "directivity": state.directivity,
        }
        self.store.setValue(self.prefix + "view", json.dumps(data, allow_nan=False))

    def view(self, default: DiagramView, *, can_fit: bool) -> tuple[DiagramView, bool]:
        raw = self.store.value(self.prefix + "view")
        if not isinstance(raw, str) or len(raw) > 1024:
            return default, can_fit
        try:
            data = json.loads(raw)
            if not isinstance(data, dict) or not isinstance(data["show_phase"], bool):
                raise ValueError("Invalid view")
            automatic = can_fit and data["magnitude"] is None
            auto_phase = data["phase"] is None
            view = replace(
                default,
                frequency=_pair(data["frequency"]),
                magnitude=default.magnitude if automatic else _pair(data["magnitude"]),
                phase=default.phase if auto_phase else _pair(data["phase"]),
                auto_phase=auto_phase,
                show_phase=default.impedance and data["show_phase"],
                directivity=_pair(data["directivity"]) if default.directivity else None,
            )
        except (ValueError, KeyError, OverflowError, RecursionError):
            return default, can_fit
        return view, automatic


def save_range(store: QSettings, key: str, bounds: Limits) -> None:
    store.setValue(key, json.dumps(bounds, allow_nan=False))


def read_range(store: QSettings, key: str, *, frequency: bool = False) -> Limits | None:
    """Apply the same range validation to local and shared settings."""
    raw = store.value(key)
    if not isinstance(raw, str) or len(raw) > 128:
        return None
    try:
        pair = _pair(json.loads(raw))
        if frequency:
            return DiagramView(SPL_BOUNDS, frequency=pair).frequency
        return DiagramView(pair).magnitude
    except (ValueError, OverflowError, RecursionError):
        return None
