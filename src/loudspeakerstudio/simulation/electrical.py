"""Single-input electrical responses from solved complex RMS phasors."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from uuid import UUID

import numpy as np
from numpy.typing import NDArray

from loudspeakerstudio.models import Circuit

from ._mna import Complex, Real
from .impedance import SimulationDiagnostic
from .network import NetworkError, NetworkResult

type _Mask = NDArray[np.bool_]


def _phase(values: Complex, valid: _Mask) -> Real:
    """Principal phase in degrees, with NaN exclusively at undefined samples."""
    phase = np.full(values.shape, np.nan)
    phase[valid] = np.angle(values[valid], deg=True)
    phase[phase == -180] = 180
    return phase


@dataclass(frozen=True, slots=True)
class DriverTransfer:
    """Electrical driver response, with no acoustic correction or polarity."""

    component_id: UUID
    _voltage: bytes = field(repr=False)
    _transfer: bytes = field(repr=False)
    _magnitude: bytes = field(repr=False)
    _db: bytes = field(repr=False)
    _phase: bytes = field(repr=False)

    @property
    def terminal_voltage_v(self) -> Complex:
        return np.frombuffer(self._voltage, dtype=np.complex128)

    @property
    def transfer(self) -> Complex:
        return np.frombuffer(self._transfer, dtype=np.complex128)

    @property
    def magnitude(self) -> Real:
        return np.frombuffer(self._magnitude, dtype=np.float64)

    @property
    def magnitude_db(self) -> Real:
        return np.frombuffer(self._db, dtype=np.float64)

    @property
    def phase_deg(self) -> Real:
        return np.frombuffer(self._phase, dtype=np.float64)

    @property
    def phase_valid(self) -> _Mask:
        return np.frombuffer(np.isfinite(self.phase_deg).tobytes(), dtype=np.bool_)


@dataclass(frozen=True, slots=True)
class ElectricalResponse:
    """Single-source results on one shared grid, keyed by driver component UUID."""

    source_component_id: UUID
    drivers: Mapping[UUID, DriverTransfer]
    diagnostics: tuple[SimulationDiagnostic, ...]
    _hz: bytes = field(repr=False)
    _voltage: bytes = field(repr=False)
    _current: bytes = field(repr=False)
    _impedance: bytes = field(repr=False)
    _magnitude: bytes = field(repr=False)
    _phase: bytes = field(repr=False)
    circuit: Circuit | None = field(default=None, repr=False)

    @property
    def frequency_hz(self) -> Real:
        return np.frombuffer(self._hz, dtype=np.float64)

    @property
    def input_voltage_v(self) -> Complex:
        return np.frombuffer(self._voltage, dtype=np.complex128)

    @property
    def input_current_a(self) -> Complex:
        """Current delivered by the amplifier into the passive network."""
        return np.frombuffer(self._current, dtype=np.complex128)

    @property
    def input_impedance_ohm(self) -> Complex:
        """Complex NaN at zero input current. See impedance_valid."""
        return np.frombuffer(self._impedance, dtype=np.complex128)

    @property
    def impedance_magnitude_ohm(self) -> Real:
        """Positive infinity at zero input current."""
        return np.frombuffer(self._magnitude, dtype=np.float64)

    @property
    def impedance_phase_deg(self) -> Real:
        return np.frombuffer(self._phase, dtype=np.float64)

    @property
    def impedance_valid(self) -> _Mask:
        """False only for a solved zero input current, including an open port."""
        return np.frombuffer(
            np.isfinite(self.impedance_phase_deg).tobytes(), dtype=np.bool_
        )


def _require(mask: _Mask, hz: Real, component: UUID, code: str) -> None:
    if not mask.all():
        raise NetworkError(
            code, components=(component,), frequency_hz=float(hz[np.argmin(mask)])
        )


def _normalize(values: Complex) -> tuple[Real, Real, NDArray[np.int32]]:
    """Bound both Cartesian coordinates by scaling with a shared power of two."""
    _, exponent = np.frexp(np.maximum(abs(values.real), abs(values.imag)))
    return np.ldexp(values.real, -exponent), np.ldexp(values.imag, -exponent), exponent


def _ratio(
    numerator: Complex, denominator: Complex, hz: Real, component: UUID
) -> tuple[Complex, Real]:
    """Divide finite phasors with nonzero denominator, checking representability."""
    # Normalize both operands independently. Squaring the unscaled denominator
    # or explicitly forming its reciprocal could overflow even for unit gain.
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        a, b, e = _normalize(numerator)
        c, d, f = _normalize(denominator)
        norm = c * c + d * d
        real = (a * c + b * d) / norm
        imag = (b * c - a * d) / norm
        value = np.empty_like(numerator)
        value.real = np.ldexp(real, e - f)
        value.imag = np.ldexp(imag, e - f)
        magnitude = np.hypot(value.real, value.imag)
    valid = np.isfinite(magnitude) & ((numerator == 0) | (magnitude != 0))
    # A huge ratio between coordinates can lose the smaller projection
    # before the complex products. Reject unreliable intermediate scales.
    tiny = np.finfo(np.float64).tiny
    for original, scaled in (
        (numerator.real, a),
        (numerator.imag, b),
        (denominator.real, c),
        (denominator.imag, d),
    ):
        valid &= (original == 0) | (abs(scaled) >= tiny)
    # A subnormal quotient can have too few bits for meaningful dB/phase.
    # Check its round-trip error against the solver's relative target.
    subnormal = (magnitude > 0) & (magnitude < tiny)
    if subnormal.any():
        power = (f - e)[subnormal]
        restored = np.ldexp(value.real[subnormal], power) + 1j * np.ldexp(
            value.imag[subnormal], power
        )
        reference = real[subnormal] + 1j * imag[subnormal]
        limit = np.sqrt(np.finfo(np.float64).eps) * abs(reference)
        valid[subnormal] &= abs(restored - reference) <= limit
        valid[subnormal] &= (
            abs(np.ldexp(magnitude[subnormal], power) - abs(reference)) <= limit
        )
    valid &= ((real == 0) | (value.real != 0)) & ((imag == 0) | (value.imag != 0))
    _require(valid, hz, component, "electrical_range")
    return value, magnitude


def _driver(
    component: UUID, voltage: Complex, drive: Complex, hz: Real
) -> DriverTransfer:
    _require(np.isfinite(voltage), hz, component, "invalid_driver_voltage")
    h, magnitude = _ratio(voltage, drive, hz, component)
    valid = magnitude != 0
    db = np.full(hz.shape, -np.inf)
    db[valid] = 20 * np.log10(magnitude[valid])
    return DriverTransfer(
        component,
        voltage.tobytes(),
        h.tobytes(),
        magnitude.tobytes(),
        db.tobytes(),
        _phase(h, valid).tobytes(),
    )


def electrical_response(result: NetworkResult) -> ElectricalResponse:
    """Derive driver voltage ratios and system impedance from one validated solve.

    Zero excitation and multiple or absent sources raise NetworkError. Zero
    output and zero input current have explicit per-frequency validity states.
    """
    if not isinstance(result, NetworkResult):
        raise TypeError("Expected a solved NetworkResult")
    sources = result.source_currents_a
    if len(sources) != 1:
        raise NetworkError("single_source_required", components=tuple(sources))
    source, current = next(iter(sources.items()))
    hz = result.frequency_hz
    drops = result.branch_voltages_v
    drive = drops[source]
    _require(
        np.isfinite(drive) & np.isfinite(current), hz, source, "invalid_source_phasor"
    )
    _require(drive != 0, hz, source, "zero_input_voltage")
    # MNA currents enter positive terminals. The amplifier delivers -I_source.
    incoming = -current
    valid = incoming != 0
    impedance = np.full(hz.shape, complex(np.nan, np.nan))
    magnitude = np.full(hz.shape, np.inf)
    impedance[valid], magnitude[valid] = _ratio(
        drive[valid], incoming[valid], hz[valid], source
    )
    drivers = {
        key: _driver(key, drops[key], drive, hz) for key in result.driver_component_ids
    }
    return ElectricalResponse(
        source,
        MappingProxyType(drivers),
        result.diagnostics,
        hz.tobytes(),
        drive.tobytes(),
        incoming.tobytes(),
        impedance.tobytes(),
        magnitude.tobytes(),
        _phase(impedance, valid).tobytes(),
        result.circuit,
    )
