"""Nominal and measured impedances in ohms with exp(+jωt) phasors."""

from dataclasses import dataclass
from math import frexp, tau
from typing import Literal
from uuid import UUID

import numpy as np
from numpy.typing import NDArray

from loudspeakerstudio.models import Capacitor, ImpedanceMeasurement, Inductor, Resistor
from loudspeakerstudio.models._numeric import Samples, as_float64


@dataclass(frozen=True, slots=True)
class SimulationDiagnostic:
    """An ideal series resistance assumed for one nominal component calculation."""

    component_id: UUID
    reference: str
    field: Literal["dcr_ohm", "esr_ohm"]
    assumed_value_ohm: float = 0.0
    code: Literal["assumed_zero_series_resistance"] = "assumed_zero_series_resistance"


def _reactance(
    frequency: NDArray[np.float64], value: float, *, capacitive: bool
) -> NDArray[np.float64]:
    """Scale once at the end so neither ω nor the reciprocal denominator overflows."""
    fraction, exponent = np.frexp(frequency)
    part, power = frexp(value)
    product = tau * fraction * part
    exponent += power
    if capacitive:
        product = -1.0 / product
        exponent = -exponent
    # Inexact subnormals are usable. A nonzero reactance lost to zero is not.
    with np.errstate(over="ignore", under="ignore"):
        result = np.ldexp(product, exponent)
    invalid = ~np.isfinite(result) | (result == 0)
    if invalid.any():
        index = int(np.argmax(invalid))
        reason = "underflow to zero" if result[index] == 0 else "overflow"
        raise ValueError(f"Reactance {reason} at frequency_hz[{index}]")
    return result


def component_impedance(
    component: Resistor | Inductor | Capacitor,
    frequency_hz: Samples,
    *,
    diagnostics: list[SimulationDiagnostic] | None = None,
) -> NDArray[np.complex128]:
    """Evaluate one nominal passive component in Ω at each supplied frequency.

    The nonempty 1-D grid may include repeated or unordered positive Hz values.
    Tolerance and value adjustment mode have no effect on this calculation.
    Missing DCR or ESR contributes zero ohms for this calculation only. Pass
    a list to collect one diagnostic per successful use of this assumption.
    """
    if not isinstance(component, (Resistor, Inductor, Capacitor)):
        raise TypeError("Expected a Resistor, Inductor or Capacitor")
    if diagnostics is not None and not isinstance(diagnostics, list):
        raise TypeError("diagnostics must be a list or None")
    frequency = as_float64("frequency_hz", frequency_hz)
    if frequency.ndim != 1 or not frequency.size:
        raise ValueError("frequency_hz must be a nonempty one-dimensional array")
    if np.any(frequency <= 0):
        raise ValueError("frequency_hz must be strictly positive")

    if isinstance(component, Resistor):
        return np.full(frequency.shape, component.resistance_ohm, dtype=np.complex128)

    if isinstance(component, Inductor):
        resistance = component.dcr_ohm
        value = component.inductance_h
    else:
        resistance = component.esr_ohm
        value = component.capacitance_f
    result = np.empty(frequency.shape, dtype=np.complex128)
    result.real = 0.0 if resistance is None else resistance
    result.imag = _reactance(
        frequency, float(value), capacitive=isinstance(component, Capacitor)
    )
    if resistance is None and diagnostics is not None:
        diagnostics.append(
            SimulationDiagnostic(
                component.component_id,
                component.reference,
                "dcr_ohm" if isinstance(component, Inductor) else "esr_ohm",
            )
        )
    return result


def measured_impedance(measurement: ImpedanceMeasurement) -> NDArray[np.complex128]:
    """Convert measured magnitude and electrical phase on the original Hz grid.

    No phase is inferred and no passivity constraint is imposed. Reject missing
    phase or a nonzero Cartesian projection lost to float64 underflow.
    """
    if not isinstance(measurement, ImpedanceMeasurement):
        raise TypeError("Expected an ImpedanceMeasurement")
    degrees = measurement.phase_deg
    if degrees is None:
        raise ValueError("Measured electrical phase is required for complex impedance")

    # Reduce before converting to radians. Signed remainder keeps tiny negative
    # angles, and exact quarter turns avoid residual cos(π/2) at large magnitude.
    magnitude = measurement.magnitude_ohm
    with np.errstate(under="ignore"):
        reduced = np.fmod(degrees, 360.0)
        turns = np.rint(reduced / 90.0)
        offset = reduced - turns * 90.0
        radians = np.deg2rad(offset)
        along = magnitude * np.cos(radians)
        across = magnitude * np.sin(radians)
        # For subnormal radians sin(x) rounds to x. Scale the degrees first
        # on just these samples to avoid losing a representable projection.
        tiny = (offset != 0) & (np.abs(radians) < np.finfo(np.float64).tiny)
        if tiny.any():
            across[tiny] = np.deg2rad(magnitude[tiny] * offset[tiny])

    lost = (offset != 0) & (across == 0)
    if lost.any():
        raise ValueError(f"Impedance projection underflow at sample {np.argmax(lost)}")

    quadrant = turns.astype(np.int8) % 4
    odd = quadrant % 2 == 1
    result = np.empty(degrees.shape, dtype=np.complex128)
    result.real = np.where(odd, -across, along)
    result.imag = np.where(odd, along, across)
    result[quadrant >= 2] *= -1
    return result
