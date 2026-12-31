"""Independent diagram and version selection uses isolated synthetic projects."""

from dataclasses import replace
from threading import Event
from unittest.mock import patch

import numpy as np
import pytest
from PySide6.QtGui import QImage
from pytestqt.qtbot import QtBot
from test_comparison import wait
from test_component_properties import show
from test_export import pages
from test_live_spatial import FRONT, fixture, toleranced

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import WorkspaceSimulation
from loudspeakerstudio.models import ComponentState, Inductor
from loudspeakerstudio.ui import export_results
from loudspeakerstudio.ui.arrangements import Arrangement
from loudspeakerstudio.ui.diagram_layout import Kind, Position
from loudspeakerstudio.ui.diagram_view import DiagramView
from loudspeakerstudio.ui.diagram_workspace import PLOTS
from loudspeakerstudio.ui.export_extrema import extrema
from loudspeakerstudio.ui.graphics_dialog import GraphicsDialog
from loudspeakerstudio.ui.graphics_export import Composition


def ready(qtbot: QtBot, d: GraphicsDialog) -> Composition:
    d.refresh()
    qtbot.waitUntil(
        lambda: (
            d.export.isEnabled()
            or (not d.timer.isActive() and d.info.text() != "Updating preview…")
        ),
        timeout=12000,
    )
    assert d.export.isEnabled(), d.info.text()
    assert d.preview_art
    return d.preview_art


@pytest.mark.parametrize("layout", [Arrangement.ONE_TWO, Arrangement.SINGLE, None])
def test_registry(qtbot: QtBot, layout: Arrangement | None) -> None:
    s = ProjectSession(toleranced(1))
    w = show(qtbot, s)
    if layout is None:
        w.diagrams.toggle_maximum(Position.MIDDLE_LEFT)
    else:
        w.diagrams.arrange(layout)
    wait(qtbot, w)
    before = w.diagrams.plots.copy(), s.project, s.modified, w.diagrams.maximum
    d = GraphicsDialog(w)
    d.open()
    d.content.setCurrentIndex(1)
    assert d.diagram.count() == 10
    for i, kind in enumerate(PLOTS):
        assert d.diagram.itemText(i) == PLOTS[kind][0]
        d.diagram.setCurrentIndex(i)
        art = ready(qtbot, d)
        (chart,) = art.options.charts
        assert chart.title.startswith(PLOTS[kind][0])
        assert chart.raster or chart.traces
        assert d.minimum.isVisible() == (kind == Kind.IMPEDANCE)
    d.reject()
    assert before == (w.diagrams.plots, s.project, s.modified, w.diagrams.maximum)


def versions() -> ProjectSession:
    s = ProjectSession(toleranced(1))
    s.duplicate_version()
    part = next(
        x
        for x in s.project.active_version.circuit.components
        if isinstance(x, Inductor)
    )
    s.set_component_state(part.component_id, ComponentState.BYPASSED)
    return s


def test_other_version_data(qtbot: QtBot) -> None:
    s = versions()
    s.set_reference()
    w = show(qtbot, s)
    wait(qtbot, w)
    before = (
        s.project,
        s.simulation.current,
        s.history.revision,
        s.modified,
        s.reference,
        s.comparisons,
    )
    d = GraphicsDialog(w)
    d.open()
    d.version.setCurrentIndex(0)
    d.content.setCurrentIndex(2)
    d.format.setCurrentText("PDF")
    selected = s.project.activate_version(
        s.project.crossover_versions.versions[0].version_id
    )
    expected = WorkspaceSimulation(selected.project_id).refresh(selected)
    assert expected.electrical and expected.acoustic and expected.acoustic.total
    art = ready(qtbot, d)
    assert not d.reference.isEnabled() and d.note.isVisible()
    spl, _, imp = art.options.charts
    (z,) = [t for t in imp.traces if t.primary_impedance]
    np.testing.assert_array_equal(z.values, expected.electrical.impedance_magnitude_ohm)
    assert s.simulation.current.electrical
    assert not np.array_equal(
        z.values, s.simulation.current.electrical.impedance_magnitude_ohm
    )
    total = next(t for t in spl.traces if t.key.text == "Sum")
    np.testing.assert_array_equal(total.values, expected.acoustic.total.level_db)
    assert any("D0" in t.key.text for t in spl.traces)
    assert not any(
        "Reference" in t.key.text for chart in art.options.charts for t in chart.traces
    )
    plan = next(p for p in art.layout(True)[1] if p.chart.state.impedance)
    assert plan.annotations and plan.annotations[0].peak.ohm == min(z.values)
    d.content.setCurrentIndex(1)
    for i, kind in enumerate(PLOTS):
        d.diagram.setCurrentIndex(i)
        (chart,) = ready(qtbot, d).options.charts
        assert chart.title.startswith(PLOTS[kind][0]) and (chart.traces or chart.raster)
    d.reject()
    assert before == (
        s.project,
        s.simulation.current,
        s.history.revision,
        s.modified,
        s.reference,
        s.comparisons,
    )


def test_rapid_selection_and_disposal(qtbot: QtBot) -> None:
    s = versions()
    w = show(qtbot, s)
    wait(qtbot, w)
    original = export_results.solve
    gate = Event()

    def pause(*args: object) -> WorkspaceSimulation:
        gate.wait(4)
        model, project = args
        assert isinstance(model, WorkspaceSimulation) and isinstance(
            project, type(s.project)
        )
        return original(model, project)

    with patch.object(export_results, "solve", side_effect=pause):
        for close in (False, True):
            gate.clear()
            d = GraphicsDialog(w)
            d.open()
            d.content.setCurrentIndex(1)
            d.version.setCurrentIndex(0)
            d.refresh()
            assert d.results.pending and not d.export.isEnabled()
            if close:
                d.reject()
                gate.set()
                assert d.results.pending is None
            else:
                d.version.setCurrentIndex(d.active)
                d.diagram.setCurrentText("Impedance")
                d.refresh()
                d.appearance.setCurrentText("Dark")
                d.minimum.setChecked(False)
                d.maximum.setChecked(False)
                gate.set()
                art = ready(qtbot, d)
                z = art.options.charts[0].traces[0]
                assert s.simulation.current.electrical
                np.testing.assert_array_equal(
                    z.values, s.simulation.current.electrical.impedance_magnitude_ohm
                )
                assert not art.layout(False)[1][0].annotations
                d.reject()


def test_duplicate_impedance_and_retained_ranges(qtbot: QtBot) -> None:
    w = show(qtbot, ProjectSession(fixture(1, FRONT)))
    ws = w.diagrams
    ws.axes.frequency_enabled.setChecked(False)
    for pos in list(ws.plots):
        ws.select(pos, Kind.IMPEDANCE)
    wait(qtbot, w)
    for i, p in enumerate(ws.panels):
        p.apply_view(
            replace(
                p.state,
                frequency=(100.0 * (1 + i), 1000.0 * (1 + i)),
                magnitude=(0, 30),
            )
        )
    d = GraphicsDialog(w)
    d.content.setCurrentIndex(1)
    assert [
        d.diagram.itemText(i)
        for i in range(d.diagram.count())
        if d.diagram.itemText(i).startswith("Impedance")
    ] == ["Impedance · Top", "Impedance · Bottom Left", "Impedance · Bottom Right"]
    d.diagram.setCurrentText("Impedance · Bottom Right")
    assert ready(qtbot, d).options.charts[0].state.frequency == (300, 3000)
    d.content.setCurrentIndex(2)
    plans = ready(qtbot, d).layout(False)[1]
    for i, plan in enumerate(plans):
        lo, hi = plan.annotations
        assert 100 * (i + 1) <= lo.peak.hz < hi.peak.hz <= 1000 * (i + 1)
        assert not lo.rect.intersects(hi.rect)
    d.reject()
    for pos in list(ws.plots):
        ws.select(pos, Kind.SPL)
    wait(qtbot, w)
    d = GraphicsDialog(w)
    d.content.setCurrentIndex(1)
    assert d.diagram.currentText() == "Impedance"
    assert ready(qtbot, d).options.charts[0].state.frequency == (300, 3000)
    d.reject()


def test_extrema_sample_rules() -> None:
    state = DiagramView((0, 60), impedance=True, frequency=(50, 500))
    hz = np.array([20.0, 50.0, 90.0, 100.0, 120.0, 300.0, 500.0, 800.0])
    values = np.array([0.0, 21.0, np.inf, np.nan, 3.0, 4.0, 22.0, 55.0])
    lo, hi = extrema(hz, values, state, True, True)
    assert (lo.hz, lo.ohm, hi.hz, hi.ohm) == (120, 3, 500, 22)
    assert extrema(hz, values, state, False, True) == [hi]
    assert extrema(hz, values, state, True, False) == [lo]
    assert extrema(hz, values, state, False, False) == []
    assert not extrema(hz, values, replace(state, magnitude=(3.5, 21.5)), True, True)
    assert not extrema(hz, np.full_like(hz, np.nan), state, True, True)
    assert len(extrema(hz, np.full_like(hz, 8), state, True, True)) == 1


@pytest.mark.parametrize("appearance", ["Light", "Dark", "Current"])
def test_impedance_output(qtbot: QtBot, appearance: str) -> None:
    s = ProjectSession(fixture(1, FRONT))
    s.duplicate_version()
    s.duplicate_version()
    s.compare(tuple(v.version_id for v in s.project.crossover_versions.versions[:2]))
    s.set_reference()
    w = show(qtbot, s)
    wait(qtbot, w)
    p = w.diagrams.impedance
    p.apply_view(replace(p.state, frequency=(100, 2000), magnitude=(0, 25)))
    p.inspection.extrema.setChecked(False)
    before = p.state
    d = GraphicsDialog(w)
    d.content.setCurrentIndex(1)
    d.diagram.setCurrentText("Impedance")
    d.appearance.setCurrentText(appearance)
    d.transparent.setChecked(True)
    assert d.minimum.isChecked() and d.maximum.isChecked()
    with patch.object(
        s.simulation, "refresh", side_effect=AssertionError("unexpected solve")
    ):
        for i, width in enumerate((800, 1350)):
            d.pixels.setCurrentText(f"{width} px")
            d.pixels.confirm()
            art = ready(qtbot, d)
            plan = art.layout(False)[1][0]
            assert len(plan.strokes) >= 4 and plan.legend
            lo, hi = plan.annotations
            assert not lo.rect.intersects(hi.rect)
            for label in plan.annotations:
                assert not label.rect.intersects(plan.legend.rect)
                assert plan.box.contains(label.rect)
                assert label.peak.ohm == pytest.approx(
                    abs(8.5 + 2j * np.pi * label.peak.hz * 0.001), rel=1e-12
                )
            if i == 0:
                assert QImage.fromData(d.encode()).width() == width
                pair = lo.peak, hi.peak
            else:
                assert pair == (lo.peak, hi.peak)
        d.format.setCurrentText("PDF")
        ready(qtbot, d)
        text = "".join(pages(d.encode())[0].split())
        for label in (lo, hi):
            assert "".join(label.peak.text.split()) in text
        d.minimum.setChecked(False)
        d.legend.setChecked(False)
        plan = ready(qtbot, d).layout(True)[1][0]
        assert not plan.legend and [a.peak.name for a in plan.annotations] == ["Max"]
        d.minimum.setChecked(True)
        d.maximum.setChecked(False)
        plan = ready(qtbot, d).layout(True)[1][0]
        assert not plan.legend and [a.peak.name for a in plan.annotations] == ["Min"]
        d.minimum.setChecked(False)
        assert not ready(qtbot, d).layout(True)[1][0].annotations
    assert before == p.state and not p.inspection.extrema.isChecked()
    d.reject()


def test_no_stale_hidden_diagrams(qtbot: QtBot) -> None:
    from test_live_spatial import AX, sample, system

    w = show(qtbot, ProjectSession(system([sample(AX, phase=None)])))
    wait(qtbot, w)
    d = GraphicsDialog(w)
    d.open()
    d.content.setCurrentIndex(1)
    d.diagram.setCurrentText("Impedance")
    ready(qtbot, d)
    assert not d.preview.image.isNull()
    for name in ("Acoustic Phase", "Vertical Sonogram"):
        d.diagram.setCurrentText(name)
        assert not d.export.isEnabled() and d.preview.image.isNull()
        d.refresh()
        qtbot.waitUntil(lambda: not d.timer.isActive(), timeout=5000)
        assert not d.export.isEnabled() and d.preview.image.isNull(), d.info.text()
        assert (
            "No visible" in d.info.text()
            and len(d.info.text().split("·")[-1].strip()) > 3
        )
    d.reject()


def test_incompatible_map_uses_current_without_mutating_reference(qtbot: QtBot) -> None:
    s = versions()
    w = show(qtbot, s)
    w.diagrams.select(Position.TOP_LEFT, Kind.HORIZONTAL_SONOGRAM)
    s.set_reference()
    wait(qtbot, w)
    from loudspeakerstudio.ui.sonogram import SonogramDiagram

    panel = w.diagrams.plots[Position.TOP_LEFT]
    assert isinstance(panel, SonogramDiagram)
    panel.set_mode("Difference")
    wait(qtbot, w)
    before = s.reference
    d = GraphicsDialog(w)
    d.reference.setChecked(False)
    d.content.setCurrentIndex(1)
    d.diagram.setCurrentText("Horizontal Sonogram")
    assert "Difference" in ready(qtbot, d).options.charts[0].title
    assert d.reference.isChecked() and not d.reference.isEnabled()
    d.version.setCurrentIndex(0)
    assert "Current" in ready(qtbot, d).options.charts[0].title
    assert not d.reference.isChecked() and not d.reference.isEnabled()
    d.version.setCurrentIndex(d.active)
    d.diagram.setCurrentText("SPL")
    ready(qtbot, d)
    assert d.reference.isEnabled() and not d.reference.isChecked()
    assert s.reference is before and panel.mode == "Difference"
    d.reject()


def test_comparison_cannot_replace_missing_primary(qtbot: QtBot) -> None:
    s = ProjectSession(fixture(1, FRONT))
    original = s.project.active_version.version_id
    s.create_version()
    s.compare((original,))
    w = show(qtbot, s)
    wait(qtbot, w)
    assert not s.simulation.current.electrical
    d = GraphicsDialog(w)
    d.open()
    d.content.setCurrentIndex(1)
    d.diagram.setCurrentText("Impedance")
    d.refresh()
    qtbot.waitUntil(lambda: not d.timer.isActive(), timeout=5000)
    assert not d.export.isEnabled() and d.preview.image.isNull()
    assert "No visible" in d.info.text()
    d.version.setCurrentIndex(0)
    art = ready(qtbot, d)
    assert len(art.options.charts[0].traces) == 1
    d.reject()
