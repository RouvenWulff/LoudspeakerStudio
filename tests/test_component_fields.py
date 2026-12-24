"""Nominal component editing, version isolation and scientific integration."""

from math import inf, nextafter
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import numpy as np
import pytest
from numpy.testing import assert_allclose
from test_acoustic import CAL
from test_wiring import drawing, pin, routed_network

from loudspeakerstudio import models as m
from loudspeakerstudio.application.component_fields import (
    FIELDS,
    component,
    proposal,
    step_value,
)
from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import Confirmation, elements
from loudspeakerstudio.models.schematic import Target
from loudspeakerstudio.simulation import electrical_response, solve_network


@pytest.mark.parametrize(
    ("name", "digits"),
    [
        ("E6", "10 15 22 33 47 68"),
        ("E12", "10 12 15 18 22 27 33 39 47 56 68 82"),
        (
            "E24",
            "10 11 12 13 15 16 18 20 22 24 27 30 33 36 39 43 47 51 56 62 68 75 82 91",
        ),
    ],
)
@pytest.mark.parametrize("power", [-12, -6, -3, 0, 9])
def test_preferred_values(name: str, digits: str, power: int) -> None:
    row = [float(f"{n}e{power - 1}") for n in digits.split()] + [10.0 ** (power + 1)]
    for i, (lo, hi) in enumerate(zip(row, row[1:], strict=False)):
        assert step_value(lo, name, 1) == hi
        assert step_value(hi, name, -1) == lo
        assert step_value(nextafter(lo, hi), name, -1) == lo
        assert step_value(nextafter(hi, lo), name, 1) == hi
        assert step_value(row[0], name, i) == lo
    assert step_value(row[-1], name, 1 - len(row)) == row[0]


def test_extreme_steps() -> None:
    tiny = nextafter(0, 1)
    assert step_value(tiny, "E24", 1) == 2 * tiny
    assert step_value(2 * tiny, "E24", -1) == tiny
    for value, step in [(tiny, -1), (nextafter(inf, 0), 1), (inf, -1), (0.0, 1)]:
        with pytest.raises(ValueError):
            step_value(value, "E24", step)
    with pytest.raises(ValueError):
        step_value(1, "E48", 1)


@pytest.mark.parametrize(
    ("tool", "text", "si"),
    [
        (Tool.R, "8.234567890123456", 8.234567890123456),
        (Tool.C, "3,745678912345678", 3.745678912345678e-6),
        (Tool.L, "4.125e-1", 0.0004125),
    ],
)
def test_edit_and_version(tool: Tool, text: str, si: float, tmp_path: Path) -> None:
    s = ProjectSession()
    uid = s.place_symbol(tool, (10, 3))
    v = s.project.active_version
    field, *loss = FIELDS[type(component(v, uid))]
    s.edit_component(uid, "reference", " Filter ")
    s.edit_component(uid, field.key, text)
    part = component(s.project.active_version, uid)
    assert part.reference == "Filter" and getattr(part, field.key) == si
    assert field.parse(field.display(si)) == si
    if loss:
        if isinstance(part, m.Inductor):
            assert part.dcr_ohm == 0.30
        else:
            assert getattr(part, loss[0].key) is None
        s.edit_component(uid, loss[0].key, "0")
    s.edit_component(uid, "tolerance_percent", "1,375")
    before = s.project.active_version
    s.duplicate_version()
    assert s.project.active_version.circuit == before.circuit
    s.step_component(uid, "E6", 1)
    s.transform_symbol(uid)
    s.move_symbols({uid}, (3, 2))
    s.connect_wire(pin(drawing(s).parts[0].owner), pin(uid))
    after = component(s.project.active_version, uid)
    assert getattr(after, field.key) > si
    assert getattr(after, "tolerance_percent") == 1.375
    if loss:
        assert getattr(after, loss[0].key) == 0
        s.edit_component(uid, loss[0].key, "")
        assert getattr(component(s.project.active_version, uid), loss[0].key) is None
    s.save(tmp_path / "edited.lss")
    s.edit_component(uid, "tolerance_percent", "0")
    assert s.modified
    assert getattr(component(s.project.active_version, uid), "tolerance_percent") == 0
    s.edit_component(uid, "tolerance_percent", "")
    assert (
        getattr(component(s.project.active_version, uid), "tolerance_percent") is None
    )
    s.open_project(tmp_path / "edited.lss")
    assert not s.modified
    assert (
        getattr(component(s.project.active_version, uid), "tolerance_percent") == 1.375
    )
    s.activate_version(v.version_id)
    assert s.project.active_version == before


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("reference", " V1 "),
        ("reference", ""),
        ("capacitance_f", "1"),
        ("inductance_h", "1e-400"),
        ("inductance_h", "1e9999"),
        ("inductance_h", "1,2.3"),
        ("inductance_h", ""),
        ("inductance_h", "0"),
        ("inductance_h", "-1"),
        ("dcr_ohm", "-0.1"),
        ("tolerance_percent", "-1"),
        ("tolerance_percent", "100"),
        ("tolerance_percent", "nan"),
    ],
)
def test_invalid(key: str, value: str) -> None:
    s = ProjectSession()
    uid = s.place_symbol(Tool.L, (10, 3))
    s = ProjectSession(s.project)
    before = s.project
    with pytest.raises(ValueError):
        s.edit_component(uid, key, value)
    assert before is s.project and not s.modified


def test_assignments_are_atomic() -> None:
    s = ProjectSession()
    events = []
    s.on_change = lambda: events.append(s.project)
    before = s.project
    with pytest.raises(ValueError):
        s.place_symbol(Tool.D, (1234567, 2), create_driver=True)
    with pytest.raises(ValueError):
        s.place_symbol(Tool.D, (10, 3), driver_id=uuid4())
    assert before is s.project and not events
    first = s.place_symbol(Tool.D, (10, 3), create_driver=True)
    assert len(events) == 1
    (d,) = s.project.drivers
    assert d.name == "Driver 1" and d.definition == m.DriverDefinition(
        definition_id=d.definition.definition_id
    )
    assert (
        elements(s.project)[0].driver_id == d.driver_id and proposal(s.project) is None
    )
    other = s.add_driver()
    s.add_driver()
    assert proposal(s.project) == s.project.drivers[1]
    s.assign_driver(first, other)
    assert proposal(s.project) == d
    with pytest.raises(ValueError):
        s.assign_driver(first, uuid4())
    s.create_version()
    assert proposal(s.project) == d
    s.place_symbol(Tool.D, (12, 8))
    assert proposal(s.project) == s.project.drivers[1]
    drivers = s.project.drivers
    s.delete_symbol(elements(s.project)[0].component_id)
    assert s.project.drivers == drivers


@pytest.mark.parametrize("kind", ["R", "RL", "RC", "low2", "high2"])
def test_dividers(kind: str) -> None:
    s = ProjectSession()
    source = drawing(s).parts[0].owner
    ground = Target(drawing(s).grounds[0].owner, "ground")
    f = np.array([20.0, 125.0, 1000.0, 5000.0, 20000.0])
    jw = 2j * np.pi * f
    zl = 0.31 + jw * 0.00082
    zc = 0.085 + 1 / (jw * 6.8e-6)
    high = kind in ("RC", "high2")
    first = s.place_symbol(
        Tool.R if kind == "R" else Tool.C if high else Tool.L, (10, 3)
    )
    s.connect_wire(pin(source), pin(first))
    load = s.place_symbol(Tool.R, (20, 9), 90)
    s.connect_wire(pin(first, True), pin(load))
    s.connect_wire(pin(load, True), ground)
    s.edit_component(source, "voltage_rms_v", "4,25")
    s.edit_component(load, "resistance_ohm", "6.25")
    series = zc if high else zl
    shunt = 6.25 + 0 * jw
    if kind == "R":
        s.edit_component(first, "resistance_ohm", "2.7")
        series = 2.7 + 0 * jw
    if kind.endswith("2"):
        second = s.place_symbol(Tool.L if high else Tool.C, (15, 8), 90)
        # Tap the existing lead instead of retracing its first three steps.
        s.connect_wire((15, 3), pin(second))
        s.connect_wire(
            pin(second, True), Target(s.place_symbol(Tool.G, (15, 15)), "ground")
        )
        shunt = 1 / (1 / 6.25 + 1 / (zl if high else zc))
    parts = s.project.active_version.circuit.components
    for part in parts:
        if isinstance(part, m.Inductor):
            s.edit_component(part.component_id, "dcr_ohm", "")
    missing = solve_network(s.project.active_version.circuit, f)
    for part in parts:
        if isinstance(part, (m.Inductor, m.Capacitor)):
            loss = "dcr_ohm" if isinstance(part, m.Inductor) else "esr_ohm"
            s.edit_component(part.component_id, loss, "0")
    explicit = solve_network(s.project.active_version.circuit, f)
    assert not explicit.diagnostics and bool(missing.diagnostics) == (kind != "R")
    assert np.array_equal(
        explicit.branch_voltages_v[load], missing.branch_voltages_v[load]
    )
    for part in parts:
        if isinstance(part, m.Inductor):
            s.edit_component(part.component_id, "inductance_h", "0.82")
            s.edit_component(part.component_id, "dcr_ohm", "0.31")
        if isinstance(part, m.Capacitor):
            s.edit_component(part.component_id, "capacitance_f", "6.8")
            s.edit_component(part.component_id, "esr_ohm", "0.085")
    solved = solve_network(s.project.active_version.circuit, f)
    assert_allclose(
        electrical_response(solved).input_impedance_ohm,
        series + shunt,
        rtol=3e-12,
        atol=1e-12,
    )
    assert_allclose(
        solved.branch_voltages_v[load] / 4.25,
        shunt / (series + shunt),
        rtol=3e-12,
        atol=1e-12,
    )


@pytest.mark.parametrize("ways", [2, 3])
def test_edited_measured_branches(ways: int, tmp_path: Path) -> None:
    s, _ = routed_network(ways)
    model = s.simulation
    ids = {
        c.reference: c.component_id for c in s.project.active_version.circuit.components
    }
    model.refresh(s.project)
    model.declare(
        [r for d in s.project.drivers for r in d.definition.acoustic_measurements], CAL
    )
    model.confirm(s.project, Confirmation(compatible=True))
    s.edit_component(ids["V"], "voltage_rms_v", "5.66")
    s.edit_component(ids["L"], "inductance_h", "1.23")
    s.edit_component(ids["L"], "dcr_ohm", "0.4")
    s.edit_component(ids["C"], "esr_ohm", "0.1")
    s.set_component_polarity(ids["D1"], m.Polarity.INVERTED)
    current = model.refresh(s.project)
    e, a = current.electrical, current.acoustic
    assert e and a and a.total
    f = e.frequency_hz
    jw = 2j * np.pi * f
    impedances = [
        0.4 + jw * 0.00123,
        0.1 + 1 / (jw * 1e-5),
        jw * 0.00033 + 1 / (jw * 68e-6),
    ]
    total = 0 * jw
    admittance = 0 * jw
    for i, driver in enumerate(s.project.drivers):
        record = driver.definition.impedance_measurement
        assert record and record.phase_deg is not None
        load = np.interp(
            np.log(f),
            np.log(record.frequency_hz),
            record.magnitude_ohm * np.exp(1j * np.radians(record.phase_deg)),
        )
        admittance += 1 / (load + impedances[i])
        ratio = load / (load + impedances[i])
        uid = ids[f"D{i}"]
        assert_allclose(e.drivers[uid].transfer, ratio, rtol=3e-12, atol=1e-12)
        level = 88 + i + 2 * np.log2(f / 1000)
        pressure = 20e-6 * 10 ** (level / 20) * np.exp(-jw * 0.003 + 1j * i * np.pi / 6)
        total += (-2 if i == 1 else 2) * ratio * pressure
    assert_allclose(e.input_impedance_ohm, 1 / admittance, rtol=3e-12, atol=1e-12)
    assert_allclose(a.total.values, total, rtol=3e-12, atol=1e-12)
    path = tmp_path / "passive.lss"
    s.save(path)
    with patch("loudspeakerstudio.application.simulation.calculate") as run:
        for value in ("0", "1", "2", "5", "10", "20", "2.75", ""):
            s.edit_component(ids["C"], "tolerance_percent", value)
            updated = model.refresh(s.project)
            assert updated.electrical and updated.electrical.drivers is e.drivers
            assert updated.electrical.circuit == s.project.active_version.circuit
            assert updated.acoustic is a and s.modified
        run.assert_not_called()
    s.save()
    s.open_project(path)
    restored = s.simulation.refresh(s.project)
    assert restored.acoustic and restored.acoustic.total
    assert np.array_equal(restored.acoustic.total.values, a.total.values)
    s.edit_component(ids["V"], "voltage_rms_v", "0")
    invalid = s.simulation.refresh(s.project)
    assert invalid.problem and not invalid.electrical and not invalid.acoustic


def test_shared_driver_independent_polarities(tmp_path: Path) -> None:
    s, _ = routed_network(2)
    a, b = elements(s.project)
    assert a.driver_id
    original = s.project.active_version
    s.duplicate_version()
    s.assign_driver(b.component_id, a.driver_id)
    assert drawing(s) == original.layout
    model = s.simulation
    model.refresh(s.project)
    model.confirm(s.project, Confirmation(compatible=True))
    blocked = model.refresh(s.project)
    assert blocked.acoustic and not blocked.acoustic.total
    assert "unconfirmed_repeated_driver" in {
        d.code for d in blocked.acoustic.diagnostics
    }
    model.confirm(s.project, Confirmation(compatible=True, repeated=True))
    normal = model.refresh(s.project)
    assert normal.acoustic and normal.acoustic.total
    low = normal.acoustic.individuals[a.component_id].values
    high = normal.acoustic.individuals[b.component_id].values
    s.set_component_polarity(b.component_id, m.Polarity.INVERTED)
    changed = model.refresh(s.project)
    assert changed.acoustic and changed.acoustic.total
    assert_allclose(changed.acoustic.total.values, low - high, rtol=3e-12, atol=1e-12)
    assert changed.electrical and normal.electrical
    assert np.array_equal(
        changed.electrical.input_impedance_ohm, normal.electrical.input_impedance_ohm
    )
    s.save(tmp_path / "shared.lss")
    s.open_project(tmp_path / "shared.lss")
    restored = s.simulation.refresh(s.project)
    assert restored.acoustic and restored.acoustic.total
    assert np.array_equal(restored.acoustic.total.values, changed.acoustic.total.values)
    assert s.project.crossover_versions.get(original.version_id) == original
    drivers = s.project.drivers
    s.delete_symbol(b.component_id)
    assert s.project.drivers == drivers
