"""Event delivery and pixel checks for the shared measurement cursor."""

from dataclasses import replace
from unittest.mock import patch

import numpy as np
import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from test_component_properties import show
from test_native_corrections import settle
from test_workspace_refinements import sweep

from loudspeakerstudio.application.measurement_target import Group
from loudspeakerstudio.models import AcousticMeasurement, ImpedanceMeasurement
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.diagram_layout import Position
from loudspeakerstudio.ui.inspection_overlay import frequency, number
from loudspeakerstudio.ui.interactive_diagram import InteractiveDiagram
from loudspeakerstudio.ui.result_plots import Curve

pytestmark = pytest.mark.usefixtures("six_diagrams")


def move(d: InteractiveDiagram, x: float, y: float) -> None:
    point = d.plot.mapFromScene(d.view.mapViewToScene(QPointF(x, y)))
    viewport = d.plot.viewport()
    event = QMouseEvent(
        QEvent.Type.MouseMove,
        QPointF(point),
        QPointF(viewport.mapToGlobal(point)),
        Qt.MouseButton.NoButton,
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
    )
    QApplication.sendEvent(viewport, event)


def test_latest_position_and_no_recalculations(qtbot: QtBot) -> None:
    session = sweep()
    w = show(qtbot, session)
    qtbot.waitUntil(lambda: not w.results.busy)
    d = w.diagrams
    info = d.response.inspection
    info.cursor.trigger()
    settle()
    before = session.project, session.simulation.current
    # Publication and painting are separate. Capture all six plots once
    # before checking that cursor-only movements reuse the same pixels.
    w.diagrams.grab()
    keys = [p.cache.image.cacheKey() for p in info.group]
    assert all(keys)
    with (
        patch("loudspeakerstudio.application.simulation.solve_network") as solve,
        patch("loudspeakerstudio.application.simulation.coherent_sum") as total,
        patch.object(w.results, "refresh") as refresh,
        patch.object(info, "_show", wraps=info._show) as draw,
    ):
        for i in range(60):
            move(d.response, 2 + i / 40, 85)
        settle()
        assert draw.call_count == 2
        last = info.overlay.hz
        assert last and all(p.overlay.hz == last for p in info.group)
        assert [p.cache.image.cacheKey() for p in info.group] == keys
        with patch.object(info.overlay, "update") as update:
            move(d.response, 2 + 59 / 40, 85)
            settle()
            update.assert_not_called()
        assert draw.call_count == 2
        info.clear()
        move(d.response, 2 + 59 / 40, 85)
        settle()
        assert info.overlay.hz == last
        move(d.response, 2, 85)
        move(d.response, 3, 85)
        move(d.phase, 3.5, 0)
        settle()
        assert d.phase.inspection.overlay.text
        assert all(not p.overlay.text for p in info.group if p.diagram is not d.phase)
        assert all(p.overlay.hz == info.overlay.hz for p in info.group)
        assert info.overlay.hz is not None and info.overlay.hz > 3000
        solve.assert_not_called()
        total.assert_not_called()
        refresh.assert_not_called()
    assert session.project is before[0] and session.simulation.current is before[1]
    assert not session.modified


@pytest.mark.parametrize("reason", ["leave", "disable", "hide", "geometry", "data"])
def test_cancel_pending(qtbot: QtBot, reason: str) -> None:
    w = show(qtbot, sweep())
    d = w.diagrams.response
    info = d.inspection
    info.cursor.trigger()
    settle()
    move(d, 2, 80)
    first = info.overlay.hz
    move(d, 3, 80)
    if reason == "leave":
        QApplication.sendEvent(d.plot.viewport(), QEvent(QEvent.Type.Leave))
    elif reason == "disable":
        info.cursor.trigger()
        info.cursor.trigger()
    elif reason == "hide":
        w.drivers_button.click()
    elif reason == "geometry":
        w.resize(1240, 900)
    else:
        d.display([], "dB rel.")
    settle()
    if reason in ("leave", "disable", "hide"):
        assert all(p.overlay.hz is None and not p.overlay.text for p in info.group)
    else:
        assert info.overlay.hz == first
        if reason == "data":
            assert info.overlay.dot is None and "dB" not in info.overlay.text


def check_pixels(d: InteractiveDiagram) -> None:
    """Compare the live composite with an independent fresh Qt render."""
    settle()
    cache = d.inspection.cache
    cached = d.grab().toImage()
    assert not cache.image.isNull()
    assert cache.image.devicePixelRatio() == d.devicePixelRatioF()
    cache.setEnabled(False)
    settle()
    assert cached == d.grab().toImage()
    cache.invalidate()
    cache.setEnabled(True)
    settle()


@pytest.mark.parametrize("theme", [LIGHT, DARK])
def test_impedance_marker_defaults(qtbot: QtBot, theme: Theme) -> None:
    w = show(qtbot, sweep())
    w.apply_theme(theme)
    qtbot.waitUntil(lambda: not w.results.busy)
    d = w.diagrams
    z = d.impedance
    info = z.inspection
    assert info.extrema.text() == "Show Min/Max" and info.extrema.isChecked()
    z.plot_legend.hide_action.trigger()
    for maximized in (False, True):
        if maximized:
            w.resize(1320, 900)
            d.toggle_maximum(Position.MIDDLE_LEFT)
            assert d.maximum == Position.MIDDLE_LEFT
        settle()
        z.grab()
        assert z.plot_legend.isHidden()
        assert [v[0] for v in info.overlay.extrema] == ["Min", "Max"]
        minimum, maximum = info.overlay.labels
        assert not minimum[1].intersects(maximum[1])
        for (text, box, _), (name, hz, value, _) in zip(
            info.overlay.labels, info.overlay.extrema, strict=True
        ):
            assert text.startswith(f"{name}: {number(value)} Ω\n{frequency(hz)}")
            assert text.replace("\n", " · ") in z.unit.toolTip()
            if maximized:
                assert not box.isEmpty()
        info.extrema.trigger()
        z.grab()
        assert not info.overlay.labels and not info.overlay.extrema
        assert not z.unit.toolTip()
        next(a for a in z.controls.menu.actions() if a.text() == "Reset View").trigger()
        assert info.extrema.isChecked() and len(info.overlay.extrema) == 2


@pytest.mark.parametrize("theme", [LIGHT, DARK])
def test_static_pixels_and_annotations(qtbot: QtBot, theme: Theme) -> None:
    session = sweep()
    w = show(qtbot, session)
    w.resize(1280, 900)
    w.apply_theme(theme)
    d = w.diagrams
    a, z = d.response, d.impedance
    z.inspection.extrema.setChecked(True)
    z.inspection.cursor.trigger()
    settle()
    baseline = z.grab().toImage()
    for x in (2, 3.5, 4):
        z.inspection.inspect(x, 15)
        settle()
    check_pixels(z)
    z.inspection.clear()
    assert z.grab().toImage() == baseline
    assert len(z.inspection.overlay.labels) == 2
    z.toggle_phase(True)
    z.apply_view(replace(z.state, frequency=(80, 8000)))
    z.adjust(1, False)
    check_pixels(z)
    w.splitter.moveSplitter(570, 1)
    w.resize(1110, 815)
    check_pixels(a)
    w.apply_theme(DARK if theme == LIGHT else LIGHT)
    check_pixels(a)
    font = w.font()
    font.setPointSizeF(font.pointSizeF() * 1.25)
    w.setFont(font)
    check_pixels(z)
    resistor = session.project.active_version.circuit.components[1]
    old = a.grab().toImage()
    session.edit_component(resistor.component_id, "resistance_ohm", "24")
    settle()
    assert a.grab().toImage() != old
    check_pixels(a)
    w.results._toggle(None, False)
    check_pixels(a)
    a.inspection.cursor.trigger()
    assert all(p.cache.image.isNull() for p in a.inspection.group)


def test_change_version_and_project(qtbot: QtBot) -> None:
    session = sweep()
    w = show(qtbot, session)
    a = w.diagrams.response
    a.inspection.cursor.trigger()
    settle()
    version = session.project.active_version.version_id
    move(a, 2, 80)
    move(a, 3, 80)
    session.create_version()
    settle()
    assert not a.inspection.series and a.inspection.overlay.dot is None
    check_pixels(a)
    session.activate_version(version)
    settle()
    assert a.inspection.series
    check_pixels(a)
    move(a, 2, 80)
    move(a, 3, 80)
    session.new_project()
    w.workspace.click()
    settle()
    assert not a.inspection.series and a.inspection.overlay.dot is None
    check_pixels(a)


def test_vertical_selection_and_return_to_first_pixel(qtbot: QtBot) -> None:
    w = show(qtbot, sweep())
    d = w.diagrams.response
    f = np.array([20.0, 20000.0])
    d.display(
        [
            Curve("D1 · D1", f, np.full(2, 70.0), np.zeros(2), rank=1),
            Curve("D2 · Bass", f, np.full(2, 90.0), np.zeros(2), rank=2),
        ],
        "dB rel.",
    )
    info = d.inspection
    info.cursor.trigger()
    settle()
    move(d, 3, 70)
    first = info.overlay.hz
    assert first and info.overlay.text.splitlines() == [
        frequency(first),
        "D1",
        f"{number(70)} dB rel.",
    ]
    move(d, 3, 90)
    settle()
    assert info.overlay.hz == first
    assert "D2 · Bass" in info.overlay.text and "Ω" not in info.overlay.text
    assert info.overlay.tip_color == d.curves[1].color(d.theme)
    move(d, 3, 70)
    move(d, 3, 90)
    move(d, 3, 70)
    settle()
    assert info.overlay.tip_color == d.curves[0].color(d.theme)
    assert "D2" not in info.overlay.text


@pytest.mark.parametrize("phase", [[-20.0, 40.0], [179.0, -179.0], [np.nan, 0.0]])
def test_system_impedance_phase_without_overlay(
    qtbot: QtBot, phase: list[float]
) -> None:
    w = show(qtbot, sweep())
    d = w.diagrams.impedance
    d.display(
        [
            Curve(
                "System",
                np.array([100.0, 400.0]),
                np.array([0.0025, 0.0025]),
                np.array(phase),
            )
        ],
        "Ω",
    )
    assert not d.state.show_phase
    info = d.inspection
    info.cursor.trigger()
    info.inspect(np.log10(200), 3)
    lines = [frequency(200), "System", f"{number(0.0025, significant=4)} Ω"]
    if phase[0] == -20:
        # Linear Hz phase at 200 Hz, one third of the 100–400 Hz interval.
        lines.append(number(0) + "°")
    assert info.overlay.text.splitlines() == lines
    assert info.overlay.dot and info.overlay.dot[0] == pytest.approx(0.0025)
    d.toggle_phase(True)
    assert info.overlay.text.splitlines() == lines
    info.inspect(2, 1)
    assert ("°" in info.overlay.text) == bool(np.isfinite(phase[0]))
    info.inspect(3, 1)
    assert info.overlay.text == frequency(1000)


def test_driver_tips_follow_replaced_originals(qtbot: QtBot) -> None:
    w = show(qtbot, sweep())
    w.drivers_button.click()
    area = w.drivers.measurements
    a, z = area.response, area.impedance
    f = [100, 400]
    record = AcousticMeasurement(
        f, [70, 90], [10, 40], angle_deg=-15, plane=Group.HORIZONTAL.plane
    )
    a.display(Group.HORIZONTAL, {0: record}, frozenset())
    z.display(
        Group.IMPEDANCE, {-1: ImpedanceMeasurement(f, [3, 7], [40, 100])}, frozenset()
    )
    ai, zi = a.inspection, z.inspection
    ai.cursor.trigger()
    settle()
    ai.inspect(np.log10(200), 80)
    assert ai.overlay.text.splitlines() == [
        frequency(200),
        "-15°",
        number(80) + " dB SPL",
        number(20) + "°",
    ]
    assert not zi.overlay.text
    zi.inspect(np.log10(200), 5)
    assert zi.overlay.text.splitlines() == [
        frequency(200),
        "Driver",
        number(5) + " Ω",
        number(60) + "°",
    ]
    assert not ai.overlay.text and ai.overlay.hz == zi.overlay.hz
    check_pixels(z)
    z.display(Group.IMPEDANCE, {-1: ImpedanceMeasurement(f, [4, 8])}, frozenset())
    assert zi.overlay.text.splitlines() == [frequency(200), "Driver", number(6) + " Ω"]
    check_pixels(z)
    a.display(Group.UNKNOWN, {0: AcousticMeasurement(f, [86, 86])}, frozenset())
    ai.inspect(2, 86)
    assert ai.overlay.text.splitlines() == [frequency(100), number(86) + " dB SPL"]
    check_pixels(a)


@pytest.mark.parametrize("scale", [1, 2])
def test_grid_edge_with_and_without_header(qtbot: QtBot, scale: int) -> None:
    """A clipped top grid line must survive both plot and whole-widget grabs."""
    from PySide6.QtGui import QImage, QPainter, QPen, QTransform
    from PySide6.QtWidgets import QStyleOptionGraphicsItem

    from loudspeakerstudio.ui.diagrams import _grid

    grid = _grid((), (110,), 60, 110)
    grid.setPen(QPen(Qt.GlobalColor.white, 0))

    def render(header: int) -> QImage:
        image = QImage(
            360 * scale,
            (142 + header) * scale,
            QImage.Format.Format_ARGB32_Premultiplied,
        )
        image.setDevicePixelRatio(scale)
        image.fill(Qt.GlobalColor.black)
        with QPainter(image) as painter:
            painter.setClipRect(0, header + 10, 360, 92)
            painter.setWorldTransform(
                QTransform(
                    99, 0, 0, -1.8319999999999999, -76, 211.51999999999998 + header
                )
            )
            grid.paint(painter, QStyleOptionGraphicsItem())
        return image.copy(0, header * scale, 360 * scale, 142 * scale)

    local = render(0)
    assert local == render(28)
    assert local.pixelColor(200 * scale, 10 * scale).red() == 255
