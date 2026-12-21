"""Offscreen interaction checks for the project-independent viewport."""

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.schematic_view import SchematicView


@pytest.mark.parametrize("theme", [DARK, LIGHT])
def test_navigation(qtbot: QtBot, theme: Theme) -> None:
    view = SchematicView()
    qtbot.addWidget(view)
    view.apply_theme(theme)
    view.resize(341, 277)
    view.show()
    QApplication.processEvents()
    pos = QPoint(73, 45)
    point = view.mapToScene(pos)
    viewport = view.viewport()
    for pixels, angle in [(0, 120), (20, 120), (0, 30)]:
        previous = view.transform().m11()
        wheel = QWheelEvent(
            QPointF(pos),
            QPointF(viewport.mapToGlobal(pos)),
            QPoint(0, pixels),
            QPoint(0, angle),
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.ControlModifier,
            Qt.ScrollPhase.NoScrollPhase,
            False,
        )
        QApplication.sendEvent(viewport, wheel)
        assert view.transform().m11() > previous
        assert (view.mapFromScene(point) - pos).manhattanLength() <= 2
    for factor, limit in [(100, 4.5), (0.001, 0.225)]:
        view.zoom(pos, factor)
        assert view.transform().m11() == pytest.approx(limit)
        assert not view.grab().isNull()
    view._pan(QPoint(-80, -80))
    start = view.mapFromScene(point)
    offset = QPoint(32, 20)
    QTest.keyPress(view, Qt.Key.Key_Space)
    QTest.mousePress(viewport, Qt.MouseButton.LeftButton, pos=pos)
    QTest.mouseMove(viewport, pos + offset)
    QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=pos + offset)
    QTest.keyRelease(view, Qt.Key.Key_Space)
    assert view.mapFromScene(point) == start + offset


def test_pinch_event(qtbot: QtBot) -> None:
    from PySide6.QtGui import QNativeGestureEvent, QPointingDevice

    view = SchematicView()
    qtbot.addWidget(view)
    view.show()
    QApplication.processEvents()
    viewport = view.viewport()
    cursor = QPoint(50, 90)
    anchor = view.mapToScene(cursor)
    gesture = QNativeGestureEvent(
        Qt.NativeGestureType.ZoomNativeGesture,
        QPointingDevice.primaryPointingDevice(),
        2,
        cursor,
        cursor,
        viewport.mapToGlobal(cursor),
        0.25,
        QPointF(),
    )
    QApplication.sendEvent(viewport, gesture)
    assert gesture.isAccepted()
    assert view.transform().m11() == pytest.approx(0.9 * 1.25)
    assert (view.mapFromScene(anchor) - cursor).manhattanLength() <= 1


@pytest.mark.parametrize("theme", [DARK, LIGHT])
@pytest.mark.parametrize("angle", [0, 90, 180, 270])
def test_vector_library(qtbot: QtBot, theme: Theme, angle: int) -> None:
    from PySide6.QtWidgets import QGraphicsSimpleTextItem

    from loudspeakerstudio.dev_crossover import validation_project
    from loudspeakerstudio.models import ACVoltageSource, Resistor
    from loudspeakerstudio.ui.schematic_symbols import SymbolItem

    p = validation_project(["--low-mh", "1.2", "--low-uf", "6.8"])
    view = SchematicView()
    qtbot.addWidget(view)
    view.apply_theme(theme)
    parts = [
        *p.active_version.circuit.components[:4],
        Resistor(reference="R1", resistance_ohm=4.7),
        None,
    ]
    for part, unit in zip(parts, ("V", "mH", "µF", "Woofer", "Ω", ""), strict=True):
        item = SymbolItem(part, p, angle, theme)
        view.scene().addItem(item)
        assert not item.path().isEmpty()
        assert item.value.endswith(unit)
        if isinstance(part, ACVoltageSource):
            assert not item.label and part.reference not in item.toolTip()
            assert len(item.childItems()) == 1
        elif part is not None:
            assert item.label == part.reference
            assert len(item.childItems()) == 2
        for caption in item.childItems():
            assert isinstance(caption, QGraphicsSimpleTextItem)
            assert not caption.sceneTransform().isRotating()
            assert not caption.sceneBoundingRect().intersects(item.sceneBoundingRect())


def test_workspace_isolation(qtbot: QtBot) -> None:
    from loudspeakerstudio.ui.main_window import MainWindow

    w = MainWindow()
    qtbot.addWidget(w)
    w.resize(w.minimumSize())
    w.show()
    QApplication.processEvents()
    assert w.drivers.isVisible()
    w.workspace.click()
    QApplication.processEvents()
    p = w.session.project
    result = w.session.simulation.current
    canvas = w.crossover.canvas
    view = canvas.view
    sizes = w.splitter.sizes(), w.crossover.splitter.sizes()
    uid = p.active_version.circuit.components[0].component_id
    item = canvas.symbols[uid]
    pos = view.mapFromScene(item.scenePos())
    assert view.viewport().rect().contains(pos)
    QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=pos)
    assert item.isSelected() and item.value == w.crossover.properties.text()
    assert (
        "V1" not in item.value and item.value.endswith("V") and "RMS" not in item.value
    )
    view.zoom(pos, 1.3)
    w.apply_theme(LIGHT)
    assert canvas.symbols[uid].isSelected()
    assert view.transform().m11() == pytest.approx(0.9 * 1.3)
    assert sizes == (w.splitter.sizes(), w.crossover.splitter.sizes())
    assert w.session.project is p and not w.session.modified
    assert w.results.model.current is result
    assert not canvas.grab().isNull()
    w.apply_theme(DARK)
    view.scene().clearSelection()


@pytest.mark.parametrize(
    "rotation,positive", [(0, (-2, 0)), (90, (0, -2)), (180, (2, 0)), (270, (0, 2))]
)
def test_targets(qtbot: QtBot, rotation: int, positive: tuple[int, int]) -> None:
    from dataclasses import replace

    from loudspeakerstudio import models as m
    from loudspeakerstudio.models.schematic import Layout, Placement, Target
    from loudspeakerstudio.ui.schematic import SchematicCanvas, scene_point

    canvas = SchematicCanvas()
    qtbot.addWidget(canvas)
    canvas.resize(540, 480)
    canvas.show()
    QApplication.processEvents()
    p = m.Project()
    part = m.DriverElement(reference="D1")
    placement = Placement(part.component_id, (0, 0), rotation)
    p = p.update_version(
        replace(
            p.active_version,
            circuit=m.Circuit(components=(part,)),
            layout=Layout((placement,)),
        )
    )
    canvas.display(p)
    target = Target(part.component_id, "positive")
    assert canvas.targets[target] == scene_point(positive)
    assert canvas.targets[Target(part.component_id, "negative")] == -scene_point(
        positive
    )
    for scale in [0.225, 0.25, 1.0, 4.5]:
        view = canvas.view
        view.zoom(view.viewport().rect().center(), scale / view.transform().m11())
        mapped = view.mapFromScene(scene_point(positive))
        assert target in canvas.targets_at(mapped + QPoint(4, 3))
        assert target not in canvas.targets_at(mapped + QPoint(14, 0))
        assert canvas.snapped(mapped) == positive


def _scroll(
    view: SchematicView, pixels: QPoint, angle: QPoint, phase: Qt.ScrollPhase
) -> None:
    pos = QPoint(81, 78)
    event = QWheelEvent(
        pos,
        view.viewport().mapToGlobal(pos),
        pixels,
        angle,
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.ControlModifier
        if pixels.isNull() and not angle.isNull()
        else Qt.KeyboardModifier.NoModifier,
        phase,
        False,
    )
    QApplication.sendEvent(view.viewport(), event)
    assert event.isAccepted()


@pytest.mark.parametrize(
    "delta", [QPoint(9, 0), QPoint(0, -11), QPoint(-4, 7), QPoint(1, 1)]
)
def test_two_finger_pan(qtbot: QtBot, delta: QPoint) -> None:
    view = SchematicView()
    qtbot.addWidget(view)
    view.show()
    QApplication.processEvents()
    # Start away from the boundary to exercise both directions of travel.
    view._pan(QPoint(-80, -80))
    start = view.mapFromScene(0, 0)
    for _ in range(3):
        _scroll(view, delta, QPoint(0, 120), Qt.ScrollPhase.ScrollUpdate)
    assert view.mapFromScene(0, 0) == start + delta * 3
    assert view.transform().m11() == 0.9


def test_source_and_middle_drag(qtbot: QtBot) -> None:
    from PySide6.QtWidgets import QGraphicsEllipseItem

    from loudspeakerstudio.models.schematic import Target
    from loudspeakerstudio.ui.main_window import MainWindow

    w = MainWindow()
    qtbot.addWidget(w, before_close_func=lambda _: w.session.new_project())
    w.resize(w.minimumSize())
    w.show()
    QApplication.processEvents()
    w.workspace.click()
    QApplication.processEvents()
    c = w.crossover.canvas
    v = c.view
    p = w.session.project
    version = p.active_version
    result = w.session.simulation.current
    assert version.layout
    part = version.layout.parts[0]
    symbol = c.symbols[part.owner]
    start = v.mapFromScene(symbol.pos())
    assert start == QPoint(41, 81) and v.transform().m11() == 0.9
    pos = c.targets[Target(part.owner, "positive")]
    neg = c.targets[Target(part.owner, "negative")]
    assert v.mapFromScene(pos) == QPoint(41, 54)
    assert neg - pos == QPointF(0, 60)
    assert len(c.targets_at(v.mapFromScene(neg))) == 2
    assert sum(isinstance(i, QGraphicsEllipseItem) for i in v.scene().items()) == 1
    offset = QPoint(-27, -32)
    viewport = v.viewport()
    QTest.mousePress(viewport, Qt.MouseButton.MiddleButton, pos=start)
    assert viewport.cursor().shape() == Qt.CursorShape.ClosedHandCursor
    QTest.mouseMove(viewport, start + offset)
    QTest.mouseRelease(viewport, Qt.MouseButton.MiddleButton, pos=start + offset)
    assert v.mapFromScene(symbol.pos()) == start + offset
    assert not v.scene().selectedItems()
    _scroll(v, QPoint(), QPoint(0, 120), Qt.ScrollPhase.NoScrollPhase)
    _scroll(v, QPoint(-1, 4), QPoint(), Qt.ScrollPhase.ScrollUpdate)
    before = v.viewportTransform()
    w.drivers_button.click()
    w.apply_theme(LIGHT)
    w.workspace.click()
    QApplication.processEvents()
    assert before == v.viewportTransform()
    assert w.session.project is p and not w.session.modified
    assert w.session.simulation.current is result
    w.session.create_version()
    assert w.session.project.active_version.layout
    assert v.transform().m11() == 0.9
    assert v.mapFromScene(45, 90) == start
    w.apply_theme(DARK)


def test_pinch_overlapping_scroll(qtbot: QtBot) -> None:
    from PySide6.QtGui import QNativeGestureEvent, QPointingDevice

    v = SchematicView()
    qtbot.addWidget(v)
    v.show()
    QApplication.processEvents()
    pos = QPoint(55, 83)
    point = v.mapToScene(pos)
    kind = Qt.NativeGestureType
    for gesture in (
        kind.BeginNativeGesture,
        kind.ZoomNativeGesture,
        kind.EndNativeGesture,
    ):
        event = QNativeGestureEvent(
            gesture,
            QPointingDevice.primaryPointingDevice(),
            2,
            pos,
            pos,
            v.viewport().mapToGlobal(pos),
            0.25,
            QPointF(),
        )
        QApplication.sendEvent(v.viewport(), event)
        _scroll(v, QPoint(7, 11), QPoint(), Qt.ScrollPhase.ScrollUpdate)
        _scroll(v, QPoint(), QPoint(0, 120), Qt.ScrollPhase.NoScrollPhase)
    assert v.transform().m11() == pytest.approx(0.9 * 1.25)
    assert (v.mapFromScene(point) - pos).manhattanLength() <= 1


def test_unphased_pixel_scroll_with_live_results(qtbot: QtBot) -> None:
    from test_acoustic import crossover

    from loudspeakerstudio.application.session import ProjectSession
    from loudspeakerstudio.application.simulation import Confirmation
    from loudspeakerstudio.ui.main_window import MainWindow

    p, _ = crossover(3)
    s = ProjectSession(p)
    w = MainWindow(s)
    qtbot.addWidget(w, before_close_func=lambda _: s.new_project())
    w.show()
    QApplication.processEvents()
    s.simulation.confirm(p, Confirmation(compatible=True))
    result = s.simulation.current
    assert result.acoustic and result.acoustic.total and result.electrical
    view = w.crossover.canvas.view
    # Start away from the boundary to exercise both directions of travel.
    view._pan(QPoint(-80, -80))
    start = view.mapFromScene(0, 0)
    _scroll(view, QPoint(0, 20), QPoint(), Qt.ScrollPhase.NoScrollPhase)
    _scroll(view, QPoint(-4, -2), QPoint(-30, -15), Qt.ScrollPhase.NoScrollPhase)
    assert view.mapFromScene(0, 0) == start + QPoint(-4, 18)
    assert view.transform().m11() == 0.9
    _scroll(view, QPoint(), QPoint(0, -120), Qt.ScrollPhase.NoScrollPhase)
    assert view.transform().m11() == pytest.approx(0.81)
    assert s.simulation.current is result and s.project is p


@pytest.mark.parametrize("locale,expected", [("de_DE", "2,83V"), ("en_US", "2.83V")])
def test_source_caption(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, locale: str, expected: str
) -> None:
    from PySide6.QtCore import QLocale
    from PySide6.QtWidgets import QGraphicsSimpleTextItem

    from loudspeakerstudio.application.session import ProjectSession
    from loudspeakerstudio.ui import inspection_overlay
    from loudspeakerstudio.ui.schematic_symbols import SymbolItem

    monkeypatch.setattr(inspection_overlay, "_regional", lambda: QLocale(locale))
    p = ProjectSession().project
    (source,) = p.active_version.circuit.components
    for angle in (0, 90, 180, 270):
        item = SymbolItem(source, p, angle, DARK)
        (caption,) = item.childItems()
        assert isinstance(caption, QGraphicsSimpleTextItem)
        assert caption.text() == expected and item.toolTip() == expected
        assert source.reference == "V1"
        assert not caption.sceneTransform().isRotating()


@pytest.mark.parametrize("middle", [True, False])
def test_drag_stops_and_reverses_immediately(qtbot: QtBot, middle: bool) -> None:
    view = SchematicView()
    qtbot.addWidget(view)
    view.show()
    QApplication.processEvents()
    viewport = view.viewport()
    start = QPoint(55, 55)
    stop = QPoint(120, 100)
    button = Qt.MouseButton.MiddleButton if middle else Qt.MouseButton.LeftButton
    if not middle:
        QTest.keyPress(view, Qt.Key.Key_Space)
    QTest.mousePress(viewport, button, pos=start)
    QTest.mouseMove(viewport, stop)
    assert view.mapToScene(QPoint()) == QPointF()
    QTest.mouseMove(viewport, stop - QPoint(2, 1))
    assert view.mapToScene(QPoint()) == QPointF(2, 1) / 0.9
    QTest.mouseRelease(viewport, button, pos=stop - QPoint(2, 1))
    if not middle:
        QTest.keyRelease(view, Qt.Key.Key_Space)


def test_scroll_and_zoom_clamp_each_axis(qtbot: QtBot) -> None:
    view = SchematicView()
    qtbot.addWidget(view)
    view.show()
    QApplication.processEvents()
    phase = Qt.ScrollPhase.ScrollUpdate
    for _ in range(4):
        _scroll(view, QPoint(40, 40), QPoint(), phase)
        assert view.mapToScene(QPoint()) == QPointF()
    _scroll(view, QPoint(-700, -500), QPoint(), phase)
    assert view.mapToScene(QPoint()) == QPointF(700, 500) / 0.9
    _scroll(view, QPoint(760, -5), QPoint(), phase)
    assert view.mapToScene(QPoint()) == QPointF(0, 505) / 0.9
    pos = QPoint(100, 80)
    anchor = view.mapToScene(pos)
    view.zoom(pos, 0.5)
    assert view.mapToScene(QPoint()).x() == 0
    assert abs(view.viewportTransform().map(anchor).y() - pos.y()) <= 0.5
    _scroll(view, QPoint(-6, 999), QPoint(), phase)
    assert view.mapToScene(QPoint()) == QPointF(12, 0) / 0.9
    _scroll(view, QPoint(50, 50), QPoint(), phase)
    for _ in range(5):
        _scroll(view, QPoint(), QPoint(0, -120), Qt.ScrollPhase.NoScrollPhase)
        assert view.mapToScene(QPoint()) == QPointF()


@pytest.mark.parametrize("scale", [0.225, 0.99999999999999, 1.00000000000001])
def test_fractional_scroll_stays_inside_negative_bounds(
    qtbot: QtBot, scale: float
) -> None:
    view = SchematicView()
    qtbot.addWidget(view)
    view.show()
    QApplication.processEvents()
    # These limits expose rounding in the split scroll/transform inverse
    # independently of the installed font and symbol label widths.
    view.setSceneRect(-295, -292, 100000, 100000)
    view.zoom(QPoint(90, 80), scale / view.transform().m11())
    _scroll(view, QPoint(10000, 10000), QPoint(), Qt.ScrollPhase.ScrollUpdate)
    limits = view.sceneRect().topLeft()
    for origin in (
        view.mapToScene(QPoint()),
        view.viewportTransform().inverted()[0].map(QPointF()),
    ):
        margin = origin - limits
        assert 0 <= margin.x() * scale < 1.001
        assert 0 <= margin.y() * scale < 1.001


def test_large_negative_drawing_remains_reachable(qtbot: QtBot) -> None:
    from loudspeakerstudio.dev_schematic import example
    from loudspeakerstudio.ui.schematic import SchematicCanvas

    canvas = SchematicCanvas()
    qtbot.addWidget(canvas)
    canvas.resize(280, 210)
    canvas.display(example())
    canvas.show()
    QApplication.processEvents()
    v = canvas.view
    bounds = v.scene().itemsBoundingRect()
    assert bounds.width() > v.viewport().width() and bounds.left() < 0
    limits = v.sceneRect().topLeft()
    for scale in [1.0, 0.225, 0.25, 1.3, 4.5]:
        v.zoom(QPoint(90, 80), scale / v.transform().m11())
        _scroll(v, QPoint(10000, 10000), QPoint(), Qt.ScrollPhase.ScrollUpdate)
        margin = v.mapToScene(QPoint()) - limits
        assert 0 <= margin.x() * scale < 1.001 and 0 <= margin.y() * scale < 1.001
        assert v.viewport().rect().contains(v.mapFromScene(bounds.topLeft()))
        v.centerOn(bounds.bottomRight())
        assert v.viewport().rect().contains(v.mapFromScene(bounds.bottomRight()))
        assert v.sceneRect().topLeft() == limits


def test_pinch_out_at_initial_corner(qtbot: QtBot) -> None:
    from PySide6.QtGui import QNativeGestureEvent, QPointingDevice

    v = SchematicView()
    qtbot.addWidget(v)
    v.show()
    QApplication.processEvents()
    pos = QPoint(88, 72)
    for delta in (-0.2, -0.3, -0.1):
        gesture = QNativeGestureEvent(
            Qt.NativeGestureType.ZoomNativeGesture,
            QPointingDevice.primaryPointingDevice(),
            2,
            pos,
            pos,
            v.viewport().mapToGlobal(pos),
            delta,
            QPointF(),
        )
        QApplication.sendEvent(v.viewport(), gesture)
        assert v.mapToScene(QPoint()) == QPointF()
    assert v.transform().m11() == pytest.approx(0.9 * 0.8 * 0.7 * 0.9)
