"""Exercise pending plots and the scientific handoff at real request boundaries."""

import gc
import weakref
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from threading import Event
from unittest.mock import patch

import numpy as np
import pytest
from PySide6.QtWidgets import QDialog
from pytestqt.qtbot import QtBot
from test_component_properties import show
from test_live_spatial import (
    AA,
    AX,
    BOTH,
    FRONT,
    H,
    V,
    changed,
    data,
    edit,
    fixture,
    sample,
    system,
)
from test_measurement_cursor import check_pixels
from test_native_corrections import settle
from test_spatial_workspace import ready

from loudspeakerstudio import models as m
from loudspeakerstudio.application import simulation as app
from loudspeakerstudio.application.live import Publication, Request
from loudspeakerstudio.application.project_files import save_project
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.spatial import SpatialCache, SpatialSettings
from loudspeakerstudio.simulation import AcousticReference, summation
from loudspeakerstudio.simulation.spatial import Direction
from loudspeakerstudio.ui.appearance import LIGHT
from loudspeakerstudio.ui.diagram_layout import Kind, Position
from loudspeakerstudio.ui.preferences import Side

pytestmark = pytest.mark.usefixtures("six_diagrams")

SEVEN = FRONT[:7]


@contextmanager
def delayed() -> Iterator[Event]:
    entered, release = Event(), Event()
    calculate = Request.calculate

    def hold(job: Request) -> Publication:
        entered.set()
        assert release.wait(20)
        return calculate(job)

    with patch.object(Request, "calculate", hold):
        try:
            yield entered
        finally:
            release.set()


def test_delayed_edit_keeps_only_the_picture(qtbot: QtBot) -> None:
    p = fixture(3, SEVEN)
    session = ProjectSession(p)
    w = show(qtbot, session)
    c = w.results
    ready(qtbot, w)
    panel = w.diagrams.power
    info = panel.inspection
    info.cursor.setChecked(True)
    y = sum(panel.state.magnitude) / 2
    info.inspect(3, y)
    assert info.overlay.text
    settle()
    area = panel.plot.geometry()
    original = panel.curves
    generation = c.generation
    buttons = c.spin_menu
    c._details()
    dialog = panel.findChild(QDialog)
    assert dialog and dialog.isVisible()
    assert not session.modified
    with delayed() as entered:
        session._apply(changed(p, 0.0011))
        assert entered.wait(5)
        assert not dialog.isVisible()
        assert panel.pending.isHidden()
        assert not buttons.available and not buttons.problems
        assert buttons.button.isEnabled() and buttons.button.isVisible()
        assert not info.series and not info.overlay.highlight.layers
        assert not info.overlay.text and info.overlay.dot is None
        info.inspect(3, y)
        assert not info.overlay.text and not info.overlay.highlight.current
        for i in range(4):
            session._apply(changed(p, 0.0012 + i * 0.0001))
            assert c.snapshot is None and c.busy
            assert panel.retained_generation == generation < c.generation
            assert panel.curves is original and panel.empty.isHidden()
            vertical = c.angle_menus[V]
            assert list(vertical.available) == [0]
            axis = vertical.available[0]
            assert axis.origin == "Shared measured axis"
            current = c.model.current.acoustic
            assert current and current.total
            np.testing.assert_array_equal(axis.magnitude, current.total.level_db)
            np.testing.assert_array_equal(axis.phase, current.total.phase_deg)
            assert vertical.panel.empty.text() != "No angles measured"
            assert vertical.panel.retained_generation is None
        qtbot.waitUntil(panel.pending.isVisible)
        assert panel.plot.geometry() == area
        w.apply_theme(LIGHT)
        assert not info.series and panel.pending.isVisible()
        v = vertical.panel
        v.inspection.inspect(3, sum(v.state.magnitude) / 2)
        assert v.inspection.overlay.text and not info.overlay.text
        check_pixels(panel)
    actual = ready(qtbot, w)
    assert panel.curves is not original and panel.retained_generation is None
    assert panel.pending.isHidden() and buttons.button.isEnabled()
    info.inspect(3, sum(panel.state.magnitude) / 2)
    assert info.series and info.overlay.text
    ref = app.WorkspaceSimulation().spatial(session.project)
    np.testing.assert_array_equal(data(actual, AA), data(ref, AA))
    check_pixels(panel)


def test_all_passive_values_and_independent_instances(qtbot: QtBot) -> None:
    p = fixture(2, SEVEN)
    parts = p.active_version.circuit.components
    coil = next(c for c in parts if isinstance(c, m.Inductor))
    resistor = m.Resistor(
        reference="R1",
        resistance_ohm=8,
        positive_node_id=coil.positive_node_id,
        negative_node_id=coil.negative_node_id,
    )
    p = edit(p, *parts, resistor)
    s = ProjectSession(p)
    w = show(qtbot, s)
    ready(qtbot, w)
    pos = Position.TOP_LEFT
    d = w.diagrams
    spin = d.power
    d.select(pos, Kind.SPINORAMA)
    other = w.results.spin_menus[pos]
    other._toggle(AA, False)
    assert not s.modified
    generation = w.results.generation
    cap = next(c for c in parts if isinstance(c, m.Capacitor))
    for value in (
        replace(coil, inductance_h=0.002),
        replace(coil, dcr_ohm=0.9),
        replace(cap, capacitance_f=30e-6),
        replace(cap, esr_ohm=0.8),
        replace(resistor, resistance_ohm=7),
    ):
        s._apply(
            edit(
                s.project,
                *(
                    value if c.component_id == value.component_id else c
                    for c in s.project.active_version.circuit.components
                ),
            )
        )
        assert spin.retained_generation == other.panel.retained_generation == generation
        assert len(spin.curves) == len(other.panel.curves) + 1
    old = weakref.ref(other.panel.curves[0].magnitude)
    d.select(pos, Kind.PHASE)
    assert not other.panel.curves and not other.panel.inspection.series
    assert other.panel.inspection.cache.image.isNull()
    d.select(pos, Kind.SPINORAMA)
    assert not other.panel.curves and other.panel.retained_generation is None
    assert spin.retained_generation == generation
    ready(qtbot, w)
    gc.collect()
    assert old() is None
    assert spin.retained_generation is None and other.panel.curves
    assert len(spin.curves) == len(other.panel.curves) + 1


@pytest.mark.parametrize("large", [False, True])
def test_keep_mirrors_or_full_sweep_until_publication(
    qtbot: QtBot, large: bool
) -> None:
    p = fixture(1, FRONT if large else SEVEN)
    s = ProjectSession(p)
    w = show(qtbot, s)
    c = w.results
    c.preferences.set_spatial(BOTH)
    c.preferences.set_side(H, Side.BOTH)
    ready(qtbot, w)
    horizontal = c.angular_panels[H]
    original = horizontal.curves
    assert any(q.dashed for q in original)
    with delayed():
        s._apply(changed(p, 0.002))
        assert horizontal.curves is original and horizontal.inspection.paused
        c.preferences.set_side(H, Side.POSITIVE)
        assert not horizontal.inspection.paused
        assert not any(q.dashed for q in horizontal.curves)
    ready(qtbot, w)
    assert horizontal.curves and not any(q.dashed for q in horizontal.curves)


def mutate(p: m.Project, case: str) -> m.Project:
    driver = p.drivers[0]
    if case == "polarity":
        return p.set_polarity(
            p.active_version.version_id, driver.driver_id, m.Polarity.INVERTED
        )
    parts = list(p.active_version.circuit.components)
    if case == "invalid":
        return edit(p, *(c for c in parts if not isinstance(c, m.ACVoltageSource)))
    if case == "assignment":
        return edit(
            p,
            *(
                replace(c, driver_id=p.drivers[1].driver_id)
                if isinstance(c, m.DriverElement)
                else c
                for c in parts
            ),
        )
    if case == "topology":
        return edit(
            p,
            *(
                replace(
                    c,
                    positive_node_id=c.negative_node_id,
                    negative_node_id=c.positive_node_id,
                )
                if isinstance(c, m.Inductor)
                else c
                for c in parts
            ),
        )
    series = list(driver.definition.acoustic_measurements)
    if case == "deleted":
        series.pop()
    elif case == "domain":
        series[-1] = sample(SEVEN[-1], limits=(100, 10000))
    elif case == "ambiguous":
        series.append(sample(Direction(V, 0), 17))
    else:
        assert case == "replacement"
        series[-1] = sample(SEVEN[-1], 5)
    return p.update_driver(
        replace(
            driver, definition=replace(driver.definition, acoustic_measurements=series)
        )
    )


@pytest.mark.parametrize(
    "case",
    [
        "project",
        "closed",
        "version",
        "settings",
        "reference",
        "replacement",
        "domain",
        "deleted",
        "invalid",
        "ambiguous",
        "polarity",
        "topology",
        "assignment",
    ],
)
def test_boundary_during_running_job(qtbot: QtBot, tmp_path: Path, case: str) -> None:
    p = fixture(2, SEVEN)
    s = ProjectSession(p)
    w = show(qtbot, s)
    c = w.results
    ready(qtbot, w)
    panel = w.diagrams.power
    old = weakref.ref(panel.curves[0].magnitude)
    with delayed() as entered:
        s._apply(changed(p, 0.0013))
        assert entered.wait(5)
        assert panel.retained_generation is not None
        if case == "project":
            path = tmp_path / "same-ids.lss"
            save_project(path, p)
            assert s.open_project(path)
        elif case == "closed":
            s.new_project()
        elif case == "version":
            s.duplicate_version()
        elif case == "settings":
            c.preferences.set_spatial(BOTH)
        elif case == "reference":
            record = p.drivers[0].definition.acoustic_measurements[-1]
            c.model.declare([record], AcousticReference(phase_mode="unwrapped"))
        else:
            s._apply(mutate(s.project, case))
        assert panel.retained_generation is None and not panel.curves
        assert not panel.inspection.series and panel.pending.isHidden()
        assert c.snapshot is None
    qtbot.waitUntil(lambda: c.live.future is None, timeout=10000)
    gc.collect()
    assert old() is None
    if case == "closed":
        assert c.snapshot is None and not panel.curves
        return
    snapshot = ready(qtbot, w)
    assert snapshot.project_id == s.project.project_id
    assert snapshot.version_id == s.project.active_version.version_id
    assert snapshot.settings == c.preferences.spatial
    reference = app.WorkspaceSimulation(s.project.project_id)
    reference.metadata = c.model.metadata.copy()
    expected = reference.spatial(s.project, c.preferences.spatial)
    for name, q in expected.quality.items():
        assert q.available == snapshot.quality[name].available
        if q.available:
            np.testing.assert_array_equal(data(snapshot, name), data(expected, name))
    if case == "invalid":
        assert not panel.curves and not c.model.current.electrical
    if case == "ambiguous":
        assert snapshot.directions[AX.key].spectrum is None


@pytest.mark.parametrize("kind", ["duplicates", "distance", "phase"])
def test_shared_forward_requires_evidence(qtbot: QtBot, kind: str) -> None:
    first = [sample(AX, distance=1)]
    second = [
        sample(
            AX,
            phase=None if kind == "phase" else 0,
            distance=2 if kind == "distance" else 1,
        )
    ]
    if kind == "duplicates":
        first.append(sample(Direction(V, 0), 3))
    p = system(first, second, filtered=True)
    s = ProjectSession(p)
    w = show(qtbot, s)
    ready(qtbot, w)
    with delayed():
        s._apply(changed(p, 0.0013))
        vertical = w.results.angle_menus[V]
        assert not vertical.available
        assert vertical.panel.empty.text() != "No angles measured"
        assert not w.diagrams.power.curves
    snap = ready(qtbot, w)
    assert snap.directions[AX.key].spectrum is None


def test_seven_sums_match_independent_worker() -> None:
    p = fixture(3, SEVEN)
    owner = app.WorkspaceSimulation()
    with patch.object(summation, "_total", wraps=summation._total) as count:
        sweep = owner.angular_results(p)
        job = Request(owner.detached(SpatialCache()), p, SpatialSettings(), sweep)
        assert count.call_count == len(SEVEN)
    owner.refresh(changed(p, 0.002))
    with patch.object(summation, "_total", wraps=summation._total) as extra:
        snap, published = job.calculate()
        extra.assert_not_called()
    assert published is sweep
    other = app.WorkspaceSimulation().spatial(p)
    for d in SEVEN:
        spec = snap.directions[d.key].spectrum
        ref = other.directions[d.key].spectrum
        assert spec and spec.source and ref and ref.source
        assert spec.source is sweep[d.plane, d.angle_deg].acoustic
        assert spec.source.total and ref.source.total
        np.testing.assert_array_equal(spec.level_db, ref.level_db)
        for key, response in spec.source.individuals.items():
            np.testing.assert_array_equal(
                response.values, ref.source.individuals[key].values
            )
        assert spec.source.diagnostics == ref.source.diagnostics
        assert spec.source.references == ref.source.references


@pytest.mark.parametrize(
    "case",
    [
        "phase",
        "consent",
        "reference",
        "replacement",
        "polarity",
        "version",
        "electrical",
        "grid",
    ],
)
def test_reuse_rejects_mismatches(case: str) -> None:
    p = fixture(2, SEVEN)
    owner = app.WorkspaceSimulation()
    cached = owner.angular_results(p)[H, 90].acoustic
    assert cached and cached.total
    if case == "reference":
        owner.declare(
            [p.drivers[0].definition.acoustic_measurements[-1]],
            AcousticReference(phase_mode="unwrapped"),
        )
    elif case == "version":
        p = p.duplicate_version(p.active_version.version_id)
    elif case == "electrical":
        p = changed(p, 0.0011)
    elif case == "consent":
        owner.set_decision(p, (H, 90), app.Confirmation(reduced=True))
    elif case == "grid":
        p = mutate(p, "domain")
    elif case != "phase":
        p = mutate(p, case)
    snap = owner.detached(SpatialCache()).spatial(
        p, driver_phase="shortest_arc" if case == "phase" else "system"
    )
    spec = snap.directions[SEVEN[-1].key].spectrum
    if case == "grid":
        assert spec is None
    else:
        assert spec and spec.source and spec.source is not cached


def test_independent_pixels_after_repeated_data_and_axis_changes(qtbot: QtBot) -> None:
    p = fixture(2, SEVEN)
    s = ProjectSession(p)
    w = show(qtbot, s)
    ready(qtbot, w)
    d = w.diagrams
    d.select(Position.TOP_LEFT, Kind.SPINORAMA)
    left = d.power
    right = w.results.spin_menus[Position.MIDDLE_RIGHT].panel
    assert left is not right
    assert left.link_level and left.link_level.isChecked()
    left.link_level.trigger()
    left.adjust(1, False)
    assert left.state != right.state
    settle()
    images = [panel.grab().toImage() for panel in (left, right)]
    with delayed():
        s._apply(changed(p, 0.002))
        for panel in (left, right):
            assert panel.retained_generation is not None
    ready(qtbot, w)
    settle()
    for panel, image in zip((left, right), images, strict=True):
        assert panel.grab().toImage() != image
        check_pixels(panel)
