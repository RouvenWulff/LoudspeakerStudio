"""Independent linear-energy references for restricted Spinorama domains."""

from dataclasses import replace
from math import cos, inf, log10, radians
from unittest.mock import patch

import numpy as np
import pytest
from numpy.testing import assert_allclose, assert_array_equal
from test_live_spatial import AA, EST, FRONT, H, V, fixture, sample, system
from test_spinorama import ALL, AXIS, BACK, HZ, REF, response

from loudspeakerstudio.application import simulation as app
from loudspeakerstudio.simulation import ReferenceGroup, solve_network
from loudspeakerstudio.simulation.angular import Observation, Symmetry
from loudspeakerstudio.simulation.energy import (
    RearEstimation,
    analyze_energy,
    analyze_sweep,
)
from loudspeakerstudio.simulation.partial import (
    AVAILABLE_DI,
    HORIZONTAL,
    HORIZONTAL_DI,
    LW_PARTIAL,
    REAR,
    REAR_DI,
    partial_metrics,
)
from loudspeakerstudio.simulation.quality import (
    BinState,
    Origin,
    Reason,
    ResultQuality,
    Support,
    assess,
)
from loudspeakerstudio.simulation.spatial import (
    Direction,
    DirectionalResponse,
    Real,
    SpatialReference,
)
from loudspeakerstudio.simulation.spinorama import _difference

POS = [Direction(H, a) for a in range(0, 91, 10)]
NEG = [Direction(H, -a) for a in range(10, 91, 10)]
BOTH_FRONT = [d for d in ALL if abs(d.key[1]) <= 90]
TOL = 3e-13


def levels(q: ResultQuality) -> Real:
    y = q.curve.level_db
    assert y is not None
    return y


def partial(data: list[DirectionalResponse]) -> dict[str, ResultQuality]:
    return dict(partial_metrics(assess(analyze_energy(data))))


@pytest.mark.parametrize("sign", [1, -1])
@pytest.mark.parametrize("step", [10, 15])
@pytest.mark.parametrize("mirror", [True, False])
def test_one_sided_pressure_interpolation(sign: int, step: int, mirror: bool) -> None:
    # Linear magnitude by angle exactly reproduces the omitted 10° samples.
    obs = [
        Observation(response(Direction(H, sign * a), 20 * log10(1 + a / 10)))
        for a in range(0, 91, step)
    ]

    def evaluate(inputs: list[Observation]) -> dict[str, ResultQuality]:
        return dict(
            partial_metrics(
                assess(
                    analyze_sweep(
                        inputs, max_gap_deg=step, symmetry=Symmetry(horizontal=mirror)
                    )
                )
            )
        )

    rows = evaluate(obs)
    reverse = evaluate(obs[::-1])
    w = [
        0.000604486,
        0.004730189,
        0.008955027,
        0.012387354,
        0.014989611,
        0.016868154,
        0.018165962,
        0.019006744,
        0.019477787,
        0.019629373,
    ]
    if mirror:
        w = [w[0], *(2 * x for x in w[1:])]
    aa = sum(x * i * i for i, x in enumerate(w, 1)) / sum(w)
    window = (1 + (2 if mirror else 1) * (4 + 9 + 16)) / (7 if mirror else 4)
    side = (25 + 36 + 49 + 64 + 81) / 5
    er = (window + side + 100) / 3
    for name, q in [
        (LW_PARTIAL, window),
        (HORIZONTAL, er),
        (AVAILABLE_DI, window / aa),
        (HORIZONTAL_DI, window / er),
    ]:
        row = rows[name]
        assert row.partial and not row.estimated
        assert_allclose(levels(row), 10 * log10(q), rtol=0, atol=TOL)
        assert_array_equal(levels(row), levels(reverse[name]))
        assert (Origin.HORIZONTAL_SYMMETRY in row.origins) == mirror
        assert (Origin.ANGULAR_INTERPOLATION in row.origins) == (step == 15)
    c = rows[HORIZONTAL].coverage
    assert c and len(c.supported) == (19 if mirror else 10)
    if step == 15:
        assert c.supported[("HORIZONTAL", sign * 10)].kind == Support.INTERPOLATED
        assert {
            k.direction.key[1] for v in c.supported.values() for k in v.originals
        } == {sign * a for a in range(0, 91, 15)}
    d = rows[HORIZONTAL].domain
    assert (
        d and d.excluded_groups == ("floor", "ceiling") and "rear" in d.partial_groups
    )
    assert sum(c.required[k] for k in c.required if abs(k[1]) == 90) == pytest.approx(
        1 / 3
    )


def test_asymmetric_negative_original_wins() -> None:
    obs = [Observation(response(d)) for d in POS]
    obs.append(Observation(response(NEG[0], 20)))
    rows = partial_metrics(
        assess(analyze_sweep(obs, max_gap_deg=10, symmetry=Symmetry(horizontal=True)))
    )
    assert_allclose(levels(rows[LW_PARTIAL]), 10 * log10(106 / 7), atol=TOL, rtol=0)
    coverage = rows[LW_PARTIAL].coverage
    assert coverage and coverage.supported[NEG[0].key].kind == Support.ORIGINAL
    assert coverage.supported[NEG[1].key].kind == Support.REFLECTED


def test_horizontal_index_uses_its_own_window() -> None:
    data = [response(d) for d in POS] + [
        response(Direction(V, a), 20) for a in range(10, 91, 10)
    ]
    rows = partial(data)
    assert_allclose(levels(rows[LW_PARTIAL]), 10 * log10(104 / 5), atol=TOL, rtol=0)
    assert_allclose(levels(rows[HORIZONTAL_DI]), 0, atol=TOL, rtol=0)
    assert rows[HORIZONTAL_DI].dependencies[0].curve.name == "Horizontal window"
    assert rows[AVAILABLE_DI].dependencies[0] is rows[LW_PARTIAL]
    assert not rows[REAR].available


def test_partial_rear_equal_groups_and_precedence() -> None:
    def energy(d: Direction) -> int:
        p, a = d.key
        if p == "VERTICAL":
            return 25 if a < 0 else 49
        if abs(a) == 90:
            return 4 if a < 0 else 16
        return 9 if abs(a) > 30 else 1

    data = [response(d, 10 * log10(energy(d))) for d in BOTH_FRONT]
    source = analyze_energy(data, estimation=RearEstimation.E90_V1)
    report = assess(source)
    before = {k: v.curve.level_db for k, v in report.results.items()}
    rows = partial_metrics(report)
    er = (25 + 49 + 1 + 9 + 10) / 5
    window = (7 + 25 + 49) / 9
    assert_allclose(levels(rows[REAR]), 10 * log10(er), rtol=0, atol=TOL)
    assert_allclose(levels(rows[REAR_DI]), 10 * log10(window / er), rtol=0, atol=TOL)
    domain = rows[REAR].domain
    assert domain and domain.partial_groups == ("rear",)
    assert rows[AVAILABLE_DI].dependencies == (report["Listening Window"], report[AA])
    assert report[EST].estimated and not rows[AVAILABLE_DI].estimated
    assert not rows[LW_PARTIAL].available and not rows[HORIZONTAL].available
    for key, previous in before.items():
        assert_array_equal(report[key].curve.level_db, previous)
    for extra in [Direction(H, 120), Direction(V, -130)]:
        reduced = partial([*data, response(extra, 150)])
        assert_array_equal(levels(reduced[REAR]), levels(rows[REAR]))
    complete = assess(analyze_energy([*data, response(BACK, 80)]))
    assert complete["ERDI"].available and not complete["Sound Power"].available
    assert {k for k, q in partial_metrics(complete).items() if q.available} == {
        AVAILABLE_DI
    }
    assert not any(q.available for q in partial([response(d) for d in ALL]).values())


def test_independent_minimum_domains() -> None:
    for ds in [[], [AXIS], POS[:3], POS[1:], POS[:2] + POS[3:], POS + [NEG[0]]]:
        assert not any(q.available for q in partial([response(d) for d in ds]).values())
    for ds in [POS[:4], POS[:-1], POS[:5] + POS[6:], POS + [Direction(H, 120)]]:
        rows = partial([response(d) for d in ds])
        assert rows[LW_PARTIAL].available and not rows[AVAILABLE_DI].available
        assert rows[HORIZONTAL].available == (len(ds) > 10)
    no_window = [response(d) for d in BOTH_FRONT if d != Direction(V, -10)]
    rows = partial(no_window)
    assert rows[REAR].available and not rows[REAR_DI].available
    bad_back = partial_metrics(
        assess(analyze_energy([response(d) for d in BOTH_FRONT], unavailable=[BACK]))
    )
    assert not bad_back[REAR].available and not bad_back[REAR_DI].available


@pytest.mark.parametrize("reason", [Reason.GRID, Reason.REFERENCE, Reason.DUPLICATE])
def test_invalid_inputs_cannot_shrink_a_domain(reason: Reason) -> None:
    data = [response(d) for d in POS]
    if reason == Reason.DUPLICATE:
        data.append(response(POS[6], 12))
    elif reason == Reason.REFERENCE:
        data[6] = DirectionalResponse(
            POS[6],
            SpatialReference(ReferenceGroup("other", "known"), False),
            HZ,
            [0, 0],
        )
    else:
        data[6] = DirectionalResponse(POS[6], REF, [200, 2000], [0, 0])
    rows = partial(data)
    assert rows[LW_PARTIAL].available
    for name in (HORIZONTAL, HORIZONTAL_DI, AVAILABLE_DI):
        assert not rows[name].available
        assert reason in {d.code for d in rows[name].diagnostics}


def test_dipole_silence_and_extreme_common_offsets() -> None:
    dipole = [
        response(
            d, 20 * log10(cos(radians(d.angle_deg))) if abs(d.angle_deg) != 90 else -inf
        )
        for d in POS
    ]
    r = partial(dipole)
    power = [cos(radians(a)) ** 2 for a in range(0, 90, 10)]
    expected = 10 * log10((sum(power[:4]) / 4 + sum(power[4:]) / 5) / 3)
    assert_allclose(levels(r[HORIZONTAL]), expected, atol=TOL, rtol=0)
    silent = partial([response(d, -inf) for d in POS])
    assert silent[LW_PARTIAL].bin_state(0) == BinState.NEGATIVE_INFINITY
    assert silent[AVAILABLE_DI].bin_state(0) == BinState.UNDEFINED
    assert silent[HORIZONTAL_DI].undefined_indices == (0, 1)
    null = partial([response(d, -inf if d in POS[:4] else 0) for d in POS])
    assert null[HORIZONTAL_DI].bin_state(0) == BinState.NEGATIVE_INFINITY
    for common in (1e300, -1e300):
        r = partial([response(d, common if d in POS[:4] else -inf) for d in POS])
        assert_allclose(levels(r[HORIZONTAL_DI]), 10 * log10(3), atol=TOL, rtol=0)
        assert levels(r[AVAILABLE_DI])[0] > 0
    limit = np.finfo(float).max
    extreme = partial([response(d, -limit if d in POS[:4] else limit) for d in POS])
    assert not extreme[HORIZONTAL_DI].available
    assert Reason.NUMERICAL_RANGE in {
        d.code for d in extreme[HORIZONTAL_DI].diagnostics
    }


def test_live_overlap_and_no_extra_solve() -> None:
    series = [
        sample(d, limits=(200, 12000) if d == POS[5] else (20, 20000)) for d in POS
    ]
    p = system(series)
    sim = app.WorkspaceSimulation()
    assert not sim.spatial(p).quality[HORIZONTAL].available
    with patch.object(app, "solve_network", wraps=solve_network) as solve:
        result = app.WorkspaceSimulation().spatial(p, allow_reduction=True)
        assert solve.call_count == len(result.electrical) == 2
    for k in (AVAILABLE_DI, HORIZONTAL, HORIZONTAL_DI):
        q = result.quality[k]
        data = q.curve.frequency_hz
        assert data is not None and tuple(data[[0, -1]]) == (200, 12000)
        for dep in q.dependencies:
            assert_array_equal(dep.curve.frequency_hz, data)
    grid = result.quality[LW_PARTIAL].curve.frequency_hz
    assert grid is not None and tuple(grid[[0, -1]]) == (20, 20000)


@pytest.mark.parametrize("ways", [1, 2, 3, 4])
def test_coherent_partial_reference(ways: int) -> None:
    p = fixture(ways, FRONT[:7])
    sim = app.WorkspaceSimulation()
    with patch.object(app, "solve_network", wraps=solve_network) as solve:
        result = sim.spatial(p)
        assert sim.spatial(p) is result and solve.call_count == 1
    q = result.quality[LW_PARTIAL]
    assert Origin.COHERENT_SUM in q.origins
    assert q.coverage
    energy = []
    for e in q.coverage.supported.values():
        ps = []
        for original in e.originals:
            assert original.source and original.source.total
            ps.append(abs(original.source.total.values))
        if len(ps) == 1:
            energy.append(ps[0] ** 2)
        else:
            lo, hi = e.originals
            t = (e.response.direction.angle_deg - lo.direction.angle_deg) / (
                hi.direction.angle_deg - lo.direction.angle_deg
            )
            energy.append(((1 - t) * ps[0] + t * ps[1]) ** 2)
    assert_allclose(levels(q), 10 * np.log10(np.mean(energy, axis=0)), atol=TOL, rtol=0)


def test_isotropic_and_strong_measured_back() -> None:
    for directions, names in [
        (POS, (LW_PARTIAL, HORIZONTAL, HORIZONTAL_DI, AVAILABLE_DI)),
        (BOTH_FRONT, (REAR, REAR_DI, AVAILABLE_DI)),
    ]:
        rows = partial([response(d, 73) for d in directions])
        for name in names:
            expected = 0.0 if rows[name].dependencies else 73.0
            assert_allclose(levels(rows[name]), expected, rtol=0, atol=TOL)

    # A real 180° sample contributes to the horizontal group. The front
    # sector alone can no longer describe the AAEA denominator.
    data = [response(d) for d in POS] + [response(BACK, 60)]
    rows = partial(data)
    expected = 10 * log10((1 + 1 + (1 + 1e6) / 2) / 3)
    assert_allclose(levels(rows[HORIZONTAL]), expected, rtol=0, atol=TOL)
    assert_allclose(levels(rows[HORIZONTAL_DI]), -expected, rtol=0, atol=TOL)
    assert not rows[AVAILABLE_DI].available
    assert not partial([*data, response(BACK)])[HORIZONTAL].available


def test_disjoint_live_bands() -> None:
    data = [sample(d, limits=(20, 200) if d in POS[:4] else (400, 20000)) for d in POS]
    rows = app.WorkspaceSimulation().spatial(system(data), allow_reduction=True).quality
    assert rows[LW_PARTIAL].available
    for name in (HORIZONTAL, HORIZONTAL_DI, AVAILABLE_DI):
        assert not rows[name].available


def test_cached_correction_matches_centered_reduction() -> None:
    for common in (0, 1e300, -1e300, -inf):
        rows = partial([response(d, common if d in POS[:4] else -inf) for d in POS])
        for name in (HORIZONTAL_DI, AVAILABLE_DI):
            window, other = (q.curve.average for q in rows[name].dependencies)
            assert window and other
            fallback = _difference(
                replace(window, _correction=None), replace(other, _correction=None)
            )
            assert_array_equal(levels(rows[name]), fallback)
