"""Spatial requests on solved crossovers, including independent pressure references."""

from collections.abc import Sequence
from dataclasses import replace
from unittest.mock import patch

import numpy as np
import pytest
from numpy.testing import assert_allclose, assert_array_equal
from test_acoustic import A, B, C, D, E, G, element, project_for

from loudspeakerstudio.application import simulation as app
from loudspeakerstudio.application.spatial import SpatialSettings, SpatialSnapshot
from loudspeakerstudio.models import (
    AcousticMeasurement,
    Capacitor,
    Component,
    DriverDefinition,
    DriverElement,
    DriverSimulationSettings,
    ImpedanceMeasurement,
    Inductor,
    MeasurementMetadata,
    MeasurementPlane,
    Polarity,
    Project,
    ProjectDriver,
    Resistor,
)
from loudspeakerstudio.simulation import (
    AcousticReference,
    ReferenceGroup,
    directional,
    frequency_grid,
    solve_network,
)
from loudspeakerstudio.simulation.acoustic import prepare_recording
from loudspeakerstudio.simulation.angular import Observation, Symmetry, interpolate
from loudspeakerstudio.simulation.energy import RearEstimation, analyze_sweep
from loudspeakerstudio.simulation.partial import PARTIAL_NAMES, partial_metrics
from loudspeakerstudio.simulation.quality import BinState, Origin, Reason, assess
from loudspeakerstudio.simulation.spatial import Direction, DirectionalResponse
from loudspeakerstudio.simulation.spinorama import SOUND_POWER_WEIGHTS

H, V = MeasurementPlane.HORIZONTAL, MeasurementPlane.VERTICAL
AX = Direction(H, 0)
ALL = [d for d, _ in SOUND_POWER_WEIGHTS]
FRONT = [AX] + [Direction(p, a) for p in (H, V) for a in range(15, 91, 15)]
BOTH = SpatialSettings(horizontal=True, vertical=True, estimate_rear=True)
EST = "Estimated Sound Power"
AA = "Available-Angle Energy Average"
SP = "Sound Power"
LW = "Listening Window"
ON = "On Axis"


def sample(
    d: Direction,
    db: float = 0,
    phase: float | None = 0,
    limits: tuple[float, float] = (20, 20000),
    count: int = 4,
    distance: float | None = None,
) -> AcousticMeasurement:
    return AcousticMeasurement(
        np.geomspace(*limits, count),
        np.full(count, db),
        None if phase is None else np.full(count, phase),
        plane=d.plane,
        angle_deg=d.angle_deg,
        metadata=MeasurementMetadata(distance_m=distance),
    )


def system(*groups: Sequence[AcousticMeasurement], filtered: bool = False) -> Project:
    parts: list[Component] = []
    drivers = []
    for i, series in enumerate(groups):
        driver = ProjectDriver(
            name=f"D{i}",
            # Retain this fixture's original system-only symmetry contract.
            settings=DriverSimulationSettings(horizontal_symmetry=None),
            definition=DriverDefinition(
                acoustic_measurements=series,
                impedance_measurement=ImpedanceMeasurement([20, 20000], [8, 8], [0, 0]),
            ),
        )
        drivers.append(driver)
        node = (B, C, D, E)[i] if filtered else A
        parts.append(element(driver, node))
        if filtered:
            if i % 2 == 0:
                parts.append(
                    Inductor(
                        reference=f"L{i}",
                        positive_node_id=A,
                        negative_node_id=node,
                        inductance_h=0.001 / (i + 1),
                        dcr_ohm=0.5,
                    )
                )
            else:
                parts.append(
                    Capacitor(
                        reference=f"C{i}",
                        positive_node_id=A,
                        negative_node_id=node,
                        capacitance_f=10e-6 * (i + 1),
                        esr_ohm=0.2,
                    )
                )
    return project_for(drivers, parts)


def fixture(n: int, directions: Sequence[Direction] = ALL) -> Project:
    return system(
        *[
            [
                sample(
                    d,
                    -abs(d.angle_deg) / 30 + i + d.angle_deg / 360,
                    i * 15,
                    count=61 + i * 7,
                )
                for d in directions
            ]
            for i in range(n)
        ],
        filtered=True,
    )


def toleranced(n: int) -> Project:
    """Retain the spatial fixture's nominal response for the analysis registry."""
    project = fixture(n, FRONT)
    return edit(
        project,
        *(
            replace(c, tolerance_percent=3) if isinstance(c, Inductor) else c
            for c in project.active_version.circuit.components
        ),
    )


def edit(p: Project, *parts: Component) -> Project:
    v = p.active_version
    return p.set_circuit(v.version_id, replace(v.circuit, components=parts))


def changed(p: Project, value: float) -> Project:
    return edit(
        p,
        *(
            replace(c, inductance_h=value)
            if isinstance(c, Inductor) and c.reference == "L0"
            else c
            for c in p.active_version.circuit.components
        ),
    )


def values(
    r: SpatialSnapshot, d: Direction
) -> np.ndarray[tuple[int, ...], np.dtype[np.complex128]]:
    result = r.directions[d.key].values
    assert result is not None
    return result


def data(
    r: SpatialSnapshot, name: str
) -> np.ndarray[tuple[int, ...], np.dtype[np.float64]]:
    y = r.quality[name].curve.level_db
    assert y is not None
    return y


@pytest.mark.parametrize("ways", [2, 3, 4])
def test_passive_response_and_full_grid(ways: int) -> None:
    p = fixture(ways)
    sim = app.WorkspaceSimulation()
    with patch.object(app, "solve_network", wraps=solve_network) as solves:
        r = sim.spatial(p, BOTH)
        assert solves.call_count == 1
        assert sim.spatial(p, BOTH) is r
        assert solves.call_count == 1
    assert len(r.directions) == 142
    assert all(
        v.available
        for k, v in r.quality.items()
        if not k.startswith("Estimated") and k not in PARTIAL_NAMES
    )
    assert all(not r.quality[k].available for k in PARTIAL_NAMES)
    assert not r.quality[EST].available
    assert not r.quality[SP].estimated
    assert Origin.HORIZONTAL_SYMMETRY not in r.quality[SP].origins
    assert Origin.ANGULAR_INTERPOLATION not in r.quality[SP].origins
    coverage = r.quality[SP].coverage
    assert coverage and len(coverage.supported) == 70
    omega = 2j * np.pi * frequency_grid()
    pressure = np.zeros(omega.shape, dtype=complex)
    admittance = np.zeros_like(pressure)
    for i in range(ways):
        z = (
            0.5 + omega * 0.001 / (i + 1)
            if i % 2 == 0
            else 0.2 + 1 / (omega * 10e-6 * (i + 1))
        )
        pressure += 8 / (8 + z) * 10 ** (i / 20) * np.exp(1j * np.deg2rad(i * 15))
        admittance += 1 / (8 + z)
    assert_allclose(data(r, ON), 20 * np.log10(abs(pressure)), rtol=0, atol=2e-11)
    assert_allclose(
        r.electrical[(20, 20000)].input_impedance_ohm,
        1 / admittance,
        rtol=2e-12,
        atol=1e-12,
    )
    assert_allclose(values(r, AX), pressure, rtol=2e-12, atol=1e-13)
    # A common angular multiplier across drivers factors out of the sum.
    weighted = sum(
        w * 10 ** ((-abs(d.angle_deg) / 30 + d.angle_deg / 360) / 10)
        for d, w in SOUND_POWER_WEIGHTS
    )
    assert_allclose(
        data(r, SP) - data(r, ON),
        10 * np.log10(weighted / sum(w for _, w in SOUND_POWER_WEIGHTS)),
        atol=2e-11,
        rtol=0,
    )


@pytest.mark.parametrize(
    ("h", "v", "count"),
    [(False, False, 19), (True, False, 28), (False, True, 28), (True, True, 37)],
)
def test_front_sweeps_and_legacy_results(h: bool, v: bool, count: int) -> None:
    p = fixture(2, FRONT)
    sim = app.WorkspaceSimulation()
    originals = sim.angular_results(p)
    before = sim.current
    r = sim.spatial(p, SpatialSettings(horizontal=h, vertical=v, estimate_rear=True))
    assert sim.current is before
    for d, old in originals.items():
        assert sim.angular(p, d) is old
        assert old.acoustic and old.acoustic.total
        assert_array_equal(
            old.acoustic.total.values, r.directions[Direction(*d).key].values
        )
    observations = []
    for item in originals.values():
        assert item.acoustic
        observations.append(
            Observation(
                DirectionalResponse.from_sum(
                    item.acoustic, ReferenceGroup("fixture", "assumed")
                )
            )
        )
    direct = assess(
        analyze_sweep(
            observations,
            max_gap_deg=15,
            symmetry=Symmetry(horizontal=h, vertical=v),
            estimation=RearEstimation.E90_V1,
        )
    )
    expected = {**direct.results, **partial_metrics(direct)}
    assert r.quality.keys() == expected.keys()
    for k, q in r.quality.items():
        assert q.available == expected[k].available
        if q.available:
            assert_array_equal(q.curve.level_db, expected[k].curve.level_db)
            assert q.origins == expected[k].origins
    coverage = r.quality[AA].coverage
    assert coverage and len(coverage.supported) == count
    assert r.quality[EST].estimated == (h and v)
    assert (
        not r.quality["PIR"].available and not r.quality["Early Reflections"].available
    )
    assert Origin.ANGULAR_INTERPOLATION in r.quality[AA].origins
    if h and v:
        assert r.quality[EST].estimated_rear_weight == pytest.approx(
            0.4605983477, abs=5e-11, rel=0
        )
        assert r.quality["Estimated SPDI"].estimated
        assert (
            not sim.spatial(p, replace(BOTH, estimate_rear=False))
            .quality[EST]
            .available
        )


@pytest.mark.parametrize("angle", [94.25, 110, 180])
def test_partial_rear_survives_grid_selection(angle: float) -> None:
    r = app.WorkspaceSimulation().spatial(
        fixture(2, [*FRONT, Direction(H, angle)]), BOTH
    )
    assert not r.quality[EST].available
    assert Reason.PARTIAL_REAR in {d.code for d in r.quality[EST].diagnostics}
    assert r.quality["Early Reflections"].available == (angle == 180)
    assert not r.quality["PIR"].available


@pytest.mark.parametrize("rear", [False, True])
def test_physical_axis_equivalence_and_conflict(rear: bool) -> None:
    a = 180 if rear else 0
    d = Direction(H, a)
    other = Direction(V, a - 360)
    sim = app.WorkspaceSimulation()
    r = sim.spatial(system([sample(d), sample(other)], [sample(other)]))
    assert len(r.reports[0].failed_sums) == 0
    assert_allclose(values(r, d), 2, atol=1e-14, rtol=0)
    coverage = r.quality[AA].coverage
    assert coverage and len(coverage.supported) == 1
    for records in ([sample(d), sample(other, 1)], [sample(other, 1), sample(d)]):
        q = sim.spatial(system(records))
        assert not q.quality[AA].available
        assert Reason.DUPLICATE in {x.code for x in q.quality[AA].diagnostics}
        assert q.directions[d.key].spectrum is None


def test_measured_negative_and_missing_active_path_override_symmetry() -> None:
    pos = Direction(H, 15)
    neg = Direction(H, -15)
    a = [sample(pos), sample(neg)]
    b = [sample(pos), sample(neg, phase=180)]
    sim = app.WorkspaceSimulation()
    r = sim.spatial(system(a, b), BOTH)
    assert_allclose(values(r, pos), 2, atol=1e-14, rtol=0)
    assert_allclose(values(r, neg), 0, atol=1e-14, rtol=0)
    missing = sim.spatial(system(a, b[:1]), BOTH)
    assert missing.directions[neg.key].spectrum is None
    assert neg.key in missing.reports[0].failed_sums
    assert missing.directions[pos.key].spectrum is not None
    assert not missing.quality[AA].available


def test_driver_interpolation_cancellation_and_provenance() -> None:
    # Both sums have unit magnitude at the endpoints. Midpoint phase cancels.
    ends = [AX, Direction(H, 20)]
    p = system(
        [sample(d) for d in ends],
        [sample(ends[0], phase=-60), sample(ends[1], phase=60)],
    )
    p = p.set_polarity(
        p.active_version.version_id, p.drivers[1].driver_id, Polarity.INVERTED
    )
    s = app.WorkspaceSimulation()
    k = Direction(H, 10).key
    ordinary = s.spatial(p, max_gap_deg=20)
    full = s.spatial(p, BOTH, max_gap_deg=20, driver_phase="shortest_arc")
    a = ordinary.directions[k].spectrum
    assert a
    assert_allclose(a.level_db, 0, atol=1e-13, rtol=0)
    assert_array_equal(full.directions[k].values, 0)
    q = full.quality[AA]
    assert q.coverage
    point = q.coverage.supported[k]
    assert point.origins >= {
        Origin.MEASURED_INPUT,
        Origin.COHERENT_SUM,
        Origin.ELECTRICAL_TRANSFER,
        Origin.ANGULAR_INTERPOLATION,
        Origin.FREQUENCY_INTERPOLATION,
    }
    assert "driver_magnitude_shortest_arc" in point.assumptions
    assert point.response.source
    for path in point.response.source.individuals.values():
        assert path.angular and path.angular.interval_deg == (0, 20)
        assert len(path.measurements) == 2
        assert not path.measurement.spl_db.flags.writeable
    assert q.coverage.supported[Direction(H, -10).key].origins == point.origins | {
        Origin.HORIZONTAL_SYMMETRY
    }


def test_distinct_angular_grids_require_explicit_phase_evidence() -> None:
    mid = Direction(H, 10)
    p = system(
        [sample(AX), sample(mid), sample(Direction(H, 15))],
        [sample(AX, phase=170), sample(Direction(H, 15), phase=-170)],
    )
    s = app.WorkspaceSimulation()
    assert s.spatial(p).directions[mid.key].spectrum is None
    r = s.spatial(p, driver_phase="shortest_arc")
    assert_allclose(
        values(r, mid),
        1 + np.exp(1j * np.deg2rad(170 + 40 / 3)),
        atol=1e-14,
        rtol=0,
    )
    assert (
        s.spatial(p, driver_phase="jointly_unwrapped").directions[mid.key].spectrum
        is None
    )
    s.declare(
        [m for d in p.drivers for m in d.definition.acoustic_measurements],
        AcousticReference(phase_mode="unwrapped"),
    )
    r = s.spatial(p, driver_phase="jointly_unwrapped")
    assert_allclose(
        values(r, mid),
        1 + np.exp(1j * np.deg2rad(170 - 680 / 3)),
        atol=1e-14,
        rtol=0,
    )


@pytest.mark.parametrize("phase", [None, 180])
def test_unresolved_driver_phase_never_falls_back_to_level_sum(
    phase: float | None,
) -> None:
    k = Direction(H, 10).key
    p = system([sample(AX), sample(Direction(H, 15), phase=phase)])
    r = app.WorkspaceSimulation().spatial(p, BOTH, driver_phase="shortest_arc")
    assert r.directions[k].spectrum is None
    assert k in r.reports[0].failed_sums and r.quality[ON].available


def test_metric_specific_range_and_no_extrapolation() -> None:
    series = [
        sample(
            d,
            limits=(100, 15000)
            if d == Direction(V, 10)
            else (200, 12000)
            if d == Direction(H, 180)
            else (500, 10000)
            if d == Direction(V, -140)
            else (20, 20000),
        )
        for d in ALL
    ]
    p = system(series)
    s = app.WorkspaceSimulation()
    blocked = s.spatial(p)
    assert blocked.quality[ON].available and not blocked.quality[LW].available
    assert Reason.GRID in {x.code for x in blocked.quality[LW].diagnostics}
    r = s.spatial(p, allow_reduction=True)
    for name, bounds in [
        (ON, (20, 20000)),
        (LW, (100, 15000)),
        ("front", (20, 20000)),
        ("Early Reflections", (200, 12000)),
        ("ERDI", (200, 12000)),
        (SP, (500, 10000)),
        ("PIR", (500, 10000)),
        ("SPDI", (500, 10000)),
        (AA, (500, 10000)),
    ]:
        hz = r.quality[name].curve.frequency_hz
        assert hz is not None, (name, r.quality[name].curve.reason)
        assert (hz[0], hz[-1]) == bounds
        assert_allclose(data(r, name), 0, rtol=0, atol=2e-13)
        for dep in r.quality[name].dependencies:
            assert_array_equal(dep.curve.frequency_hz, hz)
    assert len(r.electrical) == 4
    assert s.current.electrical and s.current.electrical.frequency_hz[0] == 20


def test_reduced_angular_bracket_and_range_permission() -> None:
    series = [
        sample(d, limits=(120, 8000) if d == Direction(H, 15) else (20, 20000))
        for d in FRONT
    ]
    p = system(series)
    s = app.WorkspaceSimulation()
    s.refresh(p)
    assert not s.spatial(p, BOTH).quality[EST].available
    s.set_decision(p, (H, 15), app.Confirmation(reduced=True))
    r = s.spatial(p, BOTH)
    assert r.quality[EST].estimated and r.quality[LW].available
    assert_array_equal(r.quality[LW].curve.frequency_hz, frequency_grid(120, 8000))
    assert_array_equal(r.quality[ON].curve.frequency_hz, frequency_grid())
    s.set_decision(p, (H, 15), app.Confirmation())
    assert not s.spatial(p, BOTH).quality[EST].available


def test_disjoint_or_single_frequency_ranges() -> None:
    for low in (500, 501):
        p = system(
            [
                sample(AX, limits=(20, 500)),
                sample(Direction(H, 10), limits=(low, 20000)),
            ]
        )
        r = app.WorkspaceSimulation().spatial(p, allow_reduction=True)
        assert r.quality[ON].available and r.quality[AA].available == (low == 500)
        if low == 500:
            assert_array_equal(r.quality[AA].curve.frequency_hz, [500])


def test_incompatible_reference_never_replaces_regular_acoustics() -> None:
    a, b = sample(AX), sample(AX)
    p = system([a], [b])
    s = app.WorkspaceSimulation()
    s.refresh(p)
    s.declare([a], AcousticReference(calibration="absolute", voltage_rms_v=1))
    r = s.spatial(p)
    assert not r.quality[ON].available and s.current.electrical
    assert Reason.REFERENCE in {note.code for note in r.quality[ON].diagnostics}
    other = system([sample(AX, distance=1)], [sample(AX, distance=2)])
    assert not s.spatial(other).quality[ON].available


def test_silence_and_index_gap() -> None:
    series = [sample(d) for d in ALL]
    p = system(series, series)
    p = p.set_polarity(
        p.active_version.version_id, p.drivers[1].driver_id, Polarity.INVERTED
    )
    r = app.WorkspaceSimulation().spatial(p)
    assert r.quality[SP].bin_state(0) == BinState.NEGATIVE_INFINITY
    assert r.quality["SPDI"].bin_state(0) == BinState.UNDEFINED
    assert_array_equal(data(r, ON), -np.inf)


def test_inactive_topology_and_invalid_source() -> None:
    p = fixture(2, FRONT)
    s = app.WorkspaceSimulation()
    before = s.spatial(p, BOTH)
    extra = DriverElement(reference="D9", positive_node_id=A, negative_node_id=None)
    parts = p.active_version.circuit.components
    disconnected = edit(p, *parts, extra)
    after = s.spatial(disconnected, BOTH)
    assert after.inactive == (extra.component_id,)
    assert_array_equal(data(before, EST), data(after, EST))
    connected = edit(p, *parts, replace(extra, negative_node_id=G))
    invalid = s.spatial(connected, BOTH)
    assert not invalid.inactive and "Assign" in invalid.problem
    assert not invalid.quality[ON].available
    invalid = s.spatial(edit(p, *parts[1:]))
    assert invalid.failure and not invalid.quality[ON].available
    assert_array_equal(data(s.spatial(p, BOTH), EST), data(before, EST))


def test_cache_change_and_reuse() -> None:
    p = fixture(2, FRONT)
    s = app.WorkspaceSimulation()
    with (
        patch.object(
            directional, "prepare_recording", wraps=prepare_recording
        ) as align,
        patch.object(directional, "interpolate", wraps=interpolate) as between,
    ):
        old = s.spatial(p, BOTH, driver_phase="shortest_arc")
        counts = align.call_count, between.call_count
        # Forward sums are reused, but raw 0° also brackets 5° and 10°.
        assert counts == (26, 48)
        forward = old.directions[AX.key].spectrum
        assert forward and forward.source is s.current.acoustic
        new = s.spatial(changed(p, 0.002), BOTH, driver_phase="shortest_arc")
        assert (align.call_count, between.call_count) == counts
        assert not np.array_equal(data(old, EST), data(new, EST))
    v = p.active_version
    duplicate = p.duplicate_version(v.version_id)
    assert s.spatial(duplicate).version_id != v.version_id
    original = s.spatial(p)
    for cls in (Inductor, Capacitor, DriverElement):
        modified = []
        for c in v.circuit.components:
            if isinstance(c, Inductor) and cls is Inductor:
                c = replace(c, dcr_ohm=1)
            elif isinstance(c, Capacitor) and cls is Capacitor:
                c = replace(c, esr_ohm=2)
            elif (
                isinstance(c, DriverElement)
                and cls is DriverElement
                and c.driver_id == p.drivers[0].driver_id
            ):
                c = replace(c, polarity=Polarity.INVERTED)
            modified.append(c)
        actual = s.spatial(edit(p, *modified))
        assert not np.array_equal(data(original, ON), data(actual, ON))
    driver = p.drivers[0]
    records = list(driver.definition.acoustic_measurements)
    records[-1] = sample(FRONT[-1], 20)
    update = p.update_driver(
        replace(
            driver, definition=replace(driver.definition, acoustic_measurements=records)
        )
    )
    assert not np.array_equal(data(s.spatial(p), AA), data(s.spatial(update), AA))
    assert_array_equal(records[-1].spl_db, 20)
    with pytest.raises(TypeError):
        old.quality[AA] = original.quality[AA]  # type: ignore[index]


def test_repeated_assignment_and_rewiring() -> None:
    p = fixture(2, FRONT)
    s = app.WorkspaceSimulation()
    parts = p.active_version.circuit.components
    both = edit(
        p,
        *(
            replace(c, driver_id=p.drivers[0].driver_id)
            if isinstance(c, DriverElement)
            else c
            for c in parts
        ),
    )
    assert not s.spatial(both).quality[ON].available
    s.set_decision(both, (H, 0), app.Confirmation(repeated=True))
    assert s.spatial(both).quality[ON].available
    shunt = Resistor(
        reference="R", positive_node_id=B, negative_node_id=G, resistance_ohm=8
    )
    original = s.spatial(p)
    modified = s.spatial(edit(p, *parts, shunt))
    assert not np.array_equal(data(original, ON), data(modified, ON))
    assert_array_equal(data(original, ON), data(s.spatial(p), ON))


def test_invalid_policy_and_no_project_assumptions() -> None:
    p = fixture(2, FRONT)
    s = app.WorkspaceSimulation()
    s.spatial(p, BOTH)
    assert s.spatial(p).settings == SpatialSettings()
    assert not s.confirmed and not s.context_choices and not s.metadata
    with pytest.raises(TypeError):
        SpatialSettings(horizontal=1)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        s.spatial(p, max_gap_deg=180)


def test_frequency_provenance_distinguishes_load_from_acoustic_interpolation() -> None:
    hz = frequency_grid()
    d = AcousticMeasurement(
        hz, np.zeros_like(hz), np.zeros_like(hz), angle_deg=0, plane=H
    )
    p = system([d])
    r = app.WorkspaceSimulation().spatial(p)
    assert r.interpolated_loads[(20, 20000)] == frozenset(r.loads)
    assert Origin.FREQUENCY_INTERPOLATION not in r.quality[ON].origins
    assert_array_equal(d.spl_db, 0)


def test_separate_intersections_for_directions_and_indices() -> None:
    p = system(
        [
            sample(
                d,
                limits=(40, 14000)
                if d == Direction(H, 15)
                else (300, 16000)
                if d == Direction(V, 15)
                else (20, 20000),
            )
            for d in FRONT
        ]
    )
    r = app.WorkspaceSimulation().spatial(p, BOTH, allow_reduction=True)
    mid = r.directions[Direction(H, 5).key].spectrum
    assert mid is not None
    assert_array_equal(mid.frequency_hz, frequency_grid(40, 14000))
    assert_array_equal(r.quality[LW].curve.frequency_hz, frequency_grid(300, 14000))
    assert_array_equal(r.quality[EST].curve.frequency_hz, frequency_grid(300, 14000))


def test_unusable_phase_interval_is_reserved() -> None:
    bad = AcousticMeasurement([20, 20000], [0, 0], [0, 180], plane=H, angle_deg=-15)
    p = system([sample(AX), sample(Direction(H, 15)), bad])
    r = app.WorkspaceSimulation().spatial(p, BOTH)
    assert r.directions[Direction(H, -10).key].spectrum is None
    assert r.directions[Direction(H, 10).key].spectrum is not None
    assert Reason.UNDEFINED in {x.code for x in r.quality[AA].diagnostics}
