"""Portable chamber identities, references, migration and hostile archives."""

import json
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import pytest
from test_driver_library import populated, same
from test_project_files import _read, _seal, _write

from loudspeakerstudio.application.project_files import PersistenceError, load_project
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models.enclosure import Enclosures, Principle, Role
from loudspeakerstudio.persistence.project import needs_upgrade


def test_independent_copies_deletion_and_history(tmp_path: Path) -> None:
    s = ProjectSession()
    uid = s.add_driver()
    original = s.project.enclosures.add_variant().rename_variant("Monitor")
    original = original.configure(Principle.PASSIVE).rename_chamber("Bass")
    pr = s.add_driver()
    s.edit_driver_field(pr, "classification", "Passive Radiator")
    original = original.assign(uid, Role.DRIVER).assign(pr, Role.RADIATOR)
    assert original.chamber
    linked = original.add_chamber(duplicate=True)
    assert linked.chamber and linked.chamber.id != original.chamber.id
    assert linked.chamber.instances[0].id != original.chamber.instances[0].id
    copies = linked.add_variant(duplicate=True)
    a, b = copies.variants
    assert a.id != b.id and a.selected != b.selected
    assert all(
        x is not y and x.id != y.id for x, y in zip(a.chambers, b.chambers, strict=True)
    )
    assert {i.driver_id for c in b.chambers for i in c.instances} == {uid, pr}
    assert (
        len({i.id for v in copies.variants for c in v.chambers for i in c.instances})
        == 8
    )
    assert copies.chamber
    reflex = copies.configure(Principle.REFLEX)
    assert reflex.chamber and reflex.chamber.instances == copies.chamber.instances
    assert reflex.chamber.active_instances == copies.chamber.instances[:1]
    assert reflex.configure(Principle.PASSIVE) == copies
    edit = copies.unassign(copies.chamber.instances[-1].id).configure(Principle.REFLEX)
    assert edit.variants[0] == a and a.chambers[-1].principle == Principle.PASSIVE
    s.edit_enclosure(edit, "Design")
    path = tmp_path / "test.lss"
    s.save(path)
    s.select_enclosure(a.id)
    s.select_enclosure(a.chambers[0].id, chamber=True)
    assert not s.modified
    before = s.project
    s.edit_enclosure(before.enclosures.delete_variant(), "Delete Variant")
    assert s.modified and s.project.get_driver(uid)
    with pytest.raises(ValueError, match="Unassign"):
        s.remove_driver(uid)
    s.undo()
    assert not s.modified and s.project == before
    s.redo()
    assert s.modified and s.project.enclosures.variants == (edit.variants[1],)
    other = s.duplicate_driver(uid)
    assert not s.project.chambers_using_driver(other)
    s.remove_driver(other)
    s.edit_enclosure(s.project.enclosures.delete_variant(), "Delete Variant")
    s.remove_driver(uid)
    s.remove_driver(pr)
    assert not s.project.drivers


def test_optional_format_and_copy_on_import(tmp_path: Path) -> None:
    s = ProjectSession()
    old = tmp_path / "legacy.lss"
    s.save(old)
    assert json.loads(_read(old)["manifest.json"])["schema"] == 3
    d = populated(tmp_path)
    old_id = s.add_from_library(d)
    assert needs_upgrade(old, s.project)
    extended = tmp_path / "extended.lss"
    s.save(extended)
    assert not needs_upgrade(extended, s.project)
    s.edit_enclosure(Enclosures().add_variant(), "New Variant")
    design = s.project
    assert needs_upgrade(extended, design) and needs_upgrade(old, design)
    driver = s.add_from_library(d, to_chamber=True)
    assert driver != old_id
    assert s.project.get_driver(driver).definition.definition_id != d.definition_id
    s.undo()
    assert s.project == design
    s.redo()
    s.edit_enclosure(s.project.enclosures.add_variant(duplicate=True), "Duplicate")
    s.select_enclosure(s.project.enclosures.variants[0].id)
    path = tmp_path / "portable.lss"
    s.save(path)
    assert json.loads(_read(path)["manifest.json"])["schema"] == 7
    assert not needs_upgrade(path, s.project)
    q = ProjectSession()
    q.open_project(path)
    assert q.project.enclosures == s.project.enclosures
    assert q.project.crossover_versions == s.project.crossover_versions
    same(d, q.project.get_driver(driver).definition)
    assert q.project.chambers_using_driver(driver)
    q.edit_enclosure(Enclosures(), "Clear")
    q.save()
    assert json.loads(_read(path)["manifest.json"])["schema"] == 6
    assert not load_project(path)[0].enclosures.variants


def test_last_chamber_and_invalid_selection(tmp_path: Path) -> None:
    s = ProjectSession()
    design = Enclosures().add_variant().delete_chamber()
    assert design.variant and design.chamber is None
    s.edit_enclosure(design, "Empty variant")
    path = tmp_path / "no-chambers.lss"
    s.save(path)
    assert load_project(path)[0].enclosures == design
    with pytest.raises(ValueError):
        s.select_enclosure(uuid4(), chamber=True)
    with pytest.raises(ValueError):
        s.select_enclosure(uuid4())
    with pytest.raises(ValueError):
        design.rename_variant("  ")
    with pytest.raises(ValueError):
        design.add_chamber().unassign(uuid4())
    with pytest.raises(ValueError):
        replace(design, variants=(design.variant, design.variant))
    assert not s.modified


@pytest.mark.parametrize(
    "damage",
    [
        "missing",
        "unknown",
        "nil",
        "foreign",
        "principle",
        "role",
        "duplicate",
        "other chamber",
        "no selection",
        "empty",
        "blank",
        "extra",
        "invalid name",
        "driver type",
        "legacy",
        "role mismatch",
    ],
)
def test_damaged_graph_is_rejected_atomically(tmp_path: Path, damage: str) -> None:
    s = ProjectSession()
    uid = s.add_driver()
    design = (
        Enclosures().add_variant().assign(uid, Role.DRIVER).add_variant(duplicate=True)
    )
    s.edit_enclosure(design, "Design")
    path = tmp_path / "invalid.lss"
    s.save(path)
    files = _read(path)
    body = json.loads(files["project.json"])
    data = body["enclosures"]
    variant = data["variants"][0]
    chamber = variant["chambers"][0]
    item = chamber["instances"][0]
    match damage:
        case "missing":
            del body["enclosures"]
        case "unknown":
            item["driver"] = str(uuid4())
        case "nil":
            item["id"] = "00000000-0000-0000-0000-000000000000"
        case "foreign":
            data["selected"] = str(uuid4())
        case "principle":
            chamber["principle"] = "bandpass"
        case "role":
            item["role"] = "unknown"
        case "duplicate":
            item["id"] = data["variants"][1]["chambers"][0]["instances"][0]["id"]
        case "other chamber":
            variant["selected"] = data["variants"][1]["selected"]
        case "no selection":
            variant["selected"] = None
        case "empty":
            data["variants"] = []
        case "blank":
            chamber["name"] = " "
        case "extra":
            item["watts"] = 1
        case "invalid name":
            variant["name"] = "bad\x00name"
        case "driver type":
            item["driver"] = True
        case "role mismatch":
            item["role"] = "passive_radiator"
    _seal(files, body, json.loads(files["references.json"]))
    manifest = json.loads(files["manifest.json"])
    manifest["schema"] = 6 if damage == "legacy" else 7
    files["manifest.json"] = json.dumps(manifest).encode()
    _write(path, files)
    before = s.project
    if damage == "role mismatch":
        # A dormant instance is now valid structurally. Its wrong role
        # must remain detectable and must never be treated as a driver.
        s.open_project(path)
        assert s.project.assignment_conflicts
        dormant = s.project.enclosures.variants[0].chambers[0]
        assert not dormant.active_instances
        assert dormant.instances[0].role == Role.RADIATOR
        assert not s.modified
        return
    with pytest.raises(PersistenceError):
        s.open_project(path)
    assert s.project is before and not s.modified
