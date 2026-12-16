"""Independent electrical port and voltage-ratio references."""

import cmath
import math
import subprocess
import sys
from dataclasses import FrozenInstanceError, replace
from uuid import UUID, uuid4

import numpy as np
import pytest
from numpy.testing import assert_allclose, assert_array_equal

from loudspeakerstudio.models import (
    ACVoltageSource,
    Capacitor,
    Circuit,
    CircuitNode,
    Component,
    DriverElement,
    ImpedanceMeasurement,
    Inductor,
    MeasurementMetadata,
    MeasurementOrigin,
    Resistor,
)
from loudspeakerstudio.simulation import (
    NetworkError,
    NetworkResult,
    ResolvedImpedance,
    common_frequency_coverage,
    electrical_response,
    interpolate_impedance,
    solve_network,
)

G, A, B, C, D, E = [UUID(int=i) for i in (1, 9, 3, 7, 5, 11)]
F = np.array([20.0, 125.0, 1000.0, 5000.0, 20000.0])
W = 2 * math.pi * F
RTOL = 3e-12
ATOL = 2e-14


def net(*parts: Component) -> Circuit:
    return Circuit(
        nodes=[CircuitNode(node_id=node) for node in (E, B, G, A, D, C)],
        components=parts,
        ground_node_id=G,
    )


def source(v: float = 1, angle: float = 0) -> ACVoltageSource:
    return ACVoltageSource(
        reference="V",
        voltage_rms_v=v,
        phase_deg=angle,
        positive_node_id=A,
        negative_node_id=G,
    )


def driver(p: UUID = B, n: UUID = G, name: str = "D") -> DriverElement:
    return DriverElement(
        reference=name, driver_id=uuid4(), positive_node_id=p, negative_node_id=n
    )


def resistor(value: float, p: UUID = A, n: UUID = G, name: str = "R") -> Resistor:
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


def solve(d: DriverElement, *parts: Component, load: complex = 8) -> NetworkResult:
    return solve_network(
        net(d, *parts), F, {d.component_id: ResolvedImpedance(F, [load] * len(F))}
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_direct_driver_and_complex_impedance(reverse: bool) -> None:
    d = driver(G, A) if reverse else driver(A, G)
    z = 6 - 3j
    s = source(2, 90)
    result = electrical_response(solve(d, s, load=z))
    response = result.drivers[d.component_id]
    assert result.source_component_id == s.component_id
    assert response.component_id == d.component_id
    assert_array_equal(response.transfer, -1 if reverse else 1)
    assert_array_equal(response.terminal_voltage_v, -2j if reverse else 2j)
    assert_array_equal(response.magnitude_db, 0)
    assert_array_equal(response.phase_deg, 180 if reverse else 0)
    assert_allclose(result.input_current_a, 2j / z, rtol=RTOL, atol=0)
    assert_allclose(result.input_impedance_ohm, z, rtol=RTOL, atol=0)
    assert_allclose(result.impedance_magnitude_ohm, math.sqrt(45), rtol=RTOL, atol=0)
    assert_allclose(
        result.impedance_phase_deg, -math.degrees(math.atan(0.5)), rtol=RTOL, atol=0
    )


def test_differential_driver_and_floating_source() -> None:
    # Series path A -> B -> C -> ground -> D. Driver sees 4/10 of the input.
    d = driver(B, C)
    s = replace(source(5, -90), negative_node_id=D)
    solved = solve(
        d,
        s,
        resistor(2, A, B),
        resistor(3, C, G, "R2"),
        resistor(1, G, D, "R3"),
        load=4,
    )
    result = electrical_response(solved)
    response = result.drivers[d.component_id]
    assert_allclose(result.input_voltage_v, -5j, rtol=RTOL, atol=0)
    assert_allclose(response.terminal_voltage_v, -2j, rtol=RTOL, atol=0)
    assert_allclose(response.transfer, 0.4, rtol=RTOL, atol=0)
    assert_allclose(response.magnitude_db, 20 * math.log10(0.4), rtol=RTOL, atol=0)
    assert_allclose(result.input_impedance_ohm, 10, rtol=RTOL, atol=0)


def test_source_scaling_and_phase_invariance() -> None:
    d = driver()
    expected = 8 / (8 + 1j * W * 0.001)
    for volts, angle in [(0.01, -35), (1, 0), (2.83, 37), (50, 397)]:
        drive = cmath.rect(volts, math.radians(angle))
        result = electrical_response(solve(d, source(volts, angle), coil(A, B)))
        path = result.drivers[d.component_id]
        assert_allclose(path.transfer, expected, rtol=RTOL, atol=ATOL)
        assert_allclose(path.terminal_voltage_v, drive * expected, rtol=RTOL, atol=ATOL)
        assert_allclose(
            path.phase_deg, -np.degrees(np.arctan(W * 0.001 / 8)), rtol=RTOL, atol=ATOL
        )
        assert_allclose(
            result.input_impedance_ohm, 8 + 1j * W * 0.001, rtol=RTOL, atol=ATOL
        )


@pytest.mark.parametrize("kind", ["RC", "RL"])
@pytest.mark.parametrize("shunt", [False, True])
def test_loaded_first_order(kind: str, shunt: bool) -> None:
    d = driver()
    p, n = (B, G) if shunt else (A, B)
    reactive = cap(p, n) if kind == "RC" else coil(p, n)
    z = -1j / (W * 1e-5) if kind == "RC" else 1j * W * 0.001
    # In the shunt cases the finite driver impedance loads the reactive part.
    series = 4 if shunt else z
    out = 8 * z / (8 + z) if shunt else 8
    extra = [resistor(4, A, B)] if shunt else []
    result = electrical_response(solve(d, source(), reactive, *extra))
    h = out / (series + out)
    path = result.drivers[d.component_id]
    assert_allclose(path.transfer, h, rtol=RTOL, atol=ATOL)
    assert_allclose(path.magnitude, abs(h), rtol=RTOL, atol=ATOL)
    assert_allclose(path.magnitude_db, 20 * np.log10(abs(h)), rtol=RTOL, atol=ATOL)
    assert_allclose(result.input_impedance_ohm, series + out, rtol=RTOL, atol=ATOL)


def test_lc_gain_and_diagnostics() -> None:
    hz = [1 / (2 * math.pi * math.sqrt(0.001 * 1e-5))]
    d = driver()
    s = source(2)
    # At resonance X_L=10, X_C=-10. H=1/(1+j10*(1/Z+j/10))=Z/(j10).
    z = 16 + 3j
    raw = solve_network(
        net(s, d, coil(A, B), cap(B, G)),
        hz,
        {d.component_id: ResolvedImpedance(hz, [z])},
    )
    result = electrical_response(raw)
    path = result.drivers[d.component_id]
    assert_allclose(path.transfer, z / 10j, rtol=RTOL, atol=ATOL)
    assert_allclose(
        path.magnitude_db, 20 * math.log10(abs(z) / 10), rtol=RTOL, atol=ATOL
    )
    assert path.magnitude_db[0] > 0
    assert_allclose(
        result.input_impedance_ohm, 10j + 1 / (1 / z + 0.1j), rtol=RTOL, atol=ATOL
    )
    assert result.diagnostics == raw.diagnostics
    assert {diag.field for diag in result.diagnostics} == {"dcr_ohm", "esr_ohm"}


def test_shunt_notch_frequency_response() -> None:
    d = driver()
    solved = solve(
        d, source(), resistor(3, A, B), replace(coil(B, C), dcr_ohm=0.2), cap(C, G)
    )
    response = electrical_response(solved)
    trap = 0.2 + 1j * (W * 0.001 - 1 / (W * 1e-5))
    parallel = 8 * trap / (8 + trap)
    assert_allclose(response.input_impedance_ohm, 3 + parallel, rtol=RTOL, atol=ATOL)
    assert_allclose(
        response.drivers[d.component_id].transfer,
        parallel / (3 + parallel),
        rtol=RTOL,
        atol=ATOL,
    )


@pytest.mark.parametrize("ways", [2, 3])
def test_integrated_multibranch_measurements(ways: int) -> None:
    # Independent Cartesian reference knots. The middle sample of each
    # original grid falls at a different frequency.
    knots = [
        ([20.0, 80.0, 20000.0], [6 + 2j, 28 - 1j, 8 + 9j]),
        ([15.0, 925.0, 21000.0], [5 + 0j, 12 + 3j, 6 + 6j]),
        ([18.0, 270.0, 24000.0], [7 - 1j, 14 - 2j, 7 + 4j]),
    ][:ways]
    original = b"synthetic test source"
    meta = MeasurementMetadata(
        original_filename="test.zma", origin=MeasurementOrigin("test.zma", original)
    )
    records = [
        ImpedanceMeasurement(f, np.abs(z), np.angle(z, deg=True), metadata=meta)
        for f, z in knots
    ]
    samples = [
        (
            m.frequency_hz.tobytes(),
            m.magnitude_ohm.tobytes(),
            m.phase_deg.tobytes() if m.phase_deg is not None else None,
        )
        for m in records
    ]
    hz = common_frequency_coverage(records).grid()
    assert len(hz) == 958
    s = source(2.83, 90)
    drivers = [driver(B), driver(C, G, "T"), driver(D, G, "M")][:ways]
    parts: list[Component] = [s, coil(A, B), cap(A, C), *drivers]
    jw = 2j * math.pi * hz
    series = [jw * 0.001, 1 / (jw * 1e-5)]
    if ways == 3:
        parts.extend(
            [
                replace(cap(A, E), reference="Cm", capacitance_f=68e-6),
                replace(coil(E, D), reference="Lm", inductance_h=0.00033),
            ]
        )
        series.append(1 / (jw * 68e-6) + jw * 0.00033)
    loads = {
        d.component_id: ResolvedImpedance(hz, interpolate_impedance(m, hz))
        for d, m in zip(drivers, records, strict=True)
    }
    model = net(*reversed(parts))
    result = electrical_response(solve_network(model, hz, loads))
    assert list(result.drivers) == sorted(loads)
    admittance = np.zeros_like(jw)
    for d, (f, z), extra in zip(drivers, knots, series, strict=True):
        load = np.interp(np.log10(hz), np.log10(f), z)
        admittance += 1 / (extra + load)
        path = result.drivers[d.component_id]
        assert_allclose(path.transfer, load / (load + extra), rtol=RTOL, atol=ATOL)
        assert_allclose(
            path.terminal_voltage_v, 2.83j * load / (load + extra), rtol=RTOL, atol=ATOL
        )
    assert_allclose(result.input_impedance_ohm, 1 / admittance, rtol=RTOL, atol=ATOL)
    assert_allclose(result.input_current_a, 2.83j * admittance, rtol=RTOL, atol=ATOL)
    for m, snapshot in zip(records, samples, strict=True):
        assert m.phase_deg is not None
        assert (
            m.frequency_hz.tobytes(),
            m.magnitude_ohm.tobytes(),
            m.phase_deg.tobytes(),
        ) == snapshot
        assert m.metadata is meta and meta.origin and meta.origin.content is original


def test_zero_transfer_balanced_bridge() -> None:
    d = driver(B, C)
    raw = solve(
        d,
        source(),
        resistor(8, A, B, "1"),
        resistor(8, B, G, "2"),
        resistor(8, A, C, "3"),
        resistor(8, C, G, "4"),
    )
    response = electrical_response(raw)
    path = response.drivers[d.component_id]
    assert_array_equal(path.transfer, 0)
    assert_array_equal(path.magnitude, 0)
    assert np.isneginf(path.magnitude_db).all()
    assert np.isnan(path.phase_deg).all()
    assert not path.phase_valid.any()
    assert_allclose(response.input_impedance_ohm, 8, rtol=RTOL, atol=0)


def test_tiny_nonzero_voltage_has_finite_db() -> None:
    d = driver()
    result = electrical_response(solve(d, source(), resistor(1e200, A, B), load=1))
    path = result.drivers[d.component_id]
    assert_allclose(path.transfer, 1e-200, rtol=RTOL, atol=0)
    assert_allclose(path.magnitude_db, -4000, rtol=RTOL, atol=0)
    assert path.phase_valid.all()


def test_resistor_port_without_drivers() -> None:
    s = source(4)
    for parts, expected in [
        ([resistor(8)], 8),
        ([resistor(2, A, B), resistor(6, B, G, "2")], 8),
        ([resistor(12), resistor(6, A, G, "2")], 4),
    ]:
        result = electrical_response(solve_network(net(s, *parts), F))
        assert not result.drivers
        assert_allclose(result.input_current_a, 4 / expected, rtol=RTOL, atol=0)
        assert_allclose(result.input_impedance_ohm, expected, rtol=RTOL, atol=0)


def test_open_port_and_selective_current_cancellation() -> None:
    s = source()
    response = electrical_response(solve_network(net(s), F))
    assert not response.impedance_valid.any()
    assert np.isposinf(response.impedance_magnitude_ohm).all()
    assert np.isnan(response.impedance_phase_deg).all()
    assert np.isnan(response.input_impedance_ohm.real).all()
    assert np.isnan(response.input_impedance_ohm.imag).all()
    d = driver(A)
    solved = solve_network(
        net(s, resistor(8), d),
        F,
        {d.component_id: ResolvedImpedance(F, [8, -8, 8, 8, 8])},
    )
    response = electrical_response(solved)
    assert_array_equal(response.impedance_valid, [True, False, True, True, True])
    assert_array_equal(response.drivers[d.component_id].transfer, 1)
    assert_array_equal(response.input_impedance_ohm[response.impedance_valid], 4)
    assert response.input_current_a[1] == 0


def test_reject_undefined_normalization_and_non_single_sources() -> None:
    with pytest.raises(NetworkError, match="zero_input_voltage") as failure:
        electrical_response(solve_network(net(source(0), resistor(8)), F))
    assert failure.value.frequency_hz == 20
    first = source()
    second = replace(source(2), reference="V2", positive_node_id=B)
    raw = solve_network(net(first, second, resistor(8, A, B)), F)
    assert len(raw.source_currents_a) == 2
    for result in (raw, solve_network(net(resistor(4)), F)):
        with pytest.raises(NetworkError, match="single_source_required"):
            electrical_response(result)


@pytest.mark.parametrize("scale", [2.0**-800, 2.0**800])
def test_extreme_valid_complex_rms(scale: float) -> None:
    d = driver(A)
    with np.errstate(all="raise"):
        result = electrical_response(solve(d, source(scale, 45), load=4 + 4j))
    assert_array_equal(result.drivers[d.component_id].transfer, 1)
    assert_allclose(result.input_impedance_ohm, 4 + 4j, rtol=RTOL, atol=0)
    assert_allclose(result.impedance_phase_deg, 45, rtol=RTOL, atol=0)


@pytest.mark.parametrize(
    "volts,current,code",
    [
        (1e300, 1e-300, "electrical_range"),
        (1e-300, 1e300, "electrical_range"),
        (1, math.inf, "invalid_source_phasor"),
        (math.nan, 1, "invalid_source_phasor"),
    ],
)
def test_unrepresentable_port_is_not_an_open_circuit(
    volts: float, current: float, code: str
) -> None:
    # Fault injection at the post-processing boundary, not a physical solve.
    s = source()
    solved = solve_network(net(s), F)
    bad = replace(
        solved,
        _drops={s.component_id: np.full(F.shape, volts, dtype=complex).tobytes()},
        _sources={
            s.component_id: np.array([0, -current, 0, 0, 0], dtype=complex).tobytes()
        },
    )
    with pytest.raises(NetworkError, match=code) as failure:
        electrical_response(bad)
    assert failure.value.frequency_hz == (20 if not math.isfinite(volts) else 125)


def test_preserve_result_and_read_only_views() -> None:
    d = driver()
    solved = solve(d, source(), coil(A, B))
    snapshot = solved.branch_voltages_v[d.component_id].tobytes()
    response = electrical_response(solved)
    out = response.drivers[d.component_id]
    assert_array_equal(response.frequency_hz, F)
    assert out.transfer.dtype == np.complex128
    assert out.terminal_voltage_v.tobytes() == snapshot
    assert solved.branch_voltages_v[d.component_id].tobytes() == snapshot
    with pytest.raises(TypeError):
        response.drivers[d.component_id] = out  # type: ignore[index]
    with pytest.raises(FrozenInstanceError):
        setattr(out, "component_id", uuid4())
    for data in (
        response.frequency_hz,
        response.input_voltage_v,
        response.input_current_a,
        response.input_impedance_ohm,
        response.impedance_phase_deg,
        response.impedance_magnitude_ohm,
        response.impedance_valid,
        out.transfer,
        out.magnitude,
        out.terminal_voltage_v,
        out.magnitude_db,
        out.phase_deg,
        out.phase_valid,
    ):
        with pytest.raises(ValueError):
            data.setflags(write=True)


def test_isolated_post_processing() -> None:
    script = """
import sys
from loudspeakerstudio.models import CircuitNode, Circuit, ACVoltageSource, Resistor
from loudspeakerstudio.simulation import solve_network,electrical_response
g,a=CircuitNode(),CircuitNode()
ends=dict(positive_node_id=a.node_id,negative_node_id=g.node_id)
v=ACVoltageSource(reference='V',voltage_rms_v=1,**ends)
r=Resistor(reference='R',resistance_ohm=8,**ends)
net=Circuit(nodes=[g,a],components=[v,r],ground_node_id=g.node_id)
assert electrical_response(solve_network(net,[100])).input_impedance_ohm[0]==8
print(*sys.modules,sep='\\n')
"""
    modules = subprocess.check_output(
        [sys.executable, "-I", "-c", script], text=True
    ).splitlines()
    assert not set(modules).intersection(
        {
            "PySide6",
            "PyQt6",
            "pyqtgraph",
            "sqlite3",
            "loudspeakerstudio.application",
            "loudspeakerstudio.ui",
            "loudspeakerstudio.io",
            "loudspeakerstudio.persistence",
        }
    )


def test_unreliable_driver_ratio_is_not_silently_zero_or_finite() -> None:
    d = driver(A)
    s = source()
    raw = solve(d, s)
    for output, drive in [
        (complex(1e300, 1e-250), 1),
        (1e-300, 1e300),
        (1e300, 1e-300),
        (2 * math.ulp(0.0), 3),
        (complex(1, 1) * math.ulp(0.0), 1),
    ]:
        drops = dict(raw._drops)
        drops[d.component_id] = np.full(len(F), output, dtype=complex).tobytes()
        drops[s.component_id] = np.full(len(F), drive, dtype=complex).tobytes()
        with pytest.raises(NetworkError, match="electrical_range") as error:
            electrical_response(replace(raw, _drops=drops))
        assert error.value.component_ids == (d.component_id,)


def test_negative_real_input_impedance_is_preserved() -> None:
    d = driver(A)
    result = electrical_response(solve(d, source(), load=-8))
    assert_array_equal(result.input_impedance_ohm, -8)
    assert_array_equal(result.impedance_phase_deg, 180)
    assert_array_equal(result.input_current_a, -0.125)
