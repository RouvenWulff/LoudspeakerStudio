"""Coherent pressure sums for a single measured direction on a solved grid."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from math import fsum
from types import MappingProxyType
from typing import Literal
from uuid import UUID

import numpy as np

from loudspeakerstudio.models import (
    AcousticMeasurement,
    Circuit,
    DriverElement,
    MeasurementPlane,
    Project,
)
from loudspeakerstudio.models._numeric import finite_scalar
from loudspeakerstudio.models.measurement_evidence import (
    Conditions,
    conditions,
    indexed,
    mismatch,
    physical,
)

from ._mna import Complex, Real
from .acoustic import (
    AcousticReference,
    AcousticResponse,
    PreparedRecording,
    _filter,
    acoustic_response,
)
from .electrical import ElectricalResponse, _phase
from .impedance import SimulationDiagnostic
from .network import NetworkError
from .topology import driven_branches


@dataclass(frozen=True, slots=True)
class ReferenceGroup:
    """Matching identifiers certify a common reference within one calculation."""

    name: str
    origin: Literal["known", "assumed"]

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("A nonempty reference group name is required")
        if not isinstance(self.origin, str) or self.origin not in ("known", "assumed"):
            raise ValueError("Specify known or assumed reference origin")


@dataclass(frozen=True, slots=True, kw_only=True)
class SummationReference:
    """Caller-supplied evidence for a specific original recording."""

    acoustic: AcousticReference = AcousticReference()
    timing: ReferenceGroup | None = None
    amplitude: ReferenceGroup | None = None
    assume_compatible_excitation: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.acoustic, AcousticReference):
            raise TypeError("Expected AcousticReference")
        for group in (self.timing, self.amplitude):
            if group is not None and not isinstance(group, ReferenceGroup):
                raise TypeError("Expected ReferenceGroup")
        if not isinstance(self.assume_compatible_excitation, bool):
            raise TypeError("Excitation confirmation must be boolean")


@dataclass(frozen=True, slots=True, eq=False)
class AcousticTotal:
    """Pressure in RMS Pa when absolute, otherwise a shared relative scale."""

    absolute: bool
    _hz: bytes = field(repr=False)
    _values: bytes = field(repr=False)
    _magnitude: bytes = field(repr=False)
    _level: bytes = field(repr=False)
    _phase: bytes = field(repr=False)

    @property
    def frequency_hz(self) -> Real:
        return np.frombuffer(self._hz, np.float64)

    @property
    def values(self) -> Complex:
        return np.frombuffer(self._values, np.complex128)

    @property
    def pressure_pa(self) -> Complex | None:
        return self.values if self.absolute else None

    @property
    def magnitude(self) -> Real:
        return np.frombuffer(self._magnitude, np.float64)

    @property
    def level_db(self) -> Real:
        return np.frombuffer(self._level, np.float64)

    @property
    def phase_deg(self) -> Real:
        return np.frombuffer(self._phase, np.float64)


def _two_sum(a: Real, b: Real) -> tuple[Real, Real]:
    """Knuth TwoSum. Return the rounded sum and its exact residual."""
    high = a + b
    part = high - a
    return high, (a - (high - part)) + (b - part)


def _three_way(a: Complex, b: Complex, c: Complex) -> Complex:
    """Bound expansion storage without changing the order of any sum."""
    block = 2048
    if a.size <= block:
        return _three_way_block(a, b, c)
    result = np.empty_like(a)
    for start in range(0, a.size, block):
        part = slice(start, start + block)
        result[part] = _three_way_block(a[part], b[part], c[part])
    return result


def _three_way_block(a: Complex, b: Complex, c: Complex) -> Complex:
    """Accumulate three finite paths as nonoverlapping binary64 partials.

    Both Cartesian coordinates are independent. Insert c into the smaller
    residual first, then into the high part, as in a streaming accurate sum.
    The final rounding must include the low tail even at an exact midpoint.
    """
    high, low = _two_sum(a.view(np.float64), b.view(np.float64))
    middle, tail = _two_sum(c.view(np.float64), low)
    total, error = _two_sum(middle, high)
    # With no middle residual, the tail alone determines the final rounding.
    total = np.where(error == 0, total + tail, total)
    # The tail can tip a tie toward the adjacent float only when it
    # continues in the same direction as the rounding error. Twice the
    # error reaches that neighbor exactly in the halfway case.
    same_sign = ((error < 0) & (tail < 0)) | ((error > 0) & (tail > 0))
    twice = error + error
    neighbor = total + twice
    result = np.where(same_sign & (neighbor - total == twice), neighbor, total)
    # Like fsum, return positive zero after complete cancellation.
    return (result + 0.0).view(np.complex128)


def _total(responses: Sequence[AcousticResponse]) -> AcousticTotal:
    """Sum Cartesian components, preserving small residuals through cancellation."""
    first = responses[0]
    hz = first.frequency_hz
    absolute = first.reference.absolute
    arrays = [r.values for r in responses]
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        if len(arrays) == 1:
            values = arrays[0]
        elif len(arrays) == 2:
            values = arrays[0] + arrays[1]
        # Avoid the vector setup cost for very short recordings.
        elif len(arrays) == 3 and hz.size >= 64:
            try:
                values = _three_way(*arrays)
            except FloatingPointError:
                # A trial neighbor can overflow even when the sum is finite.
                values = _stream_sum(arrays)
        else:
            values = _stream_sum(arrays)
        magnitude = np.abs(values)
        if not np.isfinite(magnitude).all():
            raise ValueError("Combined magnitude outside numerical range")
        active = magnitude != 0
        level = np.full(hz.shape, -np.inf)
        level[active] = 20 * np.log10(magnitude[active])
        if absolute:
            level[active] -= 20 * np.log10(20e-6)
        phase = _phase(values, active)
    return AcousticTotal(
        absolute,
        hz.tobytes(),
        values.tobytes(),
        magnitude.tobytes(),
        level.tobytes(),
        phase.tobytes(),
    )


def _stream_sum(arrays: Sequence[Complex]) -> Complex:
    values = np.empty_like(arrays[0])
    for target, columns in (
        (values.real, [a.real for a in arrays]),
        (values.imag, [a.imag for a in arrays]),
    ):
        target[:] = np.fromiter(
            # Stream float64 samples without retaining Python lists.
            # Keep fsum and the original order, including at nulls.
            map(fsum, zip(*(memoryview(c) for c in columns), strict=True)),
            dtype=np.float64,
            count=values.size,
        )
    return values


type Status = Literal["complete", "incomplete", "unavailable", "invalid"]


@dataclass(frozen=True, slots=True)
class SummationDiagnostic:
    """One assumption or blocking finding, with optional electrical location."""

    code: str
    components: tuple[UUID, ...] = ()
    frequency_hz: float | None = None
    nodes: tuple[UUID, ...] = ()
    detail: str = ""


@dataclass(frozen=True, slots=True, eq=False)
class SummationResult:
    """A complete directional response or an explicit reason for its absence."""

    project_id: UUID
    version_id: UUID
    plane: MeasurementPlane
    angle_deg: float
    status: Status
    total: AcousticTotal | None
    individuals: Mapping[UUID, AcousticResponse]
    references: Mapping[UUID, SummationReference]
    diagnostics: tuple[SimulationDiagnostic | SummationDiagnostic, ...]
    conditions: tuple[Conditions, ...] = ()


def _record(
    records: Sequence[AcousticMeasurement], plane: MeasurementPlane, angle: float
) -> AcousticMeasurement | None:
    return next((m for m in records if m.plane is plane and m.angle_deg == angle), None)


def _individual(
    project: Project,
    version_id: UUID,
    electrical: ElectricalResponse,
    component: UUID,
    measurement: AcousticMeasurement,
    ref: SummationReference,
) -> AcousticResponse | SummationDiagnostic:
    hz = electrical.frequency_hz
    f = measurement.frequency_hz
    if hz[0] < f[0] or hz[-1] > f[-1]:
        return SummationDiagnostic(
            "insufficient_coverage",
            (component,),
            float(hz[0] if hz[0] < f[0] else hz[-1]),
        )
    try:
        return acoustic_response(
            project, version_id, electrical, component, measurement, ref.acoustic
        )
    except ValueError as error:
        return SummationDiagnostic("invalid_response", (component,), detail=str(error))


def coherent_sum(
    project: Project,
    version_id: UUID,
    electrical: ElectricalResponse | NetworkError,
    plane: MeasurementPlane,
    angle_deg: float,
    references: Mapping[AcousticMeasurement, SummationReference],
    *,
    distinct_radiators: frozenset[UUID] = frozenset(),
) -> SummationResult:
    """Calculate one exact direction from every assigned crossover driver.

    Keep planes and raw labels separate for explicit source inspection,
    but reject conflicting aliases within the requested plane.
    Pass the solved electrical response or its original failure. A blocked
    direction retains all available individual results without a partial sum.
    """
    return _sum(
        project,
        version_id,
        electrical,
        plane,
        angle_deg,
        references,
        distinct_radiators,
    )


type FilteredPath = tuple[AcousticResponse, SummationReference] | SummationDiagnostic


@dataclass(slots=True)
class _DriveCache:
    """One graph traversal per immutable circuit and source across directions."""

    _last: tuple[Circuit, UUID, set[UUID]] | None = None

    def resolve(self, circuit: Circuit, source: UUID) -> set[UUID]:
        entry = self._last
        if entry is None or entry[0] is not circuit or entry[1] != source:
            entry = circuit, source, driven_branches(circuit, source)
            self._last = entry
        return entry[2]


def _sum(
    project: Project,
    version_id: UUID,
    electrical: ElectricalResponse | NetworkError,
    plane: MeasurementPlane,
    angle_deg: float,
    references: Mapping[AcousticMeasurement, SummationReference],
    distinct_radiators: frozenset[UUID],
    paths: Mapping[UUID, FilteredPath] | None = None,
    prepared: Mapping[UUID, PreparedRecording] | None = None,
    selected: Mapping[UUID, AcousticMeasurement] | None = None,
    disputed: tuple[UUID, ...] = (),
    drive_cache: _DriveCache | None = None,
) -> SummationResult:
    """Shared validation and pressure sum for exact or aligned spatial paths."""
    if not isinstance(plane, MeasurementPlane):
        raise ValueError("A known measurement plane is required")
    if not isinstance(distinct_radiators, frozenset) or not all(
        isinstance(d, UUID) for d in distinct_radiators
    ):
        raise TypeError("Expected a frozenset of confirmed project driver UUIDs")
    angle = finite_scalar("angle_deg", angle_deg)
    if problem := project.electrical_problem(version_id):
        raise ValueError(problem)
    circuit = project.crossover_versions.get(version_id).circuit
    parts = [c for c in circuit.components if isinstance(c, DriverElement)]
    individuals: dict[UUID, AcousticResponse] = {}
    evidence: dict[UUID, SummationReference] = {}
    notes: list[SimulationDiagnostic | SummationDiagnostic] = []

    setup: list[Conditions] = []

    def result(status: Status, total: AcousticTotal | None = None) -> SummationResult:
        return SummationResult(
            project.project_id,
            version_id,
            plane,
            angle,
            status,
            total,
            MappingProxyType(individuals),
            MappingProxyType(evidence),
            tuple(notes),
            tuple(setup),
        )

    if isinstance(electrical, NetworkError):
        notes.append(
            SummationDiagnostic(
                electrical.code,
                electrical.component_ids,
                electrical.frequency_hz,
                electrical.node_ids,
            )
        )
        if electrical.code in {
            "unassigned_driver",
            "missing_impedance",
            "missing_ground",
            "empty_network",
            "open_terminal",
            "floating_network",
        } or (
            electrical.code == "single_source_required" and not electrical.component_ids
        ):
            return result("incomplete")
        return result("invalid")
    notes.extend(electrical.diagnostics)
    if (
        circuit != electrical.circuit
        or {c.component_id for c in parts} != electrical.drivers.keys()
    ):
        notes.append(SummationDiagnostic("electrical_mismatch"))
        return result("invalid")
    if not parts:
        notes.append(SummationDiagnostic("no_drivers"))
        return result("unavailable")

    driven = (
        driven_branches(circuit, electrical.source_component_id)
        if drive_cache is None
        else drive_cache.resolve(circuit, electrical.source_component_id)
    )
    invalid = False
    incomplete = False
    for part in parts:
        key = part.component_id
        if part.driver_id is None:
            notes.append(SummationDiagnostic("unassigned_driver", (key,)))
            incomplete = True
            continue
        if key not in driven:
            notes.append(SummationDiagnostic("disconnected_branch", (key,)))
            incomplete = True
            continue
        driver = project.get_driver(part.driver_id)
        if driver.settings.target_distance_m is not None:
            notes.append(SummationDiagnostic("unsupported_distance", (key,)))
            invalid = True
            continue
        if key in disputed:
            notes.append(SummationDiagnostic("ambiguous_direction", (key,)))
            invalid = True
            continue
        if paths is None:
            m = (
                selected.get(key)
                if selected is not None
                else _record(driver.definition.acoustic_measurements, plane, angle)
            )
            if m is None:
                code = (
                    "missing_direction"
                    if driver.definition.acoustic_measurements
                    else "missing_measurement"
                )
                notes.append(SummationDiagnostic(code, (key,)))
                continue
            if selected is None:
                # The exact-query API never substitutes another plane or
                # angle, even if it is the only copy of a physical direction.
                _, conflicts = indexed(
                    (
                        item
                        for item in driver.definition.acoustic_measurements
                        if item.plane is plane
                    ),
                    driver.definition.specifications,
                    references,
                )
                if physical(plane, angle) in conflicts:
                    notes.append(SummationDiagnostic("ambiguous_direction", (key,)))
                    invalid = True
                    continue
            ref = references.get(m, SummationReference())
            if not isinstance(ref, SummationReference):
                raise TypeError("Expected SummationReference for each recording")
            if prepared and key in prepared:
                recording = prepared[key]
                if (
                    recording.measurement is not m
                    or recording.reference != ref.acoustic
                ):
                    raise ValueError("Inconsistent extension source.")
                try:
                    response: AcousticResponse | SummationDiagnostic = _filter(
                        project, version_id, electrical, key, recording
                    )
                except ValueError as exc:
                    response = SummationDiagnostic(
                        "invalid_response", (key,), detail=str(exc)
                    )
            else:
                response = _individual(project, version_id, electrical, key, m, ref)
        else:
            path = paths[key]
            if isinstance(path, SummationDiagnostic):
                notes.append(path)
                invalid |= path.code == "invalid_response"
                incomplete = True
                continue
            response, ref = path
        evidence[key] = ref
        if isinstance(response, SummationDiagnostic):
            notes.append(response)
            invalid |= response.code == "invalid_response"
            continue
        individuals[key] = response
        setup.extend(
            conditions(driver.definition.specifications, m)
            for m in response.measurements
        )
        missing = ~np.isfinite(response.values)
        if missing.any():
            code = (
                "missing_phase"
                if response.measurement.phase_deg is None
                else "undefined_phase"
            )
            notes.append(
                SummationDiagnostic(
                    code, (key,), float(response.frequency_hz[missing.argmax()])
                )
            )
            incomplete = True

    if invalid:
        return result("invalid")
    if incomplete or len(individuals) != len(parts):
        return result("incomplete" if incomplete or individuals else "unavailable")
    if conflict := mismatch(setup):
        notes.append(SummationDiagnostic(conflict, tuple(individuals)))
        return result("invalid")
    if not _compatible(individuals, evidence, notes, distinct_radiators):
        return result("invalid")
    try:
        total = _total(tuple(individuals.values()))
    except (ValueError, FloatingPointError, OverflowError) as error:
        notes.append(SummationDiagnostic("numerical_range", detail=str(error)))
        return result("invalid")
    return result("complete", total)


def _compatible(
    individuals: Mapping[UUID, AcousticResponse],
    evidence: Mapping[UUID, SummationReference],
    notes: list[SimulationDiagnostic | SummationDiagnostic],
    confirmed: frozenset[UUID],
) -> bool:
    """Compare already-scaled outputs. No conversions or timing shifts here."""
    valid = True
    groups: dict[str, dict[str, list[UUID]]] = {"timing": {}, "amplitude": {}}
    assignments: dict[UUID, list[UUID]] = {}
    if len({r.reference.absolute for r in individuals.values()}) != 1:
        notes.append(SummationDiagnostic("mixed_scales", tuple(individuals)))
        valid = False
    # A common gain cannot reconcile recordings made at different known
    # drives when their imported levels are deliberately left unscaled.
    if valid and any(r.reference.preserve_level for r in individuals.values()):
        drives = {
            r.reference.voltage_rms_v
            for r in individuals.values()
            if r.reference.voltage_rms_v is not None
        }
        if len(drives) > 1 or any(
            not r.reference.preserve_level and r.reference.voltage_rms_v is not None
            for r in individuals.values()
        ):
            notes.append(
                SummationDiagnostic("incompatible_excitation", tuple(individuals))
            )
            valid = False
    for key, response in individuals.items():
        assignments.setdefault(response.driver_id, []).append(key)
        ref = evidence[key]
        active = np.any(response.values != 0)
        for kind, group, required in (
            ("timing", ref.timing, active),
            ("amplitude", ref.amplitude, not ref.acoustic.absolute),
        ):
            if not required:
                continue
            if group is None:
                notes.append(SummationDiagnostic(f"unknown_{kind}", (key,)))
                valid = False
                continue
            groups[kind].setdefault(group.name, []).append(key)
            if group.origin == "assumed":
                notes.append(SummationDiagnostic(f"assumed_{kind}", (key,)))
        if ref.acoustic.voltage_rms_v is None:
            if ref.assume_compatible_excitation:
                notes.append(SummationDiagnostic("assumed_excitation", (key,)))
            else:
                notes.append(SummationDiagnostic("unknown_excitation", (key,)))
                valid = False
    for kind, names in groups.items():
        if len(names) > 1:
            keys = tuple(k for ids in names.values() for k in ids)
            notes.append(SummationDiagnostic(f"incompatible_{kind}", keys))
            valid = False
    for driver, components in assignments.items():
        if len(components) > 1:
            if driver in confirmed:
                code = "confirmed_distinct_radiators"
            else:
                code = "unconfirmed_repeated_driver"
                valid = False
            notes.append(SummationDiagnostic(code, tuple(components)))
    return valid
