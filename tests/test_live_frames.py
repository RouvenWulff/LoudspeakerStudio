"""Check the pixels Qt presents between edits, including worker handoffs."""

from dataclasses import replace
from unittest.mock import patch

import numpy as np
import pytest
from PySide6.QtGui import QPainter
from pytestqt.qtbot import QtBot
from test_component_properties import show, wheel
from test_error_presentation import unreliable
from test_live_presentation import delayed
from test_live_spatial import BOTH, FRONT, H, edit, fixture, sample
from test_native_corrections import settle
from test_sonogram_ui import plot
from test_update_indicator import Clock
from test_wheel_frames import current, drain
from test_wiring import routed_network

from loudspeakerstudio.application.component_fields import component, stepped
from loudspeakerstudio.application.schematic import Tool
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import HorizontalSymmetry, Project, Resistor
from loudspeakerstudio.ui import results, update_indicator
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.diagram_layout import Kind, Position
from loudspeakerstudio.ui.export_chart import capture
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.plot_cache import PlotCache
from loudspeakerstudio.ui.preferences import Side
from loudspeakerstudio.ui.result_plots import TraceDiagram
from loudspeakerstudio.ui.sonogram import SonogramDiagram

pytestmark = pytest.mark.usefixtures("six_diagrams")
type Panel = TraceDiagram | SonogramDiagram


def crossover(qtbot: QtBot, ways: int, coverage: str) -> MainWindow:
    session, _ = routed_network(ways)
    session.place_symbol(Tool.R, (17, 3), series=True)
    p = session.project
    for i, driver in enumerate(p.drivers):
        angles = FRONT if coverage == "both" else FRONT[:7]
        if coverage == "partial" and i:
            angles = angles[:-1]
        measurements = tuple(
            sample(
                d,
                80 - abs(d.angle_deg) / 8 + 2 * i,
                i * 15,
                limits=(120, 8000)
                if coverage == "band" and d.angle_deg == 15
                else (20, 20000),
                count=61 + i * 7,
            )
            for d in angles
        )
        p = p.update_driver(
            replace(
                driver,
                settings=replace(
                    driver.settings, horizontal_symmetry=HorizontalSymmetry.AUTOMATIC
                ),
                definition=replace(
                    driver.definition, acoustic_measurements=measurements
                ),
            )
        )
    w = show(qtbot, ProjectSession(p))
    w.resize(1440, 900)
    w.apply_theme(DARK if ways == 2 else LIGHT)
    w.results.preferences.set_side(H, Side.BOTH)
    if coverage == "both":
        w.results.preferences.set_spatial(BOTH)
    return w


def ink(panel: Panel) -> int:
    """Count trace or raster pixels inside the axes on the actual Qt paint."""
    image = panel.inspection.cache.image.toImage()
    if image.isNull():
        return 0
    area = panel.plot.mapFromScene(panel.view.sceneBoundingRect()).boundingRect()
    ratio = image.devicePixelRatio()
    data = np.frombuffer(image.constBits(), dtype=np.uint8).reshape(
        image.height(), image.bytesPerLine() // 4, 4
    )
    # Sample away from axes and ticks. Neither grid nor background has
    # saturated colors. A single on-axis trace uses a neutral contrast ink.
    rgb = data[
        int((area.top() + 4) * ratio) : int((area.bottom() - 4) * ratio) : 3,
        int((area.left() + 4) * ratio) : int((area.right() - 4) * ratio) : 3,
        :3,
    ]
    color = np.ptp(rgb, axis=2) > 53
    if isinstance(panel, TraceDiagram):
        color |= rgb.min(axis=2) > 180 if panel.theme == DARK else rgb.max(axis=2) < 100
    return int(np.count_nonzero(color))


@pytest.mark.parametrize(
    ("ways", "coverage"), [(2, "horizontal"), (3, "partial"), (2, "band"), (3, "both")]
)
def test_passive_edit_paints_through_publication(
    qtbot: QtBot, ways: int, coverage: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    caches: dict[PlotCache, Panel] = {}
    original = PlotCache.draw

    def observe(cache: PlotCache, painter: QPainter) -> None:
        original(cache, painter)
        if cache in caches:
            p = caches[cache]
            legend = p.legend if isinstance(p, SonogramDiagram) else p.plot_legend
            frames[p].append(
                (
                    ink(p),
                    p.empty.isVisible(),
                    legend.isVisible(),
                    p.plot.geometry() == geometry[p]
                    and p.view.sceneBoundingRect() == bounds[p]
                    and p.ordinate.isVisible()
                    and p.plot.getAxis("bottom").isVisible(),
                )
            )

    monkeypatch.setattr(PlotCache, "draw", observe)
    w = crossover(qtbot, ways, coverage)
    d, c = w.diagrams, w.results
    image = plot(w)
    panels: list[Panel] = [d.power, d.horizontal, image]
    if coverage == "both":
        panels.extend([d.vertical, plot(w, Position.TOP_RIGHT, Kind.VERTICAL_SONOGRAM)])
    for panel in panels:
        if isinstance(panel, TraceDiagram):
            panel.plot_legend.toggle(True)
    drain(qtbot, w)
    settle()
    assert (
        c.snapshot and c.snapshot.directions[(H.name, -30)].method == "driver_symmetry"
    )
    old = image.image.pixmap().cacheKey()
    assert old
    canvas = w.crossover.canvas
    port = canvas.view.viewport()
    session = w.session
    parts = session.project.active_version.circuit.components
    ids = [
        next(p.component_id for p in parts if p.reference.startswith(prefix))
        for prefix in ("L", "C", "R")
    ]
    canvas.symbols[ids[0]].setSelected(True)
    settle()
    geometry = {p: p.plot.geometry() for p in panels}
    bounds = {p: p.view.sceneBoundingRect() for p in panels}
    frames: dict[Panel, list[tuple[int, bool, bool, bool]]] = {p: [] for p in panels}
    caches.update({p.inspection.cache: p for p in panels})

    def paint_all() -> None:
        # Schedule a normal composite paint, never grab or repaint from draw().
        counts = {p: len(frames[p]) for p in panels}
        for p in panels:
            p.plot.update()
            p.inspection.overlay.update()
        qtbot.waitUntil(lambda: all(len(frames[p]) > counts[p] for p in panels))

    def check_frames() -> None:
        for panel, samples in frames.items():
            assert all(
                ink_count > 2 and not empty and legend and stable
                for ink_count, empty, legend, stable in samples
            ), (panel.title.text(), samples)

    clock = Clock()
    with (
        patch.object(results, "monotonic_ns", clock.now),
        patch.object(update_indicator, "monotonic_ns", clock.now),
    ):
        paint_all()
        labels = [p.pending for p in panels]
        with delayed() as started:
            for index, delta in enumerate([1, 1, -1, 1]):
                uid = ids[index % 3]
                if not canvas.symbols[uid].isSelected():
                    canvas.view.clear_selection()
                    canvas.symbols[uid].setSelected(True)
                expected = stepped(
                    component(session.project.active_version, uid),
                    canvas.view.series,
                    delta,
                )
                wheel(port, delta * 120)
                assert component(session.project.active_version, uid) == expected
                assert started.wait(5)
                clock.advance(490, *labels)
                paint_all()
                assert all(label.isHidden() for label in labels)
            clock.advance(10, *labels)
            paint_all()
            check_frames()
            assert all(label.isVisible() for label in labels)
            for panel in panels:
                assert panel.inspection.paused and not panel.inspection.series
                with pytest.raises(ValueError, match="updating"):
                    capture(panel, "Test", panel.theme, set())
            wheel(port)
            assert all(label.isHidden() for label in labels)
            c.flush()
            paint_all()
        drain(qtbot, w)
        paint_all()
        assert all(not label.waiting for label in labels)
    caches.clear()
    check_frames()
    for panel in panels:
        # Force a fresh scene render through the same device-scale compositor.
        # Bypassing the effect can round antialiased pixels differently.
        displayed = panel.grab().toImage()
        panel.inspection.cache.invalidate()
        settle()
        assert displayed == panel.grab().toImage()
    assert image.image.pixmap().cacheKey() != old
    current(w)
    assert (
        c.snapshot and c.snapshot.directions[(H.name, -30)].method == "driver_symmetry"
    )


def test_failed_step_preempts_older_directional_frame(qtbot: QtBot) -> None:
    failed = unreliable(fixture(1, FRONT))
    *parts, branch = failed.active_version.circuit.components
    assert isinstance(branch, Resistor)

    def reliable(value: float) -> Project:
        return edit(failed, *parts, replace(branch, resistance_ohm=value))

    session = ProjectSession(reliable(10))
    w = show(qtbot, session)
    image = plot(w)
    spin = w.diagrams.power
    drain(qtbot, w)
    assert spin.curves and not image.image.pixmap().isNull()
    # Feed the wheel path an extreme resistance outside normal editor steps.
    with patch.object(session, "on_change", w.results.step), delayed() as started:
        session._apply(reliable(12))
        assert started.wait(5)
        settle()
        assert spin.curves and image.inspection.paused
        session._apply(failed)
        assert w.results.model.current.failure
        assert not spin.curves and image.image.pixmap().isNull()
        assert spin.message and image.message
    drain(qtbot, w)
    assert not spin.curves and image.image.pixmap().isNull()
