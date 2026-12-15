"""Verify version operations, numbering history and driver data ownership."""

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
    CrossoverVersion,
    CrossoverVersions,
    DriverDefinition,
    DriverElement,
    DriverPolarity,
    DriverSimulationSettings,
    ImpedanceMeasurement,
    Polarity,
    ProjectDriver,
    Resistor,
    ThieleSmallParameters,
    ValueAdjustmentMode,
)


def test_initial_and_new_versions_start_empty_and_neutral() -> None:
    initial = CrossoverVersions.initial()
    first = initial.active_version
    driver_id = uuid4()
    assert tuple(initial.versions) == (first,)
    assert first.version_id == initial.active_version_id
    assert first.version_id.int != 0
    assert (first.number, first.name, initial.next_number) == (1, "Version 1", 2)
    assert first.circuit == Circuit()
    assert first.polarity_for(driver_id) is Polarity.NORMAL
    assert not first.driver_polarities

    partial = Circuit(components=[DriverElement(reference="D1")])
    state = initial.update(replace(first, circuit=partial))
    state = state.set_polarity(first.version_id, driver_id, Polarity.INVERTED)
    created = state.create()
    second = created.active_version
    assert second.version_id != first.version_id
    assert (second.number, second.name, created.next_number) == (2, "Version 2", 3)
    assert second.circuit == Circuit()
    assert second.polarity_for(driver_id) is Polarity.NORMAL
    assert created.get(first.version_id).circuit == partial
    assert created.get(first.version_id).polarity_for(driver_id) is Polarity.INVERTED
    assert initial.active_version.circuit == Circuit()


def test_numbers_survive_deletion_of_highest_version_and_reconstruction() -> None:
    state = CrossoverVersions.initial().create()
    first, second = state.versions
    state = state.duplicate(first.version_id)
    third = state.active_version
    assert (third.number, third.name) == (3, "Version 3")
    state = state.delete(second.version_id)
    assert state.active_version == third
    assert tuple(state.versions) == (first, third)
    state = state.create()
    assert (state.active_version.number, state.active_version.name) == (4, "Version 4")
    state = state.delete(state.active_version_id)
    assert state.next_number == 5
    restored = CrossoverVersions(
        versions=list(state.versions),
        active_version_id=state.active_version_id,
        next_number=state.next_number,
    )
    after = restored.duplicate(first.version_id)
    assert [v.number for v in after.versions] == [1, 3, 5]
    assert after.active_version.name == "Version 5"
    assert restored.create().active_version.number == 5


def test_rename_inactive_version_preserves_content_and_allows_duplicate_names() -> None:
    state = CrossoverVersions.initial()
    first = state.active_version
    driver_id = uuid4()
    circuit = Circuit(components=[DriverElement(reference="D1", driver_id=driver_id)])
    state = state.update(replace(first, circuit=circuit))
    state = state.set_polarity(first.version_id, driver_id, Polarity.INVERTED).create()
    renamed = state.rename(first.version_id, "Version 3")
    assert renamed.active_version == state.active_version
    assert renamed.next_number == state.next_number == 3
    edited = renamed.get(first.version_id)
    assert (edited.name, edited.number) == ("Version 3", 1)
    assert edited.circuit == circuit
    assert edited.polarity_for(driver_id) is Polarity.INVERTED
    assert state.get(first.version_id).name == "Version 1"
    created = renamed.create()
    assert created.active_version.name == edited.name
    assert created.active_version.version_id != edited.version_id
    assert created.active_version.number == 3
    custom = created.rename(created.active_version_id, "  Bass A  ")
    assert custom.active_version.name == "  Bass A  "


def test_activation_changes_only_selection() -> None:
    state = CrossoverVersions.initial().create().create()
    first, _, third = state.versions
    activated = state.activate(first.version_id)
    assert activated.active_version == first
    assert activated.versions == state.versions
    assert activated.next_number == 4
    assert state.active_version == third
    assert activated.activate(first.version_id) == activated


@pytest.mark.parametrize(("removed", "fallback"), [(0, 1), (1, 0), (2, 1)])
def test_active_deletion_uses_collection_order(removed: int, fallback: int) -> None:
    # Deliberately different from number order, with gaps and a custom name.
    versions = [
        CrossoverVersion(number=7, name="Bass"),
        CrossoverVersion(number=2, name="Version 2"),
        CrossoverVersion(number=4, name="Version 4"),
    ]
    state = CrossoverVersions(
        versions=versions,
        active_version_id=versions[removed].version_id,
        next_number=10,
    )
    after = state.delete(state.active_version_id)
    assert after.active_version == versions[fallback]
    assert tuple(after.versions) == tuple(versions[:removed] + versions[removed + 1 :])
    assert after.next_number == 10
    assert state.active_version == versions[removed]


def test_last_version_cannot_be_deleted_even_if_not_version_one() -> None:
    state = CrossoverVersions.initial().create()
    state = state.delete(state.versions[0].version_id)
    with pytest.raises(ValueError, match="last"):
        state.delete(state.active_version_id)
    assert state.active_version.number == 2
    assert state.next_number == 3


def test_duplicate_preserves_topology_and_allows_independent_edits() -> None:
    driver = ProjectDriver(name="Midrange", definition=DriverDefinition())
    feed, output, ground = CircuitNode(), CircuitNode(), CircuitNode()
    resistor = Resistor(
        reference="R1",
        resistance_ohm=3.141,
        tolerance_percent=5,
        adjustment_mode=ValueAdjustmentMode.E12,
        positive_node_id=feed.node_id,
        negative_node_id=output.node_id,
    )
    speaker = DriverElement(
        reference="D1",
        driver_id=driver.driver_id,
        positive_node_id=output.node_id,
        negative_node_id=ground.node_id,
    )
    circuit = Circuit(
        nodes=[feed, output, ground],
        components=[resistor, speaker],
        ground_node_id=ground.node_id,
    )
    state = CrossoverVersions.initial()
    source_id = state.active_version_id
    state = state.update(replace(state.active_version, circuit=circuit, name="Custom"))
    state = state.set_polarity(source_id, driver.driver_id, Polarity.INVERTED)
    duplicated = state.duplicate(source_id)
    copy = duplicated.active_version
    assert copy.version_id != source_id
    assert (copy.name, copy.number) == ("Version 2", 2)
    assert copy.circuit == circuit
    assert copy.circuit.ground_node_id == ground.node_id
    assert tuple(copy.circuit.nodes) == (feed, output, ground)
    part, element = copy.circuit.components
    assert isinstance(part, Resistor) and isinstance(element, DriverElement)
    assert part.component_id == resistor.component_id
    assert part.resistance_ohm == 3.141
    assert part.tolerance_percent == 5
    assert part.adjustment_mode is ValueAdjustmentMode.E12
    assert (part.positive_node_id, part.negative_node_id) == (
        feed.node_id,
        output.node_id,
    )
    assert element.component_id == speaker.component_id
    assert element.driver_id == driver.driver_id
    assert (element.positive_node_id, element.negative_node_id) == (
        output.node_id,
        ground.node_id,
    )
    assert copy.polarity_for(driver.driver_id) is Polarity.INVERTED

    changed = replace(
        part,
        resistance_ohm=8,
        tolerance_percent=None,
        adjustment_mode=ValueAdjustmentMode.FREE,
        negative_node_id=None,
    )
    rewired = replace(
        copy.circuit, components=[changed, replace(element, driver_id=None)]
    )
    edited = duplicated.update(replace(copy, circuit=rewired))
    assert edited.active_version_id == copy.version_id
    assert edited.active_version.circuit.components[0] == changed
    assert edited.get(source_id) == state.active_version
    assert duplicated.active_version.circuit == circuit
    cleared = edited.update(replace(edited.get(source_id), circuit=Circuit()))
    assert cleared.active_version.circuit == rewired
    assert cleared.get(source_id).circuit == Circuit()
    assert cleared.next_number == 3


def test_polarity_edits_are_local_to_a_version_and_driver() -> None:
    left, right = uuid4(), uuid4()
    state = CrossoverVersions.initial()
    first = state.active_version_id
    state = state.set_polarity(first, left, Polarity.INVERTED).duplicate(first)
    second = state.active_version_id
    assert state.active_version.polarity_for(left) is Polarity.INVERTED
    changed = state.set_polarity(first, left, Polarity.NORMAL)
    changed = changed.set_polarity(first, right, Polarity.INVERTED)
    assert changed.active_version_id == second
    assert changed.get(first).polarity_for(left) is Polarity.NORMAL
    assert changed.get(first).polarity_for(right) is Polarity.INVERTED
    assert changed.get(second).polarity_for(left) is Polarity.INVERTED
    assert changed.get(second).polarity_for(right) is Polarity.NORMAL
    assert state.get(first).polarity_for(left) is Polarity.INVERTED
    assert changed.create().active_version.polarity_for(left) is Polarity.NORMAL


def test_project_level_adjustments_survive_version_edits() -> None:
    acoustic = AcousticMeasurement([63.1], [87.2], [-12.3])
    impedance = ImpedanceMeasurement([63.1], [6.8])
    definition = DriverDefinition(
        acoustic_measurements=[acoustic],
        impedance_measurement=impedance,
        thiele_small=ThieleSmallParameters(re_ohm=5.8),
    )
    first = ProjectDriver(name="Midrange", definition=definition)
    other = ProjectDriver(
        name="Midrange",
        definition=definition,
        settings=DriverSimulationSettings(level_adjustment_db=2.5),
    )
    assert first.settings.level_adjustment_db == 0
    adjusted = replace(
        first, settings=replace(first.settings, level_adjustment_db=-1.5)
    )
    assert adjusted.driver_id == first.driver_id
    assert adjusted.definition is other.definition is definition
    assert not hasattr(adjusted.settings, "polarity")
    part = DriverElement(reference="D1", driver_id=adjusted.driver_id)
    state = CrossoverVersions.initial()
    state = state.update(
        replace(state.active_version, circuit=Circuit(components=[part]))
    )
    source = state.active_version_id
    added = state.create()
    copied = added.duplicate(source)
    copy = copied.active_version_id
    changed = copied.set_polarity(copy, adjusted.driver_id, Polarity.INVERTED)
    remaining = changed.delete(added.active_version_id)
    assert remaining.get(source).polarity_for(first.driver_id) is Polarity.NORMAL
    assert remaining.get(copy).polarity_for(first.driver_id) is Polarity.INVERTED
    for version in remaining.versions:
        element = version.circuit.components[0]
        assert isinstance(element, DriverElement)
        assert element.driver_id == first.driver_id
        assert not hasattr(element, "level_adjustment_db")
        assert not hasattr(version, "level_adjustment_db")
        assert not hasattr(version, "settings")
        for setting in version.driver_polarities:
            assert not hasattr(setting, "level_adjustment_db")
    after_delete = remaining.delete(source)
    assert after_delete.active_version_id == copy
    assert after_delete.active_version.circuit.components[0] == part
    assert adjusted.settings.level_adjustment_db == -1.5
    assert other.settings.level_adjustment_db == 2.5
    assert first.settings.level_adjustment_db == 0
    assert adjusted.definition.acoustic_measurements[0] is acoustic
    assert adjusted.definition.impedance_measurement is impedance
    assert_array_equal(acoustic.spl_db, [87.2])
    assert_array_equal(acoustic.phase_deg, [-12.3])
    assert_array_equal(impedance.magnitude_ohm, [6.8])
    assert not acoustic.spl_db.flags.writeable
    assert not impedance.magnitude_ohm.flags.writeable


def test_polarity_and_level_have_no_second_settings_interface() -> None:
    with pytest.raises(TypeError, match="polarity"):
        DriverSimulationSettings(polarity=Polarity.NORMAL)  # type: ignore[call-arg]
    with pytest.raises(TypeError, match="level_adjustment_db"):
        CrossoverVersion(number=1, name="A", level_adjustment_db=1)  # type: ignore[call-arg]


def test_external_lists_cannot_mutate_version_state() -> None:
    setting = DriverPolarity(driver_id=uuid4(), polarity=Polarity.INVERTED)
    entries = [setting]
    version = CrossoverVersion(number=4, name="A", driver_polarities=entries)
    versions = [version]
    state = CrossoverVersions(
        versions=versions, active_version_id=version.version_id, next_number=8
    )
    entries.clear()
    versions.clear()
    assert state.active_version.polarity_for(setting.driver_id) is Polarity.INVERTED
    assert state.create().active_version.number == 8
    with pytest.raises(TypeError):
        state.versions[0] = version  # type: ignore[index]
    with pytest.raises(TypeError):
        version.driver_polarities[0] = setting  # type: ignore[index]
    with pytest.raises(FrozenInstanceError):
        setattr(setting, "polarity", Polarity.NORMAL)
    with pytest.raises(FrozenInstanceError):
        setattr(version, "number", 6)
    with pytest.raises(FrozenInstanceError):
        setattr(state, "next_number", 5)


@pytest.mark.parametrize("name", ["", " ", "\t\n"])
def test_blank_names_are_rejected_without_changing_state(name: str) -> None:
    state = CrossoverVersions.initial()
    with pytest.raises(ValueError, match="name"):
        state.rename(state.active_version_id, name)
    assert state.active_version.name == "Version 1"
    assert state.next_number == 2


def test_unknown_version_operations_fail_without_state_changes() -> None:
    state = CrossoverVersions.initial().create()
    first, second = state.versions
    missing = uuid4()
    for operation in (state.get, state.activate, state.delete, state.duplicate):
        with pytest.raises(KeyError, match="version_id"):
            operation(missing)
    with pytest.raises(KeyError):
        state.rename(missing, "Missing")
    with pytest.raises(KeyError):
        state.set_polarity(missing, uuid4(), Polarity.INVERTED)
    with pytest.raises(KeyError):
        state.update(replace(first, version_id=missing))
    with pytest.raises(ValueError, match="number"):
        state.update(replace(first, number=99))
    assert tuple(state.versions) == (first, second)
    assert state.active_version_id == second.version_id
    assert state.next_number == 3


def test_invalid_collection_states_are_rejected() -> None:
    state = CrossoverVersions.initial().create()
    first, second = state.versions
    with pytest.raises(ValueError, match="at least one"):
        replace(state, versions=[])
    with pytest.raises(ValueError, match="active_version_id"):
        replace(state, active_version_id=uuid4())
    with pytest.raises(ValueError, match="Duplicate version_id"):
        replace(state, versions=[first, replace(second, version_id=first.version_id)])
    with pytest.raises(ValueError, match="Duplicate version number"):
        replace(state, versions=[first, replace(second, number=first.number)])
    for bad in (1, 2):
        with pytest.raises(ValueError, match="next_number"):
            replace(state, next_number=bad)


@pytest.mark.parametrize("bad", [0, -1])
def test_nonpositive_numbers_are_rejected(bad: int) -> None:
    with pytest.raises(ValueError, match="number"):
        CrossoverVersion(number=bad, name="A")
    with pytest.raises(ValueError, match="next_number"):
        replace(CrossoverVersions.initial(), next_number=bad)


@pytest.mark.parametrize("bad", [True, False, 2.0, 2.5, "3", None])
def test_only_integer_numbers_are_accepted(bad: object) -> None:
    with pytest.raises(TypeError, match="number"):
        CrossoverVersion(number=bad, name="A")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="next_number"):
        replace(CrossoverVersions.initial(), next_number=bad)  # type: ignore[arg-type]


def test_duplicate_driver_assignments_and_invalid_polarities_are_rejected() -> None:
    state = CrossoverVersions.initial()
    driver_id = uuid4()
    normal = DriverPolarity(driver_id=driver_id, polarity=Polarity.NORMAL)
    inverted = replace(normal, polarity=Polarity.INVERTED)
    with pytest.raises(ValueError, match="Duplicate.*driver_id"):
        replace(state.active_version, driver_polarities=[normal, inverted])
    with pytest.raises(TypeError, match="polarity"):
        state.set_polarity(state.active_version_id, driver_id, "normal")  # type: ignore[arg-type]
    assert state.active_version.polarity_for(driver_id) is Polarity.NORMAL
    assert not state.active_version.driver_polarities


def test_uuid_validation_on_models_and_operations() -> None:
    nil = UUID(int=0)
    state = CrossoverVersions.initial()
    with pytest.raises(ValueError, match="version_id"):
        replace(state.active_version, version_id=nil)
    with pytest.raises(ValueError, match="active_version_id"):
        replace(state, active_version_id=nil)
    with pytest.raises(ValueError, match="driver_id"):
        state.set_polarity(state.active_version_id, nil, Polarity.NORMAL)
    with pytest.raises(ValueError, match="driver_id"):
        state.active_version.polarity_for(nil)
    with pytest.raises(TypeError, match="version_id"):
        state.activate("Version 1")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="active_version_id"):
        replace(state, active_version_id=None)  # type: ignore[arg-type]


def test_wrong_domain_types_are_rejected() -> None:
    state = CrossoverVersions.initial()
    first = state.active_version
    with pytest.raises(TypeError, match="name"):
        state.rename(first.version_id, None)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="circuit"):
        replace(first, circuit=[])  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="versions"):
        replace(state, versions=[first.circuit])  # type: ignore[list-item]
    with pytest.raises(TypeError, match="driver_polarities"):
        replace(first, driver_polarities=[Polarity.NORMAL])  # type: ignore[list-item]
    with pytest.raises(TypeError, match="driver_polarities"):
        replace(first, driver_polarities={})  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="version"):
        state.update(first.circuit)  # type: ignore[arg-type]


def test_version_management_is_independent_of_qt_and_application_services() -> None:
    program = """
import sys
from uuid import uuid4
from loudspeakerstudio.models import CrossoverVersions, Polarity
state = CrossoverVersions.initial()
state = state.set_polarity(state.active_version_id, uuid4(), Polarity.INVERTED)
state = state.duplicate(state.active_version_id)
state.delete(state.active_version_id)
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
