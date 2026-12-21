"""Independent millimetre references and adversarial portable chamber checks."""

import json
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from test_project_files import _read, _seal, _write

from loudspeakerstudio.application.project_files import PersistenceError
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import DriverDefinition, Project
from loudspeakerstudio.models.cabinet import AXES, Cabinet
from loudspeakerstudio.models.enclosure import Chamber, Enclosures, Principle, Role
from loudspeakerstudio.models.specifications import Specifications
from loudspeakerstudio.models.volume import balance

REFERENCE = Cabinet(
    height=0.8,
    width=0.235,
    depth=0.34,
    thickness=0.019,
    recess=0.030,
    bracing=0,
    crossover=0,
    additional=0,
)


def test_reference_and_dimension_conversion() -> None:
    assert (800 - 2 * 19 - 30) * (235 - 2 * 19) * (340 - 2 * 19) == 43_549_608
    g = REFERENCE.geometry()
    assert g.clear == (0.732, 0.197, 0.302)
    assert g.gross == Decimal("0.043549608")
    c = Cabinet(thickness=0.019, recess=0.03, bracing=0, crossover=0, additional=0)
    for k, n in zip(AXES, (732, 197, 302), strict=True):
        c = c.change(k, n / 1000, True)
    assert c == REFERENCE
    assert c.change("recess", 0, True).height == 0.8
    assert c.change("recess", 0).geometry().clear == (0.762, 0.197, 0.302)
    c = c.change("thickness", 0.022, True)
    assert c.geometry().clear == g.clear
    assert c.geometry().outer == (0.806, 0.241, 0.346)
    assert c.change("thickness", 0.019, True) == REFERENCE
    assert c.change("front", 0.025, True).depth == 0.349
    assert c.change("front", 0.025).depth == 0.346
    precise = replace(c, width=0.2759168734)
    for _ in range(500):
        assert precise.dimension("width", True) == 0.2319168734
        assert precise.dimension("width", False) == 0.2759168734
    with pytest.raises(ValueError):
        Cabinet().change("height", 0.1, True)


def test_six_panels_and_local_floor() -> None:
    c = replace(
        REFERENCE,
        front=0.028,
        rear=0.012,
        left=0.018,
        right=0.021,
        top=0.014,
        bottom=0.022,
    )
    assert c.geometry().clear == (0.734, 0.196, 0.300)
    assert c.geometry().gross == Decimal(734 * 196 * 300) / 1_000_000_000
    assert replace(c, thickness=0.026).geometry() == c.geometry()
    assert c.change("top", None).geometry().clear == (0.729, 0.196, 0.300)
    assert c.change("recess", 0.05).bottom == 0.022
    assert c.change("recess", 0.05).geometry().clear == (0.714, 0.196, 0.300)


@pytest.mark.parametrize(
    ("k", "v", "reason"),
    [
        ("height", 0, "External"),
        ("recess", 0.762, "recess"),
        ("recess", 0.9, "recess"),
        ("thickness", 0.2, "width"),
        ("left", 0.216, "width"),
        ("bottom", 0, "thickness"),
        ("depth", 0.038, "depth"),
        ("thickness", None, "thickness"),
    ],
)
def test_invalid_geometry(k: str, v: float | None, reason: str) -> None:
    result = balance(Chamber("Test", cabinet=REFERENCE.change(k, v)), Project())
    assert result.geometry.gross is None and result.net is None
    assert reason in result.geometry.error


@pytest.mark.parametrize("value", [-0.01, float("nan"), float("inf"), 1e-310, 1e308])
def test_invalid_quantities(value: float) -> None:
    with pytest.raises(ValueError):
        REFERENCE.change("height", value)


def test_occupied_volume_and_partial_results() -> None:
    s = ProjectSession()
    uid = s.add_from_library(
        DriverDefinition(specifications=Specifications(displacement_m3=0.0007))
    )
    pr = s.add_driver()
    s.edit_driver_field(pr, "classification", "Passive Radiator")
    e = (
        Enclosures()
        .add_variant()
        .set_cabinet(
            replace(REFERENCE, bracing=0.00035, crossover=0.00018, additional=None)
        )
    )
    e = (
        e.configure(Principle.PASSIVE)
        .assign(uid, Role.DRIVER)
        .assign(uid, Role.DRIVER)
        .assign(pr, Role.RADIATOR)
    )
    assert e.chamber
    c = e.chamber
    b = balance(c, s.project)
    assert (
        b.drivers == Decimal(".0014")
        and b.radiators is None
        and b.additional == Decimal(".00053")
    )
    assert b.net == b.remaining == Decimal(".041619608")
    e = e.override(c.instances[-1].id, 0)
    e = e.override(c.instances[0].id, 0.00086)
    e = e.set_cabinet(replace(c.cabinet, additional=0.0001))
    assert e.chamber
    b = balance(e.chamber, s.project)
    assert b.radiators == 0 and b.drivers == Decimal(".00156")
    assert b.additional == Decimal(".00063")
    assert b.net == Decimal(".041359608") and not b.warnings
    assert s.project.get_driver(uid).definition.specifications.displacement_m3 == 0.0007
    assert s.project.get_driver(pr).definition.specifications.displacement_m3 is None
    e = e.override(c.instances[0].id, None).unassign(c.instances[-1].id)
    assert e.chamber and balance(e.chamber, s.project).net == Decimal(".041519608")
    e = e.configure(Principle.REFLEX)
    assert e.chamber
    b = balance(e.chamber, s.project)
    assert b.drivers == Decimal(".0014")
    assert (
        b.net == Decimal(".041519608") and "port" in b.omission_note and not b.warnings
    )


@pytest.mark.parametrize("occupied", [0.043549608, 0.043549609, 1])
def test_no_positive_net(occupied: float) -> None:
    c = Chamber("Bass", cabinet=replace(REFERENCE, additional=occupied))
    result = balance(c, Project())
    assert result.remaining is None and result.net is None and result.warnings


def test_portable_and_independent_geometry(tmp_path: Path) -> None:
    s = ProjectSession()
    uid = s.add_driver()
    e = Enclosures().add_variant().set_cabinet(REFERENCE).assign(uid, Role.DRIVER)
    assert e.chamber
    e = e.override(e.chamber.instances[0].id, 0.0003)
    s.edit_enclosure(e, "Set up")
    path = tmp_path / "cabinet.lss"
    s.save(path)
    e = e.add_chamber(duplicate=True).add_variant(duplicate=True)
    assert e.chamber
    e = e.override(e.chamber.instances[0].id, 0).set_cabinet(
        replace(REFERENCE, front=0.033)
    )
    s.edit_enclosure(e, "Change copy")
    s.undo()
    assert not s.modified and s.project.enclosures.chamber
    s.redo()
    assert s.modified
    s.save()
    s.open_project(path)
    saved = s.project.enclosures
    assert saved == e and saved.chamber
    assert saved.chamber.cabinet.front == 0.033
    for v in saved.variants:
        for c in v.chambers:
            if c.id != saved.chamber.id:
                assert (
                    c.cabinet == REFERENCE and c.instances[0].displacement_m3 == 0.0003
                )


@pytest.mark.parametrize(
    "case",
    [
        "legacy",
        "recess",
        "missing",
        "negative",
        "extra",
        "type",
        "override",
        "inconsistent",
    ],
)
def test_development_schema(tmp_path: Path, case: str) -> None:
    s = ProjectSession()
    uid = s.add_driver()
    e = Enclosures().add_variant().assign(uid, Role.DRIVER)
    s.edit_enclosure(e, "Set up")
    path = tmp_path / "dev.lss"
    s.save(path)
    files = _read(path)
    body = json.loads(files["project.json"])
    c = body["enclosures"]["variants"][0]["chambers"][0]
    cabinet = c["cabinet"]
    item = c["instances"][0]
    match case:
        case "legacy":
            del c["cabinet"], item["displacement_m3"], c["tuning"], item["added_kg"]
        case "recess":
            cabinet["recess"] = None
        case "missing":
            del cabinet["bottom"]
        case "negative":
            cabinet["crossover"] = -0.01
        case "extra":
            cabinet["gross"] = 1
        case "type":
            cabinet["recess"] = True
        case "override":
            item["displacement_m3"] = -1
        case "inconsistent":
            del item["displacement_m3"]
    _seal(files, body, json.loads(files["references.json"]))
    manifest = json.loads(files["manifest.json"])
    manifest["schema"] = 7
    files["manifest.json"] = json.dumps(manifest).encode()
    _write(path, files)
    old = s.project
    if case == "legacy":
        s.open_project(path)
        assert s.project == old and not s.modified
    else:
        with pytest.raises(PersistenceError):
            s.open_project(path)
        assert s.project is old and not s.modified
