"""Independent boundary regressions for vented and passive-radiator designs."""

from dataclasses import replace
from decimal import Decimal
from math import inf, nextafter, pi, sqrt, tau

import numpy as np
import pytest

from loudspeakerstudio.application.box_alignment import aligned, port_advice
from loudspeakerstudio.models import DriverDefinition, Project, ProjectDriver
from loudspeakerstudio.models import ThieleSmallParameters as T
from loudspeakerstudio.models.cabinet import Cabinet
from loudspeakerstudio.models.enclosure import (
    Chamber,
    Instance,
    Principle,
    ReflexMode,
    Role,
    VolumeDefinition,
    VolumeMode,
)
from loudspeakerstudio.models.ports import Port, TuningMode
from loudspeakerstudio.models.specifications import Specifications
from loudspeakerstudio.models.tuning import radiator_result, switch_tuning
from loudspeakerstudio.models.volume import resolve_port
from loudspeakerstudio.simulation.bass_reflex import Vent
from loudspeakerstudio.simulation.closed_box import Drive, predict
from loudspeakerstudio.simulation.modes import Aperture, modes, pair_weight
from loudspeakerstudio.simulation.port_design import operating_point

MOTOR = T(
    mms_kg=0.032,
    cms_m_per_n=0.00062,
    rms_kg_per_s=1.52,
    bl_n_per_a=10.4,
    sd_m2=0.022,
    re_ohm=6.2,
    le_h=0.00061,
)
TARGET = TuningMode.TARGET
FIXED = TuningMode.FIXED
NET = VolumeDefinition(VolumeMode.NET, Decimal(".035"))


@pytest.mark.parametrize("stroke", [None, 0.0, 1e-6, 0.003])
def test_load_limit(stroke: float | None) -> None:
    motor = replace(MOTOR, xmax_m=stroke)
    driver = ProjectDriver(
        name="Motor",
        definition=DriverDefinition(
            model="Motor", thiele_small=motor, specifications=Specifications(rated_w=45)
        ),
    )
    c = Chamber(
        "BR", Principle.REFLEX, (Instance(driver.driver_id, Role.DRIVER),), volume=NET
    )
    project = Project().add_driver(driver)
    choice = port_advice(c, project)
    if stroke == 0:
        assert choice is None
        auto = replace(
            c,
            reflex_mode=ReflexMode.FLAT,
            port=replace(c.port, mode=TARGET, auto_size=True),
        )
        assert "Xmax" in aligned(auto, project).error
        return
    assert choice and choice.rating.rms > 0
    assert choice.rating.basis == ("Xmax" if stroke else "rated input")


@pytest.mark.parametrize("area", [None, 0.022])
@pytest.mark.parametrize("watts", [None, 45.0])
def test_zero_stroke_cannot_support_a_rating(
    area: float | None, watts: float | None
) -> None:
    motor = replace(MOTOR, xmax_m=0, sd_m2=area, vas_m3=0.04 if not area else None)
    with pytest.raises(ValueError, match="Xmax"):
        operating_point(motor, watts, 1, 1, 0.0, 0.04, Vent(38.0, pi * 0.032**2, 1))


@pytest.mark.parametrize("h,bore", [(12, 12), (12, 13), (19, 16), (30, 99)])
@pytest.mark.parametrize("whole", [False, True])
def test_flush_boundary(h: int, bore: int, whole: bool) -> None:
    box = Cabinet(
        width=(250 + 2 * h) / 1000,
        height=(500 + 2 * h) / 1000,
        depth=(280 + 2 * h) / 1000,
        thickness=h / 1000,
        bracing=0,
        additional=0,
        crossover=0,
    )
    p = Port(diameter_m=bore / 1000, wall_m=0.0, length_m=h / 1000, whole_mm=whole)
    c = Chamber("Flush", Principle.REFLEX, cabinet=box, port=p)
    project = Project()
    f = resolve_port(c, project).fb_hz
    # Inertance and compliance for a bore with zero internal displacement.
    inertance = 1.204 * (h + 1.4349 * bore / 2) / 1000 / (pi * (bore / 2000) ** 2)
    compliance = 0.035 / (1.204 * 343.2**2)
    assert f and f == pytest.approx(1 / (tau * sqrt(inertance * compliance)), rel=1e-14)
    inverse = switch_tuning(c, project, TARGET)
    result = resolve_port(inverse, project)
    assert result.fb_hz == f and result.inside_m == 0 and result.displacement_m3 == 0
    assert resolve_port(
        replace(c, port=replace(p, length_m=nextafter(h / 1000, 0))), project
    ).error
    if not whole:
        above = replace(inverse.port, target_hz=nextafter(f, inf))
        below = replace(inverse.port, target_hz=nextafter(f, 0))
        assert resolve_port(replace(c, port=above), project).error
        deeper = resolve_port(replace(c, port=below), project)
        assert deeper.inside_m and deeper.inside_m > 0
        stale = replace(c, port=replace(p, target_hz=above.target_hz))
        assert switch_tuning(stale, project, TARGET).port.target_hz == f


@pytest.mark.parametrize("turn", [False, True])
def test_repeated_root_at_ceiling(turn: bool) -> None:
    dims = (0.45, 0.15, 0.237) if turn else (0.15, 0.45, 0.237)
    a = Aperture((0.0, 0.0, 0.0), (0, 1, 2))
    b = replace(a, center=(dims[0], 0.0, 0.0))
    # Exactly 343.2/(2*0.15) Hz in both directions. Odd orders cancel
    # at opposite ends of one axis and reinforce at the same end.
    assert not [m for m in modes(dims, nextafter(1144.0, 0)) if m.hz > 1143.0]
    pair = [m for m in modes(dims, 1144.0) if m.hz > 1143.0]
    assert len(pair) == 2 and len({m.order for m in pair}) == 2
    for m in pair:
        assert m.hz == 1144.0
        assert pair_weight(dims, m, a, a) == 4
        assert pair_weight(dims, m, a, b) == pytest.approx(0.0, abs=1e-14)


@pytest.mark.parametrize("length", [nextafter(0.45, 0), nextafter(0.45, inf), 0.450001])
def test_distinct_roots_even_if_binary_frequencies_match(length: float) -> None:
    dims = (0.15, length, 0.237)
    a = Aperture((0.0, 0.0, 0.0), (0, 1, 2))
    pair = [m for m in modes(dims, 1145.0) if m.hz > 1143.0]
    assert len(pair) == 2
    assert all(pair_weight(dims, m, a, a) == 2 for m in pair)


def radiators(second: float = 0.021) -> tuple[Chamber, Project]:
    project = Project()
    units = []
    for i, (mass, compliance) in enumerate(((0.020, 0.0021), (second, 0.0020))):
        driver = ProjectDriver(
            name=f"PR{i}",
            definition=DriverDefinition(
                model=f"PR{i}",
                classification="Passive Radiator",
                thiele_small=T(mms_kg=mass, cms_m_per_n=compliance, sd_m2=0.015),
            ),
        )
        project = project.add_driver(driver)
        units.append(Instance(driver.driver_id, Role.RADIATOR, added_kg=0))
    return Chamber("PR", Principle.PASSIVE, tuple(units), volume=NET), project


@pytest.mark.parametrize(
    "mass", [0.021, nextafter(0.021, 0), nextafter(0.021, inf), 0.021001]
)
def test_pressure_modes(mass: float) -> None:
    c, project = radiators(mass)
    # Independent generalized eigensystem in physical displacement coordinates.
    from scipy.linalg import eigh  # type: ignore[import-untyped]

    areas = np.array([0.015, 0.015])
    springs = np.diag([1 / 0.0021, 1 / 0.0020]) + 1.204 * 343.2**2 / 0.035 * np.outer(
        areas, areas
    )
    values, vectors = eigh(springs, np.diag([0.020, mass]))
    hz = np.sqrt(values) / tau
    if mass == 0.021:
        assert abs(areas @ vectors[:, 0]) < 1e-15 and abs(areas @ vectors[:, 1]) > 0.1
        hz = hz[1:]
    for units in (c.instances, c.instances[::-1]):
        result = radiator_result(replace(c, instances=units), project)
        assert not result.can_target
        assert (result.fb_hz is not None) == (mass == 0.021)
        np.testing.assert_allclose(result.modes_hz, hz, atol=1e-12, rtol=0)


def test_zero_added_mass_after_volume_change() -> None:
    c, p = radiators()
    c = replace(c, instances=c.instances[:1])
    smaller = replace(c, volume=replace(NET, manual_m3=Decimal(".034999999999995")))
    old = switch_tuning(smaller, p, TARGET)
    fixed = replace(switch_tuning(old, p, FIXED), volume=NET)
    current = switch_tuning(fixed, p, TARGET)
    f = radiator_result(c, p).fb_hz
    assert f and f == pytest.approx(
        sqrt((1 / 0.0021 + 1.204 * 343.2**2 * 0.015**2 / 0.035) / 0.020) / tau,
        rel=1e-14,
    )
    assert current.radiator_target_hz == f and old.radiator_target_hz != f
    assert radiator_result(current, p).rows[0].added_kg == 0
    for target in (nextafter(f, inf), f + 1e-6):
        assert (
            "negative"
            in radiator_result(replace(current, radiator_target_hz=target), p).error
        )
    below = radiator_result(replace(current, radiator_target_hz=nextafter(f, 0)), p)
    assert "below the supported range" in below.error
    low = radiator_result(replace(current, radiator_target_hz=f - 1e-6), p)
    assert low.rows[0].added_kg and low.rows[0].added_kg > 0


@pytest.mark.parametrize("n", [1.0, 1.0 - 1e-14, 1.0 - 1e-6, 1.0 + 1e-6])
def test_ideal_inductive_limit(n: float) -> None:
    def magnitude(f: float) -> float:
        s = 1j * tau * f
        return abs(
            6.2
            + 2.3 * (s / (tau * 1000)) ** n
            + 10.4**2 / (1.52 + s * 0.032 + 1 / (s * 0.00062))
        )

    a, b = magnitude(1000), magnitude(10000)
    for z in (nextafter(b, 0), b, nextafter(b, inf)):
        t = replace(MOTOR, le_h=None, z1k_ohm=a, z10k_ohm=z)
        r = predict(t, Drive(0.041))
        assert r.coil and r.spectrum
        if n > 1:
            assert r.coil.model == "Re only" and "unused" in r.coil.note
        else:
            assert r.coil.model == "Leach"
            assert r.coil.exponent == pytest.approx(n, abs=5e-15)
            assert r.coil.amplitude == pytest.approx(2.3, rel=1e-13)
            if n == 1:
                assert r.coil.exponent == 1 and "inductive" in r.coil.note
                reference = predict(
                    replace(MOTOR, le_h=2.3 / (tau * 1000)), Drive(0.041)
                )
                assert reference.spectrum
                np.testing.assert_allclose(
                    r.spectrum.impedance,
                    reference.spectrum.impedance,
                    atol=1e-12,
                    rtol=1e-12,
                )


@pytest.mark.parametrize("steps", [-1, 0, 1, 4])
def test_unresolved_inductance_preserves_explicit_le(steps: int) -> None:
    from math import ulp

    from loudspeakerstudio.simulation.voice_coil import select_coil

    def anchor(f: float) -> float:
        ratio = f / 40
        motor = abs(6 + 6 / 0.4 / (1 / 5 + 1j * (ratio - 1 / ratio)))
        return motor + steps * ulp(motor)

    t = T(
        fs_hz=40, re_ohm=6, qms=5, qes=0.4, z1k_ohm=anchor(1000), z10k_ohm=anchor(10000)
    )
    r = select_coil(t)
    assert r.model == "Re only" and "unused" in r.note
    explicit = select_coil(replace(t, le_h=0.00055))
    assert explicit.model == "Re + Le" and "unused" in explicit.note
    assert explicit.amplitude == pytest.approx(0.00055 * tau * 1000, rel=1e-14)


@pytest.mark.parametrize(("length", "hz"), [(0.176, 975.0), (0.104, 1650.0)])
def test_equal_rounding_at_boundary(length: float, hz: float) -> None:
    dims = (length, length, 0.15)
    orders = {(1, 0, 0), (0, 1, 0)}
    assert not orders.intersection(m.order for m in modes(dims, nextafter(hz, 0)))
    assert {m.order for m in modes(dims, hz) if m.hz == hz} == orders
    assert {m.order for m in modes(dims, hz + 10) if m.hz == hz} == orders


def test_stale_target_at_minimum_positive_mass() -> None:
    c, p = radiators()
    c = replace(c, instances=(replace(c.instances[0], added_kg=1e-15),))
    f = radiator_result(c, p).fb_hz
    assert f
    c = replace(c, radiator_target_hz=f * (1 + 5e-14))
    target = switch_tuning(c, p, TARGET)
    result = radiator_result(target, p)
    assert result.fb_hz == f and result.rows[0].added_kg == 1e-15
