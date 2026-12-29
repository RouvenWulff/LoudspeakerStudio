"""Verify the painted result independently of intermediate worker completion."""

from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from PySide6.QtWidgets import QApplication, QGraphicsItem
from pytestqt.qtbot import QtBot
from simulation_examples import example
from test_component_properties import wheel
from test_enclosure_ui import window
from test_live_presentation import delayed
from test_wheel_frames import current, drain, wired

from loudspeakerstudio.models.enclosure import VolumeDefinition, VolumeMode
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.diagram_layout import Position


def test_overdue_sweep_yields_to_newest_detent(qtbot: QtBot) -> None:
    w = wired(qtbot)
    c = w.results
    port = w.crossover.canvas.view.viewport()
    before = w.session.project
    with delayed() as started:
        wheel(port)
        assert started.wait(5)
        future = c.live.future
        assert future is not None
        wheel(port)
        assert c.queued and c.busy
    # Deliver the old completion before the input timer, without letting
    # the event loop choose the order or inspecting a wall clock.
    future.result(timeout=10)
    with patch.object(c.maps, "publish", wraps=c.maps.publish) as raster:
        c._publish()
        raster.assert_not_called()
        assert c.busy and c.queued
    drain(qtbot, w)
    current(w)
    after = w.session.project
    w.session.undo()
    assert w.session.project == before
    w.session.redo()
    assert w.session.project == after
    drain(qtbot, w)
    current(w)


def test_comparison_strokes_match_fresh_render(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    path = tmp_path / "overlay.lss"
    example(27).save(path)
    assert w.session.open_project(path)
    w.enclosure_button.click()
    e = w.enclosure
    e._select_design(0)
    top = e.graphs.plots[Position.TOP_LEFT]
    mode = QGraphicsItem.CacheMode
    for i, theme in enumerate((LIGHT, DARK, LIGHT)):
        w.apply_theme(theme)
        w.resize(1220 + 100 * i, 800 + 40 * i)
        top.apply_view(replace(top.state, frequency=(21.0 + i, 370.0)))
        e._edit(
            "Volume",
            lambda: e.designs.set_volume(
                VolumeDefinition(VolumeMode.NET, Decimal(42 + i) / 1000)
            ),
        )
        QApplication.processEvents()
        QApplication.processEvents()
        image = top.grab().toImage()
        assert not image.isNull() and len(top.layers) >= 3
        for layer in top.layers:
            for item in layer:
                if item is not None:
                    assert item.curve.cacheMode() == (
                        mode.DeviceCoordinateCache
                        if top.devicePixelRatioF() == 1
                        else mode.NoCache
                    )
                    item.curve.setCacheMode(mode.NoCache)
                    item.curve.update()
        top.inspection.cache.invalidate()
        top.plot.viewport().update()
        QApplication.processEvents()
        assert top.grab().toImage() == image

    for ratio, expected in ((1.0, mode.DeviceCoordinateCache), (2.0, mode.NoCache)):
        with patch.object(top, "devicePixelRatioF", return_value=ratio):
            top.style_curves()
            assert all(left.curve.cacheMode() == expected for left, _ in top.layers)
            stroke = top.layers[0][0].curve
            with patch.object(
                stroke, "setCacheMode", wraps=stroke.setCacheMode
            ) as reset:
                top._cache_strokes()
                reset.assert_not_called()
    with (
        patch.object(top, "devicePixelRatioF", return_value=1.0),
        patch.object(top, "group", top.group * 11),
    ):
        top._cache_strokes()
        assert all(left.curve.cacheMode() == mode.NoCache for left, _ in top.layers)
