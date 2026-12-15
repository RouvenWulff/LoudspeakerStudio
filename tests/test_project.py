"""Project integrity, immutable edits and Phase 1.5 integration cases."""

import subprocess
import sys
from dataclasses import FrozenInstanceError, replace
from uuid import UUID, uuid4

import pytest
from numpy.testing import assert_array_equal

from loudspeakerstudio.models import (
    AcousticMeasurement,
    Circuit,
    CircuitNode,
    CrossoverVersions,
    DriverDefinition,
    DriverElement,
    DriverPolarity,
    DriverSimulationSettings,
    ImpedanceMeasurement,
    MeasurementPlane,
    Polarity,
    Project,
    ProjectDriver,
    Resistor,
    ResolvedDriver,
)


def _measured_driver() -> ProjectDriver:
    acoustic = AcousticMeasurement(
        [63.1, 125],
        [87.2, 89],
        [-12.3, 0],
        angle_deg=17.1,
        plane=MeasurementPlane.HORIZONTAL,
    )
    impedance = ImpedanceMeasurement([50, 100], [6.8, 8.2])
    definition = DriverDefinition(
        acoustic_measurements=[acoustic], impedance_measurement=impedance
    )
    return ProjectDriver(name="Midrange", definition=definition)


def _assigned_project(*drivers: ProjectDriver) -> Project:
    project = Project(drivers=drivers)
    elements = [
        DriverElement(reference=f"D{i}", driver_id=driver.driver_id)
        for i, driver in enumerate(drivers, start=1)
    ]
    return project.set_circuit(
        project.active_version.version_id, Circuit(components=elements)
    )


def _assert_originals(driver: ProjectDriver, original: DriverDefinition) -> None:
    assert driver.definition is original
    (acoustic,) = driver.definition.acoustic_measurements
    impedance = driver.definition.impedance_measurement
    assert impedance is not None
    assert_array_equal(acoustic.frequency_hz, [63.1, 125])
    assert_array_equal(acoustic.spl_db, [87.2, 89])
    assert_array_equal(acoustic.phase_deg, [-12.3, 0])
    assert_array_equal(impedance.frequency_hz, [50, 100])
    assert_array_equal(impedance.magnitude_ohm, [6.8, 8.2])
    assert impedance.phase_deg is None
    assert not acoustic.spl_db.flags.writeable
    assert not impedance.magnitude_ohm.flags.writeable


def test_integration_shared_level_uses_current_project_state() -> None:
    driver = _measured_driver()
    initial = _assigned_project(driver)
    first = initial.active_version.version_id
    before = initial.duplicate_version(first)
    second = before.active_version.version_id
    assert first != second
    previous = before.resolve_driver(driver.driver_id, first)
    settings = DriverSimulationSettings(level_adjustment_db=-1.5)
    after = before.set_driver_settings(driver.driver_id, settings)

    assert after.project_id == initial.project_id
    for version_id in (first, second):
        (element,) = after.crossover_versions.get(version_id).circuit.components
        assert isinstance(element, DriverElement)
        assert element.driver_id == driver.driver_id
        current = after.resolve_driver(element.driver_id, version_id)
        assert current.driver.driver_id == driver.driver_id
        assert current.driver.settings is settings
        assert current.driver.settings.level_adjustment_db == -1.5
        _assert_originals(current.driver, driver.definition)
        old = before.resolve_driver(driver.driver_id, version_id)
        assert old.driver.settings.level_adjustment_db == 0
    assert previous.driver is driver
    assert previous.driver.settings.level_adjustment_db == 0


def test_integration_shared_level_preserves_independent_polarities() -> None:
    driver = _measured_driver()
    project = _assigned_project(driver)
    first = project.active_version.version_id
    project = project.duplicate_version(first)
    second = project.active_version.version_id
    inverted = project.set_polarity(first, driver.driver_id, Polarity.INVERTED)
    assert project.resolve_driver(driver.driver_id, first).polarity is Polarity.NORMAL
    adjusted = inverted.set_driver_settings(
        driver.driver_id, DriverSimulationSettings(level_adjustment_db=2.5)
    )
    for version_id, expected in ((first, Polarity.INVERTED), (second, Polarity.NORMAL)):
        assert (
            inverted.resolve_driver(driver.driver_id, version_id).polarity is expected
        )
        resolved = adjusted.resolve_driver(driver.driver_id, version_id)
        assert resolved.polarity is expected
        assert resolved.driver.settings.level_adjustment_db == 2.5
        _assert_originals(resolved.driver, driver.definition)
    assert adjusted.active_version.version_id == second


def test_integration_shared_definition_has_independent_driver_settings() -> None:
    left = _measured_driver()
    right = ProjectDriver(
        name=left.name,
        definition=left.definition,
        settings=DriverSimulationSettings(level_adjustment_db=3),
    )
    assert left.driver_id != right.driver_id
    project = _assigned_project(left, right)
    version_id = project.active_version.version_id
    adjusted = project.set_driver_settings(
        left.driver_id, DriverSimulationSettings(level_adjustment_db=-2)
    )
    a = adjusted.resolve_driver(left.driver_id, version_id).driver
    b = adjusted.resolve_driver(right.driver_id, version_id).driver
    assert a.driver_id == left.driver_id
    assert b is right
    assert a.settings.level_adjustment_db == -2
    assert b.settings.level_adjustment_db == 3
    assert project.get_driver(left.driver_id).settings.level_adjustment_db == 0
    _assert_originals(a, left.definition)
    _assert_originals(b, left.definition)


def test_integration_version_operations_preserve_shared_data() -> None:
    settings = DriverSimulationSettings(
        level_adjustment_db=-3, time_offset_s=0.002, target_distance_m=1.5
    )
    driver = replace(_measured_driver(), settings=settings)
    initial = _assigned_project(driver)
    first = initial.active_version.version_id
    initial = initial.set_polarity(first, driver.driver_id, Polarity.INVERTED)
    created = initial.create_version()
    second = created.active_version.version_id
    assert created.resolve_driver(driver.driver_id, second).polarity is Polarity.NORMAL
    copied = created.duplicate_version(first)
    third = copied.active_version.version_id
    assert copied.resolve_driver(driver.driver_id, third).polarity is Polarity.INVERTED
    activated = copied.activate_version(first)
    renamed = activated.rename_version(third, "Alternate")
    deleted = renamed.delete_version(first)
    unused = deleted.delete_version(third)
    assert unused.versions_using_driver(driver.driver_id) == ()
    for state in (initial, created, copied, activated, renamed, deleted, unused):
        assert state.project_id == initial.project_id
        (retained,) = state.drivers
        assert retained is driver
        assert retained.settings is settings
        _assert_originals(retained, driver.definition)


def test_integration_unassigned_and_unknown_driver_references() -> None:
    driver = ProjectDriver(name="Bass", definition=DriverDefinition())
    unassigned = DriverElement(reference="D1")
    assigned = DriverElement(reference="D2", driver_id=driver.driver_id)
    initial = Project(drivers=[driver])
    first = initial.active_version.version_id
    circuit = Circuit(components=[unassigned, assigned])
    valid = initial.set_circuit(first, circuit)
    inactive = valid.create_version()
    missing = uuid4()
    invalid = replace(assigned, driver_id=missing)
    for state in (valid, inactive):
        with pytest.raises(ValueError) as error:
            state.set_circuit(first, Circuit(components=[unassigned, invalid]))
        message = str(error.value)
        assert str(first) in message and str(missing) in message
        assert str(assigned.component_id) in message and "D2" in message
        with pytest.raises(ValueError, match="polarity") as error:
            state.set_polarity(first, missing, Polarity.NORMAL)
        assert str(first) in str(error.value) and str(missing) in str(error.value)
        version = state.crossover_versions.get(first)
        assert version.circuit.components == (unassigned, assigned)
        assert not version.driver_polarities
        assert state.drivers == (driver,)


def test_new_project_is_empty_and_has_independent_identities() -> None:
    project = Project()
    other = Project()
    assert project.project_id.int != 0
    assert project.project_id != other.project_id
    assert project.name == "Untitled"
    assert project.notes is None
    assert project.drivers == ()
    version = project.active_version
    assert project.crossover_versions.versions == (version,)
    assert project.crossover_versions.active_version_id == version.version_id
    assert version.version_id != other.active_version.version_id
    assert (version.number, version.name, project.crossover_versions.next_number) == (
        1,
        "Version 1",
        2,
    )
    assert version.circuit == Circuit()
    assert version.driver_polarities == ()
    assert version.polarity_for(uuid4()) is Polarity.NORMAL


def test_metadata_preserves_supplied_text_and_identity() -> None:
    project_id = uuid4()
    initial = Project(project_id=project_id, name="  Test  ", notes="Line 1\nLine 2")
    renamed = initial.rename("  Übernahme  ")
    edited = renamed.with_notes("")
    cleared = edited.with_notes(None)
    assert initial.name == "  Test  "
    assert renamed.notes == initial.notes == "Line 1\nLine 2"
    assert edited.notes == ""
    assert cleared.notes is None
    for state in (renamed, edited, cleared):
        assert state.name == "  Übernahme  "
        assert state.project_id == project_id
        assert state.crossover_versions == initial.crossover_versions


@pytest.mark.parametrize("name", ["", " ", "\t\n"])
def test_blank_project_names_are_invalid(name: str) -> None:
    with pytest.raises(ValueError, match="name"):
        Project(name=name)
    with pytest.raises(ValueError, match="name"):
        Project().rename(name)


def test_invalid_project_fields_are_rejected() -> None:
    with pytest.raises(ValueError, match="project_id"):
        Project(project_id=UUID(int=0))
    with pytest.raises(TypeError, match="project_id"):
        Project(project_id="A")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="name"):
        Project(name=None)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="notes"):
        Project(notes=123)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="drivers"):
        Project(drivers={})  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="drivers"):
        Project(drivers="")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="ProjectDriver"):
        Project(drivers=[DriverDefinition()])  # type: ignore[list-item]
    with pytest.raises(TypeError, match="crossover_versions"):
        Project(crossover_versions=[])  # type: ignore[arg-type]


def test_driver_management_by_id_preserves_order_and_wiring() -> None:
    first = ProjectDriver(name="Bass", definition=DriverDefinition())
    second = ProjectDriver(name="Bass", definition=DriverDefinition())
    empty = Project()
    added = empty.add_driver(first).add_driver(second)
    assert added.drivers == (first, second)
    part = DriverElement(reference="D1", driver_id=first.driver_id)
    wired = added.set_circuit(
        added.active_version.version_id, Circuit(components=[part])
    )
    renamed = wired.rename_driver(first.driver_id, "Left")
    assert renamed.drivers == (replace(first, name="Left"), second)
    assert renamed.active_version.circuit.components == (part,)
    assert renamed.get_driver(second.driver_id) is second
    assert renamed.versions_using_driver(second.driver_id) == ()
    removed = renamed.remove_driver(second.driver_id)
    assert removed.drivers == (renamed.get_driver(first.driver_id),)
    assert removed.project_id == empty.project_id
    assert removed.crossover_versions == wired.crossover_versions
    assert wired.get_driver(first.driver_id).name == "Bass"
    assert empty.drivers == ()


def test_duplicate_ids_rejected_even_with_different_names_and_definitions() -> None:
    driver = _measured_driver()
    duplicate = replace(driver, name="Other", definition=DriverDefinition())
    with pytest.raises(ValueError, match=str(driver.driver_id)):
        Project(drivers=[driver, duplicate])
    project = Project(drivers=[driver])
    with pytest.raises(ValueError, match="Duplicate driver_id"):
        project.add_driver(duplicate)
    assert project.drivers == (driver,)


def test_unknown_ids_are_never_added_or_resolved_by_default() -> None:
    driver = _measured_driver()
    project = _assigned_project(driver)
    missing = uuid4()
    active = project.active_version
    for operation in (
        project.get_driver,
        project.versions_using_driver,
        project.remove_driver,
    ):
        with pytest.raises(KeyError, match=str(missing)):
            operation(missing)
    with pytest.raises(KeyError, match="driver_id"):
        project.update_driver(replace(driver, driver_id=missing))
    with pytest.raises(KeyError, match="driver_id"):
        project.rename_driver(missing, driver.name)
    with pytest.raises(KeyError, match="driver_id"):
        project.set_driver_settings(missing, driver.settings)
    with pytest.raises(KeyError, match="driver_id"):
        project.resolve_driver(missing, active.version_id)
    with pytest.raises(KeyError, match="version_id"):
        project.resolve_driver(driver.driver_id, missing)
    with pytest.raises(KeyError, match="version_id"):
        project.set_circuit(missing, Circuit())
    with pytest.raises(ValueError, match="driver_id"):
        project.get_driver(UUID(int=0))
    with pytest.raises(TypeError, match="driver_id"):
        project.get_driver(driver.name)  # type: ignore[arg-type]
    assert project.drivers == (driver,)
    assert project.active_version == active


def test_wrong_update_types_are_rejected() -> None:
    driver = _measured_driver()
    project = Project(drivers=[driver])
    with pytest.raises(TypeError, match="ProjectDriver"):
        project.update_driver(driver.definition)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="settings"):
        project.set_driver_settings(driver.driver_id, {})  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="driver"):
        ResolvedDriver(driver=None, polarity=Polarity.NORMAL)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="polarity"):
        ResolvedDriver(driver=driver, polarity=1)  # type: ignore[arg-type]


@pytest.mark.parametrize("retain_definition_id", [False, True])
def test_replace_definition_only_for_selected_instance(
    retain_definition_id: bool,
) -> None:
    first = _measured_driver()
    second = ProjectDriver(name=first.name, definition=first.definition)
    initial = _assigned_project(first, second)
    source = initial.active_version.version_id
    copied = initial.duplicate_version(source)
    copy = copied.active_version.version_id
    before = copied.set_polarity(copy, first.driver_id, Polarity.INVERTED)
    new_id = first.definition.definition_id if retain_definition_id else uuid4()
    replacement = DriverDefinition(definition_id=new_id)
    after = before.update_driver(replace(first, definition=replacement))
    assert after.project_id == before.project_id
    assert after.crossover_versions == before.crossover_versions
    for version_id, expected in ((source, Polarity.NORMAL), (copy, Polarity.INVERTED)):
        current = after.resolve_driver(first.driver_id, version_id)
        assert current.driver.driver_id == first.driver_id
        assert current.driver.definition is replacement
        assert current.driver.settings is first.settings
        assert current.polarity is expected
        assert current.driver.definition.acoustic_measurements == ()
        assert current.driver.definition.impedance_measurement is None
        other = after.resolve_driver(second.driver_id, version_id)
        assert other.driver is second
        _assert_originals(other.driver, first.definition)
        old = before.resolve_driver(first.driver_id, version_id)
        _assert_originals(old.driver, first.definition)


def test_project_construction_checks_inactive_versions_and_all_references() -> None:
    missing = uuid4()
    versions = CrossoverVersions.initial()
    first = versions.active_version
    circuit = Circuit(components=[DriverElement(reference="D1", driver_id=missing)])
    invalid = versions.update(replace(first, circuit=circuit)).create()
    with pytest.raises(ValueError, match=str(missing)):
        Project(crossover_versions=invalid)
    polarity = versions.set_polarity(first.version_id, missing, Polarity.INVERTED)
    with pytest.raises(ValueError, match="polarity"):
        Project(crossover_versions=polarity.create())
    project = Project(crossover_versions=versions.create())
    with pytest.raises(ValueError, match=str(missing)):
        project.update_version(polarity.active_version)
    assert project.crossover_versions.get(first.version_id) == first


def test_removal_requires_clearing_every_reference_including_inactive_ones() -> None:
    driver = _measured_driver()
    key = driver.driver_id
    initial = Project(drivers=[driver])
    first = initial.active_version.version_id
    left = DriverElement(reference="D1", driver_id=key)
    right = DriverElement(reference="D2", driver_id=key)
    wired = initial.set_circuit(first, Circuit(components=[left, right]))
    project = wired.create_version()
    second = project.active_version.version_id
    project = project.set_polarity(second, key, Polarity.NORMAL).create_version()
    assert [v.version_id for v in project.versions_using_driver(key)] == [first, second]
    with pytest.raises(ValueError) as error:
        project.remove_driver(key)
    assert all(str(identity) in str(error.value) for identity in (key, first, second))
    with pytest.raises(ValueError, match=str(first)):
        wired.create_version().remove_driver(key)
    released = project.set_circuit(
        first, Circuit(components=[replace(left, driver_id=None)])
    )
    with pytest.raises(ValueError, match=str(second)):
        released.remove_driver(key)
    (polarity_only,) = released.versions_using_driver(key)
    assert polarity_only.driver_polarities == (
        DriverPolarity(driver_id=key, polarity=Polarity.NORMAL),
    )
    cleared = released.update_version(replace(polarity_only, driver_polarities=()))
    assert cleared.versions_using_driver(key) == ()
    removed = cleared.remove_driver(key)
    assert removed.drivers == ()
    assert removed.crossover_versions == cleared.crossover_versions
    assert project.get_driver(key) is driver
    assert project.crossover_versions.get(first).circuit.components == (left, right)


def test_releasing_one_driver_keeps_other_assignments_and_polarities() -> None:
    first = _measured_driver()
    second = ProjectDriver(name=first.name, definition=first.definition)
    project = _assigned_project(first, second)
    version_id = project.active_version.version_id
    for driver in (first, second):
        project = project.set_polarity(version_id, driver.driver_id, Polarity.INVERTED)
    original = project.active_version
    assert project.versions_using_driver(first.driver_id) == (original,)
    with pytest.raises(ValueError, match=str(version_id)):
        project.remove_driver(first.driver_id)
    left, right = original.circuit.components
    assert isinstance(left, DriverElement)
    unassigned = replace(left, driver_id=None)
    edited = project.set_circuit(version_id, Circuit(components=[unassigned, right]))
    assert edited.active_version.driver_polarities == original.driver_polarities
    remaining = tuple(
        entry
        for entry in original.driver_polarities
        if entry.driver_id != first.driver_id
    )
    released = edited.update_version(
        replace(edited.active_version, driver_polarities=remaining)
    )
    after = released.remove_driver(first.driver_id)
    assert after.drivers == (second,)
    assert after.active_version.circuit.components == (unassigned, right)
    assert (
        after.resolve_driver(second.driver_id, version_id).polarity is Polarity.INVERTED
    )
    assert project.active_version.circuit.components == (left, right)


def test_version_management_protects_numbering_history_and_activation() -> None:
    initial = Project()
    first = initial.active_version.version_id
    created = initial.create_version()
    second = created.active_version.version_id
    assert created.active_version.number == 2
    copied = created.duplicate_version(first)
    third = copied.active_version.version_id
    assert third not in (first, second)
    assert copied.active_version.number == 3
    renamed = copied.activate_version(second).rename_version(first, "Original")
    assert renamed.active_version.version_id == second
    assert renamed.crossover_versions.get(first).name == "Original"
    deleted = renamed.delete_version(second)
    assert deleted.active_version.version_id == first
    remaining = deleted.delete_version(third)
    assert remaining.crossover_versions.next_number == 4
    with pytest.raises(ValueError, match="number"):
        remaining.update_version(replace(remaining.active_version, number=2))
    with pytest.raises(ValueError, match="last"):
        remaining.delete_version(first)
    next_project = remaining.duplicate_version(first)
    assert next_project.active_version.name == "Version 4"
    assert [v.number for v in next_project.crossover_versions.versions] == [1, 4]
    assert next_project.crossover_versions.next_number == 5
    fallback = next_project.activate_version(first).delete_version(first)
    assert fallback.active_version == next_project.active_version
    assert fallback.create_version().active_version.number == 5
    assert initial.crossover_versions.next_number == 2


def test_duplicate_can_be_rewired_without_changing_original() -> None:
    driver = _measured_driver()
    source = Project(drivers=[driver])
    original = source.active_version.version_id
    a, b = CircuitNode(), CircuitNode()
    resistor = Resistor(
        reference="R1",
        resistance_ohm=4,
        positive_node_id=a.node_id,
        negative_node_id=b.node_id,
    )
    speaker = DriverElement(
        reference="D1", driver_id=driver.driver_id, positive_node_id=b.node_id
    )
    circuit = Circuit(nodes=[a, b], components=[resistor, speaker])
    source = source.set_circuit(original, circuit)
    copied = source.duplicate_version(original)
    copy = copied.active_version.version_id
    assert copied.active_version.circuit == circuit
    changed = replace(resistor, resistance_ohm=8, negative_node_id=None)
    edited = copied.set_circuit(copy, replace(circuit, components=[changed, speaker]))
    assert edited.active_version.circuit.components == (changed, speaker)
    assert edited.active_version.circuit.nodes == (a, b)
    assert edited.crossover_versions.get(original).circuit == circuit
    assert copied.active_version.circuit.components == (resistor, speaker)
    assert edited.get_driver(driver.driver_id) is driver


def test_external_inputs_and_derived_values_cannot_mutate_project() -> None:
    driver = _measured_driver()
    drivers = [driver]
    project = Project(drivers=drivers)
    drivers.clear()
    assert project.drivers == (driver,)
    with pytest.raises(TypeError):
        project.drivers[0] = driver  # type: ignore[index]
    with pytest.raises(FrozenInstanceError):
        setattr(project, "project_id", uuid4())
    resolved = project.resolve_driver(
        driver.driver_id, project.active_version.version_id
    )
    with pytest.raises(FrozenInstanceError):
        setattr(resolved, "polarity", Polarity.INVERTED)
    with pytest.raises(FrozenInstanceError):
        setattr(resolved.driver.settings, "level_adjustment_db", 1)
    with pytest.raises(ValueError):
        resolved.driver.definition.acoustic_measurements[0].spl_db[0] = 0
    _assert_originals(project.get_driver(driver.driver_id), driver.definition)


def test_project_operations_are_independent_of_qt_and_services() -> None:
    program = """
import sys
from loudspeakerstudio.models import Project, ProjectDriver, DriverDefinition, Polarity
driver = ProjectDriver(name="Left", definition=DriverDefinition())
project = Project().add_driver(driver)
key = project.active_version.version_id
project = project.set_polarity(key, driver.driver_id, Polarity.INVERTED)
project = project.duplicate_version(key)
project.resolve_driver(driver.driver_id, key)
print(*sys.modules, sep="\\n")
"""
    result = subprocess.run(
        [sys.executable, "-I", "-c", program],
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    forbidden = {
        "PySide6",
        "pyqtgraph",
        "sqlite3",
        "loudspeakerstudio.application",
        "loudspeakerstudio.io",
        "loudspeakerstudio.persistence",
        "loudspeakerstudio.simulation",
        "loudspeakerstudio.ui",
    }
    assert not forbidden.intersection(result.stdout.splitlines())
