"""Scientific equivalence, demand changes and adaptive raster ownership."""

from dataclasses import replace
from math import log10
from threading import Event
from unittest.mock import patch

import numpy as np
import pytest
from numpy.testing import assert_allclose, assert_array_equal
from numpy.typing import NDArray
from PySide6.QtCore import QPointF
from pytestqt.qtbot import QtBot
from test_component_properties import show
from test_live_presentation import delayed
from test_live_spatial import BOTH, FRONT, H, V, changed, fixture
from test_native_corrections import settle
from test_sonogram import row
from test_sonogram_ui import LEFT, RIGHT, drain, plot

from loudspeakerstudio.application import spatial
from loudspeakerstudio.application.live import Request
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import WorkspaceSimulation
from loudspeakerstudio.application.sonogram import directional_field
from loudspeakerstudio.models import MeasurementPlane
from loudspeakerstudio.simulation.sonogram import Sonogram
from loudspeakerstudio.ui import sonogram_jobs
from loudspeakerstudio.ui.arrangements import Arrangement
from loudspeakerstudio.ui.diagram_layout import Kind
from loudspeakerstudio.ui.sonogram import palette
from loudspeakerstudio.ui.sonogram_raster import (
    BASE,
    Grids,
    Key,
    Options,
    Raster,
    Size,
    prepare,
    resolution,
)


def test_physical_pixels_per_decade_and_degree() -> None:
    f = Sonogram({0: row(0, [0] * 3)}, 15)
    assert resolution(f, 960, 360, 1, (2, 4), (-180, 180)) == BASE
    assert resolution(f, 480, 180, 2, (2, 4), (-180, 180)) == BASE
    assert resolution(f, 500, 200, 2, (2, 4), (-180, 180)) == (1919, 721)
    assert resolution(f, 500, 200, 1, (3, 4), (-45, 45)) == (1919, 1081)
    assert resolution(f, 1200, 361, 1, (1, 5), (-180, 180)) == (960, 721)
    assert resolution(f, 8000, 4000, 4, (3, 3.01), (-1, 1)) == (1919, 1081)


@pytest.mark.parametrize("size", [BASE, (960, 721), (1919, 1081)])
def test_field_colors_and_isobars(size: Size) -> None:
    f = Sonogram(
        {0: row(0, [80] * 3), 10: row(10, [68, 80, 92]), 30: row(30, [70] * 3)}, 15
    )
    opts = Options(relative_top=12, contours=True)
    key = f, opts, size
    grids: Grids = {}
    lut = palette(False)
    r = prepare({key: lut}, grids)[key]
    w, h = size
    step = (h - 1) // 360
    raw = grids[f, True, size].raw
    assert raw is not None
    y = 190 * step
    assert_allclose(raw[y] - 80, np.linspace(-12, 12, w), atol=1e-12, rtol=0)
    assert_array_equal(r.rgba[y, -1], lut[-1])
    assert not r.rgba[191 * step : 210 * step].any()
    # The 0 dB crossing of the measured +10 degree row is at 1 kHz.
    x = r.segments[r.segments[:, 1] == y, 0]
    assert np.min(np.abs(x / (w - 1) - 0.5)) < 1e-12
    assert r.segments[:, 1].max() <= y


@pytest.mark.parametrize("interpolate", [True, False])
def test_unresolved_spectral_null_and_failed_angle(interpolate: bool) -> None:
    hz = [100.0, 999.999, 1000.0, 1000.001, 10000.0]
    f = Sonogram(
        {
            0: row(0, [0] * 3),
            0.1: None,
            1: row(1, [-12, -12, -np.inf, 0, 0], hz),
            5: row(5, [-12, -12, -np.inf, 0, 0], hz),
        },
        15,
    )
    key = f, Options(contours=True, interpolate=interpolate), (960, 721)
    r = prepare({key: palette(False)})[key]
    assert not r.segments.size
    assert f.read(1000, 1, normalized=True, interpolate=interpolate) == (
        -np.inf,
        f.support(1, interpolate),
    )


@pytest.mark.parametrize("plane", [H, V])
@pytest.mark.parametrize("small", [True, False])
def test_plane_request_matches_complete_analysis(
    plane: MeasurementPlane, small: bool
) -> None:
    p = fixture(2, FRONT[:5] + FRONT[7:10] if small else FRONT)
    owner = WorkspaceSimulation()
    sweep = owner.angular_results(p, planes=frozenset({plane})) if small else None
    with patch.object(spatial, "analyze_energy", side_effect=AssertionError):
        snap, data = Request(owner, p, BOTH, sweep, frozenset({plane})).calculate()
    assert not snap.quality and not snap.reports
    assert all(side == plane or a == 0 for side, a in data)
    full, all_data = Request(owner, p, BOTH, None).calculate()
    assert full.quality and full.planes is None
    f = directional_field(plane, data, snap)
    reference = directional_field(plane, all_data, full)
    assert f.angles == reference.angles and min(f.angles) < 0
    for a, r in f.rows.items():
        assert_array_equal(r.frequency_hz, reference.rows[a].frequency_hz)
        assert_array_equal(r.level_db, reference.rows[a].level_db)


def test_maximized_spl_edit_then_expand(qtbot: QtBot) -> None:
    p = fixture(2)
    s = ProjectSession(p)
    w = show(qtbot, s)
    d, c = w.diagrams, w.results
    drain(qtbot, w)
    assert c.snapshot and c.snapshot.planes == frozenset({H})
    d.toggle_maximum(LEFT)
    with patch.object(c.live, "submit", side_effect=AssertionError):
        s._apply(changed(p, 0.0012))
        drain(qtbot, w)
        assert c.snapshot is None and not c.angular and not c.maps.busy
    with delayed() as entered:
        d.restore()
        assert entered.wait(5)
        assert not c.snapshot
        d.select(RIGHT, Kind.VERTICAL)
        d.select(LEFT, Kind.SPINORAMA)
        assert c.live.pending and c.live.pending.planes is None
    drain(qtbot, w)
    full = c.snapshot
    assert full and full.quality
    with patch.object(c.live, "submit", side_effect=AssertionError):
        d.select(LEFT, Kind.HORIZONTAL)
        d.select(RIGHT, Kind.VERTICAL_SONOGRAM)
        drain(qtbot, w)
        assert c.snapshot is full


def test_resize_zoom_mapping_and_replacement(qtbot: QtBot) -> None:
    w = show(qtbot, ProjectSession(fixture(1)))
    d = w.diagrams
    d.arrange(Arrangement.GRID)
    a = plot(w)
    b = plot(w, RIGHT)
    drain(qtbot, w)
    assert a.field and a.field is b.field
    # The small plots show 180 degrees. A 2x screen can cross the first
    # row threshold even though the window is at its logical minimum.
    physical_height = a.view.height() * a.devicePixelRatioF()
    assert a.state.ordinate[1] - a.state.ordinate[0] == 180
    assert a.resolution == b.resolution == (960, 721 if physical_height > 180 else 361)
    original = a.image.pixmap().cacheKey()
    assert b.image.pixmap().cacheKey() == original
    field = a.field
    tip = a._tip(1000.125, 3.25)
    assert "Interpolated" in tip
    before = a.state
    a.link_frequency.setChecked(False)
    jobs = w.results.maps
    with patch.object(jobs.executor, "submit", wraps=jobs.executor.submit) as submit:
        for i in range(10):
            a.apply_view(replace(before, frequency=(900 + i, 1100), magnitude=(-6, 6)))
        settle()
        assert a.image.pixmap().cacheKey() == original and not a.inspection.paused
        drain(qtbot, w)
        assert submit.call_count == 1
    assert a.resolution == a.target_size() == (1919, 1081)
    assert a.field is field and a._tip(1000.125, 3.25) == tip
    for x, y, hz, angle in [
        (0, 0, field.band[0], -180),
        (1918, 1080, field.band[1], 180),
    ]:
        pixel = a.image.transform().map(QPointF(x + 0.5, y + 0.5))
        vertex = a.lines.transform().map(QPointF(x, y))
        for point in (pixel, vertex):
            assert_allclose(
                [point.x(), point.y()], [log10(hz), angle], atol=1e-12, rtol=0
            )
    assert len(jobs.samples) == 2
    a.apply_view(before)
    drain(qtbot, w)
    assert len(jobs.samples) == 1 and a.image.pixmap().cacheKey() == original
    d.select(LEFT, Kind.SPL)
    d.arrange(Arrangement.SINGLE)
    drain(qtbot, w)
    assert not jobs.samples and not jobs.pending and not a.field and not b.field


def test_close_with_refinement_running(qtbot: QtBot) -> None:
    w = show(qtbot, ProjectSession(fixture(1)))
    a = plot(w)
    drain(qtbot, w)
    entered, release = Event(), Event()

    def hold(jobs: dict[Key, NDArray[np.uint8]], samples: Grids) -> dict[Key, Raster]:
        entered.set()
        assert release.wait(10)
        return prepare(jobs, samples)

    jobs = w.results.maps
    with patch.object(sonogram_jobs, "prepare", side_effect=hold):
        try:
            a.apply_view(replace(a.state, frequency=(900, 1100), magnitude=(-5, 5)))
            qtbot.waitUntil(entered.is_set)
            assert jobs.future and not a.image.pixmap().isNull()
            future = jobs.future
            w.close()
            assert jobs.closed and not jobs.busy and not jobs.samples
        finally:
            release.set()
        qtbot.waitUntil(future.done)
        assert not future.exception() and not jobs.busy


def test_drop_waiting_analysis_when_last_consumer_leaves(qtbot: QtBot) -> None:
    p = fixture(2)
    s = ProjectSession(p)
    w = show(qtbot, s)
    c = w.results
    drain(qtbot, w)
    with delayed() as entered:
        s._apply(changed(p, 0.0012))
        assert entered.wait(5)
        s._apply(changed(p, 0.0013))
        assert c.live.pending
        w.diagrams.toggle_maximum(LEFT)
        assert not c.live.pending and not c.busy
    qtbot.waitUntil(lambda: c.live.future is None)
    assert c.snapshot is None and not c.angular
    w.diagrams.restore()
    drain(qtbot, w)
    reference = WorkspaceSimulation().angular_results(s.project)
    current = c.angular[H, 10].acoustic
    expected = reference[H, 10].acoustic
    assert current and current.total and expected and expected.total
    assert_array_equal(current.total.values, expected.total.values)


def test_independent_planes_match_serial_and_reuse_samples() -> None:
    fields = [
        Sonogram({0: row(0, [v] * 3), 10: row(10, [60, 70, 80])}, 15) for v in (80, 90)
    ]
    first, second = fields
    opts = Options()
    size = (960, 721)
    jobs: dict[Key, NDArray[np.uint8]] = {
        (field, opts, size): palette(False) for field in fields
    }
    reference = {key: prepare({key: lut})[key] for key, lut in jobs.items()}
    samples: Grids = {}
    actual = prepare(jobs, samples)
    assert list(actual) == list(jobs)
    assert len(samples) == 2
    assert samples[first, True, size].raw is not samples[second, True, size].raw
    with patch.object(Sonogram, "levels", side_effect=AssertionError):
        reused = prepare(jobs, samples)
    for key in jobs:
        assert_array_equal(actual[key].rgba, reference[key].rgba)
        assert_array_equal(reused[key].rgba, reference[key].rgba)
        assert_array_equal(actual[key].segments, reference[key].segments)
    with patch(
        "concurrent.futures.ThreadPoolExecutor.submit", side_effect=RuntimeError
    ) as submit:
        serial = prepare(jobs)
        submit.assert_called_once()
    for key in jobs:
        assert_array_equal(serial[key].rgba, reference[key].rgba)


def test_second_plane_failure_propagates_and_can_retry() -> None:
    first = Sonogram({0: row(0, [80] * 3)}, 15)
    second = Sonogram({0: row(0, [75] * 3)}, 15)
    size = (960, 721)
    keys: list[Key] = [(field, Options(), size) for field in (first, second)]
    jobs = {key: palette(False) for key in keys}
    samples: Grids = {}
    with patch.object(second, "levels", side_effect=ValueError("Invalid plane")):
        with pytest.raises(ValueError, match="Invalid plane"):
            prepare(jobs, samples)
    assert samples[first, True, size].raw is not None
    assert samples[second, True, size].raw is None
    result = prepare(jobs, samples)
    assert list(result) == keys
    assert samples[second, True, size].raw is not None


def test_both_raster_errors_keep_first_and_report_second(
    caplog: pytest.LogCaptureFixture,
) -> None:
    first = Sonogram({0: row(0, [80] * 3)}, 15)
    second = Sonogram({0: row(0, [75] * 3)}, 15)
    keys: list[Key] = [(field, Options(), (960, 721)) for field in (first, second)]
    with (
        patch.object(first, "levels", side_effect=ValueError("Invalid first")),
        patch.object(second, "levels", side_effect=ValueError("Invalid second")),
        pytest.raises(ValueError, match="Invalid first"),
    ):
        prepare({key: palette(False) for key in keys})
    assert "Invalid second" in caplog.text
