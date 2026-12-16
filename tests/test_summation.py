"""Coherent pressure references independent of the summation algorithm."""

from dataclasses import replace

import numpy as np
import pytest
from numpy.testing import assert_allclose, assert_array_equal
from test_acoustic import (
    CAL,
    A,
    B,
    C,
    G,
    crossover,
    element,
    project_for,
    solve_crossover,
)

from loudspeakerstudio.models import (
    AcousticMeasurement,
    Component,
    DriverDefinition,
    DriverElement,
    DriverSimulationSettings,
    MeasurementPlane,
    Polarity,
    Project,
    ProjectDriver,
    Resistor,
)
from loudspeakerstudio.simulation import (
    AcousticReference,
    ElectricalResponse,
    NetworkError,
    ReferenceGroup,
    ResolvedImpedance,
    SummationDiagnostic,
    SummationReference,
    SummationResult,
    coherent_sum,
    common_frequency_coverage,
    electrical_response,
    solve_network,
)

H = MeasurementPlane.HORIZONTAL
V = MeasurementPlane.VERTICAL
F = np.array([250.0, 500.0, 1000.0])


def record(
    phase: float | None = 0,
    level: float = 80,
    plane: MeasurementPlane | None = H,
    angle: float | None = 0,
) -> AcousticMeasurement:
    return AcousticMeasurement(
        F,
        np.full(3, level),
        None if phase is None else np.full(3, phase),
        plane=plane,
        angle_deg=angle,
    )


def solve(p: Project) -> ElectricalResponse:
    circuit = p.active_version.circuit
    loads = {
        c.component_id: ResolvedImpedance(F, [8] * 3)
        for c in circuit.components
        if isinstance(c, DriverElement)
    }
    return electrical_response(solve_network(circuit, F, loads))


def setup_drivers(
    *groups: list[AcousticMeasurement],
) -> tuple[Project, ElectricalResponse]:
    drivers = [
        ProjectDriver(
            name=f"D{i}", definition=DriverDefinition(acoustic_measurements=group)
        )
        for i, group in enumerate(groups)
    ]
    p = project_for(drivers, [element(d, A) for d in drivers])
    return p, solve(p)


KNOWN = SummationReference(acoustic=CAL, timing=ReferenceGroup("fixture", "known"))


def calculate(
    p: Project,
    e: ElectricalResponse | NetworkError,
    plane: MeasurementPlane = H,
    angle: float = 0,
    ref: SummationReference = KNOWN,
) -> SummationResult:
    refs = {m: ref for d in p.drivers for m in d.definition.acoustic_measurements}
    return coherent_sum(p, p.active_version.version_id, e, plane, angle, refs)


def codes(r: SummationResult) -> set[str]:
    return {d.code for d in r.diagnostics}


@pytest.mark.parametrize(
    ("phase", "gain", "angle"),
    [(0, 6.020599913279624, 0), (90, 3.010299956639812, 45), (120, 0, 60)],
)
def test_interference(phase: float, gain: float, angle: float) -> None:
    p, e = setup_drivers([record()], [record(phase)])
    r = calculate(p, e)
    assert r.status == "complete" and r.total and r.total.absolute
    assert_allclose(r.total.level_db, 80 + gain, rtol=0, atol=2e-13)
    assert_allclose(r.total.phase_deg, angle, rtol=0, atol=2e-13)
    assert r.total.pressure_pa is not None
    assert len(r.individuals) == 2
    for view in (
        r.total.values,
        r.total.level_db,
        r.total.phase_deg,
        r.total.magnitude,
        r.total.frequency_hz,
    ):
        with pytest.raises(ValueError):
            view.setflags(write=True)


def test_polarity_cancellation_and_delay() -> None:
    m = record()
    p, e = setup_drivers([m], [m])
    v = p.active_version.version_id
    d = p.drivers[1].driver_id
    inverted = p.set_polarity(v, d, Polarity.INVERTED)
    for _ in range(2):
        r = calculate(inverted, e)
        assert r.total
        assert_array_equal(r.total.values, 0)
        assert_array_equal(r.total.magnitude, 0)
        assert np.isneginf(r.total.level_db).all()
        assert np.isnan(r.total.phase_deg).all()
    delayed = p.set_driver_settings(d, DriverSimulationSettings(time_offset_s=0.001))
    r = calculate(delayed, e)
    assert r.total
    assert_array_equal(r.total.values, [0.2 - 0.2j, 0, 0.4])
    assert_array_equal(m.phase_deg, 0)
    assert_array_equal(m.spl_db, 80)


def test_partial_cancellation_and_order() -> None:
    from itertools import permutations

    records = [record(), record(180), record(90, 20), record(-90, 19)]
    for order in permutations(records):
        p, e = setup_drivers(*([m] for m in order))
        r = calculate(p, e)
        assert r.total
        assert_allclose(
            r.total.values, 2e-4j * (1 - 10 ** (-1 / 20)), rtol=2e-13, atol=0
        )


def test_planes_and_partial_coverage() -> None:
    p, e = setup_drivers(
        [record(), record(90, plane=V), record(angle=30), record(angle=360)],
        [
            record(),
            record(90, plane=V),
            record(plane=None, angle=30),
            record(angle=-30),
        ],
    )
    for plane, expected in [(H, 0.4), (V, 0.4j)]:
        r = calculate(p, e, plane)
        assert r.total
        assert_array_equal(r.total.values, expected)
    for angle in (30, -30, 360):
        r = calculate(p, e, H, angle)
        assert r.status == "incomplete" and not r.total and len(r.individuals) == 1
        assert "missing_direction" in codes(r)
    assert calculate(p, e, V, 30).status == "unavailable"


@pytest.mark.parametrize("ways", [2, 3])
def test_analytical_filters(ways: int) -> None:
    p, parts = crossover(ways)
    e = solve_crossover(p, parts)
    f = e.frequency_hz
    s = 2j * np.pi * f
    series = [s * 0.001, 1 / (s * 10e-6), s * 0.00033 + 1 / (s * 68e-6)]
    for angle in (0, 15, 30):
        r = calculate(p, e, H, angle)
        assert r.total and len(r.individuals) == ways
        assert r.diagnostics == e.diagnostics
        expected = np.zeros_like(s)
        for i, part in enumerate(parts):
            knots = np.geomspace(20, 20000, 241 + i * 19)
            z = np.interp(
                np.log(f),
                np.log(knots),
                6
                + i
                + 2j * np.pi * knots * 0.0001
                + 16 / (1 + 3j * (knots / 90 - 90 / knots)),
            )
            gain = z / (z + series[i])
            level = 88 + i - angle / 30 + 2 * np.log2(f / 1000)
            pressure = (
                20e-6
                * 10 ** (level / 20)
                * np.exp(1j * i * np.pi / 6 - s * 0.003)
                * gain
            )
            expected += pressure
            assert_allclose(
                r.individuals[part.component_id].values, pressure, rtol=3e-12, atol=0
            )
        assert_allclose(r.total.values, expected, rtol=3e-12, atol=1e-13)
        assert calculate(p, e, V, angle).status == "unavailable"


def test_relative_requires_separate_confirmations() -> None:
    a, b = record(), record(90)
    p, e = setup_drivers([a], [b])
    v = p.active_version.version_id
    ref = SummationReference()
    r = calculate(p, e, ref=ref)
    assert r.status == "invalid" and r.total is None
    assert codes(r) == {"unknown_excitation", "unknown_amplitude", "unknown_timing"}
    ref = replace(
        ref,
        amplitude=ReferenceGroup("fixture", "assumed"),
        timing=ReferenceGroup("pulse", "assumed"),
    )
    assert codes(calculate(p, e, ref=ref)) == {
        "unknown_excitation",
        "assumed_amplitude",
        "assumed_timing",
    }
    ref = replace(ref, assume_compatible_excitation=True)
    refs = {a: ref, b: replace(ref, timing=ReferenceGroup("pulse", "known"))}
    r = coherent_sum(p, v, e, H, 0, refs)
    refs.clear()
    assert r.total and not r.total.absolute and r.total.pressure_pa is None
    assert codes(r) == {"assumed_amplitude", "assumed_excitation", "assumed_timing"}
    assert sum(note.code == "assumed_timing" for note in r.diagnostics) == 1
    assert len(r.references) == 2
    assert_array_equal(r.total.values, 10000 + 10000j)
    assert_allclose(r.total.level_db, 83.01029995664, rtol=0, atol=1e-12)


def test_reference_mismatches() -> None:
    a, b = record(), record()
    p, e = setup_drivers([a], [b])
    v = p.active_version.version_id
    other = ReferenceGroup("unrelated", "known")
    relative = replace(
        KNOWN,
        acoustic=replace(CAL, calibration="relative"),
        amplitude=ReferenceGroup("scale", "known"),
    )
    for left, right, code in [
        (KNOWN, relative, "mixed_scales"),
        (KNOWN, replace(KNOWN, timing=other), "incompatible_timing"),
        (relative, replace(relative, amplitude=other), "incompatible_amplitude"),
        (KNOWN, replace(KNOWN, timing=None), "unknown_timing"),
    ]:
        r = coherent_sum(p, v, e, H, 0, {a: left, b: right})
        assert r.status == "invalid" and code in codes(r) and not r.total
    r = calculate(p, e, ref=relative)
    assert r.total and not r.total.absolute
    assert_array_equal(r.total.values, 20000)
    r = coherent_sum(
        p,
        v,
        e,
        H,
        0,
        {a: KNOWN, b: replace(KNOWN, acoustic=replace(CAL, voltage_rms_v=5.66))},
    )
    assert r.total and r.total.absolute
    assert_allclose(r.total.values, 0.3, rtol=2e-14, atol=0)


def test_duplicate_project_driver_requires_confirmation() -> None:
    m = record()
    d = ProjectDriver(name="D", definition=DriverDefinition(acoustic_measurements=[m]))
    first = element(d, A)
    second = replace(element(d, A), reference="D2")
    p = project_for([d], [first, second])
    e = solve(p)
    r = calculate(p, e)
    assert not r.total and "unconfirmed_repeated_driver" in codes(r)
    r = coherent_sum(
        p,
        p.active_version.version_id,
        e,
        H,
        0,
        {m: KNOWN},
        distinct_radiators=frozenset({d.driver_id}),
    )
    assert r.total and "confirmed_distinct_radiators" in codes(r)
    assert set(r.individuals) == {first.component_id, second.component_id}
    assert_array_equal(r.total.values, 0.4)


def test_zero_bridge_vs_missing_phase_and_dangling_branch() -> None:
    m = record(None)
    d = ProjectDriver(name="D", definition=DriverDefinition(acoustic_measurements=[m]))
    part = element(d, B, C)
    parts: list[Component] = [part]
    for i, (pos, neg) in enumerate([(A, B), (B, G), (A, C), (C, G)]):
        parts.append(
            Resistor(
                reference=f"R{i}",
                resistance_ohm=8,
                positive_node_id=pos,
                negative_node_id=neg,
            )
        )
    p = project_for([d], parts, 1)
    r = calculate(p, solve(p), ref=replace(KNOWN, timing=None))
    assert r.total and np.isnan(r.total.phase_deg).all()
    assert_array_equal(r.total.values, 0)
    assert "missing_phase" in r.individuals[part.component_id].issues
    p = project_for([d], [element(d, A)])
    r = calculate(p, solve(p))
    assert r.status == "incomplete" and "missing_phase" in codes(r) and not r.total
    p = project_for(
        [d],
        [
            element(d, B),
            Resistor(
                reference="R", resistance_ohm=8, positive_node_id=A, negative_node_id=G
            ),
        ],
    )
    r = calculate(p, solve(p))
    assert (
        r.status == "incomplete" and codes(r) == {"disconnected_branch"} and not r.total
    )


@pytest.mark.parametrize(
    "reason", ["open_terminal", "unassigned_driver", "floating_network"]
)
def test_failed_solver(reason: str) -> None:
    p, e = setup_drivers([record()])
    part = element(p.drivers[0], B, C)
    if reason == "open_terminal":
        part = replace(part, positive_node_id=None)
    if reason == "unassigned_driver":
        part = replace(part, driver_id=None)
    p = project_for(list(p.drivers), [part])
    with pytest.raises(NetworkError) as error:
        solve(p)
    r = calculate(p, error.value)
    assert r.status == "incomplete" and not r.total
    assert codes(r) == {reason}
    note = r.diagnostics[0]
    assert (
        isinstance(note, SummationDiagnostic) and part.component_id in note.components
    )
    assert calculate(p, e).status == "invalid"


def test_frequency_coverage_and_unknown_intermediate_phase() -> None:
    m = AcousticMeasurement([250, 500], [80, 80], [0, 180], plane=H, angle_deg=0)
    p, e = setup_drivers([m], [record()])
    r = calculate(p, e)
    assert r.status == "incomplete" and not r.total
    assert codes(r) == {"insufficient_coverage"}
    coverage = common_frequency_coverage([m], 250, 1000)
    with pytest.raises(ValueError, match="allow_reduction"):
        coverage.grid()
    hz = coverage.grid(allow_reduction=True)
    loads = {k: ResolvedImpedance(hz, np.full(hz.shape, 8)) for k in e.drivers}
    e = electrical_response(solve_network(p.active_version.circuit, hz, loads))
    r = calculate(p, e)
    assert r.total
    assert_array_equal(r.total.frequency_hz, hz)
    for mode in ("unknown", "wrapped"):
        ref = replace(
            KNOWN,
            acoustic=AcousticReference(
                calibration="absolute", voltage_rms_v=2.83, phase_mode=mode
            ),
        )
        r = calculate(p, e, ref=ref)
        assert not r.total and "undefined_phase" in codes(r)


def test_missing_record_and_unsupported_distance() -> None:
    p, e = setup_drivers([record()], [])
    r = calculate(p, e)
    assert r.status == "incomplete" and codes(r) == {"missing_measurement"}
    p = p.set_driver_settings(
        p.drivers[0].driver_id, DriverSimulationSettings(target_distance_m=1)
    )
    r = calculate(p, e)
    assert r.status == "invalid" and "unsupported_distance" in codes(r)


def test_near_cancellation_is_finite_and_nonzero() -> None:
    p, e = setup_drivers([record()], [record(180, 79.999999)])
    r = calculate(p, e)
    assert r.total and np.isfinite(r.total.level_db).all()
    expected = -0.2 * np.expm1((79.999999 - 80) * np.log(10) / 20)
    # Binary64 summands have absolute errors of order epsilon times 0.2 Pa.
    assert_allclose(r.total.values, expected, rtol=0, atol=3e-16)


def test_absent_source_is_incomplete() -> None:
    p, _ = setup_drivers([record()])
    v = p.active_version
    drivers = [c for c in v.circuit.components if isinstance(c, DriverElement)]
    p = p.set_circuit(v.version_id, replace(v.circuit, components=drivers))
    with pytest.raises(NetworkError) as error:
        solve(p)
    r = calculate(p, error.value)
    assert r.status == "incomplete" and "single_source_required" in codes(r)


def test_dangling_loop_at_one_junction_is_not_a_silent_driver() -> None:
    d = ProjectDriver(
        name="D", definition=DriverDefinition(acoustic_measurements=[record()])
    )
    parts: list[Component] = [element(d, B, C)]
    for i, (pos, neg) in enumerate([(A, B), (A, C), (A, G)]):
        parts.append(
            Resistor(
                reference=f"R{i}",
                resistance_ohm=8,
                positive_node_id=pos,
                negative_node_id=neg,
            )
        )
    p = project_for([d], parts)
    r = calculate(p, solve(p))
    assert not r.total and "disconnected_branch" in codes(r)


def test_preserve_original_and_version_specific_results() -> None:
    from loudspeakerstudio.models import MeasurementMetadata, MeasurementOrigin

    meta = MeasurementMetadata(origin=MeasurementOrigin("sample.frd", b"original"))
    m = AcousticMeasurement(
        F, [80] * 3, [0, 360, 720], angle_deg=0, plane=H, metadata=meta
    )
    p, e = setup_drivers([m], [m])
    v = p.active_version.version_id
    p = p.duplicate_version(v)
    driver = p.drivers[0].driver_id
    p = p.set_driver_settings(driver, DriverSimulationSettings(level_adjustment_db=-3))
    p = p.set_polarity(p.active_version.version_id, driver, Polarity.INVERTED)
    for version_id, sign in [(v, 1), (p.active_version.version_id, -1), (v, 1)]:
        r = coherent_sum(p, version_id, e, H, 0, {m: KNOWN})
        assert r.total and r.project_id == p.project_id and r.version_id == version_id
        assert_allclose(
            r.total.values, 0.2 * (1 + sign * 10 ** (-3 / 20)), rtol=2e-14, atol=0
        )
        assert all(a.measurement is m for a in r.individuals.values())
    assert_array_equal(m.frequency_hz, F)
    assert_array_equal(m.phase_deg, [0, 360, 720])
    assert_array_equal(m.spl_db, 80)
    assert m.metadata is meta and meta.origin and meta.origin.content == b"original"
