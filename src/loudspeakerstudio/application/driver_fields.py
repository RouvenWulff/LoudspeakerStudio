"""Translate individual driver edits between display units and immutable models."""

import math
import re
from dataclasses import dataclass, replace
from decimal import Decimal, DecimalException

from loudspeakerstudio.models import ProjectDriver, ThieleSmallParameters
from loudspeakerstudio.models.drivers import ELECTRICAL as ELECTRICAL

_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:[.,][0-9]*)?|[.,][0-9]+)(?:[eE][+-]?[0-9]+)?")


def _shift(value: Decimal, places: int) -> Decimal:
    """Shift the decimal point exactly, without intermediate float rounding."""
    sign, digits, exponent = value.as_tuple()
    assert isinstance(exponent, int)  # Only finite decimal literals reach here.
    return Decimal((sign, digits, exponent + places))


@dataclass(frozen=True)
class NumericField:
    """A model attribute and the power of ten from display to storage units."""

    key: str
    label: str
    unit: str
    exponent: int = 0
    optional: bool = True

    @property
    def tooltip(self) -> str:
        if self.key in ("z1k_ohm", "z10k_ohm"):
            return (
                f"Electrical driver impedance magnitude at {self.label[1:-1]} kHz "
                "from a suitable datasheet or free-air measurement. "
                "Enter the total magnitude, not nominal impedance or DC resistance. "
                "Both points are needed for a lossy coil estimate."
            )
        return ""

    def parse(self, text: str) -> float | None:
        """Convert once to float64, rejecting overflow and lost nonzero inputs."""
        raw = text.strip()
        if not raw and self.optional:
            return None
        if not _NUMBER.fullmatch(raw):
            raise ValueError("Enter a number using a decimal point or comma.")
        try:
            number = _shift(Decimal(raw.replace(",", ".")), self.exponent)
            value = float(number)
        except (DecimalException, OverflowError) as error:
            raise ValueError("Number outside the supported range.") from error
        if not math.isfinite(value) or (value == 0 and not number.is_zero()):
            raise ValueError("Number outside the supported range.")
        if re.fullmatch(r"[+-]?[0-9]+", raw) and number == number.to_integral_value():
            if number != value:
                raise ValueError("Integer cannot be represented exactly.")
        return value

    def display(self, value: float | None) -> str:
        """Keep all round-trip digits, including near the float64 limits."""
        if value is None:
            return ""
        number = _shift(Decimal(str(value)), -self.exponent)
        if -5 <= number.adjusted() <= 15:
            text = format(number, "f")
            return text.rstrip("0").rstrip(".") if "." in text else text
        return str(number)


INFORMATION = {
    "name": "Driver name",
    "manufacturer": "Manufacturer",
    "model": "Model",
    "classification": "Classification",
}
PARAMETERS = (
    NumericField("fs_hz", "Fs", "Hz"),
    NumericField("re_ohm", "Re", "Ω"),
    NumericField("le_h", "Le", "mH", -3),
    NumericField("qms", "Qms", ""),
    NumericField("qes", "Qes", ""),
    NumericField("qts", "Qts", ""),
    NumericField("vas_m3", "Vas", "l", -3),
    NumericField("sd_m2", "Sd", "cm²", -4),
    NumericField("mms_kg", "Mms", "g", -3),
    NumericField("cms_m_per_n", "Cms", "mm/N", -3),
    NumericField("rms_kg_per_s", "Rms", "kg/s"),
    NumericField("bl_n_per_a", "Bl", "Tm"),
    NumericField("z1k_ohm", "Z1k", "Ω"),
    NumericField("z10k_ohm", "Z10k", "Ω"),
    NumericField("xmax_m", "Xmax", "mm", -3),
)
MECHANICAL = (
    NumericField("diameter_m", "Outer diameter", "mm", -3),
    NumericField("cutout_m", "Cutout diameter", "mm", -3),
    NumericField("depth_m", "Mounting depth", "mm", -3),
    NumericField("flange_m", "Flange thickness", "mm", -3),
    NumericField("displacement_m3", "Displacement", "l", -3),
)
XMECH = NumericField("xmech_m", "Xmech", "mm", -3)
NOMINAL = NumericField("nominal_ohm", "Nominal impedance", "Ω")
RATED = NumericField("rated_w", "Rated power", "W")
RADIATOR_SPECS = (XMECH, *MECHANICAL)
SPEC_FIELDS = (NOMINAL, RATED, *RADIATOR_SPECS)
ADJUSTMENTS = (
    NumericField("level_adjustment_db", "Level adjustment", "dB", optional=False),
    NumericField("time_offset_s", "Time offset", "ms", -3, optional=False),
    NumericField("target_distance_m", "Target distance", "m"),
)
RECTANGLE = (
    NumericField("frame_width", "Frame width", "mm"),
    NumericField("frame_height", "Frame height", "mm"),
    NumericField("opening_width", "Cutout width", "mm"),
    NumericField("opening_height", "Cutout height", "mm"),
)
_NUMERIC = {
    field.key: field for field in PARAMETERS + ADJUSTMENTS + SPEC_FIELDS + RECTANGLE
}


def display_fields(driver: ProjectDriver) -> dict[str, str]:
    """Format the editor without creating missing parameters or defaults."""
    definition = driver.definition
    result = {
        "name": driver.name,
        "manufacturer": definition.manufacturer or "",
        "model": definition.model or "",
        "classification": definition.classification or "",
        "notes": definition.notes or "",
    }
    for field in PARAMETERS:
        value = getattr(definition.thiele_small, field.key, None)
        result[field.key] = field.display(value)
    for field in RECTANGLE:
        result[field.key] = field.display(getattr(driver.frame, field.key))
    for field in SPEC_FIELDS:
        result[field.key] = field.display(getattr(definition.specifications, field.key))
    for field in ADJUSTMENTS:
        result[field.key] = field.display(getattr(driver.settings, field.key))
    return result


def edit_field(driver: ProjectDriver, key: str, text: str) -> ProjectDriver:
    """Replace only the requested value, relying on model constraints for signs."""
    definition = driver.definition
    if key == "manufacturer":
        return replace(
            driver, definition=replace(definition, manufacturer=text or None)
        )
    if key == "model":
        return replace(driver, definition=replace(definition, model=text or None))
    if key == "classification":
        return replace(
            driver, definition=replace(definition, classification=text or None)
        )
    if key == "notes":
        return replace(driver, definition=replace(definition, notes=text or None))
    field = _NUMERIC[key]
    value = field.parse(text)
    if field in RECTANGLE:
        if value is not None and value != int(value):
            raise ValueError("Enter whole millimetres.")
        return replace(
            driver,
            frame=replace(
                driver.frame, **{key: int(value) if value is not None else None}
            ),
        )
    if field in SPEC_FIELDS:
        spec = definition.specifications
        match key:
            case "nominal_ohm":
                specs = replace(spec, nominal_ohm=value)
            case "rated_w":
                specs = replace(spec, rated_w=value)
            case "diameter_m":
                specs = replace(spec, diameter_m=value)
            case "cutout_m":
                specs = replace(spec, cutout_m=value)
            case "depth_m":
                specs = replace(spec, depth_m=value)
            case "flange_m":
                specs = replace(spec, flange_m=value)
            case "xmech_m":
                specs = replace(spec, xmech_m=value)
            case _:
                assert key == "displacement_m3"
                specs = replace(spec, displacement_m3=value)
        return replace(driver, definition=replace(definition, specifications=specs))
    if field in ADJUSTMENTS:
        if key == "target_distance_m":
            settings = replace(driver.settings, target_distance_m=value)
        else:
            assert value is not None
            if key == "level_adjustment_db":
                settings = replace(driver.settings, level_adjustment_db=value)
            else:
                assert key == "time_offset_s"
                settings = replace(driver.settings, time_offset_s=value)
        return replace(driver, settings=settings)
    if value is None and definition.thiele_small is None:
        return driver
    parameters = definition.thiele_small or ThieleSmallParameters()
    updated = replace(parameters, **{key: value})
    return replace(driver, definition=replace(definition, thiele_small=updated))
