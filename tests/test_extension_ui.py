"""Direct SPL transition interaction through the Qt viewport."""

from dataclasses import replace
from decimal import Decimal
from math import log10
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import numpy as np
import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QImage, QPen
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from test_comparison import wait
from test_component_properties import enter, show, wheel
from test_enclosure_tuning import DIRECT
from test_extension import setup

from loudspeakerstudio.application import extension, simulation
from loudspeakerstudio.application.enclosure_response import response
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import elements
from loudspeakerstudio.models import AcousticMeasurement, ImpedanceMeasurement
from loudspeakerstudio.models.enclosure import Connection, Enclosures, Role
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.arrangements import Arrangement
from loudspeakerstudio.ui.curve_styles import driver as driver_color
from loudspeakerstudio.ui.diagram_layout import Kind, Position
from loudspeakerstudio.ui.export_chart import capture
from loudspeakerstudio.ui.extension import TransitionOverlay
from loudspeakerstudio.ui.result_plots import ResultDiagram

LEFT = Qt.MouseButton.LeftButton


def test_drag_both_limits(qtbot: QtBot) -> None:
    s, uid, link, _ = setup()
    w = show(qtbot, s)
    w.resize(1350, 850)
    canvas = w.crossover.canvas
    canvas.symbols[uid].setSelected(True)
    editor = w.crossover.properties.extension
    assert editor.isVisible() and not editor.enable.isChecked()
    assert editor.enable.text() == "Extend bass response"
    assert editor.enable.toolTip() == (
        "Extend the measured frequency response at low "
        "frequencies using the simulated enclosure response."
    )
    assert editor.controls.isHidden() and not editor.scope.isVisible()
    assert editor.design.count() == 1 and editor.design.currentIndex() == 0
    assert not elements(s.project)[0].extension
    editor.enable.click()
    QApplication.processEvents()
    assert elements(s.project)[0].extension == link
    assert editor.scope.isVisible() and "no baffle correction" in editor.scope.text()
    assert "twice" in editor.scope.accessibleDescription()
    panel = w.results.spl
    layer = panel.findChild(TransitionOverlay)
    assert layer and layer.isVisible()
    viewport = panel.plot.viewport()
    for i, goal in [(0, 150.0), (1, 420.0)]:
        before = s.project
        y = int(layer.bounds().center().y())
        x = layer.position((editor.link.start_hz, editor.link.end_hz)[i])
        QTest.mousePress(viewport, LEFT, pos=QPoint(round(x), y))
        assert layer.handle == i
        for frequency in (
            (goal + float(editor.fields[i].text().replace(",", "."))) / 2,
            goal,
        ):
            pt = QPoint(round(layer.position(frequency)), y)
            QTest.mouseMove(viewport, pt)
            QApplication.processEvents()
            assert abs(float(editor.fields[i].text().replace(",", ".")) - frequency) < 6
            assert s.simulation.current.acoustic and s.simulation.current.acoustic.total
            check_stroke(panel, True)
        QTest.mouseRelease(viewport, LEFT, pos=pt)
        assert not editor.dragging
        s.undo()
        assert s.project == before
        s.redo()
    enter(editor.fields[0], "190")
    assert editor.link.start_hz == 190 and layer.position(190) == layer._points()[0]
    enter(editor.fields[1], "175")
    assert editor.link.end_hz > 400
    QTest.mouseClick(editor.fields[0], LEFT)
    editor.fields[0].setCursorPosition(1)
    wheel(editor.fields[0])
    assert editor.fields[0].hasFocus() and editor.fields[0].cursorPosition() == 1
    assert editor.link.start_hz == 191
    QTest.keyClick(editor.fields[0], Qt.Key.Key_Up)
    assert editor.link.start_hz == 192
    assert editor.fields[0].hasFocus() and editor.fields[0].cursorPosition() == 1
    check_stroke(panel, True)
    w.results.flush()
    qtbot.waitUntil(lambda: not panel.inspection.paused)
    selected = capture(panel, "SPL", panel.theme, {0})
    assert selected.traces
    canvas.symbols[uid].setSelected(False)
    assert layer.isHidden() and s.simulation.current.original
    hidden = capture(panel, "SPL", panel.theme, {0})
    for a, b in zip(selected.traces, hidden.traces, strict=True):
        assert a.key == b.key and a.markers == b.markers
        np.testing.assert_array_equal(a.hz, b.hz)
        np.testing.assert_array_equal(a.values, b.values)
    canvas.symbols[uid].setSelected(True)
    assert layer.isVisible()
    editor.enable.click()
    assert layer.isHidden() and not s.simulation.current.original
    editor.enable.click()
    editor.open.click()
    assert w.pages.currentWidget() is w.enclosure
    assert s.project.enclosures.selected == link.design
    assert (
        s.project.enclosures.chamber and s.project.enclosures.chamber.id == link.chamber
    )


def test_design_choice(qtbot: QtBot) -> None:
    s, uid, link, _ = setup()
    s.edit_enclosure(s.project.enclosures.add_variant(duplicate=True), "Duplicate")
    w = show(qtbot, s)
    w.crossover.canvas.symbols[uid].setSelected(True)
    editor = w.crossover.properties.extension
    assert editor.design.count() == 2 and editor.design.currentIndex() == -1
    editor.design.activated.emit(0)
    editor.enable.click()
    assert editor.link == link
    editor.open.click()
    assert w.enclosure.designs.selected == link.design

    w.workspace.click()
    before = s.simulation.current
    assert before.acoustic and before.acoustic.total
    editor.open.click()
    s.edit_enclosure(
        s.project.enclosures.set_volume(replace(DIRECT, manual_m3=Decimal(".06"))),
        "Volume",
    )
    w.workspace.click()
    QApplication.processEvents()
    after = s.simulation.current
    assert after.acoustic and after.acoustic.total
    assert abs(before.acoustic.total.values[0] - after.acoustic.total.values[0]) > 1
    assert after.electrical is before.electrical


@pytest.mark.parametrize("theme", [LIGHT, DARK])
def test_no_design_and_empty_chamber(qtbot: QtBot, theme: Theme) -> None:
    base, uid, _, _ = setup()
    s = ProjectSession(replace(base.project, enclosures=Enclosures()))
    w = show(qtbot, s)
    w.apply_theme(theme)
    w.crossover.canvas.symbols[uid].setSelected(True)
    e = w.crossover.properties.extension
    assert e.enable.isVisible() and e.enable.isEnabled() and not e.enable.isChecked()
    assert e.sizeHint().height() == e.enable.sizeHint().height()
    e.enable.click()
    QApplication.processEvents()
    assert e.design.isVisible() and not e.design.count() and not e.design.isEnabled()
    assert e.design.placeholderText() == "No enclosure designs"
    assert e.open.isEnabled() and all(v.isVisible() for v in e.fields)
    assert e.link.enabled and e.link.design is None
    assert not e.scope.isVisible()
    assert s.simulation.current.acoustic and s.simulation.current.acoustic.total
    e.open.click()
    assert w.pages.currentWidget() is w.enclosure
    assert not s.project.enclosures.variants and len(s.project.drivers) == 1
    s.edit_enclosure(Enclosures().add_variant().delete_chamber(), "Empty design")
    w.workspace.click()
    assert e.design.count() == 1 and e.design.currentIndex() == -1
    e.design.activated.emit(0)
    assert e.link.design == s.project.enclosures.selected and e.link.chamber is None
    assert s.simulation.current.extension_warning
    e.enable.click()
    QApplication.processEvents()
    assert all(not x.isVisible() for x in (e.design, *e.fields, e.open))
    assert e.sizeHint().height() == e.enable.sizeHint().height()


@pytest.mark.parametrize("theme", [LIGHT, DARK])
def test_foreign_choice_persistence_and_navigation(
    qtbot: QtBot, tmp_path: Path, theme: Theme
) -> None:
    base, uid, link, _ = setup()
    original = base.project.drivers[0]
    copy = replace(original, driver_id=uuid4(), name="Independent")
    project = base.project.add_driver(copy)
    foreign = project.enclosures.add_variant(duplicate=True).assign(
        copy.driver_id, Role.DRIVER, replace_model=True
    )
    assert foreign.variant and foreign.chamber
    s = ProjectSession(replace(project, enclosures=foreign))
    w = show(qtbot, s)
    w.apply_theme(theme)
    canvas = w.crossover.canvas
    canvas.symbols[uid].setSelected(True)
    e = w.crossover.properties.extension
    assert not e.enable.isChecked() and e.design.count() == 2
    e.enable.click()
    assert e.link == link
    initial = s.simulation.current
    assert initial.acoustic and initial.acoustic.total
    e.design.activated.emit(1)
    enter(e.fields[0], "201")
    chosen = replace(
        link, design=foreign.variant.id, chamber=foreign.chamber.id, start_hz=201.0
    )
    assert e.link == chosen and not s.simulation.current.extension_warning
    assert s.project.drivers == project.drivers
    e.enable.click()
    assert e.controls.isHidden()
    canvas.symbols[uid].setSelected(False)
    canvas.symbols[uid].setSelected(True)
    assert e.link == replace(chosen, enabled=False)
    e.enable.click()
    assert e.link == chosen
    assert link.design
    s.select_enclosure(link.design)
    e.open.click()
    assert w.enclosure.selection.driver == copy.driver_id
    assert w.enclosure.designs.selected == chosen.design
    s.edit_enclosure(s.project.enclosures.rename_variant("Custom cabinet"), "Rename")
    w.workspace.click()
    assert e.design.currentText() == "Custom cabinet" and e.link == chosen
    s.duplicate_version()
    assert elements(s.project)[0].extension == chosen
    s.set_extension(uid, link)
    s.activate_version(project.active_version.version_id)
    assert elements(s.project)[0].extension == chosen
    s.set_extension(uid, replace(chosen, enabled=False))
    path = tmp_path / "free.lss"
    s.save(path)
    s.new_project()
    assert s.open_project(path)
    canvas.symbols[uid].setSelected(True)
    assert not e.enable.isChecked() and e.design.currentText() == "Custom cabinet"
    e.enable.click()
    assert e.link == chosen
    s.edit_enclosure(s.project.enclosures.delete_variant(), "Delete")
    assert e.link == replace(chosen, enabled=False) and e.design.currentIndex() == -1
    assert not e.enable.isChecked()
    assert (
        e.design.placeholderText() == "Unavailable"
        and s.simulation.current.extension_warning
    )
    s.undo()
    assert e.link == chosen and e.design.currentText() == "Custom cabinet"
    assert not s.simulation.current.extension_warning


def test_only_foreign_array_uses_own_driver_and_measured_load(qtbot: QtBot) -> None:
    base, uid, link, _ = setup()
    driver = base.project.drivers[0]
    copy = replace(
        driver,
        driver_id=uuid4(),
        name="Different",
        definition=replace(
            driver.definition,
            impedance_measurement=ImpedanceMeasurement([20, 20000], [4, 4], [0, 0]),
            acoustic_measurements=(),
        ),
    )
    boxes = (
        base.project.enclosures.assign(copy.driver_id, Role.DRIVER, replace_model=True)
        .quantity(2)
        .connect(Connection.PARALLEL)
    )
    s = ProjectSession(replace(base.project.add_driver(copy), enclosures=boxes))
    w = show(qtbot, s)
    w.crossover.canvas.symbols[uid].setSelected(True)
    e = w.crossover.properties.extension
    initial = s.simulation.current
    assert initial.electrical and initial.acoustic and initial.acoustic.total
    e.enable.click()
    assert (
        e.design.count() == 1
        and e.design.currentIndex() == -1
        and e.link.design is None
    )
    e.design.activated.emit(0)
    assert e.link == link
    changed = s.simulation.current
    assert (
        not changed.extension_warning
        and changed.electrical
        and changed.acoustic
        and changed.acoustic.total
    )
    np.testing.assert_array_equal(
        changed.electrical.input_impedance_ohm, initial.electrical.input_impedance_ohm
    )
    upper = changed.electrical.frequency_hz >= 250
    np.testing.assert_array_equal(
        changed.acoustic.total.values[upper], initial.acoustic.total.values[upper]
    )
    assert abs(changed.acoustic.total.values[0] - initial.acoustic.total.values[0]) > 1
    assert copy.definition.thiele_small
    updated = replace(
        copy,
        definition=replace(
            copy.definition,
            thiele_small=replace(copy.definition.thiele_small, le_h=0.0009),
        ),
    )
    after = s.simulation.refresh(s.project.update_driver(updated))
    assert after.acoustic and after.acoustic.total
    assert abs(after.acoustic.total.values[0] - changed.acoustic.total.values[0]) > 0.01


def test_new_symbols_copy_and_reassignment(qtbot: QtBot) -> None:
    from loudspeakerstudio.application.schematic import Tool

    s = ProjectSession()
    driver = s.add_driver()
    other = s.duplicate_driver(driver)
    boxes = Enclosures().add_variant().assign(driver, Role.DRIVER)
    s.edit_enclosure(boxes, "Create")
    uid = s.place_symbol(Tool.D, (10, 6), driver_id=driver)
    second = s.place_symbol(Tool.D, (18, 6), driver_id=other)
    w = show(qtbot, s)
    canvas = w.crossover.canvas
    e = w.crossover.properties.extension
    canvas.symbols[second].setSelected(True)
    assert e.enable.isVisible() and not e.enable.isChecked()
    e.enable.click()
    assert e.design.currentIndex() == -1
    e.design.activated.emit(0)
    enter(e.fields[1], "420")
    chosen = e.link
    assert chosen.design == boxes.selected and chosen.end_hz == 420
    canvas.symbols[second].setSelected(False)
    canvas.symbols[uid].setSelected(True)
    assert (
        not e.enable.isChecked()
        and e.design.currentIndex() == 0
        and e.link.end_hz == 250
    )
    canvas.symbols[uid].setSelected(False)
    canvas.symbols[second].setSelected(True)
    assert e.link == chosen
    s.assign_driver(second, driver)
    assert e.link == chosen
    s.undo()
    assert e.link == chosen


def check_stroke(panel: ResultDiagram, active: bool) -> None:
    layer = panel.findChild(TransitionOverlay)
    assert layer and layer.isHidden() != active

    for index, guide in enumerate(layer.guides):
        assert guide not in panel.plot.getPlotItem().listDataItems()
        assert guide.isVisible() == active
        if active:
            pen = guide.curve.opts["pen"]
            assert pen.color() == driver_color(index + 1, panel.theme)
            assert pen.dashPattern() == ([5, 3] if index == 0 else [9, 3, 2, 3])
            assert guide.zValue() == 2
            assert guide.opts["logMode"] == [True, False]
            link = layer.editor.link
            lo, hi = (
                (link.start_hz / 2, link.end_hz),
                (link.start_hz, 2 * link.end_hz),
            )[index]
            assert lo <= guide.xData[0] < guide.xData[-1] <= hi
            assert pen.widthF() < 1.8 * panel.devicePixelRatioF()
    sums = 0
    for curve, (item, _) in zip(panel.curves, panel.layers, strict=True):
        pen = QPen(item.curve.opts["pen"])
        brush = pen.brush()
        if not (active and curve.total and not curve.slot):
            assert (
                brush.style() == Qt.BrushStyle.SolidPattern
                and pen.color() == curve.color(panel.theme)
            )
            continue
        sums += 1
        assert brush.style() == Qt.BrushStyle.TexturePattern
        assert pen.style() == curve.pen_style and pen.widthF() == pytest.approx(
            curve.width(panel.theme) * panel.devicePixelRatioF()
        )
        row = brush.textureImage()
        tr = brush.transform().inverted()[0]
        a, b = layer._points()
        x1, x2 = (
            round(a * panel.devicePixelRatioF()),
            round(b * panel.devicePixelRatioF()),
        )
        assert x1 == round(tr.map(QPointF(log10(layer.editor.link.start_hz), 0.0)).x())
        assert x2 == round(tr.map(QPointF(log10(layer.editor.link.end_hz), 0.0)).x())
        for x in (x1 - 1, x1, x2 - 1, x2):
            expected = (
                QColor(panel.theme.symbol_accent)
                if x1 <= x < x2
                else curve.color(panel.theme)
            )
            assert row.pixelColor(x, 0) == expected
    if active:
        assert sums == 1


@pytest.mark.parametrize("theme", [LIGHT, DARK])
def test_transition_is_only_a_display_edit(qtbot: QtBot, theme: Theme) -> None:
    s, uid, link, _ = setup()
    original = s.project.active_version.version_id
    s.duplicate_version()
    s.set_extension(uid, replace(link, start_hz=201.32, end_hz=248.67))
    s.compare((original,))
    s.set_reference()
    w = show(qtbot, s)
    w.resize(1250, 830)
    w.apply_theme(theme)
    wait(qtbot, w)
    panel = w.results.spl
    symbol = w.crossover.canvas.symbols[uid]
    assert {c.slot for c in panel.curves} >= {0, 1, 3}
    check_stroke(panel, False)
    solved = s.simulation.current
    assert solved.acoustic and solved.acoustic.total and solved.electrical
    values = solved.acoustic.total.values.copy()
    impedance = solved.electrical.input_impedance_ohm.copy()
    objects = tuple(panel.layers)
    count = len(panel.plot.scene().items())
    with (
        patch.object(
            simulation, "calculate", wraps=simulation.calculate
        ) as calculation,
        patch.object(extension, "response", wraps=response) as kernel,
    ):
        for _ in range(25):
            symbol.setSelected(True)
            check_stroke(panel, True)
            symbol.setSelected(False)
            check_stroke(panel, False)
        assert not calculation.called and not kernel.called
    assert s.simulation.current is solved and tuple(panel.layers) == objects
    assert len(panel.plot.scene().items()) == count
    assert len(panel.findChildren(TransitionOverlay)) == 1
    np.testing.assert_array_equal(solved.acoustic.total.values, values)
    np.testing.assert_array_equal(solved.electrical.input_impedance_ohm, impedance)
    symbol.setSelected(True)
    previous = panel.state
    panel.apply_view(replace(previous, frequency=(195.0, 260.0)))
    QApplication.processEvents()
    check_stroke(panel, True)
    panel.apply_view(previous)
    check_stroke(panel, True)
    pos = Position.TOP_LEFT
    menu = w.results.spl_menus[pos]
    menu._toggle(None, False)
    assert not any(c.total and not c.slot for c in panel.curves)
    check_stroke(panel, False)
    assert all(
        item.opts["pen"].brush().style() == Qt.BrushStyle.SolidPattern
        for item, _ in panel.layers
    )
    menu._toggle(None, True)
    check_stroke(panel, True)
    w.diagrams.arrange(Arrangement.FOUR)
    w.diagrams.select(Position.TOP_RIGHT, Kind.SPL)
    QApplication.processEvents()
    for menu in w.results.spl_menus.values():
        check_stroke(menu.panel, True)
    for _ in range(2):
        w.diagrams.toggle_maximum(pos)
        QApplication.processEvents()
        check_stroke(w.results.spl, True)
    symbol.setSelected(False)
    for menu in w.results.spl_menus.values():
        check_stroke(menu.panel, False)


def test_invalid_extension_has_no_guides(qtbot: QtBot) -> None:
    s, uid, link, _ = setup()
    w = show(qtbot, s)
    w.crossover.canvas.symbols[uid].setSelected(True)
    e = w.crossover.properties.extension
    e.enable.click()
    panel = w.results.spl
    check_stroke(panel, True)
    enter(e.fields[1], "200.1")
    assert s.simulation.current.extension_warning and e.link.end_hz == 200.1
    check_stroke(panel, False)
    s.undo()
    check_stroke(panel, True)
    s.edit_enclosure(s.project.enclosures.delete_variant(), "Delete")
    assert e.link == replace(link, enabled=False)
    assert not e.enable.isChecked()
    check_stroke(panel, False)
    s.undo()
    check_stroke(panel, True)


def test_routed_selection_and_repeated_drags(qtbot: QtBot) -> None:
    from test_wiring import routed_network

    from loudspeakerstudio.application.schematic import Tool
    from loudspeakerstudio.models import Capacitor, Inductor, Resistor

    fixture, _, link, _ = setup()
    session, _ = routed_network(2)
    session.place_symbol(Tool.R, (17, 3), series=True)
    p = session.project
    boxes = Enclosures()
    links = {}
    for i, element in enumerate(elements(p)):
        assert element.driver_id
        driver = p.get_driver(element.driver_id)
        p = p.update_driver(
            replace(driver, definition=fixture.project.drivers[0].definition)
        )
        boxes = (
            boxes.add_variant().assign(driver.driver_id, Role.DRIVER).set_volume(DIRECT)
        )
        assert boxes.chamber
        links[element.component_id] = replace(
            link,
            design=boxes.selected,
            chamber=boxes.chamber.id,
            start_hz=200.0 + i * 15,
            end_hz=250.0 + i * 50,
        )
    s = ProjectSession(replace(p, enclosures=boxes))
    for uid, settings in links.items():
        s.set_extension(uid, settings)
    w = show(qtbot, s)
    w.resize(1320, 850)
    wait(qtbot, w)
    panel = w.results.spl
    layer = panel.findChild(TransitionOverlay)
    assert layer
    canvas = w.crossover.canvas
    initial = s.simulation.current
    assert (
        initial.acoustic and initial.acoustic.total and initial.extended == links.keys()
    )
    first, second = links
    for uid in (first, second, first):
        canvas.view.clear_selection()
        canvas.symbols[uid].setSelected(True)
        check_stroke(panel, True)
        assert layer.editor.link == links[uid]
        canvas.symbols[second if uid == first else first].setSelected(True)
        check_stroke(panel, False)
    for kind in (Inductor, Capacitor, Resistor):
        canvas.view.clear_selection()
        canvas.symbols[first].setSelected(True)
        canvas.view.clear_selection()
        part = next(
            c
            for c in s.project.active_version.circuit.components
            if isinstance(c, kind)
        )
        canvas.symbols[part.component_id].setSelected(True)
        check_stroke(panel, False)
    canvas.view.clear_selection()
    canvas.symbols[first].setSelected(True)
    canvas.view.wires.add(next(iter(canvas.lines)))
    canvas._selection()
    check_stroke(panel, False)
    canvas.symbols[first].setSelected(False)
    check_stroke(panel, False)
    canvas.view.clear_selection()
    canvas.symbols[first].setSelected(True)
    assert s.simulation.current is initial
    objects = tuple(panel.layers)
    viewport = panel.plot.viewport()
    with patch.object(extension, "response", wraps=response) as kernel:
        for i in [0, 1] * 3:
            y = int(layer.bounds().center().y())
            QTest.mousePress(viewport, LEFT, pos=QPoint(round(layer._points()[i]), y))
            assert layer.handle == i
            for hz in [194, 181, 198] if i == 0 else [264, 290, 255]:
                pt = QPoint(round(layer.position(hz)), y)
                QTest.mouseMove(viewport, pt)
                QApplication.processEvents()
                check_stroke(panel, True)
                assert (
                    abs(float(layer.editor.fields[i].text().replace(",", ".")) - hz) < 6
                )
                assert s.simulation.current.extended == links.keys()
                assert tuple(panel.layers) == objects
            QTest.mouseRelease(viewport, LEFT, pos=pt)
        assert kernel.call_count == 0
    assert len(panel.findChildren(TransitionOverlay)) == 1
    s.set_extension(second, replace(links[second], end_hz=215.1))
    assert s.simulation.current.extension_warning and s.simulation.current.extended == {
        first
    }
    check_stroke(panel, True)
    canvas.view.clear_selection()
    canvas.symbols[second].setSelected(True)
    check_stroke(panel, False)


@pytest.mark.parametrize("theme", [LIGHT, DARK])
def test_cached_panel_shows_and_clears_comparisons(qtbot: QtBot, theme: Theme) -> None:
    base, uid, link, _ = setup()
    d = base.project.drivers[0]
    m = d.definition.acoustic_measurements[0]
    # Separate the green alternative from the sum above the blend.
    levels = m.spl_db.copy()
    levels[m.frequency_hz > 300] -= 10
    record = AcousticMeasurement(
        m.frequency_hz, levels, m.phase_deg, plane=m.plane, angle_deg=0
    )
    s = ProjectSession(
        base.project.update_driver(
            replace(
                d, definition=replace(d.definition, acoustic_measurements=(record,))
            )
        )
    )
    s.set_extension(uid, link)
    w = show(qtbot, s)
    w.resize(1220, 815)
    w.apply_theme(theme)
    wait(qtbot, w)
    panel = w.results.spl
    symbol = w.crossover.canvas.symbols[uid]

    def pixels() -> tuple[int, ...]:
        # Include the parent plot cache, which a viewport-only read bypasses.
        image = panel.grab().toImage().convertToFormat(QImage.Format.Format_RGBA8888)
        rgb = (
            np.frombuffer(image.constBits(), np.uint8).reshape(-1, 4)[:, :3].astype(int)
        )
        return tuple(
            int(
                np.count_nonzero(
                    np.all(
                        np.abs(rgb - (color.red(), color.green(), color.blue())) < 18,
                        axis=1,
                    )
                )
            )
            for color in (driver_color(1, theme), driver_color(2, theme))
        )

    # Make the dashed tails wide enough to sample even at 1x scale.
    panel.apply_view(
        replace(panel.state, frequency=(80.0, 600.0), magnitude=(45.0, 95.0))
    )
    QApplication.processEvents()
    baseline = pixels()
    symbol.setSelected(True)
    QApplication.processEvents()
    shown = pixels()
    assert all(n > before + 4 for n, before in zip(shown, baseline, strict=True)), (
        shown,
        baseline,
    )
    symbol.setSelected(False)
    QApplication.processEvents()
    assert pixels() == baseline


def test_compared_version_owns_extension_inputs(qtbot: QtBot) -> None:
    from loudspeakerstudio.models.enclosure import VolumeDefinition, VolumeMode

    s, uid, link, _ = setup()
    s.set_extension(uid, link)
    comparison = s.project.active_version.version_id
    s.duplicate_version()
    active = elements(s.project)[0]
    s.set_extension(active.component_id, replace(link, enabled=False))
    s.compare((comparison,))
    w = show(qtbot, s)

    def verify() -> float:
        wait(qtbot, w)
        version = s.project.activate_version(comparison)
        result = simulation.WorkspaceSimulation().refresh(version)
        assert (
            result.acoustic and result.acoustic.total and not result.extension_warning
        )
        curve = next(c for c in w.results.spl.curves if c.slot == 1)
        # Repeated evaluations of the fit and response can differ by a few ulps.
        np.testing.assert_allclose(
            curve.magnitude, result.acoustic.total.level_db, rtol=0, atol=1e-11
        )
        assert curve.hz[0] == 20
        return float(curve.magnitude[0])

    original = verify()
    w.enclosure_button.click()
    assert not w.results.active
    volume = VolumeDefinition(VolumeMode.NET, Decimal("0.017"))
    s.edit_enclosure(s.project.enclosures.set_volume(volume), "Edit comparison volume")
    w.workspace.click()
    changed = verify()
    assert original - changed > 3.5
    s.undo()
    assert verify() == pytest.approx(original, abs=1e-11)
    s.redo()
    assert verify() == pytest.approx(changed, abs=1e-11)
