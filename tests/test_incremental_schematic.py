"""Exercise in-place updates through the real session and scene."""

from unittest.mock import patch

import pytest
from PySide6.QtCore import QRectF
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from test_component_properties import enter, show, wheel
from test_wiring import drawing, routed_network

from loudspeakerstudio import models as m
from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.ui import schematic_symbols
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.schematic import SchematicCanvas


def rendered(canvas: SchematicCanvas) -> QImage:
    image = QImage(1200, 900, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(0)
    with QPainter(image) as painter:
        canvas.view.scene().render(
            painter, QRectF(image.rect()), canvas.content_bounds()
        )
    return image


@pytest.mark.parametrize("theme", [LIGHT, DARK])
def test_wheel_and_properties_preserve_scene(qtbot: QtBot, theme: Theme) -> None:
    s, _ = routed_network(3)
    uid = s.place_symbol(Tool.R, (17, 3), series=True)
    w = show(qtbot, s)
    w.apply_theme(theme)
    canvas = w.crossover.canvas
    view = canvas.view
    scene = view.scene()
    view.zoom_to_fit()
    view.toolbar_zoom(1)
    item = canvas.symbols[uid]
    item.setSelected(True)
    props = w.crossover.properties
    props.series.setCurrentText("E6")
    props.nominal.setFocus()
    QApplication.processEvents()
    focus = QApplication.focusWidget()
    view._set_hover(item)
    items = set(scene.items())
    paths = {key: wire.path() for key, wire in canvas.lines.items()}
    layout = drawing(s)
    anchors = canvas.anchors
    viewport = view.viewportTransform()
    area = view.sceneRect()
    initial = item.value
    with patch.object(scene, "clear", wraps=scene.clear) as clear:
        wheel(view.viewport())
        advanced = item.value
        assert advanced != initial and item.value in item.toolTip()
        # A wheel gesture deliberately clears the pointer highlight.
        assert view.hover is None and item.isSelected()
        assert QApplication.focusWidget() is focus
        view._set_hover(item)
        s.undo()
        assert view.hover is item
        assert item.value == initial
        s.redo()
        assert item.value == advanced
        wheel(view.viewport(), -120)
        assert item.value == initial
        enter(props.nominal, "1234.56")
        assert item.value != initial and item.captions[-1][0].text() == item.value
        assert view.viewportTransform() == viewport and view.sceneRect() == area
        with patch.object(
            schematic_symbols, "value_label", wraps=schematic_symbols.value_label
        ) as label:
            props.tolerance.activated.emit(2)
            for part in s.project.active_version.circuit.components:
                if isinstance(part, (m.Inductor, m.Capacitor)):
                    canvas.symbols[part.component_id].setSelected(True)
                    loss = "dcr_ohm" if isinstance(part, m.Inductor) else "esr_ohm"
                    s.edit_component(part.component_id, loss, "0.213")
            label.assert_not_called()
        selected = set(scene.selectedItems())
        assert len(selected) > 2
        for part in s.project.active_version.circuit.components:
            if isinstance(part, (m.Inductor, m.Capacitor)):
                key = (
                    "inductance_h" if isinstance(part, m.Inductor) else "capacitance_f"
                )
                s.edit_component(part.component_id, key, "0.123456")
        assert set(scene.selectedItems()) == selected
        assert items == set(scene.items())
        assert canvas.anchors is anchors and drawing(s) == layout
        assert paths == {key: wire.path() for key, wire in canvas.lines.items()}
        clear.assert_not_called()
    view.clear_selection()
    view._set_hover(None)
    full = SchematicCanvas()
    qtbot.addWidget(full)
    full.apply_theme(theme)
    full.display(s.project)
    assert canvas.content_bounds() == full.content_bounds()
    assert rendered(canvas) == rendered(full)


def test_rotated_label_source_and_structural_fallback(qtbot: QtBot) -> None:
    s = ProjectSession()
    source = drawing(s).parts[0].owner
    uid = s.place_symbol(Tool.L, (10, 5))
    s.transform_symbol(uid)
    canvas = SchematicCanvas()
    qtbot.addWidget(canvas)
    s.on_change = lambda: canvas.display(s.project)
    canvas.display(s.project)
    scene = canvas.view.scene()
    original = canvas.symbols[uid]
    voltage = canvas.symbols[source].voltage
    y = voltage.y()
    with patch.object(scene, "clear", wraps=scene.clear) as clear:
        for value in ("123456", "1"):
            s.edit_component(source, "voltage_rms_v", value)
            s.edit_component(uid, "inductance_h", value)
            assert canvas.symbols[uid] is original
            assert voltage.y() == y
            full = SchematicCanvas()
            qtbot.addWidget(full)
            full.display(s.project)
            assert canvas.content_bounds() == full.content_bounds()
            assert rendered(canvas) == rendered(full)
        clear.assert_not_called()
        s.transform_symbol(uid)
        assert clear.call_count == 1 and canvas.symbols[uid] is not original
        s.duplicate_version()
        assert clear.call_count == 2
        s.new_project()
        assert clear.call_count == 3 and uid not in canvas.symbols
