"""Resolve a project snapshot for the results workspace without presentation state."""

from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from uuid import UUID

import numpy as np

from loudspeakerstudio.models import (
    AcousticMeasurement,
    Capacitor,
    Circuit,
    DriverElement,
    ImpedanceMeasurement,
    Inductor,
    MeasurementPlane,
    Project,
    Resistor,
)
from loudspeakerstudio.models.measurement_evidence import (
    canonical,
    declaration,
    indexed,
    physical,
)
from loudspeakerstudio.simulation import AcousticReference as AcousticReference
from loudspeakerstudio.simulation import (
    ElectricalResponse,
    NetworkError,
    ReferenceGroup,
    ResolvedImpedance,
    SummationReference,
    SummationResult,
    common_frequency_coverage,
    electrical_response,
    frequency_grid,
    interpolate_impedance,
    solve_network,
)
from loudspeakerstudio.simulation.directional import DriverPhase
from loudspeakerstudio.simulation.extension import Guide, comparison, splice
from loudspeakerstudio.simulation.spatial import Direction as Polar
from loudspeakerstudio.simulation.spatial import Real
from loudspeakerstudio.simulation.summation import _sum as coherent_sum
from loudspeakerstudio.simulation.topology import driven_circuit

from .extension import TerminalResponses, identity, target
from .measurement_warnings import load_warning
from .spatial import SpatialCache, SpatialSettings, SpatialSnapshot

type Direction = tuple[MeasurementPlane, float]


def elements(project: Project) -> tuple[DriverElement, ...]:
    return tuple(
        c
        for c in project.active_version.circuit.components
        if isinstance(c, DriverElement)
    )


def effective_project(project: Project) -> Project:
    """A temporary electrical snapshot with the same project and version IDs."""
    version = project.active_version
    circuit = driven_circuit(version.circuit)
    if circuit is version.circuit:
        return project
    return project.update_version(replace(version, circuit=circuit, layout=None))


def acoustic_context(project: Project) -> tuple[object, ...]:
    """Include setup changes and alternate labels in the cache key."""
    return tuple(
        (
            d.acoustic_measurements,
            d.specifications.horizontal,
            d.specifications.vertical,
        )
        for part in elements(project)
        if part.driver_id
        for d in (project.get_driver(part.driver_id).definition,)
    )


def reference_axis(project: Project) -> Direction | None:
    """Prefer the most complete measured zero-degree plane. Never use off-axis."""
    active = effective_project(project)
    candidates = [d for d in directions(active) if d[1] == 0]

    def coverage(direction: Direction) -> tuple[int, int]:
        records = recordings(active, direction)
        return len(records), sum(
            m.phase_deg is not None and m.plane is direction[0]
            for m in records.values()
        )

    return max(candidates, key=coverage, default=None)


def direction_counts(project: Project) -> Counter[Direction]:
    """Count participating drivers at each recorded direction in one pass."""
    project = effective_project(project)
    counts: Counter[Direction] = Counter()
    for c in elements(project):
        if c.driver_id:
            counts.update(
                {
                    (m.plane, canonical(m.angle_deg))
                    for m in project.get_driver(
                        c.driver_id
                    ).definition.acoustic_measurements
                    if m.plane is not None and m.angle_deg is not None
                }
            )
    return counts


def directions(project: Project) -> list[Direction]:
    """Union for inspection, including directions with incomplete coverage."""
    return sorted(
        direction_counts(project),
        key=lambda pair: (pair[1] != 0, pair[0].value, abs(pair[1]), pair[1]),
    )


def recordings(
    project: Project, direction: Direction | None
) -> dict[UUID, AcousticMeasurement]:
    """Bind decisions to physical recordings, retaining disputed legacy raw slots."""
    if direction is None:
        return {}
    if canonical(direction[1]) != direction[1]:
        # Preserve a raw legacy scope only for its actual raw recordings.
        # Its confirmation cannot implicitly grant the new canonical scope.
        return {
            c.component_id: m
            for c in elements(project)
            if c.driver_id
            for m in project.get_driver(c.driver_id).definition.acoustic_measurements
            if (m.plane, m.angle_deg) == direction
        }
    groups, conflicts = _sweep(project, None, direction)
    records = groups[direction]
    if direction in conflicts:
        # Legacy decisions must remain loadable even if a physical conflict
        # now prevents calculation. Never offer these slots to the pressure sum.
        for c in elements(project):
            if c.driver_id and c.component_id in conflicts[direction]:
                for m in project.get_driver(
                    c.driver_id
                ).definition.acoustic_measurements:
                    if (m.plane, m.angle_deg) == direction:
                        records[c.component_id] = m
    return records


def _sweep(
    project: Project,
    metadata: Mapping[AcousticMeasurement, AcousticReference] | None,
    only: Direction | None = None,
) -> tuple[
    dict[Direction, dict[UUID, AcousticMeasurement]], dict[Direction, tuple[UUID, ...]]
]:
    """Group before filtering. Keep a disputed slot to block interpolation."""
    requested = [only] if only else list(direction_counts(project))
    groups: dict[Direction, dict[UUID, AcousticMeasurement]] = {
        d: {} for d in requested
    }
    disputed: dict[Direction, tuple[UUID, ...]] = {}
    for part in elements(project):
        if not part.driver_id:
            continue
        driver = project.get_driver(part.driver_id).definition
        series = driver.acoustic_measurements
        if only:
            target = physical(*only)
            series = tuple(
                m
                for m in series
                if m.plane is not None
                and m.angle_deg is not None
                and physical(m.plane, m.angle_deg) == target
            )
        selected, conflicts = indexed(series, driver.specifications, metadata)
        for d, group in groups.items():
            key = physical(*d)
            if key in conflicts:
                disputed[d] = (*disputed.get(d, ()), part.component_id)
            elif key in selected:
                group[part.component_id] = selected[key]
    return groups, disputed


@dataclass(frozen=True)
class Context:
    project_id: UUID
    version_id: UUID
    circuit: Circuit
    direction: Direction | None
    recordings: tuple[tuple[UUID, AcousticMeasurement], ...]
    loads: tuple[ImpedanceMeasurement | None, ...]


def _simulation_circuit(circuit: Circuit) -> Circuit:
    """Compare driven nominal inputs without metadata or unused nodes."""
    circuit = driven_circuit(circuit)
    parts = []
    for part in circuit.components:
        if isinstance(part, Inductor) and part.coil is not None:
            # Keep unresolved links distinguishable from legacy assumed-zero DCR.
            if not part.missing_dcr:
                part = replace(part, coil=None, tolerance_percent=None)
        elif isinstance(part, (Resistor, Inductor, Capacitor)):
            if part.tolerance_percent is not None:
                part = replace(part, tolerance_percent=None)
        elif isinstance(part, DriverElement) and (
            part.polarity is not None or part.extension is not None
        ):
            part = replace(part, polarity=None, extension=None)
        parts.append(part)
    if tuple(parts) != circuit.components:
        circuit = replace(circuit, components=parts)
    used = {
        node
        for c in circuit.components
        for node in (c.positive_node_id, c.negative_node_id)
        if node is not None
    }
    if circuit.ground_node_id is not None:
        used.add(circuit.ground_node_id)
    if len(used) == len(circuit.nodes):
        return circuit
    return replace(circuit, nodes=tuple(n for n in circuit.nodes if n.node_id in used))


def scope(project: Project, direction: Direction | None) -> Context:
    """Tie declarations to exact participating recordings, assignments and drive."""
    project = effective_project(project)
    v = project.active_version
    records = recordings(project, direction)
    loads = tuple(
        project.get_driver(c.driver_id).definition.impedance_measurement
        for c in elements(project)
        if c.driver_id
    )
    return Context(
        project.project_id,
        v.version_id,
        _simulation_circuit(v.circuit),
        direction,
        tuple(records.items()),
        loads,
    )


@dataclass(frozen=True)
class Results:
    electrical: ElectricalResponse | None = None
    acoustic: SummationResult | None = None
    problem: str = ""
    failure: NetworkError | None = None
    reduction: tuple[float, float] | None = None
    inactive: tuple[UUID, ...] = ()
    original: SummationResult | None = None
    extension_warning: str = ""
    extended: frozenset[UUID] = frozenset()
    guides: Mapping[UUID, tuple[Guide | None, Guide | None]] = field(
        default_factory=dict, compare=False, repr=False
    )

    load_advice: str = ""

    @property
    def measured(self) -> "Results":
        """Directional analyses always use the unmodified measured axis."""
        return (
            replace(
                self,
                acoustic=self.original,
                original=None,
                extension_warning="",
                extended=frozenset(),
                guides={},
            )
            if self.original is not None
            else self
        )


def calculate(
    project: Project,
    direction: Direction | None,
    references: Mapping[AcousticMeasurement, SummationReference],
    distinct: frozenset[UUID] = frozenset(),
    *,
    reduce_range: bool = False,
    workspace: "WorkspaceSimulation | None" = None,
    extend_axis: bool = True,
) -> Results:
    """Solve actual loads first. Acoustic gaps cannot invalidate electrical data."""
    if problem := project.electrical_problem(project.active_version.version_id):
        return Results(problem=problem)
    active = effective_project(project)
    solved = _calculate(
        active, direction, references, distinct, reduce_range, workspace
    )
    if (
        extend_axis
        and direction
        and direction[1] == 0
        and solved.acoustic
        and not any(
            d.code == "ambiguous_direction" for d in solved.acoustic.diagnostics
        )
        and solved.electrical
    ):
        solved = _extend(
            active,
            direction,
            references,
            distinct,
            solved,
            workspace.terminal if workspace else TerminalResponses(),
        )
    if active is project:
        return solved
    included = {c.component_id for c in active.active_version.circuit.components}
    return replace(
        solved,
        inactive=tuple(
            c.component_id
            for c in project.active_version.circuit.components
            if c.component_id not in included
        ),
    )


def _extend(
    project: Project,
    direction: Direction,
    references: Mapping[AcousticMeasurement, SummationReference],
    distinct: frozenset[UUID],
    solved: Results,
    cache: TerminalResponses,
) -> Results:
    electrical = solved.electrical
    assert electrical is not None
    parts = elements(project)
    links = [
        (p, p.extension)
        for p in parts
        if p.extension and p.extension.enabled and p.extension.design
    ]
    warnings = []
    if any(
        (saved := p.extension)
        and not saved.enabled
        and saved.chamber
        and target(project, saved) is None
        for p in parts
    ):
        warnings.append("Bass extension off. Select an available enclosure chamber.")
    if not links and not warnings:
        return solved
    records = recordings(project, direction)
    fits = {}
    for part, link in links:
        uid = part.component_id
        measurement = records.get(uid)
        try:
            if measurement is None:
                raise ValueError("Import a 0° measurement.")
            if (
                sum(
                    (other.design, other.chamber) == (link.design, link.chamber)
                    for _, other in links
                )
                > 1
                and link.chamber
            ):
                raise ValueError("Use each enclosure chamber only once.")
            spectrum = cache.get(project, link)
            ref = references.get(measurement, SummationReference())
            fits[uid] = splice(
                measurement, ref.acoustic, spectrum, electrical.frequency_hz, link
            )
        except (ValueError, ArithmeticError) as error:
            warnings.append(
                f"{part.reference} · Low Frequency Extension inactive. {error}"
            )
    total = (
        coherent_sum(
            project,
            project.active_version.version_id,
            electrical,
            *direction,
            references,
            distinct,
            prepared={uid: fit.merged for uid, fit in fits.items()},
            selected=records,
        )
        if fits
        else solved.acoustic
    )
    guides = {}
    if total and total.total:
        for uid, fit in fits.items():
            try:
                guides[uid] = (
                    comparison(project, electrical, total, uid, fit, simulated=False),
                    comparison(project, electrical, total, uid, fit, simulated=True),
                )
            except (ArithmeticError, ValueError) as error:
                warnings.append(f"Comparison unavailable. {error}")
    return replace(
        solved,
        guides=guides,
        acoustic=total,
        original=solved.acoustic,
        extension_warning=" ".join(warnings),
        extended=frozenset(fits.keys() & total.individuals.keys())
        if total
        else frozenset(),
    )


def solve_grid(
    circuit: Circuit, loads: Mapping[UUID, ImpedanceMeasurement], hz: Real
) -> ElectricalResponse:
    """Resolve the same physical loads for every direction on this grid."""
    resolved = {
        key: ResolvedImpedance(hz, interpolate_impedance(record, hz))
        for key, record in loads.items()
    }
    return electrical_response(solve_network(circuit, hz, resolved))


def _calculate(
    project: Project,
    direction: Direction | None,
    references: Mapping[AcousticMeasurement, SummationReference],
    distinct: frozenset[UUID],
    reduce_range: bool,
    workspace: "WorkspaceSimulation | None",
) -> Results:
    v = project.active_version
    if not v.circuit.components:
        return Results(problem="Empty circuit")
    loads: dict[UUID, ImpedanceMeasurement] = {}
    for c in elements(project):
        if c.driver_id is None:
            return Results(problem=f"Assign a driver to {c.reference}.")
        m = project.get_driver(c.driver_id).definition.impedance_measurement
        if m is None:
            return Results(problem=f"Import impedance for {c.reference}.")
        if m.phase_deg is None:
            return Results(problem=f"Import impedance with phase for {c.reference}.")
        loads[c.component_id] = m
    required: list[AcousticMeasurement | ImpedanceMeasurement] = list(loads.values())
    electrical_range = common_frequency_coverage(required) if required else None
    if electrical_range and electrical_range.actual_hz is None:
        return Results(problem="No common impedance range within 20 Hz – 20 kHz.")
    groups, conflicts = (
        _sweep(project, workspace.metadata if workspace else None, direction)
        if direction
        else ({}, {})
    )
    if direction:
        required.extend(groups[direction].values())
    shared = common_frequency_coverage(required) if required else None
    coverage = shared if shared and shared.actual_hz else electrical_range
    reduction = coverage.actual_hz if coverage and coverage.status != "full" else None
    if electrical_range and electrical_range.status != "full" and not reduce_range:
        return Results(
            problem="Confirm the available frequency range.", reduction=reduction
        )
    try:
        if reduce_range and reduction and coverage:
            hz = coverage.grid(allow_reduction=True)
        else:
            hz = frequency_grid()
        e = workspace._electrical_for(project, loads, hz) if workspace else None
        if e is None:
            e = solve_grid(v.circuit, loads, hz)
    except NetworkError as error:
        return Results(problem=error.code, failure=error, reduction=reduction)
    except ValueError:
        return Results(
            problem="Check impedance samples and frequency coverage.",
            reduction=reduction,
        )
    notices: dict[str, list[str]] = {}
    for c in elements(project):
        if message := load_warning(loads[c.component_id]):
            notices.setdefault(message, []).append(c.reference)
    advice = " ".join(
        f"{', '.join(names)} · {message}" for message, names in notices.items()
    )
    if direction is None:
        return Results(
            e,
            load_advice=advice,
            problem="Import a 0° acoustic measurement for each driver."
            if loads
            else "Add a driver branch.",
            reduction=reduction,
        )
    r = coherent_sum(
        project,
        v.version_id,
        e,
        *direction,
        references,
        distinct,
        selected=groups[direction],
        disputed=conflicts.get(direction, ()),
    )
    return Results(e, r, reduction=reduction, load_advice=advice)


@dataclass(frozen=True)
class Confirmation:
    compatible: bool = False
    repeated: bool = False
    reduced: bool = False


class WorkspaceSimulation:
    """Project measurement declarations and one transient calculation."""

    def __init__(self, project_id: UUID | None = None) -> None:
        self.on_reference_change: Callable[[], None] | None = None
        self.metadata: dict[AcousticMeasurement, AcousticReference] = {}
        self.confirmed: frozenset[AcousticMeasurement] = frozenset()
        self.context_choices: dict[Context, Confirmation] = {}
        self.direction: Direction | None = None
        self.current = Results()
        self.terminal = TerminalResponses()
        self._last: tuple[Context, tuple[object, ...], tuple[object, ...]] | None = None
        # A short wheel reversal often revisits the exact solved circuit.
        self._recent: list[tuple[tuple[object, ...], Results]] = []
        self._angular: dict[Direction, tuple[tuple[object, ...], Results]] = {}
        self._project_id = project_id
        self._spatial = SpatialCache()

    @property
    def project_id(self) -> UUID | None:
        """Identity owning the current reference state."""
        return self._project_id

    def declare(
        self, measurements: list[AcousticMeasurement], ref: AcousticReference
    ) -> None:
        changed = {
            m for m in measurements if self.metadata.get(m, AcousticReference()) != ref
        }
        if changed:
            self.metadata.update(dict.fromkeys(changed, ref))
            self.confirmed = self.confirmed.difference(changed)
            if self.on_reference_change:
                self.on_reference_change()

    def confirmation(self, project: Project) -> Confirmation:
        context = scope(project, self.direction)
        return replace(
            self.context_choices.get(context, Confirmation()),
            compatible=bool(self.confirmed)
            and self.confirmed == self._inventory(project),
        )

    @staticmethod
    def _inventory(project: Project) -> frozenset[AcousticMeasurement]:
        return frozenset(
            m for d in project.drivers for m in d.definition.acoustic_measurements
        )

    def confirm(self, project: Project, choice: Confirmation) -> None:
        """Cover the current project recordings, never future imports."""
        if project.project_id != self._project_id:
            raise ValueError("Refresh the project before confirming references")
        context = scope(project, self.direction)
        before = self.confirmed, self.context_choices.get(context)
        self.confirmed = self._inventory(project) if choice.compatible else frozenset()
        if choice.repeated or choice.reduced:
            self.context_choices[context] = replace(choice, compatible=False)
        else:
            self.context_choices.pop(context, None)
        if self.on_reference_change and before != (
            self.confirmed,
            self.context_choices.get(context),
        ):
            self.on_reference_change()

    def _electrical_for(
        self, active: Project, loads: Mapping[UUID, ImpedanceMeasurement], hz: Real
    ) -> ElectricalResponse | None:
        """Check the previous nominal network after resolving coverage and consent."""
        if not self._last:
            return None
        previous = self._last[0]
        version = active.active_version
        # The nominal circuit fixes driver order and assignments. Measurements
        # are immutable snapshots. No sample arrays need hashing or copying.
        if (
            previous.project_id != active.project_id
            or previous.version_id != version.version_id
            or previous.loads != tuple(loads.values())
            or previous.circuit != _simulation_circuit(version.circuit)
        ):
            return None
        # Angular entries have the same electrical scope and are dropped on
        # every conventional miss. Distinct approved bands can coexist.
        e = self.current.electrical
        if e is None or not np.array_equal(e.frequency_hz, hz):
            for _, result in self._angular.values():
                e = result.electrical
                if e is not None and np.array_equal(e.frequency_hz, hz):
                    break
            else:
                # The worker may have solved this band before publishing the
                # measured sweep. Its cache has an independent lifetime.
                e = self._spatial.electrical_candidate(active, loads, hz)
                if (
                    e is None
                    or e.circuit is None
                    or _simulation_circuit(e.circuit) != previous.circuit
                ):
                    return None
        # Acoustic validation requires the exact current circuit, including
        # symbol polarity and tolerance metadata omitted from nominal inputs.
        return (
            e if e.circuit == version.circuit else replace(e, circuit=version.circuit)
        )

    def refresh(self, project: Project) -> Results:
        if self._project_id != project.project_id:
            self._spatial = SpatialCache()
            self._recent.clear()
            self.terminal = TerminalResponses()
            self.direction = None
            self.confirmed = frozenset()
            self.context_choices.clear()
            self.metadata.clear()
            self._project_id = project.project_id
        if problem := project.electrical_problem(project.active_version.version_id):
            self._last = None
            self._angular.clear()
            self.current = Results(problem=problem)
            return self.current
        valid = self._inventory(project)
        self.confirmed = self.confirmed.intersection(valid)
        impedances = {d.definition.impedance_measurement for d in project.drivers}
        self.metadata = {m: r for m, r in self.metadata.items() if m in valid}
        scoped = {k.version_id for k in self.context_choices}
        versions = {
            version.version_id: _simulation_circuit(version.circuit)
            for version in project.crossover_versions.versions
            if version.version_id in scoped
        }
        self.context_choices = {
            k: v
            for k, v in self.context_choices.items()
            if versions.get(k.version_id) == k.circuit
            and all(m in valid for _, m in k.recordings)
            and all(m in impedances for m in k.loads)
        }
        active = effective_project(project)
        if self.direction:
            self.direction = (self.direction[0], canonical(self.direction[1]))
        if self.direction not in directions(active):
            self.direction = reference_axis(active)
        context = scope(project, self.direction)
        confirmation = self.context_choices.get(context, Confirmation())
        records = recordings(active, self.direction)
        v = active.active_version
        drivers = [
            (project.get_driver(c.driver_id), v.element_polarity(c))
            for c in elements(active)
            if c.driver_id
        ]
        # Other directions have their own cache keys. Include declarations on
        # every alias of this direction, even when the chosen row is unchanged.
        selected = physical(*self.direction) if self.direction else None
        common = (
            tuple(c.component_id for c in project.active_version.circuit.components),
            confirmation,
            tuple(
                (m, ref)
                for m, ref in self.metadata.items()
                if m.plane is not None
                and m.angle_deg is not None
                and physical(m.plane, m.angle_deg) == selected
            ),
            acoustic_context(active),
            tuple((d.settings, polarity) for d, polarity in drivers),
        )
        key = context, common, identity(active)
        if self._last == key:
            # Keep the exact snapshot required by later acoustic comparisons
            # while retaining the computed electrical arrays and acoustic result.
            e = self.current.electrical
            if e is not None and e.circuit != v.circuit:
                self.current = replace(
                    self.current, electrical=replace(e, circuit=v.circuit)
                )
            return self.current
        # Include the exact circuit as well as the normalized scientific key.
        # This also preserves inactive branch and diagnostic identities.
        request = key, project.active_version.circuit
        for previous, result in reversed(self._recent):
            if previous == request:
                self.current = result
                self._angular.clear()
                self._last = key
                return result
        refs = self._references(records)
        distinct = (
            frozenset(d.driver_id for d, _ in drivers)
            if confirmation.repeated
            else frozenset()
        )
        self.current = calculate(
            project,
            self.direction,
            refs,
            distinct,
            reduce_range=confirmation.reduced,
            workspace=self,
        )
        if self.current.electrical:
            self._recent.append((request, self.current))
            del self._recent[:-8]
        self._angular.clear()
        self._last = key
        return self.current

    def _references(
        self, records: Mapping[UUID, AcousticMeasurement]
    ) -> dict[AcousticMeasurement, SummationReference]:
        # Ordinary imports assume shared timing, levels and excitation.
        # This grants no calibration and never writes to the evidence store.
        group = ReferenceGroup("shared measurement setup", "assumed")
        refs = {}
        for m in records.values():
            declared = self.metadata.get(m, AcousticReference())
            mode = declared.phase_mode
            if mode == "unknown":
                mode = (
                    "unwrapped"
                    if declaration(m, "phase_mode") == "unwrapped"
                    else "wrapped"
                )
            ref = replace(
                declared, preserve_level=not declared.absolute, phase_mode=mode
            )
            refs[m] = SummationReference(
                acoustic=ref,
                timing=group,
                amplitude=group,
                assume_compatible_excitation=ref.voltage_rms_v is None,
            )
        return refs

    def spatial_identity(self, active: Project) -> tuple[object, ...]:
        """Extend the last conventional request with the entire active sweep."""
        records = tuple(
            m
            for c in elements(active)
            if c.driver_id
            for m in active.get_driver(c.driver_id).definition.acoustic_measurements
        )
        return (
            self,
            # The last key item contains only the on-axis bass splice.
            self._last[:-1] if self._last else None,
            records,
            tuple(self.metadata.items()),
            tuple(self.context_choices.items()),
        )

    def detached(self, cache: SpatialCache) -> "WorkspaceSimulation":
        """Capture immutable results and private mutable state, without UI callbacks."""
        owner = WorkspaceSimulation(self.project_id)
        owner.metadata = self.metadata.copy()
        owner.context_choices = self.context_choices.copy()
        owner.confirmed = self.confirmed
        owner.direction = self.direction
        owner.current = self.current
        owner._last = self._last
        # The mapping is private to the request. Its immutable entries belong
        # to this electrical solve and refresh clears them on a new solve.
        owner._angular = self._angular.copy()
        owner._spatial = cache
        return owner

    def spatial(
        self,
        project: Project,
        settings: SpatialSettings = SpatialSettings(),
        *,
        max_gap_deg: float = 15,
        driver_phase: DriverPhase = "system",
        allow_reduction: bool = False,
    ) -> SpatialSnapshot:
        """Explicit request. Consent and phase assertions apply to this call only."""
        self.refresh(project)
        if problem := project.electrical_problem(project.active_version.version_id):
            raise ValueError(problem)
        return self._spatial.request(
            self,
            effective_project(project),
            settings,
            max_gap_deg,
            driver_phase,
            allow_reduction,
        )

    def directional_snapshot(
        self,
        project: Project,
        settings: SpatialSettings,
        planes: frozenset[MeasurementPlane],
    ) -> SpatialSnapshot:
        """Original and mirrored directions for live plots without Spinorama."""
        self.refresh(project)
        if problem := project.electrical_problem(project.active_version.version_id):
            raise ValueError(problem)
        return self._spatial.request(
            self, effective_project(project), settings, planes=planes
        )

    def _original_sum(
        self,
        direction: Direction,
        records: dict[UUID, AcousticMeasurement],
        base: Context,
    ) -> SummationResult | None:
        """Offer only full-grid results computed by this exact workspace revision."""
        entry = self._angular.get(direction)
        if not entry or self.context_choices or self.current.reduction:
            return None
        key, result = entry
        if (
            result.electrical is not self.current.electrical
            or result.reduction
            or result.failure
            or result.problem
            or result.inactive != self.current.inactive
            or key
            != self._angular_key(
                replace(base, direction=direction, recordings=tuple(records.items())),
                records,
                Confirmation(),
            )
        ):
            return None
        return result.acoustic

    def _angular_key(
        self,
        context: Context,
        records: dict[UUID, AcousticMeasurement],
        choice: Confirmation,
        disputed: tuple[UUID, ...] = (),
    ) -> tuple[object, ...]:
        return (
            context,
            choice,
            disputed,
            tuple(self.metadata.get(m) for m in records.values()),
        )

    def angular_results(
        self, project: Project, *, planes: frozenset[MeasurementPlane] | None = None
    ) -> dict[Direction, Results]:
        """Resolve original directions, always including both shared axes."""
        self.refresh(project)
        if project.electrical_problem(project.active_version.version_id):
            return {}
        active = effective_project(project)
        base = scope(active, None)
        groups, conflicts = _sweep(active, self.metadata)
        for stale in self._angular.keys() - groups.keys():
            del self._angular[stale]
        return {
            direction: self._angular_response(
                active, base, direction, records, conflicts.get(direction, ())
            )
            for direction, records in groups.items()
            if planes is None
            or direction[0] in planes
            or Polar(*direction).key[0] == "axis"
        }

    def angular(self, project: Project, direction: Direction) -> Results:
        """Evaluate one measured direction independently of SPL visibility."""
        self.refresh(project)
        if project.electrical_problem(project.active_version.version_id):
            return self.current
        active = effective_project(project)
        direction = (direction[0], canonical(direction[1]))
        groups, conflicts = _sweep(active, self.metadata, direction)
        return self._angular_response(
            active,
            scope(active, None),
            direction,
            groups[direction],
            conflicts.get(direction, ()),
        )

    def _angular_response(
        self,
        active: Project,
        base: Context,
        direction: Direction,
        records: dict[UUID, AcousticMeasurement],
        disputed: tuple[UUID, ...],
    ) -> Results:
        if direction == self.direction:
            return self.current.measured
        context = replace(base, direction=direction, recordings=tuple(records.items()))
        choice = self.context_choices.get(context, Confirmation())
        key = self._angular_key(context, records, choice, disputed)
        cache = self._angular.get(direction)
        if cache and cache[0] == key:
            saved = cache[1]
            if (
                saved.electrical
                and saved.electrical.circuit != active.active_version.circuit
            ):
                saved = replace(
                    saved,
                    electrical=replace(
                        saved.electrical, circuit=active.active_version.circuit
                    ),
                )
                self._angular[direction] = (key, saved)
            return saved
        refs = self._references(records)
        distinct = frozenset(
            c.driver_id for c in elements(active) if choice.repeated and c.driver_id
        )
        # Reuse the electrical solve on the full grid. Each reduced range
        # decision is bound to the exact direction and its recordings.
        e = self.current.electrical
        partial = any(
            m.frequency_hz[0] > 20 or m.frequency_hz[-1] < 20000
            for m in records.values()
        )
        if e is None or self.current.reduction or choice.reduced or partial:
            result = calculate(
                active,
                direction,
                refs,
                distinct,
                reduce_range=choice.reduced,
                workspace=self,
                extend_axis=False,
            )
        else:
            total = coherent_sum(
                active,
                active.active_version.version_id,
                e,
                *direction,
                refs,
                distinct,
                selected=records,
                disputed=disputed,
            )
            result = Results(e, total)
        if self.current.inactive:
            result = replace(result, inactive=self.current.inactive)
        self._angular[direction] = (key, result)
        return result

    def set_decision(
        self, project: Project, direction: Direction | None, choice: Confirmation
    ) -> None:
        """Set only the exceptional directional permissions, retaining legacy data."""
        key = scope(project, direction)
        previous = self.context_choices.get(key)
        if choice.repeated or choice.reduced:
            self.context_choices[key] = replace(choice, compatible=False)
        else:
            self.context_choices.pop(key, None)
        if previous != self.context_choices.get(key) and self.on_reference_change:
            self.on_reference_change()
