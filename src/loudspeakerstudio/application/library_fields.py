"""Shared catalog display units, descriptions and non-destructive checks."""

from loudspeakerstudio.models import DriverDefinition

from .driver_fields import PARAMETERS, NumericField

NOMINAL = NumericField("nominal_ohm", "Nominal impedance", "Ω")
LIMITS = (
    NumericField("rated_w", "Rated power", "W"),
    NumericField("peak_w", "Peak power", "W"),
    PARAMETERS[-1],
    NumericField("xmech_m", "Xmech", "mm", -3),
)
MECHANICAL = (
    NumericField("diameter_m", "Outer diameter", "mm", -3),
    NumericField("cutout_m", "Cutout diameter", "mm", -3),
    NumericField("depth_m", "Mounting depth", "mm", -3),
    NumericField("flange_m", "Flange thickness", "mm", -3),
    NumericField("bolt_circle_m", "Bolt circle diameter", "mm", -3),
    NumericField("holes", "Mounting holes", ""),
    NumericField("hole_m", "Hole diameter", "mm", -3),
    NumericField("displacement_m3", "Displacement", "l", -3),
)
GEOMETRY = (
    NumericField("width_m", "Baffle width", "mm", -3),
    NumericField("height_m", "Baffle height", "mm", -3),
    NumericField("x_m", "Driver X", "mm", -3),
    NumericField("y_m", "Driver Y", "mm", -3),
    NumericField("distance_m", "Distance", "m"),
)
TECHNICAL = (NOMINAL, *PARAMETERS[:-1], *LIMITS)
OVERVIEW = tuple(
    next(f for f in PARAMETERS if f.label == label)
    for label in ("Fs", "Qts", "Vas", "Sd", "Re", "Le", "Mms", "Xmax")
)


def value(driver: DriverDefinition, field: NumericField) -> str:
    source = driver.thiele_small if field in PARAMETERS else driver.specifications
    number = field.display(getattr(source, field.key, None))
    return f"{number} {field.unit}".strip() if number else "—"


def warnings(driver: DriverDefinition) -> str:
    """Flag conflicting conventions for review without correcting manufacturer data."""
    notes = []
    ts = driver.thiele_small
    spec = driver.specifications
    if ts and ts.qts and any(q and ts.qts > q for q in (ts.qes, ts.qms)):
        notes.append("Qts exceeds a component Q. Check rounding and test conditions.")
    if (
        ts
        and ts.xmax_m is not None
        and spec.xmech_m is not None
        and ts.xmax_m > spec.xmech_m
    ):
        notes.append("Xmax exceeds Xmech. Check excursion conventions.")
    if spec.rated_w and spec.peak_w and spec.peak_w < spec.rated_w:
        notes.append("Peak power is below rated power. Check rating conventions.")
    return " ".join(notes)
