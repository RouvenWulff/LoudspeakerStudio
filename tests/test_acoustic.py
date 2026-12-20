"""Independent references for individual acoustic responses."""

from dataclasses import replace
from uuid import UUID, uuid4

import numpy as np
import pytest
from numpy.testing import assert_allclose, assert_array_equal

from loudspeakerstudio.models import (
    AcousticMeasurement,
    ACVoltageSource,
    Capacitor,
    Circuit,
    CircuitNode,
    Component,
    DriverDefinition,
    DriverElement,
    DriverSimulationSettings,
    ImpedanceMeasurement,
    Inductor,
    MeasurementMetadata,
    MeasurementOrigin,
    MeasurementPlane,
    Polarity,
    Project,
    ProjectDriver,
    Resistor,
)
from loudspeakerstudio.simulation import (
    AcousticReference,
    ElectricalResponse,
    ResolvedImpedance,
    acoustic_response,
    electrical_response,
    frequency_grid,
    interpolate_impedance,
    solve_network,
)

G, A, B, C, D, E = [uuid4() for _ in range(6)]
RTOL = 3e-12


def project_for(
    drivers: list[ProjectDriver],
    parts: list[Component],
    voltage: float = 2.83,
    phase: float = 0,
) -> Project:
    source = ACVoltageSource(
        reference="V",
        positive_node_id=A,
        negative_node_id=G,
        voltage_rms_v=voltage,
        phase_deg=phase,
    )
    circuit = Circuit(
        nodes=[CircuitNode(node_id=n) for n in (G, A, B, C, D, E)],
        components=[source, *reversed(parts)],
        ground_node_id=G,
    )
    project = Project(drivers=drivers)
    return project.set_circuit(project.active_version.version_id, circuit)


def element(driver: ProjectDriver, node: UUID, negative: UUID = G) -> DriverElement:
    return DriverElement(
        reference=driver.name,
        driver_id=driver.driver_id,
        positive_node_id=node,
        negative_node_id=negative,
    )


def direct(
    measurement: AcousticMeasurement,
    *,
    grid: list[float] | None = None,
    voltage: float = 2.83,
    phase: float = 0,
    settings: DriverSimulationSettings = DriverSimulationSettings(),
) -> tuple[Project, ElectricalResponse, UUID]:
    driver = ProjectDriver(
        name="D",
        definition=DriverDefinition(acoustic_measurements=[measurement]),
        settings=settings,
    )
    part = element(driver, A)
    project = project_for([driver], [part], voltage, phase)
    hz = measurement.frequency_hz if grid is None else np.array(grid)
    loads = {part.component_id: ResolvedImpedance(hz, np.full(hz.shape, 8.0))}
    raw = solve_network(project.active_version.circuit, hz, loads)
    return project, electrical_response(raw), part.component_id


def test_solved_assignment_survives_postprocessing() -> None:
    project, result, key = direct(AcousticMeasurement([100], [80]))
    assert result.circuit is project.active_version.circuit
    assert result.circuit is not None
    load = next(c for c in result.circuit.components if c.component_id == key)
    assert isinstance(load, DriverElement)
    assert load.driver_id == project.drivers[0].driver_id


def crossover(ways: int) -> tuple[Project, list[DriverElement]]:
    parts: list[Component] = [
        Inductor(
            reference="L", positive_node_id=A, negative_node_id=B, inductance_h=0.001
        ),
        Capacitor(
            reference="C", positive_node_id=A, negative_node_id=C, capacitance_f=10e-6
        ),
    ]
    if ways == 3:
        parts.extend(
            [
                Capacitor(
                    reference="Cm",
                    positive_node_id=A,
                    negative_node_id=E,
                    capacitance_f=68e-6,
                ),
                Inductor(
                    reference="Lm",
                    positive_node_id=E,
                    negative_node_id=D,
                    inductance_h=0.00033,
                ),
            ]
        )
    drivers = []
    elements = []
    for i, node in enumerate((B, C, D)[:ways]):
        f = np.geomspace(20, 20000, 241 + i * 19)
        z = 6 + i + 2j * np.pi * f * 0.0001 + 16 / (1 + 3j * (f / 90 - 90 / f))
        load = ImpedanceMeasurement(f, np.abs(z), np.angle(z, deg=True))
        records = [
            AcousticMeasurement(
                f,
                88 + i - angle / 30 + 2 * np.log2(f / 1000),
                -360 * f * 0.003 + i * 30,
                angle_deg=angle,
                plane=MeasurementPlane.HORIZONTAL,
            )
            for angle in (0, 15, 30)
        ]
        driver = ProjectDriver(
            name=f"D{i}",
            # Retain this fixture's original system-only symmetry contract.
            settings=DriverSimulationSettings(horizontal_symmetry=None),
            definition=DriverDefinition(
                acoustic_measurements=records, impedance_measurement=load
            ),
        )
        elements.append(element(driver, node))
        drivers.append(driver)
    return project_for(drivers, [*parts, *elements]), elements


def solve_crossover(
    project: Project, elements: list[DriverElement]
) -> ElectricalResponse:
    hz = frequency_grid()
    loads = {}
    for part in elements:
        assert part.driver_id
        measurement = project.get_driver(
            part.driver_id
        ).definition.impedance_measurement
        assert measurement
        loads[part.component_id] = ResolvedImpedance(
            hz, interpolate_impedance(measurement, hz)
        )
    return electrical_response(solve_network(project.active_version.circuit, hz, loads))


def test_reject_stale_assignments_and_unrelated_records() -> None:

    m = AcousticMeasurement([100], [80])
    p, e, k = direct(m)
    version = p.active_version
    other = ProjectDriver(name="other", definition=p.drivers[0].definition)
    parts = [
        replace(c, driver_id=other.driver_id) if isinstance(c, DriverElement) else c
        for c in version.circuit.components
    ]
    updated = p.add_driver(other).set_circuit(
        version.version_id, replace(version.circuit, components=parts)
    )
    with pytest.raises(ValueError, match="matching solved circuit"):
        acoustic_response(updated, version.version_id, e, k, m)
    with pytest.raises(ValueError, match="does not belong"):
        acoustic_response(p, version.version_id, e, k, AcousticMeasurement([100], [80]))
    with pytest.raises(ValueError, match="No electrical"):
        acoustic_response(p, version.version_id, e, uuid4(), m)
    unsupported = p.set_driver_settings(
        p.drivers[0].driver_id, DriverSimulationSettings(target_distance_m=2)
    )
    with pytest.raises(ValueError, match="Distance correction"):
        acoustic_response(unsupported, version.version_id, e, k, m)


def test_rms_pressure_and_missing_phase() -> None:
    from loudspeakerstudio.simulation.acoustic import _amplitude, _complex_response

    levels = np.array([0.0, 20.0, 40.0, 60.0, -np.inf, 80.0])
    magnitude = _amplitude(levels, 20e-6)
    assert_allclose(magnitude, [2e-5, 2e-4, 0.002, 0.02, 0, 0.2], rtol=RTOL, atol=0)
    phasors = _complex_response(
        magnitude, np.array([0.0, 90.0, -90.0, 540.0, np.nan, np.nan])
    )
    assert_allclose(phasors[:5], [2e-5, 2e-4j, -0.002j, -0.02, 0], rtol=RTOL, atol=0)
    assert np.isnan(phasors[-1])


@pytest.mark.parametrize("level", [7000.0, -7000.0])
def test_unrepresentable_level_is_not_silence(level: float) -> None:
    from loudspeakerstudio.simulation.acoustic import _amplitude

    with pytest.raises(ValueError, match="numerical range"):
        _amplitude(np.array([level]), 20e-6)


CAL = AcousticReference(
    calibration="absolute", voltage_rms_v=2.83, phase_mode="unwrapped"
)


@pytest.mark.parametrize("ways", [2, 3])
def test_multibranch_pressure(ways: int) -> None:
    p, parts = crossover(ways)
    e = solve_crossover(p, parts)
    hz = e.frequency_hz
    jw = 2j * np.pi * hz
    series = [jw * 0.001, 1 / (jw * 10e-6), jw * 0.00033 + 1 / (jw * 68e-6)]
    assert e.diagnostics
    for i, part in enumerate(parts):
        driver = p.drivers[i]
        m = driver.definition.impedance_measurement
        assert m and m.phase_deg is not None
        z = np.interp(
            np.log(hz),
            np.log(m.frequency_hz),
            m.magnitude_ohm * np.exp(1j * np.radians(m.phase_deg)),
        )
        ratio = z / (z + series[i])
        assert max(abs(ratio)) > 1 and min(abs(ratio)) < 0.5
        for record in driver.definition.acoustic_measurements:
            assert record.angle_deg is not None
            result = acoustic_response(
                p, p.active_version.version_id, e, part.component_id, record, CAL
            )
            level = 88 + i - record.angle_deg / 30 + 2 * np.log2(hz / 1000)
            pressure = (
                20e-6 * 10 ** (level / 20) * np.exp(-jw * 0.003 + 1j * i * np.pi / 6)
            )
            assert result.driver_id == driver.driver_id
            assert result.component_id == part.component_id
            assert result.diagnostics == e.diagnostics and not result.issues
            assert result.pressure_pa is not None
            assert_allclose(result.pressure_pa, pressure * ratio, rtol=RTOL, atol=0)


@pytest.mark.parametrize("v", [0.5, 2.83, 8.0])
def test_calibrated_and_relative_scaling(v: float) -> None:
    m = AcousticMeasurement(
        [100], [80], [90], metadata=MeasurementMetadata(reference="2.83 V")
    )
    p, e, k = direct(m, voltage=v, phase=77)
    args = (p, p.active_version.version_id, e, k, m)
    absolute = acoustic_response(*args, CAL)
    assert_allclose(absolute.values, [0.2j * v / 2.83], rtol=RTOL, atol=0)
    unknown = acoustic_response(*args)
    assert unknown.pressure_pa is None
    assert_array_equal(unknown.level_db, [80])
    assert_array_equal(unknown.values, [10000j])
    assert set(unknown.issues) == {
        "unknown_voltage",
        "relative_level",
        "unknown_calibration",
    }
    relative = acoustic_response(
        *args, AcousticReference(calibration="relative", voltage_rms_v=0.5)
    )
    assert relative.pressure_pa is None and relative.issues == ("relative_level",)
    assert_allclose(relative.values, [10000j * v / 0.5], rtol=RTOL, atol=0)
    unscaled = acoustic_response(*args, replace(CAL, voltage_rms_v=None))
    assert unscaled.pressure_pa is None and "unknown_voltage" in unscaled.issues
    assert_array_equal(unscaled.level_db, [80])


@pytest.mark.parametrize("v", [0.0, -1.0, np.inf, np.nan, True])
def test_invalid_excitation(v: float) -> None:
    with pytest.raises(ValueError):
        AcousticReference(voltage_rms_v=v)


@pytest.mark.parametrize("outside", [99.0, 401.0])
def test_no_extrapolation(outside: float) -> None:
    m = AcousticMeasurement([100, 400], [60, 80])
    p, e, k = direct(m, grid=[outside])
    with pytest.raises(ValueError, match="extrapolation"):
        acoustic_response(p, p.active_version.version_id, e, k, m)


def test_log_level_linear_phase_and_ambiguity() -> None:
    m = AcousticMeasurement([100, 400, 800], [60, 80, 74], [170, -170, 10])
    p, e, k = direct(m, grid=[100, 200, 400, 600, 800])
    args = (p, p.active_version.version_id, e, k, m)
    wrapped = acoustic_response(*args, replace(CAL, phase_mode="wrapped"))
    assert_allclose(
        wrapped.phase_deg, [170, 170 + 20 / 3, -170, np.nan, 10], rtol=RTOL, atol=0
    )
    assert_array_equal(wrapped.level_db[[0, 1, 2, 4]], [60, 70, 80, 74])
    assert wrapped.issues == ("shortest_arc_assumed", "ambiguous_half_turn")
    unwrapped = acoustic_response(*args, CAL)
    assert_allclose(
        unwrapped.phase_deg, [170, 170 - 340 / 3, -170, -80, 10], rtol=RTOL, atol=0
    )
    unknown = acoustic_response(*args)
    assert "unknown_phase_mode" in unknown.issues
    assert_allclose(
        unknown.phase_deg, [170, np.nan, -170, np.nan, 10], rtol=RTOL, atol=0
    )


def test_missing_phase_preserves_level() -> None:
    m = AcousticMeasurement([100, 400], [65, 75])
    p, e, k = direct(m, grid=[100, 200, 400])
    r = acoustic_response(p, p.active_version.version_id, e, k, m, CAL)
    assert_array_equal(r.level_db, [65, 70, 75])
    assert np.isnan(r.values).all() and np.isnan(r.phase_deg).all()
    assert_allclose(
        r.magnitude, 20e-6 * 10 ** (np.array([65, 70, 75]) / 20), rtol=RTOL, atol=0
    )
    assert r.issues == ("missing_phase",)


def test_silence_with_unknown_phase() -> None:
    m = AcousticMeasurement([100], [90])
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
    loads = {part.component_id: ResolvedImpedance([100], [8])}
    e = electrical_response(solve_network(p.active_version.circuit, [100], loads))
    r = acoustic_response(p, p.active_version.version_id, e, part.component_id, m, CAL)
    assert_array_equal(r.values, [0])
    assert np.isneginf(r.level_db).all() and np.isnan(r.phase_deg).all()


def test_shared_definition_independent_adjustments_and_versions() -> None:
    meta = MeasurementMetadata(
        origin=MeasurementOrigin("test.frd", b"original"), distance_m=1.0
    )
    records = [
        AcousticMeasurement(
            [250, 500], [80, 80], [0, 720], metadata=meta, angle_deg=0, plane=plane
        )
        for plane in (None, MeasurementPlane.VERTICAL, MeasurementPlane.HORIZONTAL)
    ]
    definition = DriverDefinition(acoustic_measurements=records)
    drivers = [
        ProjectDriver(
            name=f"D{i}",
            definition=definition,
            settings=DriverSimulationSettings(
                level_adjustment_db=g, time_offset_s=0.001
            ),
        )
        for i, g in enumerate([6, -6])
    ]
    parts = [element(d, A) for d in drivers]
    p = project_for(drivers, list(parts))
    v = p.active_version.version_id
    loads = {part.component_id: ResolvedImpedance([250, 500], [8, 8]) for part in parts}
    e = electrical_response(solve_network(p.active_version.circuit, [250, 500], loads))
    p = p.duplicate_version(v)
    other = p.active_version.version_id
    p = p.set_polarity(other, drivers[0].driver_id, Polarity.INVERTED)
    for m in records:
        for i, part in enumerate(parts):
            expected = np.array([-0.2j, -0.2]) * 10 ** ((6 if i == 0 else -6) / 20)
            for version in (v, other, v):
                r = acoustic_response(p, version, e, part.component_id, m, CAL)
                sign = -1 if version == other and i == 0 else 1
                assert_allclose(r.values, sign * expected, rtol=RTOL, atol=0)
                assert r.measurement is m and r.version_id == version
                for view in (
                    r.values,
                    r.level_db,
                    r.frequency_hz,
                    r.phase_deg,
                    r.magnitude,
                ):
                    with pytest.raises(ValueError):
                        view.setflags(write=True)
        assert_array_equal(m.frequency_hz, [250, 500])
        assert_array_equal(m.spl_db, [80, 80])
        assert_array_equal(m.phase_deg, [0, 720])
        assert m.metadata is meta and meta.origin and meta.origin.content == b"original"


def test_unknown_voltage_applies_only_relative_filter_gain() -> None:
    m = AcousticMeasurement([500], [90], [0])
    d = ProjectDriver(name="D", definition=DriverDefinition(acoustic_measurements=[m]))
    part = element(d, B)
    series = Resistor(
        reference="R", resistance_ohm=8, positive_node_id=A, negative_node_id=B
    )
    p = project_for([d], [series, part], 10)
    loads = {part.component_id: ResolvedImpedance([500], [8])}
    e = electrical_response(solve_network(p.active_version.circuit, [500], loads))
    r = acoustic_response(p, p.active_version.version_id, e, part.component_id, m)
    assert r.pressure_pa is None
    assert_allclose(r.level_db, [90 - 20 * np.log10(2)], rtol=RTOL, atol=0)
    assert_allclose(r.values, [10**4.5 / 2], rtol=RTOL, atol=0)
