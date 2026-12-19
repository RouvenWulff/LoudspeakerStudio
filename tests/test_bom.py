"""Canonical specifications, structural connection status and purchasing output."""

import csv
from io import StringIO

import pytest
from pytestqt.qtbot import QtBot
from test_export import pages
from test_live_spatial import AX, fixture
from test_wire_moves import series_pair

from loudspeakerstudio.application.bom import SORTS, bill
from loudspeakerstudio.models import (
    Capacitor,
    Circuit,
    ComponentState,
    Inductor,
    Project,
    Resistor,
)
from loudspeakerstudio.ui.bom_pdf import purchasing_pdf


def inventory(count: int = 0) -> Project:
    p = Project()
    parts: list[Resistor | Inductor | Capacitor] = [
        Resistor(reference="R1", resistance_ohm=10),
        Resistor(reference="R3", resistance_ohm=10.0),
        Resistor(reference="R10", resistance_ohm=2),
        Resistor(reference="R2", resistance_ohm=10, tolerance_percent=0),
        Resistor(reference="R4", resistance_ohm=10.000000000000002),
        Inductor(reference="L1", inductance_h=0.001),
        Inductor(reference="L2", inductance_h=1000e-6, dcr_ohm=0),
        Inductor(reference="L3", inductance_h=1e-3),
        Inductor(reference="L4", inductance_h=1e-3, dcr_ohm=0.23),
        Capacitor(reference="C1", capacitance_f=1.5e-6),
        Capacitor(reference="C2", capacitance_f=1.5e-6, esr_ohm=0),
        Capacitor(reference='  =Δ";,\nµ', capacitance_f=1.5e-6, esr_ohm=0.5),
        *(Resistor(reference=f"R{n + 20}", resistance_ohm=10) for n in range(count)),
    ]
    return p.set_circuit(p.active_version.version_id, Circuit(components=parts))


def test_grouping() -> None:
    p = inventory()
    b = bill(p, sort=SORTS[1])
    assert len(b.lines) == 10 and b.count == 12
    assert b.lines[-4].names == ("R1", "R3")
    assert b.lines[-3].names == ("R2",)
    assert b.lines[-1].names == ("R10",)
    assert b.table()[-4][:2] == ["2", "4"]
    assert b.table()[-4][8] == "" and b.table()[-3][8] == "0"
    assert b.lines[-4].disconnected == ("R1", "R3")
    assert len(b.table(frozenset({"ESR (Ω)", "Tolerance (%)", "DCR (Ω)"}))) == 11
    assert bill(p, sort=SORTS[2]).lines[-4].names == ("R10",)
    for count in (1, 3, 200):
        individual = bill(p, speakers=count, group=False)
        assert len(individual.lines) == 12
        assert all(row[:2] == ["1", str(count)] for row in individual.table()[1:])
    for count in (-1, 0):
        with pytest.raises(ValueError):
            bill(p, speakers=count)


def test_states_and_versions() -> None:
    s, c, r = series_pair()
    s.duplicate_version()
    version = s.project.crossover_versions.versions[0]
    start = bill(s.project)
    assert all(not line.disconnected for line in start.lines)
    s.set_component_state(c, ComponentState.OPEN_CIRCUIT)
    s.set_component_state(r, ComponentState.BYPASSED)
    assert bill(s.project).excluded == 2 and bill(s.project).count == 0
    b = bill(s.project, inactive=True)
    assert [line.spec.nominal for line in b.lines] == [
        line.spec.nominal for line in start.lines
    ]
    assert [line.spec.state for line in b.lines] == ["Open Circuit", "Bypassed"]
    for hidden in (frozenset[str](), frozenset({"Designations"})):
        table = b.table(hidden)
        assert not {"State", "Disconnected"}.intersection(table[0])
        assert "Open Circuit" in " ".join(table[1])
        assert "Bypassed" in " ".join(table[2])
    assert not any(line.disconnected for line in b.lines)
    assert bill(s.project.activate_version(version.version_id)) == start
    p = fixture(1, [AX])
    d = p.drivers[0]
    p = p.rename_driver(d.driver_id, 'Über "音", Ω')
    assert bill(p, drivers=True).count == bill(p).count + 1
    assert 'Über ""音"", Ω' in bill(p, drivers=True).csv_bytes().decode()


@pytest.mark.parametrize("delimiter", [";", ",", "\t"])
@pytest.mark.parametrize("decimal", [".", ","])
def test_csv(delimiter: str, decimal: str) -> None:
    b = bill(inventory())
    data = b.csv_bytes(delimiter=delimiter, decimal=decimal)
    rows = list(
        csv.reader(StringIO(data.decode("utf-8"), newline=""), delimiter=delimiter)
    )
    assert rows == b.table(decimal=decimal, spreadsheet=True)
    assert rows[1][3:5] == ["1" + decimal + "5", "µF"]
    assert any(row[5] == "'  =Δ\";,\nµ" for row in rows)
    assert any(row[3] == "10" + decimal + "000000000000002" for row in rows)


@pytest.mark.parametrize("paper", ["A4", "US Letter"])
def test_pages(qtbot: QtBot, paper: str) -> None:
    b = bill(inventory(100), group=False)
    data = purchasing_pdf("Über Δ", b, frozenset(), paper, True, ",")
    sheets = pages(data, False)
    assert len(sheets) > 1
    for i, text in enumerate(sheets, 1):
        assert f"Page {i}" in text and "Value" in text and "Total" in text, text
    assert "R119" in sheets[-1]
    grouped = bill(inventory(100))
    assert "R119" in "".join(
        pages(
            purchasing_pdf("Δ", grouped, frozenset(), paper, False, ".", landscape=True)
        )
    ).replace("\r\n", "")
