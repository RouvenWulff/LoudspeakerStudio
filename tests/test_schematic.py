"""Version-local graphical edits, electrical isolation and file compatibility."""

import json
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import pytest
from test_acoustic import crossover
from test_project_files import _json, _read, _seal, _write

from loudspeakerstudio import models as m
from loudspeakerstudio.application.project_files import PersistenceError
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import Confirmation
from loudspeakerstudio.dev_schematic import example
from loudspeakerstudio.models.schematic import (
    Junction,
    Layout,
    Placement,
    Route,
    Target,
)


def test_new_and_duplicate(tmp_path: Path) -> None:
    s = ProjectSession()
    assert not s.modified and not s.project.drivers
    v = s.project.active_version
    c = v.circuit
    (source,) = c.components
    assert isinstance(source, m.ACVoltageSource)
    assert source.voltage_rms_v == 2.83 and source.phase_deg == 0
    assert (
        source.positive_node_id is None and source.negative_node_id == c.ground_node_id
    )
    assert v.layout and len(v.layout.grounds) == 1 and not v.layout.routes
    anchors = v.layout.anchors(c)
    ground = Target(v.layout.grounds[0].owner, "ground")
    negative = Target(source.component_id, "negative")
    assert anchors[negative] == anchors[ground] == ((3, 7), c.ground_node_id)
    assert anchors[Target(source.component_id, "positive")] == ((3, 3), None)
    result = s.simulation.refresh(s.project)
    assert result.electrical is None and result.problem == "open_terminal"
    s.duplicate_version()
    copy = s.project.active_version
    assert (
        copy.version_id != v.version_id
        and copy.circuit == c
        and copy.layout == v.layout
    )
    s.save(tmp_path / "version.lss")
    s.set_layout(v.layout)
    assert not s.modified
    moved = replace(v.layout, grounds=(replace(v.layout.grounds[0], position=(-2, 4)),))
    s.set_layout(moved)
    assert s.modified and s.project.active_version.circuit is c
    assert s.project.crossover_versions.get(v.version_id) == v
    s.create_version()
    blank = s.project.active_version
    assert len(blank.circuit.components) == 1 and blank.circuit != c
    assert blank.layout and blank.layout != moved
    s.new_project()
    assert not s.modified and s.project.active_version.circuit != c


def test_shared_ground_and_roundtrip(tmp_path: Path) -> None:
    s = ProjectSession(example())
    p = s.project
    v = p.active_version
    layout = v.layout
    assert layout and layout.routes and layout.junctions
    targets = layout.anchors(v.circuit)
    grounds = {t: node for t, (_, node) in targets.items() if t.role == "ground"}
    assert len(grounds) == 4 and set(grounds.values()) == {v.circuit.ground_node_id}
    removed = next(iter(grounds))
    partial = replace(
        layout,
        grounds=layout.grounds[1:],
        routes=tuple(r for r in layout.routes if removed not in (r.start, r.end)),
    )
    assert set(grounds) - {removed} <= partial.anchors(v.circuit).keys()
    s.duplicate_version()
    s.set_layout(partial)
    path = tmp_path / "example.lss"
    s.save(path)
    s.new_project()
    s.open_project(path)
    assert s.project.crossover_versions.get(v.version_id) == v
    assert s.project.active_version.layout == partial
    assert s.project.active_version.circuit == v.circuit


def test_crossing_and_coincident_targets() -> None:
    a, b = m.CircuitNode(), m.CircuitNode()
    circuit = m.Circuit(nodes=(a, b))
    ends = tuple(
        Junction(n.node_id, p)
        for n, p in ((a, (-3, 0)), (a, (3, 0)), (b, (0, -3)), (b, (0, 3)))
    )
    left, right, top, bottom = (Target(j.owner, "junction") for j in ends)
    layout = Layout(junctions=ends, routes=(Route(left, right), Route(top, bottom)))
    points = layout.anchors(circuit)
    assert len(points) == 4 and all(point != (0, 0) for point, _ in points.values())
    assert points[left][1] != points[top][1]
    with pytest.raises(ValueError, match="common node"):
        replace(layout, routes=(Route(left, top, ((-3, -3),)),)).anchors(circuit)
    r = m.Resistor(reference="R1", resistance_ohm=4.7)
    other = replace(r, reference="R2", component_id=uuid4())
    circuit = m.Circuit(components=(r, other))
    layout = Layout(
        (Placement(r.component_id, (0, 0)), Placement(other.component_id, (4, 0)))
    )
    one, two = (
        Target(r.component_id, "negative"),
        Target(other.component_id, "positive"),
    )
    anchors = layout.anchors(circuit)
    assert one != two and anchors[one] == anchors[two] == ((2, 0), None)
    with pytest.raises(ValueError, match="common node"):
        replace(layout, routes=(Route(one, two),)).anchors(circuit)


@pytest.mark.parametrize("ways", [2, 3])
def test_graphical_changes_preserve_results(tmp_path: Path, ways: int) -> None:
    p, _ = crossover(ways)
    s = ProjectSession(p)
    model = s.simulation
    model.refresh(p)
    model.confirm(p, Confirmation(compatible=True))
    before = model.refresh(p)
    assert before.acoustic and before.acoustic.total and before.electrical
    s.set_layout(Layout.inventory(p.active_version.circuit))
    assert model.refresh(s.project) is before
    path = tmp_path / "simulation.lss"
    s.save(path)
    s.open_project(path)
    after = s.simulation.refresh(s.project)
    assert after.acoustic and after.acoustic.total and after.electrical
    assert (
        after.electrical.input_impedance_ohm.tobytes()
        == before.electrical.input_impedance_ohm.tobytes()
    )
    assert (
        after.acoustic.total.values.tobytes() == before.acoustic.total.values.tobytes()
    )
    for key, r in before.acoustic.individuals.items():
        assert after.acoustic.individuals[key].values.tobytes() == r.values.tobytes()


@pytest.mark.parametrize("empty", [True, False])
@pytest.mark.parametrize("schema", [1, 2])
def test_legacy(tmp_path: Path, empty: bool, schema: int) -> None:
    p = m.Project() if empty else crossover(2)[0]
    if not empty:
        p = p.set_polarity(
            p.active_version.version_id, p.drivers[0].driver_id, m.Polarity.INVERTED
        )
        if schema == 2:
            v = p.active_version
            p = p.update_version(replace(v, layout=Layout.inventory(v.circuit)))
    path = tmp_path / "old.lss"
    ProjectSession(p).save(path)
    files = _read(path)
    project = json.loads(files["project.json"])
    for version in project["versions"]:
        if schema == 1:
            del version["layout"]
        for part in version["components"]:
            part.pop("polarity", None)
    _seal(files, project, json.loads(files["references.json"]))
    manifest = json.loads(files["manifest.json"])
    manifest["schema"] = schema
    _json(files, "manifest.json", manifest)
    _write(path, files)
    old = path.read_bytes()
    s = ProjectSession()
    s.open_project(path)
    assert not s.modified and path.read_bytes() == old
    v = s.project.active_version
    assert v.layout == p.active_version.layout and v.circuit == p.active_version.circuit
    if not empty:
        driver = next(
            c
            for c in v.circuit.components
            if isinstance(c, m.DriverElement) and c.driver_id == p.drivers[0].driver_id
        )
        assert (
            driver.polarity is None
            and v.element_polarity(driver) == m.Polarity.INVERTED
        )
        assert all(
            c.tolerance_percent is None
            for c in v.circuit.components
            if isinstance(c, (m.Inductor, m.Capacitor))
        )
    assert Layout.inventory(v.circuit) == Layout.inventory(p.active_version.circuit)
    assert not Layout.inventory(v.circuit).routes
    s.save()
    assert json.loads(_read(path)["manifest.json"])["schema"] == 3
    s.open_project(path)
    assert s.project.active_version == v


@pytest.mark.parametrize(
    "case",
    [
        "rotation",
        "coordinate",
        "unknown",
        "dangling",
        "diagonal",
        "duplicate",
        "node",
        "oversized",
    ],
)
def test_invalid_layout(tmp_path: Path, case: str) -> None:
    path = tmp_path / "broken.lss"
    s = ProjectSession(example())
    s.save(path)
    files = _read(path)
    graph = json.loads(files["project.json"])
    layout = graph["versions"][0]["layout"]
    part = layout["parts"][0]
    route = layout["routes"][0]
    match case:
        case "rotation":
            part["rotation"] = 45
        case "coordinate":
            part["position"][0] = True
        case "oversized":
            part["position"][1] = 10**8
        case "unknown":
            part["owner"] = str(uuid4())
        case "dangling":
            route["end"]["owner"] = str(uuid4())
        case "diagonal":
            route["bends"] = []
        case "duplicate":
            layout["grounds"].append(layout["grounds"][0])
        case "node":
            layout["junctions"][0]["node"] = str(uuid4())
    _seal(files, graph, json.loads(files["references.json"]))
    _write(path, files)
    s.new_project()
    before = s.project
    with pytest.raises(PersistenceError):
        s.open_project(path)
    assert s.project is before and not s.modified


def test_previous_source_route_survives_load_and_duplicate(tmp_path: Path) -> None:
    s = ProjectSession()
    v = s.project.active_version
    (source,) = v.circuit.components
    ground = Placement(uuid4(), (-2, 2))
    original = Layout(
        parts=(Placement(source.component_id, (-2, -1), 90),),
        grounds=(ground,),
        routes=(
            Route(
                Target(source.component_id, "negative"), Target(ground.owner, "ground")
            ),
        ),
    )
    s.set_layout(original)
    path = tmp_path / "previous.lss"
    s.save(path)
    s.new_project()
    s.open_project(path)
    assert s.project.active_version == replace(v, layout=original)
    s.duplicate_version()
    assert s.project.active_version.layout == original
    assert s.project.active_version.circuit == v.circuit
    s.create_version()
    new = s.project.active_version.layout
    assert (
        new and not new.routes and new.parts[0].anchor(False) == new.grounds[0].position
    )
    assert new.parts[0].owner != source.component_id
