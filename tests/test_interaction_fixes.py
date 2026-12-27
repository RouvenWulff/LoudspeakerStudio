"""Owner retests on synthetic diagrams, including actual offscreen backing pixels."""

from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QImage, QNativeGestureEvent, QPointingDevice
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit
from pytestqt.qtbot import QtBot
from test_comparison import wait
from test_component_properties import show
from test_live_spatial import FRONT, fixture
from test_wire_moves import series_pair

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import ComponentState
from loudspeakerstudio.ui.diagram_layout import Kind, Position
from loudspeakerstudio.ui.numeric_edit import NumericEdit

CTRL = Qt.KeyboardModifier.ControlModifier
LEFT = Qt.MouseButton.LeftButton


class Paints(QObject):
    def __init__(self) -> None:
        super().__init__()
        self.count = 0

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.Paint:
            self.count += 1
        return False


@pytest.mark.parametrize("kind", [Kind.SPL, Kind.HORIZONTAL, Kind.IMPEDANCE])
def test_live_legend_pixels(qtbot: QtBot, kind: Kind) -> None:
    if QApplication.platformName() != "offscreen":
        pytest.skip("This test reads only the Qt offscreen window buffer")
    w = show(qtbot, ProjectSession(fixture(1, FRONT)))
    w.resize(1920, 1020)
    w.splitter.setSizes([300, 1620])
    w.diagrams.select(Position.TOP_LEFT, kind)
    w.diagrams.select(Position.TOP_RIGHT, kind)
    wait(qtbot, w)
    panel = w.diagrams.plots[Position.TOP_LEFT]
    key = panel.plot_legend
    other = w.diagrams.plots[Position.TOP_RIGHT].plot_legend
    other.show_action.trigger()
    other.place((1.0, 1.0))
    counter = Paints()
    key.installEventFilter(counter)
    window = w.winId()
    cache = panel.inspection.cache
    qtbot.waitUntil(lambda: not cache.image.isNull())
    qtbot.wait(50)
    initial = cache.image.cacheKey()
    other_paints = Paints()
    other.installEventFilter(other_paints)

    def pixels() -> QImage:
        # QWidget.grab/render would cause a paint, masking a stale cache.
        n = counter.count
        img = w.screen().grabWindow(window, 0, 0, w.width(), w.height()).toImage()
        assert counter.count == n and not img.isNull()
        return img

    base = pixels()

    def region() -> QRect:
        rect = QRect(key.mapTo(w, QPoint()), key.size())
        ratio = base.devicePixelRatio()
        physical = QRect(rect.topLeft() * ratio, rect.size() * ratio)
        assert base.rect().contains(physical)
        return physical

    key.show_action.trigger()
    qtbot.waitUntil(lambda: counter.count > 0)
    old = region()
    assert counter.count and base.copy(old) != pixels().copy(old)
    QTest.mousePress(key, LEFT, pos=QPoint(5, 5))
    for offset in (QPoint(240, 5), QPoint(240, 172)):
        target = key.bounds().topLeft() + offset
        painted = counter.count
        QTest.mouseMove(key, target - key.pos() + QPoint(5, 5))
        qtbot.waitUntil(lambda: counter.count > painted)
        assert key.pos() == target
        new = region()
        frame = pixels()
        assert not new.intersects(old)
        assert base.copy(old) == frame.copy(old)
        assert base.copy(new) != frame.copy(new)
        old = new
    QTest.mouseRelease(key, LEFT, pos=QPoint(5, 5))
    qtbot.wait(45)
    assert region() == old and pixels().copy(old) == frame.copy(old)
    previous = counter.count
    key.corners["Top Left"].trigger()
    qtbot.waitUntil(lambda: counter.count > previous)
    assert pixels().copy(old) == base.copy(old)
    assert pixels().copy(region()) != base.copy(region())
    last = region()
    key.hide_action.trigger()
    qtbot.waitUntil(lambda: pixels().copy(last) == base.copy(last))
    assert cache.image.cacheKey() == initial
    assert other.isVisible() and other.anchor == (1.0, 1.0) and not other_paints.count
    key.auto.trigger()
    assert key.isHidden()
    w.session.set_reference()
    wait(qtbot, w)
    qtbot.waitUntil(key.isVisible)
    qtbot.wait(45)
    key.hide_action.trigger()
    qtbot.wait(45)
    hidden = pixels()
    previous = counter.count
    key.auto.trigger()
    qtbot.waitUntil(lambda: counter.count > previous)
    assert pixels().copy(region()) != hidden.copy(region())
    QTest.mouseClick(key, LEFT)
    qtbot.waitUntil(key.details.isVisible)
    assert key.listing.isVisible() and key.listing.count() == len(key.items)
    key.details.hide()
    qtbot.waitUntil(lambda: not key.details.isVisible())
    assert key.isVisible()


@pytest.mark.parametrize("expanded", [False, True])
@pytest.mark.parametrize("size", [(1041, 747), (1440, 995)])
def test_zoom_precision(qtbot: QtBot, expanded: bool, size: tuple[int, int]) -> None:
    w = show(qtbot, ProjectSession())
    w.resize(*size)
    w.crossover.toggle.setChecked(expanded)
    qtbot.wait(30)
    c = w.crossover.canvas
    v = c.view
    state = w.session.project
    view = v.viewport()
    center = QRectF(view.rect()).center()
    errors: list[QPointF] = []

    def corner() -> QPointF:
        return v.mapToScene(QPoint())

    for i, steps in enumerate([1, 5, -5, 0]):
        v.restore_view("803.3333333333334 761.1111111111111 0.9")
        start = corner()
        anchor = center
        if steps:
            for _ in range(abs(steps)):
                (c.tools.zoom_in if steps > 0 else c.tools.zoom_out).click()
        else:
            pos = QPoint(113, 131)
            anchor = QPointF(pos)
            for increment in (0.048, 0.031, 0.06, 0.108):
                gesture = QNativeGestureEvent(
                    Qt.NativeGestureType.ZoomNativeGesture,
                    QPointingDevice.primaryPointingDevice(),
                    2,
                    pos,
                    pos,
                    view.mapToGlobal(pos),
                    increment,
                    QPointF(),
                )
                QApplication.sendEvent(view, gesture)
        scale = v.transform().m11()
        assert scale == pytest.approx(
            (0.99, 1.35, 0.45, 0.9 * 1.048 * 1.031 * 1.06 * 1.108)[i]
        )
        before = corner()
        if i % 2:
            v.setFocus()
            QTest.keyClick(v, Qt.Key.Key_0, CTRL)
        else:
            c.tools.percentage.click()
        after = corner()
        expected = start + anchor * (1 / 0.9 - 1 / scale)
        errors.extend([after - before, before - expected])
        assert v.transform().m11() == 0.9
        for _ in range(10):
            c.tools.percentage.click()
        assert after == corner()
    v.restore_view("803.3333333333334 761.1111111111111 0.9")
    start = corner()
    for scale in (0.45, 0.99, 1.35):
        for _ in range(100):
            v.zoom_center(scale)
            v.zoom_center(0.9)
        errors.append(corner() - start)
    # Fit uses the same fixed upper-left reference, even at a fractional scale.
    v.fit_content(QRectF(start.x(), start.y(), 1530, 1210))
    errors.append(corner() - start)
    assert w.session.project is state
    assert max(max(abs(p.x()), abs(p.y())) for p in errors) < 1e-8


def test_local_then_project_history(qtbot: QtBot, tmp_path: Path) -> None:
    s, _, r = series_pair()
    s.edit_component(r, "resistance_ohm", "4.7")
    s.save(tmp_path / "numeric.lss")
    w = show(qtbot, s)
    w.crossover.canvas.symbols[r].setSelected(True)
    p = w.crossover.properties
    n = p.nominal
    n.setFocus()
    n.end(False)
    original = s.project
    count = len(s.history.past)
    start = n.text()
    assert start.replace(",", ".") == "4.7"
    QTest.keyClick(n, Qt.Key.Key_Backspace)
    assert n.text() == start[:-1]
    QTest.keyClicks(n, "8")
    new = start[:-1] + "8"
    assert n.text() == new and n.isModified()
    QTest.keyClick(n, Qt.Key.Key_Z, CTRL)
    assert n.text() == start and not n.isModified()
    QTest.keyClick(n, Qt.Key.Key_Z, CTRL | Qt.KeyboardModifier.ShiftModifier)
    assert n.text() == new and n.isModified()
    assert s.project is original and not s.modified and len(s.history.past) == count
    QTest.keyClick(n, Qt.Key.Key_Return)
    changed = s.project
    assert changed != original and s.modified and n.hasFocus()
    assert len(s.history.past) == count + 1 and not n.isUndoAvailable()
    assert w.undo_action.isEnabled()
    QTest.keyClick(n, Qt.Key.Key_Z, CTRL)
    assert s.project == original and not s.modified and n.text() == start
    QTest.keyClick(n, Qt.Key.Key_Z, CTRL | Qt.KeyboardModifier.ShiftModifier)
    assert s.project == changed and s.modified and n.text() == new
    n.selectAll()
    QTest.keyClicks(n, "3.100e-")
    assert not w.undo_action.isEnabled()
    QTest.keyClick(n, Qt.Key.Key_Z, CTRL)
    assert n.text() == new and s.project is changed
    QTest.keyClick(n, Qt.Key.Key_Escape)
    assert not n.isRedoAvailable()
    assert type(p.reference) is QLineEdit
    n.setFocus()
    n.selectAll()
    QTest.keyClicks(n, "6,240")
    QTest.keyClick(n, Qt.Key.Key_Return)
    assert len(s.history.past) == count + 2
    w.undo_action.trigger()
    assert s.project == changed and n.text() == new


@pytest.mark.parametrize("text", ["0,00500", "0.2080", "4.", "3e-"])
def test_numeric_clipboard_and_context(qtbot: QtBot, text: str) -> None:
    if QApplication.platformName() != "offscreen":
        pytest.skip("Only use Qt's isolated offscreen clipboard")
    edit = NumericEdit()
    qtbot.addWidget(edit)
    edit.setText("12.34")
    edit.show()
    edit.selectAll()
    edit.cut()
    QApplication.clipboard().setText(text)
    edit.paste()
    assert edit.text() == text
    for name, value in [("edit-undo", "12.34"), ("edit-redo", text)]:
        menu = edit.createStandardContextMenu()
        next(a for a in menu.actions() if a.objectName() == name).trigger()
        menu.deleteLater()
        assert edit.text() == value
    edit.undo()
    edit.selectAll()
    QTest.keyClicks(edit, "0.3")
    assert not edit.isRedoAvailable()


def test_loss_tolerance_and_rebind(qtbot: QtBot) -> None:
    s, c, r = series_pair()
    w = show(qtbot, s)
    panel = w.crossover
    panel.canvas.symbols[c].setSelected(True)
    p = panel.properties
    loss = p.loss
    assert loss.text() == ""
    loss.setFocus()
    QTest.keyClicks(loss, "0,27")
    loss.undo()
    assert loss.text() == "" and not loss.isModified()
    loss.redo()
    assert loss.text() == "0,27"
    QTest.keyClick(loss, Qt.Key.Key_Return)
    p.tolerance.activated.emit(p.tolerance.count() - 1)
    QTest.keyClicks(p.custom, "2.75")
    QTest.keyClick(p.custom, Qt.Key.Key_Backspace)
    QTest.keyClicks(p.custom, "8")
    p.custom.undo()
    assert p.custom.text() == ""
    p.custom.redo()
    assert p.custom.text() == "2.78"
    p.custom.undo()
    panel.canvas.view.clear_selection()
    panel.canvas.symbols[r].setSelected(True)
    assert not p.custom.isRedoAvailable() and not p.nominal.isUndoAvailable()


def test_direct_state_group(qtbot: QtBot) -> None:
    s, c, r = series_pair()
    w = show(qtbot, s)
    canvas = w.crossover.canvas
    v = canvas.view
    canvas.symbols[c].setSelected(True)
    before = s.project
    count = len(s.history.past)
    for expected in ComponentState:
        v._menu(c, QPoint())
        actions = v.menu.actions()
        assert [a.text() for a in actions] == [
            "Zoom to Fit",
            "",
            "Rotate",
            "",
            "Active",
            "Bypassed",
            "Open Circuit",
            "",
            "Delete",
            "",
            "Export Graphics…",
            "Export Bill of Materials…",
        ]
        group = actions[4:7]
        assert group == v.state_group.actions() and v.state_group.isExclusive()
        assert all(a.isCheckable() and a.icon().isNull() for a in group)
        assert [a.text() for a in group if a.isChecked()] == [
            canvas.symbols[c].state.value
        ]
        action = next(a for a in group if a.text() == expected.value)
        v.menu.close()
        action.trigger()
        assert canvas.symbols[c].state == expected
        assert w.crossover.properties.state.currentText() == expected.value
        assert v.selected() == {c}
        count += int(expected != ComponentState.ACTIVE)
        assert len(s.history.past) == count
        action.trigger()
        assert len(s.history.past) == count
    s.undo()
    assert canvas.symbols[c].state == ComponentState.BYPASSED
    s.undo()
    assert s.project == before
    s.redo()
    assert w.crossover.properties.state.currentText() == "Bypassed"
    canvas.symbols[r].setSelected(True)
    v._menu(c, QPoint())
    assert [a.text() for a in v.menu.actions()] == [
        "Zoom to Fit",
        "",
        "Delete",
        "",
        "Export Graphics…",
        "Export Bill of Materials…",
    ]
    v.menu.close()
    v.clear_selection()
    layout = s.project.active_version.layout
    assert layout
    for uid in (layout.parts[0].owner, layout.grounds[0].owner):
        v.clear_selection()
        canvas.symbols[uid].setSelected(True)
        v._menu(uid, QPoint())
        assert not {a.text() for a in v.menu.actions()}.intersection(
            x.value for x in ComponentState
        )
        v.menu.close()
