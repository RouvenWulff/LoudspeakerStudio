"""Curve identities independent of visibility, menu order and plot position."""

import re
from functools import lru_cache
from uuid import UUID

from PySide6.QtGui import QColor

from loudspeakerstudio.models import DriverElement
from loudspeakerstudio.simulation.partial import (
    AVAILABLE_DI,
    HORIZONTAL,
    HORIZONTAL_DI,
    LW_PARTIAL,
    REAR,
    REAR_DI,
)

from .appearance import DARK, Theme
from .spatial_details import AAEA

# Light, Dark. Spatial reference traces retain their own established colors.
REFERENCE = ("#202832", "#E8EDF2")
_ON_AXIS = ("#202832", "#F0F3F6")
SPATIAL = {
    "On Axis": _ON_AXIS,
    "Listening Window": ("#16803C", "#65D982"),
    LW_PARTIAL: ("#087845", "#53DDA4"),
    AAEA: ("#175BC4", "#599FFF"),
    HORIZONTAL: ("#B85200", "#FFAA42"),
    AVAILABLE_DI: ("#D41468", "#FF609D"),
    HORIZONTAL_DI: ("#7035B8", "#BA8CFF"),
    "Sound Power": ("#006E85", "#45D6EA"),
    "Estimated Sound Power": ("#007487", "#50D6DE"),
    "SPDI": ("#204FB3", "#78A9FF"),
    "Estimated SPDI": ("#6145C2", "#B59BFF"),
    "Early Reflections": ("#AF5500", "#FFAD56"),
    REAR: ("#A94B08", "#FFB866"),
    "ERDI": ("#7C32AD", "#CC89FF"),
    REAR_DI: ("#943167", "#FFA4CA"),
    "PIR": ("#706100", "#DEDC63"),
}
DRIVERS = (
    ("#245BCD", "#669DFF"),
    ("#C45100", "#FFAB52"),
    ("#008354", "#52CE96"),
    ("#7741BC", "#B397F5"),
    ("#BC3044", "#F27B82"),
    ("#827200", "#D9C85C"),
)
# The component list can be much longer than a driver list. Keep the
# established first six inks, then separate cyan, berry, slate and brown
# before repeating the palette with a different line style.
COMPONENTS = (
    *DRIVERS,
    ("#007092", "#45D6EA"),
    ("#AC1575", "#FF89CE"),
    ("#475876", "#C4D0E6"),
    ("#804619", "#DFA586"),
)
MONTE_CARLO = ("#0065C7", "#65B6FF")
ESTIMATED_CASE = ("#C45400", "#FFAC4E")
ENDPOINTS = (("#8A34B9", "#C895FF"), ("#00755C", "#56E1A6"))
IMPEDANCE_RANK = 0


def driver_ranks(
    parts: tuple[DriverElement, ...], previous: dict[UUID, int]
) -> dict[UUID, int]:
    """Reserve numbered schematic identities even when a branch is inactive."""
    ranks: dict[UUID, int] = {}
    used: set[int] = set()
    for part in parts:
        # The editor assigns D1, D2, ... and reuses holes on insertion.
        match = re.fullmatch(r"[Dd]([1-9][0-9]{0,8})", part.reference.strip())
        if match and (rank := int(match[1]) - 1) not in used:
            ranks[part.component_id] = rank
            used.add(rank)
    # Imported or hand-built circuits can have other labels. Keep surviving
    # instances in place before allocating free slots in stored circuit order.
    for part in parts:
        key = part.component_id
        if key not in ranks and key in previous and previous[key] not in used:
            ranks[key] = previous[key]
            used.add(previous[key])
    free = (n for n in range(len(parts)) if n not in used)
    for part in parts:
        if part.component_id not in ranks:
            ranks[part.component_id] = next(free)
    return ranks


def themed(pair: tuple[str, str], theme: Theme) -> QColor:
    return QColor(pair[int(theme == DARK)])


@lru_cache(maxsize=512)
def _ink(hue: float, dark: bool, saturation: float = 0.70) -> str:
    """Keep the original hue progression, adjusting very bright or dark inks."""
    level = 0.65 if dark else 0.36
    for _ in range(20):
        color = QColor.fromHslF(hue / 360, saturation, level)
        rgb = (color.redF(), color.greenF(), color.blueF())
        # Relative luminance in linear sRGB. Leave headroom for antialiasing.
        y = sum(
            weight * (((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92)
            for weight, v in zip((0.2126, 0.7152, 0.0722), rgb, strict=True)
        )
        if (dark and y >= 0.33) or (not dark and y <= 0.17):
            break
        level += 0.01 if dark else -0.01
    return color.name()


_HUE_STEP = 137.508

# Sample the existing golden-angle cycle at 0, 15, …, 90 degrees.
# The cyan endpoint closes the cycle. Zero itself keeps the neutral reference.
_LIGHT_WHEEL = tuple(
    QColor(ink)
    for ink in (
        "#00758D",
        "#2535C8",
        "#AC159D",
        "#CC1746",
        "#C45B00",
        "#598000",
        "#00814C",
        "#00758D",
    )
)


@lru_cache(maxsize=512)
def _light_angle(offset: float) -> str:
    """Interpolate around the hue wheel for arbitrary angular grids."""
    step = (3 * _HUE_STEP) % 360
    i = int(offset / step)
    span = min(step, 360 - i * step)
    fraction = (offset - i * step) / span
    a, b = _LIGHT_WHEEL[i : i + 2]
    return QColor(
        *(
            round(x + fraction * (y - x))
            for x, y in zip(
                (a.red(), a.green(), a.blue()),
                (b.red(), b.green(), b.blue()),
                strict=True,
            )
        )
    ).name()


def angular(angle: float, theme: Theme, *, inventory: bool = False) -> QColor:
    """Advance by the golden angle per five degrees, sharing signed pairs."""
    if angle == 0:
        return themed(_ON_AXIS, theme)
    period = 5 * 360 / _HUE_STEP
    offset = 360 * ((abs(angle) % period) / period)
    if theme != DARK and not inventory:
        return QColor(_light_angle(offset))
    hue = (187 + offset) % 360
    # In Drivers both signs use solid lines and need distinct table swatches.
    return QColor(_ink(hue, theme == DARK, 0.50 if inventory and angle < 0 else 0.70))


def driver(rank: int, theme: Theme) -> QColor:
    if rank < len(DRIVERS):
        return themed(DRIVERS[rank], theme)
    hue = (187 + _HUE_STEP * (rank - len(DRIVERS))) % 360
    return QColor(_ink(hue, theme == DARK))
