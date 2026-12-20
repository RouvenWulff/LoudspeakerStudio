"""Inspect a spatial calculation without repeating it. See docs/result-quality.md."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum, auto
from math import fsum, isfinite, isnan
from types import MappingProxyType

import numpy as np

from loudspeakerstudio.models import MeasurementPlane

from .angular import AngularResult
from .energy import REAR_WEIGHT, EnergyAnalysis, RearEstimation
from .spatial import (
    Direction,
    DirectionalResponse,
    InputKind,
    PhysicalKey,
    _check_sources,
)
from .spinorama import (
    GROUP_WEIGHTS,
    ON_AXIS_WEIGHTS,
    REFLECTION_WEIGHTS,
    SOUND_POWER_WEIGHTS,
    WINDOW_WEIGHTS,
    Curve,
    Spinorama,
)
from .summation import SummationResult


class Origin(StrEnum):
    """Independent facts about contributing inputs and operations."""

    ORIGINAL_INPUT = auto()
    MEASURED_INPUT = auto()
    ANALYTICAL_INPUT = auto()
    ELECTRICAL_TRANSFER = auto()
    COHERENT_SUM = auto()
    FREQUENCY_INTERPOLATION = auto()
    ANGULAR_INTERPOLATION = auto()
    HORIZONTAL_SYMMETRY = auto()
    VERTICAL_SYMMETRY = auto()
    SPATIAL_MEAN = auto()
    E90 = auto()
    DIRECTIVITY_INDEX = auto()
    ROOM_PREDICTION = auto()


class Support(StrEnum):
    """Disjoint categories for allocating the weight of each physical cell."""

    ORIGINAL = auto()
    MEASURED = auto()
    ANALYTICAL = auto()
    CALCULATED = auto()
    REFLECTED = auto()
    INTERPOLATED = auto()
    REFLECTED_INTERPOLATION = auto()


class Reason(StrEnum):
    MISSING_DIRECTION = auto()
    INSUFFICIENT_FRONT = auto()
    ESTIMATION_DISABLED = auto()
    COMPLETE_POWER = auto()
    SUPERSEDED = auto()
    UNSUPPORTED_DOMAIN = auto()
    PARTIAL_REAR = auto()
    DUPLICATE = auto()
    REFERENCE = auto()
    GRID = auto()
    MISSING_PHASE = auto()
    INVALID_INPUT = auto()
    DEPENDENCY = auto()
    UNDEFINED = auto()
    NUMERICAL_RANGE = auto()


class BinState(StrEnum):
    FINITE = auto()
    NEGATIVE_INFINITY = auto()
    POSITIVE_INFINITY = auto()
    UNDEFINED = auto()
    UNAVAILABLE = auto()


@dataclass(frozen=True, slots=True)
class Diagnostic:
    code: Reason
    detail: str
    direction: PhysicalKey | None = None


@dataclass(frozen=True, slots=True)
class Evidence:
    """One supported target. Follow originals to sums, drivers and recordings."""

    response: DirectionalResponse
    angular: AngularResult | None
    originals: tuple[DirectionalResponse, ...]
    kind: Support
    origins: frozenset[Origin]
    assumptions: frozenset[str]


def _trace(response: DirectionalResponse, angular: AngularResult | None) -> Evidence:
    origins = {Origin.ORIGINAL_INPUT}
    assumptions: set[str] = set()
    if response.reference.group.origin == "assumed":
        assumptions.add("assumed_spatial_reference")
    parents = response.supports or (response,)
    originals = tuple(r.reflected_from or r for r in parents)
    for original in originals:
        source = original.source
        if original.input_kind is InputKind.MEASURED:
            origins.add(Origin.MEASURED_INPUT)
        if original.input_kind is InputKind.ANALYTICAL:
            origins.add(Origin.ANALYTICAL_INPUT)
        if source is not None:
            origins.update(
                (Origin.MEASURED_INPUT, Origin.ELECTRICAL_TRANSFER, Origin.COHERENT_SUM)
            )
            assumptions.update(note.code for note in source.diagnostics)
            for path in source.individuals.values():
                if path.frequency_interpolated:
                    origins.add(Origin.FREQUENCY_INTERPOLATION)
                if path.angular is not None:
                    origins.add(Origin.ANGULAR_INTERPOLATION)
                    assumptions.add("driver_" + path.angular.method)
                if "shortest_arc_assumed" in path.issues:
                    assumptions.add("frequency_shortest_arc")

    driver_mirror = any(parent.driver_mirrored for parent in originals)
    if driver_mirror:
        assumptions.add("driver_horizontal_symmetry")
    reflected = (
        driver_mirror
        or response.reflected_from is not None
        or any(p.reflected_from is not None for p in parents)
    )
    if reflected:
        flag = (
            Origin.HORIZONTAL_SYMMETRY
            if response.direction.plane is MeasurementPlane.HORIZONTAL
            else Origin.VERTICAL_SYMMETRY
        )
        origins.add(flag)
        assumptions.add(flag.value)
    if len(parents) == 2 or Origin.ANGULAR_INTERPOLATION in origins:
        origins.add(Origin.ANGULAR_INTERPOLATION)
        assumptions.add("linear_angular_magnitude")
        kind = Support.REFLECTED_INTERPOLATION if reflected else Support.INTERPOLATED
    elif reflected:
        kind = Support.REFLECTED
    elif response.source is not None:
        kind = Support.CALCULATED
    elif response.input_kind is InputKind.MEASURED:
        kind = Support.MEASURED
    elif response.input_kind is InputKind.ANALYTICAL:
        kind = Support.ANALYTICAL
    else:
        kind = Support.ORIGINAL
    return Evidence(
        response, angular, originals, kind, frozenset(origins), frozenset(assumptions)
    )


@dataclass(frozen=True, slots=True)
class Coverage:
    """Normalized weights over a named spatial definition, including gaps."""

    required: Mapping[PhysicalKey, float]
    supported: Mapping[PhysicalKey, Evidence]
    missing: frozenset[PhysicalKey]
    invalid: frozenset[PhysicalKey]
    weight_by_kind: Mapping[Support, float]
    supported_weight: float

    @property
    def unsupported_weight(self) -> float:
        return 1.0 - self.supported_weight


def _weights(items: Sequence[tuple[Direction, float]]) -> Mapping[PhysicalKey, float]:
    total = fsum(w for _, w in items)
    return MappingProxyType({d.key: w / total for d, w in items})


_AXIS = _weights(ON_AXIS_WEIGHTS)
_WINDOW = _weights(WINDOW_WEIGHTS)
_REFLECTIONS = _weights(REFLECTION_WEIGHTS)
_GROUPS = {name: _weights(items) for name, items in GROUP_WEIGHTS.items()}
_POWER = _weights(SOUND_POWER_WEIGHTS)

_E90_LIMITS = (
    "unvalidated_below_500_hz",
    "unvalidated_above_16_khz",
    "dipole_or_open_baffle",
    "electrostatic_panel",
    "rear_driver_or_port",
    "cardioid",
    "side_cancellation",
    "asymmetric_or_multiple_lobes",
)


@dataclass(frozen=True, slots=True)
class PartialDomain:
    """Named restricted definition alongside the corresponding full support."""

    template: str
    complete: Coverage | None = None
    included_groups: tuple[str, ...] = ()
    excluded_groups: tuple[str, ...] = ()
    partial_groups: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ResultQuality:
    """Inspect one curve. Derived indices have separate dependency coverages."""

    curve: Curve
    coverage: Coverage | None
    dependencies: tuple[ResultQuality, ...]
    origins: frozenset[Origin]
    assumptions: frozenset[str]
    diagnostics: tuple[Diagnostic, ...]
    estimation: RearEstimation | None = None
    domain: PartialDomain | None = None

    @property
    def partial(self) -> bool:
        return self.domain is not None

    @property
    def available(self) -> bool:
        return self.curve.reason is None

    @property
    def estimated(self) -> bool:
        return Origin.E90 in self.origins

    @property
    def estimated_rear_weight(self) -> float | None:
        return REAR_WEIGHT if self.estimated else None

    @property
    def limitations(self) -> tuple[str, ...]:
        return _E90_LIMITS if self.estimated else ()

    def bin_state(self, index: int) -> BinState:
        """Classify a sample on demand without building masks for every curve."""
        values = self.curve.level_db
        if values is None:
            return BinState.UNAVAILABLE
        value = float(values[index])
        if isfinite(value):
            return BinState.FINITE
        if isnan(value):
            return BinState.UNDEFINED
        return BinState.NEGATIVE_INFINITY if value < 0 else BinState.POSITIVE_INFINITY

    @property
    def undefined_indices(self) -> tuple[int, ...]:
        values = self.curve.level_db
        if values is None:
            return ()
        return tuple(map(int, np.flatnonzero(np.isnan(values))))


@dataclass(frozen=True, slots=True)
class QualityReport:
    """By curve name, including the five group names. Source retains all inputs."""

    source: Spinorama | EnergyAnalysis
    results: Mapping[str, ResultQuality]
    failed_sums: Mapping[PhysicalKey, SummationResult]

    def __getitem__(self, name: str) -> ResultQuality:
        return self.results[name]

    @property
    def subset(self) -> Coverage | None:
        """AAEA support and normalization denominator, only if actually used."""
        if isinstance(self.source, EnergyAnalysis):
            result = self[self.source.available_angle.name]
            if result.available:
                return result.coverage
        return None

    def comparable_subset(self, other: QualityReport) -> bool:
        """Check AAEA support, grid and reference compatibility, not accuracy."""
        a, b = self.source, other.source
        if not isinstance(a, EnergyAnalysis) or not isinstance(b, EnergyAnalysis):
            return False
        x, y = a.available_angle.average, b.available_angle.average
        if x is None or y is None or x.reference != y.reference:
            return False
        left, right = self.subset, other.subset
        if (
            left is None
            or right is None
            or left.supported.keys() != right.supported.keys()
        ):
            return False
        if not np.array_equal(x.frequency_hz, y.frequency_hz):
            return False
        try:
            _check_sources(x.contributions + y.contributions)
        except ValueError:
            return False
        return True


# Adapt existing calculation diagnostics at a single boundary. The original
# reason and any upstream failure objects remain available to the caller.
_CAUSES = {
    "Rear estimation disabled": Reason.ESTIMATION_DISABLED,
    "Complete Sound Power available": Reason.COMPLETE_POWER,
    "Partial rear coverage": Reason.PARTIAL_REAR,
    "Missing required front directions": Reason.INSUFFICIENT_FRONT,
    "No weighted directions": Reason.MISSING_DIRECTION,
    "Ambiguous physical directions": Reason.DUPLICATE,
    "Incompatible spatial references": Reason.REFERENCE,
    "Incompatible relative amplitude groups": Reason.REFERENCE,
    "Incompatible excitation for unscaled levels": Reason.REFERENCE,
    "Different project or version": Reason.REFERENCE,
    "incompatible_amplitude_reference": Reason.REFERENCE,
    "incompatible_amplitude": Reason.REFERENCE,
    "incompatible_timing": Reason.REFERENCE,
    "incompatible_excitation": Reason.REFERENCE,
    "unknown_timing": Reason.REFERENCE,
    "unknown_amplitude": Reason.REFERENCE,
    "unknown_excitation": Reason.REFERENCE,
    "mixed_scales": Reason.REFERENCE,
    "common_frequency_grid_required": Reason.GRID,
    "A common frequency grid is required": Reason.GRID,
    "missing_phase": Reason.MISSING_PHASE,
    "undefined_phase": Reason.UNDEFINED,
    "outside_coverage": Reason.MISSING_DIRECTION,
    "angular_gap_exceeds_limit": Reason.MISSING_DIRECTION,
    "missing_measurement": Reason.MISSING_DIRECTION,
    "missing_direction": Reason.MISSING_DIRECTION,
    "ambiguous_direction": Reason.DUPLICATE,
    "insufficient_coverage": Reason.GRID,
    "range_consent_required": Reason.GRID,
    "incompatible_recordings": Reason.REFERENCE,
    "incompatible_distance": Reason.REFERENCE,
    "unconfirmed_driver_phase": Reason.MISSING_PHASE,
    "numerical_range": Reason.NUMERICAL_RANGE,
    "Spatial mean outside numerical range": Reason.NUMERICAL_RANGE,
    "Angular magnitude outside numerical range": Reason.NUMERICAL_RANGE,
    "Directivity index outside float64 range": Reason.NUMERICAL_RANGE,
}


class _Inventory:
    """Index the physical keys once per report, including rejected requests."""

    def __init__(
        self,
        source: Spinorama | EnergyAnalysis,
        failures: Mapping[PhysicalKey, SummationResult],
    ) -> None:
        regular = source.regular if isinstance(source, EnergyAnalysis) else source
        self.validated_subset = (
            isinstance(source, EnergyAnalysis)
            and source.available_angle.average is not None
        )
        invalid = (
            {d.key for d in source.invalid}
            if isinstance(source, EnergyAnalysis)
            else set()
        )
        if not failures.keys() <= invalid:
            raise ValueError("Reserve failed sums in unavailable before calculation")
        self.notes: dict[PhysicalKey, tuple[Diagnostic, ...]] = {}
        self.invalid = invalid | regular.duplicate_keys
        self.evidence: dict[PhysicalKey, Evidence] = {}
        for key in invalid:
            self.notes[key] = (
                Diagnostic(Reason.INVALID_INPUT, "unusable_original", key),
            )
        for key in regular.duplicate_keys:
            self.notes[key] = (
                Diagnostic(Reason.DUPLICATE, "Multiple observations", key),
            )
        for item in source.observations:
            angular = item if isinstance(item, AngularResult) else None
            if isinstance(item, AngularResult):
                if item.spectrum is None:
                    key = item.requested.key
                    self.notes[key] = self.notes.get(key, ()) + tuple(
                        Diagnostic(_CAUSES.get(d, Reason.INVALID_INPUT), d, key)
                        for d in item.diagnostics
                    )
                    continue
                response = item.spectrum
            else:
                response = item
            key = response.direction.key
            if key not in self.invalid and key in _POWER:
                self.evidence[key] = _trace(response, angular)
        for key, failed in failures.items():
            self.notes[key] += tuple(
                Diagnostic(_CAUSES.get(d.code, Reason.INVALID_INPUT), d.code, key)
                for d in failed.diagnostics
                if not d.code.startswith("assumed_")
            )

    def coverage(
        self, weights: Mapping[PhysicalKey, float], curve: Curve
    ) -> tuple[Coverage, tuple[Diagnostic, ...]]:
        supported = {k: self.evidence[k] for k in weights if k in self.evidence}
        invalid = self.invalid.intersection(weights)
        missing = frozenset(weights.keys() - supported.keys() - invalid)
        notes = [
            note
            for k in weights
            for note in self.notes.get(k, ())
            if k not in supported
        ]
        # An incomplete query may stop before validating its remaining inputs.
        # With no preferred reference, a conflicting set has no defensible
        # jointly supported subset. Never pick a winner by input order.
        if curve.reason and not self.validated_subset and len(supported) > 1:
            problems = _conflicts(supported)
            if problems:
                notes.extend(problems)
                invalid.update(supported)
                supported.clear()
        if missing and not any(n.code is Reason.MISSING_DIRECTION for n in notes):
            notes.append(
                Diagnostic(Reason.MISSING_DIRECTION, "Missing required directions")
            )
        portions: dict[Support, list[float]] = {}
        for key, evidence in supported.items():
            portions.setdefault(evidence.kind, []).append(weights[key])
        coverage = Coverage(
            weights,
            MappingProxyType(supported),
            missing,
            frozenset(invalid),
            MappingProxyType({k: fsum(w) for k, w in portions.items()}),
            1.0
            if len(supported) == len(weights)
            else fsum(weights[k] for k in supported),
        )
        return coverage, tuple(notes)


def _conflicts(inputs: Mapping[PhysicalKey, Evidence]) -> list[Diagnostic]:
    notes = []
    responses = [e.response for e in inputs.values()]
    first = responses[0]
    if any(r.reference != first.reference for r in responses[1:]):
        notes.append(Diagnostic(Reason.REFERENCE, "Incompatible spatial references"))
    if any(
        not np.array_equal(first.frequency_hz, r.frequency_hz) for r in responses[1:]
    ):
        notes.append(Diagnostic(Reason.GRID, "A common frequency grid is required"))
    if not notes:
        try:
            _check_sources([(r, 1.0) for r in responses])
        except ValueError as exc:
            notes.append(Diagnostic(Reason.REFERENCE, str(exc)))
    return notes


def _result(
    curve: Curve,
    *,
    coverage: Coverage | None = None,
    notes: tuple[Diagnostic, ...] = (),
    dependencies: tuple[ResultQuality, ...] = (),
    operation: Origin | None = None,
    estimation: RearEstimation | None = None,
    domain: PartialDomain | None = None,
) -> ResultQuality:
    origins: set[Origin] = set()
    assumptions: set[str] = set()
    if curve.reason is None:
        if operation:
            origins.add(operation)
        if coverage is not None:
            for item in coverage.supported.values():
                origins.update(item.origins)
                assumptions.update(item.assumptions)
        for dependency in dependencies:
            origins.update(dependency.origins)
            assumptions.update(dependency.assumptions)
        if operation is Origin.E90 and estimation is not None:
            assumptions.add(estimation.value)
    else:
        for dependency in dependencies:
            if not dependency.available:
                notes += (Diagnostic(Reason.DEPENDENCY, dependency.curve.name),)
                notes += dependency.diagnostics
        code = _CAUSES.get(curve.reason)
        if code is not None or not notes:
            notes += (Diagnostic(code or Reason.INVALID_INPUT, curve.reason),)
    return ResultQuality(
        curve,
        coverage,
        dependencies,
        frozenset(origins),
        frozenset(assumptions),
        tuple(dict.fromkeys(notes)),
        estimation,
        domain,
    )


def assess(
    source: Spinorama | EnergyAnalysis, *, failed_sums: Sequence[SummationResult] = ()
) -> QualityReport:
    """Inspect one existing snapshot. Reserve failed sums during analysis first."""
    if not isinstance(source, (Spinorama, EnergyAnalysis)):
        raise TypeError("Expected Spinorama or EnergyAnalysis")
    failures: dict[PhysicalKey, SummationResult] = {}
    for failed in failed_sums:
        key = Direction(failed.plane, failed.angle_deg).key
        if key in failures or failed.status == "complete":
            raise ValueError("Expected one unsuccessful sum per failed key")
        failures[key] = failed
    inventory = _Inventory(source, failures)
    regular = source.regular if isinstance(source, EnergyAnalysis) else source
    results: dict[str, ResultQuality] = {}

    def direct(
        curve: Curve,
        weights: Mapping[PhysicalKey, float],
        groups: tuple[ResultQuality, ...] = (),
    ) -> ResultQuality:
        coverage, notes = inventory.coverage(weights, curve)
        quality = _result(
            curve,
            coverage=coverage,
            notes=notes,
            dependencies=groups,
            operation=Origin.SPATIAL_MEAN if len(weights) > 1 else None,
        )
        results[curve.name] = quality
        return quality

    direct(regular.on_axis, _AXIS)
    window = direct(regular.listening_window, _WINDOW)
    groups = tuple(direct(c, _GROUPS[k]) for k, c in regular.groups.items())
    direct(regular.early_reflections, _REFLECTIONS, groups)
    power = direct(regular.sound_power, _POWER)
    for curve in (regular.spdi, regular.erdi, regular.pir):
        results[curve.name] = _result(
            curve,
            dependencies=tuple(results[c.name] for c in curve.inputs),
            operation=Origin.ROOM_PREDICTION
            if curve is regular.pir
            else Origin.DIRECTIVITY_INDEX,
        )
    if isinstance(source, EnergyAnalysis):
        # The subset and the estimate share the full-sphere reference grid.
        # Missing cells are expected for both, not errors of a valid subset.
        invalid_notes = tuple(
            n for k in sorted(inventory.invalid) for n in inventory.notes[k]
        )
        subset = _result(
            source.available_angle,
            coverage=power.coverage,
            notes=invalid_notes,
            operation=Origin.SPATIAL_MEAN,
        )
        results[subset.curve.name] = subset
        estimate = _result(
            source.estimated_sound_power,
            coverage=power.coverage,
            dependencies=(subset,)
            if source.estimation is not RearEstimation.DISABLED and not power.available
            else (),
            operation=Origin.E90,
            estimation=source.estimation,
        )
        results[estimate.curve.name] = estimate
        index = source.estimated_spdi
        results[index.name] = _result(
            index,
            dependencies=(window, estimate),
            operation=Origin.DIRECTIVITY_INDEX,
            estimation=source.estimation,
        )
    return QualityReport(source, MappingProxyType(results), MappingProxyType(failures))
