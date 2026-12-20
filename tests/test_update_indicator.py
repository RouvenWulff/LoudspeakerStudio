"""Exercise the trailing deadline independently of runner and worker speed."""

from collections.abc import Iterator
from threading import Event
from unittest.mock import patch

import numpy as np
import pytest
from numpy.typing import NDArray
from PySide6.QtCore import Qt
from pytestqt.qtbot import QtBot
from test_component_properties import show, wheel
from test_error_presentation import unreliable
from test_live_presentation import delayed
from test_live_spatial import FRONT, changed, fixture
from test_sonogram_ui import plot
from test_wheel_frames import drain, wired

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.ui import results, sonogram_jobs, update_indicator
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.arrangements import Arrangement
from loudspeakerstudio.ui.diagram_layout import Kind, Position
from loudspeakerstudio.ui.export_chart import capture
from loudspeakerstudio.ui.sonogram_raster import Grids, Key, Raster, prepare
from loudspeakerstudio.ui.update_indicator import UpdateIndicator

pytestmark = pytest.mark.usefixtures("six_diagrams")


class Clock:
    ms = 1000

    def now(self) -> int:
        return self.ms * 1_000_000

    def advance(self, ms: int, *labels: UpdateIndicator) -> None:
        self.ms += ms
        for label in labels:
            # Even a timeout delivered for an earlier deadline must recheck.
            label._timer.timeout.emit()


@pytest.fixture
def clock() -> Iterator[Clock]:
    c = Clock()
    with (
        patch.object(results, "monotonic_ns", c.now),
        patch.object(update_indicator, "monotonic_ns", c.now),
    ):
        yield c


def test_last_edit_controls_curves_and_maps(qtbot: QtBot, clock: Clock) -> None:
    p = fixture(2, FRONT)
    s = ProjectSession(p)
    w = show(qtbot, s)
    image = plot(w)
    drain(qtbot, w)
    spin, direction = w.diagrams.power, w.diagrams.horizontal
    panels = (spin, direction, image)
    labels = [panel.pending for panel in panels]
    curves = spin.curves, direction.curves
    pixels = image.image.pixmap().cacheKey()
    assert pixels and all(curves)
    with delayed() as started:
        for i in (1, 2, 3, 2, 1, 2):
            s._apply(changed(p, 0.001 + i * 0.0001))
            assert started.wait(5)
            assert all(label._timer.isActive() for label in labels)
            assert all(label.isHidden() for label in labels)
            clock.advance(499, *labels)
            assert all(label.isHidden() for label in labels)
            assert spin.curves is curves[0] and direction.curves is curves[1]
            assert image.image.pixmap().cacheKey() == pixels
            for panel in panels:
                assert panel.empty.isHidden() and panel.inspection.paused
                assert not panel.inspection.series
                assert panel.accessibleDescription() == "Updating…"
                with pytest.raises(ValueError, match="updating"):
                    capture(panel, "Test", DARK, set())
        assert w.results.live.pending
        w.apply_theme(LIGHT)
        w.results.refresh()
        clock.advance(1, *labels)
        for label in labels:
            assert label.isVisible() and label.text() == "Updating…"
            assert label._timer.timerType() == Qt.TimerType.PreciseTimer
        w.apply_theme(DARK)
        assert all(label.isVisible() for label in labels)
        s._apply(changed(p, 0.003))
        assert all(label.isHidden() for label in labels)
        clock.advance(501, *labels)
        assert all(label.isVisible() for label in labels)
        s.set_reference()
        assert s.reference and s.reference.project is s.project
        assert all(label.isVisible() for label in labels)
    drain(qtbot, w)
    assert all(not label.waiting and label.isHidden() for label in labels)
    assert all(not panel.inspection.paused for panel in panels)
    assert spin.curves is not curves[0] and direction.curves is not curves[1]
    assert image.image.pixmap().cacheKey() != pixels


def test_fast_result_and_retirement(qtbot: QtBot, clock: Clock) -> None:
    p = fixture(2, FRONT)
    s = ProjectSession(p)
    w = show(qtbot, s)
    image = plot(w)
    spin = w.diagrams.power
    drain(qtbot, w)
    labels = spin.pending, image.pending
    s._apply(changed(p, 0.002))
    drain(qtbot, w)
    clock.advance(800, *labels)
    assert all(label.isHidden() and not label.waiting for label in labels)
    with delayed() as entered:
        s._apply(changed(p, 0.003))
        assert entered.wait(5)
        clock.advance(500, *labels)
        assert all(label.isVisible() for label in labels)
        s.duplicate_version()
        assert not spin.curves and image.image.pixmap().isNull()
        assert all(label.isHidden() for label in labels)
        assert not image.message and not spin.message
        w.diagrams.toggle_maximum(Position.TOP_RIGHT)
        clock.advance(600, *labels)
        assert all(not label.waiting and label.isHidden() for label in labels)
        w.diagrams.restore()
        assert not spin.curves and image.image.pixmap().isNull()
        clock.advance(499, *labels)
        assert all(label.isHidden() for label in labels)
        w.drivers_button.click()
        clock.advance(510, *labels)
        assert all(not label.waiting for label in labels)
        w.workspace.click()
        assert not spin.curves and image.image.pixmap().isNull()
        s.new_project()
        clock.advance(510, *labels)
        assert all(not label.waiting for label in labels)
    drain(qtbot, w)


def test_coalesced_reversal_and_spin_only(qtbot: QtBot, clock: Clock) -> None:
    w = wired(qtbot)
    w.diagrams.arrange(Arrangement.SINGLE)
    w.diagrams.select(Position.TOP_LEFT, Kind.SPINORAMA)
    drain(qtbot, w)
    spin = w.results.spin_menu.panel
    old = spin.curves
    assert old
    port = w.crossover.canvas.view.viewport()
    with delayed() as entered:
        for delta in [120, -120, 120]:
            wheel(port, delta)
            clock.advance(490, spin.pending)
            assert spin.pending.isHidden() and spin.curves is old
        qtbot.waitUntil(entered.is_set)
        assert spin.curves is old and spin.inspection.paused
        clock.advance(10, spin.pending)
        assert spin.pending.isVisible()
        w.results.shutdown()
        clock.advance(600, spin.pending)
        assert not spin.pending.waiting and spin.pending.isHidden()


def test_intermediate_raster_does_not_move_deadline(qtbot: QtBot, clock: Clock) -> None:
    w = wired(qtbot)
    image = plot(w)
    drain(qtbot, w)
    c = w.results
    label = image.pending
    port = w.crossover.canvas.view.viewport()
    original = image.image.pixmap().cacheKey()
    entered, release = Event(), Event()

    def hold(jobs: dict[Key, NDArray[np.uint8]], samples: Grids) -> dict[Key, Raster]:
        entered.set()
        assert release.wait(15)
        return prepare(jobs, samples)

    with patch.object(sonogram_jobs, "prepare", side_effect=hold):
        try:
            wheel(port)
            qtbot.waitUntil(entered.is_set)
            clock.advance(480, label)
            wheel(port, -120)
            assert c.queued and label.isHidden()
            clock.advance(480, label)
            assert label.isHidden() and image.image.pixmap().cacheKey() == original
            with delayed() as latest:
                release.set()
                qtbot.waitUntil(latest.is_set)
                assert image.image.pixmap().cacheKey() != original
                assert image.inspection.paused
                clock.advance(20, label)
                assert label.isVisible()
        finally:
            release.set()
    drain(qtbot, w)
    assert not label.waiting and not image.inspection.paused


def test_diagnostics_replace_pending(qtbot: QtBot, clock: Clock) -> None:
    p = fixture(1, FRONT)
    s = ProjectSession(p)
    w = show(qtbot, s)
    image = plot(w)
    drain(qtbot, w)
    spin = w.diagrams.power
    with delayed() as entered:
        s._apply(changed(p, 0.0018))
        assert entered.wait(5)
        clock.advance(501, spin.pending, image.pending)
        s._apply(unreliable(p))
        assert spin.message and image.message
        assert not spin.curves and image.image.pixmap().isNull()
        clock.advance(600, spin.pending, image.pending)
        assert spin.pending.isHidden() and image.pending.isHidden()
    drain(qtbot, w)


def test_reference_and_difference_are_separate(qtbot: QtBot, clock: Clock) -> None:
    p = fixture(1, FRONT)
    s = ProjectSession(p)
    w = show(qtbot, s)
    image = plot(w)
    ref = plot(w, Position.TOP_RIGHT)
    s.set_reference()
    drain(qtbot, w)
    image.set_mode("Difference")
    ref.set_mode("Reference")
    drain(qtbot, w)
    old = image.image.pixmap().cacheKey()
    assert old and ref.field and image.field
    with delayed() as started:
        s._apply(changed(p, 0.0018))
        assert started.wait(5)
        clock.advance(550, image.pending, ref.pending)
        assert image.image.pixmap().cacheKey() == old
        assert image.pending.isVisible() and image.inspection.paused
        assert ref.pending.isHidden() and not ref.inspection.paused
    drain(qtbot, w)
    assert image.image.pixmap().cacheKey() != old
    assert image.pending.isHidden() and not image.inspection.paused


def test_no_data_and_render_failure(qtbot: QtBot, clock: Clock) -> None:
    s = ProjectSession()
    w = show(qtbot, s)
    image = plot(w)
    drain(qtbot, w)
    clock.advance(900, image.pending)
    assert image.message and not image.pending.waiting
    with patch.object(sonogram_jobs, "prepare", return_value={}):
        s._apply(fixture(1, FRONT))
        drain(qtbot, w)
    clock.advance(900, image.pending)
    assert image.message == "Rendering failed" and not image.pending.waiting
    assert image.image.pixmap().isNull()
