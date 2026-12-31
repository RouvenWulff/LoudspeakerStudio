"""Schematic field units, validated edits and published preferred values."""

from dataclasses import replace
from decimal import Decimal
from math import isfinite
from typing import Any
from uuid import UUID

from loudspeakerstudio import models as m
from loudspeakerstudio.simulation.tolerance import endpoints

from . import coils
from .driver_fields import NumericField

# IEC 60063 Table 2, reproduced in Vishay document 28372. The lower
# density rows select every second and fourth entry of the E24 row.
_E24 = (
    10,
    11,
    12,
    13,
    15,
    16,
    18,
    20,
    22,
    24,
    27,
    30,
    33,
    36,
    39,
    43,
    47,
    51,
    56,
    62,
    68,
    75,
    82,
    91,
)
SERIES = {"E6": _E24[::4], "E12": _E24[::2], "E24": _E24}
PREFERRED_COARSE_STEPS = 5
# Fixed increments are expressed in the field's display units.
_LOSS_STEPS = (Decimal("0.01"), Decimal("0.1"))
INCREMENTS = {
    "dcr_ohm": _LOSS_STEPS,
    "esr_ohm": _LOSS_STEPS,
    "voltage_rms_v": (Decimal("0.1"), Decimal("1")),
}
PASSIVES = (m.Resistor, m.Inductor, m.Capacitor)
PRESETS = (1, 2, 5, 10, 20)
COIL_PRESETS = (1, 2, 3, 5, 10, 20)
TOLERANCE = NumericField("tolerance_percent", "Tolerance", "%")
FIELDS: dict[type[m.Component], tuple[NumericField, ...]] = {
    m.Resistor: (NumericField("resistance_ohm", "Resistance", "Ω", optional=False),),
    m.Inductor: (
        NumericField("inductance_h", "Inductance", "mH", -3, False),
        NumericField("dcr_ohm", "DC resistance", "Ω"),
    ),
    m.Capacitor: (
        NumericField("capacitance_f", "Capacitance", "µF", -6, False),
        NumericField("esr_ohm", "ESR", "Ω"),
    ),
    m.ACVoltageSource: (
        NumericField("voltage_rms_v", "Voltage", "V RMS", optional=False),
    ),
}


def tolerance_values(
    part: m.Resistor | m.Inductor | m.Capacitor,
) -> tuple[str, str, str]:
    """Compact endpoint labels in the same engineering unit as the editor."""
    field = FIELDS[type(part)][0]
    low, high = endpoints(part)
    a, b = field.display(low), field.display(high)

    def compact(text: str) -> str:
        value = Decimal(format(Decimal(text), ".9g")).normalize()
        return format(value, "f") if -5 <= value.adjusted() <= 9 else str(value)

    first, last = compact(a), compact(b)
    if first == last and low != high:
        return a, b, field.unit
    return first, last, field.unit


def adjusted_text(
    field: NumericField, part: m.Component, steps: int, coarse: bool
) -> str:
    """Prepare a decimal edit for the usual parser and component validation."""
    regular, larger = INCREMENTS[field.key]
    value = field.display(getattr(part, field.key))
    # An explicit increase from Unset starts at the existing zero-loss
    # assumption. Decreasing it must never turn absence into a known zero.
    if not value and steps <= 0:
        return ""
    return str(Decimal(value or "0") + steps * (larger if coarse else regular))


def step_value(value: float, series: str, steps: int) -> float:
    """Find strictly adjacent float64 values in SI units, including subnormals."""
    if not isfinite(value) or value <= 0 or series not in SERIES:
        raise ValueError("Choose a positive finite value and a supported series.")
    if not steps:
        return value
    row = SERIES[series]
    # Convert each decimal candidate only once. Adjacent entries near the
    # smallest float can round to the same value or even zero.
    direction = 1 if steps > 0 else -1
    decade = Decimal(str(value)).adjusted()
    remaining = abs(steps)
    while -324 <= decade <= 308:
        for digits in row if steps > 0 else reversed(row):
            candidate = float(f"{digits}e{decade - 1}")
            if not (0 < candidate < float("inf")):
                continue
            if candidate > value if steps > 0 else candidate < value:
                value = candidate
                remaining -= 1
                if not remaining:
                    return value
        decade += direction
    raise ValueError("No further preferred value in the supported numerical range.")


def component(version: m.CrossoverVersion, owner: UUID) -> m.Component:
    for part in version.circuit.components:
        if part.component_id == owner:
            return part
    raise ValueError("Unknown component.")


def update(version: m.CrossoverVersion, part: m.Component) -> m.CrossoverVersion:
    """Replace one component in place, validating circuit and drawing together."""
    c = version.circuit
    parts = tuple(
        part if p.component_id == part.component_id else p for p in c.components
    )
    return replace(version, circuit=replace(c, components=parts))


def _numeric(part: m.Component, key: str, value: float | None) -> m.Component:
    # Only use keys from the field definitions above. The concrete dataclass
    # checks domain limits, including the resulting tolerance endpoints.
    if isinstance(part, m.Inductor):
        return coils.numeric(part, key, value)
    changes: dict[str, Any] = {key: value}
    return replace(part, **changes)


def edit(part: m.Component, key: str, text: str) -> m.Component:
    """Accept only the fields belonging to this symbol type."""
    if key == "reference" and not isinstance(part, m.ACVoltageSource):
        return replace(part, reference=text.strip())
    if isinstance(part, m.Inductor) and key in (
        "coil_type",
        "wire_um",
        "dcr_link",
        "tolerance_link",
    ):
        return coils.configure(part, key, text)
    fields = FIELDS.get(type(part), ())
    if isinstance(part, PASSIVES):
        fields = (*fields, TOLERANCE)
    for field in fields:
        if field.key == key:
            value = field.parse(text)
            if value is None and not field.optional:
                raise ValueError(f"{field.label} is required.")
            return _numeric(part, key, value)
    raise ValueError("This field is unavailable for the selected component.")


def stepped(part: m.Component, series: str, steps: int) -> m.Component:
    if not isinstance(part, PASSIVES):
        raise ValueError("Select one resistor, inductor or capacitor.")
    key = FIELDS[type(part)][0].key
    return _numeric(part, key, step_value(float(getattr(part, key)), series, steps))


def proposal(project: m.Project) -> m.ProjectDriver | None:
    """First unused project driver in list order for this version only."""
    used = {
        c.driver_id
        for c in project.active_version.circuit.components
        if isinstance(c, m.DriverElement)
    }
    return next(
        (d for d in project.electrical_drivers if d.driver_id not in used), None
    )


def assign(
    project: m.Project, version: m.CrossoverVersion, owner: UUID, driver_id: UUID
) -> m.CrossoverVersion:
    part = component(version, owner)
    if not isinstance(part, m.DriverElement):
        raise ValueError("Select a driver element.")
    if not any(d.driver_id == driver_id for d in project.drivers):
        raise ValueError("Unknown project driver.")
    if project.get_driver(driver_id).definition.passive:
        raise ValueError("A Passive Radiator cannot be electrically driven.")
    if part.driver_id == driver_id:
        return version
    # An assignment changes the recording, not the symbol's current polarity.
    return update(
        version,
        replace(part, driver_id=driver_id, polarity=version.element_polarity(part)),
    )
