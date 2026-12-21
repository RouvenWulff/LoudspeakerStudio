"""Analytical and independent acoustic-circuit references for chamber tuning."""

from dataclasses import replace
from decimal import Decimal
from math import pi, sqrt
from pathlib import Path
from uuid import uuid4

import pytest

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import DriverDefinition, Project, ThieleSmallParameters
from loudspeakerstudio.models.cabinet import Cabinet
from loudspeakerstudio.models.enclosure import (
    Chamber,
    Enclosures,
    Instance,
    Principle,
    Role,
    VolumeDefinition,
    VolumeMode,
)
from loudspeakerstudio.models.ports import Ends, Port, Shape, TuningMode
from loudspeakerstudio.models.tuning import radiator_result, switch_tuning
from loudspeakerstudio.models.volume import (
    VolumeIssue,
    balance,
    effective_volume,
    resolve_port,
)
from loudspeakerstudio.persistence._archive import PersistenceError
from loudspeakerstudio.persistence._enclosure import (
    decode_enclosures,
    encode_enclosures,
)

BOX = Cabinet(
    height=0.538,
    width=0.288,
    depth=0.318,
    thickness=0.019,
    bracing=0,
    additional=0,
    crossover=0,
)
DIRECT = VolumeDefinition(VolumeMode.NET, Decimal(".035"))
ROUND = Port(diameter_m=0.06, length_m=0.16, wall_m=0.002)
RECT = replace(ROUND, shape=Shape.RECT, width_m=0.045, height_m=0.04, count=2)
TARGET = TuningMode.TARGET
FIXED = TuningMode.FIXED
P = Project()
TOL = 2e-12


@pytest.mark.parametrize(
    ("ends", "correction", "frequency"),
    [
        (Ends.FREE, 0.036798, 34.99606701111007),
        (Ends.MIXED, 0.043047, 34.45333691688905),
        (Ends.BAFFLED, 0.049296, 33.93509861246901),
        (Ends.MANUAL, 0.043047, 34.45333691688905),
    ],
)
def test_end_conditions(ends: Ends, correction: float, frequency: float) -> None:
    port = replace(ROUND, ends=ends, correction_m=0.043047)
    c = Chamber("Reflex", Principle.REFLEX, port=port, cabinet=BOX, volume=DIRECT)
    r = resolve_port(c, P)
    assert r.correction_m == Decimal(str(correction))
    assert r.effective_m == Decimal(".16") + r.correction_m
    assert r.inside_m == Decimal(".141")
    assert float(r.displacement_m3 or 0) == pytest.approx(
        0.0004535957136959087, rel=TOL, abs=0
    )
    assert r.fb_hz == pytest.approx(frequency, rel=TOL, abs=0)
    assert effective_volume(c, P).net_m3 == DIRECT.manual_m3
    inverse = switch_tuning(c, P, TARGET)
    changed = replace(inverse, volume=VolumeDefinition(VolumeMode.NET, Decimal(".07")))
    r2 = resolve_port(changed, P)
    assert (
        r2.fb_hz == r.fb_hz
        and r2.physical_m
        and r.physical_m
        and r2.physical_m < r.physical_m
    )
    assert (
        resolve_port(
            replace(c, cabinet=Cabinet(), port=replace(port, wall_m=None)), P
        ).fb_hz
        == r.fb_hz
    )


@pytest.mark.parametrize(
    ("port", "a", "outer", "delta", "length", "net"),
    [
        (
            ROUND,
            pi * 0.03**2,
            pi * 0.032**2,
            0.043047,
            0.125517003144734,
            0.03465733577260862,
        ),
        (
            RECT,
            0.0036,
            0.004312,
            0.03434653668888095,
            0.1825446536540449,
            0.034294795453443765,
        ),
    ],
)
def test_coupled_independent(
    port: Port, a: float, outer: float, delta: float, length: float, net: float
) -> None:
    # Separate acoustic inertance and compliance, with a bracketed numerical root.
    def reference(trial: float) -> float:
        compliance = (0.035 - (trial - 0.019) * outer) / (1.204 * 343.2**2)
        mass = 1.204 * (trial + delta) / a
        return 1 / (2 * pi * sqrt(mass * compliance))

    low, high = 0.02, 1.0
    assert reference(low) > 38 > reference(high)
    for _ in range(60):
        midpoint = (low + high) / 2
        if reference(midpoint) > 38:
            low = midpoint
        else:
            high = midpoint
    assert low == pytest.approx(length, abs=1e-12)
    c = Chamber(
        "Box",
        Principle.REFLEX,
        cabinet=BOX,
        port=replace(port, mode=TARGET, target_hz=38),
    )
    b = balance(c, P)
    assert b.port and b.port.fb_hz == pytest.approx(38, abs=1e-11)
    assert float(b.port.physical_m or 0) == pytest.approx(length, abs=1e-12)
    assert float(b.port.area_m2 or 0) == pytest.approx(a, rel=TOL, abs=0)
    assert float(b.net or 0) == pytest.approx(net, rel=TOL, abs=0)
    assert effective_volume(c, P).net_m3 == b.net == b.port.net_m3
    fixed = switch_tuning(c, P, FIXED)
    assert resolve_port(fixed, P).fb_hz == pytest.approx(38, rel=TOL)
    resized = replace(c, cabinet=replace(BOX, depth=0.4))
    change = resolve_port(resized, P)
    assert change.fb_hz == 38 and change.physical_m != b.port.physical_m
    assert resolve_port(replace(fixed, cabinet=resized.cabinet), P).fb_hz != 38
    for _ in range(60):
        fixed = switch_tuning(switch_tuning(fixed, P, TARGET), P, FIXED)
    assert fixed == switch_tuning(c, P, FIXED)


def test_port_limits() -> None:
    c = Chamber("Box", Principle.REFLEX, cabinet=BOX, port=ROUND)
    for port in (
        replace(ROUND, length_m=0.01),
        replace(ROUND, length_m=20),
        replace(ROUND, mode=TARGET, target_hz=2),
        replace(ROUND, mode=TARGET, target_hz=200),
    ):
        broken = replace(c, port=port)
        assert not effective_volume(broken, P).valid
        assert resolve_port(broken, P).error and resolve_port(broken, P).fb_hz is None
    short = replace(c, port=replace(ROUND, length_m=0.019))
    assert resolve_port(short, P).displacement_m3 == 0
    assert resolve_port(replace(c, port=replace(ROUND, length_m=0.4)), P).warnings
    extreme = replace(c, port=replace(RECT, width_m=0.2, height_m=0.003))
    assert "slots" in resolve_port(extreme, P).warnings[0]
    long = replace(c, port=replace(ROUND, length_m=7))
    with pytest.raises(ValueError, match="branch"):
        switch_tuning(long, P, TARGET)
    incomplete = replace(c, cabinet=replace(BOX, bracing=None))
    b = balance(incomplete, P)
    assert (
        b.remaining
        and b.remaining < Decimal(".035")
        and b.net == b.remaining == balance(c, P).net
    )
    assert VolumeIssue.ADDITIONAL_DISPLACEMENT in b.issues
    assert resolve_port(incomplete, P).fb_hz == resolve_port(c, P).fb_hz is not None
    assert (
        resolve_port(replace(c, port=replace(ROUND, ends=Ends.MANUAL)), P).fb_hz is None
    )


@pytest.mark.parametrize("count", [0, -1, 1000001])
def test_bad_count(count: int) -> None:
    with pytest.raises(ValueError):
        Port(count=count)


@pytest.mark.parametrize("v", [-0.01, float("nan"), float("inf")])
def test_bad_input(v: float) -> None:
    with pytest.raises(ValueError):
        Port(length_m=v)
    with pytest.raises(ValueError):
        Instance(uuid4(), Role.RADIATOR, added_kg=v)


def passive(n: int) -> tuple[Chamber, Project]:
    s = ProjectSession()
    uid = s.add_from_library(
        DriverDefinition(
            model="PR",
            classification="Passive Radiator",
            thiele_small=ThieleSmallParameters(
                mms_kg=0.04, cms_m_per_n=0.001, sd_m2=0.015
            ),
        )
    )
    return Chamber(
        "PR",
        Principle.PASSIVE,
        tuple(Instance(uid, Role.RADIATOR, added_kg=0.02) for _ in range(n)),
        volume=DIRECT,
    ), s.project


@pytest.mark.parametrize(
    ("n", "expected"), [(1, 28.408640920285347), (2, 34.52434154861872)]
)
def test_radiator_reference(n: int, expected: float) -> None:
    c, p = passive(n)
    data = radiator_result(c, p)
    assert data.fb_hz == pytest.approx(expected, rel=TOL)
    # Independent acoustic compliance form, mechanical branches in parallel.
    cm = 0.001 * 0.015**2 * n
    cb = 0.035 / (1.204 * 343.2**2)
    inertance = 0.06 / (0.015**2 * n)
    assert sqrt((1 / cm + 1 / cb) / inertance) / (2 * pi) == pytest.approx(
        expected, rel=TOL
    )
    target = replace(c, radiator_mode=TARGET, radiator_target_hz=expected)
    result = radiator_result(target, p)
    assert all(r.added_kg == pytest.approx(0.02, rel=TOL) for r in result.rows)
    assert all(r.total_kg == pytest.approx(0.06, rel=TOL) for r in result.rows)
    for mass in (0.0, 0.02):
        original = replace(
            c, instances=tuple(replace(i, added_kg=mass) for i in c.instances)
        )
        current = original
        for _ in range(40):
            inverse = switch_tuning(current, p, TARGET)
            assert not radiator_result(inverse, p).error
            current = switch_tuning(inverse, p, FIXED)
        assert current.instances == original.instances
    impossible = radiator_result(replace(target, radiator_target_hz=100), p)
    assert "negative" in impossible.error and impossible.fb_hz is None
    assert all(row.added_kg is None for row in impossible.rows)
    assert c.instances[0].added_kg == 0.02


def test_independent_masses_and_incomplete_data() -> None:
    c, p = passive(2)
    a, b = c.instances
    c = replace(c, instances=(a, replace(b, added_kg=0.01)))
    result = radiator_result(c, p)
    assert not result.can_target and result.fb_hz is None
    assert len(result.modes_hz) == 2
    # Generalized 2x2 characteristic determinant in mechanical coordinates.
    k = 1.204 * 343.2**2 * 0.015**2 / 0.035
    for f in result.modes_hz:
        z = (2 * pi * f) ** 2
        assert abs((1000 + k - 0.06 * z) * (1000 + k - 0.05 * z) - k * k) < 1e-7
    with pytest.raises(ValueError):
        switch_tuning(c, p, TARGET)
    assert radiator_result(replace(c, instances=(replace(a, added_kg=None),)), p).error
    s = ProjectSession()
    uid = s.add_from_library(DriverDefinition(classification="Passive Radiator"))
    missing = replace(c, instances=(Instance(uid, Role.RADIATOR),))
    res = radiator_result(missing, s.project)
    assert "Mms" in res.error and res.rows[0].total_kg is None


def test_persistence_and_legacy(tmp_path: Path) -> None:
    s = ProjectSession()
    uid = s.add_from_library(DriverDefinition(classification="Passive Radiator"))
    designs = (
        Enclosures()
        .add_variant()
        .configure(Principle.PASSIVE)
        .assign(uid, Role.RADIATOR)
    )
    c = designs.chamber
    assert c
    tuned = replace(
        c,
        port=RECT,
        radiator_mode=TARGET,
        radiator_target_hz=27.5,
        instances=(replace(c.instances[0], added_kg=0.03),),
    )
    designs = designs.set_tuning(tuned).configure(Principle.CLOSED)
    s.edit_enclosure(designs, "Set tuning")
    s.save(tmp_path / "a.lss")
    copy = (
        designs.add_variant(duplicate=True)
        .add_chamber(duplicate=True)
        .configure(Principle.REFLEX)
    )
    s.edit_enclosure(copy, "Copy")
    s.save(tmp_path / "b.lss")
    s.open_project(tmp_path / "a.lss")
    assert s.project.enclosures == designs
    s.open_project(tmp_path / "b.lss")
    assert s.project.enclosures == copy and copy.chamber
    assert copy.chamber.instances[0].id != tuned.instances[0].id
    assert copy.chamber.port == RECT and copy.chamber.instances[0].added_kg == 0.03
    raw = encode_enclosures(designs)
    item = raw["variants"][0]["chambers"][0]
    del item["tuning"], item["instances"][0]["added_kg"]
    legacy = decode_enclosures(raw).chamber
    assert legacy and legacy.port == Port() and legacy.instances[0].added_kg == 0


@pytest.mark.parametrize(
    ("key", "bad"),
    [
        ("count", True),
        ("count", 1.5),
        ("mode", "unknown"),
        ("wall_m", -1),
        ("diameter_m", 0),
        ("shape", "other"),
        ("length_m", "12"),
    ],
)
def test_tuning_schema(key: str, bad: object) -> None:
    raw = encode_enclosures(Enclosures().add_variant())
    raw["variants"][0]["chambers"][0]["tuning"]["port"][key] = bad
    with pytest.raises((ValueError, PersistenceError)):
        decode_enclosures(raw)
