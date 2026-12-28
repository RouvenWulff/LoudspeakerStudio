"""Mechanical constraints on the nominal port calculation."""

from dataclasses import replace
from decimal import Decimal
from math import pi, sqrt, tau
from pathlib import Path

import pytest
from pytestqt.qtbot import QtBot
from test_enclosure_limits import MOTOR

from loudspeakerstudio.application.construction import components
from loudspeakerstudio.application.enclosure_response import response
from loudspeakerstudio.application.extension import TerminalResponses
from loudspeakerstudio.application.rooms import geometry_check, geometry_error
from loudspeakerstudio.models import DriverDefinition, Project, ProjectDriver
from loudspeakerstudio.models.braces import Brace, Cutout
from loudspeakerstudio.models.cabinet import Cabinet
from loudspeakerstudio.models.circuits import BassExtension
from loudspeakerstudio.models.enclosure import (
    Chamber,
    Enclosures,
    Instance,
    Mount,
    Principle,
    Role,
    Variant,
    VolumeDefinition,
    VolumeMode,
)
from loudspeakerstudio.models.mounting import check_part
from loudspeakerstudio.models.ports import Port, TuningMode
from loudspeakerstudio.models.specifications import Specifications
from loudspeakerstudio.models.tuning import switch_tuning
from loudspeakerstudio.models.volume import balance, resolve_port

BOX = Cabinet(
    width=0.32,
    height=0.63,
    depth=0.34,
    thickness=0.02,
    recess=0.01,
    front=0.04,
    rear=0.016,
    bracing=0.0006,
    crossover=0.0002,
    additional=0.0001,
)


def dual(length: float, rear_x: int = 190) -> tuple[Project, Variant, Chamber]:
    d = ProjectDriver(
        name="Motor",
        definition=DriverDefinition(
            model="Motor",
            thiele_small=MOTOR,
            specifications=Specifications(
                displacement_m3=0.0007, cutout_m=0.111, depth_m=0.095, diameter_m=0.15
            ),
        ),
    )
    i = Instance(d.driver_id, Role.DRIVER, displacement_m3=0.0008)
    c = Chamber(
        "Dual",
        Principle.REFLEX,
        (i,),
        cabinet=BOX,
        port=Port(count=2, diameter_m=0.054, length_m=length, wall_m=0.002),
    )
    v = Variant(
        "Dual",
        (c,),
        c.id,
        mounts=(
            Mount(i.id, "front", 160, 135),
            Mount(c.openings[0], "front", 130, 370),
            Mount(c.openings[1], "rear", rear_x, 370),
        ),
    )
    return replace(Project().add_driver(d), enclosures=Enclosures((v,), v.id)), v, c


@pytest.mark.parametrize("length", [0.032, 0.04, 0.08, 0.315])
def test_mixed_wall_thickness(length: float) -> None:
    p, v, c = dual(length)
    parts = components(p, v, BOX)
    conflicts = [check_part(BOX, item, parts).collisions for item in parts]
    b = balance(c, p)
    assert b.port
    out = response(p, c, b.net, 2.83)
    if length in (0.032, 0.315):
        assert geometry_error(p, c)
        assert out.message and out.prediction is None
        if length == 0.032:
            assert b.net is None and b.port.impossible and not b.port.fb_hz
            assert conflicts[1]
        else:
            assert conflicts[2]
        return
    assert not any(conflicts)
    assert not geometry_error(p, c)
    assert out.prediction and out.prediction.spectrum
    # Openings pass independently through 40 mm and 16 mm.
    volume = (
        0.28 * 0.58 * 0.284
        - 0.0008
        - 0.0009
        - pi * 0.029**2 * ((length - 0.04) + (length - 0.016))
    )
    tuning = (
        343.2 / tau * sqrt(2 * pi * 0.027**2 / (volume * (length + 1.4349 * 0.027)))
    )
    assert float(b.net or 0) == pytest.approx(volume, abs=1e-14)
    assert b.port.fb_hz == pytest.approx(tuning, abs=1e-12)
    if length == 0.04:
        target = switch_tuning(c, p, TuningMode.TARGET)
        assert resolve_port(target, p).physical_m == Decimal(".040")


def test_cached_terminal_requires_a_clear_exit() -> None:
    p, v, c = dual(0.08)
    link = BassExtension(design=v.id, chamber=c.id, enabled=True)
    cache = TerminalResponses()
    valid = cache.get(p, link)
    changed = replace(v, mounts=(*v.mounts[:2], replace(v.mounts[2], x=45)))
    moved = replace(p, enclosures=Enclosures((changed,), v.id))
    assert balance(c, p).net == balance(c, moved).net
    with pytest.raises(ValueError, match="panel"):
        cache.get(moved, link)
    assert cache.get(p, link) is valid


@pytest.mark.parametrize(
    "position,offset,blocked",
    [(80, 90, True), (80, 20, True), (80, 0, False), (81, 90, False), (79, 20, True)],
)
def test_brace_at_exit(position: int, offset: int, blocked: bool) -> None:
    p, v, c = dual(0.08)
    # The front mouth is at (130,370,80) mm. Coordinates of cutouts
    # are relative to the inner top left corner at (20,20) mm.
    shelf = Brace(
        c.id,
        "Shelf",
        2,
        (0, 0, position),
        15,
        holes=(Cutout(110 + offset, 350, 68, 68), Cutout(140, 115, 130, 130)),
    )
    v = replace(v, braces=(shelf,))
    p = replace(p, enclosures=Enclosures((v,), v.id))
    error = geometry_error(p, c)
    assert bool(error) == blocked, error
    out = response(p, c, balance(c, p).net, 2.83)
    assert (out.prediction is None) == blocked


@pytest.mark.parametrize(
    "offset,blocked", [(0, True), (48, True), (58, False), (59, False)]
)
def test_opposing_circular_paths(offset: int, blocked: bool) -> None:
    p, v, c = dual(0.18, 190 - offset)
    assert bool(geometry_error(p, c)) == blocked


def test_nominal_plan_without_mounts() -> None:
    p, v, c = dual(0.08)
    c = replace(
        c,
        cabinet=Cabinet(),
        volume=VolumeDefinition(VolumeMode.NET, Decimal(".035")),
        port=replace(c.port, wall_m=None),
    )
    v = replace(v, mounts=(), chambers=(c,))
    p = replace(p, enclosures=Enclosures((v,), v.id))
    assert not geometry_error(p, c)
    assert response(p, c, Decimal(".035"), 2.83).prediction
    assert "Nominal" in geometry_check(p, c).text


def test_each_port_retains_its_own_length() -> None:
    p, v, c = dual(0.08)
    c = replace(c, individual=(c.port, replace(c.port, length_m=0.015)))
    v = replace(v, chambers=(c,))
    p = replace(p, enclosures=Enclosures((v,), v.id))
    assert "Port 2 (rear)" in geometry_error(p, c)
    assert balance(c, p).net is None
    assert response(p, c, None, 2.83).prediction is None


@pytest.mark.parametrize("size", [(820, 600), (1440, 900)])
def test_clearance_feedback(
    qtbot: QtBot, tmp_path: Path, size: tuple[int, int]
) -> None:
    from PySide6.QtWidgets import QApplication
    from test_enclosure_ui import window

    from loudspeakerstudio.application.session import ProjectSession
    from loudspeakerstudio.ui.appearance import DARK, LIGHT

    p, v, c = dual(0.08)
    w = window(qtbot, tmp_path)
    w.resize(*size)
    path = tmp_path / "clearance.lss"
    ProjectSession(p).save(path)
    assert w.session.open_project(path)
    w.enclosure_button.click()
    e = w.enclosure
    e.tabs.setCurrentIndex(1)
    for theme in (LIGHT, DARK):
        e.apply_theme(theme)
        w.session.edit_enclosure(
            w.session.project.enclosures.place(replace(v.mounts[-1], x=45)),
            "Move over panel",
        )
        QApplication.processEvents()
        assert "Port 2" in e.tuning.message.text()
        assert e.tuning.message.objectName() == "cabinetError"
        assert e.tuning.readout.cells[2][1].text() == "— Hz"
        e.tabs.setCurrentIndex(2)
        r = e.resonances
        r.options.set_limit(3500)
        assert not r.live.prediction and "Isolated duct only" in r.warning.text()
        w.session.undo()
        QApplication.processEvents()
        assert r.live.prediction and "Isolated duct only" not in r.warning.text()
        e.tabs.setCurrentIndex(1)
        assert "Port 2" not in e.tuning.message.text()
        assert e.tuning.readout.cells[2][1].text().startswith("51.06")


@pytest.mark.parametrize("volume", [".015", ".035"])
def test_net_volume_uses_rear_panel_for_rear_bores(volume: str) -> None:
    p, v, c = dual(0.016)
    c = replace(c, volume=VolumeDefinition(VolumeMode.NET, Decimal(volume)))
    v = replace(
        v,
        mounts=(*v.mounts[:1], replace(v.mounts[1], face="rear", x=90), v.mounts[2]),
        chambers=(c,),
    )
    p = replace(p, enclosures=Enclosures((v,), v.id))
    for obj in (c, switch_tuning(c, p, TuningMode.TARGET)):
        port = resolve_port(obj, p)
        assert not any("Shorter" in message for message in port.warnings)
        assert port.inside_m == 0 and port.physical_m == Decimal(".016")
        assert not geometry_error(p, obj)


def test_net_volume_does_not_remove_shelf_at_exit() -> None:
    p, v, c = dual(0.08)
    c = replace(c, volume=VolumeDefinition(VolumeMode.NET, Decimal(".035")))
    shelf = Brace(
        c.id,
        "Shelf",
        2,
        (0, 0, 80),
        15,
        holes=(Cutout(200, 350, 68, 68), Cutout(140, 115, 130, 130)),
    )
    v = replace(v, chambers=(c,), braces=(shelf,))
    p = replace(p, enclosures=Enclosures((v,), v.id))
    for obj in (c, switch_tuning(c, p, TuningMode.TARGET)):
        assert "Shelf" in geometry_error(p, obj)
        assert not response(p, obj, Decimal(".035"), 2.83).prediction


@pytest.mark.parametrize("depth", [243, 244, 245])
@pytest.mark.parametrize("x", range(155, 161))
def test_internal_touching_exit(depth: int, x: int) -> None:
    from uuid import uuid4

    from loudspeakerstudio.models.mounting import Check, check_room
    from loudspeakerstudio.models.partitions import Internal, subdivide

    p, v, c = dual(0.08)
    internal = Internal(c.id, uuid4(), "rear", 320 - x - 50, 370, 100, 120, depth, 12)
    layout = subdivide(BOX, (), (internal,))
    part = components(p, v, BOX)[1]
    issue = check_room(BOX, part, layout, Check((), ()))
    assert bool(issue.collisions) == (
        depth > 244 and x < 159 or depth == 244 and x < 157
    )


@pytest.mark.parametrize("length", [0.169, 0.17, 0.171])
@pytest.mark.parametrize("offset", range(52, 60))
def test_opposing_exit_rims(length: float, offset: int) -> None:
    p, _, c = dual(length, 190 - offset)
    assert bool(geometry_error(p, c)) == (
        length > 0.17 and offset < 58 or length == 0.17 and offset < 56
    )
