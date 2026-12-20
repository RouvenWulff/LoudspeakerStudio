"""Preview, cancel and confirm a capacitor covering a whole horizontal leg."""

from unittest.mock import patch

import pytest
from PySide6.QtCore import QPoint
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from test_placement_rotation import drag_tool
from test_schematic_contacts import endpoint, paths
from test_schematic_gestures import assert_ring, grid, markers_at
from test_wiring import drawing, node, pin
from test_wiring_ui import KEY, LEFT, RIGHT, hover
from test_wiring_ui import window as window

from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.schematic_preview import Preview


@pytest.mark.parametrize("theme", [LIGHT, DARK])
@pytest.mark.parametrize("mode", ["button", "key", "drag", "move", "disconnect"])
def test_boundary_preview(window: MainWindow, theme: Theme, mode: str) -> None:
    window.apply_theme(theme)
    s = window.session
    view = window.crossover.canvas.view
    port = view.viewport()
    c1 = s.place_symbol(Tool.C, (7, 9))
    start = pin(c1, True)
    s.connect_wire(start, (13, 4), open_end=True)
    end = endpoint(s, (13, 4))
    moving = mode in ("move", "disconnect")
    existing = s.place_symbol(Tool.C, (11, 13)) if moving else None
    if moving:
        QTest.mouseClick(view.canvas.tools.modes[mode == "disconnect"], LEFT)
    before = s.project
    result = s.simulation.current
    target = grid(11, 9) + QPoint(-6, 5)
    edits = []

    def changed() -> None:
        edits.append(s.project)
        window._refresh()

    s.on_change = changed
    for cancel in (True, False):
        button = view.canvas.tools.buttons[Tool.C]
        if mode == "drag":
            button, local = drag_tool(window, Tool.C, target)
            QTest.mouseClick(button, RIGHT, pos=local)
            assert view.angle == 90 and not view.slot()
            QTest.mouseClick(button, RIGHT, pos=local)
        elif moving:
            QTest.mousePress(port, LEFT, pos=grid(11, 13))
            QTest.mouseMove(port, target)
        else:
            if mode == "button":
                QTest.mouseClick(button, LEFT)
            else:
                QTest.keyClick(view, KEY.Key_C)
            hover(port, target)
        assert view._grid() == (11, 9)
        if mode != "disconnect":
            slot = view.slot()
            assert slot and not slot.open_ends
            assert (slot.first, slot.last) == ((9, 9), (13, 9))
        with patch.object(Preview, "badge", autospec=True) as badge:
            assert not port.grab().isNull()
            assert badge.call_args.args[1].endswith("Insert in wire")
        assert s.project is before and not edits and s.simulation.current is result
        if cancel:
            QTest.keyClick(view, KEY.Key_Escape)
        if mode == "drag":
            QTest.mouseRelease(button, LEFT, pos=local)
        elif moving:
            QTest.mouseRelease(port, LEFT, pos=target)
        elif not cancel:
            QTest.mouseClick(port, LEFT, pos=target)
        if cancel:
            assert s.project is before and not edits and s.simulation.current is result
            assert paths(s) == [((9, 9), (13, 9), (13, 4))]
    assert edits == [s.project]
    c2 = drawing(s).parts[-1]
    assert existing is None or existing == c2.owner
    assert (c2.anchor(True), c2.anchor(False)) == ((9, 9), (13, 9))
    assert node(s, start) == node(s, pin(c2.owner)) is not None
    assert node(s, end) == node(s, pin(c2.owner, True)) is not None
    assert node(s, start) != node(s, end)
    assert paths(s) == [((13, 9), (13, 4))]
    assert_ring(window, 13, 4)
    assert_ring(window, 5, 9)
    for x in (9, 13):
        (marker,) = markers_at(window, x, 9)
        assert marker.pen().color() == QColor(theme.text) and marker.rect().width() < 5
    assert not port.grab().isNull()
