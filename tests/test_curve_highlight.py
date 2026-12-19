"""Curve identification, display-space picking and overlay lifetime."""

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
from loudspeakerstudio.ui.interactive_diagram import InteractiveDiagram
from loudspeakerstudio.ui.result_plots import Curve

pytestmark = pytest.mark.usefixtures("six_diagrams")


def point(d: InteractiveDiagram, x: float, y: float, *, phase: bool = False) -> QPointF:
    view = d.phase_view if phase else d.view
    pos: QPointF = d.plot.viewportTransform().map(view.mapViewToScene(QPointF(x, y)))
    return pos


def move(d: InteractiveDiagram, pos: QPointF) -> None:
    target = d.plot.viewport()
    event = QMouseEvent(
        QEvent.Type.MouseMove,
        pos,
        QPointF(target.mapToGlobal(pos.toPoint())),
        Qt.MouseButton.NoButton,
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
    )
    QApplication.sendEvent(target, event)


def flat(name: str, level: float, *, total: bool = False) -> Curve:
    return Curve(
        name,
        np.array([20.0, 20000.0]),
        np.full(2, level),
        np.full(2, 90.0),
        total=total,
    )


@pytest.mark.parametrize("theme", [DARK, LIGHT])
def test_hover_only_and_stationary_toggle(qtbot: QtBot, theme: Theme) -> None:
    session = sweep()
    w = show(qtbot, session)
    qtbot.waitUntil(lambda: not w.results.busy)
    w.apply_theme(theme)
    d = w.diagrams.response
    d.display([flat("Individual", 74.0), flat("Sum", 93.0, total=True)], "dB SPL")
    settle()
    info = d.inspection
    h = info.overlay.highlight
    first, total = [row[0] for row in d.layers]
    # Publication and painting are separate. Capture all six plots once
    # before checking that cursor-only movements reuse the same pixels.
    w.diagrams.grab()
    keys = [p.cache.image.cacheKey() for p in info.group]
    before = d.grab().toImage()
    original = session.project, session.simulation.current
    pos = point(d, 3, 74)
    with (
        patch("loudspeakerstudio.application.simulation.solve_network") as solve,
        patch("loudspeakerstudio.application.simulation.coherent_sum") as add,
        patch.object(w.results, "refresh") as refresh,
        patch.object(
            info,
            "_select",
            side_effect=AssertionError("scientific lookup during hover"),
        ),
    ):
        move(d, pos + QPointF(0, 4.99))
        settle()
        assert h.current is first
        assert d.grab().toImage() != before
        assert not info.cursor.isChecked()
        for p in info.group:
            assert p.overlay.hz is None and p.overlay.dot is None and not p.overlay.text
            if p is not info:
                assert p.overlay.highlight.current is None
        image = h._images[first]
        assert image.devicePixelRatio() == d.devicePixelRatioF()
        move(d, pos + QPointF(0, 5.01))
        settle()
        assert h.current is None and d.grab().toImage() == before
        move(d, pos)
        settle()
        assert h._images[first].cacheKey() == image.cacheKey()
        solve.assert_not_called()
        add.assert_not_called()
        refresh.assert_not_called()
    for _ in range(3):
        info.cursor.trigger()
        assert h.current is first and "Individual" in info.overlay.text
        assert all(p.overlay.hz == info.overlay.hz for p in info.group)
        move(d, point(d, 3, 93))
        settle()
        assert h.current is total and "Sum" in info.overlay.text
        assert all(
            p.overlay.highlight.current is None for p in info.group if p is not info
        )
        info.cursor.trigger()
        assert h.current is total and not info.overlay.text and info.overlay.hz is None
        move(d, pos)
        settle()
    assert [p.cache.image.cacheKey() for p in info.group] == keys
    assert first.opts["pen"].widthF() == 1.3 * d.devicePixelRatioF()
    assert total.opts["pen"].widthF() == 1.8 * d.devicePixelRatioF()
    QApplication.sendEvent(d.plot.viewport(), QEvent(QEvent.Type.Leave))
    assert h.current is None
    assert session.project is original[0] and session.simulation.current is original[1]
    assert not session.modified


def test_closest_overlap_and_logarithmic_segments(qtbot: QtBot) -> None:
    d = show(qtbot, sweep()).diagrams.response
    first = flat("A", 80.0)
    d.display([first, flat("B", 81.0), flat("C", 81.0)], "dB rel.")
    settle()
    h = d.inspection.overlay.highlight
    assert h.pick(point(d, 3, 80.8)) is d.layers[1][0]
    assert h.pick(point(d, 3, 80.1)) is d.layers[0][0]
    assert h.pick(point(d, 3, 67)) is None
    slope = replace(
        first, hz=np.array([100.0, 10000.0]), magnitude=np.array([65.0, 105.0])
    )
    d.display([slope], "dB rel.")
    settle()
    middle = point(d, 3, 85)
    assert h.pick(middle) is d.layers[0][0]
    assert h.pick(point(d, 3, 65)) is None
    assert h.pick(point(d, 1.8, 65)) is None
    # Distance perpendicular to a sloping line can be below the vertical offset.
    vector = point(d, 4, 105) - point(d, 2, 65)
    normal = QPointF(-vector.y(), vector.x()) / float(np.hypot(vector.x(), vector.y()))
    assert h.pick(middle + normal * 4.99) is d.layers[0][0]
    assert h.pick(middle + normal * 5.01) is None
    assert h.pick(point(d, 1, 85)) is None


@pytest.mark.parametrize("enabled", [False, True])
def test_secondary_phase_and_hidden_traces(qtbot: QtBot, enabled: bool) -> None:
    d = show(qtbot, sweep()).diagrams.impedance
    d.display([flat("System", 5.0)], "Ω")
    d.apply_view(replace(d.state, phase=(-100, 140), auto_phase=False, show_phase=True))
    info = d.inspection
    info.cursor.setChecked(enabled)
    settle()
    h = info.overlay.highlight
    left, right = d.layers[0]
    assert right is not None
    move(d, point(d, 3, 5))
    settle()
    assert h.current is left
    move(d, point(d, 3, 90, phase=True))
    settle()
    assert h.current is right and bool(info.overlay.text) == enabled
    if enabled:
        assert (
            "System" in info.overlay.text
            and info.overlay.dot
            and info.overlay.dot[0] == 5
        )
    d.toggle_phase(False)
    settle()
    assert h.current is not right and right not in h._images
    move(d, point(d, 3, 30))
    settle()
    assert h.current is (left if enabled else None)
    d.display([], "Ω")
    settle()
    assert h.current is None and not h._segments and not h._images


@pytest.mark.parametrize("enabled", [False, True])
def test_phase_wrap_gap_and_isolated_samples(qtbot: QtBot, enabled: bool) -> None:
    d = show(qtbot, sweep()).diagrams.phase
    f = np.array([50.0, 100.0, 400.0, 800.0, 1600.0, 3200.0, 6400.0])
    values = np.array([130.0, 150.0, -150.0, -130.0, np.nan, 20.0, np.nan])
    d.display([Curve("D", f, np.zeros_like(f), values)], "", "°")
    info = d.inspection
    info.cursor.setChecked(enabled)
    settle()
    h = info.overlay.highlight
    for hz, deg, hit in [
        (100, 150, True),
        (200, 0, False),
        (1600, -55, False),
        (3200, 20, True),
    ]:
        move(d, point(d, float(np.log10(hz)), deg))
        settle()
        assert h.current is (d.layers[0][0] if hit else None)
    # A cached overlay cannot add a diagonal across the wrapped phase.
    image = h._images[d.layers[0][0]].toImage()
    center = point(d, float(np.log10(200)), 0) - h._bounds().toAlignedRect().topLeft()
    assert image.pixelColor((center * image.devicePixelRatio()).toPoint()).alpha() == 0


@pytest.mark.parametrize("enabled", [False, True])
def test_angular_selection_switch_and_final_state(qtbot: QtBot, enabled: bool) -> None:
    w = show(qtbot, sweep())
    # Finish the asynchronous sweep before substituting the seven flat traces.
    qtbot.waitUntil(lambda: not w.results.busy)
    a, b = w.diagrams.horizontal, w.diagrams.vertical
    angles = [replace(flat(f"{i}°", 70.0 + 5 * i), angle=float(i)) for i in range(7)]
    for d in (a, b):
        d.apply_view(replace(d.state, magnitude=(65, 105)))
        d.display(angles, "", "dB rel.")
    a.inspection.cursor.setChecked(enabled)
    settle()
    ah, bh = a.inspection.overlay.highlight, b.inspection.overlay.highlight
    for i in range(7):
        move(a, point(a, 3, 70 + 5 * i))
        settle()
        assert ah.current is a.layers[i][0]
        if enabled:
            assert f"{i}°" in a.inspection.overlay.text
    assert len(ah._images) == 4
    move(a, point(a, 3, 75))
    move(a, point(a, 3, 80))
    move(b, point(b, 3, 85))
    move(b, point(b, 3, 90))
    settle()
    assert ah.current is None and bh.current is b.layers[4][0]
    QApplication.sendEvent(b.plot.viewport(), QEvent(QEvent.Type.Leave))
    assert bh.current is None
    move(a, point(a, 3, 75))
    move(a, point(a, 3, 80))
    a.display([angles[0]], "", "dB rel.")
    settle()
    assert ah.current is (a.layers[0][0] if enabled else None)
    assert all(item is a.layers[0][0] for item in ah._images)


@pytest.mark.parametrize("enabled", [False, True])
def test_driver_replacement_and_secondary_axis(qtbot: QtBot, enabled: bool) -> None:
    w = show(qtbot, sweep())
    w.drivers_button.click()
    m = w.drivers.measurements
    a, z = m.response, m.impedance
    f = [100.0, 400.0]
    record = AcousticMeasurement(
        f, [72.0, 88.0], [80.0, 80.0], angle_deg=15, plane=Group.HORIZONTAL.plane
    )
    a.display(Group.HORIZONTAL, {0: record}, frozenset())
    z.display(
        Group.IMPEDANCE,
        {-1: ImpedanceMeasurement(f, [5.0, 5.0], [-80.0, -80.0])},
        frozenset(),
    )
    a.inspection.cursor.setChecked(enabled)
    for d, level, angle in [(a, 80, 80), (z, 5, -80)]:
        d.toggle_phase(True)
        settle()
        h = d.inspection.overlay.highlight
        left, right = h.layers[0]
        move(d, point(d, np.log10(200), level))
        settle()
        assert h.current is left
        move(d, point(d, np.log10(200), angle, phase=True))
        settle()
        assert h.current is right and right is not None
    z.display(Group.IMPEDANCE, {-1: ImpedanceMeasurement(f, [10.0, 10.0])}, frozenset())
    settle()
    assert h.current is not right and right not in h._images
    w.workspace.click()
    settle()
    assert h.current is None and not h._segments and not h._images
    assert z.inspection.cache.image.isNull()


def test_data_version_geometry_and_theme_invalidation(qtbot: QtBot) -> None:
    session = sweep()
    w = show(qtbot, session)
    d = w.diagrams.response
    info = d.inspection
    h = info.overlay.highlight
    curve = replace(flat("Reference", 85.0), hz=np.array([100.0, 5000.0]))
    d.display([curve], "dB SPL")
    settle()

    def hover() -> None:
        move(d, point(d, 3, 85))
        settle()
        assert h.current is d.layers[0][0]
        assert h._segments and h._images

    hover()
    w.apply_theme(LIGHT)
    settle()
    assert h.current is None and not h._images
    hover()
    d.apply_view(replace(d.state, frequency=(99, 8000), magnitude=(70, 100)))
    settle()
    assert h.current is None and not h._segments
    hover()
    d.adjust(1, False)
    settle()
    assert h.current is None
    hover()
    w.resize(1250, 910)
    w.splitter.moveSplitter(560, 1)
    settle()
    assert h.current is None and not h._images
    hover()
    resistor = session.project.active_version.circuit.components[1]
    session.edit_component(resistor.component_id, "resistance_ohm", "24")
    settle()
    assert h.current is None and not h._segments and not h._images
    version = session.project.active_version.version_id
    session.create_version()
    settle()
    assert not h.layers and not h._images
    session.activate_version(version)
    settle()
    assert h.layers
    d.display([curve], "dB SPL")
    settle()
    hover()
    session.new_project()
    w.workspace.click()
    settle()
    assert not h.layers and not h._images and h.current is None
