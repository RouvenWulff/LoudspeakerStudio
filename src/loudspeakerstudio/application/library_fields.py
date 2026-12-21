"""Shared catalog display units, descriptions and non-destructive checks."""

from loudspeakerstudio.models import DriverDefinition

from .driver_fields import ELECTRICAL, PARAMETERS, RATED, XMECH, NumericField
from .driver_fields import MECHANICAL as MECHANICAL
from .driver_fields import NOMINAL as NOMINAL

LIMITS = (
    RATED,
    NumericField("peak_w", "Peak power", "W"),
    PARAMETERS[-1],
    XMECH,
)
GEOMETRY = (
    NumericField("width_m", "Baffle width", "mm", -3),
    NumericField("height_m", "Baffle height", "mm", -3),
    NumericField("x_m", "Driver X", "mm", -3),
    NumericField("y_m", "Driver Y", "mm", -3),
    NumericField("distance_m", "Distance", "m"),
)
TECHNICAL = (NOMINAL, *PARAMETERS[:-1], *LIMITS)


def value(driver: DriverDefinition, field: NumericField) -> str:
    if driver.passive and field.key in ELECTRICAL:
        return "—"
    source = driver.thiele_small if field in PARAMETERS else driver.specifications
    number = field.display(getattr(source, field.key, None))
    return f"{number} {field.unit}".strip() if number else "—"


def warnings(driver: DriverDefinition) -> str:
    """Flag conflicting conventions for review without correcting manufacturer data."""
    notes = []
    ts = driver.thiele_small
    spec = driver.specifications
    if (
        not driver.passive
        and ts
        and ts.qts
        and any(q and ts.qts > q for q in (ts.qes, ts.qms))
    ):
        notes.append("Qts exceeds a component Q. Check rounding and test conditions.")
    if (
        ts
        and ts.xmax_m is not None
        and spec.xmech_m is not None
        and ts.xmax_m > spec.xmech_m
    ):
        notes.append("Xmax exceeds Xmech. Check excursion conventions.")
    if (
        not driver.passive
        and spec.rated_w
        and spec.peak_w
        and spec.peak_w < spec.rated_w
    ):
        notes.append("Peak power is below rated power. Check rating conventions.")
    return " ".join(notes)
