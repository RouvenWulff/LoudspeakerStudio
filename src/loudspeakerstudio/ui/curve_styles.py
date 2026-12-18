"""Curve identities independent of visibility, menu order and plot position."""

from functools import lru_cache

from PySide6.QtGui import QColor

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

# Light, Dark. The reference is shared by the acoustic sum and zero degrees.
REFERENCE = ("#202832", "#F0F3F6")
SPATIAL = {
    "On Axis": REFERENCE,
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
    ("#006F85", "#56D6EA"),
    ("#B51A76", "#FF79BD"),
    ("#39780F", "#98DD68"),
    ("#394DBB", "#94A1FF"),
)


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
        return themed(REFERENCE, theme)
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
    return QColor(_ink((187 + 137 * rank) % 360, theme == DARK))
