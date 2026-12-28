"""Direct manipulation, section ink and isolated preview state."""

from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from test_cabinet_tree import cabinet
from test_graphical_cabinet import LEFT, RIGHT, point
from test_interactive_cabinet import BOX
from test_internal_chambers import variant
from test_physical_rooms import empty

from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.brace_drawing import paths


@pytest.mark.parametrize("kind", ["Window", "Cross", "T", "Shelf", "Bar"])
def test_brace_gestures(qtbot: QtBot, tmp_path: Path, kind: str) -> None:
    p = empty()
    p = replace(p, enclosures=p.enclosures.set_cabinet(replace(BOX, bracing=0.001)))
    panel = cabinet(qtbot, tmp_path / "gestures.lss", p)
    tools = panel.tools
    e = panel.owner
    s = e.session
    d = e.view.drawing
    original = s.project
    count = len(s.history.past)
    tools.buttons["brace"].click()
    choice = next(
        a
        for a in tools.menu.actions()
        if a.text() == ("T-Brace" if kind == "T" else kind + " brace")
    )
    tools.menu.close()
    choice.trigger()
    pos = point(d, 120, 165)
    QTest.mouseClick(d, RIGHT, pos=pos)
    assert tools.draft and tools.draft.axis == 2
    assert s.project is original
    QTest.keyClick(d, Qt.Key.Key_Escape)
    assert not tools.active and s.project is original
    tools.brace(kind)
    tools.update_at(d, QPointF(pos))
    assert tools.draft and tools.draft.result and "Net" in tools.draft.label
    assert s.project is original
    QTest.mouseClick(d, LEFT, pos=pos)
    QApplication.processEvents()
    (b,) = variant(s).braces
    assert b.kind == kind and not tools.active
    if kind in ("Cross", "T", "Bar"):
        assert (b.thickness, b.width) == (50, 20)
    else:
        assert b.thickness == 20
    f = panel.brace_form
    assert f.item == b and f.isVisible() and not e.cabinet_section.isVisible()
    assert len(s.history.past) == count + 1
    assert panel.tree.currentItem() is panel.items[b.id]
    assert not e.inputs.inputs["bracing"].isEnabled()
    e.inputs.include.click()
    assert variant(s).include_manual
    s.undo()
    assert not variant(s).include_manual
    panel.select(b.id)
    for theme in (DARK, LIGHT):
        e.apply_theme(theme)
        for i in range(8):
            e.view.views.setCurrentIndex(i)
            QApplication.processEvents()
            assert not d.grab().isNull()
    e.view.views.setCurrentIndex(0)
    QApplication.processEvents()
    sizes = e.panes.sizes()
    tools.maximum.click()
    QApplication.processEvents()
    assert e.panes.charts.isHidden() and e.panes.sizes()[1] == sizes[1]
    tools.maximum.click()
    QApplication.processEvents()
    assert e.panes.sizes() == sizes
    tools.maximum.click()
    tools.brace(kind)
    QTest.keyClick(d, Qt.Key.Key_Escape)
    assert tools.maximum.isChecked() and not tools.active
    QTest.keyClick(d, Qt.Key.Key_Escape)
    QApplication.processEvents()
    assert not tools.maximum.isChecked() and e.panes.sizes() == sizes
    assert panel.scene.uid == b.id
    f.detail.click()
    QApplication.processEvents()
    assert e.view.detail.isVisible() and not e.view.detail.grab().isNull()
    tools.zoom(1.2)
    assert e.view.detail.zoom == 1.2
    tools.fit.click()
    assert e.view.detail.zoom == 1.0
    f.detail.click()
    assert e.view.views.currentIndex() == 0 and panel.scene.uid == b.id
    if kind == "Bar":
        QTest.keyClick(d, Qt.Key.Key_Right)
        assert variant(s).braces[0].point[0] == b.point[0] + 1
    else:
        QTest.keyClick(d, Qt.Key.Key_Down, Qt.KeyboardModifier.ShiftModifier)
        assert variant(s).braces[0].point[1] == b.point[1] + 10
    s.undo()
    assert variant(s).braces == (b,)
    panel.select(b.id)
    if kind == "Window":
        section = e.view.strip.drawings[1]
        assert section.face == "section"
        material, _, hatch = paths(section, panel.scene.assembly.stock[b.id])
        assert hatch and material.contains(QPointF(point(section, 30, b.point[1] + 10)))
        assert not material.contains(QPointF(point(section, 160, b.point[1] + 10)))
        f.expand.click()
        f.fields["0"].setValue(23)
        b = variant(s).braces[0]
        assert b.edges == (23, 30, 30, 30)
        panel.select(None)
        n = len(s.history.past)
        QTest.mousePress(d, LEFT, pos=point(d, 75, 175))
        QTest.mouseMove(d, point(d, 75, 211))
        assert variant(s).braces == (b,)
        QTest.mouseRelease(d, LEFT, pos=point(d, 75, 211))
        assert len(s.history.past) == n + 1
        assert abs(variant(s).braces[0].point[1] - 201) <= 2
        s.undo()
        assert variant(s).braces == (b,)
        panel.select(b.id)
        f.duplicate()
        QTest.mouseClick(d, LEFT, pos=pos)
        assert tools.active and variant(s).braces == (b,)
        QTest.mouseClick(d, LEFT, pos=point(d, 120, 300))
        a, c = variant(s).braces
        assert a.id != c.id and a.edges == c.edges
        QTest.keyClick(d, Qt.Key.Key_Delete)
        assert variant(s).braces == (b,)
        s.undo()
        assert variant(s).braces == (a, c)
        s.redo()
        assert variant(s).braces == (b,)
    if kind == "Shelf":
        f.add.click()
        assert len(variant(s).braces[0].holes) == 2
        f.shape.setCurrentIndex(1)
        f.fields["cut_radius"].setValue(4)
        assert variant(s).braces[0].holes[1].radius == 4
        f.drop.click()
        assert variant(s).braces == (b,)
        e.view.views.setCurrentIndex(7)
        QApplication.processEvents()
        assert d.face == "bottom"
        QTest.mousePress(d, LEFT, pos=point(d, 120, 160))
        QTest.mouseRelease(d, LEFT, pos=point(d, 130, 160))
        assert abs(variant(s).braces[0].holes[0].x - 110) <= 1
        s.undo()
        assert variant(s).braces == (b,)
    e.tabs.setCurrentIndex(0)
    assert not f.isVisible()
    e.tabs.setCurrentIndex(1)
    panel.select(b.id)
    assert f.item == b
    tools.delete()
    assert not variant(s).braces and e.inputs.inputs["bracing"].isEnabled()


def test_numeric_and_context(qtbot: QtBot, tmp_path: Path) -> None:
    panel = cabinet(qtbot, tmp_path / "numeric.lss", empty())
    e = panel.owner
    s = e.session
    f = panel.brace_form
    d = e.view.drawing
    panel.tools.brace("Window")
    QTest.mouseClick(d, LEFT, pos=point(d, 120, 165))
    before = variant(s).braces[0]
    width = f.fields["width"]
    width.setFocus()
    wheel = QWheelEvent(
        QPointF(15, 10),
        QPointF(),
        QPoint(),
        QPoint(0, 120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.ScrollUpdate,
        False,
    )
    QApplication.sendEvent(width, wheel)
    assert variant(s).braces[0] == before
    QTest.mouseClick(width, LEFT)
    QApplication.sendEvent(width, wheel)
    assert variant(s).braces[0].width == 31
    f.name.setText("Upper window")
    f.name.editingFinished.emit()
    row = panel.tree.currentItem()
    assert row and "Upper window" in row.text(0)
    f.kind.setCurrentIndex(2)
    assert variant(s).braces[0].kind == "Cross" and variant(s).braces[0].width == 31
    panel.tools.rotate()
    assert variant(s).braces[0].axis == 2
    panel.tools.rotate()
    assert variant(s).braces[0].axis == 0
    assert variant(s).braces[0].id == before.id
    panel.select(None)
    e.inputs.volume_mode.setCurrentIndex(1)
    assert not panel.tools.isVisible() and before.id not in panel.items
    e.inputs.volume_mode.setCurrentIndex(0)
    panel.select(before.id)
    assert f.item == variant(s).braces[0]
    f.fields["width"].setValue(1000)
    assert f.warning.isVisible() and variant(s).braces[0].width == 31
