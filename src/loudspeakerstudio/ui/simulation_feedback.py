"""Presentation of electrical failures shared by the schematic and diagrams."""

from typing import TYPE_CHECKING

from loudspeakerstudio.models import Circuit

if TYPE_CHECKING:
    from loudspeakerstudio.simulation import NetworkError

_FAILURES = {
    "open_terminal": ("Open terminal", "Connect the open terminals."),
    "shorted_source": (
        "Source shorted",
        "Voltage source shorted. Check both terminals.",
    ),
    "missing_ground": ("Missing ground", "Set a ground reference."),
    "floating_network": ("No ground path", "Connect isolated branches to ground."),
    "source_loop": ("Source loop", "Check the loop of ideal voltage sources."),
    "unknown_node": ("Invalid connection", "Check the circuit connections."),
    "single_source_required": ("Check source", "Use one AC source."),
    "zero_input_voltage": ("Zero drive", "Set a nonzero source voltage."),
    "source_range": ("Invalid drive", "Check the source voltage and phase."),
    "unassigned_driver": ("Assign driver", "Assign a driver to the active branch."),
    "zero_driver_impedance": ("Zero impedance", "Check the zero driver impedance."),
    "missing_dcr": ("Missing DC resistance", "Enter DC resistance for this coil."),
    "missing_impedance": ("Missing impedance", "Import driver impedance with phase."),
    "invalid_impedance": ("Invalid impedance", "Check the driver impedance samples."),
    "incompatible_grid": ("Check range", "Check the shared impedance frequency range."),
    "singular": (
        "Singular circuit",
        "No unique solution. Check connections and values.",
    ),
    "ill_conditioned": (
        "Unreliable solution",
        "Unreliable solution. Check component values.",
    ),
    "current_balance": (
        "Current check failed",
        "Current balance could not be verified.",
    ),
}


def electrical_issue(error: "NetworkError") -> tuple[str, str]:
    """Return one short overlay and a plain-language explanation."""
    if error.code in {"grid_limit", "network_limit", "branch_limit"}:
        return (
            "Solver limit",
            "The circuit or frequency grid exceeds the solver limits.",
        )
    if error.code in _FAILURES:
        return _FAILURES[error.code]
    if error.frequency_hz is not None or error.code in {
        "residual",
        "factorization",
        "batch_factorization",
        "constitutive",
        "source_constraint",
        "solution_range",
        "branch_range",
    }:
        return (
            "Unreliable solution",
            "Numerical verification failed. Check component and source values.",
        )
    return "Invalid circuit", "Check circuit connections and component values."


def electrical_advice(error: "NetworkError", circuit: Circuit | None = None) -> str:
    """Identify a node only if the diagnostic actually singles it out."""
    message = electrical_issue(error)[1]
    details = []
    if error.frequency_hz is not None:
        details.append(f"{error.frequency_hz:.6g} Hz")
    if circuit and len(error.node_ids) == 1:
        node = error.node_ids[0]
        if node == circuit.ground_node_id:
            details.append("Ground")
        else:
            for part in circuit.components:
                if node in (part.positive_node_id, part.negative_node_id):
                    sign = "+" if node == part.positive_node_id else "−"
                    details.append(f"Node at {part.reference}{sign}")
                    break
    if circuit and len(error.component_ids) == 1:
        for part in circuit.components:
            if part.component_id == error.component_ids[0]:
                details.append(part.reference)
                break
    return " · ".join([message, *details])
