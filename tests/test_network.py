"""Analytical and conservation checks independent of the MNA implementation."""

import math
from dataclasses import replace
from fractions import Fraction
from itertools import permutations
from uuid import UUID, uuid4

import numpy as np
import pytest
from numpy.testing import assert_allclose, assert_array_equal
from numpy.typing import NDArray

from loudspeakerstudio.models import (
    ACVoltageSource,
    Capacitor,
    Circuit,
    CircuitNode,
    Component,
    DriverElement,
    ImpedanceMeasurement,
    Inductor,
    Resistor,
)
from loudspeakerstudio.simulation import (
    NetworkError,
    NetworkResult,
    ResolvedImpedance,
    _mna,
    frequency_grid,
    interpolate_impedance,
    solve_network,
)

G, A, B, C, D = [UUID(int=i) for i in (99, 21, 5, 16, 30)]
F = np.array([20.0, 100.0, 1100.0, 20000.0])
W = 2 * math.pi * F
RTOL = 2e-12
ATOL = 2e-14


def circuit(*parts: Component) -> Circuit:
    return Circuit(
        nodes=[CircuitNode(node_id=i) for i in (G, A, B, C, D)],
        components=parts,
        ground_node_id=G,
    )


def source(
    v: float = 12, p: UUID = A, n: UUID = G, angle: float = 0, label: str = "V"
) -> ACVoltageSource:
    return ACVoltageSource(
        reference=label,
        positive_node_id=p,
        negative_node_id=n,
        voltage_rms_v=v,
        phase_deg=angle,
    )


def r(name: str, value: float, p: UUID = A, n: UUID = G) -> Resistor:
    return Resistor(
        reference=name, resistance_ohm=value, positive_node_id=p, negative_node_id=n
    )


def coil(p: UUID, n: UUID) -> Inductor:
    return Inductor(
        reference="L", inductance_h=0.001, positive_node_id=p, negative_node_id=n
    )


def cap(p: UUID, n: UUID) -> Capacitor:
    return Capacitor(
        reference="C", capacitance_f=10e-6, positive_node_id=p, negative_node_id=n
    )


def driver(p: UUID = B, n: UUID = G, name: str = "D") -> DriverElement:
    return DriverElement(
        reference=name, driver_id=uuid4(), positive_node_id=p, negative_node_id=n
    )


def check_laws(net: Circuit, result: NetworkResult) -> None:
    volts = result.node_voltages_v
    currents = result.branch_currents_a
    assert_array_equal(volts[G], np.zeros(len(result.frequency_hz)))
    for node in volts:
        incoming = np.zeros(len(result.frequency_hz), dtype=complex)
        for part in net.components:
            p, n = part.positive_node_id, part.negative_node_id
            assert p is not None and n is not None
            if node == p:
                incoming -= currents[part.component_id]
            if node == n:
                incoming += currents[part.component_id]
            drop = result.branch_voltages_v[part.component_id]
            assert_array_equal(drop, volts[p] - volts[n])
            if isinstance(part, Resistor):
                assert_allclose(
                    drop,
                    currents[part.component_id] * part.resistance_ohm,
                    rtol=RTOL,
                    atol=ATOL,
                )
        assert_allclose(incoming, 0, rtol=0, atol=ATOL)


def test_resistor_and_reversed_current() -> None:
    s = source(angle=450)
    load = r("R", 6, G, A)
    net = circuit(s, load)
    result = solve_network(net, F)
    assert set(result.node_voltages_v) == {A, G}
    assert_array_equal(result.node_voltages_v[A], 12j)
    assert_array_equal(result.branch_voltages_v[load.component_id], -12j)
    assert_array_equal(result.branch_currents_a[load.component_id], -2j)
    assert_array_equal(result.source_currents_a[s.component_id], -2j)
    check_laws(net, result)


def test_parallel_series_and_equivalent_divider() -> None:
    s = source()
    pair = (r("R2", 6, B), r("R3", 3, B))
    for parts in (pair, (r("R", 2, B),)):
        net = circuit(r("R1", 4, A, B), s, *parts)
        result = solve_network(net, F)
        assert_allclose(result.node_voltages_v[B], 4, rtol=RTOL, atol=0)
        assert_allclose(result.source_currents_a[s.component_id], -2, rtol=RTOL, atol=0)
        check_laws(net, result)


@pytest.mark.parametrize("reactive", ["L", "C"])
@pytest.mark.parametrize("shunt", [False, True])
def test_first_order_network(reactive: str, shunt: bool) -> None:
    p, n = (B, G) if shunt else (A, B)
    element = coil(p, n) if reactive == "L" else cap(p, n)
    resistor = r("R", 8, A, B) if shunt else r("R", 8, B)
    net = circuit(source(1), element, resistor)
    result = solve_network(net, F)
    # First-order solutions in normalized frequency.
    u = W * 0.001 / 8 if reactive == "L" else W * 8 * 10e-6
    high_pass = (reactive == "L") == shunt
    expected = (1j * u if high_pass else 1) / (1 + 1j * u)
    assert_allclose(result.node_voltages_v[B], expected, rtol=RTOL, atol=ATOL)
    assert len(result.diagnostics) == 1
    assert result.diagnostics[0].component_id == element.component_id
    check_laws(net, result)


def test_series_rlc_losses_and_resonance() -> None:
    s = source(2)
    net = circuit(
        s,
        replace(coil(A, B), dcr_ohm=0.25),
        replace(cap(B, C), esr_ohm=0.75),
        r("R", 7, C),
    )
    result = solve_network(net, F)
    expected = 2 / (8 + 1j * (W * 0.001 - 1 / (W * 10e-6)))
    assert not result.diagnostics
    assert_allclose(
        result.source_currents_a[s.component_id], -expected, rtol=RTOL, atol=ATOL
    )
    check_laws(net, result)


def test_two_way_lc_multiple_drivers() -> None:
    woofer = driver()
    tweeter = driver(C, G, "T")
    s = source(1)
    net = circuit(
        tweeter, cap(B, G), s, woofer, coil(A, B), replace(cap(A, C), reference="Ct")
    )
    loads = {
        woofer.component_id: ResolvedImpedance(F, [8] * 4),
        tweeter.component_id: ResolvedImpedance(F, [4] * 4),
    }
    result = solve_network(net, F, loads)
    low = 1 / (1 - W**2 * 0.001 * 10e-6 + 1j * W * 0.001 / 8)
    high = 1j * W * 4 * 10e-6 / (1 + 1j * W * 4 * 10e-6)
    assert_allclose(
        result.branch_voltages_v[woofer.component_id], low, rtol=RTOL, atol=ATOL
    )
    assert_allclose(
        result.branch_currents_a[tweeter.component_id], high / 4, rtol=RTOL, atol=ATOL
    )
    assert len(result.diagnostics) == 3
    check_laws(net, result)


@pytest.mark.parametrize("balanced", [True, False])
def test_bridge_with_floating_driver_and_permutations(balanced: bool) -> None:
    d = driver(B, C)
    s = source(13)
    net = circuit(
        r("1", 2, A, B),
        r("2", 2, B),
        d,
        r("3", 2, A, C),
        r("4", 2 if balanced else 4, C),
        s,
    )
    # Open-circuit midpoints 6.5 and 26/3 V, Thevenin arms 1 and 4/3 ohm.
    for model in (
        net,
        replace(
            net,
            nodes=tuple(reversed(net.nodes)),
            components=tuple(reversed(net.components)),
        ),
    ):
        result = solve_network(
            model, F, {d.component_id: ResolvedImpedance(F, [2] * 4)}
        )
        assert_allclose(
            result.node_voltages_v[B], 6.5 if balanced else 7, rtol=RTOL, atol=0
        )
        assert_allclose(
            result.node_voltages_v[C], 6.5 if balanced else 8, rtol=RTOL, atol=0
        )
        assert_allclose(
            result.branch_currents_a[d.component_id],
            0 if balanced else -0.5,
            rtol=RTOL,
            atol=ATOL,
        )
        check_laws(model, result)


def test_floating_source_and_reference_ground() -> None:
    s = source(9, A, B, -90)
    net = circuit(s, r("1", 2, A), r("2", 1, B))
    result = solve_network(net, F)
    assert_allclose(result.node_voltages_v[A], -6j, rtol=RTOL, atol=0)
    assert_allclose(result.node_voltages_v[B], 3j, rtol=RTOL, atol=0)
    assert_allclose(result.source_currents_a[s.component_id], 3j, rtol=RTOL, atol=0)
    check_laws(net, result)


def test_multiple_sources_and_zero_volt_constraint() -> None:
    first = source(3)
    second = source(4, B, A, 90, "V2")
    sensor = source(0, C, B, label="V3")
    net = circuit(first, second, sensor, r("R", 2, C))
    result = solve_network(net, F)
    for s in (first, second, sensor):
        assert_allclose(
            result.source_currents_a[s.component_id], -1.5 - 2j, rtol=RTOL, atol=0
        )
    check_laws(net, result)


def test_result_and_input_integrity() -> None:
    d = driver(A)
    net = circuit(source(1), d)
    prior = repr(net)
    m = ImpedanceMeasurement([20, 20000], [4, 4], [180, 180])
    grid = frequency_grid()
    z = interpolate_impedance(m, grid)
    resolved = ResolvedImpedance(grid, z)
    z[:] = 0
    result = solve_network(net, grid, {d.component_id: resolved})
    grid[:] = 0
    assert_array_equal(result.frequency_hz, frequency_grid())
    assert_array_equal(result.branch_currents_a[d.component_id], -0.25)
    assert result.branch_currents_a[d.component_id].dtype == np.complex128
    assert repr(net) == prior
    assert_array_equal(m.phase_deg, [180, 180])
    with pytest.raises(TypeError):
        result.node_voltages_v[A] = z  # type: ignore[index]
    for values in (
        result.frequency_hz,
        result.node_voltages_v[A],
        resolved.impedance_ohm,
        result.branch_currents_a[d.component_id],
        result.branch_voltages_v[d.component_id],
    ):
        with pytest.raises(ValueError):
            values.setflags(write=True)
        assert not values.flags.writeable
    assert result.frequency_hz.ndim == 1
    assert result.node_voltages_v[A].ndim == 1


@pytest.mark.parametrize(
    "net,code",
    [
        (replace(circuit(source()), ground_node_id=None), "missing_ground"),
        (circuit(), "empty_network"),
        (circuit(source(), replace(r("R", 2), positive_node_id=None)), "open_terminal"),
        (circuit(source(), replace(driver(A), driver_id=None)), "unassigned_driver"),
        (circuit(source(), driver(A)), "missing_impedance"),
        (circuit(source(1, A, A)), "shorted_source"),
        (circuit(source(0, A, A)), "shorted_source"),
        (circuit(source(1, A, B), r("R", 5, A, B)), "floating_network"),
        (circuit(source(), r("R", 3, B, C)), "floating_network"),
        (circuit(source(), source(12, label="V2")), "source_loop"),
        (circuit(source(), source(5, label="V2")), "source_loop"),
        (
            circuit(source(), source(1, B, A, label="V2"), source(9, B, G, label="V3")),
            "source_loop",
        ),
    ],
)
def test_invalid_topology(net: Circuit, code: str) -> None:
    with pytest.raises(NetworkError) as caught:
        solve_network(net, F)
    assert caught.value.code == code
    if code not in {"missing_ground", "empty_network"}:
        assert caught.value.component_ids
    if code == "floating_network":
        assert set(caught.value.node_ids) == {B, C} or set(caught.value.node_ids) == {
            A,
            B,
        }


def test_unknown_reference_rejected_by_model() -> None:
    with pytest.raises(ValueError, match="unknown node"):
        circuit(source(), r("R", 1, uuid4()))


@pytest.mark.parametrize("grid", [[0], [math.inf], [math.nan], [], [2, 1], [1, 1]])
def test_bad_grid(grid: list[float]) -> None:
    with pytest.raises(ValueError):
        solve_network(circuit(source()), grid)


def test_exact_grid_and_identity_required() -> None:
    d = driver(A)
    load = ResolvedImpedance([math.nextafter(20, 0), 100, 1100, 20000], [8] * 4)
    for key, code in [
        (d.driver_id, "unexpected_impedance"),
        (d.component_id, "incompatible_grid"),
    ]:
        assert key is not None
        with pytest.raises(NetworkError) as caught:
            solve_network(circuit(source(), d), F, {key: load})
        assert caught.value.code == code


def test_interpolated_zero_rejected_without_shorting() -> None:
    m = ImpedanceMeasurement([100, 400], [8, 8], [0, 180])
    grid = np.array([100, 200, 400])
    d = driver(A)
    load = ResolvedImpedance(grid, interpolate_impedance(m, grid))
    with pytest.raises(NetworkError) as caught:
        solve_network(circuit(source(), d), grid, {d.component_id: load})
    assert caught.value.code == "zero_driver_impedance"
    assert caught.value.frequency_hz == 200
    assert caught.value.component_ids == (d.component_id,)


@pytest.mark.parametrize("bad", [0.0, 1e-12])
def test_frequency_specific_singular_or_unreliable(bad: float) -> None:
    # Cancellation of the two incident conductances invalidates the divider.
    d = driver()
    net = circuit(source(1), r("R", 1, A, B), d)
    z = ResolvedImpedance(F, [2, 3, -1 + bad, 4])
    with pytest.raises(NetworkError) as caught:
        solve_network(net, F, {d.component_id: z})
    assert caught.value.code in {"singular", "ill_conditioned"}
    assert caught.value.frequency_hz == 1100


@pytest.mark.parametrize("value", [1e-250, 1e250])
def test_equilibration_extreme_resistances(value: float) -> None:
    s = source(1)
    result = solve_network(circuit(s, r("R", value)), F)
    assert_allclose(
        result.source_currents_a[s.component_id], -1 / value, rtol=1e-14, atol=0
    )


@pytest.mark.parametrize(
    "part,code",
    [
        (r("R", math.ulp(0.0)), "admittance_range"),
        (replace(coil(A, G), inductance_h=1e305), "reactance_range"),
    ],
)
def test_out_of_range(part: Component, code: str) -> None:
    with pytest.raises(NetworkError) as caught:
        solve_network(circuit(source(), part), F)
    assert caught.value.code == code and caught.value.frequency_hz in F


def test_boundary_between_batches() -> None:
    d = driver()
    grid = np.arange(1.0, 1200.0)
    z = np.full_like(grid, 8.0)
    z[1030] = -1
    with pytest.raises(NetworkError) as caught:
        solve_network(
            circuit(source(), r("R", 1, A, B), d),
            grid,
            {d.component_id: ResolvedImpedance(grid, z)},
        )
    assert caught.value.frequency_hz == 1031


def test_unloaded_branch_and_same_node_passive() -> None:
    net = circuit(source(), r("a", 8, A, B), r("b", 7, B, C), r("c", 2, A, A))
    result = solve_network(net, F)
    check_laws(net, result)
    for flow in result.branch_currents_a.values():
        assert_allclose(flow, 0, rtol=0, atol=ATOL)
    bypass = r("D", 2, G, G)
    assert_array_equal(
        solve_network(circuit(bypass), F).branch_currents_a[bypass.component_id], 0
    )


def test_lost_voltage_drop_is_not_accepted_as_zero_current() -> None:
    net = circuit(source(1), r("a", 1e-20, A, B), r("b", 1, B))
    with pytest.raises(NetworkError, match="current_balance"):
        solve_network(net, F)


def test_passive_without_excitation_and_ideal_source_alone() -> None:
    assert_array_equal(solve_network(circuit(r("R", 3)), F).node_voltages_v[A], 0)
    s = source()
    assert_array_equal(
        solve_network(circuit(s), F).source_currents_a[s.component_id], 0
    )


def test_missing_or_nonfinite_samples() -> None:
    for values in (
        [1, 2],
        np.ma.array([1, 2, 3, 4], mask=[False, False, True, False]),
        ["8"] * 4,
        [True, 1j, 1, 1],
        [2**53 + 1, 1j, 1, 1],
    ):
        with pytest.raises(ValueError):
            ResolvedImpedance(F, values)
    d = driver(A)
    for value in (np.nan, np.inf):
        with pytest.raises(NetworkError, match="invalid_impedance") as failure:
            solve_network(
                circuit(source(), d),
                F,
                {d.component_id: ResolvedImpedance(F, [8, value, 8, 8])},
            )
        assert failure.value.frequency_hz == 100


def test_resource_limits() -> None:
    with pytest.raises(NetworkError, match="branch_limit"):
        solve_network(circuit(*(r(str(i), 1) for i in range(513))), F)
    with pytest.raises(NetworkError, match="network_limit"):
        solve_network(circuit(source(), r("R", 2)), np.arange(1.0, 700001.0))
    nodes = [CircuitNode() for _ in range(130)]
    net = Circuit(
        nodes=nodes,
        ground_node_id=nodes[0].node_id,
        components=[
            r(str(i), 1, node.node_id, nodes[0].node_id)
            for i, node in enumerate(nodes[1:])
        ],
    )
    with pytest.raises(NetworkError, match="network_limit"):
        solve_network(net, F)


def test_current_underflow_is_reported() -> None:
    with pytest.raises(NetworkError, match="current_underflow"):
        solve_network(circuit(source(1e-250), r("R", 1e250)), F)


def test_complex_bridge_against_independent_mesh_currents() -> None:
    # Loop basis: source-left, source-right and B-C-ground-B.
    s = source(5, angle=30)
    d = driver(B, C)
    parts: list[Component] = [
        coil(A, B),
        r("Rb", 7, B),
        cap(A, C),
        r("Rc", 11, C),
        d,
        s,
    ]
    z = np.array([4 - 2j, 6 + 3j, 8 - 0.5j, 12 + 12j])
    result = solve_network(
        circuit(*parts), F, {d.component_id: ResolvedImpedance(F, z)}
    )
    for k, w in enumerate(W):
        mesh = np.array(
            [
                [7 + 1j * w * 0.001, 0, -7],
                [0, 11 - 1j / (w * 1e-5), 11],
                [-7, 11, 18 + z[k]],
            ]
        )
        # Both outer loops traverse the source from negative to positive.
        voltage = 2.5 * (math.sqrt(3) + 1j)
        u, v, t = np.linalg.solve(mesh, [voltage, voltage, 0])
        actual = [result.branch_currents_a[p.component_id][k] for p in parts]
        assert_allclose(actual, [u, u - t, v, v + t, t, -u - v], rtol=RTOL, atol=ATOL)
    check_laws(circuit(*parts), result)


def test_reference_connection_with_no_return_current() -> None:
    s = source(2, A, B, 36)
    net = circuit(s, r("R1", 11, A, B), r("R2", 7, B), r("R3", 17, B, C), r("R4", 3, C))
    result = solve_network(net, F)
    check_laws(net, result)
    for node in (B, C):
        assert_allclose(result.node_voltages_v[node], 0, rtol=0, atol=ATOL)
    assert_allclose(
        result.branch_voltages_v[s.component_id],
        2 * complex(math.cos(math.pi / 5), math.sin(math.pi / 5)),
        rtol=RTOL,
        atol=ATOL,
    )


def test_lossless_series_resonance_has_no_finite_forced_solution() -> None:
    f0 = 1 / (2 * math.pi * math.sqrt(0.001 * 1e-5))
    with pytest.raises(NetworkError) as failure:
        solve_network(circuit(source(), coil(A, B), cap(B, G)), [100, f0, 20000])
    assert failure.value.frequency_hz == f0
    assert failure.value.code in {"singular", "ill_conditioned"}


def test_injected_inaccurate_solve_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    def wrong_solution(
        matrix: NDArray[np.complex128], rhs: NDArray[np.complex128]
    ) -> NDArray[np.complex128]:
        return np.zeros_like(rhs)

    monkeypatch.setattr(np.linalg, "solve", wrong_solution)
    with pytest.raises(NetworkError, match="residual"):
        solve_network(circuit(source(), r("R", 4)), F)


@pytest.mark.parametrize(
    "volts,ohms", [(1e15, None), (1e-15, None), (1, 1e-20), (1e15, 1e-5), (1e-6, 1e12)]
)
def test_ground_only_neighbor_cannot_mask_lost_drop(
    volts: float, ohms: float | None
) -> None:
    # I=1/(1+10^-20) rounds to 1 A. Both endpoints round to 1 V,
    # so the first reported branch would have zero voltage instead.
    remote = source(volts, C, G, label="V2")
    extra = [] if ohms is None else [r("remote", ohms, C)]
    net = circuit(remote, source(1), r("series", 1e-20, A, B), r("load", 1, B), *extra)
    with pytest.raises(NetworkError, match="current_balance") as failure:
        solve_network(net, [1000])
    assert failure.value.frequency_hz == 1000
    assert set(failure.value.node_ids) == {G, A, B}
    assert remote.component_id not in failure.value.component_ids


def test_independent_loaded_blocks_keep_identities_and_accuracy() -> None:
    small = source(2, A, G)
    large = source(1e15, C, G, label="V2")
    d = driver(B)
    other = driver(D, G, "T")
    loads = {
        d.component_id: ResolvedImpedance(F, [8] * 4),
        other.component_id: ResolvedImpedance(F, [1e-5] * 4),
    }
    left = r("L", 4, A, B)
    right = r("R", 1e-5, C, D)
    result = solve_network(circuit(other, left, large, d, right, small), F, loads)
    separate = solve_network(
        circuit(left, d, small), F, {d.component_id: loads[d.component_id]}
    )
    for part in (d, left, small):
        key = part.component_id
        assert_array_equal(
            result.branch_currents_a[key], separate.branch_currents_a[key]
        )
        assert_array_equal(
            result.branch_voltages_v[key], separate.branch_voltages_v[key]
        )
    assert_allclose(
        result.source_currents_a[large.component_id], -5e19, rtol=RTOL, atol=0
    )
    assert_allclose(
        result.source_currents_a[small.component_id], -1 / 6, rtol=RTOL, atol=0
    )


@pytest.mark.parametrize("order", list(permutations(range(4))))
def test_parallel_cancellation_permutations(order: tuple[int, ...]) -> None:
    s = source(1)
    d = driver(A)
    parts: tuple[Component, ...] = (s, r("large", 2.0**-60), r("unit", 1), d)
    net = circuit(*(parts[i] for i in order))
    result = solve_network(
        net, [1000], {d.component_id: ResolvedImpedance([1000], [-(2.0**-60)])}
    )
    # Exact parallel current in amperes: 2**60 + 1 - 2**60.
    assert result.source_currents_a[s.component_id][0] == -1
    assert (
        sum(Fraction(float(v[0].real)) for v in result.branch_currents_a.values()) == 0
    )


def test_complex_cancellation_and_small_remainders() -> None:
    s = source(1)
    drivers = [driver(A, G, name) for name in ("X", "Y", "Z")]
    # The first two impedances give exactly opposite, large complex currents.
    # The residual is the reciprocal of 2**50*(1+j).
    big = complex(1, 1) * 2.0**-61
    residual = complex(1, 1) * 2.0**50
    loads = {
        d.component_id: ResolvedImpedance(F, [z] * 4)
        for d, z in zip(drivers, [big, -big, residual], strict=True)
    }
    for order in permutations(drivers):
        result = solve_network(circuit(*order, s), F, loads)
        assert_allclose(
            result.source_currents_a[s.component_id],
            complex(-1, 1) * 2.0**-51,
            rtol=2e-15,
            atol=0,
        )
    del loads[drivers[-1].component_id]
    result = solve_network(circuit(s, *drivers[:2]), F, loads)
    assert_array_equal(result.source_currents_a[s.component_id], 0)


def test_lost_reciprocal_bits_require_a_diagnostic() -> None:
    a = 1.9 * 2.0**-60
    b = math.nextafter(a, math.inf)
    # These distinct magnitudes have the same float64 reciprocal.
    assert 1 / a == 1 / b
    expected = 1 / Fraction(b) - 1 / Fraction(a)
    assert -71 < expected < -70
    d = driver(A)
    parts: list[Component] = [source(1), r("a", a), d]
    for order in permutations(parts):
        with pytest.raises(NetworkError, match="ill_conditioned"):
            solve_network(
                circuit(*order),
                [1000],
                {d.component_id: ResolvedImpedance([1000], [-b])},
            )


def test_kcl_check_cannot_lose_residual_between_opposing_terms(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Inject a spurious zero source current after the matrix checks.
    # Naive left-to-right summation of the three load currents also gives zero.
    solve = _mna._linear_solve

    def corrupt(
        a: _mna.Complex, envelope: _mna.Real, b: _mna.Complex, branches: int
    ) -> _mna.Complex:
        result = solve(a, envelope, b, branches)
        result[:, -1] = 0
        return result

    monkeypatch.setattr(_mna, "_linear_solve", corrupt)
    d = driver(A)
    net = circuit(r("large", 2.0**-60), r("unit", 1), d, source(1))
    with pytest.raises(NetworkError, match="current_balance"):
        solve_network(
            net, [1000], {d.component_id: ResolvedImpedance([1000], [-(2.0**-60)])}
        )


def test_incorrect_admittance_fails_independent_ohms_law(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def corrupt(z: _mna.Complex) -> _mna.Complex:
        return np.full_like(z, 0.5)

    monkeypatch.setattr(_mna, "_admittance", corrupt)
    with pytest.raises(NetworkError, match="constitutive"):
        solve_network(circuit(source(1), r("R", 4)), F)


def test_nearly_singular_divider_still_resolved() -> None:
    d = driver()
    z = -1.00001
    expected = float(Fraction(z) / (1 + Fraction(z)))
    result = solve_network(
        circuit(source(1), r("R", 1, A, B), d),
        F,
        {d.component_id: ResolvedImpedance(F, [z] * 4)},
    )
    assert_allclose(result.node_voltages_v[B], expected, atol=0, rtol=1e-10)


def test_realistic_two_way_responses_on_default_grid() -> None:
    hz = frequency_grid()
    omega = 2 * math.pi * hz
    woofer = driver()
    tweeter = driver(C, G, "T")
    low = replace(coil(A, B), dcr_ohm=0.23)
    high = replace(cap(A, C), esr_ohm=0.04)
    # Synthetic frequency-dependent driver responses including a resonance.
    zw = 5.8 + 1j * omega * 0.00042 + 28 / (1 + 4j * (hz / 55 - 55 / hz))
    zt = 6.1 + 1j * omega * 0.00005 + 9 / (1 + 3j * (hz / 900 - 900 / hz))
    s = source(2.83)
    result = solve_network(
        circuit(low, high, woofer, tweeter, s),
        hz,
        {
            woofer.component_id: ResolvedImpedance(hz, zw),
            tweeter.component_id: ResolvedImpedance(hz, zt),
        },
    )
    iw = 2.83 / (zw + 0.23 + 1j * omega * 0.001)
    it = 2.83 / (zt + 0.04 - 1j / (omega * 1e-5))
    assert_allclose(
        result.branch_currents_a[woofer.component_id], iw, rtol=RTOL, atol=ATOL
    )
    assert_allclose(
        result.branch_currents_a[tweeter.component_id], it, rtol=RTOL, atol=ATOL
    )
    assert_allclose(
        result.source_currents_a[s.component_id], -iw - it, rtol=RTOL, atol=ATOL
    )


def test_nested_cancellation_keeps_unit_current() -> None:
    # Even the rounding remainders can lose a unit when accumulated.
    s = source(1)
    first, second = driver(A, G, "D1"), driver(A, G, "D2")
    x, y = 2.0**-112, 2.0**-56
    loads = {
        first.component_id: ResolvedImpedance([1000], [-x]),
        second.component_id: ResolvedImpedance([1000], [-y]),
    }
    branches: list[Component] = [r("rx", x), r("ry", y), r("unit", 1), first, second]
    for order in permutations(branches):
        result = solve_network(circuit(s, *order), [1000], loads)
        assert result.source_currents_a[s.component_id][0] == -1


def test_individual_source_constraint_after_solve(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    solve = _mna._linear_solve

    def corrupt(
        a: _mna.Complex, envelope: _mna.Real, b: _mna.Complex, branches: int
    ) -> _mna.Complex:
        result = solve(a, envelope, b, branches)
        if b[0, -1] == 1:
            result[:, 0] = 0
        return result

    monkeypatch.setattr(_mna, "_linear_solve", corrupt)
    with pytest.raises(NetworkError, match="source_constraint"):
        solve_network(circuit(source(1), source(1e15, C, G, label="V2")), F)


def test_parallel_cancellation_between_two_driven_nodes() -> None:
    # Each off-diagonal entry must preserve the unit conductance as well.
    first = source(2)
    second = source(1, B, label="V2")
    d = driver(A, B)
    net = circuit(first, second, r("a", 2.0**-60, A, B), r("b", 1, B, A), d)
    result = solve_network(
        net, F, {d.component_id: ResolvedImpedance(F, [-(2.0**-60)] * 4)}
    )
    assert_array_equal(result.source_currents_a[first.component_id], -1)
    assert_array_equal(result.source_currents_a[second.component_id], 1)


@pytest.mark.parametrize("return_node", [A, B])
def test_unloaded_source_in_same_block_cannot_mask_lost_drop(return_node: UUID) -> None:
    net = circuit(
        source(1),
        r("series", 1e-20, A, B),
        r("load", 1, B),
        source(1e15, C, return_node, label="V2"),
    )
    with pytest.raises(NetworkError, match="current_balance") as caught:
        solve_network(net, [1000])
    assert caught.value.frequency_hz == 1000


def test_three_way_with_complex_driver_samples_and_incomplete_midrange() -> None:
    # Synthetic polar samples on the supplied grid, without acoustic processing.
    hz = frequency_grid()
    w = 2 * math.pi * hz
    s = source(2.83)
    woofer, mid, tweeter = driver(B), driver(C, G, "M"), driver(D, G, "T")
    extra = CircuitNode()
    band_cap = replace(cap(A, extra.node_id), reference="Cm", capacitance_f=68e-6)
    parts: list[Component] = [
        s,
        coil(A, B),
        cap(B, G),
        woofer,
        band_cap,
        replace(coil(extra.node_id, C), reference="Lm", inductance_h=0.00033),
        mid,
        replace(cap(A, D), reference="Ct", capacitance_f=4.7e-6),
        replace(coil(D, G), reference="Lt", inductance_h=0.00022),
        tweeter,
    ]
    net = Circuit(nodes=[*circuit().nodes, extra], components=parts, ground_node_id=G)
    impedances = [
        re + 1j * w * le + 18 / (1 + 3j * (hz / fs - fs / hz))
        for re, le, fs in [(5.8, 0.00042, 55), (6.2, 0.00022, 130), (4.1, 0.00004, 850)]
    ]
    loads = {}
    for part, z in zip((woofer, mid, tweeter), impedances, strict=True):
        record = ImpedanceMeasurement(hz, abs(z), np.angle(z, deg=True))
        loads[part.component_id] = ResolvedImpedance(
            hz, interpolate_impedance(record, hz)
        )
    result = solve_network(net, hz, loads)
    # Reduce each path independently by series and parallel combinations.
    zw, zm, zt = impedances
    low = 1 / (1 / zw + 1j * w * 10e-6)
    high = 1 / (1 / zt + 1 / (1j * w * 0.00022))
    iw = 2.83 / (1j * w * 0.001 + low)
    im = 2.83 / (zm + 1j * w * 0.00033 + 1 / (1j * w * 68e-6))
    it = 2.83 / (1 / (1j * w * 4.7e-6) + high)
    for part, voltage in [(woofer, iw * low), (mid, im * zm), (tweeter, it * high)]:
        assert_allclose(
            result.branch_voltages_v[part.component_id], voltage, rtol=RTOL, atol=ATOL
        )
    assert_allclose(
        result.source_currents_a[s.component_id], -(iw + im + it), rtol=RTOL, atol=ATOL
    )
    unfinished = replace(
        net,
        components=[
            replace(p, negative_node_id=None) if p is band_cap else p for p in parts
        ],
    )
    with pytest.raises(NetworkError, match="open_terminal") as caught:
        solve_network(unfinished, hz, loads)
    assert caught.value.component_ids == (band_cap.component_id,)


@pytest.mark.parametrize("shunt", [True, False])
def test_notch_networks_at_and_around_resonance(shunt: bool) -> None:
    # L/C = 100 ohm². Series loss 0.1 ohm gives unloaded Q = 100.
    f0 = 1 / (2 * math.pi * math.sqrt(0.001 * 10e-6))
    hz = f0 * np.array([0.5, 0.99, 0.999, 1, 1.001, 1.01, 2])
    w = 2 * math.pi * hz
    d = driver()
    if shunt:
        net = circuit(
            source(1),
            r("feed", 3.3, A, B),
            d,
            replace(coil(B, C), dcr_ohm=0.1),
            cap(C, G),
        )
        trap = 0.1 + 1j * (w * 0.001 - 1 / (w * 10e-6))
        expected = 1 / (1 + 3.3 * (1 / 8 + 1 / trap))
    else:
        net = circuit(source(1), r("trap", 47, A, B), coil(A, B), cap(A, B), d)
        trap = 1 / (1 / 47 + 1j * (w * 10e-6 - 1 / (w * 0.001)))
        expected = 8 / (8 + trap)
    result = solve_network(
        net, hz, {d.component_id: ResolvedImpedance(hz, [8] * len(hz))}
    )
    response = result.branch_voltages_v[d.component_id]
    assert_allclose(response, expected, rtol=RTOL, atol=ATOL)
    assert np.argmin(abs(response)) == 3


def test_zobel_compensates_inductive_driver() -> None:
    # With C = L/R² the two parallel admittances sum to exactly 1/R.
    hz = frequency_grid()
    s = source(2.83)
    d = driver(A)
    net = circuit(
        s,
        d,
        r("Rz", 6, A, B),
        replace(cap(B, G), capacitance_f=0.00036 / 36, esr_ohm=0),
    )
    load = ResolvedImpedance(hz, 6 + 2j * math.pi * hz * 0.00036)
    result = solve_network(net, hz, {d.component_id: load})
    assert_allclose(
        result.source_currents_a[s.component_id], -2.83 / 6, rtol=RTOL, atol=ATOL
    )
