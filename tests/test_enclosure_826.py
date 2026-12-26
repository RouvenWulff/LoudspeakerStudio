"""Configuration, independent electrical references and shared chart interactions."""

from dataclasses import replace
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from uuid import uuid4

import numpy as np
import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel
from pytestqt.qtbot import QtBot
from test_enclosure_ui import start, window
from test_wiring import routed_network

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import calculate
from loudspeakerstudio.models import DriverDefinition, ThieleSmallParameters
from loudspeakerstudio.models.cabinet import Cabinet
from loudspeakerstudio.models.enclosure import (
    Balanced,
    Chamber,
    Connection,
    Enclosures,
    Instance,
    Principle,
    Role,
    VolumeDefinition,
    VolumeMode,
    WiringState,
    connections,
)
from loudspeakerstudio.models.enclosure_inputs import chamber_inputs
from loudspeakerstudio.models.ports import Ends, Port, Shape, TuningMode
from loudspeakerstudio.models.specifications import Specifications
from loudspeakerstudio.models.volume import (
    VolumeIssue,
    balance,
    effective_volume,
    resolve_port,
)
from loudspeakerstudio.persistence._archive import PersistenceError
from loudspeakerstudio.persistence._enclosure import (
    decode_enclosures,
    encode_enclosures,
)
from loudspeakerstudio.ui.arrangements import Arrangement
from loudspeakerstudio.ui.diagram_layout import Position
from loudspeakerstudio.ui.enclosure_layout import DiagramType

CABINET = Cabinet(height=0.54, width=0.44, depth=0.29, thickness=0.02)
PORT = Port(shape=Shape.RECT, width_m=0.1, height_m=0.06, wall_m=0, length_m=0.22)


def test_partial_balance_and_tuning() -> None:
    s = ProjectSession()
    uid = s.add_driver()
    driver = Instance(uid, Role.DRIVER)
    c = Chamber("Box", cabinet=CABINET, instances=(driver,))
    b = balance(c, s.project)
    assert b.geometry.gross == b.net == Decimal(".050")
    assert b.drivers is b.additional is None and not b.warnings
    assert "driver" in b.omission_note
    zero = replace(c, instances=(replace(driver, displacement_m3=0),))
    z = balance(zero, s.project)
    assert z.net == b.net and z.drivers == 0 and "driver" not in z.omission_note
    c = replace(
        c,
        instances=(replace(driver, displacement_m3=0.00054),),
        principle=Principle.REFLEX,
    )
    for partial in (
        Port(),
        replace(PORT, length_m=None),
        replace(PORT, wall_m=None),
        replace(PORT, mode=TuningMode.TARGET),
    ):
        b = balance(replace(c, port=partial), s.project)
        assert b.net == Decimal(".04946") and not b.warnings
        assert b.port and b.port.fb_hz is None and b.port.error
    c = replace(c, port=PORT)
    assert balance(c, s.project).net == Decimal(".04826")
    c = replace(c, cabinet=replace(CABINET, additional=0.0005))
    b = balance(c, s.project)
    assert b.net == Decimal(".04776") and b.port and b.port.fb_hz
    assert b.port.net_m3 == chamber_inputs(c, s.project).volume.net_m3 == b.net
    assert b.port.displacement_m3 == Decimal(".0012")
    assert s.project.get_driver(uid).definition.specifications.displacement_m3 is None
    no_ends = replace(c, port=replace(PORT, ends=Ends.MANUAL))
    assert (
        balance(no_ends, s.project).net == b.net
        and resolve_port(no_ends, s.project).fb_hz is None
    )
    target = replace(
        c, port=replace(PORT, mode=TuningMode.TARGET, target_hz=b.port.fb_hz)
    )
    solved = resolve_port(target, s.project)
    assert float(solved.physical_m or 0) == pytest.approx(0.22, abs=1e-12)
    assert float(solved.net_m3 or 0) == pytest.approx(0.04776, abs=1e-14)
    direct = replace(c, volume=VolumeDefinition(VolumeMode.NET, b.net))
    assert resolve_port(direct, s.project).fb_hz == b.port.fb_hz
    for extra in (0.05, 0.051):
        bad = replace(c, cabinet=replace(CABINET, additional=extra))
        assert not effective_volume(bad, s.project).valid
        assert VolumeIssue.NONPOSITIVE in balance(bad, s.project).issues
    with pytest.raises(ValueError):
        replace(driver, displacement_m3=-0.1)


def test_individual_and_dormant_displacements() -> None:
    s = ProjectSession()
    uid = s.add_driver()
    pr = s.add_from_library(
        DriverDefinition(
            classification="Passive Radiator",
            specifications=Specifications(displacement_m3=0.0003),
        )
    )
    d = (
        Enclosures()
        .add_variant()
        .set_cabinet(CABINET)
        .assign(uid, Role.DRIVER)
        .quantity(3)
        .configure(Principle.PASSIVE)
        .assign(pr, Role.RADIATOR)
        .assign(pr, Role.RADIATOR)
    )
    assert d.chamber
    d = d.override(d.chamber.drivers[0].id, 0.0004)
    assert d.chamber
    b = balance(d.chamber, s.project)
    assert b.net == Decimal(".049") and b.radiators == Decimal(".0006")
    assert b.drivers == Decimal(".0004") and "driver" in b.omission_note
    closed = d.configure(Principle.CLOSED)
    assert closed.chamber and balance(closed.chamber, s.project).net == Decimal(".0496")
    assert closed.configure(Principle.PASSIVE) == d


def test_all_balanced_networks() -> None:
    # Build the independent reference by distributing units among parallel branches.
    uid = uuid4()
    items = tuple(Instance(uid, Role.DRIVER) for _ in range(512))
    for n in range(1, 513):
        c = Chamber("Box", instances=items[:n])
        pairs = []
        for branches in range(n, 0, -1):
            length, spare = divmod(n, branches)
            if not spare:
                pairs.append((length, branches))
        choices = connections(n)
        assert (not choices) == (n == 1)
        if n > 1:
            assert c.wiring(8).state == WiringState.UNSELECTED
        for choice, (series, parallel) in zip(choices or (None,), pairs, strict=True):
            result = replace(c, connection=choice).wiring(8)
            assert result.state == WiringState.VALID
            assert (result.quantity, result.series, result.parallel) == (
                n,
                series,
                parallel,
            )
            # Sum branch conductances and take the reciprocal.
            conductance = Fraction(1, 8 * series) * parallel
            assert result.nominal_ohm == float(1 / conductance)
    for bad in (0, -1, 513, True):
        with pytest.raises(ValueError):
            connections(bad)


def test_wiring_history_files_and_replacement(tmp_path: Path) -> None:
    s = ProjectSession()
    uid = s.add_from_library(
        DriverDefinition(thiele_small=ThieleSmallParameters(re_ohm=6))
    )
    other = s.add_from_library(
        DriverDefinition(specifications=Specifications(nominal_ohm=8))
    )
    pr = s.add_from_library(DriverDefinition(classification="Passive Radiator"))
    d = Enclosures().add_variant().assign(uid, Role.DRIVER).quantity(6)
    for topology in connections(6):
        old = d.connect(topology)
        assert decode_enclosures(encode_enclosures(old)) == old
        if isinstance(topology, Connection):
            raw = encode_enclosures(old)["variants"][0]["chambers"][0]["connection"]
            assert type(raw) is str and raw == topology.value
            changed = old.quantity(1).quantity(7).chamber
            assert changed and changed.connection == topology
    d = d.connect(Balanced(2, 3))
    assert d.chamber
    unknown = chamber_inputs(d.chamber, s.project).wiring
    assert unknown.state == WiringState.VALID and unknown.nominal_ohm is None
    d = (
        d.configure(Principle.PASSIVE)
        .assign(pr, Role.RADIATOR)
        .configure(Principle.CLOSED)
    )
    copy = d.add_variant(duplicate=True).assign(other, Role.DRIVER, replace_model=True)
    assert copy.chamber and copy.variants[0] == d.variant
    assert chamber_inputs(copy.chamber, s.project).wiring.nominal_ohm == pytest.approx(
        16 / 3
    )
    s.edit_enclosure(copy, "Copy")
    s.edit_enclosure(copy.quantity(8), "Resize")
    changed = s.project.enclosures.chamber
    assert (
        changed
        and changed.connection is None
        and changed.wiring(8).state == WiringState.UNSELECTED
    )
    s.undo()
    assert s.project.enclosures == copy
    s.redo()
    assert s.project.enclosures.chamber == changed
    s.undo()
    for filename in ("original.lss", "copy.lss"):
        path = tmp_path / filename
        s.save(path)
        before = path.read_bytes()
        restored = ProjectSession()
        assert restored.open_project(path)
        assert not restored.modified and restored.project.enclosures == copy
        assert path.read_bytes() == before
    for item in (
        copy.clear_drivers(),
        copy.unassign(copy.chamber.drivers[0].id),
        copy.assign(other, Role.DRIVER),
    ):
        assert item.chamber and item.chamber.connection is None


@pytest.mark.parametrize(
    "pair", [(2, 3), (2, 0), (1, 4), (True, 4), (2.0, 2), (2, "2"), (-2, -2)]
)
def test_bad_topology(pair: tuple[object, object]) -> None:
    d = Enclosures().add_variant().assign(uuid4(), Role.DRIVER).quantity(4)
    doc = encode_enclosures(d)
    doc["variants"][0]["chambers"][0]["connection"] = dict(
        zip(("series", "parallel"), pair, strict=True)
    )
    with pytest.raises((ValueError, PersistenceError)):
        decode_enclosures(doc)


def test_crossover_independent() -> None:
    s, _ = routed_network(2)
    original = s.project
    before = calculate(original, None, {}).electrical
    d = (
        Enclosures()
        .add_variant()
        .assign(original.drivers[0].driver_id, Role.DRIVER)
        .quantity(6)
        .connect(Balanced(3, 2))
    )
    s.edit_enclosure(d, "Balanced")
    after = calculate(s.project, None, {}).electrical
    assert original.active_version == s.project.active_version and before and after
    np.testing.assert_array_equal(before.input_impedance_ohm, after.input_impedance_ohm)
    assert before.drivers == after.drivers


@pytest.mark.parametrize("size", [(820, 600), (1440, 900), (1920, 1080)])
def test_shared_columns(qtbot: QtBot, tmp_path: Path, size: tuple[int, int]) -> None:
    w = window(qtbot, tmp_path)
    w.resize(*size)
    w.enclosure_button.click()
    e = w.enclosure
    uid = w.session.add_from_library(
        DriverDefinition(
            model="Very long driver name " * 5,
            specifications=Specifications(nominal_ohm=8),
        )
    )
    d = (
        Enclosures()
        .add_variant()
        .set_cabinet(CABINET)
        .set_volume(VolumeDefinition(VolumeMode.NET, Decimal(".05")))
        .assign(uid, Role.DRIVER)
        .quantity(6)
        .configure(Principle.REFLEX)
    )
    w.session.edit_enclosure(d, "Reflex")
    assert [e.connection.itemText(i) for i in range(4)] == [
        "Parallel — 1.33 Ω",
        "2S × 3P — 5.33 Ω",
        "3S × 2P — 12.00 Ω",
        "Series — 48.00 Ω",
    ]
    e.connection.setCurrentIndex(1)
    assert "3 parallel branches" in e.connection.toolTip()
    e.quantity.setValue(4)
    assert e.connection.currentIndex() == -1 and e.connection.count() == 3
    w.session.undo()
    assert e.connection.currentIndex() == 1
    for tab in (0, 1, 2):
        e.tabs.setCurrentIndex(tab)
        QApplication.processEvents()
        e.inputs.expand.setChecked(True)
        QApplication.processEvents()
        if tab == 2:
            assert e.resonances.isVisible() and not e.details.isVisible()
            e.tabs.setCurrentIndex(0)
            continue
        origin = e.principle.mapTo(e, QPoint()).x()
        for show in (False, True, False):
            e.inputs.displacement.setChecked(show)
            e.inputs.panels.setChecked(show)
            QApplication.processEvents()
            QApplication.processEvents()
            coords = set()
            for label in e.details.findChildren(QLabel, "enclosureParameter"):
                if label.isVisible():
                    box = label.buddy()
                    assert box
                    x = box.mapTo(e, QPoint()).x()
                    assert x - label.mapTo(e, QPoint()).x() - label.width() >= 8
                    coords.add((x, box.width()))
            assert coords == {(origin, e.principle.width())}
            assert e.quantity.width() < e.inputs.inputs["net_volume"].width()
            # Compare the outer field including the bore dropdown's arrow.
            numbers = [
                *e.inputs.inputs.values(),
                *(
                    e.tuning.bore if key == "diameter_m" else field
                    for key, field in e.tuning.inputs.items()
                ),
                e.signal.field,
                e.signal.resistance,
            ]
            assert e.tuning.bore.lineEdit() is e.tuning.inputs["diameter_m"]
            assert (
                len(
                    {
                        (f.mapTo(e, QPoint()).x(), f.width())
                        for f in numbers
                        if f.isVisible()
                    }
                )
                == 1
            )
            assert not e.viewport_scroll.horizontalScrollBar().maximum()
    ends = e.tuning.ends
    assert ends.currentText() == "One flanged" and "baffle" in ends.toolTip()
    assert all(ends.itemData(i, Qt.ItemDataRole.ToolTipRole) for i in range(4))
    assert (
        "50.0" in e.inputs.inputs["net_volume"].text()
        and "displacement" in e.inputs.info.toolTip()
        and not e.inputs.summary.isVisible()
    )
    e.principle.setCurrentIndex(2)
    assert e.designs.chamber and e.designs.chamber.connection == Balanced(2, 3)
    e.quantity.setValue(1)
    assert not e.connection.isVisible()


def test_independent_toolbar_and_axes(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    w.workspace.click()
    w.diagrams.arrange(Arrangement.TWO)
    w.enclosure_button.click()
    e = w.enclosure
    start(w)
    QApplication.processEvents()
    assert w.layout_picker.isVisible()
    assert e.graphs.arrangement == Arrangement.ONE_TWO
    e.tabs.setCurrentIndex(0)
    g = e.graphs
    pos = Position.TOP_LEFT
    assert g.arrangement.name == Arrangement.ONE_TWO.name
    assert all(
        p.state.frequency == (10, 1000) and p.state.log_frequency == (1, 3)
        for p in g.plots.values()
    )
    assert all(p.state.frequency == (20, 20000) for p in w.diagrams.panels)
    for arrangement in Arrangement:
        w.layout_picker.click()
        w.layout_picker.buttons[arrangement].click()
        assert g.arrangement == arrangement and len(g.plots) == len(
            arrangement.cells(None)
        )
        assert w.diagrams.arrangement.name == Arrangement.TWO.name
    g.arrange(Arrangement.ONE_TWO)
    g.select(pos, DiagramType.CONE)
    panel = g.plots[pos]
    panel.apply_view(replace(panel.state, frequency=(15, 760)))
    QApplication.processEvents()
    QTest.mouseDClick(panel.header, Qt.MouseButton.RightButton, pos=QPoint(1, 10))
    QTest.mouseRelease(panel.header, Qt.MouseButton.RightButton, pos=QPoint(1, 10))
    assert not g.maximum
    QTest.mouseDClick(panel.header, Qt.MouseButton.LeftButton, pos=QPoint(1, 10))
    QTest.mouseRelease(panel.header, Qt.MouseButton.LeftButton, pos=QPoint(1, 10))
    assert g.maximum == pos and len(g.plots) == 1
    QTest.keyClick(panel.plot, Qt.Key.Key_Escape)
    assert not g.maximum and len(g.plots) == 3
    panel.max_action.trigger()
    assert panel.max_action.text() == "Restore Diagram"
    w.reset_diagrams.trigger()
    assert not g.maximum and len(g.plots) == 3
    assert g.kinds[pos] == DiagramType.RESPONSE
    g.select(pos, DiagramType.CONE)
    w.workspace.click()
    w.layout_picker.buttons[Arrangement.GRID].click()
    assert (
        w.diagrams.arrangement == Arrangement.GRID
        and g.arrangement == Arrangement.ONE_TWO
    )
    g.store.sync()
    other = window(qtbot, tmp_path)
    other.enclosure_button.click()
    start(other)
    other.enclosure.tabs.setCurrentIndex(0)
    saved = other.enclosure.graphs
    assert (
        other.diagrams.arrangement == Arrangement.GRID
        and saved.arrangement == Arrangement.ONE_TWO
    )
    assert saved.kinds[pos] == DiagramType.CONE and saved.plots[
        pos
    ].state.frequency == (15, 760)
