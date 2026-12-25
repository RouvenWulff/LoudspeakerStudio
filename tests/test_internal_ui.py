"""Direct manipulation, layout and projected callouts in the native widget tree."""

from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QPoint, QRectF, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from test_cabinet_tree import cabinet, pixel
from test_interactive_cabinet import example
from test_internal_chambers import variant
from test_partitions import wheel

from loudspeakerstudio.application.chambers import change_internal
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.cabinet_inputs import NET


def test_direct(qtbot: QtBot, tmp_path: Path) -> None:
    panel = cabinet(qtbot, tmp_path / "internal.lss", example())
    e = panel.owner
    s = e.session
    panel.actions_for_selection()
    next(
        a for a in panel.menu.actions() if a.text() == "Add internal chamber"
    ).trigger()
    QApplication.processEvents()
    inspector = panel.structures.inner
    v = variant(s)
    inner = v.internals[0]
    assert inspector.isVisible() and panel.scene.room == inner.other
    assert (
        panel.structures.name.mapTo(e, QPoint()).y()
        < e.principle.mapTo(e, QPoint()).y()
    )
    assert e.inputs.wall.currentData() == "depth"
    assert e.viewport_scroll.horizontalScrollBar().maximum() == 0
    inspector.full[2].click()
    assert not inspector.sizes[4].isEnabled() and inspector.sizes[4].value() == 280
    assert e.inputs.wall.findData("depth") == -1
    inspector.full[2].click()
    assert variant(s) == v
    inspector.sizes[4].setValue(120)
    assert variant(s).internals[0].depth == 120
    inspector.sizes[4].setValue(900)
    assert inspector.error.isVisible() and inspector.sizes[4].value() == 120
    e.inputs.wall.setCurrentIndex(e.inputs.wall.findData("depth"))
    net = e.inputs.inputs[NET]
    net.setFocus()
    net.selectAll()
    QTest.keyClicks(net, "2.1")
    QTest.keyClick(net, Qt.Key.Key_Return)
    QApplication.processEvents()
    assert variant(s).internals[0].depth != 120
    e.view.fit.click()
    panel.select(inner.source)
    QApplication.processEvents()
    assert not inspector.isVisible() and e.inputs.inputs[NET].isReadOnly()
    side = e.view.side
    rect = side.rect_for(panel.scene.layout.envelopes[inner.other])
    start = rect.center().toPoint()
    left = Qt.MouseButton.LeftButton
    QTest.mouseClick(side, left, pos=start)
    QApplication.processEvents()
    assert panel.scene.room == inner.other and inspector.isVisible()
    before = variant(s)
    QTest.mousePress(side, left, pos=start)
    end = start + QPoint(0, 21)
    QTest.mouseMove(side, end)
    assert variant(s) == before and panel.scene.internals != before.internals
    QTest.mouseRelease(side, left, pos=end)
    moved = variant(s)
    assert moved.internals[0].y > before.internals[0].y
    s.undo()
    assert variant(s) == before
    s.redo()
    assert variant(s) == moved
    QApplication.processEvents()
    r = side.rect_for(panel.scene.layout.envelopes[inner.other])
    edge = QPoint(round(r.right()), round(r.center().y()))
    QTest.mousePress(side, left, pos=edge)
    QTest.mouseMove(side, edge + QPoint(16, 0))
    assert inspector.sizes[4].value() > moved.internals[0].depth
    QTest.keyClick(side, Qt.Key.Key_Escape)
    QTest.mouseRelease(side, left, pos=edge)
    assert (
        variant(s) == moved and inspector.sizes[4].value() == moved.internals[0].depth
    )
    QTest.mousePress(side, left, pos=edge)
    QTest.mouseMove(side, edge + QPoint(16, 0))
    QTest.mouseRelease(side, left, pos=edge + QPoint(16, 0))
    assert variant(s).internals[0].depth > moved.internals[0].depth
    inspector.full[0].click()
    assert not inspector.sizes[0].isEnabled()
    assert not inspector.sizes[2].isEnabled()
    e.inputs.displacement.setChecked(True)
    assert not panel.structures.targets.isVisible()
    panel.select(None)
    assert panel.structures.targets.isVisible()
    assert "panels" in panel.structures.breakdown.text()
    panel.select(inner.other)
    inspector.full[0].click()
    inspector.sizes[2].setValue(170)
    inspector.full[0].click()
    shell = variant(s).shell
    assert shell
    s.edit_enclosure(e.designs.set_cabinet(replace(shell, width=0.19)), "Shrink")
    inspector.full[0].click()
    assert inspector.sizes[2].isEnabled() and inspector.sizes[2].value() == 150
    inspector.remove.click()
    assert not variant(s).internals and len(variant(s).chambers) == 1
    assert not panel.structures.targets.isVisible()


def test_cut_plane_and_colors(qtbot: QtBot, tmp_path: Path) -> None:
    panel = cabinet(qtbot, tmp_path / "off.lss", example())
    e = panel.owner
    panel.structures.enclose(None)
    s = e.session
    i = replace(
        variant(s).internals[0],
        x=65,
        y=125,
        width=70,
        height=140,
        depth=140,
        thickness=12,
    )
    s.edit_enclosure(change_internal(s.project, i), "Offset")
    side = e.view.side
    tree = panel.tree
    for theme in (LIGHT, DARK):
        e.apply_theme(theme)
        QApplication.processEvents()
        row = tree.topLevelItem(0)
        assert row
        child = row.child(0)
        assert child
        image = tree.viewport().grab().toImage()
        assert pixel(
            image, tree.viewport().width() - 4, tree.visualItemRect(row).center().y()
        ) == QColor(theme.header)
        assert pixel(
            image, tree.viewport().width() - 4, tree.visualItemRect(child).center().y()
        ) == QColor(theme.canvas)
        outside = side.grab().toImage()
        rect = side.rect_for(panel.scene.layout.envelopes[i.other])
        s.edit_enclosure(change_internal(s.project, replace(i, x=120)), "Centre")
        cut = side.grab().toImage()
        x = round(rect.center().x())
        y = round(rect.top() + side.scale * 6)
        assert pixel(outside, x, y) != pixel(cut, x, y)
        s.undo()


def test_callouts_and_capacity(qtbot: QtBot, tmp_path: Path) -> None:
    p = example()
    p = replace(p, enclosures=p.enclosures.quantity(8))
    panel = cabinet(qtbot, tmp_path / "capacity.lss", p)
    assert panel.tree.verticalScrollBar().maximum() == 0
    e = panel.owner
    e.window().resize(1300, 620)
    QApplication.processEvents()
    assert panel.tree.verticalScrollBar().maximum() > 0
    e.window().resize(1366, 800)
    QApplication.processEvents()
    assert panel.tree.verticalScrollBar().maximum() == 0
    d = e.view.drawing
    a, b = panel.scene.parts[:2]
    a = replace(
        a, mount=replace(a.mount, face="front", x=120, y=291), width=130, height=130
    )
    b = replace(
        b, mount=replace(b.mount, face="front", x=120, y=113), width=105, height=105
    )
    panel.scene.bind(panel.box, [a, b], a.id)
    for zoom in (0, 1, -1):
        if zoom:
            QApplication.sendEvent(d, wheel(zoom))
        QApplication.processEvents()
        d.grab()
        obstacle = QRectF(0, 0, 105 * d.scale, 105 * d.scale)
        obstacle.moveCenter(d.centre(b.mount))
        assert len(d.callouts) == 2
        assert not d.callouts[0].intersects(d.callouts[1])
        for r in d.callouts:
            assert QRectF(d.rect()).contains(r)
            assert not r.intersects(obstacle)
