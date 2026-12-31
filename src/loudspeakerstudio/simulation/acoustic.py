"""Individual acoustic driver responses, independent of presentation and storage."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Literal
from uuid import UUID

import numpy as np

from loudspeakerstudio.models import (
    AcousticMeasurement,
    DriverElement,
    Polarity,
    Project,
    ResolvedDriver,
)
from loudspeakerstudio.models._numeric import finite_scalar

from ._mna import Complex, Real
from .electrical import ElectricalResponse, _phase
from .impedance import SimulationDiagnostic, _phasors
from .interpolation import _log_distance

if TYPE_CHECKING:
    from .angular import AngularResult


def _resolve(
    project: Project,
    version_id: UUID,
    electrical: ElectricalResponse,
    component_id: UUID,
    measurement: AcousticMeasurement,
) -> ResolvedDriver:
    """Check the solved circuit and the selected original before applying settings."""
    version = project.crossover_versions.get(version_id)
    if version.circuit != electrical.circuit:
        raise ValueError("Electrical result requires the matching solved circuit")
    if component_id not in electrical.drivers:
        raise ValueError(f"No electrical driver transfer for {component_id}")
    for part in version.circuit.components:
        if isinstance(part, DriverElement) and part.component_id == component_id:
            if part.driver_id is None:
                break
            resolved = project.resolve_driver(part.driver_id, version_id)
            definition = resolved.driver.definition
            if measurement not in definition.acoustic_measurements:
                raise ValueError(
                    f"Measurement does not belong to driver {part.driver_id}"
                )
            if resolved.driver.settings.target_distance_m is not None:
                raise ValueError(
                    f"Distance correction unsupported for {part.driver_id}"
                )
            return ResolvedDriver(
                driver=resolved.driver, polarity=version.element_polarity(part)
            )
    raise ValueError(f"Missing driver assignment for {component_id}")


def _amplitude(level_db: Real, reference: float) -> Real:
    """Convert finite levels to positive amplitudes. Only true silence is −∞."""
    with np.errstate(over="ignore", under="ignore"):
        magnitude = reference * np.power(10.0, level_db / 20.0)
    if not np.isfinite(magnitude).all() or np.any(
        (magnitude == 0) & (level_db != -np.inf)
    ):
        raise ValueError("Acoustic amplitude outside numerical range")
    return magnitude


def _complex_response(magnitude: Real, phase_deg: Real) -> Complex:
    """Keep unknown phasors distinct from silent samples with undefined phase."""
    known = (magnitude != 0) & np.isfinite(phase_deg)
    try:
        if known.all():
            return _phasors(magnitude, phase_deg)
        result = np.full(magnitude.shape, complex(np.nan, np.nan))
        result[magnitude == 0] = 0
        if known.any():
            result[known] = _phasors(magnitude[known], phase_deg[known])
    except ValueError as error:
        raise ValueError("Acoustic phasor projection underflow") from error
    return result


@dataclass(frozen=True, slots=True, kw_only=True)
class AcousticReference:
    """Explicit assertions for one recording. Metadata text is never parsed."""

    calibration: Literal["absolute", "relative", "unknown"] = "unknown"
    voltage_rms_v: float | None = None
    phase_mode: Literal["wrapped", "unwrapped", "unknown"] = "unknown"

    # Relative crossover design keeps measured levels even if voltage is known.
    preserve_level: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.preserve_level, bool):
            raise TypeError("Expected a boolean level policy")
        if self.preserve_level and self.absolute:
            raise ValueError("Calibrated pressure requires voltage scaling")
        if self.calibration not in ("absolute", "relative", "unknown"):
            raise ValueError("Invalid acoustic calibration")
        if self.phase_mode not in ("wrapped", "unwrapped", "unknown"):
            raise ValueError("Invalid acoustic phase mode")
        if self.voltage_rms_v is not None:
            v = finite_scalar("voltage_rms_v", self.voltage_rms_v)
            if v <= 0:
                raise ValueError("Measurement voltage must be positive")
            object.__setattr__(self, "voltage_rms_v", v)

    @property
    def absolute(self) -> bool:
        return self.calibration == "absolute" and self.voltage_rms_v is not None


type AcousticIssue = Literal[
    "unknown_voltage",
    "relative_level",
    "unknown_calibration",
    "missing_phase",
    "unknown_phase_mode",
    "shortest_arc_assumed",
    "ambiguous_half_turn",
]


@dataclass(frozen=True, slots=True, eq=False)
class AcousticResponse:
    """One filtered recording. Complex values are RMS Pa or relative amplitudes."""

    project_id: UUID
    version_id: UUID
    component_id: UUID
    driver_id: UUID
    measurement: AcousticMeasurement
    reference: AcousticReference
    diagnostics: tuple[SimulationDiagnostic, ...]
    issues: tuple[AcousticIssue, ...]
    _hz: bytes = field(repr=False)
    _level: bytes = field(repr=False)
    _values: bytes = field(repr=False)
    frequency_interpolated: bool = False
    second_measurement: AcousticMeasurement | None = None
    angular: "AngularResult | None" = None
    mirrored: bool = False

    @property
    def measurements(self) -> tuple[AcousticMeasurement, ...]:
        """Actual recordings, including both endpoints of a driver estimate."""
        if self.second_measurement is None:
            return (self.measurement,)
        return (self.measurement, self.second_measurement)

    @property
    def frequency_hz(self) -> Real:
        return np.frombuffer(self._hz, np.float64)

    @property
    def level_db(self) -> Real:
        """dB SPL only when reference.absolute, otherwise relative dB."""
        return np.frombuffer(self._level, np.float64)

    @property
    def values(self) -> Complex:
        """NaN when the phase is unknown, exact zero for silence."""
        return np.frombuffer(self._values, np.complex128)

    @property
    def magnitude(self) -> Real:
        """RMS Pa or relative amplitude, available even without measured phase."""
        values = _amplitude(self.level_db, 20e-6 if self.reference.absolute else 1.0)
        return np.frombuffer(values.tobytes(), np.float64)

    @property
    def pressure_pa(self) -> Complex | None:
        return self.values if self.reference.absolute else None

    @property
    def phase_deg(self) -> Real:
        """Principal phase relative to the source, undefined for silence."""
        values = self.values
        phase = _phase(values, np.isfinite(values) & (values != 0))
        return np.frombuffer(phase.tobytes(), np.float64)


def _align(
    m: AcousticMeasurement,
    hz: Real,
    ref: AcousticReference,
    issues: list[AcousticIssue],
) -> tuple[Real, Real, bool]:
    f = m.frequency_hz
    if hz[0] < f[0] or hz[-1] > f[-1]:
        raise ValueError("Acoustic extrapolation is not supported")
    if np.array_equal(f, hz):
        exact_phase = m.phase_deg
        if exact_phase is None:
            issues.append("missing_phase")
            exact_phase = np.full(hz.shape, np.nan)
        return m.spl_db, exact_phase, False
    right = np.searchsorted(f, hz)
    between = f[right] != hz
    level = m.spl_db[right]
    measured = m.phase_deg
    phase = np.full(hz.shape, np.nan) if measured is None else measured[right]
    if measured is None:
        issues.append("missing_phase")
    if not between.any():
        return level, phase, False

    hi = right[between]
    lo = hi - 1
    x = hz[between]
    before = _log_distance(f[lo], x)
    after = _log_distance(x, f[hi])
    level[between] = m.spl_db[lo] + before / (before + after) * (
        level[between] - m.spl_db[lo]
    )
    if measured is None:
        return level, phase, True
    if ref.phase_mode == "unknown":
        issues.append("unknown_phase_mode")
        phase[between] = np.nan
        return level, phase, True

    # A pure propagation delay has constant slope in Hz, not log Hz.
    delta = measured[hi] - measured[lo]
    if ref.phase_mode == "wrapped":
        issues.append("shortest_arc_assumed")
        delta = np.fmod(delta, 360.0)
        delta[delta > 180] -= 360
        delta[delta < -180] += 360
        ambiguous = np.abs(delta) == 180
        if ambiguous.any():
            issues.append("ambiguous_half_turn")
            delta[ambiguous] = np.nan
    phase[between] = measured[lo] + delta * ((x - f[lo]) / (f[hi] - f[lo]))
    return level, phase, True


def acoustic_response(
    project: Project,
    version_id: UUID,
    electrical: ElectricalResponse,
    component_id: UUID,
    measurement: AcousticMeasurement,
    reference: AcousticReference = AcousticReference(),
) -> AcousticResponse:
    """Apply one source-relative voltage transfer to one original recording."""
    if not isinstance(reference, AcousticReference):
        raise TypeError("Expected AcousticReference")
    prepared = prepare_recording(measurement, electrical.frequency_hz, reference)
    return _filter(project, version_id, electrical, component_id, prepared)


@dataclass(frozen=True, slots=True, eq=False)
class PreparedRecording:
    """Immutable aligned inputs before crossover, polarity and driver settings."""

    measurement: AcousticMeasurement
    reference: AcousticReference
    issues: tuple[AcousticIssue, ...]
    interpolated: bool
    hz: bytes = field(repr=False)
    level: bytes = field(repr=False)
    phase: bytes = field(repr=False)
    second: AcousticMeasurement | None = None
    angular: "AngularResult | None" = None
    wrapped_phase: bytes = field(init=False, repr=False)

    def __post_init__(self) -> None:
        # Keep the original phase for angular interpolation and LFE. The
        # filter always starts from its signed remainder, independent of the
        # current voltage transfer, polarity, level and time offset.
        reduced = np.fmod(np.frombuffer(self.phase, np.float64), 360.0).tobytes()
        object.__setattr__(
            self, "wrapped_phase", self.phase if reduced == self.phase else reduced
        )


def prepare_recording(
    measurement: AcousticMeasurement, hz: Real, reference: AcousticReference
) -> PreparedRecording:
    issues: list[AcousticIssue] = []
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            level, phase, interpolated = _align(measurement, hz, reference, issues)
    except FloatingPointError as error:
        raise ValueError(
            "Acoustic numerical range exceeded during alignment"
        ) from error
    return PreparedRecording(
        measurement,
        reference,
        tuple(issues),
        interpolated,
        hz.tobytes(),
        level.tobytes(),
        phase.tobytes(),
    )


def _filter(
    project: Project,
    version_id: UUID,
    electrical: ElectricalResponse,
    component_id: UUID,
    prepared: PreparedRecording,
) -> AcousticResponse:
    measurement, reference = prepared.measurement, prepared.reference
    resolved = _resolve(project, version_id, electrical, component_id, measurement)
    if prepared.second is not None:
        _resolve(project, version_id, electrical, component_id, prepared.second)
    hz = electrical.frequency_hz
    if prepared.hz != hz.tobytes():
        raise ValueError("Prepared recording requires the same grid")
    issues = list(prepared.issues)
    level = np.frombuffer(prepared.level, np.float64).copy()
    phase = np.frombuffer(prepared.wrapped_phase, np.float64)
    values = _filter_arrays(
        resolved, component_id, electrical, reference, level, phase, issues
    )
    return AcousticResponse(
        project.project_id,
        version_id,
        component_id,
        resolved.driver.driver_id,
        measurement,
        reference,
        electrical.diagnostics,
        tuple(issues),
        prepared.hz,
        level.tobytes(),
        values.tobytes(),
        prepared.interpolated,
        prepared.second,
        prepared.angular,
    )


def _filter_arrays(
    resolved: ResolvedDriver,
    component_id: UUID,
    electrical: ElectricalResponse,
    reference: AcousticReference,
    level: Real,
    phase: Real,
    issues: list[AcousticIssue],
) -> Complex:
    """Filter one or more aligned rows using identical binary64 operations.

    Level is owned scratch space. Phase is the signed remainder of the
    recording, before the electrical transfer and time offset.
    """
    settings = resolved.driver.settings
    path = electrical.drivers[component_id]
    hz = electrical.frequency_hz
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            level += float(settings.level_adjustment_db)
            if reference.voltage_rms_v is None:
                issues.append("unknown_voltage")
            elif not reference.preserve_level:
                level += 20 * (
                    np.log10(np.abs(electrical.input_voltage_v))
                    - np.log10(reference.voltage_rms_v)
                )
            if not reference.absolute:
                issues.append("relative_level")
            if reference.calibration == "unknown":
                issues.append("unknown_calibration")
            # H already contains the filter gain and source-relative phase.
            level += path.magnitude_db
            magnitude = _amplitude(level, 20e-6 if reference.absolute else 1.0)
            phase = phase + path.phase_deg
            offset = float(settings.time_offset_s)
            # At zero delay all positive frequencies give the same signed zero.
            phase -= np.fmod(hz * offset, 1.0) * 360 if offset else offset
            values = _complex_response(magnitude, phase)
            if resolved.polarity is Polarity.INVERTED:
                values = -values
    except FloatingPointError as error:
        raise ValueError(
            f"Acoustic numerical range exceeded for {component_id}"
        ) from error
    return values
