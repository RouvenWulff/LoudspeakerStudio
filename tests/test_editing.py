"""Cross-version editing transactions and ideal circuit references."""

import json
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np
import pytest
from test_live_spatial import AX, fixture
from test_network import A, B, C, F, G, cap, circuit, coil, r, source
from test_sonogram import row, sample_db
from test_wire_moves import series_pair

from loudspeakerstudio.application.component_fields import component
from loudspeakerstudio.application.project_files import load_project
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import elements, reference_axis
from loudspeakerstudio.models import Capacitor, Inductor, Resistor
from loudspeakerstudio.models import ComponentState as State
from loudspeakerstudio.simulation import NetworkError, solve_network
from loudspeakerstudio.simulation.sonogram import Difference, Sonogram


@pytest.mark.parametrize("part", [r("R", 4, A, B), coil(A, B), cap(A, B)])
def test_exact_states(part: Resistor | Inductor | Capacitor) -> None:
    load = r("Load", 8, B, G)
    drive = source()
    shunt = r("Parallel", 6)
    assert part.state == State.ACTIVE
    run = solve_network(
        circuit(drive, replace(part, state=State.BYPASSED), load, shunt), F
    )
    np.testing.assert_allclose(
        run.branch_currents_a[load.component_id], 1.5, rtol=2e-14
    )
    np.testing.assert_allclose(
        run.branch_currents_a[drive.component_id], -3.5, rtol=2e-14
    )
    opened = replace(part, state=State.OPEN_CIRCUIT)
    run = solve_network(circuit(drive, opened, load, shunt), F)
    assert load.component_id not in run.branch_currents_a
    np.testing.assert_allclose(
        run.branch_currents_a[drive.component_id], -2, rtol=2e-14
    )
    for state in (State.OPEN_CIRCUIT, State.BYPASSED):
        branch = replace(part, state=state, negative_node_id=G)
        net = circuit(drive, branch, shunt)
        if state == State.OPEN_CIRCUIT:
            np.testing.assert_allclose(
                solve_network(net, F).branch_currents_a[drive.component_id],
                -2,
                rtol=2e-14,
            )
        else:
            with pytest.raises(NetworkError) as err:
                solve_network(net, F)
            assert err.value.code == "shorted_source"


def test_redundant_and_multiple() -> None:
    bypass = State.BYPASSED
    parts = [
        replace(c, state=bypass) for c in (coil(A, B), cap(B, C), r("Bridge", 1, C, A))
    ]
    parts.extend([replace(r(name, 1), state=State.OPEN_CIRCUIT) for name in ("X", "Y")])
    load = r("Load", 8, C, G)
    result = solve_network(circuit(source(), *parts, load), F)
    np.testing.assert_allclose(
        result.branch_currents_a[load.component_id], 1.5, rtol=2e-14
    )


def test_partial_driven() -> None:
    s = ProjectSession(fixture(2, [AX]))
    s.simulation.direction = reference_axis(s.project)
    drivers = elements(s.project)
    part = next(
        c
        for c in s.project.active_version.circuit.components
        if isinstance(c, Inductor)
    )
    s.set_component_state(part.component_id, State.OPEN_CIRCUIT)
    current = s.simulation.refresh(s.project)
    assert current.acoustic and current.acoustic.total
    assert set(current.acoustic.individuals) == {
        next(d.component_id for d in drivers if d.reference == "D1")
    }
    s.undo()
    current = s.simulation.refresh(s.project)
    assert current.acoustic and len(current.acoustic.individuals) == 2


def test_move_delete_and_restore(tmp_path: Path) -> None:
    s, c, rid = series_pair()
    s.save(tmp_path / "original.lss")
    first = s.project
    s.set_reference()
    s.move_symbols({c}, (1, 0), disconnect=True)
    moved = s.project
    s.delete_selection({c, rid}, set())
    s.undo()
    assert s.project == moved
    s.undo()
    assert s.project == first and not s.modified
    s.redo()
    assert s.modified and s.project == moved
    s.restore_reference()
    assert s.reference is None and s.project == first
    s.undo()
    assert s.project == moved and s.reference is None
    s.redo()
    assert s.project == first
    s.undo()
    s.set_component_state(c, State.OPEN_CIRCUIT)
    assert not s.history.future


def test_boundaries_and_budget(tmp_path: Path) -> None:
    s, c, _ = series_pair()
    initial = s.project
    with patch(
        "loudspeakerstudio.application.editing.monotonic",
        side_effect=[0, 0.2, 0.3, 1, 1.1, 1.2],
    ):
        s.step_component(c, "E12", 5)
        s.step_component(c, "E12", 1)
        s.save(tmp_path / "saved.lss")
        saved = s.project
        s.step_component(c, "E12", 1)
        s.step_component(c, "E12", 1)
        s.set_reference()
        s.step_component(c, "E12", 1)
        s.clear_reference()
        s.step_component(c, "E12", 1)
    for _ in range(4):
        assert s.modified
        s.undo()
    assert s.project == saved and not s.modified
    s.undo()
    assert s.project == initial and s.modified
    for i in range(150):
        s.rename_project(str(i))
    assert len(s.history.past) == 100 and not s.history.future
    s.new_project()
    assert not s.history.past and not s.modified


@pytest.mark.parametrize("state", list(State))
def test_versions_and_schema(state: State, tmp_path: Path) -> None:
    s, c, _ = series_pair()
    original = s.project.active_version
    s.duplicate_version()
    s.set_component_state(c, state)
    path = tmp_path / "test.lss"
    s.set_reference()
    s.compare((original.version_id,))
    s.save(path)
    assert s.reference
    with ZipFile(path) as archive:
        assert json.loads(archive.read("manifest.json"))["schema"] == (
            3 if state == State.ACTIVE else 4
        )
    restored, _ = load_project(path)
    assert restored == s.project
    assert restored.crossover_versions.get(original.version_id) == original
    s.open_project(path)
    assert not s.reference and not s.comparisons and not s.history.past
    s.set_reference()
    s.restore_reference()
    assert not s.modified and not s.history.past
    s.set_component_state(c, State.ACTIVE)
    assert component(s.project.active_version, c) == component(original, c)


def test_version_activation_history_and_safety() -> None:
    s = ProjectSession()
    for _ in range(3):
        s.create_version()
    a, b, c, d = s.project.crossover_versions.versions
    with pytest.raises(ValueError):
        s.compare((d.version_id,))
    with pytest.raises(ValueError):
        s.compare((a.version_id, b.version_id, c.version_id))
    s.compare((a.version_id, b.version_id))
    s.set_reference()
    s.confirm_clear = lambda: False
    s.activate_version(a.version_id)
    assert s.project.active_version == d and s.reference
    s.confirm_clear = lambda: True
    s.activate_version(a.version_id)
    assert not s.reference and s.comparisons == (d.version_id, b.version_id)
    s.rename_version("Other")
    s.activate_version(c.version_id)
    s.undo()
    assert s.project.active_version == a
    s.redo()
    assert s.project.active_version.name == "Other"
    s.delete_version()
    s.undo()
    assert s.project.active_version.version_id == a.version_id


def test_shared_driver_restore() -> None:
    s = ProjectSession(fixture(1, [AX]))
    p = s.project
    s.duplicate_version()
    s.set_reference()
    old = p.drivers[0]
    s.edit_driver_field(old.driver_id, "time_offset_s", "2")
    s.restore_reference()
    assert (
        s.project.crossover_versions.get(p.active_version.version_id)
        == p.active_version
    )
    assert s.project.get_driver(old.driver_id).settings.time_offset_s == 0.002
    uid = elements(s.project)[0].driver_id
    assert uid and uid != old.driver_id
    restored = s.project.get_driver(uid)
    assert restored.settings == old.settings
    assert (
        restored.definition.acoustic_measurements[0]
        is old.definition.acoustic_measurements[0]
    )
    s.undo()
    assert len(s.project.drivers) == 1 and not s.reference


def test_difference_intersection() -> None:
    a = Sonogram({0: row(0, [6] * 3), 10: row(10, [4, 4, -np.inf]), 20: None}, 15)
    b = Sonogram({0: row(0, [2] * 3), 10: row(10, [1] * 3), 20: row(20, [1] * 3)}, 15)
    delta = Difference(a, b)
    assert sample_db(delta, 10) == -1
    assert sample_db(delta, 10, normalized=False) == 3
    for hz, angle in [(10000, 10), (1000, 15), (10, 0), (1000, -10)]:
        assert delta.read(hz, angle, normalized=True, interpolate=True) is None


def test_long_gesture_and_independent_changes() -> None:
    s, c, resistor = series_pair()
    s.gesture_boundary(True)
    with patch(
        "loudspeakerstudio.application.editing.monotonic", side_effect=[0, 2, 2.1, 2.2]
    ):
        s.step_component(c, "E12", 1)
        s.step_component(c, "E12", 1)
        combined = s.project
        s.end_gesture()
        s.step_component(c, "E12", 1)
        s.step_component(resistor, "E12", 1)
    s.undo()
    assert s.project != combined
    s.undo()
    assert s.project == combined
    s.undo()
    assert s.history.past[-1].label == "Place Component"


def test_referenced_measurement_deletion_and_undo() -> None:
    s = ProjectSession(fixture(1, [AX]))
    original = s.project
    target = s.measurement_target(original.drivers[0].driver_id)
    s.set_reference()
    s.confirm_clear = lambda: False
    s.remove_measurements(target, frozenset({0}))
    assert s.project is original and s.reference and not s.modified
    s.confirm_clear = lambda: True
    s.remove_measurements(target, frozenset({0}))
    assert not s.reference and not s.project.drivers[0].definition.acoustic_measurements
    s.undo()
    assert s.project is original and not s.modified and not s.reference
