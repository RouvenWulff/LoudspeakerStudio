"""Driver field conversion and integration with immutable project state."""

import sys
from dataclasses import fields, replace
from uuid import uuid4

import pytest

from loudspeakerstudio.application.driver_fields import (
    ADJUSTMENTS,
    PARAMETERS,
    display_fields,
)
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import (
    AcousticMeasurement,
    Circuit,
    DriverDefinition,
    DriverElement,
    DriverSimulationSettings,
    ImpedanceMeasurement,
    MeasurementMetadata,
    Polarity,
    Project,
    ProjectDriver,
    ThieleSmallParameters,
)


def test_empty_driver_identity_and_names() -> None:
    session = ProjectSession()
    initial = session.project
    first = session.add_driver()
    second = session.add_driver()
    assert session.modified
    assert not initial.drivers
    driver = session.project.get_driver(first)
    assert driver.name == "Driver 1"
    assert driver.definition == DriverDefinition(
        definition_id=driver.definition.definition_id
    )
    assert driver.settings == DriverSimulationSettings()
    session.rename_driver(second, driver.name)
    assert session.project.get_driver(second).name == driver.name
    copy = session.duplicate_driver(first)
    another = session.duplicate_driver(first)
    names = {session.project.get_driver(i).name for i in (first, copy, another)}
    assert len(names) == 3
    session.remove_driver(second)
    assert session.project.get_driver(first) is driver
    assert session.project.crossover_versions is initial.crossover_versions


def test_measurements_settings_and_assignments(monkeypatch: pytest.MonkeyPatch) -> None:
    metadata = MeasurementMetadata(original_filename="a.frd", distance_m=3.1)
    response = AcousticMeasurement([30, 50], [81, 92], [-395, 721], metadata=metadata)
    impedance = ImpedanceMeasurement([15], [6.8])
    definition = DriverDefinition(
        manufacturer="Fixture",
        model="Test",
        classification="Custom",
        notes="Line one\nLine two",
        thiele_small=ThieleSmallParameters(qts=0.41),
        acoustic_measurements=[response],
        impedance_measurement=impedance,
    )
    driver = ProjectDriver(name="Left", definition=definition)
    key = driver.driver_id
    initial = Project(drivers=[driver])
    first = initial.active_version.version_id
    component = DriverElement(reference="D1", driver_id=key)
    assigned = initial.set_circuit(first, Circuit(components=[component]))
    project = assigned.duplicate_version(first).set_polarity(
        first, key, Polarity.INVERTED
    )
    session = ProjectSession()
    monkeypatch.setattr(session, "_project", project)
    session.edit_driver_field(key, "level_adjustment_db", "-2,25")
    session.edit_driver_field(key, "time_offset_s", "-0.31")
    session.edit_driver_field(key, "target_distance_m", "2.5")
    session.rename_driver(key, "Right")
    copied_id = session.duplicate_driver(key)
    copy = session.project.get_driver(copied_id)
    assert copy.definition.definition_id != definition.definition_id
    assert copy.definition == replace(
        definition, definition_id=copy.definition.definition_id
    )
    assert copy.settings == DriverSimulationSettings(
        level_adjustment_db=-2.25, time_offset_s=-0.00031, target_distance_m=2.5
    )
    assert not session.project.versions_using_driver(copied_id)
    session.edit_driver_field(copied_id, "notes", "changed")
    session.edit_driver_field(copied_id, "qms", "4")
    session.edit_driver_field(copied_id, "level_adjustment_db", "3")
    session.edit_driver_field(key, "model", "Other")
    updated = session.project.get_driver(copied_id)
    assert updated.definition.model == "Test"
    assert updated.definition.notes == "changed"
    assert updated.definition.acoustic_measurements[0] is response
    assert updated.definition.impedance_measurement is impedance
    assert updated.settings.level_adjustment_db == 3
    assert response.metadata is metadata and metadata.distance_m == 3.1
    assert response.phase_deg is not None and response.phase_deg.tolist() == [-395, 721]
    assert session.project.crossover_versions is project.crossover_versions
    for version in project.crossover_versions.versions:
        resolved = session.project.resolve_driver(key, version.version_id)
        assert resolved.driver.settings == copy.settings
        assert resolved.driver.name == "Right"
        assert resolved.driver.definition == replace(definition, model="Other")
        assert resolved.polarity is version.polarity_for(key)
    before = session.project
    with pytest.raises(ValueError):
        session.remove_driver(key)
    assert session.project is before
    session.remove_driver(copied_id)
    assert session.project.crossover_versions is project.crossover_versions


def test_all_supported_numeric_fields_have_editors() -> None:
    assert {f.key for f in PARAMETERS} == {
        f.name for f in fields(ThieleSmallParameters)
    }
    # The non-numeric policy is edited in the horizontal measurement tab.
    assert {f.key for f in ADJUSTMENTS} | {"horizontal_symmetry"} == {
        f.name for f in fields(DriverSimulationSettings)
    }


@pytest.mark.parametrize(
    ("key", "text", "expected"),
    [
        ("fs_hz", "36,25", 36.25),
        ("re_ohm", "5.60", 5.6),
        ("le_h", ",34", 0.00034),
        ("qms", " 4 ", 4),
        ("qes", ".45", 0.45),
        ("qts", "+3,8e-1", 0.38),
        ("vas_m3", "24.375", 0.024375),
        ("sd_m2", "137,25", 0.013725),
        ("mms_kg", "12.5", 0.0125),
        ("cms_m_per_n", "0.91", 0.00091),
        ("rms_kg_per_s", "1.37", 1.37),
        ("bl_n_per_a", "7.89", 7.89),
        ("xmax_m", "5", 0.005),
        ("xmax_m", "1e309", 1e306),
        ("le_h", "0", 0),
        ("xmax_m", "0.0", 0),
    ],
)
def test_independent_si_references(key: str, text: str, expected: float) -> None:
    session = ProjectSession()
    driver = session.add_driver()
    session.edit_driver_field(driver, key, text)
    params = session.project.get_driver(driver).definition.thiele_small
    assert params is not None
    assert getattr(params, key) == expected
    assert sum(getattr(params, f.name) is not None for f in fields(params)) == 1
    session.edit_driver_field(driver, key, "  ")
    assert (
        session.project.get_driver(driver).definition.thiele_small
        == ThieleSmallParameters()
    )


@pytest.mark.parametrize(
    ("key", "text"),
    [
        ("name", "  "),
        ("time_offset_s", ""),
        ("level_adjustment_db", "\t"),
        ("target_distance_m", "0"),
        ("target_distance_m", "-1"),
        ("fs_hz", "0"),
        ("qts", "-1"),
        ("le_h", "-0.2"),
        ("xmax_m", "-1e-500"),
        ("sd_m2", "1e-321"),
        ("le_h", "1e-322"),
        ("time_offset_s", "1e-322"),
        ("level_adjustment_db", "-1e-325"),
        ("level_adjustment_db", "1e309"),
        ("mms_kg", "1e312"),
        ("qms", "1e999999999999999999999999"),
        ("fs_hz", "9007199254740993"),
        ("le_h", "NaN"),
        ("fs_hz", "Inf"),
        ("level_adjustment_db", "-Infinity"),
        ("re_ohm", "1,23.4"),
        ("qes", "1,2,3"),
        ("qes", "1 000"),
        ("qes", "1_2"),
        ("qts", "1e-"),
        ("xmax_m", "+"),
        ("xmax_m", "."),
        ("vas_m3", "6 l"),
    ],
)
def test_rejected_fields_are_atomic(
    key: str, text: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    session = ProjectSession()
    driver = ProjectDriver(name="A", definition=DriverDefinition())
    before = Project(drivers=[driver])
    monkeypatch.setattr(session, "_project", before)
    with pytest.raises(ValueError):
        session.edit_driver_field(driver.driver_id, key, text)
    assert session.project is before and not session.modified


def test_no_op_unknown_id_and_optional_values(monkeypatch: pytest.MonkeyPatch) -> None:
    session = ProjectSession()
    driver = ProjectDriver(name="A", definition=DriverDefinition())
    before = Project(drivers=[driver])
    monkeypatch.setattr(session, "_project", before)
    for key, text in display_fields(driver).items():
        session.edit_driver_field(driver.driver_id, key, text)
    session.edit_driver_field(driver.driver_id, "time_offset_s", "-0,00")
    with pytest.raises(KeyError):
        session.edit_driver_field(uuid4(), "name", "other")
    with pytest.raises(KeyError):
        session.edit_driver_field(driver.driver_id, "definition_id", str(uuid4()))
    assert session.project is before and not session.modified
    session.edit_driver_field(driver.driver_id, "target_distance_m", "0.123")
    assert session.modified
    session.edit_driver_field(driver.driver_id, "target_distance_m", "")
    assert (
        session.project.get_driver(driver.driver_id).settings.target_distance_m is None
    )


@pytest.mark.parametrize(
    "value",
    [0.0, 5e-324, sys.float_info.min, 0.12345678901234568, 1e17, sys.float_info.max],
)
def test_round_trip_across_all_unit_scales(value: float) -> None:
    for field in PARAMETERS + ADJUSTMENTS:
        assert field.parse(field.display(value)) == value
