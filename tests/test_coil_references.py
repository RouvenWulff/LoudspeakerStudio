"""Continuous coil models, project transactions and offscreen integration."""

import json
import math
from dataclasses import replace
from decimal import ROUND_HALF_UP, Decimal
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
from loudspeakerstudio.simulation.coil_resistance import (
    CURVES,
    REVISION,
    Curve,
    estimate,
)
from loudspeakerstudio.simulation.impedance import component_impedance
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.bom_pdf import print_table, purchasing_pdf
from loudspeakerstudio.ui.graphics_dialog import GraphicsDialog


def part(s: ProjectSession, uid: UUID) -> Inductor:
    current = component(s.project.active_version, uid)
    assert isinstance(current, Inductor)
    return current


@pytest.mark.parametrize(
    ("raw", "rounded"),
    [(0.1249999999, 0.12), (0.125, 0.13), (1.005, 1.01), (0.225, 0.23), (0.995, 1.00)],
)
def test_decimal_half_up(raw: float, rounded: float) -> None:
    curve = Curve(0.0001, 0.002, raw, 0.6)
    assert curve.resistance(0.001) == rounded


@pytest.mark.parametrize(
    ("family", "wire", "low", "high", "expected", "coverage"),
    [
        ("Air Core", 700, 0.022, 35.0, 0.91, (20, 39, 77)),
        ("Air Core", 1000, 0.016, 34.0, 0.51, (20, 40, 80)),
        ("Air Core", 1400, 0.025, 22.0, 0.30, (18, 36, 71)),
        ("I-Core", 700, 0.14, 27.0, 0.40, (14, 28, 55)),
        ("I-Core", 1000, 0.14, 15.0, 0.24, (13, 25, 49)),
        ("I-Core", 1400, 0.30, 4.1, 0.14, (7, 14, 28)),
        ("H-Core", 700, 0.70, 39.0, 0.32, (10, 21, 42)),
        ("H-Core", 1000, 0.33, 35.0, 0.17, (13, 25, 49)),
        ("H-Core", 1400, 0.22, 25.0, 0.10, (13, 25, 50)),
    ],
)
def test_model_range(
    family: str,
    wire: int,
    low: float,
    high: float,
    expected: float,
    coverage: tuple[int, ...],
) -> None:
    model = CURVES[family, wire]
    left, right = (float(Decimal(str(v)) / 1000) for v in (low, high))
    assert (model.minimum_h, model.maximum_h) == (left, right)
    assert estimate(family, wire, 0.001) == expected
    for edge, outside in ((left, 0.0), (right, math.inf)):
        near = math.nextafter(edge, outside)
        assert not model.validated(near) and model.validated(edge)
        assert model.resistance(near) == model.resistance(edge)
        assert math.isclose(
            model._continuous(near), model._continuous(edge), rel_tol=2e-15
        )
    for value in (
        0,
        -1,
        np.nan,
        np.inf,
    ):
        assert estimate(family, wire, float(value)) is None
    previous = 0.0
    for point in np.geomspace(left, right, 1001):
        resistance = estimate(family, wire, float(point))
        assert resistance is not None and math.isfinite(resistance)
        assert resistance > 0 and resistance >= previous
        assert Decimal(str(resistance)) % Decimal("0.01") == 0
        mh = float(point) * 1000
        raw = model.scale * mh**model.exponent + model.offset + model.linear * mh
        assert resistance == float(
            Decimal(str(raw)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        )
        assert abs(resistance - raw) <= 0.005 + 1e-14
        previous = resistance
    initial = coils.configure(
        coils.configure(coils.new_inductor("L1"), "coil_type", family),
        "wire_um",
        str(wire),
    )
    supply = source()
    load = r("R", 4, B, G)
    f = np.array([20.0, 1000.0, 20000.0])
    for series, count in zip(("E6", "E12", "E24"), coverage, strict=True):
        h = step_value(left, series, -1)
        hits = 0
        while (h := step_value(h, series, 1)) <= right:
            coil = coils.numeric(initial, "inductance_h", h)
            assert coil.dcr_ohm and coil.dcr_ohm == estimate(family, wire, h)
            assert coil.coil and coil.coil.auto_dcr and coil.tolerance_percent == 3
            connected = replace(coil, positive_node_id=A, negative_node_id=B)
            response = solve_network(circuit(supply, connected, load), f)
            expected_voltage = 12 * 4 / (4 + float(coil.dcr_ohm) + 2j * np.pi * f * h)
            np.testing.assert_allclose(
                response.node_voltages_v[B], expected_voltage, rtol=2e-12, atol=2e-14
            )
            hits += 1
        assert hits == count
        extrapolated = coils.numeric(initial, "inductance_h", h)
        assert extrapolated.dcr_ohm and "extrapolated" in coils.origin(extrapolated)


@pytest.mark.parametrize(
    ("source", "ohm", "article"),
    [
        ("Empirical", 0.5054036208289298, None),
        ("Quint Audio", 0.48, None),
        ("Jantzen Audio", 0.17, "000-2106"),
        ("Interpolation", 0.225, None),
        (None, None, None),
    ],
)
def test_saved_snapshot(
    tmp_path: Path, source: str | None, ohm: float | None, article: str | None
) -> None:
    from loudspeakerstudio.models import Circuit, Project

    snapshot = Coil(
        family="I-Core" if article else "Air Core",
        wire_um=1400 if article or source == "Interpolation" else 1000,
        auto_dcr=True,
        auto_tolerance=True,
        source=source,
        article=article,
        revision="DCR-1" if source == "Empirical" else "2026-12-24.1",
    )
    original = Inductor(
        reference="L1",
        inductance_h=0.000625
        if source == "Interpolation"
        else 0.003
        if not source
        else 0.001,
        dcr_ohm=ohm,
        tolerance_percent=3,
        coil=snapshot,
    )
    p = Project()
    s = ProjectSession(
        p.set_circuit(p.active_version.version_id, Circuit(components=[original]))
    )
    path = tmp_path / "phase-b.lss"
    s.save(path)
    s.new_project()
    assert s.open_project(path)
    uid = original.component_id
    assert part(s, uid) == original
    s.edit_component(uid, "tolerance_percent", "5")
    assert part(s, uid).dcr_ohm == ohm
    s.edit_component(uid, "inductance_h", "1.33")
    new = part(s, uid)
    assert new.coil and new.coil.revision == REVISION and new.coil.article is None
    assert new.dcr_ohm and new.tolerance_percent == 5
    s.undo()
    assert part(s, uid).dcr_ohm == ohm


@pytest.mark.parametrize(
    ("henry", "resistance"),
    [(0.001, 0.30), (0.000625, 0.23)],
)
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
    outside = coils.numeric(auto, "inductance_h", 0.03)
    assert outside.coil and outside.dcr_ohm == 2.30
    unresolved = replace(
        outside, coil=replace(outside.coil, source=None, revision="DCR-1"), dcr_ohm=None
    )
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
    assert linked.dcr_ohm == 0.50 and linked.tolerance_percent is None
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
        ("wire_um", "1400", 0.10),
        ("inductance_h", "5.45", 0.27),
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
    assert frozen.coil and frozen.coil.source == "Empirical"
    clone = replace(frozen, component_id=uuid4(), reference="L2")
    assert clone.coil == frozen.coil and clone.dcr_ohm == frozen.dcr_ohm
    first = s.project.active_version.version_id
    s.clear_reference()
    s.duplicate_version()
    assert part(s, uid) == frozen
    s.edit_component(uid, "dcr_ohm", "0.45123456789")
    assert part(s, uid).dcr_ohm == 0.45123456789
    s.edit_component(uid, "tolerance_percent", "")
    s.activate_version(first)
    assert part(s, uid) == frozen
    path = tmp_path / "coil.lss"
    saved = s.project
    s.save(path)
    with ZipFile(path) as archive:
        assert json.loads(archive.read("manifest.json"))["schema"] == 8
    s.new_project()
    monkeypatch.setattr(coils, "estimate", lambda *_: None)
    assert s.open_project(path)
    assert s.project.crossover_versions == saved.crossover_versions
    assert part(s, uid) == frozen
    assert frozen.dcr_ohm == 0.27
    assert coils.numeric(frozen, "inductance_h", 0.00545) is frozen
    s.edit_component(uid, "inductance_h", "1")
    assert part(s, uid).missing_dcr


@pytest.mark.parametrize(
    ("key", "text", "expected"),
    [
        ("inductance_h", "2.2", 0.80),
        ("coil_type", "I-Core", 0.24),
        ("wire_um", "1400", 0.30),
    ],
)
def test_relink_after_clear(
    tmp_path: Path, key: str, text: str, expected: float
) -> None:
    s = ProjectSession()
    uid = s.place_symbol(Tool.L, (10, 6))
    s.edit_component(uid, "tolerance_percent", "4.5")
    before = part(s, uid)
    s.edit_component(uid, "dcr_ohm", "")
    empty = part(s, uid)
    assert empty.coil and empty.coil.relink_dcr_on_edit and not empty.coil.auto_dcr
    assert empty.dcr_ohm is None and not empty.missing_dcr
    assert not empty.coil.auto_tolerance and empty.tolerance_percent == 4.5
    s.undo()
    assert part(s, uid) == before
    s.undo(redo=True)
    assert part(s, uid) == empty
    path = tmp_path / "cleared.lss"
    s.save(path)
    s.new_project()
    assert s.open_project(path)
    for field, value in (
        ("coil_type", "Air Core"),
        ("wire_um", "1000"),
        ("inductance_h", "1.000"),
    ):
        s.edit_component(uid, field, value)
        assert part(s, uid) == empty
    s.edit_component(uid, key, text)
    linked = part(s, uid)
    assert linked.coil and linked.coil.auto_dcr and not linked.coil.relink_dcr_on_edit
    assert linked.dcr_ohm == expected and linked.coil.revision == REVISION
    assert not linked.coil.auto_tolerance and linked.tolerance_percent == 4.5
    s.undo()
    assert part(s, uid) == empty
    s.undo(redo=True)
    assert part(s, uid) == linked


@pytest.mark.parametrize("value", [0.0, 0.456789123])
def test_manual_value_cancels_pending_link(value: float) -> None:
    empty = coils.numeric(coils.new_inductor("L1"), "dcr_ohm", None)
    manual = coils.numeric(empty, "dcr_ohm", value)
    manual = coils.numeric(manual, "inductance_h", 0.0022)
    manual = coils.configure(manual, "coil_type", "H-Core")
    manual = coils.configure(manual, "wire_um", "1400")
    assert (
        manual.coil and not manual.coil.relink_dcr_on_edit and not manual.coil.auto_dcr
    )
    assert manual.dcr_ohm == value and manual.coil.auto_tolerance
    cleared = coils.numeric(manual, "dcr_ohm", None)
    independent = coils.configure(cleared, "tolerance_link", "manual")
    independent = coils.configure(independent, "tolerance_link", "auto")
    assert independent == cleared
    changed = coils.numeric(cleared, "inductance_h", 0.001)
    assert changed.dcr_ohm == 0.10 and changed.coil and changed.coil.auto_dcr
    outside = coils.numeric(cleared, "inductance_h", 0.05)
    assert not outside.missing_dcr and outside.dcr_ohm == 1.07
    assert coils.numeric(outside, "inductance_h", 0.001) == changed


def test_pending_link_is_distinct_from_legacy_unspecified() -> None:
    settings = Coil(family="Air Core", wire_um=1000)
    old = Inductor(reference="L1", inductance_h=0.001, coil=settings)
    assert coils.numeric(old, "inductance_h", 0.002).dcr_ohm is None
    with pytest.raises(ValueError):
        replace(old, coil=replace(settings, relink_dcr_on_edit=True), dcr_ohm=0)
    with pytest.raises(ValueError):
        replace(settings, relink_dcr_on_edit=True, auto_dcr=True, revision=REVISION)
    legacy = replace(old, coil=None, dcr_ohm=0.45)
    cleared = coils.numeric(legacy, "dcr_ohm", None)
    partial = coils.configure(cleared, "coil_type", "Air Core")
    assert partial.dcr_ohm is None
    assert coils.configure(partial, "wire_um", "1000").dcr_ohm == 0.51


def test_empty_editor_survives_selection_and_redraw(qtbot: QtBot) -> None:
    s = ProjectSession()
    uid = s.place_symbol(Tool.L, (10, 6))
    other = s.place_symbol(Tool.L, (18, 6))
    window = show(qtbot, s)
    canvas = window.crossover.canvas
    p = window.crossover.properties
    canvas.symbols[uid].setSelected(True)
    enter(p.loss, "", confirm=False)
    p.nominal.setFocus()
    QApplication.processEvents()
    assert not p.loss.text() and not p.dcr_link.isChecked()
    assert p.tolerance_link.isChecked() and part(s, uid).dcr_ohm is None
    canvas.symbols[uid].setSelected(False)
    canvas.symbols[other].setSelected(True)
    assert p.loss.text().replace(",", ".") == "0.51"
    canvas.symbols[other].setSelected(False)
    canvas.symbols[uid].setSelected(True)
    window.apply_theme(DARK)
    QApplication.processEvents()
    assert not p.loss.text() and not p.dcr_link.isChecked()
    assert p.dcr_link.isEnabled() and "Cleared" in p.loss.toolTip()
    p.dcr_link.click()
    assert p.dcr_link.isChecked() and part(s, uid).dcr_ohm == 0.51
    enter(p.loss, "")
    enter(p.nominal, "1.00")
    assert not p.loss.text()
    enter(p.nominal, "0.625")
    assert p.dcr_link.isChecked() and part(s, uid).dcr_ohm == 0.38
    assert p.loss.text().replace(",", ".") == "0.38"
    enter(p.loss, "0")
    enter(p.nominal, "1")
    assert part(s, uid).dcr_ohm == 0 and not p.dcr_link.isChecked()
    enter(p.loss, "")
    p.wire.activated.emit(p.wire.findData(1400))
    assert p.dcr_link.isChecked() and part(s, uid).dcr_ohm == 0.30


def test_properties_and_manual_links(qtbot: QtBot) -> None:
    s = ProjectSession()
    uid = s.place_symbol(Tool.L, (10, 6))
    window = show(qtbot, s)
    canvas = window.crossover.canvas
    item = canvas.symbols[uid]
    item.setSelected(True)
    p = window.crossover.properties
    assert p.dcr_link.isChecked() and p.tolerance_link.isChecked()
    assert "Estimated" in p.loss.toolTip() and "3%" in p.tolerance.toolTip()
    assert p.loss.text().replace(",", ".") == "0.51"
    assert part(s, uid).dcr_ohm == 0.51
    for family in ("I-Core", "H-Core", "Air Core"):
        p.coil_type.activated.emit(p.coil_type.findData(family))
        for wire in (700, 1400, 1000):
            p.wire.activated.emit(p.wire.findData(wire))
            current = part(s, uid)
            assert current.coil and current.coil.family == family
            assert current.coil.wire_um == wire
            assert current.dcr_ohm == estimate(family, wire, 0.001)
            assert p.dcr_link.isChecked() and p.tolerance_link.isChecked()
    before = s.project
    enter(p.loss, "0.5100")
    p.nominal.setFocus()
    assert s.project is before and p.dcr_link.isChecked()
    p.wire.activated.emit(p.wire.findData(1400))
    enter(p.nominal, "0.625")
    assert "Estimated" in p.loss.toolTip() and "Estimated" in item.toolTip()
    assert part(s, uid).dcr_ohm == 0.23 and p.dcr_link.isChecked()
    enter(p.loss, "0.199")
    assert not p.dcr_link.isChecked() and p.tolerance_link.isChecked()
    p.coil_type.activated.emit(p.coil_type.findData("H-Core"))
    enter(p.nominal, "5.45")
    assert part(s, uid).dcr_ohm == 0.199
    p.dcr_link.click()
    assert part(s, uid).dcr_ohm == 0.27
    assert p.dcr_link.isChecked() and "Estimated" in p.loss.toolTip()
    p.tolerance.activated.emit(p.tolerance.findText("±5%"))
    assert not p.tolerance_link.isChecked() and p.dcr_link.isChecked()
    enter(p.nominal, "1")
    assert part(s, uid).tolerance_percent == 5 and part(s, uid).dcr_ohm == 0.10
    p.tolerance_link.click()
    assert part(s, uid).tolerance_percent == 3
    p.dcr_link.click()
    enter(p.nominal, "30")
    p.dcr_link.click()
    assert part(s, uid).dcr_ohm == 0.78 and p.dcr_link.isChecked()
    assert p.loss.toolTip() == (
        "Estimated DC resistance extrapolated beyond the validated "
        "reference range. A measured value can be entered manually."
    )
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
            ref = estimate(current.coil.family, current.coil.wire_um, expected)
            assert current.dcr_ohm == ref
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
            s.edit_component(uid, "dcr_ohm", "0.22582464023829554")
    order = bill(s.project)
    assert len(order.lines) == 3
    for separator, decimal in ((";", ","), (",", "."), ("\t", ".")):
        data = order.csv_bytes(delimiter=separator, decimal=decimal).decode()
        assert "Air Core" in data and "Wire (mm)" in data
        assert data.count("0" + decimal + "23") == 1
        assert data.count("0" + decimal + "22582464023829554") == 2
        assert "Interpol" not in data
    table = print_table(order, frozenset(), ".")
    assert "Air Core · 1.4 mm" in table[1][1]
    result = pages(
        purchasing_pdf("Order", order, frozenset(), "A4", False, "."), False
    )[0]
    assert "Core" in result and "0.23" in result and "0.22582464023829554" in result
    w = show(qtbot, s)
    dialog = GraphicsDialog(w)
    dialog.format.setCurrentText("PDF")
    content = pages(dialog.encode())[0]
    assert "Ω" in content and "Core" not in content
    assert "0.23" in content.replace(",", ".")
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
    s.edit_component(uid, "inductance_h", "47")
    assert part(s, uid).dcr_ohm == 4.99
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
    assert part(s, uid).dcr_ohm == 4.99
    assert "4.99" in bill(s.project).csv_bytes(delimiter=";", decimal=".").decode()
    resolved = part(s, second)
    assert (
        resolved.coil
        and resolved.coil.article is None
        and resolved.coil.revision == REVISION
        and resolved.dcr_ohm == 0.14
    )
    assert not needs_upgrade(path, s.project)
    s.edit_component(uid, "dcr_link", "manual")
    assert part(s, uid).dcr_ohm == 4.99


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


def test_full_numeric_range_and_all_preferred_values() -> None:
    from sys import float_info

    from loudspeakerstudio.application.component_fields import FIELDS, SERIES

    limits = (math.ulp(0.0), float_info.max)
    field = FIELDS[Inductor][0]
    points = set(map(float, np.geomspace(1e-6, 1.0, 4097)))
    points.update(limits)
    for series in SERIES:
        value = limits[0]
        while True:
            try:
                value = step_value(value, series, 1)
            except ValueError as exc:
                assert "No further" in str(exc) and value > 1e308
                break
            points.add(value)
    ordered = sorted(points)
    for (family, wire), curve in CURVES.items():
        prev = 0.0
        for h in ordered:
            ohms = curve.resistance(h)
            assert ohms is not None and 0 < ohms < math.inf and ohms >= prev
            prev = ohms
        assert curve.resistance(limits[0]) == 0.01
        initial = coils.configure(
            coils.configure(coils.new_inductor("L"), "coil_type", family),
            "wire_um",
            str(wire),
        )
        manual_tolerance = coils.numeric(initial, "tolerance_percent", None)
        for h in limits:
            assert field.parse(field.display(h)) == h
            extreme = coils.numeric(manual_tolerance, "inductance_h", h)
            assert extreme.dcr_ohm == curve.resistance(h)
        # With 3% tolerance the upper endpoint must still fit in float64.
        h = math.nextafter(float_info.max / 1.03, 0.0)
        assert coils.numeric(initial, "inductance_h", h).dcr_ohm == curve.resistance(h)
        with pytest.raises(ValueError, match="tolerance"):
            coils.numeric(initial, "inductance_h", limits[1])


def test_extrapolation_laws() -> None:
    air = CURVES["Air Core", 1000]
    assert air._continuous(1e-6) < CURVES["Air Core", 700]._continuous(1e-6)
    core = CURVES["H-Core", 1400]
    assert core._continuous(1.0) < CURVES["H-Core", 1000]._continuous(1.0)
    assert core._continuous(1.0) < 0.5 * core._fit(1000)
    # Equal increments in turns give equal resistance increments above 25 mH.
    np.testing.assert_allclose(
        np.diff([core._continuous(x * x / 1000) for x in (5, 6, 7, 8)]),
        0.09277582168768514 + 10 * 0.009044958811264547,
        rtol=2e-14,
    )


@pytest.mark.parametrize("series", ["E6", "E12", "E24"])
def test_wheel_across_limits_in_live_circuit(qtbot: QtBot, series: str) -> None:
    from test_extension import setup

    from loudspeakerstudio.models import Resistor

    base, _, _, _ = setup()
    project = base.project
    version = project.active_version
    resistor = next(x for x in version.circuit.components if isinstance(x, Resistor))
    coil = replace(
        coils.new_inductor("L1"),
        positive_node_id=resistor.positive_node_id,
        negative_node_id=resistor.negative_node_id,
    )
    circuit = replace(
        version.circuit,
        components=tuple(
            coil if isinstance(x, Resistor) else x for x in version.circuit.components
        ),
    )
    s = ProjectSession(project.set_circuit(version.version_id, circuit))
    uid = coil.component_id
    w = show(qtbot, s)
    canvas = w.crossover.canvas
    canvas.symbols[uid].setSelected(True)
    p = w.crossover.properties
    p.series.setCurrentText(series)
    assert (
        p.loss.toolTip() == "Estimated DC resistance based on the coil type, "
        "wire diameter and inductance."
    )
    for (family, wire), curve in CURVES.items():
        s.edit_component(uid, "coil_type", family)
        s.edit_component(uid, "wire_um", str(wire))
        for edge in (curve.minimum_h, curve.maximum_h):
            start = step_value(edge, series, -1)
            s.edit_component(uid, "inductance_h", str(Decimal(str(start)) * 1000))
            QTest.mouseClick(p.nominal, LEFT)
            for direction in (1, 1, -1, -1):
                before = part(s, uid)
                wheel(p.nominal, 120 * direction)
                QApplication.processEvents()
                current = part(s, uid)
                h = float(current.inductance_h)
                assert h == step_value(float(before.inductance_h), series, direction)
                assert current.dcr_ohm == curve.resistance(h)
                assert ("extrapolated" in p.loss.toolTip()) == (not curve.validated(h))
                assert (
                    p.dcr_link.isChecked()
                    and "?" not in canvas.symbols[uid].resistance.text()
                )
                assert QApplication.activeModalWidget() is None
                assert w.results.spl.curves
                result = s.simulation.current
                assert result.electrical and result.acoustic and result.acoustic.total
                assert np.all(np.isfinite(result.acoustic.total.values))
                assert result.electrical.circuit
                assert current in result.electrical.circuit.components
            assert part(s, uid).inductance_h == start
