"""Verify analysis ownership across immutable project edits and navigation."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from threading import Event
from unittest.mock import patch
from uuid import UUID, uuid4

from numpy.testing import assert_array_equal
from pytestqt.qtbot import QtBot
from test_live_spatial import AX, sample
from test_wheel_frames import drain, wired

from loudspeakerstudio.application.simulation import Confirmation
from loudspeakerstudio.application.tolerance import Analysis
from loudspeakerstudio.application.tolerance_jobs import Outcome, Work
from loudspeakerstudio.models import ComponentState, ImpedanceMeasurement, Polarity
from loudspeakerstudio.simulation.tolerance import Real
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.arrangements import Arrangement
from loudspeakerstudio.ui.diagram_layout import Kind, Position
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.tolerance_menu import Options

BOTH = Options(monte=True, worst=True, samples=100)


@contextmanager
def calculations(qtbot: QtBot, w: MainWindow, expected: int) -> Iterator[None]:
    """Count production calls only. Rebuild the comparison from the document."""
    with (
        patch.object(
            Analysis, "monte_carlo", autospec=True, side_effect=Analysis.monte_carlo
        ) as samples,
        patch.object(
            Analysis, "worst_case", autospec=True, side_effect=Analysis.worst_case
        ) as search,
    ):
        yield
        drain(qtbot, w)
        assert (samples.call_count, search.call_count) == (expected, expected)

    t = w.results.tolerances
    assert not t.error and not t.preview
    if not t.options.monte:
        assert not t.curves
        return
    current = t.data
    assert current.samples and current.worst and current.envelope
    state = w.session.state()
    model = state.workspace()
    model.refresh(state.project)
    fresh = Analysis(state.project, model)
    draws = fresh.monte_carlo(t.options.samples, t.options.seed, t.options.normal)
    bounds = fresh.worst_case()
    assert_array_equal(current.samples.base.frequency_hz, fresh.hz)
    assert_array_equal(current.samples.levels, draws.levels)
    assert_array_equal(current.samples.offsets, draws.offsets)
    env = draws.display(t.options.display)
    assert_array_equal(current.envelope.lower, env.lower)
    assert_array_equal(current.envelope.upper, env.upper)
    assert_array_equal(current.worst.lower, bounds.lower)
    assert_array_equal(current.worst.upper, bounds.upper)
    assert_array_equal(current.worst.low_offsets, bounds.low_offsets)
    assert_array_equal(current.worst.high_offsets, bounds.high_offsets)


def setup_view(qtbot: QtBot) -> MainWindow:
    w = wired(qtbot)
    w.diagrams.arrange(Arrangement.SINGLE)
    (uid,) = w.crossover.canvas.view.selected()
    w.session.edit_component(uid, "tolerance_percent", "5")
    drain(qtbot, w)
    with calculations(qtbot, w, 1):
        w.results.tolerances.configure(BOTH)
    return w


def test_model_edits_and_history_replace_samples_and_extrema(qtbot: QtBot) -> None:
    w = setup_view(qtbot)
    s = w.session
    t = w.results.tolerances
    ids = {
        c.reference: c.component_id for c in s.project.active_version.circuit.components
    }
    driver = s.project.drivers[0]
    original = t.data
    sound = s.simulation.current.acoustic
    with calculations(qtbot, w, 1):
        s.edit_component(ids["L"], "tolerance_percent", "10")
    assert s.simulation.current.acoustic is sound
    changed = t.data
    with calculations(qtbot, w, 1):
        s.undo()
    assert original.samples and t.data.samples
    assert_array_equal(t.data.samples.levels, original.samples.levels)
    with calculations(qtbot, w, 1):
        s.redo()
    assert changed.worst and t.data.worst
    assert_array_equal(t.data.worst.upper, changed.worst.upper)
    for symbol, field, value in (
        ("L", "inductance_h", "2.7"),
        ("L", "dcr_ohm", "0.37"),
        ("C", "esr_ohm", "0.12"),
        ("V", "voltage_rms_v", "4"),
    ):
        with calculations(qtbot, w, 1):
            s.edit_component(ids[symbol], field, value)
    with calculations(qtbot, w, 1):
        s.set_component_polarity(ids["D0"], Polarity.INVERTED)
    with calculations(qtbot, w, 1):
        s.edit_driver_field(driver.driver_id, "time_offset_s", "0.2")
    with calculations(qtbot, w, 1):
        s.set_component_state(ids["C"], ComponentState.BYPASSED)


def test_new_recording_load_and_reduced_frequency_grid(qtbot: QtBot) -> None:
    w = setup_view(qtbot)
    s = w.session
    t = w.results.tolerances
    d = s.project.drivers[0]
    definition = replace(d.definition, acoustic_measurements=(sample(AX, 74, 25),))
    with calculations(qtbot, w, 1):
        s.adopt_study(
            s.project,
            s.project.update_driver(replace(d, definition=definition)),
            "Replace response",
        )
    assert t.data.samples
    count = t.data.samples.levels.shape[1]
    for low in (20, 100):
        load = ImpedanceMeasurement([low, 20000], [6, 9], [10, 25])
        updated = replace(d, definition=replace(definition, impedance_measurement=load))
        with calculations(qtbot, w, 1):
            s.adopt_study(s.project, s.project.update_driver(updated), "Replace load")
            if low == 100:
                drain(qtbot, w)
                assert not t.curves and not t.busy
                s.simulation.confirm(s.project, Confirmation(reduced=True))
    assert t.data.samples.levels.shape[1] < count


def test_presentation_edits_and_temporarily_hidden_results(qtbot: QtBot) -> None:
    w = setup_view(qtbot)
    s = w.session
    t = w.results.tolerances
    w.diagrams.arrange(Arrangement.TWO)
    w.diagrams.select(Position.TOP_RIGHT, Kind.SENSITIVITY)
    cfg = replace(BOTH, selected=True)
    t.configure(cfg)
    drain(qtbot, w)
    saved = t.data
    assert saved.edges and saved.rows
    with (
        calculations(qtbot, w, 0),
        patch.object(Analysis, "endpoints", side_effect=AssertionError),
        patch.object(Analysis, "sensitivity", side_effect=AssertionError),
    ):
        t.configure(Options())
        w.diagrams.arrange(Arrangement.SINGLE)
        drain(qtbot, w)
        assert not t.curves
        s.rename_project("Same network")
        s.rename_version("Original filter")
        s.rename_driver(s.project.drivers[0].driver_id, "Woofer")
        for theme in (DARK, LIGHT):
            w.apply_theme(theme)
        w.diagrams.arrange(Arrangement.TWO)
        t.configure(cfg)
        drain(qtbot, w)
        assert t.data.samples is saved.samples and t.data.worst is saved.worst
        assert t.data.rows is saved.rows and t.data.edges is saved.edges
        assert len(t.curves) == 6


def test_unrelated_tolerance_edit_during_endpoint_solve(qtbot: QtBot) -> None:
    w = setup_view(qtbot)
    s = w.session
    t = w.results.tolerances
    (coil,) = w.crossover.canvas.view.selected()
    cap = next(
        c.component_id
        for c in s.project.active_version.circuit.components
        if c.reference == "C"
    )
    saved = t.data
    # Neither unspecified nor explicit zero participates in the joint sweep.
    with calculations(qtbot, w, 0):
        s.edit_component(cap, "tolerance_percent", "0")
    assert t.data.samples is saved.samples and t.data.worst is saved.worst

    entered, release = Event(), Event()
    original = Analysis.endpoints

    def pause(analysis: Analysis, uid: UUID) -> tuple[Real, Real]:
        entered.set()
        assert release.wait(10)
        return original(analysis, uid)

    with patch.object(Analysis, "endpoints", autospec=True, side_effect=pause) as calls:
        with calculations(qtbot, w, 1):
            try:
                t.configure(replace(BOTH, selected=True))
                qtbot.waitUntil(entered.is_set)
                running = t.jobs.running
                assert running and running.task == coil
                s.edit_component(cap, "tolerance_percent", "8")
                assert t.jobs.running is running and not running.cancelled.is_set()
                assert not t.data.samples and not t.data.worst
            finally:
                release.set()
        assert calls.call_count == 1
    # The endpoint result must not restore the superseded one-part experiment.
    assert t.data.samples and len(t.data.samples.parts) == 2
    assert t.data.edges
    low, high = Analysis(s.project, s.simulation).endpoints(coil)
    assert_array_equal(t.data.edges.lower, low)
    assert_array_equal(t.data.edges.upper, high)


def test_workspace_switch_between_completion_and_publication(qtbot: QtBot) -> None:
    w = setup_view(qtbot)
    t = w.results.tolerances
    with patch.object(
        Analysis, "monte_carlo", autospec=True, side_effect=Analysis.monte_carlo
    ) as calls:
        t.configure(replace(BOTH, seed=954))
        future = t.jobs.future
        assert future
        # Do not pump Qt until the worker has finished. The next poll has
        # not published this sample when the workspace is withdrawn.
        completed = future.result(timeout=10)
        assert completed.samples
        w.drivers_button.click()
        assert not t.curves
        w.workspace.click()
        drain(qtbot, w)
        assert calls.call_count == 1
        assert t.data.samples is completed.samples


def test_obsolete_result_cannot_overwrite_a_waiting_replacement(qtbot: QtBot) -> None:
    w = setup_view(qtbot)
    t = w.results.tolerances
    (uid,) = w.crossover.canvas.view.selected()
    entered, release = Event(), Event()
    calculate = Work.calculate

    def finish_late(work: Work) -> Outcome:
        result = calculate(work)
        if not entered.is_set():
            entered.set()
            assert release.wait(10)
        return result

    with patch.object(Work, "calculate", finish_late):
        t.configure(replace(BOTH, seed=37))
        qtbot.waitUntil(entered.is_set)
        with calculations(qtbot, w, 1):
            try:
                # The old computation is already beyond its last cancellation
                # check. Only the publisher can still reject the old generation.
                old = t.jobs.running
                assert old
                w.session.edit_component(uid, "tolerance_percent", "9")
                assert old.cancelled.is_set() and not t.curves
                t.configure(replace(BOTH, seed=71, worst=False))
                pending = t.jobs.pending
                assert pending
                t.configure(replace(BOTH, seed=71, display=50))
                assert t.jobs.pending is pending
            finally:
                release.set()
    assert t.data.samples and t.data.samples.parts[0].tolerance_percent == 9


def test_version_and_project_scope(qtbot: QtBot, tmp_path: Path) -> None:
    w = setup_view(qtbot)
    s = w.session
    t = w.results.tolerances
    first = s.project.active_version.version_id
    with calculations(qtbot, w, 0):
        s.duplicate_version()
    second = s.project.active_version.version_id
    (coil,) = (
        c for c in s.project.active_version.circuit.components if c.reference == "L"
    )
    s.edit_component(coil.component_id, "tolerance_percent", "14")
    with calculations(qtbot, w, 1):
        t.configure(BOTH)
    for version in (first, second):
        with calculations(qtbot, w, 1):
            s.activate_version(version)
    path = tmp_path / "filter.lss"
    s.save(path)
    with calculations(qtbot, w, 0):
        s.recover(replace(s.state(), project=replace(s.project, project_id=uuid4())))
        w.workspace.click()
    assert t.options == Options()
    with calculations(qtbot, w, 1):
        t.configure(BOTH)
    with calculations(qtbot, w, 1):
        assert s.open_project(path)
        w.workspace.click()
