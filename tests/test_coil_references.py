"""Independent coil checkpoints, project transactions and offscreen integration."""

import json
from dataclasses import replace
from pathlib import Path
from uuid import UUID, uuid4
from zipfile import ZipFile

import numpy as np
import pytest
from PySide6.QtCore import QLocale
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from test_component_properties import enter, show, wheel
from test_export import pages
from test_network import A, B, G, circuit, r, source
from test_wiring import routed_network
from test_wiring_ui import LEFT

from loudspeakerstudio.application import coils
from loudspeakerstudio.application.bom import bill
from loudspeakerstudio.application.component_fields import component, step_value
from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import Inductor
from loudspeakerstudio.models.circuits import Coil
from loudspeakerstudio.simulation import NetworkError, frequency_grid, solve_network
from loudspeakerstudio.simulation.impedance import component_impedance
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.bom_pdf import print_table, purchasing_pdf
from loudspeakerstudio.ui.graphics_dialog import GraphicsDialog


def part(s: ProjectSession, uid: UUID) -> Inductor:
    current = component(s.project.active_version, uid)
    assert isinstance(current, Inductor)
    return current


@pytest.mark.parametrize(
    ("family", "values"),
    [
        ("Air Core", (0.85, 0.48, 0.30)),
        ("I-Core", (0.45, 0.21, 0.17)),
        ("H-Core", (0.33, 0.17, 0.10)),
    ],
)
def test_one_mh(family: str, values: tuple[float, ...]) -> None:
    for wire, ohm in zip((700, 1000, 1400), values, strict=True):
        coil = Coil(family=family, wire_um=wire)
        ref = coils.lookup(coil, 0.001)
        assert ref and ref.ohm == ohm
        assert ref.tolerance_percent == ref.dcr_tolerance_percent == 3
        assert coils.lookup(coil, float(np.nextafter(0.001, 0))) == ref
        assert coils.lookup(coil, 0.00100000001) is None
        if family == "I-Core" and wire == 1400:
            assert ref.article == "000-2106" and ref.source == "Jantzen Audio"
        else:
            assert ref.article is None and ref.source == "Quint Audio"


def test_whitelist_and_gaps() -> None:
    assert len(coils.REFERENCES) == 38
    for (family, wire, micro), record in coils.REFERENCES.items():
        assert coils.lookup(Coil(family=family, wire_um=wire), micro / 1e6) is record
    for family, inside, expected, lower, upper in (
        ("Air Core", 0.625, 0.225, 0.599, 0.671),
        ("H-Core", 5.45, 0.255, 5.099, 5.601),
    ):
        coil = Coil(family=family, wire_um=1400)
        ref = coils.lookup(coil, inside / 1000)
        assert ref and ref.source == "Interpolation" and ref.ohm == expected
        assert ref.article is None and ref.dcr_tolerance_percent is None
        for outside in (lower, upper):
            assert coils.lookup(coil, outside / 1000) is None
        for other in (
            Coil(family=family, wire_um=700),
            Coil(family="I-Core", wire_um=1400),
        ):
            assert coils.lookup(other, inside / 1000) is None


def test_holdout_error(monkeypatch: pytest.MonkeyPatch) -> None:
    # Temporarily omit each interior point and bridge the two remaining neighbors.
    for series, knots in coils._INTERPOLATION.items():
        for i, micro in enumerate(knots[1:-1], 1):
            with monkeypatch.context() as patch:
                reduced = dict(coils.REFERENCES)
                expected = reduced.pop((*series, micro))
                patch.setattr(coils, "REFERENCES", reduced)
                patch.setitem(coils._INTERPOLATION, series, knots[:i] + knots[i + 1 :])
                estimate = coils.lookup(
                    Coil(family=series[0], wire_um=series[1]), micro / 1e6
                )
                assert estimate and estimate.source == "Interpolation"
                assert estimate.ohm == pytest.approx(expected.ohm, rel=0.023, abs=0)


@pytest.mark.parametrize(("henry", "resistance"), [(0.001, 0.3), (0.000625, 0.225)])
def test_identical_network(henry: float, resistance: float) -> None:
    auto = coils.configure(coils.new_inductor("L1"), "wire_um", "1400")
    auto = replace(
        coils.numeric(auto, "inductance_h", henry),
        positive_node_id=A,
        negative_node_id=B,
    )
    manual = replace(auto, coil=None, dcr_ohm=resistance, tolerance_percent=None)
    f = np.unique(np.concatenate([frequency_grid(), np.geomspace(0.01, 1e6, 4097)]))
    np.testing.assert_array_equal(
        component_impedance(auto, f), component_impedance(manual, f)
    )
    voltage = source()
    load = r("R", 8, B, G)
    first, second = (
        solve_network(circuit(voltage, item, load), f) for item in (auto, manual)
    )
    np.testing.assert_array_equal(first.node_voltages_v[B], second.node_voltages_v[B])
    np.testing.assert_array_equal(
        first.branch_currents_a[auto.component_id],
        second.branch_currents_a[manual.component_id],
    )
    unresolved = coils.numeric(auto, "inductance_h", 0.003)
    assert unresolved.dcr_ohm is None and unresolved.missing_dcr
    with pytest.raises(NetworkError, match="missing_dcr"):
        solve_network(circuit(voltage, unresolved, load), f)
    zero = coils.numeric(unresolved, "dcr_ohm", 0)
    assert not zero.missing_dcr
    assert np.all(component_impedance(zero, f).real == 0)


@pytest.mark.parametrize("loss", [None, 0.0, 0.345])
def test_legacy_opt_in(loss: float | None) -> None:
    old = Inductor(reference="L1", inductance_h=0.001, dcr_ohm=loss)
    updated = coils.numeric(old, "inductance_h", 0.0022)
    assert updated.coil is None and updated.dcr_ohm == loss
    with pytest.raises(ValueError):
        coils.configure(updated, "dcr_link", "auto")
    manual = coils.configure(
        coils.configure(updated, "coil_type", "H-Core"), "wire_um", "700"
    )
    assert manual.dcr_ohm == loss and manual.tolerance_percent is None
    linked = coils.configure(manual, "dcr_link", "auto")
    assert linked.dcr_ohm == 0.53 and linked.tolerance_percent is None
    assert coils.configure(linked, "tolerance_link", "auto").tolerance_percent == 3
    with pytest.raises(ValueError):
        coils.configure(linked, "wire_um", "900")


def test_atomic_edits_and_frozen_project(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    s, _ = routed_network(3)
    uid = s.place_symbol(Tool.L, (17, 3), series=True)
    s.set_reference()
    initial = s.project
    for key, text, dcr in [
        ("coil_type", "H-Core", 0.17),
        ("wire_um", "1400", 0.1),
        ("inductance_h", "5.45", 0.255),
    ]:
        before = s.project
        s.edit_component(uid, key, text)
        after = s.project
        assert part(s, uid).dcr_ohm == dcr
        s.undo()
        assert s.project == before
        s.undo(redo=True)
        assert s.project == after
    assert s.reference and s.reference.project == initial
    frozen = part(s, uid)
    assert frozen.coil and frozen.coil.source == "Interpolation"
    clone = replace(frozen, component_id=uuid4(), reference="L2")
    assert clone.coil == frozen.coil and clone.dcr_ohm == frozen.dcr_ohm
    first = s.project.active_version.version_id
    s.clear_reference()
    s.duplicate_version()
    assert part(s, uid) == frozen
    s.edit_component(uid, "dcr_ohm", "0.45")
    s.edit_component(uid, "tolerance_percent", "")
    s.activate_version(first)
    assert part(s, uid) == frozen
    path = tmp_path / "coil.lss"
    saved = s.project
    s.save(path)
    with ZipFile(path) as archive:
        assert json.loads(archive.read("manifest.json"))["schema"] == 8
    s.new_project()
    monkeypatch.setattr(coils, "REFERENCES", {})
    assert s.open_project(path)
    assert s.project.crossover_versions == saved.crossover_versions
    assert part(s, uid) == frozen
    assert coils.numeric(frozen, "inductance_h", 0.00545) is frozen
    s.edit_component(uid, "inductance_h", "1")
    assert part(s, uid).missing_dcr


def test_properties_and_manual_links(qtbot: QtBot) -> None:
    s = ProjectSession()
    uid = s.place_symbol(Tool.L, (10, 6))
    window = show(qtbot, s)
    canvas = window.crossover.canvas
    item = canvas.symbols[uid]
    item.setSelected(True)
    p = window.crossover.properties
    assert p.dcr_link.isChecked() and p.tolerance_link.isChecked()
    assert "Quint" in p.loss.toolTip()
    for family in ("I-Core", "H-Core", "Air Core"):
        p.coil_type.activated.emit(p.coil_type.findData(family))
        for wire in (700, 1400, 1000):
            p.wire.activated.emit(p.wire.findData(wire))
            current = part(s, uid)
            assert current.coil and current.coil.family == family
            assert current.coil.wire_um == wire
            assert current.dcr_ohm == coils.REFERENCES[family, wire, 1000].ohm
            assert p.dcr_link.isChecked() and p.tolerance_link.isChecked()
    before = s.project
    enter(p.loss, "0.4800")
    p.nominal.setFocus()
    assert s.project is before and p.dcr_link.isChecked()
    p.wire.activated.emit(p.wire.findData(1400))
    enter(p.nominal, "0.625")
    assert "Interpolated" in p.loss.toolTip() and "Interpolated" in item.toolTip()
    assert part(s, uid).dcr_ohm == 0.225 and p.dcr_link.isChecked()
    enter(p.loss, "0.199")
    assert not p.dcr_link.isChecked() and p.tolerance_link.isChecked()
    p.coil_type.activated.emit(p.coil_type.findData("H-Core"))
    enter(p.nominal, "5.45")
    assert part(s, uid).dcr_ohm == 0.199
    p.dcr_link.click()
    assert part(s, uid).dcr_ohm == 0.255
    assert p.dcr_link.isChecked() and "Interpolated" in p.loss.toolTip()
    p.tolerance.activated.emit(p.tolerance.findText("±5%"))
    assert not p.tolerance_link.isChecked() and p.dcr_link.isChecked()
    enter(p.nominal, "1")
    assert part(s, uid).tolerance_percent == 5 and part(s, uid).dcr_ohm == 0.1
    p.tolerance_link.click()
    assert part(s, uid).tolerance_percent == 3
    p.dcr_link.click()
    enter(p.nominal, "3")
    p.dcr_link.click()
    assert part(s, uid).dcr_ohm == 0.1 and not p.dcr_link.isChecked()
    assert canvas.symbols[uid] is item


@pytest.mark.parametrize("series", ["E6", "E12", "E24"])
def test_wheel(qtbot: QtBot, series: str) -> None:
    s = ProjectSession()
    uid = s.place_symbol(Tool.L, (10, 6))
    window = show(qtbot, s)
    canvas = window.crossover.canvas
    item = canvas.symbols[uid]
    item.setSelected(True)
    p = window.crossover.properties
    p.series.setCurrentText(series)
    QApplication.processEvents()
    n = p.nominal
    QTest.mouseClick(n, LEFT)
    n.setCursorPosition(1)
    geometry = n.geometry()
    expected = 0.001
    for steps in (1, -1):
        for _ in range(12):
            wheel(n, steps * 120)
            expected = step_value(expected, series, steps)
            current = part(s, uid)
            assert current.inductance_h == expected
            assert (
                current.coil and current.coil.auto_dcr and current.coil.auto_tolerance
            )
            ref = coils.lookup(current.coil, expected)
            assert current.dcr_ohm == (ref.ohm if ref else None)
            assert ("?" in item.resistance.text()) == (ref is None)
            assert n.hasFocus() and n.cursorPosition() == 1
            assert n is p.nominal and canvas.symbols[uid] is item
            assert n.geometry() == geometry and QApplication.activeModalWidget() is None


@pytest.mark.parametrize("angle", [0, 90, 180, 270])
@pytest.mark.parametrize("theme", [LIGHT, DARK])
def test_captions(qtbot: QtBot, angle: int, theme: Theme) -> None:
    s = ProjectSession()
    uid = s.place_symbol(Tool.L, (10, 6), angle)
    s.place_symbol(Tool.C, (15, 6))
    w = show(qtbot, s)
    w.apply_theme(theme)
    canvas = w.crossover.canvas
    item = canvas.symbols[uid]
    initial = item.sceneBoundingRect()
    anchors = canvas.anchors
    _, (nominal, _), (loss, _) = item.captions
    item.setSelected(True)
    canvas.view._set_hover(item)
    for value in (".0151", "0", "0.65"):
        s.edit_component(uid, "dcr_ohm", value)
        canvas.view.toolbar_zoom(1)
        assert item is canvas.symbols[uid] and item.sceneBoundingRect() == initial
        assert canvas.anchors == anchors
        assert nominal.font() == loss.font() and nominal.brush() == loss.brush()
        if value == "0":
            assert not loss.text()
        else:
            assert (
                loss.text()
                == str(float(value)).replace(".", QLocale.system().decimalPoint())
                + " Ω"
            )
            assert (
                nominal.sceneBoundingRect().bottom()
                <= loss.sceneBoundingRect().top() + 1e-8
            )
            assert not initial.intersects(loss.sceneBoundingRect())


def test_bom_and_pdf(qtbot: QtBot) -> None:
    s = ProjectSession()
    for i, (family, wire) in enumerate(
        [("Air Core", 1400), ("Air Core", 700), ("H-Core", 700)]
    ):
        uid = s.place_symbol(Tool.L, (10, 6 + i * 7))
        s.edit_component(uid, "coil_type", family)
        s.edit_component(uid, "wire_um", str(wire))
        s.edit_component(uid, "inductance_h", "0.625")
        if i:
            s.edit_component(uid, "dcr_ohm", "0.225")
    order = bill(s.project)
    assert len(order.lines) == 3
    for separator, decimal in ((";", ","), (",", "."), ("\t", ".")):
        data = order.csv_bytes(delimiter=separator, decimal=decimal).decode()
        assert "Air Core" in data and "Wire (mm)" in data
        assert data.count("0" + decimal + "225") == 3 and "Interpol" not in data
    table = print_table(order, frozenset(), ".")
    assert "Air Core · 1.4 mm" in table[1][1]
    result = pages(
        purchasing_pdf("Order", order, frozenset(), "A4", False, "."), False
    )[0]
    assert "Core" in result and "0.225" in result
    w = show(qtbot, s)
    dialog = GraphicsDialog(w)
    dialog.format.setCurrentText("PDF")
    content = pages(dialog.encode())[0]
    assert "Ω" in content and "Core" not in content
    dialog.values.setChecked(False)
    assert "Ω" not in pages(dialog.encode())[0]
    dialog.reject()


def test_save_opt_in_and_mixed_versions(tmp_path: Path) -> None:
    from loudspeakerstudio.models import Circuit, Project
    from loudspeakerstudio.persistence.project import needs_upgrade

    old = Project()
    old = old.set_circuit(
        old.active_version.version_id,
        Circuit(
            components=[
                Inductor(reference=f"L{i}", inductance_h=0.001, dcr_ohm=value)
                for i, value in enumerate((None, 0.0, 0.345), 1)
            ]
        ),
    )
    path = tmp_path / "old.lss"
    s = ProjectSession(old)
    s.save(path)
    with ZipFile(path) as archive:
        assert json.loads(archive.read("manifest.json"))["schema"] == 3
    assert s.open_project(path)
    assert s.project.active_version.circuit == old.active_version.circuit
    s.create_version()
    uid = s.place_symbol(Tool.L, (10, 6))
    s.edit_component(uid, "inductance_h", "4.7")
    assert part(s, uid).missing_dcr
    second = s.place_symbol(Tool.L, (16, 6))
    s.edit_component(second, "coil_type", "I-Core")
    s.edit_component(second, "wire_um", "1400")
    assert needs_upgrade(path, s.project)
    s = ProjectSession(
        replace(s.project, enclosures=s.project.enclosures.add_variant())
    )
    edited = s.project
    path = tmp_path / "mixed.lss"
    s.save(path)
    s.new_project()
    assert s.open_project(path) and s.project == edited
    assert part(s, uid).missing_dcr
    assert any("Missing" in row for row in bill(s.project).table())
    resolved = part(s, second)
    assert (
        resolved.coil
        and resolved.coil.article == "000-2106"
        and resolved.dcr_ohm == 0.17
    )
    assert not needs_upgrade(path, s.project)
    with pytest.raises(ValueError):
        s.edit_component(uid, "dcr_link", "manual")


def test_reject_inconsistent_provenance() -> None:
    linked = coils.new_inductor("L1")
    assert linked.coil
    with pytest.raises(ValueError):
        replace(linked.coil, article="000-2106")
    with pytest.raises(ValueError):
        replace(linked.coil, auto_dcr=False)
    with pytest.raises(ValueError):
        replace(linked.coil, revision=None)
    with pytest.raises(ValueError):
        replace(linked, dcr_ohm=None)
    with pytest.raises(ValueError):
        replace(linked, tolerance_percent=None)
