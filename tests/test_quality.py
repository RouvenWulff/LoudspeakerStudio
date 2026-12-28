"""Independent coverage, dependency and provenance checks for spatial results."""

import subprocess
import sys
from collections import Counter
from dataclasses import FrozenInstanceError, replace
from math import fsum, inf
from pathlib import Path

import numpy as np
import pytest
from test_acoustic import crossover, solve_crossover
from test_angular import TIME, sample
from test_energy import BOTH, E90, positive
from test_spinorama import ALL, AXIS, BACK, GROUPS, HZ, REF, WINDOW, curves, response
from test_summation import KNOWN, H, V, calculate, record, setup_drivers

from loudspeakerstudio.simulation import ReferenceGroup
from loudspeakerstudio.simulation.angular import Observation, Symmetry, interpolate
from loudspeakerstudio.simulation.energy import (
    RearEstimation,
    analyze_energy,
    analyze_sweep,
)
from loudspeakerstudio.simulation.quality import (
    BinState,
    Coverage,
    Origin,
    QualityReport,
    Reason,
    ResultQuality,
    Support,
    assess,
)
from loudspeakerstudio.simulation.spatial import (
    Direction,
    DirectionalResponse,
    InputKind,
    SpatialReference,
)
from loudspeakerstudio.simulation.spinorama import spinorama

SP = "Sound Power"
LW = "Listening Window"
ER = "Early Reflections"
AX = "On Axis"
EST = "Estimated Sound Power"
DI = "Estimated SPDI"
AA = "Available-Angle Energy Average"


def measured(d: Direction) -> DirectionalResponse:
    return DirectionalResponse(d, REF, HZ, [80, 90], input_kind=InputKind.MEASURED)


def coverage(r: ResultQuality) -> Coverage:
    assert r.coverage is not None
    return r.coverage


def reasons(r: ResultQuality) -> set[Reason]:
    return {note.code for note in r.diagnostics}


def typical() -> QualityReport:
    data = [Observation(measured(o.spectrum.direction)) for o in positive()]
    return assess(analyze_sweep(data, max_gap_deg=15, symmetry=BOTH, estimation=E90))


def test_complete_original_coverage_and_no_effect_from_unused_settings() -> None:
    data = [measured(d) for d in ALL]
    baseline = spinorama(data)
    plain = assess(baseline)
    snapshot = analyze_sweep(
        [Observation(d) for d in data], max_gap_deg=15, symmetry=BOTH, estimation=E90
    )
    q = assess(snapshot)
    assert len(plain.results) == 12 and len(q.results) == 15
    assert snapshot.symmetry == BOTH and snapshot.max_gap_deg == 15
    for curve in curves(baseline):
        result = q[curve.name]
        assert result.available and result.origins == plain[curve.name].origins
        assert not result.assumptions and not result.estimated
        np.testing.assert_array_equal(result.curve.level_db, curve.level_db)
        assert result.curve.reference == REF
        assert Origin.MEASURED_INPUT in result.origins
    assert q[EST].estimation is E90 and not q[EST].estimated
    assert reasons(q[EST]) == {Reason.COMPLETE_POWER}
    assert not q[DI].available and q[DI].estimated_rear_weight is None
    power = coverage(q[SP])
    assert len(power.supported) == 70 and not power.invalid and not power.missing
    assert power.supported_weight == 1 and power.unsupported_weight == 0
    assert power.weight_by_kind[Support.MEASURED] == pytest.approx(1, abs=2e-16, rel=0)
    assert q.subset is power and q[AA].curve is not q[SP].curve
    for name in (AX, LW, SP, ER, *GROUPS):
        assert all(
            e.kind is Support.MEASURED for e in coverage(q[name]).supported.values()
        )


@pytest.mark.parametrize(
    ("kind", "category"),
    [
        (InputKind.UNSPECIFIED, Support.ORIGINAL),
        (InputKind.ANALYTICAL, Support.ANALYTICAL),
        (InputKind.MEASURED, Support.MEASURED),
    ],
)
def test_direct_input_requires_evidence(kind: InputKind, category: Support) -> None:
    r = DirectionalResponse(AXIS, REF, HZ, [80, 81], input_kind=kind)
    q = assess(spinorama([r]))
    evidence = coverage(q[AX]).supported[("axis", 0)]
    assert evidence.kind is category and evidence.originals == (r,)
    assert (Origin.MEASURED_INPUT in q[AX].origins) == (kind is InputKind.MEASURED)
    with pytest.raises(ValueError):
        DirectionalResponse(
            AXIS, REF, HZ, [80, 81], supports=(r, r), input_kind=InputKind.MEASURED
        )


def test_front_weight_partitions_and_integrated_estimate() -> None:
    q = typical()
    p = coverage(q[EST])
    assert p is q.subset is coverage(q[SP])
    assert len(p.required) == 70 and len(p.supported) == 37 and not p.invalid
    assert p.missing == {d.key for d in ALL if abs(d.key[1]) > 90}
    assert len(p.missing) == 33
    assert p.supported_weight == pytest.approx(
        0.537445290 / 0.996373088, abs=2e-16, rel=0
    )
    assert p.unsupported_weight == pytest.approx(0.4605983477, abs=5e-11, rel=0)
    assert Counter(e.kind for e in p.supported.values()) == {
        Support.MEASURED: 7,
        Support.REFLECTED: 6,
        Support.INTERPOLATED: 12,
        Support.REFLECTED_INTERPOLATION: 12,
    }
    assert fsum(p.weight_by_kind.values()) == pytest.approx(
        p.supported_weight, abs=2e-16, rel=0
    )
    assert (
        p.weight_by_kind[Support.MEASURED] - p.weight_by_kind[Support.REFLECTED]
    ) == pytest.approx(0.000604486 / 0.996373088, abs=2e-16, rel=0)
    assert q[DI].dependencies == (q[LW], q[EST]) and q[DI].coverage is None
    assert q[EST].dependencies == (q[AA],)
    assert q[AA].available and not q[AA].estimated and not q[SP].available
    for name in (EST, DI):
        r = q[name]
        assert r.available and r.estimated and r.estimation is E90
        assert r.estimation.value == "E90-v1" and r.estimation.assumption
        assert "unvalidated_below_500_hz" in r.limitations
        assert r.estimated_rear_weight == pytest.approx(
            p.unsupported_weight, abs=2e-16, rel=0
        )
        assert r.curve.reference == REF
        np.testing.assert_array_equal(r.curve.frequency_hz, HZ)
        assert r.origins >= {
            Origin.HORIZONTAL_SYMMETRY,
            Origin.VERTICAL_SYMMETRY,
            Origin.ANGULAR_INTERPOLATION,
            Origin.E90,
            Origin.MEASURED_INPUT,
        }
    assert q[AX].origins == {Origin.ORIGINAL_INPUT, Origin.MEASURED_INPUT}
    assert not q[AX].assumptions
    assert not q[LW].estimated and Origin.ANGULAR_INTERPOLATION in q[LW].origins
    assert coverage(q[LW]).supported[AXIS.key] is p.supported[AXIS.key]
    combined = p.supported[Direction(V, -20).key]
    assert combined.response.input_kind is InputKind.UNSPECIFIED
    assert combined.angular and combined.angular.interval_deg == (-30, -15)
    assert [r.direction.angle_deg for r in combined.originals] == [30, 15]
    assert all(r.input_kind is InputKind.MEASURED for r in combined.originals)
    assert Origin.HORIZONTAL_SYMMETRY not in combined.origins


def test_independent_group_coverage_and_dependency_failures() -> None:
    q = typical()
    assert q[ER].dependencies == tuple(q[g] for g in GROUPS)
    assert reasons(q[ER]) == {Reason.DEPENDENCY, Reason.MISSING_DIRECTION}
    assert Reason.DEPENDENCY in reasons(q["PIR"])
    assert Origin.VERTICAL_SYMMETRY in q["floor"].origins
    assert Origin.VERTICAL_SYMMETRY not in q["ceiling"].origins
    for name, group in GROUPS.items():
        c = coverage(q[name])
        assert c.required.keys() == {d.key for d in group}
        assert c.supported_weight == pytest.approx(
            2 / 3 if name == "rear" else 1, abs=2e-16, rel=0
        )
    early = coverage(q[ER])
    assert len(early.supported) == 25 and early.missing == {BACK.key}
    assert early.supported_weight == pytest.approx(14 / 15, abs=2e-16, rel=0)
    assert early.required[BACK.key] == pytest.approx(1 / 15, abs=1e-16, rel=0)
    assert early.required[Direction(H, 70).key] == pytest.approx(
        1 / 50, abs=1e-16, rel=0
    )
    assert coverage(q[LW]).required == dict.fromkeys((d.key for d in WINDOW), 1 / 9)


@pytest.mark.parametrize(
    ("name", "dependencies"),
    [("SPDI", (LW, SP)), ("ERDI", (LW, ER)), ("PIR", (LW, ER, SP))],
)
def test_full_derived_grid_propagates_only_used_inputs(
    name: str, dependencies: tuple[str, ...]
) -> None:
    data = [sample(0), sample(180)] + [
        sample(a, plane=p) for p in (H, V) for a in range(15, 180, 15)
    ]
    q = assess(analyze_sweep(data, max_gap_deg=15, symmetry=BOTH, estimation=E90))
    power = coverage(q[SP])
    assert len(power.supported) == 70 and power.supported_weight == 1
    assert not q[EST].available and not q[SP].estimated
    assert Origin.ANGULAR_INTERPOLATION in q[SP].origins
    assert q[name].available and q[name].coverage is None
    assert q[name].dependencies == tuple(q[d] for d in dependencies)
    assert all(q[d].origins <= q[name].origins for d in dependencies)
    assert Origin.E90 not in q[name].origins
    assert Origin.VERTICAL_SYMMETRY in q[ER].origins


def test_unrelated_interpolation_is_local_to_power() -> None:
    data = [Observation(measured(d)) for d in ALL if d.key != Direction(V, -130).key]
    q = assess(analyze_sweep(data, max_gap_deg=20))
    for name in (SP, "SPDI", "PIR"):
        assert Origin.ANGULAR_INTERPOLATION in q[name].origins
    for name in (LW, AX, ER, "ERDI"):
        assert Origin.ANGULAR_INTERPOLATION not in q[name].origins


@pytest.mark.parametrize(
    ("h", "v", "count"),
    [(False, False, 19), (True, False, 28), (False, True, 28), (True, True, 37)],
)
def test_symmetry_and_e90_are_independent(h: bool, v: bool, count: int) -> None:
    q = assess(
        analyze_sweep(
            positive(), max_gap_deg=15, symmetry=Symmetry(horizontal=h, vertical=v)
        )
    )
    assert q.subset and len(q.subset.supported) == count
    assert (Origin.HORIZONTAL_SYMMETRY in q[AA].origins) == h
    assert (Origin.VERTICAL_SYMMETRY in q[AA].origins) == v
    assert q[EST].estimation is RearEstimation.DISABLED
    assert reasons(q[EST]) == {Reason.ESTIMATION_DISABLED}


def test_exact_priority_and_angular_phase_evidence() -> None:
    def obs(a: float) -> Observation:
        return Observation(
            measured(Direction(H, a)), [170, -170], timing=TIME, mode="wrapped"
        )

    data = [obs(0), obs(15), obs(-15), obs(30), obs(-30)]
    requests = [Direction(H, a) for a in (-30, -10, 10)]
    angles = interpolate(
        data, requests, max_gap_deg=15, symmetry=BOTH, assume_shortest_arc=True
    )
    q = assess(analyze_energy(angles))
    assert q.subset and Origin.HORIZONTAL_SYMMETRY not in q[AA].origins
    exact = q.subset.supported[requests[0].key]
    assert exact.kind is Support.MEASURED and exact.response is data[-1].spectrum
    interp = q.subset.supported[requests[1].key]
    assert interp.angular is angles[1]
    assert interp.angular and "shortest_arc_assumed" in interp.angular.diagnostics
    assert interp.angular.observations == (data[2], data[0])
    assert interp.originals == (data[2].spectrum, data[0].spectrum)


@pytest.mark.parametrize("ways", [2, 3])
def test_filtered_measurements_are_not_measured_systems(ways: int) -> None:
    p, parts = crossover(ways)
    e = solve_crossover(p, parts)
    sums = [calculate(p, e, angle=a) for a in (0, 15, 30)]
    data = [Observation(DirectionalResponse.from_sum(s, REF.group)) for s in sums]
    q = assess(analyze_sweep(data, max_gap_deg=15, symmetry=BOTH))
    assert q.subset
    assert q[AA].origins >= {
        Origin.COHERENT_SUM,
        Origin.ELECTRICAL_TRANSFER,
        Origin.MEASURED_INPUT,
        Origin.FREQUENCY_INTERPOLATION,
        Origin.HORIZONTAL_SYMMETRY,
        Origin.ANGULAR_INTERPOLATION,
    }
    assert "assumed_zero_series_resistance" in q[AA].assumptions
    assert coverage(q[AX]).supported[AXIS.key].kind is Support.CALCULATED
    assert len(q.subset.supported) == 7
    trace = q.subset.supported[Direction(H, -20).key]
    assert [r.source for r in trace.originals] == [sums[2], sums[1]]
    for s in sums:
        assert len(s.individuals) == ways
        for path in s.individuals.values():
            assert path.frequency_interpolated
            originals = p.get_driver(path.driver_id).definition.acoustic_measurements
            assert any(m is path.measurement for m in originals)


def test_estimated_system_inherits_measured_driver_inputs() -> None:
    directions = [o.spectrum.direction for o in positive()]
    recordings = [record(plane=d.plane, angle=d.angle_deg) for d in directions]
    p, e = setup_drivers(recordings, list(recordings))
    ref = replace(KNOWN, timing=ReferenceGroup("test", "assumed"))
    inputs = [
        Observation(
            DirectionalResponse.from_sum(
                calculate(p, e, d.plane, d.angle_deg, ref), REF.group
            )
        )
        for d in directions
    ]
    q = assess(analyze_sweep(inputs, max_gap_deg=15, symmetry=BOTH, estimation=E90))
    assert q[DI].origins >= {
        Origin.MEASURED_INPUT,
        Origin.ELECTRICAL_TRANSFER,
        Origin.COHERENT_SUM,
        Origin.HORIZONTAL_SYMMETRY,
        Origin.VERTICAL_SYMMETRY,
        Origin.ANGULAR_INTERPOLATION,
        Origin.E90,
    }
    assert Origin.FREQUENCY_INTERPOLATION not in q[DI].origins
    assert "assumed_timing" in q[DI].assumptions
    assert q.subset and len(q.subset.supported) == 37


@pytest.mark.parametrize("rear", [BACK, Direction(V, -110), Direction(H, 94.25)])
def test_partial_rear_is_never_integrated(rear: Direction) -> None:
    data = positive() + [sample(rear.angle_deg, plane=rear.plane)]
    q = assess(analyze_sweep(data, max_gap_deg=15, symmetry=BOTH, estimation=E90))
    assert reasons(q[EST]) == {Reason.PARTIAL_REAR}
    assert not q[DI].estimated and q[DI].estimated_rear_weight is None
    expected = {d.key for d in ALL if abs(d.key[1]) <= 90}
    if rear == BACK:
        expected.add(BACK.key)
    elif rear.plane == V:
        # A measured -110° also supports its opposite under V symmetry.
        reflected = Direction(V, 110).key
        expected.update((rear.key, reflected))
        assert q.subset and q.subset.supported[reflected].kind is Support.REFLECTED
        assert q.subset.supported[rear.key].response is data[-1].spectrum
    assert q.subset and q.subset.supported.keys() == expected
    assert q[ER].available == (rear == BACK)


def test_horizontal_only_irregular_and_comparable_subsets() -> None:
    data = [measured(d) for d in ALL if d.plane == H or d == AXIS]
    report = assess(analyze_energy(data, estimation=E90))
    assert reasons(report[EST]) == {Reason.PARTIAL_REAR}
    front = [r for r in data if abs(r.direction.key[1]) <= 90]
    q = assess(analyze_energy(front, estimation=E90))
    assert q.subset and len(q.subset.supported) == 19
    assert reasons(q[EST]) == {Reason.INSUFFICIENT_FRONT}
    one = measured(Direction(H, -10))
    two = measured(Direction(V, 20))
    a = assess(analyze_energy([one, two, measured(Direction(H, 17))]))
    assert a.subset and a.subset.supported.keys() == {
        one.direction.key,
        two.direction.key,
    }
    assert a.comparable_subset(assess(analyze_energy([two, one])))
    assert not a.comparable_subset(assess(analyze_energy([one])))
    assert not a.comparable_subset(assess(analyze_energy([])))
    assert not a.comparable_subset(assess(spinorama([one, two])))
    for ref, hz in [(SpatialReference(REF.group, True), HZ), (REF, [100, 200])]:
        other = assess(
            analyze_energy(
                [DirectionalResponse(r.direction, ref, hz, [1, 1]) for r in (one, two)]
            )
        )
        assert not a.comparable_subset(other)


@pytest.mark.parametrize("alias", [Direction(H, 0), Direction(H, 180)])
def test_ambiguous_shared_physical_direction(alias: Direction) -> None:
    data = [measured(d) for d in ALL] + [measured(alias)]
    a = assess(analyze_energy(data, estimation=E90))
    b = assess(analyze_energy(data[::-1], estimation=E90))
    assert a.subset is None and not a[EST].available
    p = coverage(a[SP])
    assert len(p.supported) == 69 and p.invalid == {alias.key} and not p.missing
    assert p == coverage(b[SP])
    assert Reason.DUPLICATE in reasons(a[SP]) and Reason.DUPLICATE in reasons(a[AA])
    assert a[AX].available == (alias.angle_deg == 180)
    for name, value in a.results.items():
        assert (
            value.diagnostics == b[name].diagnostics
            and value.origins == b[name].origins
        )


@pytest.mark.parametrize(
    ("ref", "hz", "code"),
    [
        (SpatialReference(REF.group, True), HZ, Reason.REFERENCE),
        (REF, [100, 500], Reason.GRID),
    ],
)
def test_conflicting_inputs_are_not_ordinary_gaps(
    ref: SpatialReference, hz: list[int], code: Reason
) -> None:
    d = Direction(H, 10)
    r = DirectionalResponse(d, ref, hz, [0, 0])
    q = assess(analyze_energy([measured(AXIS), r], estimation=E90))
    assert q[AX].available and q.subset is None
    for name in (SP, LW, AA, EST, DI):
        assert code in reasons(q[name])
    assert coverage(q[SP]).invalid == {d.key, AXIS.key}
    assert len(coverage(q[SP]).missing) == 68


def test_failed_measurement_with_required_phase() -> None:
    p, e = setup_drivers([record(None)])
    failed = calculate(p, e)
    assert failed.status == "incomplete"
    reserved = analyze_sweep([], unavailable=[AXIS], max_gap_deg=15, estimation=E90)
    q = assess(reserved, failed_sums=[failed])
    assert q.failed_sums[AXIS.key] is failed
    for name in (AX, LW, ER, SP, AA, EST, DI, "PIR", "SPDI", "ERDI"):
        assert Reason.MISSING_PHASE in reasons(q[name])
        assert not q[name].available
    assert Reason.MISSING_PHASE not in reasons(q["floor"])
    assert coverage(q[AX]).invalid == {AXIS.key}
    assert q[AX].bin_state(0) is BinState.UNAVAILABLE
    with pytest.raises(ValueError, match="Reserve"):
        assess(analyze_energy([]), failed_sums=[failed])
    with pytest.raises(ValueError, match="unsuccessful"):
        assess(reserved, failed_sums=[failed, failed])
    # Magnitude-only system inputs need no angular phase information.
    assert typical()[LW].available


@pytest.mark.parametrize("invalid", [np.nan, inf])
def test_invalid_input_rejected_before_quality(invalid: float) -> None:
    with pytest.raises(ValueError):
        response(AXIS, invalid)
    q = assess(analyze_energy([], unavailable=[AXIS]))
    assert Reason.INVALID_INPUT in reasons(q[AX])
    assert not coverage(q[AX]).missing
    assert q[AX].undefined_indices == ()


def test_bin_states_and_zero_energy() -> None:
    responses = [
        DirectionalResponse(d, REF, [1, 2, 3], [90, -inf, -inf if d in WINDOW else 0])
        for d in ALL
    ]
    q = assess(analyze_energy(responses))
    assert q[SP].available and q[SP].bin_state(1) is BinState.NEGATIVE_INFINITY
    assert q["SPDI"].available and q["SPDI"].undefined_indices == (1,)
    assert [q["SPDI"].bin_state(i) for i in range(3)] == [
        BinState.FINITE,
        BinState.UNDEFINED,
        BinState.NEGATIVE_INFINITY,
    ]
    front = assess(
        analyze_energy(
            [r for r in responses if abs(r.direction.key[1]) <= 90], estimation=E90
        )
    )
    assert front[DI].undefined_indices == (1,) and front[DI].estimated
    assert front[EST].bin_state(1) is BinState.NEGATIVE_INFINITY
    assert front[SP].bin_state(1) is BinState.UNAVAILABLE


def test_index_overflow_has_own_cause() -> None:
    bound = float(np.finfo(float).max)
    data = [response(d, -bound if d in WINDOW else bound) for d in ALL]
    q = assess(spinorama(data))
    assert q[LW].available and q[SP].available
    assert reasons(q["SPDI"]) == {Reason.NUMERICAL_RANGE}
    assert q["SPDI"].curve.reason == "Directivity index outside float64 range"


def test_frozen_views_and_no_spectrum_duplication() -> None:
    data = [measured(d) for d in ALL]
    before = [r.level_db.copy() for r in data]
    analysis = analyze_energy(data)
    q = assess(analysis)
    assert q.source is analysis and q[SP].curve is analysis.regular.sound_power
    assert np.shares_memory(q[SP].curve.level_db, analysis.regular.sound_power.level_db)
    p = coverage(q[SP])
    for r, levels in zip(data, before, strict=True):
        item = p.supported[r.direction.key]
        assert item.response is r
        assert np.shares_memory(item.response.frequency_hz, r.frequency_hz)
        np.testing.assert_array_equal(r.level_db, levels)
        assert not r.level_db.flags.writeable
    with pytest.raises(FrozenInstanceError):
        setattr(p, "supported_weight", 0)
    with pytest.raises(TypeError):
        p.required[AXIS.key] = 1  # type: ignore[index]
    with pytest.raises(TypeError):
        q.results[AX] = q[SP]  # type: ignore[index]


def test_positive_infinite_index_is_defined() -> None:
    # Only vertical ±10° have energy. Neither belongs to a reflection group.
    q = assess(
        spinorama(
            [
                response(d, 0 if d.plane == V and abs(d.angle_deg) == 10 else -inf)
                for d in ALL
            ]
        )
    )
    assert q[ER].bin_state(0) is BinState.NEGATIVE_INFINITY
    assert q["ERDI"].bin_state(0) is BinState.POSITIVE_INFINITY
    assert not q["ERDI"].undefined_indices


def test_angular_failure_retains_the_original_cause() -> None:
    left = Observation(measured(AXIS))
    right = Observation(DirectionalResponse(Direction(H, 15), REF, [100, 200], [1, 1]))
    q = assess(analyze_sweep([left, right], max_gap_deg=15, estimation=E90))
    key = Direction(H, 10).key
    assert q[AX].available and q.subset is None
    assert key in coverage(q[LW]).invalid
    assert any(
        n.code is Reason.GRID
        and n.direction == key
        and n.detail == "common_frequency_grid_required"
        for n in q["PIR"].diagnostics
    )
    assert Reason.GRID in reasons(q[DI])


def test_reference_assumption_and_order_independent_valid_subset() -> None:
    reference = SpatialReference(ReferenceGroup("aligned", "assumed"), False)
    data = [DirectionalResponse(d, reference, HZ, [0, 0]) for d in WINDOW]
    a, b = (assess(analyze_energy(items)) for items in (data, data[::-1]))
    assert a[LW].assumptions == {"assumed_spatial_reference"}
    assert a.comparable_subset(b) and a.subset == b.subset
    for name in a.results:
        assert a[name].origins == b[name].origins
        assert a[name].diagnostics == b[name].diagnostics


def test_empty_inventory_has_no_normalizable_subset() -> None:
    q = assess(analyze_energy([], estimation=E90))
    assert q.subset is None and not q[AA].available
    assert reasons(q[AA]) == {Reason.MISSING_DIRECTION}
    assert len(coverage(q[SP]).missing) == 70
    assert not coverage(q[SP]).invalid
    assert all(not result.available for result in q.results.values())


def test_scientific_boundary() -> None:
    subprocess.run(
        [
            sys.executable,
            "-IB",
            "-W",
            "error",
            "-c",
            "import sys, loudspeakerstudio as package; from pathlib import Path; "
            "assert Path(package.__file__).resolve() == Path(sys.argv[1]); "
            "import sys, loudspeakerstudio.simulation.quality; "
            "assert not any(k.startswith(('PySide6','pyqtgraph','sqlite3',"
            "'loudspeakerstudio.ui','loudspeakerstudio.application',"
            "'loudspeakerstudio.persistence','loudspeakerstudio.io')) "
            "for k in sys.modules)",
            str(
                Path(__file__).resolve().parents[1]
                / "src/loudspeakerstudio/__init__.py"
            ),
        ],
        check=True,
    )
