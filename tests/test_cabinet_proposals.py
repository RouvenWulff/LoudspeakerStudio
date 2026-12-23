"""Independent construction checks in millimetres and litres."""

from dataclasses import replace
from decimal import Decimal
from math import pi, sqrt

import pytest
from test_enclosure_tuning import BOX, DIRECT, RECT, ROUND, TARGET

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import DriverDefinition, Project, ThieleSmallParameters
from loudspeakerstudio.models.enclosure import (
    Chamber,
    Connection,
    Enclosures,
    Principle,
    Role,
    VolumeDefinition,
    VolumeMode,
)
from loudspeakerstudio.models.ports import Port, Shape
from loudspeakerstudio.models.proposals import adopt, proposals
from loudspeakerstudio.models.specifications import Specifications


@pytest.mark.parametrize("litres", [5, 10, 20, 35, 50, 80, 120])
def test_three_constructions(litres: int) -> None:
    c = Chamber(
        "Example",
        cabinet=replace(
            BOX,
            front=0.022,
            rear=0.018,
            left=0.015,
            top=0.021,
            recess=0.03,
            bracing=0.00037,
            crossover=None,
        ),
        volume=VolumeDefinition(VolumeMode.NET, Decimal(litres) / 1000),
    )
    cases = proposals(c, Project())
    assert [p.name for p in cases] == ["Compact", "Floorstanding", "Low Profile"]
    for p in cases:
        assert (
            not p.error
            and p.resolved
            and p.result
            and p.result.geometry.outer
            and p.result.net
        )
        assert p.notes
        h, w, d = (a * 1000 for a in p.resolved)
        assert (h - 70) * (w - 34) * (d - 40) / 1e6 - 0.37 == pytest.approx(
            litres, abs=1e-10, rel=0
        )
        h, w, d = (a * 1000 for a in p.result.geometry.outer)
        assert all(abs(n - round(n)) < 1e-10 for n in (h, w, d))
        actual = (h - 70) * (w - 34) * (d - 40) / 1e6 - 0.37
        assert actual == pytest.approx(float(p.result.net) * 1000, abs=1e-10, rel=0)
        assert abs(actual - litres) <= litres * 0.005
        if p.name == "Floorstanding":
            assert h > w and h > d
        elif p.name == "Low Profile":
            assert w > h and w > d


@pytest.mark.parametrize("port", [ROUND, RECT])
@pytest.mark.parametrize("target", [False, True])
def test_independent_port_solution(port: Port, target: bool) -> None:
    if target:
        port = replace(port, mode=TARGET, target_hz=38)
    c = Chamber("Vented", Principle.REFLEX, port=port, cabinet=BOX, volume=DIRECT)
    if port.shape == Shape.ROUND:
        opening, outer, correction = pi * 30**2, pi * 32**2, 43.047
    else:
        opening, outer, correction = 2 * 45 * 40, 2 * 49 * 44, 34.34653668888095
    for p in proposals(c, Project()):
        assert not p.error and p.result and p.result.port and p.result.geometry.outer
        h, w, d = (a * 1000 for a in p.result.geometry.outer)
        gross = (h - 38) * (w - 38) * (d - 38)

        def reference(length: float) -> float:
            air = gross - outer * (length - 19)
            return 343200 / (2 * pi) * sqrt(opening / (air * (length + correction)))

        length = 160.0
        if target:
            lo, hi = 20.0, 500.0
            assert reference(lo) > 38 > reference(hi)
            for _ in range(60):
                mid = (lo + hi) / 2
                if reference(mid) > 38:
                    lo = mid
                else:
                    hi = mid
            length = lo
        net = (gross - outer * (length - 19)) / 1e6
        assert p.result.port.physical_m and p.result.net
        assert float(p.result.port.physical_m) * 1000 == pytest.approx(
            length, abs=1e-9, rel=0
        )
        assert float(p.result.net) * 1000 == pytest.approx(net, abs=1e-10, rel=0)
        assert p.frequency == pytest.approx(reference(length), abs=1e-10, rel=0)
        assert abs(net - 35) <= 35 * 0.005
        assert d - 38 >= length - 19 + (60 if port.shape == Shape.ROUND else 45)


def test_multiple_drivers_radiators_and_overrides() -> None:
    s = ProjectSession()
    uid = s.add_from_library(
        DriverDefinition(
            specifications=Specifications(
                diameter_m=0.12, depth_m=0.07, displacement_m3=0.0004
            )
        )
    )
    pr = s.add_from_library(
        DriverDefinition(
            classification="Passive Radiator",
            specifications=Specifications(
                diameter_m=0.13, depth_m=0.03, displacement_m3=0.0003
            ),
            thiele_small=ThieleSmallParameters(
                sd_m2=0.01, mms_kg=0.04, cms_m_per_n=0.001
            ),
        )
    )
    designs = (
        Enclosures()
        .add_variant()
        .assign(uid, Role.DRIVER)
        .quantity(2)
        .connect(Connection.SERIES)
        .configure(Principle.PASSIVE)
        .assign(pr, Role.RADIATOR)
        .radiator_quantity(pr, 2)
        .set_cabinet(BOX)
        .set_volume(DIRECT)
    )
    c = designs.chamber
    assert c
    a, b, x, y = c.instances
    c = replace(
        c,
        instances=(
            replace(a, displacement_m3=0.00025),
            b,
            replace(x, added_kg=0.01),
            replace(y, added_kg=0.02, displacement_m3=0.0001),
        ),
    )
    # Load legacy independent masses directly. New tuning edits cannot create them.
    variant = designs.variant
    assert variant
    historic = replace(designs, variants=(replace(variant, chambers=(c,)),))
    s.edit_enclosure(historic, "Example")
    before = s.project
    for p in proposals(c, before):
        assert not p.error and p.result and p.result.geometry.outer and p.result.net
        h, w, d = (a * 1000 for a in p.result.geometry.outer)
        expected = (h - 38) * (w - 38) * (d - 38) / 1e6 - 0.25 - 0.4 - 0.3 - 0.1
        assert float(p.result.net) * 1000 == pytest.approx(expected, abs=1e-10, rel=0)
        assert (w if p.name == "Low Profile" else h) >= 38 + 2 * 130 + 24
        adopted = adopt(before, p)
        assert adopted.selected == designs.selected and adopted.chamber
        assert replace(adopted.chamber, cabinet=c.cabinet, volume=c.volume) == c
        assert adopted.chamber.volume_mode == VolumeMode.DIMENSIONS
        assert s.project is before


def test_incomplete_impossible_and_extremes() -> None:
    s = ProjectSession()
    uid = s.add_driver()
    designs = (
        Enclosures()
        .add_variant()
        .assign(uid, Role.DRIVER)
        .set_cabinet(BOX)
        .set_volume(DIRECT)
    )
    c = designs.chamber
    assert c
    s.edit_enclosure(designs, "Draft")
    items = proposals(c, s.project)
    assert all(not p.error and p.notes for p in items)
    s.edit_driver_field(uid, "diameter_m", "600")
    s.edit_driver_field(uid, "depth_m", "500")
    assert all(p.error for p in proposals(c, s.project))
    with pytest.raises(ValueError):
        adopt(s.project, items[0])
    for size in ("1e-12", "1e20"):
        extreme = replace(c, volume=VolumeDefinition(VolumeMode.NET, Decimal(size)))
        assert all(p.error for p in proposals(extreme, s.project))
    missing = replace(c, cabinet=replace(BOX, thickness=None))
    assert all("thickness" in p.error for p in proposals(missing, s.project))
    invalid = replace(c, principle=Principle.REFLEX, port=replace(ROUND, length_m=0.01))
    assert all(p.error for p in proposals(invalid, s.project))
    large = replace(c, volume=VolumeDefinition(VolumeMode.NET, Decimal("10")))
    assert all(not p.error for p in proposals(large, s.project))
