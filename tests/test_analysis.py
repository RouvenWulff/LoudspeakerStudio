"""Direct editing, comparison and migration of enclosure diagrams."""

from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import numpy as np
from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from test_enclosure_ui import window
from test_enclosure_v64 import type_value
from test_extension import setup as linked
from test_interactive_cabinet import BOX, example

from loudspeakerstudio.application.chambers import split
from loudspeakerstudio.application.construction import add_airspace
from loudspeakerstudio.application.extension import target
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models.enclosure import Principle, VolumeMode
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.arrangements import Arrangement
from loudspeakerstudio.ui.diagram_layout import Position
from loudspeakerstudio.ui.enclosure_layout import DiagramType, SimulationPlots

TOP = Position.TOP_LEFT


def test_acoustic_studies(qtbot: QtBot, tmp_path: Path) -> None:
    s, uid, link, _ = linked(Principle.REFLEX)
    s.set_extension(uid, link)
    box = s.project.enclosures
    s.edit_enclosure(
        box.add_variant(duplicate=True).configure(Principle.CLOSED).set_voltage(3.0),
        "Copy",
    )
    path = tmp_path / "linked.lss"
    s.save(path)
    w = window(qtbot, tmp_path)
    s = w.session
    assert s.open_project(path)
    e = w.enclosure
    w.enclosure_button.click()
    a, g = e.browser, e.graphs
    before = s.project
    revision = s.history.revision
    port, sealed = a.rows
    assert a.selected == sealed and a.visible == {sealed, port}
    a.rows[port].setCheckState(0, Qt.CheckState.Unchecked)
    assert a.selected == sealed and a.visible == {sealed}
    QApplication.processEvents()
    rect = a.tree.visualItemRect(a.rows[port])
    checkbox = rect.center()
    checkbox.setX(rect.left() + 9)
    QTest.mouseClick(a.tree.viewport(), Qt.MouseButton.LeftButton, pos=checkbox)
    assert (
        a.selected == sealed and a.visible == {sealed, port} and not a.hint.isVisible()
    )
    p = g.plots[TOP]
    assert len(p.curves) == 2 and p.picker and len(p.picker.available) == 4
    for theme in (DARK, LIGHT):
        w.apply_theme(theme)
        QApplication.processEvents()
        assert p.plot_legend.isVisible()
        colors = [c.color(theme) for c in p.curves]
        assert colors[0] != colors[1]
        assert colors == [c.color(theme) for c in g.plots[Position.TOP_RIGHT].curves]
        a.rows[port].setCheckState(0, Qt.CheckState.Unchecked)
        assert len(p.curves) == 1 and p.curves[0].total
        a.rows[port].setCheckState(0, Qt.CheckState.Checked)
    QTest.mouseClick(a.tree.viewport(), Qt.MouseButton.LeftButton, pos=rect.center())
    assert a.selected == port and a.visible == {sealed, port}
    a.tree.setFocus()
    QTest.keyClick(a.tree, Qt.Key.Key_Down)
    QTest.keyClick(a.tree, Qt.Key.Key_Space)
    assert a.selected == port and a.visible == {port}
    QTest.keyClick(a.tree, Qt.Key.Key_Return)
    assert a.selected == sealed and a.visible == {port}
    QTest.keyClick(a.tree, Qt.Key.Key_Space)
    QTest.keyClick(a.tree, Qt.Key.Key_Up)
    QTest.keyClick(a.tree, Qt.Key.Key_Enter)
    assert a.selected == port and a.visible == {sealed, port}
    p = g.plots[TOP]
    assert not hasattr(a, "freeze")
    ref = e.live
    assert ref.prediction and ref.prediction.spectrum
    frozen = ref.prediction.spectrum.spl.copy()
    type_value(e.tuning.inputs["target_hz"], "35")
    updated = target(s.project, link)
    assert updated and updated.port.target_hz == 35 and updated.id == port
    assert s.modified and s.history.revision > revision
    assert len(p.curves) == 2
    assert all(not np.array_equal(curve.magnitude, frozen) for curve in p.curves)
    a.activate(a.rows[sealed])
    type_value(e.inputs.inputs["net_volume"], "55")
    chamber = e.designs.chamber
    assert chamber and chamber.volume and chamber.volume.manual_m3 == Decimal(".055")
    assert chamber.volume_mode == VolumeMode.NET
    saved = s.project
    type_value(e.signal.field, "4.5")
    assert e.designs.drive == 4.5 and s.project is not saved
    assert e.designs.variant and e.designs.variant.voltage_rms_v == 3
    assert all(not np.array_equal(curve.magnitude, frozen) for curve in p.curves)
    a.activate(a.rows[port])
    assert e.designs.chamber == updated
    assert not hasattr(a, "references")
    e.browser.buttons["duplicate"].click()
    added = s.project.enclosures.chamber
    assert added and added.id not in (port, sealed)
    assert target(s.project, link) == updated
    assert s.project.crossover_versions == before.crossover_versions
    s.undo()
    assert s.project.enclosures.chamber == updated
    s.redo()
    assert s.project.enclosures.chamber == added
    order = e.designs.variants
    a.reorder.emit(added.id, -1)
    assert e.designs.variants == (order[0], order[2], order[1])
    assert target(s.project, link) == updated
    s.undo()
    assert e.designs.variants == order
    s.save(path)
    assert s.open_project(path)
    w.enclosure_button.click()
    assert target(s.project, link) == updated
    assert s.project.enclosures.chamber == added


def test_passive_net_and_modes(qtbot: QtBot, tmp_path: Path) -> None:
    s, _, _, _ = linked(Principle.PASSIVE)
    path = tmp_path / "pr.lss"
    s.save(path)
    w = window(qtbot, tmp_path)
    assert w.session.open_project(path)
    w.enclosure_button.click()
    e = w.enclosure
    a, g = e.browser, e.graphs
    original = w.session.project
    e.radiator_quantity.setValue(2)
    type_value(e.tuning.inputs["added_kg"], "12")
    c = e.designs.chamber
    assert c and [i.added_kg for i in c.radiators] == [0.012, 0.012]
    assert w.session.project != original and w.session.modified
    e.tabs.setCurrentIndex(2)
    assert not e.graphs.plots[TOP].curves
    assert [c.name for c in e.graphs.plots[Position.TOP_RIGHT].curves] == [
        "Driver",
        "Passive radiator",
        "Total",
    ]
    e.tabs.setCurrentIndex(0)
    assert g.kinds[TOP] == DiagramType.RESPONSE and a.selected == c.id


def test_chamber_and_slice(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    s = w.session
    p = example()
    path = tmp_path / "box.lss"
    ProjectSession(p).save(path)
    assert s.open_project(path)
    s.edit_enclosure(s.project.enclosures.clear_drivers(), "Empty")
    s.edit_enclosure(add_airspace(s.project), "Allocate")
    v = s.project.enclosures.variant
    assert v
    source, mid = v.chambers
    s.select_enclosure(source.id, chamber=True)
    s.edit_enclosure(split(s.project, True, mid.id), "Divide")
    before = s.project
    w.enclosure_button.click()
    e = w.enclosure
    a, g = e.browser, e.graphs
    assert not a.rows
    e.tabs.setCurrentIndex(2)
    a, g = e.resonances.browser, e.graphs
    root = a.rows[source.id].parent()
    assert root and root.data(0, Qt.ItemDataRole.CheckStateRole) is None
    assert all(
        row.data(0, Qt.ItemDataRole.CheckStateRole) is None for row in a.rows.values()
    )
    a.activate(a.rows[mid.id])
    assert (
        a.selected == mid.id
        and e.resonances.base.enclosures.chamber
        and e.resonances.base.enclosures.chamber.id == mid.id
        and s.project.enclosures.chamber == e.resonances.base.enclosures.chamber
    )
    assert (
        before.enclosures.variant
        and e.designs.variant
        and e.designs.variant.shell == before.enclosures.variant.shell
    )
    assert e.designs.variant.chambers == before.enclosures.variant.chambers
    assert len(g.traces or ()) == 1 and a.visible == {mid.id}
    e.tabs.setCurrentIndex(1)
    assert e.designs.chamber and e.designs.chamber.id == mid.id
    e.tabs.setCurrentIndex(2)
    assert not e.inputs.volume_mode.isEnabled() or not e.inputs.volume_mode.isVisible()


def test_physical_duplicate(qtbot: QtBot, tmp_path: Path) -> None:
    s, uid, link, _ = linked()
    d = s.project.enclosures
    assert d.chamber
    c = replace(d.chamber.manual(), volume=None, cabinet=BOX)
    s.edit_enclosure(d._edit(c), "Physical box")
    s.set_extension(uid, link)
    path = tmp_path / "original.lss"
    s.save(path)
    w = window(qtbot, tmp_path)
    assert w.session.open_project(path)
    w.enclosure_button.click()
    e = w.enclosure
    assert not e.browser.rows
    e.tabs.setCurrentIndex(2)
    a = e.resonances.browser
    original = w.session.project
    original_result = e.graphs.result
    e.tabs.setCurrentIndex(1)
    e._command("duplicate")
    new = w.session.project.enclosures.variant
    assert new and new.chamber and new.chamber.volume_mode == VolumeMode.DIMENSIONS
    assert new.chamber.id != c.id and new.chamber.cabinet == BOX
    assert new.chamber.drivers[0].driver_id == c.drivers[0].driver_id
    assert target(w.session.project, link) == c
    w.session.undo()
    assert w.session.project == original
    w.session.edit_enclosure(original.enclosures.set_voltage(5.0), "Change source")
    assert original_result != e.graphs.result
    w.session.new_project()
    assert not hasattr(a, "references") and not a.rows


def test_layout_migration(qtbot: QtBot, tmp_path: Path) -> None:
    prefs = QSettings(str(tmp_path / "layout.ini"), QSettings.Format.IniFormat)
    fresh = SimulationPlots(prefs)
    qtbot.addWidget(fresh)
    prefs.sync()
    assert not prefs.allKeys() and not Path(prefs.fileName()).exists()
    key = f"{Principle.CLOSED}/{TOP}"
    prefs.setValue("workspace/analysisStudyColumns", "1 271 304 675")
    prefs.setValue("enclosure/analysis/layout", "FOUR")
    prefs.setValue("enclosure/analysis/" + key, "IMPEDANCE")
    prefs.setValue("enclosure/simulation/" + key, "CONE")
    prefs.setValue("enclosure/resonances/" + key, "MODES")
    prefs.setValue(
        "enclosure/resonances/" + f"{Principle.CLOSED}/{Position.TOP_RIGHT}", "COUPLING"
    )
    r = SimulationPlots(prefs, "resonances")
    g = SimulationPlots(prefs)
    assert prefs.value("workspace/simulationColumns") == "271 304 1 675"
    for plots in (r, g):
        qtbot.addWidget(plots)
        plots.set_principle(Principle.CLOSED)
    assert (r.kinds[TOP], r.kinds[Position.TOP_RIGHT]) == (
        DiagramType.RESONANCES,
        DiagramType.RESPONSE,
    )
    assert g.arrangement == Arrangement.FOUR and g.kinds[TOP] == DiagramType.CONE
    g.reset_layout()
    g.apply_theme(LIGHT)
    for principle in Principle:
        g.set_principle(principle)
        g.arrange(Arrangement.GRID)
        assert all(panel.theme == LIGHT for panel in g.plots.values())
        assert len(set(g.kinds.values())) == 6
        g.select(TOP, DiagramType.IMPEDANCE)
        assert list(g.kinds.values()).count(DiagramType.IMPEDANCE) == 2
    again = SimulationPlots(prefs)
    qtbot.addWidget(again)
    again.set_principle(Principle.CLOSED)
    assert again.kinds[TOP] == DiagramType.IMPEDANCE
    assert again.arrangement == Arrangement.GRID
