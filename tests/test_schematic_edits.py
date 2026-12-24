"""Application transactions and independent checks of connected crossover edits."""

from dataclasses import replace
from pathlib import Path

import pytest
from numpy.testing import assert_array_equal
from test_acoustic import crossover

from loudspeakerstudio import models as m
from loudspeakerstudio.application import wiring
from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import Confirmation
from loudspeakerstudio.dev_schematic import example


def test_insertion_and_duplicate_roundtrip(tmp_path: Path) -> None:
    s = ProjectSession()
    original = s.project.active_version
    s.duplicate_version()
    ids = [
        s.place_symbol(t, (5, 3), 90) for t in (Tool.R, Tool.L, Tool.C, Tool.D, Tool.R)
    ]
    assert len(set(ids)) == 5 and s.modified
    v = s.project.active_version
    assert v.layout and [p.owner for p in v.layout.parts[1:]] == ids
    parts = v.circuit.components[1:]
    assert [p.reference for p in parts] == ["R1", "L1", "C1", "D1", "R2"]
    assert all(p.positive_node_id is p.negative_node_id is None for p in parts)
    r, coil, c, d, _ = parts
    assert isinstance(r, m.Resistor) and r.resistance_ohm == 1
    assert (
        isinstance(coil, m.Inductor)
        and coil.inductance_h == 0.001
        and coil.dcr_ohm == 0.51
        and coil.tolerance_percent == 3
    )
    assert isinstance(c, m.Capacitor) and c.capacitance_f == 10e-6 and c.esr_ohm is None
    assert isinstance(d, m.DriverElement) and d.driver_id is None
    result = s.simulation.refresh(s.project)
    assert result.inactive == tuple(ids)
    assert result.failure and result.failure.code == "open_terminal"
    assert result.failure.component_ids == (v.circuit.components[0].component_id,)
    s.transform_symbol(ids[1], (13, 10))
    s.transform_symbol(ids[1])
    s.delete_symbol(ids[0])
    path = tmp_path / "edit.lss"
    before = s.project
    s.save(path)
    s.open_project(path)
    assert s.project == before and not s.modified
    layout = s.project.active_version.layout
    assert layout and layout.parts[1].position == (13, 10)
    assert layout.parts[1].rotation == 0 and layout.parts[1].owner == ids[1]
    assert s.project.crossover_versions.get(original.version_id) == original


def test_source_and_ground_independence() -> None:
    s = ProjectSession()
    v = s.project.active_version
    source = v.circuit.components[0].component_id
    assert v.layout
    ground = v.layout.grounds[0].owner
    with pytest.raises(ValueError, match="Voltage"):
        s.delete_symbol(source)
    s.transform_symbol(source, (3, 6))
    assert not s.modified
    extra = s.place_symbol(Tool.G, (10, 10))
    s.transform_symbol(source, (8, 6))
    for angle, expected in [(180, (6, 6)), (90, (8, 8))] * 2:
        s.transform_symbol(source)
        layout = s.project.active_version.layout
        assert layout and layout.parts[0].rotation == angle
        g, other = layout.grounds
        assert (
            g.position == expected
            and g.owner == ground
            and g.rotation == (angle - 90) % 360
        )
        assert other.owner == extra and other.position == (10, 10)
    s.transform_symbol(ground, (4, 4))
    s.transform_symbol(source, (20, 20))
    layout = s.project.active_version.layout
    assert layout and layout.grounds[0].position == (4, 4)
    s.delete_symbol(ground)
    s.delete_symbol(extra)
    assert s.project.active_version.circuit is v.circuit


def test_source_less_inventory() -> None:
    s = ProjectSession(m.Project())
    a = s.place_symbol(Tool.G, (0, 0))
    b = s.place_symbol(Tool.G, (4, 5))
    v = s.project.active_version
    assert not v.circuit.components and v.layout and len(v.circuit.nodes) == 1
    assert {node for _, node in v.layout.anchors(v.circuit).values()} == {
        v.circuit.ground_node_id
    }
    s.delete_symbol(a)
    layout = s.project.active_version.layout
    assert layout and layout.grounds[0].owner == b


def test_connected_moves_and_removal() -> None:
    s = ProjectSession(example())
    v = s.project.active_version
    assert v.layout
    part = v.layout.parts[1].owner
    with pytest.raises(ValueError, match="collapse"):
        s.transform_symbol(part, (-6, -6))
    assert not s.modified and s.project.active_version is v
    s.transform_symbol(part, (-4, -8))
    moved = s.project.active_version
    assert moved.layout and moved.circuit is v.circuit
    assert moved.layout.routes[2].bends == ((-6, -6),)
    assert moved.layout.routes[4].bends == ((-2, -6),)
    assert [r.route_id for r in moved.layout.routes] == [
        r.route_id for r in v.layout.routes
    ]
    s.transform_symbol(part, (-4, -6))
    assert s.project.active_version == v
    s.transform_symbol(part, (-4, -8))
    s.transform_symbol(part)
    rotated = s.project.active_version
    assert rotated.layout and rotated.layout.parts[1].rotation == 90
    assert rotated.circuit is v.circuit
    s.delete_symbol(part)
    after = s.project.active_version
    # Both three-way taps still feed the preserved leads to the former L1.
    assert after.layout
    before = rotated.layout.anchors(rotated.circuit)
    anchors = after.layout.anchors(after.circuit)
    for old, new in zip(rotated.layout.routes, after.layout.routes, strict=True):
        assert old.route_id == new.route_id
        assert wiring.points(old, before) == wiring.points(new, anchors)
        assert part not in (new.start.owner, new.end.owner)
    assert after.layout.junctions[:-2] == v.layout.junctions
    assert {j.position for j in after.layout.junctions[-2:]} == {(-4, -10), (-4, -6)}
    assert after.circuit.nodes == v.circuit.nodes


@pytest.mark.parametrize("ways", [2, 3])
def test_realistic_edits(ways: int) -> None:
    p, loads = crossover(ways)
    s = ProjectSession(p)
    model = s.simulation
    model.refresh(p)
    model.confirm(p, Confirmation(compatible=True))
    result = model.refresh(p)
    assert result.acoustic and result.electrical
    for i, load in enumerate(loads):
        s.transform_symbol(load.component_id, (20, i * 10))
        s.transform_symbol(load.component_id)
    g = s.place_symbol(Tool.G, (24, 1))
    s.delete_symbol(g)
    assert model.refresh(s.project) is result
    assert s.project.active_version.circuit is p.active_version.circuit
    loose = s.place_symbol(Tool.L, (0, 15))
    partial = model.refresh(s.project)
    assert partial.inactive == (loose,) and partial.electrical
    assert partial.acoustic and partial.acoustic.total and result.acoustic.total
    assert_array_equal(
        partial.electrical.input_impedance_ohm, result.electrical.input_impedance_ohm
    )
    assert_array_equal(partial.acoustic.total.values, result.acoustic.total.values)
    s.delete_symbol(loads[0].component_id)
    assert all(
        a.definition is b.definition
        for a, b in zip(p.drivers, s.project.drivers, strict=True)
    )
    assert loads[0] not in s.project.active_version.circuit.components


def test_wired_ground_deletion_preserves_return() -> None:
    s = ProjectSession(example())
    before = s.project.active_version
    assert before.layout
    ground = before.layout.grounds[0]
    s.delete_symbol(ground.owner)
    after = s.project.active_version
    assert after.circuit is before.circuit
    assert after.layout and after.layout.grounds == before.layout.grounds[1:]
    assert after.layout.junctions[:-1] == before.layout.junctions
    end = after.layout.junctions[-1]
    assert end.position == ground.position and end.node == before.circuit.ground_node_id
    assert after.layout.routes[1].end.owner == end.owner
    assert after.layout.routes[1] == replace(
        before.layout.routes[1], end=after.layout.routes[1].end
    )
    assert after.layout.routes[2:] == before.layout.routes[2:]


@pytest.mark.parametrize(
    "angle,alternative", [(0, 270), (90, 180), (180, 90), (270, 0)]
)
def test_driver_orientation_roundtrip(
    tmp_path: Path, angle: int, alternative: int
) -> None:
    from dataclasses import replace

    from loudspeakerstudio.models.schematic import Layout

    p, loads = crossover(2)
    driver = loads[0]
    assert driver.driver_id
    p = p.set_polarity(
        p.active_version.version_id, driver.driver_id, m.Polarity.INVERTED
    )
    s = ProjectSession(p)
    layout = Layout.inventory(p.active_version.circuit)
    layout = replace(
        layout, parts=tuple(replace(part, rotation=angle) for part in layout.parts)
    )
    s.set_layout(layout)
    s.duplicate_version()
    path = tmp_path / "angles.lss"
    s.save(path)
    s.open_project(path)
    v = s.project.active_version
    assert v.layout == layout
    before = s.simulation.refresh(s.project)
    assert before.electrical
    for expected in (alternative, angle):
        s.transform_symbol(driver.component_id)
        now = s.project.active_version
        assert now.layout and now.circuit is v.circuit
        assert now.polarity_for(driver.driver_id) == m.Polarity.INVERTED
        assert (
            next(
                part.rotation
                for part in now.layout.parts
                if part.owner == driver.component_id
            )
            == expected
        )
        assert s.simulation.refresh(s.project) is before
    assert s.project.active_version == v
