"""Independent derivatives, finite-band limits and real crossover contributions."""

from dataclasses import replace

import numpy as np
import pytest
from numpy.testing import assert_allclose, assert_array_equal
from test_live_spatial import AX, H, sample, system

from loudspeakerstudio.application.delay import inputs
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import (
    AcousticMeasurement,
    DriverSimulationSettings,
    Polarity,
)
from loudspeakerstudio.simulation import AcousticReference
from loudspeakerstudio.simulation.group_delay import group_delay
from loudspeakerstudio.simulation.minimum_phase import (
    excess_delay,
    minimum_delay,
    minimum_phase,
)
from loudspeakerstudio.simulation.quality import BinState

F = np.geomspace(1.0, 1e6, 1915)
AUDIO = np.geomspace(20.0, 20000.0, 958)
MID = (F >= 100) & (F <= 5000)
W0 = 2 * np.pi * 1000


@pytest.mark.parametrize("gain", [1.0, -1.0, 2.3 * np.exp(1j * 0.7), 1e-12j])
@pytest.mark.parametrize("offset", [0.0, -0.0008, 0.0015])
def test_gain_polarity_and_delay(gain: complex, offset: float) -> None:
    f = np.sort(np.r_[AUDIO, [57.5, 643.2, 11004.0]])
    h = gain * np.exp(-2j * np.pi * f * offset)
    gd = group_delay(f, h)
    ref = minimum_phase(f, np.full_like(f, abs(gain)))
    md = minimum_delay(f, ref)
    assert_array_equal(ref.phase_rad, 0)
    assert_allclose(gd.seconds[1:-1], offset, atol=1e-9, rtol=0)
    assert_array_equal(md.seconds[1:-1], 0)
    assert_allclose(excess_delay(gd, md).seconds[1:-1], offset, atol=1e-9, rtol=0)
    assert gd.bin_state(0) == BinState.UNAVAILABLE


@pytest.mark.parametrize("order", [1, 2])
@pytest.mark.parametrize("high", [False, True])
def test_poles_and_zeros(order: int, high: bool) -> None:
    z = 1j * F / 1000
    h = ((z if high else 1) / (1 + z)) ** order
    analytic = order / W0 / (1 + abs(z) ** 2)
    gd = group_delay(F, np.asarray(h, dtype=np.complex128))
    md = minimum_delay(F, minimum_phase(F, np.abs(h)))
    assert_allclose(gd.seconds[MID], analytic[MID], atol=1e-7, rtol=0)
    assert_allclose(md.seconds[MID], analytic[MID], atol=order * 1e-7, rtol=0)
    assert md.reduced[1] and md.reduced[-2]


@pytest.mark.parametrize("order", [1, 2, 3])
@pytest.mark.parametrize("combined", [False, True])
def test_all_pass_and_independent_excess_phase(order: int, combined: bool) -> None:
    f = AUDIO
    w = 2 * np.pi * f
    z = 1j * f / 1000
    h = ((1 - z) / (1 + z)) ** order
    propagation = 0.0004 if combined else 0
    if combined:
        h *= np.exp(-1j * w * propagation) / (1 + z) ** 2
    analytic = (2 * order + 2 * int(combined)) / W0 / (1 + abs(z) ** 2) + propagation
    gd = group_delay(f, h)
    reconstructed = minimum_phase(f, np.abs(h))
    md = minimum_delay(f, reconstructed)
    excess = excess_delay(gd, md)
    independent = -np.gradient(
        np.unwrap(np.angle(h * np.exp(-1j * reconstructed.phase_rad))), w
    )
    interior = (f >= 100) & (f <= 5000)
    assert_allclose(gd.seconds[interior], analytic[interior], atol=1e-7, rtol=0)
    assert_allclose(excess.seconds[interior], independent[interior], atol=1e-9, rtol=0)
    expected = 2 * order / W0 / (1 + abs(z) ** 2) + propagation
    assert_allclose(excess.seconds[interior], expected[interior], atol=2e-6, rtol=0)
    assert_array_equal(excess.reduced, md.reduced | gd.reduced)


def test_complex_poles_and_right_half_plane_zero() -> None:
    x = F / 1000
    b = np.sqrt(2.0)
    section = 1 / (1 + 1j * b * x - x * x)
    h = (1 - 1j * x) * section
    tau = b * (1 + x * x) / ((1 - x * x) ** 2 + (b * x) ** 2) / W0
    zero = 1 / (1 + x * x) / W0
    gd = group_delay(F, np.asarray(h, dtype=np.complex128))
    md = minimum_delay(F, minimum_phase(F, np.abs(h)))
    assert_allclose(gd.seconds[MID], (tau + zero)[MID], atol=1e-7, rtol=0)
    assert_allclose(md.seconds[MID], (tau - zero)[MID], atol=2e-7, rtol=0)
    allpass = section / section.conj()
    assert_allclose(
        group_delay(F, allpass).seconds[MID], 2 * tau[MID], atol=2e-7, rtol=0
    )


def test_missing_samples_gaps_and_ambiguous_rotations() -> None:
    f = np.r_[np.arange(20.0, 60.0), np.arange(600.0, 700.0)]
    h = np.ones(f.shape, dtype=complex)
    h[12] = 0
    h[22] = np.nan
    gd = group_delay(f, h)
    md = minimum_delay(f, minimum_phase(f, np.abs(h)))
    for i in [0, 11, 12, 13, 22, 39, 40, -1]:
        assert np.isnan(gd.seconds[i]) and np.isnan(md.seconds[i])
    assert np.isfinite(md.seconds[41])
    assert np.isnan(group_delay(f[:2], h[:2]).seconds).all()
    with pytest.raises(ValueError):
        group_delay(f[::-1], h)
    with pytest.raises(ValueError):
        excess_delay(group_delay(f + 1, h), md)
    turn = group_delay(f[:20], np.array([1.0, -1.0] * 10, dtype=complex))
    assert np.isnan(turn.seconds).all()
    # Complex samples alone cannot distinguish delays separated by 1/df.
    u = np.arange(100.0, 3000.0, 100)
    wrapped = np.exp(-2j * np.pi * u * 0.012)
    unwrapped = group_delay(u, wrapped, known_delay_s=0.012)
    assert_allclose(unwrapped.seconds[1:-1], 0.012, atol=1e-9, rtol=0)
    assert "half a turn" in group_delay(u, wrapped).notes[0]
    folded = group_delay(AUDIO, np.exp(-2j * np.pi * AUDIO * 0.01))
    assert np.isnan(folded.seconds[-10:]).all()


@pytest.mark.parametrize("count", [121, 958])
def test_bandwidth_noise_and_truncated_impulse(count: int) -> None:
    f = np.geomspace(20, 20000, count)
    h = (1 + 1j * f / 1000) ** -2
    before = h.copy()
    ref = minimum_phase(f, np.abs(h))
    md = minimum_delay(f, ref)
    interior = (f >= 100) & (f <= 5000)
    exact = 2 / W0 / (1 + (f / 1000) ** 2)
    assert_allclose(md.seconds[interior], exact[interior], atol=2e-6, rtol=0)
    assert max(abs(ref.flat_rad - ref.phase_rad)) > 0.01
    noise = np.random.default_rng(42).normal(0, 0.002, count)
    noisy = group_delay(f, np.asarray(h * np.exp(1j * noise), dtype=np.complex128))
    assert np.nanstd(noisy.seconds - exact) > 1e-6
    # Gate a two-tap impulse before the echo.
    echo = 1 + 0.8 * np.exp(-2j * np.pi * f * 0.0003)
    gated = minimum_phase(f, np.ones_like(f))
    assert np.max(abs(minimum_phase(f, abs(echo)).phase_rad - gated.phase_rad)) > 0.1
    assert_array_equal(h, before)


@pytest.mark.parametrize("ways", [2, 3, 4])
def test_system_from_final_pressure(ways: int) -> None:
    p = system(*[[sample(AX, count=121)] for _ in range(ways)], filtered=True)
    s = ProjectSession(p)
    r = s.simulation.refresh(p)
    data = inputs(p, r)
    summed = data[None]
    f = summed.hz
    w = 2 * np.pi * f
    paths = []
    for i in range(ways):
        if i % 2 == 0:
            h = 8 / (8.5 + 1j * w * 0.001 / (i + 1))
        else:
            h = 8 / (8.2 + 1 / (1j * w * 10e-6 * (i + 1)))
        paths.append(h)
    expected = sum(paths, np.zeros(f.shape, dtype=complex))
    assert_allclose(summed.values, expected, rtol=2e-12, atol=2e-12)
    tau = -np.gradient(np.unwrap(np.angle(expected)), w)
    assert_allclose(summed.measured().seconds[1:-1], tau[1:-1], atol=1e-9, rtol=0)
    ref = minimum_delay(f, minimum_phase(f, np.abs(expected)))
    assert_allclose(summed.reconstructed().seconds, ref.seconds, atol=1e-9, rtol=0)
    individual = [v.measured().seconds for k, v in data.items() if k]
    assert len(individual) == ways
    assert np.nanmax(abs(np.mean(individual, axis=0) - tau)) > 1e-6


def test_single_magnitude_and_missing_multiway_phase() -> None:
    for count in (1, 2):
        p = system(*[[sample(AX, phase=None)] for _ in range(count)])
        data = inputs(p, ProjectSession(p).simulation.refresh(p))
        assert (None in data) == (count == 1)
        for series in data.values():
            assert np.isnan(series.measured().seconds).all()
            assert np.isfinite(series.reconstructed().seconds[1:-1]).all()


def test_offsets_distance_polarity_and_nulls() -> None:
    p = system([sample(AX)], [sample(AX)])
    p = p.set_polarity(
        p.active_version.version_id, p.drivers[0].driver_id, Polarity.INVERTED
    )
    for db in (0.0, -1e-10):
        q = p.set_driver_settings(
            p.drivers[0].driver_id, DriverSimulationSettings(level_adjustment_db=db)
        )
        source = inputs(q, ProjectSession(q).simulation.refresh(q))[None]
        assert np.isnan(source.measured().seconds).all()
        assert np.isnan(source.reconstructed().seconds).all()
    p = system([sample(AX)])
    for delay in (-0.001, 0.012):
        q = p.set_driver_settings(
            p.drivers[0].driver_id, DriverSimulationSettings(time_offset_s=delay)
        )
        d = inputs(q, ProjectSession(q).simulation.refresh(q))[None].measured()
        assert_allclose(d.seconds[1:-1], delay, atol=1e-9, rtol=0)
    unsupported = p.set_driver_settings(
        p.drivers[0].driver_id, DriverSimulationSettings(target_distance_m=2)
    )
    assert not inputs(
        unsupported, ProjectSession(unsupported).simulation.refresh(unsupported)
    )


def test_unwrapped_and_timing_evidence() -> None:
    f = np.linspace(20, 20000, 100)
    m = AcousticMeasurement(f, np.zeros_like(f), -360 * f * 0.01, plane=H, angle_deg=0)
    p = system([m])
    sim = ProjectSession(p).simulation
    sim.declare([m], AcousticReference(phase_mode="unwrapped"))
    r = sim.refresh(p)
    source = inputs(p, r)[None]
    assert_allclose(source.measured().seconds[1:-1], 0.01, atol=1e-9, rtol=0)
    assert r.acoustic
    bad = replace(
        r.acoustic,
        total=None,
        references={
            k: replace(ref, timing=None) for k, ref in r.acoustic.references.items()
        },
    )
    for s in inputs(p, replace(r, acoustic=bad)).values():
        assert np.isnan(s.measured().seconds).all()
        assert np.isfinite(s.reconstructed().seconds).any()


def test_active_paths_and_incomplete_edits() -> None:
    from test_acoustic import A, G
    from test_live_spatial import FRONT, edit, fixture

    from loudspeakerstudio.models import DriverElement

    p = fixture(2, FRONT[:7])
    parts = p.active_version.circuit.components
    pending = DriverElement(reference="D9", positive_node_id=A, negative_node_id=None)
    s = ProjectSession(p).simulation
    expected = inputs(p, s.refresh(p))[None]
    q = edit(p, *parts, pending)
    actual = inputs(q, s.refresh(q))
    assert len(actual) == 3 and "Active paths only." in actual[None].notes
    assert_array_equal(expected.measured().seconds, actual[None].measured().seconds)
    broken = edit(q, *parts, replace(pending, negative_node_id=G))
    assert not inputs(broken, s.refresh(broken))


def test_sparse_phase_evidence_before_resampling() -> None:
    f = np.geomspace(20, 20000, 25)
    phase = np.zeros_like(f)
    phase[10:] = 170
    m = AcousticMeasurement(f, np.zeros_like(f), phase, plane=H, angle_deg=0)
    p = system([m])
    data = inputs(p, ProjectSession(p).simulation.refresh(p))[None]
    bad = (data.hz > f[9]) & (data.hz < f[10])
    assert bad.any() and np.isnan(data.measured().seconds[bad]).all()
    assert data.reconstructed().reduced[bad].all()
    assert np.isfinite(data.measured().seconds[-2])


def test_nonuniform_slope_and_disconnected_fold() -> None:
    f = np.array([10.0, 11.0, 13.0, 14.0, 17.0, 19.0, 21.0])
    w = 2 * np.pi * f
    tau = -2e-5 * w
    h = np.exp(1j * 1e-5 * w**2)
    assert_allclose(group_delay(f, h).seconds[1:-1], tau[1:-1], atol=1e-9, rtol=0)
    phase = np.deg2rad([0.0, 155.0, 0.0, 155.0, 0.0, 0.0, 0.0])
    values = np.exp(1j * phase)
    values[3] = np.nan
    gd = group_delay(f, values)
    assert np.isnan(gd.seconds[:5]).all()
    assert gd.seconds[5] == 0


def test_noise_and_high_order_notch_do_not_leak_between_bands() -> None:
    f = AUDIO
    x = f / 1000
    h = np.asarray((1 - x * x) / (1 - x * x + 0.01j * x), dtype=np.complex128)
    h[400] = 0
    mag = np.asarray(abs(h), dtype=np.float64)
    before = minimum_phase(f, mag)
    noise = np.random.default_rng(42).normal(0, 0.01, 400)
    mag[:400] *= 10 ** (noise / 20)
    after = minimum_phase(f, mag)
    assert_array_equal(after.phase_rad[401:], before.phase_rad[401:])
    assert np.max(abs(after.phase_rad[:400] - before.phase_rad[:400])) > 0
    assert np.isnan(minimum_delay(f, after).seconds[399:402]).all()
    assert np.isnan(group_delay(f, h).seconds[399:402]).all()


def test_filtered_polarity_and_coherent_interference() -> None:
    p = system([sample(AX)], [sample(AX)], filtered=True)
    flipped = p.set_polarity(
        p.active_version.version_id, p.drivers[0].driver_id, Polarity.INVERTED
    )
    before = inputs(p, ProjectSession(p).simulation.refresh(p))
    after = inputs(flipped, ProjectSession(flipped).simulation.refresh(flipped))
    keys = {c.reference: c.component_id for c in p.active_version.circuit.components}
    for i, key in enumerate((keys["D0"], keys["D1"])):
        old, new = before[key], after[key]
        w = 2 * np.pi * old.hz
        h = 8 / (8.5 + 1j * w * 0.001) if i == 0 else 8 / (8.2 + 1 / (1j * w * 20e-6))
        assert_allclose(old.values, h, rtol=2e-12, atol=2e-12)
        assert_allclose(new.values, -h if i == 0 else h, rtol=2e-12, atol=2e-12)
        expected = -np.gradient(np.unwrap(np.angle(h)), w)
        for source in (old, new):
            assert_allclose(
                source.measured().seconds[1:-1], expected[1:-1], atol=1e-9, rtol=0
            )
    assert (
        np.nanmax(abs(before[None].measured().seconds - after[None].measured().seconds))
        > 1e-6
    )
