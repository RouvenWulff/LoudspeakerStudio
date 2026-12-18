"""Eligibility of live plots. Never use presentation state as simulation input."""

from collections.abc import Mapping
from dataclasses import fields

from loudspeakerstudio.application.simulation import (
    Direction,
    Results,
    WorkspaceSimulation,
    elements,
    recordings,
)
from loudspeakerstudio.application.spatial import SpatialSettings, SpatialSnapshot
from loudspeakerstudio.models import Capacitor, Inductor, Project, Resistor
from loudspeakerstudio.simulation.spatial import Direction as Polar

_VALUES = {"resistance_ohm", "capacitance_f", "inductance_h", "esr_ohm", "dcr_ohm"}


def complete(result: Results) -> bool:
    return bool(
        result.electrical
        and not result.failure
        and not result.problem
        and not result.reduction
        and result.acoustic
        and result.acoustic.total
    )


def compatible_context(
    project: Project,
    model: WorkspaceSimulation,
    settings: SpatialSettings,
    counts: Mapping[Direction, int],
    sweep: Mapping[Direction, Results],
) -> tuple[object, ...] | None:
    """Compare every circuit field except the five editable passive values."""
    current = model.current
    electrical = current.electrical
    if (
        not electrical
        or not complete(current)
        or model.context_choices
        or current.inactive
    ):
        return None
    size = len(elements(project))
    if (
        not counts
        or any(n != size for n in counts.values())
        or len({Polar(*d).key for d in counts}) != len(counts)
        or any(not complete(r) for r in sweep.values())
    ):
        return None
    version = project.active_version
    circuit = version.circuit
    components = tuple(
        (type(c), tuple(getattr(c, f.name) for f in fields(c) if f.name not in _VALUES))
        if isinstance(c, (Resistor, Inductor, Capacitor))
        else c
        for c in circuit.components
    )
    return (
        model,
        project.project_id,
        project.drivers,
        version.version_id,
        version.driver_polarities,
        circuit.nodes,
        circuit.ground_node_id,
        components,
        current.inactive,
        model.direction,
        tuple(model.metadata.items()),
        model.confirmed,
        settings,
        electrical.frequency_hz.tobytes(),
    )


def measured(snapshot: SpatialSnapshot, sweep: Mapping[Direction, Results]) -> bool:
    return (
        not snapshot.problem
        and not snapshot.failure
        and all(
            complete(result)
            and (q := snapshot.directions.get(Polar(*d).key)) is not None
            and q.method == "measured"
            and q.spectrum is not None
            for d, result in sweep.items()
        )
    )


def shared_forward(
    active: Project, model: WorkspaceSimulation, counts: Mapping[Direction, int]
) -> bool:
    """Only share a unique, complete, full-band original with consistent distance."""
    direction = model.direction
    if (
        not direction
        or direction[1] != 0
        or not complete(model.current)
        or model.context_choices
        or [d for d in counts if Polar(*d).key == ("axis", 0)] != [direction]
    ):
        return False
    records = recordings(active, direction)
    distances = {
        m.metadata.distance_m
        for m in records.values()
        if m.metadata and m.metadata.distance_m is not None
    }
    return (
        counts[direction] == len(records) == len(elements(active))
        and len(distances) <= 1
    )
