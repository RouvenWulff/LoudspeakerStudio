"""Independent analysis requests on the real diagram controller."""

from collections.abc import Callable
from dataclasses import replace
from threading import Event
from unittest.mock import patch

import numpy as np
import pytest
from numpy.testing import assert_array_equal
from pytestqt.qtbot import QtBot
from test_wheel_frames import drain, wired
from test_worst_reference import replay

from loudspeakerstudio.application.tolerance import Analysis
from loudspeakerstudio.models import ComponentState
from loudspeakerstudio.simulation.extrema import Extremes
from loudspeakerstudio.ui.arrangements import Arrangement
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.tolerance_menu import Options


def circuit(qtbot: QtBot) -> MainWindow:
    w = wired(qtbot)
    w.diagrams.arrange(Arrangement.SINGLE)
    uid = next(iter(w.crossover.canvas.view.selected()))
    w.session.edit_component(uid, "tolerance_percent", "5")
    drain(qtbot, w)
    return w


@pytest.mark.parametrize("worst_first", [True, False])
def test_completed_overlays_survive_toggles(qtbot: QtBot, worst_first: bool) -> None:
    w = circuit(qtbot)
    t = w.results.tolerances
    both = Options(monte=True, worst=True, samples=100)
    first = replace(both, worst=worst_first, monte=not worst_first)
    with (
        patch.object(
            Analysis, "monte_carlo", autospec=True, side_effect=Analysis.monte_carlo
        ) as monte,
        patch.object(
            Analysis, "worst_case", autospec=True, side_effect=Analysis.worst_case
        ) as search,
    ):
        t.configure(first)
        drain(qtbot, w)
        saved = t.data
        assert (monte.call_count, search.call_count) == (
            int(not worst_first),
            int(worst_first),
        )
        t.configure(both)
        assert [c.band for c in t.curves] == ["worst" if worst_first else "mc"] * 2
        drain(qtbot, w)
        assert (monte.call_count, search.call_count) == (1, 1)
    assert t.data.samples and t.data.worst and not t.error
    if worst_first:
        assert t.data.worst is saved.worst
    else:
        assert t.data.samples is saved.samples
    full = t.data
    with patch.object(t.jobs, "request", side_effect=AssertionError):
        for cfg in (first, both, Options(), both) * 3:
            t.configure(cfg)
            assert not t.busy
            assert len(t.curves) == 2 * (cfg.monte + cfg.worst)
        assert t.data.samples is full.samples and t.data.worst is full.worst
    w.session.new_project()
    w.close()


@pytest.mark.parametrize("worst_first", [True, False])
def test_add_overlay_during_calculation(qtbot: QtBot, worst_first: bool) -> None:
    w = circuit(qtbot)
    t = w.results.tolerances
    both = Options(monte=True, worst=True, samples=100)
    first = replace(both, worst=worst_first, monte=not worst_first)
    entered, release = Event(), Event()
    method = "worst_case" if worst_first else "monte_carlo"
    original = getattr(Analysis, method)

    def pause(analysis: Analysis, *args: object) -> object:
        entered.set()
        assert release.wait(10)
        return original(analysis, *args)

    with patch.object(Analysis, method, autospec=True, side_effect=pause) as calls:
        try:
            t.configure(first)
            qtbot.waitUntil(entered.is_set)
            work = t.jobs.running
            assert work
            for cfg in (both, first, replace(both, seed=13) if worst_first else both):
                t.configure(cfg)
                assert t.jobs.running is work and not work.cancelled.is_set()
        finally:
            release.set()
        drain(qtbot, w)
        assert calls.call_count == 1
    assert t.data.worst and t.data.samples and len(t.curves) == 4 and not t.error
    w.session.new_project()
    w.close()


def test_sampling_changes_preserve_search_and_model_edits_invalidate_both(
    qtbot: QtBot,
) -> None:
    w = circuit(qtbot)
    s = w.session
    t = w.results.tolerances
    t.configure(Options(worst=True, monte=True, samples=100))
    drain(qtbot, w)
    original = t.data.worst
    assert original
    with (
        patch.object(Analysis, "worst_case", side_effect=AssertionError) as search,
        patch.object(
            Analysis, "monte_carlo", autospec=True, side_effect=Analysis.monte_carlo
        ) as monte,
    ):
        for cfg in (
            replace(t.options, samples=500),
            replace(t.options, samples=500, normal=True),
            replace(t.options, samples=500, normal=True, seed=41),
        ):
            previous = t.data.samples
            t.configure(cfg)
            assert [c.band for c in t.curves] == ["worst", "worst"]
            drain(qtbot, w)
            assert t.data.samples and t.data.samples is not previous
            assert t.data.worst is original
        draws = t.data.samples
        assert draws
        for display in (50, 100, 0, 95):
            t.configure(replace(t.options, display=display))
            drain(qtbot, w)
            assert t.data.samples is draws and t.data.worst is original
            assert t.data.envelope
            assert_array_equal(t.data.envelope.upper, draws.display(display).upper)
        assert (monte.call_count, search.call_count) == (3, 0)
    uid = next(iter(w.crossover.canvas.view.selected()))
    cap = next(
        c.component_id
        for c in s.project.active_version.circuit.components
        if c.reference == "C"
    )
    edits: tuple[Callable[[], None], ...] = (
        lambda: s.edit_component(uid, "tolerance_percent", "8"),
        lambda: s.edit_component(uid, "inductance_h", "2.7"),
        lambda: s.set_component_state(cap, ComponentState.OPEN_CIRCUIT),
    )
    for edit in edits:
        old = t.data
        cfg = t.options
        t.configure(Options())
        edit()
        t.configure(cfg)
        drain(qtbot, w)
        assert t.data.samples and t.data.samples is not old.samples
        assert t.data.worst and t.data.worst is not old.worst
        fresh = Analysis(s.project, s.simulation)
        draws = fresh.monte_carlo(cfg.samples, cfg.seed, cfg.normal)
        bounds = fresh.worst_case()
        assert_array_equal(t.data.samples.levels, draws.levels)
        assert_array_equal(t.data.worst.lower, bounds.lower)
        assert_array_equal(t.data.worst.upper, bounds.upper)
    s.new_project()
    w.close()


def test_later_trials_expand_an_incomplete_estimate_with_real_witnesses(
    qtbot: QtBot,
) -> None:
    w = circuit(qtbot)
    t = w.results.tolerances
    s = w.session
    cap = next(
        c for c in s.project.active_version.circuit.components if c.reference == "C"
    )
    s.edit_component(cap.component_id, "tolerance_percent", "10")
    drain(qtbot, w)
    fresh = Analysis(s.project, s.simulation)
    # A deliberately incomplete but physically realizable estimate. Real samples
    # must improve both sides and retain their joint component settings.
    zeros = np.zeros((len(fresh.parts), fresh.hz.size))
    initial = Extremes(fresh.nominal, fresh.nominal, zeros, zeros)
    with patch.object(Analysis, "worst_case", return_value=initial) as search:
        t.configure(Options(worst=True))
        drain(qtbot, w)
        t.configure(Options(monte=True, worst=True, samples=100))
        drain(qtbot, w)
        draws = t.data.samples
        bounds = t.data.worst
        assert draws and bounds
        assert (bounds.lower < initial.lower).any()
        assert (bounds.upper > initial.upper).any()
        assert_array_equal(
            bounds.lower, np.minimum(initial.lower, draws.levels.min(axis=0))
        )
        assert_array_equal(
            bounds.upper, np.maximum(initial.upper, draws.levels.max(axis=0))
        )
        replay(fresh, bounds.low_offsets, bounds.lower)
        replay(fresh, bounds.high_offsets, bounds.upper)
        assert_array_equal(t.curves[0].magnitude, bounds.lower)
        assert_array_equal(t.curves[1].magnitude, bounds.upper)
        t.configure(Options(monte=True, samples=100, seed=35))
        drain(qtbot, w)
        t.configure(Options(worst=True))
        drain(qtbot, w)
        assert search.call_count == 1
        assert t.data.worst
        assert (t.data.worst.lower <= bounds.lower).all()
        assert (t.data.worst.upper >= bounds.upper).all()
        replay(fresh, t.data.worst.low_offsets, t.data.worst.lower)
        replay(fresh, t.data.worst.high_offsets, t.data.worst.upper)
    s.new_project()
    w.close()


def test_completed_before_timer_tick_and_inflight_display_change(qtbot: QtBot) -> None:
    w = circuit(qtbot)
    t = w.results.tolerances
    cfg = Options(monte=True, samples=100)
    with patch.object(
        Analysis, "monte_carlo", autospec=True, side_effect=Analysis.monte_carlo
    ) as calls:
        t.configure(cfg)
        pending = t.jobs.future
        assert pending
        t.configure(replace(cfg, display=50))
        pending.result(timeout=10)
        t.configure(Options())
        t.configure(replace(cfg, display=100))
        drain(qtbot, w)
        assert calls.call_count == 1
        assert not t.preview and t.data.envelope and t.data.samples
        assert_array_equal(t.data.envelope.lower, t.data.samples.levels.min(axis=0))
    w.session.new_project()
    w.close()
