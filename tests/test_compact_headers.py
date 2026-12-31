"""Crossover header geometry, input and menu lifetime across all six cells."""

from unittest.mock import patch

import pytest
from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenu, QWidget
from pytestqt.qtbot import QtBot
from test_component_properties import show
from test_delay_ui import drain
from test_diagram_workspace import LEFT, RIGHT, flush
from test_live_spatial import ALL, FRONT, fixture

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.diagram_layout import Kind, Position
from loudspeakerstudio.ui.diagram_workspace import PLOTS
from loudspeakerstudio.ui.preferences import Side
from loudspeakerstudio.ui.result_plots import SpinoramaDiagram
from loudspeakerstudio.ui.sonogram import SonogramDiagram

pytestmark = pytest.mark.usefixtures("six_diagrams")


@pytest.mark.parametrize("large", [False, True])
def test_control_geometry_in_every_cell(qtbot: QtBot, large: bool) -> None:
    original = QApplication.font()
    if large:
        font = QFont(original)
        font.setPointSizeF(original.pointSizeF() * 1.25)
        QApplication.setFont(font)
    try:
        w = show(qtbot, ProjectSession(fixture(2, FRONT)))
        drain(qtbot, w)
        d = w.diagrams
        height = d.response.header.height()
        for kind in Kind:
            for pos in Position:
                d.select(pos, kind)
            drain(qtbot, w)
            for theme, size in (
                (LIGHT, w.minimumSize()),
                (DARK, QSize(1500, 1000)),
                (DARK, QSize(2400, 1000)),
            ):
                w.apply_theme(theme)
                w.resize(size)
                flush()
                for p in d.panels:
                    bar = p.selector
                    title = bar.title
                    assert bar.height() == height and title.text()
                    assert title.font().bold()
                    assert (
                        not p.frequency.label.isVisible() and not p.frequency.labelText
                    )
                    assert p.frequency.labels[0][1] == "20 Hz"
                    assert p.frequency.labels[-1][1] == "20k"
                    assert p.frequency.height() < 2 * p.metrics.height()
                    assert p.view.height() > p.plot.height() - 3 * p.metrics.height()
                    if kind == Kind.SENSITIVITY:
                        assert not p.curves and "tolerance" in p.empty.text().lower()
                        assert p.empty.isVisible() and p.rect().contains(
                            p.empty.geometry()
                        )
                    assert PLOTS[kind][0] in title.accessibleName()
                    assert PLOTS[kind][0] in title.toolTip()
                    assert (
                        title.fontMetrics().horizontalAdvance(title.text()) + 14
                        <= title.width()
                    )
                    assert [
                        a.data() for a in title.choices.actions() if a.isChecked()
                    ] == [kind.value]
                    fixed = isinstance(p, SonogramDiagram)
                    assert bool(bar.curves) == (kind != Kind.IMPEDANCE and not fixed)
                    unit = {
                        Kind.PHASE: "°",
                        Kind.IMPEDANCE: "Ω",
                        Kind.DELAY: "ms",
                        Kind.SENSITIVITY: "dB",
                    }.get(kind, "dB re 0°" if fixed else "dB rel.")
                    assert p.unit.text() == unit
                    assert p.unit.width() >= p.unit.fontMetrics().horizontalAdvance(
                        unit
                    )
                    row: list[QWidget] = [title]
                    if bar.curves:
                        assert bar.curves.text() == "Curves"
                        assert bar.curves.width() >= bar.curves.sizeHint().width()
                        assert not bar.curves.font().bold()
                        # The title and unit bound the available interval.
                        # Larger system fonts can constrain it even at 1500 px.
                        gap = title.x()
                        assert gap in (3, 6)
                        button = bar.curves.geometry()
                        if kind == Kind.SPL:
                            t = bar.tolerances
                            assert t and t.text() in ("Tolerances", "Tol.", "±")
                            assert t.accessibleName() == "Tolerances"
                            assert t.height() == bar.curves.height()
                            assert t.x() == button.right() + 1 + gap
                            assert (
                                t.width()
                                >= t.fontMetrics().horizontalAdvance(t.text()) + 14
                            )
                            button = button.united(t.geometry())
                        else:
                            assert not bar.tolerances
                        left = title.geometry().right() + 1 + gap
                        right = p.unit.x() - gap - button.width()
                        assert left <= button.left() <= right
                        ideal = (bar.width() - button.width()) // 2
                        if size.width() == 2400:
                            assert left <= ideal <= right
                        if left <= ideal <= right:
                            center = button.center().x()
                            assert abs(center - bar.rect().center().x()) <= 1
                        else:
                            assert button.left() == (left if ideal < left else right)
                        row.append(bar.curves)
                        if bar.tolerances:
                            row.append(bar.tolerances)
                    row.append(p.unit)
                    minus, plus = p.controls.minus, p.controls.plus
                    if isinstance(p, SonogramDiagram):
                        assert not minus.isVisible() and not plus.isVisible()
                        assert p.options_action in p.controls.menu.actions()
                    else:
                        assert not minus.font().bold() and not plus.font().bold()
                        assert minus.text() == "−" and plus.text() == "+"
                        assert minus.width() >= 24 and minus.size() == plus.size()
                        assert minus.geometry().right() + 1 == plus.x()
                        row.extend([minus, plus])
                    for i, control in enumerate(row):
                        rect = control.geometry()
                        assert control.isVisible() and bar.rect().contains(rect)
                        assert rect.center().y() == bar.rect().center().y()
                        if i:
                            assert rect.left() > row[i - 1].geometry().right()
                            if control in (bar.curves, bar.tolerances):
                                assert rect.height() == max(
                                    22, bar.fontMetrics().height() + 6
                                )
                            else:
                                assert rect.height() == p.unit.height() >= 24
                    assert bar.width() - row[-1].geometry().right() - 1 == title.x()
    finally:
        QApplication.setFont(original)


def test_keyboard_and_grouped_limits(qtbot: QtBot) -> None:
    w = show(qtbot, ProjectSession(fixture(2, FRONT)))
    drain(qtbot, w)
    p = w.diagrams.response
    b = p.selector
    assert b.curves
    w.activateWindow()
    b.title.setFocus()
    flush()
    QTest.keyClick(b.title, Qt.Key.Key_Tab)
    assert b.curves.hasFocus()
    menu = b.curves.menu()
    # Qt 6.11 can close the popup inside keyClick, while 6.12 may return
    # with it still open. Offscreen does not restore the active window.
    with qtbot.waitSignal(menu.aboutToHide), qtbot.waitSignal(menu.aboutToShow):
        QTimer.singleShot(0, menu.close)
        QTest.keyClick(b.curves, Qt.Key.Key_Space)
    assert not menu.isVisible()
    w.activateWindow()
    qtbot.waitUntil(w.isActiveWindow)
    b.curves.setFocus()
    assert b.curves.hasFocus()
    QTest.keyClick(b.curves, Qt.Key.Key_Tab)
    assert b.tolerances and b.tolerances.hasFocus()
    QTest.keyClick(b.tolerances, Qt.Key.Key_Tab)
    minus, plus = p.controls.minus, p.controls.plus
    assert minus.hasFocus()
    original = p.state
    QTest.keyClick(minus, Qt.Key.Key_Space)
    assert p.state == original.adjusted(-1, True)
    QTest.keyClick(minus, Qt.Key.Key_Tab)
    assert plus.hasFocus()
    QTest.mouseClick(plus, Qt.MouseButton.LeftButton)
    assert p.state == original
    phase = w.diagrams.phase
    assert not phase.controls.plus.isEnabled()
    QTest.mouseClick(phase.controls.minus, Qt.MouseButton.LeftButton)
    assert phase.controls.plus.isEnabled()


@pytest.mark.parametrize("kind", [Kind.HORIZONTAL, Kind.VERTICAL])
def test_direction_actions_survive_menu_rebuilds(qtbot: QtBot, kind: Kind) -> None:
    w = show(qtbot, ProjectSession(fixture(2, ALL)))
    d, c = w.diagrams, w.results
    d.select(LEFT, kind)
    d.select(RIGHT, kind)
    drain(qtbot, w)
    a, b = c.direction_menus[LEFT], c.direction_menus[RIGHT]
    menu = a.button.menu()
    snapshot, current = c.snapshot, c.model.current
    with patch.object(c.live, "submit") as submit:
        for side in (Side.BOTH, Side.NEGATIVE, Side.POSITIVE, Side.BOTH):
            w.theme_action.trigger()
            menu.popup(a.button.mapToGlobal(a.button.rect().bottomLeft()))
            flush()
            actions = menu.actions()
            assert actions[0].text() == "Direction"
            assert [x.text() for x in actions[1:4]] == ["Positive", "Negative", "Both"]
            assert [x.text() for x in actions[1:4] if x.isChecked()] == [
                c.sides[LEFT].value
            ]
            assert actions[4].isSeparator()
            menu.close()
            next(x for x in actions if x.text() == side.value).trigger()
            assert c.sides[LEFT] == side and c.sides[RIGHT] == Side.POSITIVE
            menu.aboutToShow.emit()
            if side == Side.BOTH:
                assert len(a.available) == 36 and {0, 180} <= a.available.keys()
                if not a.hidden:
                    next(x for x in menu.actions() if x.text() == "10°").trigger()
                else:
                    assert not next(
                        x for x in menu.actions() if x.text() == "10°"
                    ).isChecked()
            assert a.hidden == {10} and not b.hidden
            assert c.snapshot is snapshot and c.model.current is current
        submit.assert_not_called()


def test_stable_actions_and_unavailable_submenu(qtbot: QtBot) -> None:
    w = show(qtbot, ProjectSession(fixture(2, FRONT)))
    d = w.diagrams
    d.select(LEFT, Kind.HORIZONTAL_SONOGRAM)
    d.select(RIGHT, Kind.DELAY)
    drain(qtbot, w)
    sono, spin = d.plots[LEFT], d.power
    assert isinstance(sono, SonogramDiagram) and isinstance(spin, SpinoramaDiagram)
    raster = sono.image.pixmap().cacheKey()
    assert spin.settings_action in spin.controls.menu.actions()
    assert w.results.spin_menu.problems
    with patch.object(w.results.live, "submit") as submit:
        for p in d.panels:
            button = p.selector.curves
            if not button:
                continue
            menu = button.menu()
            menu.aboutToShow.emit()
            first = menu.actions()
            assert first and spin.settings_action not in first
            menu.aboutToShow.emit()
            assert first == menu.actions()
            if p is spin:
                for _ in range(5):
                    next(x for x in menu.actions() if x.isCheckable()).trigger()
                    menu.aboutToShow.emit()
                    flush()
                    assert len(menu.findChildren(QMenu)) == 1
        assert sono.image.pixmap().cacheKey() == raster
        submit.assert_not_called()
