"""On-demand spatial results for one effective crossover version."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from types import MappingProxyType
from typing import TYPE_CHECKING
from uuid import UUID

import numpy as np

from loudspeakerstudio.models import (
    AcousticMeasurement,
    ImpedanceMeasurement,
    MeasurementPlane,
    Project,
)
from loudspeakerstudio.models._numeric import finite_scalar
from loudspeakerstudio.models.measurement_evidence import (
    canonical,
    conditions,
    indexed,
    mismatch,
)
from loudspeakerstudio.models.specifications import Specifications
from loudspeakerstudio.simulation import (
    ElectricalResponse,
    NetworkError,
    ReferenceGroup,
    SummationDiagnostic,
    SummationReference,
    SummationResult,
    common_frequency_coverage,
)
from loudspeakerstudio.simulation.angular import (
    AngularResult,
    Observation,
    Symmetry,
    apply_symmetry,
    driver_supports,
    interpolate,
)
from loudspeakerstudio.simulation.directional import (
    DriverPhase,
    Preparation,
    Recordings,
    coordinate,
    horizontal_mirrors,
)
from loudspeakerstudio.simulation.energy import RearEstimation, analyze_energy
from loudspeakerstudio.simulation.frequency import RangeHz, frequency_grid
from loudspeakerstudio.simulation.partial import (
    AVAILABLE_DI,
    HORIZONTAL,
    HORIZONTAL_DI,
    LW_PARTIAL,
    REAR,
    REAR_DI,
    partial_metrics,
)
from loudspeakerstudio.simulation.quality import QualityReport, ResultQuality, assess
from loudspeakerstudio.simulation.spatial import (
    Direction,
    DirectionalResponse,
    PhysicalKey,
    Real,
)
from loudspeakerstudio.simulation.spinorama import SOUND_POWER_WEIGHTS

if TYPE_CHECKING:
    from . import simulation as workspace

_GROUP = ReferenceGroup("shared measurement setup", "assumed")
_GRID = {d.key: d for d, _ in SOUND_POWER_WEIGHTS}
_FINE = {
    d.key: d
    for p in MeasurementPlane
    for a in range(-175, 181, 5)
    if (d := Direction(p, a)).key not in _GRID
}
type Inputs = dict[UUID, Recordings]


@dataclass(frozen=True, slots=True, kw_only=True)
class SpatialSettings:
    """Scientific system choices for one request. No persistent or display state."""

    horizontal: bool = False
    vertical: bool = False
    estimate_rear: bool = False

    def __post_init__(self) -> None:
        if not all(
            isinstance(v, bool)
            for v in (self.horizontal, self.vertical, self.estimate_rear)
        ):
            raise TypeError("Expected independent boolean spatial settings")


@dataclass(frozen=True, slots=True)
class SpatialSnapshot:
    """Use quality by curve name. Each dependency retains its actual solving grid."""

    project_id: UUID
    version_id: UUID
    settings: SpatialSettings
    max_gap_deg: float
    driver_phase: DriverPhase
    allow_reduction: bool
    inactive: tuple[UUID, ...]
    originals: Mapping[UUID, Recordings]
    directions: Mapping[PhysicalKey, AngularResult]
    quality: Mapping[str, ResultQuality]
    reports: tuple[QualityReport, ...]
    loads: Mapping[UUID, ImpedanceMeasurement]
    interpolated_loads: Mapping[RangeHz, frozenset[UUID]]
    electrical: Mapping[RangeHz, ElectricalResponse]
    problem: str
    failure: NetworkError | None
    # Plane-only desktop publications contain exact and mirrored directions,
    # with no aggregate quality report. Explicit analysis always requests all.
    planes: frozenset[MeasurementPlane] | None = None


def _inventory(
    records: Mapping[UUID, Recordings],
    specs: Mapping[UUID, Specifications],
    refs: Mapping[AcousticMeasurement, object],
    coords: Mapping[AcousticMeasurement, Direction],
) -> tuple[
    dict[PhysicalKey, Direction],
    dict[UUID, dict[PhysicalKey, AcousticMeasurement]],
    dict[PhysicalKey, list[UUID]],
]:
    axes = {}
    selected = {}
    ambiguous: dict[PhysicalKey, list[UUID]] = {}
    for component, series in records.items():
        by_key, disputed = indexed(series, specs[component], refs)
        for key in disputed:
            ambiguous.setdefault(key, []).append(component)
        for m in series:
            d = coords[m]
            axes[d.key] = Direction(
                MeasurementPlane.HORIZONTAL if d.key[0] == "axis" else d.plane, d.key[1]
            )
            # Keep disputed positions as barriers to interpolation. The plan
            # rejects any support touching one before using its samples.
            by_key.setdefault(d.key, m)
        selected[component] = by_key
    return axes, selected, ambiguous


def _intersection(bands: list[RangeHz]) -> RangeHz | None:
    if not bands:
        return None
    low = max(b[0] for b in bands)
    high = min(b[1] for b in bands)
    return (low, high) if low <= high else None


def _bands(
    queries: Mapping[PhysicalKey, AngularResult], report: QualityReport
) -> dict[RangeHz, list[str]]:
    """Intersect the actual input brackets of each metric, including both DI inputs."""

    def keys(result: ResultQuality) -> set[PhysicalKey]:
        if result.coverage:
            return set(result.coverage.required)
        return {key for dep in result.dependencies for key in keys(dep)}

    result_bands: dict[RangeHz, list[str]] = {}
    for name, value in report.results.items():
        if value.available:
            continue
        required = keys(value)
        bands = []
        for key in required:
            query = queries.get(key)
            if (
                query is None
                or not query.observations
                or query.diagnostics == ("angular_gap_exceeds_limit",)
            ):
                continue
            for obs in query.observations:
                hz = obs.spectrum.frequency_hz
                bands.append((float(hz[0]), float(hz[-1])))
        # Also align the available inputs of blocked indices. Their remaining
        # dependency diagnostics must distinguish a real gap from a grid mismatch.
        band = _intersection(bands)
        if band and len(set(bands)) > 1:
            result_bands.setdefault(band, []).append(name)
    return result_bands


type Plans = dict[PhysicalKey, tuple[Direction, Inputs, RangeHz, frozenset[UUID]]]
type Supports = dict[PhysicalKey, dict[UUID, tuple[Direction, ...]]]


@dataclass(frozen=True, slots=True)
class _Layout:
    """Read-only angular evidence and coverage, independent of circuit values."""

    axes: dict[PhysicalKey, Direction]
    targets: dict[PhysicalKey, Direction]
    ambiguous: dict[PhysicalKey, list[UUID]]
    supports: Supports
    plans: Plans
    failures: dict[PhysicalKey, SummationResult]
    refs: dict[AcousticMeasurement, SummationReference]


class SpatialCache:
    """Retain one workspace request and data-only preparation across circuit edits."""

    def __init__(self) -> None:
        self._layout: _Layout | None = None
        self._layout_key: tuple[object, ...] = ()
        self._data: tuple[object, ...] = ()
        self._key: tuple[object, ...] = ()
        self._prepared = Preparation()
        self._snapshot: SpatialSnapshot | None = None
        self._sums: dict[tuple[PhysicalKey, RangeHz], SummationResult] = {}

    def electrical_candidate(
        self, active: Project, loads: Mapping[UUID, ImpedanceMeasurement], hz: Real
    ) -> ElectricalResponse | None:
        """Match scope, loads and grid. The caller must check the nominal circuit."""
        snapshot = self._snapshot
        if (
            snapshot is None
            or snapshot.project_id != active.project_id
            or snapshot.version_id != active.active_version.version_id
            or snapshot.loads != loads
        ):
            return None
        e = snapshot.electrical.get((float(hz[0]), float(hz[-1])))
        if e is None or not np.array_equal(e.frequency_hz, hz):
            return None
        return e

    def request(
        self,
        owner: workspace.WorkspaceSimulation,
        project: Project,
        settings: SpatialSettings,
        gap: float = 15,
        phase: DriverPhase = "system",
        allow: bool = False,
        *,
        planes: frozenset[MeasurementPlane] | None = None,
    ) -> SpatialSnapshot:
        from . import simulation as workspace

        gap = finite_scalar("max_gap_deg", gap)
        if not 0 < gap < 180 or phase not in (
            "system",
            "shortest_arc",
            "jointly_unwrapped",
        ):
            raise ValueError("Invalid spatial interpolation policy")
        if not isinstance(settings, SpatialSettings) or not isinstance(allow, bool):
            raise TypeError("Expected SpatialSettings and explicit range consent")
        version = project.active_version
        if problem := project.electrical_problem(version.version_id):
            raise ValueError(problem)
        drivers = workspace.elements(project)
        records: dict[UUID, Recordings] = {}
        loads: dict[UUID, ImpedanceMeasurement] = {}
        refs: dict[AcousticMeasurement, SummationReference] = {}
        for c in drivers:
            if c.driver_id is None:
                continue
            definition = project.get_driver(c.driver_id).definition
            if definition.impedance_measurement is not None:
                loads[c.component_id] = definition.impedance_measurement
            series = tuple(
                m
                for m in definition.acoustic_measurements
                if m.plane is not None and m.angle_deg is not None
            )
            records[c.component_id] = series
        data = (
            project.project_id,
            tuple(records.items()),
            tuple((c.component_id, c.driver_id) for c in drivers),
            workspace.acoustic_context(project),
            tuple(owner.metadata.get(m) for series in records.values() for m in series),
            tuple(loads.items()),
            gap,
            phase,
        )
        choices = {
            k.direction: v
            for k, v in owner.context_choices.items()
            if k.version_id == version.version_id
            and k == workspace.scope(project, k.direction)
        }
        key = (
            data,
            version.version_id,
            version.circuit,
            owner.current.inactive,
            tuple(
                (project.get_driver(c.driver_id).settings, version.element_polarity(c))
                for c in drivers
                if c.driver_id
            ),
            choices,
            settings,
            allow,
        )
        if (
            self._snapshot is not None
            and key == self._key
            and self._snapshot.planes == planes
        ):
            return self._snapshot
        # No circuit values or electrical results in this key. Driver order,
        # assignments, evidence, coverage consent and mirror policy all matter.
        layout_key = (
            data,
            version.version_id,
            choices,
            allow,
            planes,
            tuple(
                project.get_driver(c.driver_id).settings.horizontal_symmetry
                for c in drivers
                if c.driver_id
            ),
        )
        layout = self._layout if self._layout_key == layout_key else None
        if layout is None:
            for component, series in records.items():
                for m in series:
                    refs.update(owner._references({component: m}))
        else:
            refs = layout.refs
        if data != self._data:
            self._prepared = Preparation()
            self._data = data
        run = _Calculation(
            owner,
            project,
            records,
            loads,
            refs,
            choices,
            self._prepared,
            phase,
            gap,
            allow,
            settings,
        )
        # Demand and symmetry / rear policy do not affect original sums
        # or electrical solutions. A broader request can reuse both.
        if self._snapshot and key[:-2] == self._key[:-2] and allow == self._key[-1]:
            run.electrical.update(self._snapshot.electrical)
            run.sums.update(self._sums)
        self._snapshot = run.calculate(planes, layout)
        self._layout = run.layout
        self._layout_key = layout_key
        self._sums = run.sums
        self._key = key
        return self._snapshot


class _Calculation:
    """One bounded calculation, sharing electrical and summed results by range."""

    def __init__(
        self,
        owner: workspace.WorkspaceSimulation,
        project: Project,
        records: dict[UUID, Recordings],
        loads: dict[UUID, ImpedanceMeasurement],
        refs: dict[AcousticMeasurement, SummationReference],
        choices: Mapping[workspace.Direction | None, workspace.Confirmation],
        prepared: Preparation,
        phase: DriverPhase,
        gap: float,
        allow: bool,
        settings: SpatialSettings,
    ) -> None:
        self.owner = owner
        self.project = project
        self.records = records
        self.loads = loads
        self.refs = refs
        self.choices = choices
        self.prepared = prepared
        self.phase = phase
        self.gap = gap
        self.allow = allow
        self.settings = settings
        from .simulation import elements

        drivers = {
            c.component_id: project.get_driver(c.driver_id)
            for c in elements(project)
            if c.driver_id
        }
        # A system-wide reflection must never override an individual opt-out
        # or reintroduce a direction rejected by the automatic policy.
        legacy = all(d.settings.horizontal_symmetry is None for d in drivers.values())
        self.symmetry = Symmetry(
            horizontal=settings.horizontal and legacy, vertical=settings.vertical
        )
        self.supports: Supports = {}
        self.estimation = (
            RearEstimation.E90_V1 if settings.estimate_rear else RearEstimation.DISABLED
        )
        self.electrical: dict[RangeHz, ElectricalResponse] = {}
        self.errors: dict[RangeHz, NetworkError | ValueError] = {}
        self.sums: dict[tuple[PhysicalKey, RangeHz], SummationResult] = {}
        self.failures: dict[PhysicalKey, SummationResult] = {}
        self.plans: Plans = {}
        self.layout: _Layout | None = None
        self.problem = ""
        self.failure: NetworkError | None = None

    def _inventory(self, planes: frozenset[MeasurementPlane] | None) -> None:
        from .simulation import elements

        drivers = {
            c.component_id: self.project.get_driver(c.driver_id)
            for c in elements(self.project)
            if c.driver_id
        }
        self.coords = {m: coordinate(m) for m in self.refs}
        self.specs = {
            key: driver.definition.specifications for key, driver in drivers.items()
        }
        self.axes, self.selected, self.ambiguous = _inventory(
            self.records, self.specs, self.owner.metadata, self.coords
        )
        for component, driver in drivers.items():
            for angle, record in horizontal_mirrors(driver).items():
                direction = Direction(MeasurementPlane.HORIZONTAL, angle)
                self.axes[direction.key] = direction
                self.selected[component][direction.key] = record
        mirrors = {
            mirror.key: mirror
            for d in self.axes.values()
            if (mirror := Direction(d.plane, -d.angle_deg)).key not in _GRID
        }
        self.targets = {**_GRID, **_FINE, **mirrors, **self.axes}
        if planes is not None:
            # Resolve aliases and conflicts over the entire inventory before
            # narrowing the work. Both planes need the forward and rear axes.
            self.axes = {
                k: d
                for k, d in self.axes.items()
                if k[0] == "axis" or d.plane in planes
            }

    def _blocked(
        self, d: Direction, code: str, components: tuple[UUID, ...], detail: str = ""
    ) -> SummationResult:
        return SummationResult(
            self.project.project_id,
            self.project.active_version.version_id,
            d.plane,
            d.angle_deg,
            "incomplete",
            None,
            MappingProxyType({}),
            MappingProxyType({}),
            (SummationDiagnostic(code, components, detail=detail),),
        )

    def _plan(self) -> None:
        from . import simulation as workspace

        targets = tuple(
            self.axes.values() if self.phase == "system" else self.targets.values()
        )
        supports = {
            key: driver_supports([self.targets[k] for k in series], targets, self.gap)
            for key, series in self.selected.items()
        }
        for d in targets:
            inputs: Inputs = {}
            for key, points in supports.items():
                pair = points.get(d.key, ())
                if pair and (len(pair) == 1 or self.phase != "system"):
                    group = tuple(self.selected[key][x.key] for x in pair)
                    if (
                        len(pair) == 2
                        and pair[0].key[1] < 0 < pair[1].key[1]
                        and any(
                            self.coords[m].key != x.key
                            for m, x in zip(group, pair, strict=True)
                        )
                    ):
                        continue
                    inputs[key] = group
                    self.supports.setdefault(d.key, {})[key] = pair
            missing = tuple(k for k in self.records if k not in inputs)
            if missing:
                if d.key in self.axes:
                    code = (
                        "unconfirmed_driver_phase"
                        if all(d.key in supports[k] for k in missing)
                        else "missing_direction"
                    )
                    self.failures[d.key] = self._blocked(d, code, missing)
                continue
            used = tuple(m for group in inputs.values() for m in group)
            conflicts = tuple(
                k
                for k, group in inputs.items()
                if any(k in self.ambiguous.get(self.coords[m].key, ()) for m in group)
            )
            if conflicts:
                self.failures[d.key] = self._blocked(
                    d, "ambiguous_direction", conflicts
                )
                continue
            # Reject conflicting capture distances and compare the effective
            # joint level and time reference, including both angular supports.
            conflict = mismatch(
                conditions(self.specs[k], m)
                for k, group in inputs.items()
                for m in group
            )
            if conflict:
                self.failures[d.key] = self._blocked(d, conflict, tuple(inputs))
                continue
            coverage = common_frequency_coverage([*self.loads.values(), *used])
            if coverage.actual_hz is None:
                self.failures[d.key] = self._blocked(
                    d, "insufficient_coverage", tuple(inputs)
                )
                continue
            permissions = [
                self.choices.get(
                    (self.coords[m].plane, canonical(self.coords[m].angle_deg)),
                    workspace.Confirmation(),
                )
                for m in used
            ]
            if (
                coverage.status != "full"
                and not self.allow
                and not all(c.reduced for c in permissions)
            ):
                self.failures[d.key] = self._blocked(
                    d, "range_consent_required", tuple(inputs), str(coverage.actual_hz)
                )
                continue
            distinct = frozenset(
                c.driver_id
                for c in workspace.elements(self.project)
                if c.driver_id and all(choice.repeated for choice in permissions)
            )
            self.plans[d.key] = (d, inputs, coverage.actual_hz, distinct)

    def _direction(
        self, d: Direction, inputs: Inputs, band: RangeHz, distinct: frozenset[UUID]
    ) -> SummationResult:
        from . import simulation as workspace

        key = d.key, band
        if key in self.sums:
            return self.sums[key]
        if band not in self.electrical and band not in self.errors:
            try:
                hz = (
                    frequency_grid(*band) if band[0] != band[1] else np.array([band[0]])
                )
                existing = self.owner._electrical_for(self.project, self.loads, hz)
                self.electrical[band] = existing or workspace.solve_grid(
                    self.project.active_version.circuit, self.loads, hz
                )
            except ValueError as exc:
                self.errors[band] = exc
        if band in self.errors:
            error = self.errors[band]
            if isinstance(error, NetworkError):
                self.failure = error
            self.problem = str(error)
            return self._blocked(d, "invalid_response", tuple(inputs), str(error))
        total = self.prepared.sum_direction(
            self.project,
            self.electrical[band],
            d,
            inputs,
            self.supports[d.key],
            self.refs,
            distinct,
            self.phase,
            self.gap,
        )
        self.sums[key] = total
        return total

    def _observations(
        self, band: RangeHz | None = None
    ) -> tuple[list[Observation], dict[PhysicalKey, SummationResult]]:
        originals = []
        failed = dict(self.failures)
        for key, (d, inputs, available, distinct) in self.plans.items():
            use = (
                band
                if band and band[0] >= available[0] and band[1] <= available[1]
                else available
            )
            total = self._direction(d, inputs, use, distinct)
            if total.total is None:
                failed[key] = total
            else:
                originals.append(
                    Observation(
                        DirectionalResponse.from_sum(total, _GROUP),
                        timing=_GROUP,
                        mode="wrapped",
                    )
                )
        return originals, failed

    def _evaluate(
        self, band: RangeHz | None = None
    ) -> tuple[dict[PhysicalKey, AngularResult], QualityReport]:
        originals, failed = self._observations(band)
        reserved = [self.targets[k] for k in failed]
        if self.phase == "system":
            queries = interpolate(
                originals,
                tuple(self.targets.values()),
                max_gap_deg=self.gap,
                symmetry=self.symmetry,
                unavailable=reserved,
            )
        else:
            # Never interpolate a second time through derived driver paths.
            queries = apply_symmetry(
                originals, symmetry=self.symmetry, unavailable=reserved
            )
        mapped = {q.requested.key: q for q in queries}
        energy = analyze_energy(
            [q for k, q in mapped.items() if k in _GRID or k in self.axes],
            estimation=self.estimation,
        )
        energy = replace(energy, symmetry=self.symmetry, max_gap_deg=self.gap)
        report = assess(
            energy,
            failed_sums=[v for k, v in failed.items() if k in _GRID or k in self.axes],
        )
        return mapped, report

    def _aligned_query(self, query: AngularResult) -> AngularResult:
        """Retry only this original bracket on its supported overlap."""
        plans = [self.plans[o.spectrum.direction.key] for o in query.observations]
        band = _intersection([plan[2] for plan in plans])
        if not band:
            return query
        observations = []
        for d, inputs, _, distinct in plans:
            total = self._direction(d, inputs, band, distinct)
            if total.total is None:
                return query
            observations.append(
                Observation(
                    DirectionalResponse.from_sum(total, _GROUP),
                    timing=_GROUP,
                    mode="wrapped",
                )
            )
        (result,) = interpolate(
            observations,
            [query.requested],
            max_gap_deg=self.gap,
            symmetry=self.symmetry,
        )
        return result

    def _reuse_originals(self, owner: workspace.WorkspaceSimulation) -> None:
        """Seed exact originals only after spatial coverage and reference checks."""
        from . import simulation as workspace

        e = owner.current.electrical
        if (
            self.phase != "system"
            or self.allow
            or self.choices
            or not e
            or not owner._angular
            or self.ambiguous
        ):
            return
        version = self.project.active_version
        base = workspace.scope(self.project, None)
        for key, (d, inputs, band, distinct) in self.plans.items():
            if (
                distinct
                or self.electrical.get(band) is not e
                or (key, band) in self.sums
            ):
                continue
            direction = d.plane, d.angle_deg
            records = {k: group[0] for k, group in inputs.items()}
            original = owner._original_sum(direction, records, base)
            if (
                original
                and original.status == "complete"
                and original.total
                and original.project_id == self.project.project_id
                and original.version_id == version.version_id
                and (original.plane, original.angle_deg) == direction
                and original.individuals.keys() == inputs.keys() == e.drivers.keys()
                and all(
                    original.individuals[k].measurements == (m,)
                    and original.references[k] == self.refs[m]
                    for k, m in records.items()
                )
                and np.array_equal(original.total.frequency_hz, e.frequency_hz)
            ):
                self.sums[key, band] = original

    def calculate(
        self,
        planes: frozenset[MeasurementPlane] | None = None,
        layout: _Layout | None = None,
    ) -> SpatialSnapshot:
        owner = self.owner
        if layout is None:
            self._inventory(planes)
        else:
            self.axes, self.targets = layout.axes, layout.targets
            self.ambiguous = layout.ambiguous
        current = owner.current
        e = current.electrical
        if e is not None:
            self.electrical[float(e.frequency_hz[0]), float(e.frequency_hz[-1])] = e
        if not self.records or (
            e is None and (current.failure or not current.reduction)
        ):
            self.problem = current.problem or "No active drivers"
            self.failure = current.failure
            for d in self.axes.values():
                self.failures[d.key] = self._blocked(
                    d, "invalid_response", tuple(self.records), self.problem
                )
        else:
            if layout is None:
                self._plan()
                layout = _Layout(
                    self.axes,
                    self.targets,
                    self.ambiguous,
                    self.supports,
                    self.plans,
                    self.failures,
                    self.refs,
                )
            else:
                self.plans, self.supports = layout.plans, layout.supports
                self.failures = layout.failures
            self.layout = layout
            if not self.axes:
                self.problem = "No directional recordings"
        # Reuse the workspace sum only for the same approved original inputs.
        current_sum = current.measured.acoustic
        if current_sum and current_sum.total:
            key = Direction(current_sum.plane, current_sum.angle_deg).key
            if key in self.plans:
                d, inputs, available, _ = self.plans[key]
                hz = current_sum.total.frequency_hz
                if (
                    (current_sum.plane, current_sum.angle_deg) == (d.plane, d.angle_deg)
                    and (hz[0], hz[-1]) == available
                    and all(
                        current_sum.individuals[k].measurements == records
                        for k, records in inputs.items()
                    )
                ):
                    self.sums[key, available] = current_sum
        self._reuse_originals(owner)
        if self.phase == "system" and e is not None:
            band = float(e.frequency_hz[0]), float(e.frequency_hz[-1])
            rows = [
                (d, inputs, distinct)
                for key, (d, inputs, available, distinct) in self.plans.items()
                if available == band and (key, band) not in self.sums
            ]
            totals = self.prepared.sum_exact(self.project, e, rows, self.refs)
            if totals:
                for (d, _, _), total in zip(rows, totals, strict=True):
                    self.sums[d.key, band] = total
        if planes is None:
            queries, quality, reports = self._aggregate()
        else:
            originals, failed = self._observations()
            points = apply_symmetry(
                originals,
                symmetry=self.symmetry,
                unavailable=[self.targets[k] for k in failed],
            )
            queries = {q.requested.key: q for q in points}
            quality, reports = {}, []
        interpolated = {
            band: frozenset(
                k
                for k, m in self.loads.items()
                if not np.isin(response.frequency_hz, m.frequency_hz).all()
            )
            for band, response in self.electrical.items()
        }
        return SpatialSnapshot(
            self.project.project_id,
            self.project.active_version.version_id,
            self.settings,
            self.gap,
            self.phase,
            self.allow,
            current.inactive,
            MappingProxyType(self.records),
            MappingProxyType(queries),
            MappingProxyType(quality),
            tuple(reports),
            MappingProxyType(self.loads),
            MappingProxyType(interpolated),
            MappingProxyType(self.electrical),
            self.problem,
            self.failure,
            planes,
        )

    def _aggregate(
        self,
    ) -> tuple[
        dict[PhysicalKey, AngularResult], dict[str, ResultQuality], list[QualityReport]
    ]:
        queries, initial = self._evaluate()
        reports = [initial]
        quality = dict(initial.results)
        # Only the existing metrics request grids. Derive each partial
        # and both of its index inputs on one already solved band.
        quality.update(partial_metrics(initial))
        for band, names in _bands(queries, initial).items():
            _, report = self._evaluate(band)
            reports.append(report)
            for name in names:
                quality[name] = report[name]
            aligned = partial_metrics(report)
            for name, anchor in (
                (LW_PARTIAL, "Listening Window"),
                (AVAILABLE_DI, "Available-Angle Energy Average"),
                (HORIZONTAL, "Early Reflections"),
                (HORIZONTAL_DI, "Early Reflections"),
                (REAR, "Early Reflections"),
                (REAR_DI, "ERDI"),
            ):
                if anchor not in names:
                    continue
                # Preserve a wider valid restricted band unless alignment
                # makes a more complete definition available.
                if (
                    not quality[name].available
                    or report[anchor].available
                    or (name in (HORIZONTAL, HORIZONTAL_DI) and aligned[REAR].available)
                ):
                    quality[name] = aligned[name]
        # Directional views can have more bandwidth than an aggregate metric.
        for key, query in queries.items():
            if query.diagnostics == ("common_frequency_grid_required",):
                queries[key] = self._aligned_query(query)
        return queries, quality, reports
