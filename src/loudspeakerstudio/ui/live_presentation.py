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
from loudspeakerstudio.application.spatial import SpatialSettings
from loudspeakerstudio.models import Capacitor, Inductor, Project, Resistor
from loudspeakerstudio.simulation.spatial import Direction as Polar

_VALUES = {
    "coil",
    "resistance_ohm",
    "capacitance_f",
    "inductance_h",
    "esr_ohm",
    "dcr_ohm",
}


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
) -> tuple[object, ...] | None:
    """Identify a visual frame across edits of the five passive values.

    A plotted direction or metric can remain visible even if other directions
    were unavailable, derived or measured on a restricted band. This identity
    never authorizes reuse of a solve, a cursor reading or an export.
    """
    current = model.current
    electrical = current.electrical
    if electrical is None or current.failure:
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
        tuple(model.context_choices.items()),
        current.reduction,
        settings,
        electrical.frequency_hz.tobytes(),
    )


def shared_forward(
    active: Project, model: WorkspaceSimulation, counts: Mapping[Direction, int]
) -> bool:
    """Only share a unique, complete, full-band original with consistent distance."""
    direction = model.direction
    if (
        not direction
        or direction[1] != 0
        or not complete(model.current.measured)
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
