"""Offscreen regression checks for shared annotations, axes and inspection."""

from dataclasses import replace
from math import log10
from unittest.mock import patch

import numpy as np
import pytest
from PySide6.QtCore import QLocale, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFontMetricsF, QImage, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QGraphicsSimpleTextItem, QWidget
from pytestqt.qtbot import QtBot
from test_component_properties import show, wheel
from test_native_corrections import settle
from test_workspace_refinements import sweep

from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.diagram_axes import ordinate_width, tick_font
from loudspeakerstudio.ui.diagram_controls import AxisDialog
from loudspeakerstudio.ui.inspection_overlay import frequency, number
from loudspeakerstudio.ui.interactive_diagram import InteractiveDiagram
from loudspeakerstudio.ui.result_plots import Curve
from loudspeakerstudio.ui.schematic_preview import Preview
from loudspeakerstudio.ui.schematic_symbols import GRID, SymbolItem, oriented_path

pytestmark = pytest.mark.usefixtures("six_diagrams")


@pytest.mark.parametrize("theme", [LIGHT, DARK])
@pytest.mark.parametrize(
    "tool,value", [(Tool.R, "1 Ω"), (Tool.L, "1 mH"), (Tool.C, "10 µF")]
)
def test_annotation_preview_and_rotation(
    qtbot: QtBot, theme: Theme, tool: Tool, value: str
) -> None:
    session = ProjectSession()
    w = show(qtbot, session)
    w.apply_theme(theme)
    canvas = w.crossover.canvas
    view = canvas.view
    view.begin(tool)
    initial = session.project
    result = session.simulation.current
    seen = []
    original = SymbolItem.paint_annotations

    def capture(
        item: SymbolItem, painter: QPainter, origin: QPointF, viewport: QWidget
    ) -> None:
        assert origin == QPointF(10 * GRID, 8 * GRID)
        seen.append((item.label, item.value, item.childrenBoundingRect()))
        original(item, painter, origin, viewport)

    with patch.object(SymbolItem, "paint_annotations", capture):
        for angle in (0, 90):
            image = QImage(600, 480, QImage.Format.Format_ARGB32)
            image.setDevicePixelRatio(2)
            image.fill(Qt.GlobalColor.transparent)
            with QPainter(image) as painter:
                Preview(view, painter).place(tool.value, (10, 8), angle, None)
    assert session.project is initial and not session.modified
    assert session.simulation.current is result
    view.cancel()
    uid = session.place_symbol(tool, (10, 8))
    for angle, preview in zip((0, 90), seen, strict=True):
        if angle:
            session.transform_symbol(uid)
        item = canvas.symbols[uid]
        assert item.path() == oriented_path(tool.value, angle)
        assert item.pos() == QPointF(10 * GRID, 8 * GRID)
        assert preview == (tool.name + "1", value, item.childrenBoundingRect())
        captions = [
            child
            for child in item.childItems()
            if isinstance(child, QGraphicsSimpleTextItem)
        ]
        assert len(captions) == (3 if tool is Tool.L else 2)
        if tool is Tool.L:
            assert captions[2].text().replace(",", ".") == "0.51 Ω"
        name, label = captions[:2]
        assert name.text() == tool.name + "1" and label.text() == value
        assert name.font().bold() and not label.font().bold()
        assert label.brush().color() == QColor(theme.muted)
        assert all(c.sceneTransform().isTranslating() for c in captions)
        rectangles = [c.sceneBoundingRect() for c in captions]
        upper, lower = rectangles[:2]
        if tool is Tool.L:
            assert lower.bottom() == pytest.approx(rectangles[2].top())
        assert upper.bottom() == pytest.approx(lower.top())
        body = item.sceneBoundingRect().adjusted(-4, -4, 4, 4)
        if angle:
            assert upper.left() == lower.left() > body.right()
        else:
            assert rectangles[-1].bottom() < body.top()
            for rect in rectangles:
                assert rect.center().x() == pytest.approx(body.center().x())


def area(panel: InteractiveDiagram) -> QRectF:
    return QRectF(panel.view.mapRectToScene(panel.view.rect()))


@pytest.mark.parametrize("region", ["de_DE", "en_US"])
@pytest.mark.parametrize("enlarged", [False, True])
def test_ordinate_font_budget(qtbot: QtBot, region: str, enlarged: bool) -> None:
    font = QApplication.font()
    if enlarged:
        if font.pointSizeF() > 0:
            font.setPointSizeF(font.pointSizeF() * 1.35)
        else:
            font.setPixelSize(round(font.pixelSize() * 1.35))
    decimal = QLocale(region).decimalPoint()
    for suffix in ("", "°"):
        width = ordinate_width(font, decimal, suffix)
        labels = [(float(i), f"{i}{decimal}5{suffix}") for i in range(-179, 180)]
        assert tick_font(font, labels, width) == font
        for value in ("-149.75", "-0.000123456", "-1.23456789012345"):
            text = value.replace(".", decimal) + suffix
            fitted = tick_font(font, [(float(value), text)], width)
            assert fitted.pointSizeF() == font.pointSizeF()
            assert fitted.pixelSize() == font.pixelSize()
            assert QFontMetricsF(fitted).horizontalAdvance(text) <= width


@pytest.mark.parametrize("theme", [DARK, LIGHT])
@pytest.mark.parametrize("drivers", [True, False])
def test_compact_ordinate_rendering(qtbot: QtBot, theme: Theme, drivers: bool) -> None:
    w = show(qtbot, sweep())
    w.apply_theme(theme)
    if drivers:
        w.drivers_button.click()
    settle()
    d = w.diagrams
    m = w.drivers.measurements
    panels: list[InteractiveDiagram] = (
        [m.response, m.impedance]
        if drivers
        else [d.response, d.phase, d.impedance, d.horizontal, d.vertical]
    )
    split = w.splitter.sizes()
    left = area(panels[0]).left()
    for panel in panels:
        original = area(panel)
        assert original.left() == left
        # Compare with the previous fixed reserve at this exact widget size.
        previous = (
            max(
                panel.metrics.horizontalAdvance(
                    QLocale.system().toString(-888.88, "f", 2)
                ),
                panel.metrics.horizontalAdvance("-888.8°"),
            )
            + 10
        )
        assert panel.ordinate.width() < previous
        for secondary in [False, True] if panel.phase_overlay else [False]:
            if secondary:
                panel.toggle_phase(True)
                settle()
            baseline = area(panel)
            if secondary:
                assert original.width() - previous < baseline.width() < original.width()
            low, high = panel.state.vertical_limits
            for fraction in (0, 0.5, 0.25):
                panel.apply_view(
                    replace(
                        panel.state,
                        magnitude=(low + fraction, high - fraction),
                        phase=(-1234.5, 567),
                        auto_phase=False,
                    )
                )
                settle()
                assert area(panel) == baseline
                pix = panel.grab()
                for axis in (
                    [panel.ordinate, panel.right] if secondary else [panel.ordinate]
                ):
                    # PyQtGraph silently omits text outside the axis rectangle.
                    with QPainter(pix) as painter:
                        _, _, drawn = axis.generateDrawSpecs(painter)
                    assert [text for _, _, text in drawn] == [
                        text for _, text in axis._tickLevels[0]
                    ]
                    for rect, _, _ in drawn:
                        assert 0 <= rect.left() < rect.right() <= axis.width()
        if panel.phase_overlay:
            panel.toggle_phase(False)
        settle()
        assert area(panel) == original
    assert w.splitter.sizes() == split and not w.session.modified


@pytest.mark.parametrize("drivers", [True, False])
@pytest.mark.parametrize("secondary", [True, False])
def test_stable_plot_rectangle(
    qtbot: QtBot, drivers: bool, secondary: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    region = QLocale("de_DE" if drivers else "en_US")
    monkeypatch.setattr(QLocale, "system", lambda: QLocale(region))
    w = show(qtbot, sweep())
    if drivers:
        w.drivers_button.click()
    diagrams = w.drivers.measurements if drivers else w.diagrams
    a, z = diagrams.response, diagrams.impedance
    if secondary:
        z.toggle_phase(True)
        if drivers:
            a.toggle_phase(True)
    settle()
    before = area(a)
    for panel in [a, z]:
        panel.inspection.cursor.setChecked(True)
        original = area(panel)
        assert original.left() == before.left()
        for low, high in [(45, 95), (50, 100), (0, 150), (0.5, 9.25)] + (
            [] if panel is z else [(-105.75, -0.25), (-9, 100)]
        ):
            panel.apply_view(
                replace(
                    panel.state,
                    magnitude=(low, high),
                    phase=(-1234.5, 567),
                    auto_phase=False,
                )
            )
            settle()
            assert area(panel) == original
            if low == 0.5:
                labels = dict(panel.ordinate._tickLevels[0])
                assert labels[low] == "0" + region.decimalPoint() + "5"
            wheel(panel.plot.viewport())
            wheel(panel.plot.viewport(), mods=Qt.KeyboardModifier.ControlModifier)
            for x in (2, 3, 4):
                panel.inspection.inspect(x, panel.state.magnitude[1])
                settle()
                assert area(panel) == original
        if panel.state.show_phase:
            assert panel.phase_view.geometry() == original
    w.resize(1350, 900)
    settle()
    resized = area(a)
    assert resized.width() > before.width()
    if not drivers:
        w.splitter.moveSplitter(730, 1)
        settle()
        assert area(a).width() < resized.width()
        assert area(a).width() == area(w.diagrams.horizontal).width()


def test_shared_controls_and_limits(qtbot: QtBot) -> None:
    s = sweep()
    w = show(qtbot, s)
    d = w.diagrams
    settle()
    project, result = s.project, s.simulation.current
    view = w.crossover.canvas.view
    before = w.splitter.sizes(), view.view_state()
    with patch(
        "loudspeakerstudio.application.simulation.calculate", side_effect=AssertionError
    ):
        for panel in (d.response, d.impedance, d.phase, d.horizontal, d.vertical):
            panel.inspection.cursor.setChecked(True)
            start = panel.state.magnitude
            low, high = start
            step = 45 if panel is d.phase else 5
            initial = area(panel)
            panel.inspection.inspect(3, (low + high) / 2)
            port = panel.plot.viewport()
            if panel is d.phase:
                assert not panel.controls.plus.isEnabled()
                wheel(port)
                assert panel.state.magnitude == (-180, 180)
                with pytest.raises(ValueError):
                    replace(panel.state, magnitude=(-181, 180))
            if high - low == step:
                assert not panel.controls.minus.isEnabled()
                wheel(port, -120, Qt.KeyboardModifier.ControlModifier)
                assert panel.state.magnitude == start
                panel.controls.plus.click()
                high += step
            wheel(port, -120, Qt.KeyboardModifier.ControlModifier)
            assert panel.state.magnitude == (low, high - step)
            wheel(port)
            assert panel.state.magnitude == (low + step, high)
            wheel(port, -120)
            panel.controls.plus.click()
            assert panel.state.magnitude == (low, high)
            panel.controls.minus.click()
            assert panel.state.magnitude == (low, high - step)
            assert panel.inspection.overlay.hz == 1000
            settle()
            assert area(panel) == initial
            QTest.keyClick(
                panel.plot, Qt.Key.Key_F10, Qt.KeyboardModifier.ShiftModifier
            )
            assert panel.controls.menu.isVisible()
            panel.controls.menu.close()
            panel.reset()
            assert panel.state.magnitude == start
    assert before == (w.splitter.sizes(), view.view_state())
    assert s.project is project and s.simulation.current is result and not s.modified


@pytest.mark.parametrize("theme", [LIGHT, DARK])
def test_workspace_cursor(qtbot: QtBot, theme: Theme) -> None:
    w = show(qtbot, sweep())
    from loudspeakerstudio.ui.preferences import Side

    for plane in w.results.angular_panels:
        w.results.preferences.set_side(plane, Side.BOTH)
    d = w.diagrams
    panels = (d.response, d.impedance, d.phase, d.horizontal, d.vertical)
    w.apply_theme(theme)
    d.vertical.inspection.cursor.trigger()
    assert all(p.inspection.cursor.isChecked() for p in panels)
    assert d.power.inspection.cursor.isChecked()
    assert not w.drivers.measurements.response.inspection.cursor.isChecked()
    for panel in panels:
        curve = panel.curves[0]
        phase = panel is d.phase
        value = float((curve.phase if phase else curve.magnitude)[0])
        info = panel.inspection
        info.inspect(3, value)
        assert all(p.inspection.overlay.hz == 1000 for p in panels)
        assert all(p.inspection.overlay.dot for p in panels)
        overlay = info.overlay
        assert overlay.dot and overlay.dot[0] == pytest.approx(value)
        assert overlay.dot[1] == curve.color(theme)
        assert frequency(1000) in overlay.text
        if panel is not d.impedance:
            expected = " · ".join(dict.fromkeys(curve.name.split(" · ")))
            assert expected in overlay.text.splitlines()
        if phase:
            assert number(value) + "°" in overlay.text
        else:
            assert number(value) + " " + panel.unit.text() in overlay.text
        if panel in (d.horizontal, d.vertical):
            assert "-30°" in overlay.text
        panel.grab()
        box = QRectF(overlay.panel)
        assert not box.isEmpty()
        info.inspect(3, value)
        panel.grab()
        assert overlay.panel == box
    d.phase.inspection.cursor.trigger()
    assert all(p.inspection.overlay.hz is None for p in panels)


def test_primary_phase_gaps_and_missing_data(qtbot: QtBot) -> None:
    w = show(qtbot, ProjectSession())
    d = w.diagrams
    phase = d.phase
    phase.inspection.cursor.trigger()
    hz = np.array([100.0, 200.0, 300.0, 400.0, 500.0, 600.0])
    angles = np.array([170.0, -170.0, np.nan, 20.0, 80.0, -100.0])
    phase.display([Curve("D1", hz, np.ones(6), angles)], "", "°")
    for f in (50, 150, 250, 300, 350, 550, 800):
        phase.inspection.inspect(log10(f), 0, snap=True)
        assert phase.inspection.overlay.dot is None
        assert "D1" not in phase.inspection.overlay.text
        assert d.horizontal.inspection.overlay.dot is None
    d.vertical.inspection.inspect(log10(450), 85)
    dot = phase.inspection.overlay.dot
    assert dot and dot[0] == pytest.approx(50)
    assert "dB" not in d.vertical.inspection.overlay.text
    phase.inspection.inspect(log10(200), 0, snap=True)
    assert phase.inspection.overlay.dot and phase.inspection.overlay.dot[0] == -170
    assert not w.session.modified


def test_restore_each_menu_and_keep_sum(qtbot: QtBot) -> None:
    s = sweep()
    w = show(qtbot, s)
    ctrl = w.results
    result = s.simulation.current
    assert result.acoustic and result.acoustic.total
    total = result.acoustic.total.level_db.copy()
    choices = [(ctrl.legend, ctrl.spl), (ctrl.phase_menu.button, ctrl.phase)]
    choices.extend((m.button, m.panel) for m in ctrl.angle_menus.values())
    ctrl.spl.inspection.cursor.trigger()
    with patch(
        "loudspeakerstudio.application.simulation.calculate", side_effect=AssertionError
    ):
        for button, panel in choices:
            menu = button.menu()
            menu.aboutToShow.emit()
            assert not any(a.text() == "Hide All" for a in menu.actions())
            modes = [a for a in menu.actions() if a.actionGroup()]
            if panel in ctrl.angular_panels.values():
                assert [a.text() for a in modes if a.isChecked()] == ["Positive"]
            else:
                assert not modes
            items = menu.actions()
            if panel is ctrl.spl:
                # Show All only controls the ordinary trace group.
                divider = next(
                    i for i, a in enumerate(items) if a.text() == "Component Tolerances"
                )
                assert not any(a.isChecked() for a in items[divider:])
                items = items[:divider]
            actions = [a for a in items if a.isCheckable() and a not in modes]
            assert len(actions) == len(panel.curves) > 1
            panel.inspection.inspect(3, sum(panel.state.magnitude) / 2)
            for action in actions:
                assert action.isChecked() and not action.icon().isNull()
                action.trigger()
            assert not panel.curves and panel.inspection.overlay.dot is None
            assert all(p.curves for _, p in choices if p is not panel)
            wheel(panel.plot.viewport(), -120, Qt.KeyboardModifier.ControlModifier)
            assert panel.empty.text() == "Curves hidden"
            menu.aboutToShow.emit()
            next(a for a in menu.actions() if a.text() == "Show All").trigger()
            assert len(panel.curves) == len(actions)
            assert s.simulation.current is result
            np.testing.assert_array_equal(result.acoustic.total.level_db, total)
    assert not s.modified


@pytest.mark.parametrize(
    "drivers,name,bottom,top,step",
    [
        (True, "response", -150, 150, 5),
        (True, "impedance", 0, 150, 5),
        (False, "response", -150, 150, 5),
        (False, "impedance", 0, 150, 5),
        (False, "horizontal", -150, 150, 5),
        (False, "vertical", -150, 150, 5),
        (False, "phase", -180, 180, 45),
    ],
)
def test_vertical_navigation_limits(
    qtbot: QtBot, drivers: bool, name: str, bottom: int, top: int, step: int
) -> None:
    s = sweep()
    w = show(qtbot, s)
    if drivers:
        w.drivers_button.click()
    workspace = w.drivers.measurements if drivers else w.diagrams
    panel: InteractiveDiagram = getattr(workspace, name)
    port = panel.plot.viewport()
    initial = panel.state
    project, result = s.project, s.simulation.current
    assert initial.vertical_limits == (bottom, top)
    assert initial.step == step
    if not drivers and name in ("horizontal", "vertical"):
        assert initial == w.diagrams.response.state
    else:
        assert initial == panel.defaults

    panel.settings()
    dialog = panel.findChild(AxisDialog)
    assert dialog
    dialog.fields[0].setText("25")
    for low, high in [(bottom - 0.1, top), (bottom, top + 0.1)]:
        dialog.fields[2].setText(str(low))
        dialog.fields[3].setText(str(high))
        dialog.accept()
        assert dialog.isVisible() and dialog.error.text() and panel.state == initial
    dialog.fields[2].setText(str(bottom))
    dialog.fields[3].setText(str(top))
    dialog.accept()
    assert panel.state.frequency[0] == 25
    assert panel.state.magnitude == (bottom, top)
    assert panel.view.viewRange()[1] == [bottom, top]
    assert not panel.controls.plus.isEnabled()
    panel.controls.plus.click()
    wheel(port, 120)
    wheel(port, -120)
    assert panel.state.magnitude == (bottom, top)

    # Stop on the last complete step, discard overshoot and reverse immediately.
    panel.controls.minus.click()
    assert panel.state.magnitude == (bottom, top - step)
    wheel(port, 120 * 100 + 80)
    assert panel.state.magnitude == (bottom + step, top)
    wheel(port, 120 * 100 + 20)
    wheel(port, -120)
    assert panel.state.magnitude == (bottom, top - step)
    wheel(port, -120 * 100)
    wheel(port, 120)
    assert panel.state.magnitude == (bottom + step, top)
    mod = Qt.KeyboardModifier.ControlModifier
    wheel(port, -120 * 100, mod)
    assert panel.state.magnitude == (bottom + step, bottom + 2 * step)
    assert not panel.controls.minus.isEnabled()
    wheel(port, 120 * 100 + 90, mod)
    assert panel.state.magnitude == (bottom + step, top)
    wheel(port, -120, mod)
    assert panel.state.magnitude == (bottom + step, top - step)
    panel.controls.plus.click()
    assert panel.state.magnitude == (bottom + step, top)
    # A fractional manual range must never be snapped to a new span.
    panel.apply_view(replace(panel.state, magnitude=(bottom + 0.5, top - 0.5)))
    wheel(port, -120)
    wheel(port, 120)
    wheel(port, 120, mod)
    assert panel.state.magnitude == (bottom + 0.5, top - 0.5)
    assert not panel.controls.plus.isEnabled()
    panel.reset()
    assert panel.state == initial
    assert s.project is project and s.simulation.current is result and not s.modified


@pytest.mark.parametrize("name", ["horizontal", "vertical"])
def test_directivity_fit_only_limits_the_display(qtbot: QtBot, name: str) -> None:
    w = show(qtbot, ProjectSession())
    panel = getattr(w.diagrams, name)
    # Exercise the original local fit outside the shared level group.
    panel.link_level.trigger()
    panel.reset()
    hz = np.array([20.0, 100.0, 20000.0])
    for values, expected in [
        ([-300.0, 90.0, 240.0], (-150, 150)),
        ([150.0, 165.0, 180.0], (145, 150)),
        ([-190.0, -170.0, -150.0], (-150, -145)),
        ([171.0, 172.0, 173.0], (-150, -145)),
    ]:
        curve = Curve("30°", hz, np.array(values), np.zeros(3), angle=30)
        panel.fit_levels([curve])
        panel.display([curve], "", "dB rel.")
        panel.reset()
        assert panel.state.magnitude == expected
        assert panel.view.viewRange()[1] == list(expected)
        np.testing.assert_array_equal(panel.traces[0].getData()[1], values)
        np.testing.assert_array_equal(curve.magnitude, values)
    assert panel.empty.text() == "Outside view"
    assert not w.session.modified
