"""Native Resonances interaction, graph invariants and session boundaries."""

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from test_enclosure_ui import window
from test_interactive_cabinet import example

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.diagram_layout import Position
from loudspeakerstudio.ui.enclosure_layout import DiagramType
from loudspeakerstudio.ui.graphics_dialog import GraphicsDialog

TOP = Position.TOP_LEFT
LOW = Position.TOP_RIGHT


def test_position_history(qtbot: QtBot, tmp_path: Path) -> None:
    p = example()
    path = tmp_path / "cabinet.lss"
    ProjectSession(p).save(path)
    w = window(qtbot, tmp_path)
    assert w.session.open_project(path)
    w.enclosure_button.click()
    e = w.enclosure
    e.tabs.setCurrentIndex(2)
    r = e.resonances
    scene = r.drawing.scene
    QApplication.processEvents()
    before = w.session.project
    assert r.room and scene.uid
    assert not hasattr(r, "apply") and not hasattr(r, "reset")
    draw = r.drawing.field
    original = r.drawing.scene.part(scene.uid)
    assert original
    m = original.mount
    start = draw.centre(m).toPoint()
    finish = start + QPoint(0, round(draw.scale * 65))
    left = Qt.MouseButton.LeftButton
    QTest.mousePress(draw, left, pos=start)
    QTest.mouseMove(draw, finish)
    assert r.axes[1].value() != m.y
    QTest.mouseRelease(draw, left, pos=finish)
    proposed = w.session.project
    assert r.base is proposed
    assert proposed != before
    current = r.axes[1].value()
    QTest.mousePress(draw, left, pos=finish)
    QTest.mouseMove(draw, start)
    assert r.axes[1].value() != current
    QTest.keyClick(draw, Qt.Key.Key_Escape)
    QTest.mouseRelease(draw, left, pos=start)
    assert r.base is proposed and r.axes[1].value() == current
    r.axes[0].setValue(0)
    assert r.base == proposed and r.error.text()
    w.session.undo()
    assert w.session.project == before and r.axes[1].value() == m.y
    r.axes[1].setValue(m.y + 40)
    expected = r.base
    assert w.session.project == expected and w.session.modified
    w.session.undo()
    assert w.session.project == before
    w.session.redo()
    assert w.session.project == expected
    w.session.new_project()
    assert not r.room and not r.browser.rows


def test_linked_charts(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    path = tmp_path / "room.lss"
    ProjectSession(example()).save(path)
    assert w.session.open_project(path)
    w.enclosure_button.click()
    e = w.enclosure
    e.tabs.setCurrentIndex(2)
    r, g = e.resonances, e.graphs
    assert g.kinds[TOP] == DiagramType.RESONANCES
    assert g.kinds[LOW] == DiagramType.RESPONSE
    QApplication.processEvents()
    top, low = g.plots[TOP], g.plots[LOW]
    assert top.mode_plot and not low.mode_plot
    assert top.plot_legend.isVisible()
    assert {c.name for c in top.curves} == {"Height", "Width", "Depth"}
    assert top.state.frequency[0] > low.state.frequency[0]
    assert all(0 <= c.magnitude.min() and c.magnitude.max() == 1 for c in top.curves)
    assert all(
        group not in {k.name for k in g.options}
        for group in ("MODES", "COUPLING", "SHAPE")
    )
    r.options.link.setChecked(True)
    assert top.inspection.group == low.inspection.group
    top.inspection.cursor.trigger()
    assert low.inspection.cursor.isChecked()
    top.inspection.cursor.trigger()
    assert not low.inspection.cursor.isChecked()
    top.apply_view(replace(top.state, frequency=(50, 1800)))
    assert low.state.frequency == (50, 1800)
    r.options.set_limit(2500)
    assert top.state.frequency == low.state.frequency and top.state.frequency[1] > 2500
    r.options.groups["Height"].trigger()
    assert all(c.name != "Height" for c in top.curves)
    r.options.groups["Tangential"].trigger()
    assert any(c.name == "Tangential" for c in top.curves)
    for t in (DARK, LIGHT):
        w.apply_theme(t)
        for i in range(8):
            r.drawing.plane.setCurrentIndex(i)
            assert r.drawing.plane.currentIndex() == i
            QApplication.processEvents()
            assert not r.drawing.grab().isNull()
    dialog = GraphicsDialog(w, top)
    assert dialog.content.currentIndex() == 1
    assert dialog.composition().encode(False).startswith(b"\x89PNG")
    dialog.format.setCurrentIndex(1)
    assert dialog.composition().encode(True).startswith(b"%PDF")
    dialog.reject()
    g.toggle_maximum(LOW)
    assert len(g.plots) == 1
    g.reset_layout()
    assert len(g.plots) == 2 and g.kinds[LOW] == DiagramType.RESPONSE
    assert not w.session.modified


def test_vent_reference(qtbot: QtBot, tmp_path: Path) -> None:
    from test_extension import setup
    from test_interactive_cabinet import BOX

    from loudspeakerstudio.models.enclosure import Mount, Principle
    from loudspeakerstudio.models.ports import Port

    session, *_ = setup(Principle.REFLEX)
    d = session.project.enclosures
    c = d.chamber
    assert c
    box = replace(BOX, height=0.965, depth=0.323, thickness=0.019, recess=0.015)
    chamber = replace(
        c.manual(),
        cabinet=box,
        volume=None,
        port=Port(diameter_m=0.068, length_m=0.158, wall_m=0.003),
    )
    uid = chamber.ducts[0][0]
    session.edit_enclosure(d._edit(chamber).place(Mount(uid, "rear", 120, 785)), "Vent")
    path = tmp_path / "vent.lss"
    session.save(path)
    w = window(qtbot, tmp_path)
    assert w.session.open_project(path)
    w.enclosure_button.click()
    e = w.enclosure
    e.tabs.setCurrentIndex(2)
    r = e.resonances
    scene = r.drawing.scene
    assert r.room and scene.uid == uid
    assert r.room.lengths == pytest.approx((0.202, 0.912, 0.285), abs=1e-14)
    g = e.graphs
    top, low = g.plots[TOP], g.plots[LOW]
    assert top.mode_plot
    roots = top.mode_plot.roots
    assert min(f for f, name in roots if name == "Height") == pytest.approx(
        343.2 / 1.824
    )
    assert any(name == "Port" for _, name in roots)
    assert [line.name for line in low.curves] == ["Driver", "Port", "Total"]
    expected = g.result.prediction
    assert expected and expected.spectrum and expected.spectrum.reflex
    vent = expected.spectrum.reflex
    for curve, pressure in zip(
        low.curves,
        (
            vent.driver_pressure,
            vent.port_pressure,
            vent.driver_pressure + vent.port_pressure,
        ),
        strict=True,
    ):
        np.testing.assert_allclose(
            curve.magnitude, 20 * np.log10(abs(pressure) / 20e-6), rtol=1e-14
        )
    assert not hasattr(r.browser, "references")
    from loudspeakerstudio.application.cavity import cavity

    frozen = r.room.sources[r.room.ids.index(uid)][1]
    assert frozen.center == pytest.approx((0.101, 0.766, 0.146), abs=1e-14)
    r.axes[1].setValue(475)
    d = r.base.enclosures
    assert d.variant and d.chamber
    moved = cavity(r.base, d.variant, d.chamber)
    changed = moved.sources[moved.ids.index(uid)][1]
    first, second = (0, 1, 0), (0, 2, 0)
    assert changed.mean(moved.lengths, first) == pytest.approx(0, abs=1e-14)
    assert abs(changed.mean(moved.lengths, second)) > abs(
        frozen.mean(moved.lengths, second)
    )
    e.tabs.setCurrentIndex(0)
    assert not hasattr(e.browser, "references")
    e.tabs.setCurrentIndex(2)
    assert r.base.enclosures == d and w.session.modified
    assert g.result.prediction is expected
    assert top.mode_plot.roots == roots
    w.session.undo()
    assert r.base.enclosures != d


def test_mode_overflow_replaces_previous_design(qtbot: QtBot, tmp_path: Path) -> None:
    p = example()
    path = tmp_path / "pair.lss"
    ProjectSession(
        replace(p, enclosures=p.enclosures.add_variant(duplicate=True))
    ).save(path)
    w = window(qtbot, tmp_path)
    assert w.session.open_project(path)
    w.enclosure_button.click()
    e = w.enclosure
    e.tabs.setCurrentIndex(2)
    r = e.resonances
    top = e.graphs.plots[TOP]
    assert top.mode_plot and top.mode_plot.roots
    ids = tuple(r.browser.systems)
    assert len(ids) == 2
    r.options.set_limit(20000)
    for uid in ids * 2:
        r.choose(uid)
        assert r.browser.selected == uid
        assert e.graphs.traces
        assert [(t.uid, t.result is r.live) for t in e.graphs.traces] == [
            (str(uid), True)
        ]
        assert not top.mode_plot.roots and not top.curves and not r.browser.bands[uid]
        assert r.warning.isVisible() and "upper frequency" in r.warning.text()
    r.options.set_limit(1500)
    assert top.mode_plot.roots and top.curves and not r.warning.isVisible()
    assert not w.session.modified
