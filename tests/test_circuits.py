"""Verify component values, circuit structure and independent editing states."""

import subprocess
import sys
from dataclasses import FrozenInstanceError, replace
from uuid import UUID, uuid4

import numpy as np
import pytest

from loudspeakerstudio.models import (
    ACVoltageSource,
    Capacitor,
    Circuit,
    CircuitNode,
    Component,
    DriverDefinition,
    DriverElement,
    Inductor,
    ProjectDriver,
    Resistor,
    ValueAdjustmentMode,
)


def test_nominal_values_and_optional_series_resistances() -> None:
    resistor = Resistor(reference="R1", resistance_ohm=4.7)
    coil = Inductor(reference="L1", inductance_h=0.0015)
    capacitor = Capacitor(reference="C1", capacitance_f=6.8e-6)
    assert resistor.resistance_ohm == 4.7
    assert coil.inductance_h == 0.0015
    assert capacitor.capacitance_f == 6.8e-6
    assert coil.dcr_ohm is None and capacitor.esr_ohm is None
    assert replace(coil, dcr_ohm=0).dcr_ohm == 0
    assert replace(capacitor, esr_ohm=0).esr_ohm == 0
    assert replace(coil, dcr_ohm=0.12, tolerance_percent=5).dcr_ohm == 0.12
    assert replace(capacitor, esr_ohm=0.04, tolerance_percent=10).esr_ohm == 0.04


@pytest.mark.parametrize(
    "mode",
    [
        ValueAdjustmentMode.FREE,
        ValueAdjustmentMode.E6,
        ValueAdjustmentMode.E12,
        ValueAdjustmentMode.E24,
    ],
)
def test_mode_and_tolerance_never_change_nominals(mode: ValueAdjustmentMode) -> None:
    resistor = Resistor(reference="R1", resistance_ohm=3.141)
    coil = Inductor(reference="L1", inductance_h=0.001234)
    capacitor = Capacitor(reference="C1", capacitance_f=2.345e-6)
    for part in (resistor, coil, capacitor):
        assert part.adjustment_mode is ValueAdjustmentMode.FREE
        assert part.tolerance_percent is None
        selected = replace(part, adjustment_mode=mode)
        assert selected.tolerance_percent is None
        explicit = replace(selected, tolerance_percent=0)
        assert explicit.tolerance_percent == 0
        assert explicit.adjustment_mode is mode
        assert replace(explicit, tolerance_percent=None) == selected
    assert (
        replace(resistor, adjustment_mode=mode, tolerance_percent=5).resistance_ohm
        == 3.141
    )
    assert (
        replace(coil, adjustment_mode=mode, tolerance_percent=5).inductance_h
        == 0.001234
    )
    assert (
        replace(capacitor, adjustment_mode=mode, tolerance_percent=5).capacitance_f
        == 2.345e-6
    )


@pytest.mark.parametrize("bad", [0.0, -0.5, np.inf, -np.inf, np.nan, True, 2**53 + 1])
def test_invalid_nominal_values(bad: float) -> None:
    with pytest.raises(ValueError, match="resistance_ohm"):
        Resistor(reference="R1", resistance_ohm=bad)
    with pytest.raises(ValueError, match="inductance_h"):
        Inductor(reference="L1", inductance_h=bad)
    with pytest.raises(ValueError, match="capacitance_f"):
        Capacitor(reference="C1", capacitance_f=bad)


@pytest.mark.parametrize("bad", [-0.01, np.inf, -np.inf, np.nan, True, 2**53 + 1])
def test_invalid_nonnegative_values(bad: float) -> None:
    with pytest.raises(ValueError, match="dcr_ohm"):
        Inductor(reference="L1", inductance_h=1e-3, dcr_ohm=bad)
    with pytest.raises(ValueError, match="esr_ohm"):
        Capacitor(reference="C1", capacitance_f=1e-6, esr_ohm=bad)
    with pytest.raises(ValueError, match="voltage_rms_v"):
        ACVoltageSource(reference="V1", voltage_rms_v=bad)


@pytest.mark.parametrize("bad", [-0.01, 100, 101, np.inf, -np.inf, np.nan, True])
def test_invalid_tolerance_on_all_passives(bad: float) -> None:
    with pytest.raises(ValueError, match="tolerance_percent"):
        Resistor(reference="R1", resistance_ohm=10, tolerance_percent=bad)
    with pytest.raises(ValueError, match="tolerance_percent"):
        Inductor(reference="L1", inductance_h=0.001, tolerance_percent=bad)
    with pytest.raises(ValueError, match="tolerance_percent"):
        Capacitor(reference="C1", capacitance_f=1e-6, tolerance_percent=bad)


def test_tolerance_limits_at_float64_boundaries() -> None:
    # Half of the smallest subnormal rounds to zero. Just above half survives.
    smallest = np.finfo(np.float64).smallest_subnormal
    coil = Inductor(reference="L1", inductance_h=smallest, tolerance_percent=49)
    assert coil.inductance_h == smallest
    with pytest.raises(ValueError, match="minimum"):
        replace(coil, tolerance_percent=50)

    largest = sys.float_info.max
    part = Resistor(reference="R1", resistance_ohm=largest, tolerance_percent=0)
    assert part.resistance_ohm == largest
    # Even though 1 + 1e-16 rounds to 1, the exact upper endpoint overflows.
    for percent in (1e-14, 5.0):
        with pytest.raises(ValueError, match="maximum"):
            replace(part, tolerance_percent=percent)
    valid = replace(part, resistance_ohm=largest / 2, tolerance_percent=99.99)
    assert valid.tolerance_percent == 99.99


def test_values_use_shared_float64_conversion() -> None:
    coil = Inductor(
        reference="L1",
        inductance_h=np.longdouble("0.0011"),
        dcr_ohm=np.float32(0.13),
        tolerance_percent=np.float64(2.5),
    )
    assert coil.inductance_h == 0.0011
    assert coil.dcr_ohm == float(np.float32(0.13))
    assert coil.tolerance_percent == 2.5
    assert (
        Resistor(reference="R1", resistance_ohm=2**53 + 2).resistance_ohm == 2**53 + 2
    )
    with pytest.raises(ValueError, match="resistance_ohm"):
        Resistor(reference="R1", resistance_ohm="8")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="capacitance_f"):
        Capacitor(reference="C1", capacitance_f=1j)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="tolerance_percent"):
        replace(coil, tolerance_percent=[1])  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="adjustment_mode"):
        replace(coil, adjustment_mode="E6")  # type: ignore[arg-type]


def test_extended_precision_cannot_hide_underflow() -> None:
    tiny = np.finfo(np.longdouble).smallest_subnormal
    if float(tiny) != 0:
        pytest.skip("longdouble cannot represent a positive value rounding to zero")
    for value in (tiny, -tiny):
        with pytest.raises(ValueError, match="resistance_ohm"):
            Resistor(reference="R1", resistance_ohm=value)
        with pytest.raises(ValueError, match="dcr_ohm"):
            Inductor(reference="L1", inductance_h=0.002, dcr_ohm=value)
        with pytest.raises(ValueError, match="esr_ohm"):
            Capacitor(reference="C1", capacitance_f=1e-6, esr_ohm=value)
        with pytest.raises(ValueError, match="voltage_rms_v"):
            ACVoltageSource(reference="V1", voltage_rms_v=value)
        with pytest.raises(ValueError, match="tolerance_percent"):
            Resistor(reference="R1", resistance_ohm=8, tolerance_percent=value)


@pytest.mark.skipif(
    np.finfo(np.longdouble).maxexp <= np.finfo(np.float64).maxexp,
    reason="longdouble has no larger exponent range",
)
def test_conversion_overflow_is_rejected() -> None:
    with pytest.raises(ValueError, match="voltage_rms_v.*float64"):
        ACVoltageSource(reference="V1", voltage_rms_v=np.finfo(np.longdouble).max)


def test_source_has_oriented_terminals_and_explicit_rms_voltage() -> None:
    high, low = CircuitNode(), CircuitNode()
    source = ACVoltageSource(
        reference="V1",
        positive_node_id=high.node_id,
        negative_node_id=low.node_id,
        voltage_rms_v=2.83,
    )
    assert source.voltage_rms_v == 2.83
    assert source.phase_deg == 0
    assert source.positive_node_id == high.node_id
    assert source.negative_node_id == low.node_id
    assert replace(source, voltage_rms_v=0).voltage_rms_v == 0
    assert replace(source, phase_deg=-450.5).phase_deg == -450.5
    for bad in (np.nan, np.inf, -np.inf):
        with pytest.raises(ValueError, match="phase_deg"):
            replace(source, phase_deg=bad)


def test_driver_assignment_uses_project_instance_identity() -> None:
    definition = DriverDefinition()
    left = ProjectDriver(name="Foo", definition=definition)
    right = ProjectDriver(name="Foo", definition=definition)
    pending = DriverElement(reference="D1")
    first = replace(pending, driver_id=left.driver_id)
    second = DriverElement(reference="D2", driver_id=right.driver_id)
    circuit = Circuit(components=[first, second])
    assert pending.driver_id is None
    assert first.component_id == pending.component_id
    assert first.driver_id == left.driver_id
    assert second.driver_id == right.driver_id
    assert first.driver_id != second.driver_id
    assert tuple(circuit.components) == (first, second)
    assert DriverElement(reference="D3", driver_id=UUID(int=123)).driver_id == UUID(
        int=123
    )


def test_empty_and_partially_connected_circuits() -> None:
    empty = Circuit()
    assert not empty.nodes and not empty.components
    assert empty.ground_node_id is None
    node = CircuitNode()
    resistor = Resistor(reference="R1", resistance_ohm=2, positive_node_id=node.node_id)
    speaker = DriverElement(reference="D1")
    partial = Circuit(nodes=[node], components=[resistor, speaker])
    assert partial.ground_node_id is None
    assert partial.components[0].negative_node_id is None
    assert speaker.positive_node_id is None and speaker.negative_node_id is None
    assert replace(partial, ground_node_id=node.node_id).ground_node_id == node.node_id
    # A shorted part can be drawn even though a future rule checker may flag it.
    shorted = replace(resistor, negative_node_id=node.node_id)
    assert Circuit(nodes=[node], components=[shorted]).components[0] == shorted


def test_identity_and_immutable_circuit_edits() -> None:
    node = CircuitNode(node_id=UUID(int=1))
    resistor = Resistor(reference="R1", resistance_ohm=5, negative_node_id=node.node_id)
    nodes = [node]
    parts = [resistor]
    original = Circuit(nodes=nodes, components=parts, ground_node_id=node.node_id)
    nodes.clear()
    parts.clear()
    changed = replace(resistor, reference="R7", resistance_ohm=6)
    edited = replace(original, components=[changed])
    assert original.nodes[0].node_id == edited.nodes[0].node_id == UUID(int=1)
    assert original.components[0] is resistor
    assert edited.components[0].component_id == resistor.component_id
    assert changed.negative_node_id == original.ground_node_id
    assert resistor.reference == "R1" and resistor.resistance_ohm == 5
    assert changed.reference == "R7" and changed.resistance_ohm == 6
    with pytest.raises(FrozenInstanceError):
        setattr(resistor, "reference", "R2")
    with pytest.raises(FrozenInstanceError):
        setattr(node, "node_id", uuid4())
    with pytest.raises(FrozenInstanceError):
        setattr(original, "ground_node_id", None)
    with pytest.raises(TypeError):
        original.nodes[0] = CircuitNode()  # type: ignore[index]
    with pytest.raises(TypeError):
        original.components[0] = changed  # type: ignore[index]


def test_rewiring_revalidates_references_and_preserves_old_topology() -> None:
    old, new, ground = CircuitNode(), CircuitNode(), CircuitNode()
    part = Resistor(
        reference="R1",
        resistance_ohm=8,
        positive_node_id=old.node_id,
        negative_node_id=ground.node_id,
    )
    circuit = Circuit(
        nodes=[old, ground], components=[part], ground_node_id=ground.node_id
    )
    with pytest.raises(ValueError, match="R1 positive.*unknown node"):
        replace(circuit, nodes=[new, ground])
    with pytest.raises(ValueError, match="ground_node_id"):
        replace(circuit, nodes=[old], components=[])

    moved = replace(part, positive_node_id=new.node_id)
    edited = replace(circuit, nodes=[new, ground], components=[moved])
    assert circuit.components[0].positive_node_id == old.node_id
    assert edited.components[0].positive_node_id == new.node_id
    assert edited.components[0].component_id == circuit.components[0].component_id
    assert edited.components[0].negative_node_id == circuit.ground_node_id


def test_duplicate_ids_across_circuit_are_rejected() -> None:
    node = CircuitNode()
    with pytest.raises(ValueError, match="Duplicate node_id"):
        Circuit(nodes=[node, CircuitNode(node_id=node.node_id)])
    first = Resistor(reference="R1", resistance_ohm=5)
    second = Capacitor(
        reference="C1", capacitance_f=1e-6, component_id=first.component_id
    )
    with pytest.raises(ValueError, match="Duplicate component_id"):
        Circuit(components=[first, second])
    with pytest.raises(ValueError, match="Duplicate component_id"):
        Circuit(nodes=[node], components=[replace(first, component_id=node.node_id)])


def test_references_are_nonblank_and_unique_independent_of_case_and_padding() -> None:
    first = Resistor(reference="R1", resistance_ohm=5)
    other = Resistor(reference=" r1 ", resistance_ohm=5)
    assert first.component_id != other.component_id
    with pytest.raises(ValueError, match="Duplicate reference"):
        Circuit(components=[first, other])
    with pytest.raises(ValueError, match="reference"):
        replace(first, reference="   ")
    with pytest.raises(TypeError, match="reference"):
        replace(first, reference=42)  # type: ignore[arg-type]


def test_ids_and_terminals_require_non_nil_uuids() -> None:
    nil = UUID(int=0)
    with pytest.raises(ValueError, match="node_id"):
        CircuitNode(node_id=nil)
    with pytest.raises(ValueError, match="component_id"):
        DriverElement(reference="D1", component_id=nil)
    with pytest.raises(ValueError, match="driver_id"):
        DriverElement(reference="D1", driver_id=nil)
    with pytest.raises(ValueError, match="negative_node_id"):
        DriverElement(reference="D1", negative_node_id=nil)
    with pytest.raises(TypeError, match="positive_node_id"):
        DriverElement(reference="D1", positive_node_id="input")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="driver_id"):
        DriverElement(reference="D1", driver_id="woofer")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="ground_node_id"):
        Circuit(ground_node_id="GND")  # type: ignore[arg-type]


def test_only_declared_nodes_can_be_referenced() -> None:
    node = CircuitNode()
    missing = uuid4()
    with pytest.raises(ValueError, match="ground_node_id"):
        Circuit(nodes=[node], ground_node_id=missing)
    for part, role in (
        (DriverElement(reference="D1", positive_node_id=missing), "positive"),
        (DriverElement(reference="D1", negative_node_id=missing), "negative"),
    ):
        with pytest.raises(ValueError, match=f"D1 {role}.*unknown node"):
            Circuit(nodes=[node], components=[part])


def test_invalid_circuit_collections_and_entries() -> None:
    with pytest.raises(TypeError, match="nodes"):
        Circuit(nodes="")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="components"):
        Circuit(components={})  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="nodes"):
        Circuit(nodes=[uuid4()])  # type: ignore[list-item]
    with pytest.raises(TypeError, match="components"):
        Circuit(components=[CircuitNode()])  # type: ignore[list-item]


def test_circuit_construction_is_independent() -> None:
    program = """
import sys
from loudspeakerstudio.models import Circuit, CircuitNode, Resistor
node = CircuitNode()
part = Resistor(reference="R1", resistance_ohm=8, tolerance_percent=5,
                positive_node_id=node.node_id)
Circuit(nodes=[node], components=[part], ground_node_id=node.node_id)
print(*sys.modules, sep="\\n")
"""
    result = subprocess.run(
        [sys.executable, "-I", "-c", program],
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    forbidden = {
        "PySide6",
        "pyqtgraph",
        "sqlite3",
        "loudspeakerstudio.application",
        "loudspeakerstudio.io",
        "loudspeakerstudio.persistence",
        "loudspeakerstudio.simulation",
        "loudspeakerstudio.ui",
    }
    assert not forbidden.intersection(result.stdout.splitlines())


# Fixed node IDs make the examples independent of component order and labels.
FEED = UUID(int=1)
RETURN = UUID(int=2)
OUT = UUID(int=3)
MID = UUID(int=4)
AUX = UUID(int=5)


def _network(nodes: tuple[UUID, ...], *parts: Component) -> Circuit:
    """Supply the same oriented excitation and reference for each example."""
    source = ACVoltageSource(
        reference="V1",
        voltage_rms_v=2.83,
        positive_node_id=FEED,
        negative_node_id=RETURN,
    )
    return Circuit(
        nodes=[CircuitNode(node_id=key) for key in nodes],
        components=(source, *parts),
        ground_node_id=RETURN,
    )


def _assert_junctions(circuit: Circuit, expected: dict[UUID, set[str]]) -> None:
    """Compare every terminal to an independently specified list per junction."""
    assert circuit.ground_node_id == RETURN
    actual: dict[UUID, set[str]] = {node.node_id: set() for node in circuit.nodes}
    for part in circuit.components:
        assert part.positive_node_id is not None
        assert part.negative_node_id is not None
        actual[part.positive_node_id].add(part.reference + "+")
        actual[part.negative_node_id].add(part.reference + "-")
    assert actual == expected


def test_series_resistors() -> None:
    first = Resistor(
        reference="R1", resistance_ohm=4, positive_node_id=FEED, negative_node_id=MID
    )
    second = Resistor(
        reference="R2", resistance_ohm=8, positive_node_id=MID, negative_node_id=RETURN
    )
    circuit = _network((FEED, MID, RETURN), first, second)
    _assert_junctions(
        circuit, {FEED: {"V1+", "R1+"}, MID: {"R1-", "R2+"}, RETURN: {"R2-", "V1-"}}
    )


def test_parallel_resistors() -> None:
    first = Resistor(
        reference="R1", resistance_ohm=4, positive_node_id=FEED, negative_node_id=RETURN
    )
    second = Resistor(
        reference="R2", resistance_ohm=8, positive_node_id=FEED, negative_node_id=RETURN
    )
    circuit = _network((FEED, RETURN), first, second)
    _assert_junctions(
        circuit, {FEED: {"V1+", "R1+", "R2+"}, RETURN: {"V1-", "R1-", "R2-"}}
    )


def test_first_order_low_pass() -> None:
    coil = Inductor(
        reference="L1", inductance_h=0.001, positive_node_id=FEED, negative_node_id=OUT
    )
    woofer = DriverElement(
        reference="D1", positive_node_id=OUT, negative_node_id=RETURN
    )
    circuit = _network((FEED, OUT, RETURN), coil, woofer)
    _assert_junctions(
        circuit, {FEED: {"V1+", "L1+"}, OUT: {"L1-", "D1+"}, RETURN: {"V1-", "D1-"}}
    )


def test_first_order_high_pass() -> None:
    cap = Capacitor(
        reference="C1",
        capacitance_f=6.8e-6,
        positive_node_id=FEED,
        negative_node_id=OUT,
    )
    tweeter = DriverElement(
        reference="D1", positive_node_id=OUT, negative_node_id=RETURN
    )
    circuit = _network((FEED, OUT, RETURN), cap, tweeter)
    _assert_junctions(
        circuit, {FEED: {"V1+", "C1+"}, OUT: {"C1-", "D1+"}, RETURN: {"V1-", "D1-"}}
    )


def test_second_order_low_pass() -> None:
    coil = Inductor(
        reference="L1", inductance_h=0.001, positive_node_id=FEED, negative_node_id=OUT
    )
    cap = Capacitor(
        reference="C1",
        capacitance_f=10e-6,
        positive_node_id=OUT,
        negative_node_id=RETURN,
    )
    woofer = DriverElement(
        reference="D1", positive_node_id=OUT, negative_node_id=RETURN
    )
    circuit = _network((FEED, OUT, RETURN), coil, cap, woofer)
    _assert_junctions(
        circuit,
        {
            FEED: {"V1+", "L1+"},
            OUT: {"L1-", "C1+", "D1+"},
            RETURN: {"V1-", "C1-", "D1-"},
        },
    )


def test_l_pad() -> None:
    series = Resistor(
        reference="R1", resistance_ohm=2, positive_node_id=FEED, negative_node_id=OUT
    )
    shunt = Resistor(
        reference="R2", resistance_ohm=12, positive_node_id=OUT, negative_node_id=RETURN
    )
    driver = DriverElement(
        reference="D1", positive_node_id=OUT, negative_node_id=RETURN
    )
    circuit = _network((FEED, OUT, RETURN), series, shunt, driver)
    _assert_junctions(
        circuit,
        {
            FEED: {"V1+", "R1+"},
            OUT: {"R1-", "R2+", "D1+"},
            RETURN: {"V1-", "R2-", "D1-"},
        },
    )


def test_series_rlc_correction_branch_across_driver() -> None:
    resistor = Resistor(
        reference="R1", resistance_ohm=6, positive_node_id=FEED, negative_node_id=MID
    )
    coil = Inductor(
        reference="L1", inductance_h=0.002, positive_node_id=MID, negative_node_id=AUX
    )
    cap = Capacitor(
        reference="C1",
        capacitance_f=12e-6,
        positive_node_id=AUX,
        negative_node_id=RETURN,
    )
    driver = DriverElement(
        reference="D1", positive_node_id=FEED, negative_node_id=RETURN
    )
    circuit = _network((FEED, MID, AUX, RETURN), resistor, coil, cap, driver)
    _assert_junctions(
        circuit,
        {
            FEED: {"V1+", "R1+", "D1+"},
            MID: {"R1-", "L1+"},
            AUX: {"L1-", "C1+"},
            RETURN: {"V1-", "C1-", "D1-"},
        },
    )


def test_two_way_crossover_with_shared_source_and_return() -> None:
    bass = ProjectDriver(name="Bass", definition=DriverDefinition())
    treble = ProjectDriver(name="Treble", definition=DriverDefinition())
    coil = Inductor(
        reference="L1", inductance_h=0.001, positive_node_id=FEED, negative_node_id=OUT
    )
    cap = Capacitor(
        reference="C1",
        capacitance_f=6.8e-6,
        positive_node_id=FEED,
        negative_node_id=AUX,
    )
    woofer = DriverElement(
        reference="D1",
        driver_id=bass.driver_id,
        positive_node_id=OUT,
        negative_node_id=RETURN,
    )
    tweeter = DriverElement(
        reference="D2",
        driver_id=treble.driver_id,
        positive_node_id=AUX,
        negative_node_id=RETURN,
    )
    circuit = _network((FEED, OUT, AUX, RETURN), coil, cap, woofer, tweeter)
    _assert_junctions(
        circuit,
        {
            FEED: {"V1+", "L1+", "C1+"},
            OUT: {"L1-", "D1+"},
            AUX: {"C1-", "D2+"},
            RETURN: {"V1-", "D1-", "D2-"},
        },
    )
    assert {
        part.reference: part.driver_id
        for part in circuit.components
        if isinstance(part, DriverElement)
    } == {"D1": bass.driver_id, "D2": treble.driver_id}
