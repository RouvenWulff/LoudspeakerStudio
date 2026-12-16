"""Resolve a project snapshot for the results workspace without presentation state."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from uuid import UUID

from loudspeakerstudio.models import (
    AcousticMeasurement,
    Circuit,
    CrossoverVersion,
    DriverElement,
    ImpedanceMeasurement,
    MeasurementPlane,
    Project,
)
from loudspeakerstudio.simulation import AcousticReference as AcousticReference
from loudspeakerstudio.simulation import (
    ElectricalResponse,
    NetworkError,
    ReferenceGroup,
    ResolvedImpedance,
    SummationReference,
    SummationResult,
    coherent_sum,
    common_frequency_coverage,
    electrical_response,
    frequency_grid,
    interpolate_impedance,
    solve_network,
)

type Direction = tuple[MeasurementPlane, float]


def elements(project: Project) -> tuple[DriverElement, ...]:
    return tuple(
        c
        for c in project.active_version.circuit.components
        if isinstance(c, DriverElement)
    )


def directions(project: Project) -> list[Direction]:
    """Union for inspection, including directions with incomplete coverage."""
    pairs = {
        (m.plane, m.angle_deg)
        for c in elements(project)
        if c.driver_id
        for m in project.get_driver(c.driver_id).definition.acoustic_measurements
        if m.plane is not None and m.angle_deg is not None
    }
    return sorted(
        pairs, key=lambda pair: (pair[1] != 0, pair[0].value, abs(pair[1]), pair[1])
    )


def recordings(
    project: Project, direction: Direction | None
) -> dict[UUID, AcousticMeasurement]:
    return {
        c.component_id: m
        for c in elements(project)
        if c.driver_id
        for m in project.get_driver(c.driver_id).definition.acoustic_measurements
        if (m.plane, m.angle_deg) == direction
    }


@dataclass(frozen=True)
class Context:
    project_id: UUID
    version_id: UUID
    circuit: Circuit
    direction: Direction | None
    recordings: tuple[tuple[UUID, AcousticMeasurement], ...]
    loads: tuple[ImpedanceMeasurement | None, ...]


def _simulation_circuit(version: CrossoverVersion) -> Circuit:
    """Ignore nodes belonging exclusively to free artwork in the cache key.

    Preserve every component, open terminal, reference and legacy declaration.
    The solver still receives the complete validated circuit on a cache miss.
    """
    circuit = version.circuit
    if not version.layout or not version.layout.junctions:
        return circuit
    floating = {j.node for j in version.layout.junctions}
    if circuit.ground_node_id is not None:
        floating.discard(circuit.ground_node_id)
    for c in circuit.components:
        for node in (c.positive_node_id, c.negative_node_id):
            if node is not None:
                floating.discard(node)
    if not floating:
        return circuit
    return replace(
        circuit, nodes=tuple(n for n in circuit.nodes if n.node_id not in floating)
    )


def scope(project: Project, direction: Direction | None) -> Context:
    """Tie declarations to exact participating recordings, assignments and drive."""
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
        _simulation_circuit(v),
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


def calculate(
    project: Project,
    direction: Direction | None,
    references: Mapping[AcousticMeasurement, SummationReference],
    distinct: frozenset[UUID] = frozenset(),
    *,
    reduce_range: bool = False,
) -> Results:
    """Solve actual loads first. Acoustic gaps cannot invalidate electrical data."""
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
    required.extend(recordings(project, direction).values())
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
        resolved = {
            key: ResolvedImpedance(hz, interpolate_impedance(record, hz))
            for key, record in loads.items()
        }
        e = electrical_response(solve_network(v.circuit, hz, resolved))
    except NetworkError as error:
        return Results(problem=error.code, failure=error, reduction=reduction)
    except ValueError:
        return Results(
            problem="Check impedance samples and frequency coverage.",
            reduction=reduction,
        )
    if direction is None:
        return Results(
            e,
            problem="Import acoustic data with plane and angle."
            if loads
            else "Add a driver branch.",
            reduction=reduction,
        )
    r = coherent_sum(
        project, v.version_id, e, *direction, references, distinct_radiators=distinct
    )
    return Results(e, r, reduction=reduction)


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
        self._last: tuple[object, ...] = ()
        self._project_id = project_id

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

    def refresh(self, project: Project) -> Results:
        if self._project_id != project.project_id:
            self.direction = None
            self.confirmed = frozenset()
            self.context_choices.clear()
            self.metadata.clear()
            self._project_id = project.project_id
        valid = self._inventory(project)
        self.confirmed = self.confirmed.intersection(valid)
        impedances = {d.definition.impedance_measurement for d in project.drivers}
        self.metadata = {m: r for m, r in self.metadata.items() if m in valid}
        versions = {
            version.version_id: _simulation_circuit(version)
            for version in project.crossover_versions.versions
        }
        self.context_choices = {
            k: v
            for k, v in self.context_choices.items()
            if versions.get(k.version_id) == k.circuit
            and all(m in valid for _, m in k.recordings)
            and all(m in impedances for m in k.loads)
        }
        choices = directions(project)
        if self.direction not in choices:
            self.direction = choices[0] if choices else None
        context = scope(project, self.direction)
        confirmation = self.context_choices.get(context, Confirmation())
        compatible = all(m in self.confirmed for _, m in context.recordings)
        records = recordings(project, self.direction)
        drivers = [
            project.get_driver(c.driver_id) for c in elements(project) if c.driver_id
        ]
        v = project.active_version
        key = (
            context,
            compatible,
            confirmation,
            tuple(self.metadata.get(m) for m in records.values()),
            tuple((d.settings, v.polarity_for(d.driver_id)) for d in drivers),
        )
        if self._last == key:
            # Keep the exact snapshot required by later acoustic comparisons
            # while retaining the computed electrical arrays and acoustic result.
            e = self.current.electrical
            if e is not None and e.circuit != v.circuit:
                self.current = replace(
                    self.current, electrical=replace(e, circuit=v.circuit)
                )
            return self.current
        group = ReferenceGroup("confirmed", "assumed")
        refs = {}
        for m in records.values():
            declared = self.metadata.get(m, AcousticReference())
            # The project declaration explicitly permits short-arc interpolation
            # for unspecified phase formats. Never change the recording itself.
            ref = replace(
                declared,
                preserve_level=not declared.absolute,
                phase_mode="wrapped"
                if compatible and declared.phase_mode == "unknown"
                else declared.phase_mode,
            )
            refs[m] = SummationReference(
                acoustic=ref,
                timing=group if compatible else None,
                amplitude=group if compatible else None,
                assume_compatible_excitation=compatible and ref.voltage_rms_v is None,
            )
        distinct = (
            frozenset(d.driver_id for d in drivers)
            if confirmation.repeated
            else frozenset()
        )
        self.current = calculate(
            project, self.direction, refs, distinct, reduce_range=confirmation.reduced
        )
        self._last = key
        return self.current
