"""Deliver wheel and trackpad input through the top-level Qt window."""

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QDoubleSpinBox,
    QLineEdit,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)
from pytestqt.qtbot import QtBot
from test_enclosure_ui import window
from test_interactive_cabinet import example

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.ui.dropdown import Dropdown
from loudspeakerstudio.ui.wheel import wheel_on_focus


@pytest.mark.parametrize("kind", [Dropdown, QSpinBox, QDoubleSpinBox])
def test_scroll_through_parameter(
    qtbot: QtBot, kind: type[Dropdown] | type[QSpinBox] | type[QDoubleSpinBox]
) -> None:
    area = QScrollArea()
    qtbot.addWidget(area)
    page = QWidget()
    form = QVBoxLayout(page)
    other = QLineEdit()
    form.addWidget(other)
    read: Callable[[], float]
    field = kind()
    if isinstance(field, Dropdown):
        field.addItems(["A", "B", "C"])
        field.setCurrentIndex(1)
        read = field.currentIndex
    else:
        wheel_on_focus(field)
        field.setValue(1)
        read = field.value
    form.addWidget(field)
    form.addSpacing(550)
    area.setWidget(page)
    area.resize(300, 190)
    area.show()
    area.activateWindow()
    other.setFocus()
    QApplication.processEvents()
    win = area.windowHandle()
    assert win and other.hasFocus()
    bar = area.verticalScrollBar()
    for delta, pixel in [(-120, 0), (-15, -5), (0, -5)]:
        bar.setValue(0)
        pos = field.mapTo(area, field.rect().center())
        QTest.wheelEvent(win, pos, QPoint(0, delta), QPoint(0, pixel))
        QApplication.processEvents()
        assert other.hasFocus() and read() == 1
        if delta == -120:
            assert bar.value() > 0
    bar.setValue(0)
    QTest.keyClick(other, Qt.Key.Key_Tab)
    assert field.hasFocus()
    QTest.wheelEvent(win, field.mapTo(area, field.rect().center()), QPoint(0, -120))
    assert read() != 1 and bar.value() == 0


def test_scroll_does_not_move_driver(qtbot: QtBot, tmp_path: Path) -> None:
    path = tmp_path / "cabinet.lss"
    p = example()
    ProjectSession(
        replace(p, enclosures=p.enclosures.add_variant(duplicate=True))
    ).save(path)
    w = window(qtbot, tmp_path)
    assert w.session.open_project(path)
    w.enclosure_button.click()
    w.enclosure.tabs.setCurrentIndex(2)
    w.activateWindow()
    w.drivers_button.setFocus(Qt.FocusReason.TabFocusReason)
    QApplication.processEvents()
    s = w.session
    before = s.project
    field = w.enclosure.resonances.axes[0]
    pos = field.mapTo(w, field.rect().center())
    win = w.windowHandle()
    assert win and field.isVisible() and not field.hasFocus()
    QTest.wheelEvent(win, pos, QPoint(0, -120))
    assert s.project is before and not s.modified and not s.history.past
    field.setFocus(Qt.FocusReason.OtherFocusReason)
    QTest.keyClick(field, Qt.Key.Key_Shift)
    QTest.wheelEvent(win, pos, QPoint(0, -120))
    assert s.project is before and not s.modified and not s.history.past
    QTest.mouseClick(field, Qt.MouseButton.LeftButton)
    QTest.wheelEvent(win, pos, QPoint(0, -120))
    assert s.modified and len(s.history.past) == 1
    s.undo()
    assert s.project == before
    r = w.enclosure.resonances
    QTest.mouseClick(field, Qt.MouseButton.LeftButton)
    r.choose(next(uid for uid in r.browser.systems if uid != r.browser.selected))
    changed = s.project
    QTest.wheelEvent(win, field.mapTo(w, field.rect().center()), QPoint(0, -120))
    assert changed is s.project and not s.modified and not s.history.past
