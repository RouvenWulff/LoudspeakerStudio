"""Persistent component focus, global marker positioning and export isolation."""

from dataclasses import replace
from pathlib import Path
from uuid import UUID

import numpy as np
import pytest
from PySide6.QtCore import QPointF, QRectF, QSettings
from PySide6.QtGui import QImage
from pytestqt.qtbot import QtBot
from test_curve_highlight import move, point
from test_export import pages
from test_live_spatial import toleranced

from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.diagram_layout import Kind, Position
from loudspeakerstudio.ui.diagram_workspace import DiagramWorkspace
from loudspeakerstudio.ui.export_chart import capture, plan_chart
from loudspeakerstudio.ui.export_legend import AUTO
from loudspeakerstudio.ui.graphics_export import Composition, Graphic
from loudspeakerstudio.ui.inspection_overlay import number
from loudspeakerstudio.ui.result_plots import Curve, SensitivityDiagram


def chart(qtbot: QtBot, tmp_path: Path, theme: Theme) -> SensitivityDiagram:
    pos = Position.TOP_LEFT
    d = DiagramWorkspace(
        QSettings(str(tmp_path / "focus.ini"), QSettings.Format.IniFormat),
        single=pos,
    )
    qtbot.addWidget(d)
    d.resize(980, 510)
    d.select(pos, Kind.SENSITIVITY)
    d.show()
    d.apply_theme(theme)
    panel = d.plots[pos]
    assert isinstance(panel, SensitivityDiagram)
    hz = np.geomspace(20, 20000, 501)
    curves = []
    for i in range(12):
        peak = (0, 499, 250, 170)[i % 4]
        values = 0.2 + 0.005 * i + np.exp(-(((np.arange(hz.size) - peak) / 45) ** 2))
        if i == 2:
            values *= 0.001
        curves.append(
            Curve(
                f"R{i + 1} ±10%",
                hz,
                values,
                np.zeros_like(hz),
                rank=i,
                path=UUID(int=i + 1),
                tolerance=True,
                emphasis=i == 1,
                peak=float(values[peak]),
                peak_hz=float(hz[peak]),
            )
        )
    panel.fit_levels(curves)
    panel.display(curves, "", "dB")
    qtbot.waitUntil(lambda: len(panel.plot_legend.cells) == 12)
    return panel


@pytest.mark.parametrize("theme", [LIGHT, DARK])
def test_focus_and_export_ignore_transient_preview(
    qtbot: QtBot, tmp_path: Path, theme: Theme
) -> None:
    p = chart(qtbot, tmp_path, theme)
    selected = p.curves[1]
    overlay = p.inspection.overlay
    qtbot.waitUntil(lambda: bool(overlay.labels))
    assert p.focus == selected.path
    assert p.shade.isVisible()
    ink = selected.color(theme)
    ink.setAlpha(31)
    assert p.shade.brush().color() == ink
    assert p.shade.path().contains(QPointF(3, 0.1))
    ratio = p.devicePixelRatioF()
    for c, line in zip(p.curves, p.traces, strict=True):
        pen = line.opts["pen"]
        expected = c.color(theme)
        expected.setAlpha(255 if c is selected else 102)
        assert pen.color() == expected
        assert pen.widthF() == (2.5 if c is selected else 1.0) * ratio
        assert pen.style() == c.pen_style
        if c is not selected:
            assert p.shade.zValue() < line.zValue() < p.traces[1].zValue()

    def export() -> QImage:
        snapshot = capture(p, "Tolerance Analysis", theme, {0})
        assert [t.emphasis for t in snapshot.traces] == [c.emphasis for c in p.curves]
        for width, height in ((410, 185), (1080, 585)):
            plan = plan_chart(snapshot, QRectF(0, 0, width, height), AUTO, False, True)
            assert plan.legend and len(plan.annotations) == 1
            marker = plan.annotations[0]
            assert marker.peak.hz == selected.peak_hz
            assert not marker.rect.isEmpty() and plan.box.contains(marker.rect)
            assert not marker.rect.intersects(plan.legend.rect)
            assert marker.rect.right() < marker.point.x()
        art = Composition(Graphic(theme, (snapshot,), width=960), toleranced(1), None)
        pdf = pages(art.encode(True))[0]
        assert "R2 · ±10%" in pdf and "R3 · ±10%" not in pdf
        return QImage.fromData(art.encode(False))

    before = export()
    assert not before.isNull()
    info = p.inspection
    info.enable(False)
    move(p, point(p, 3, 0.0007))
    assert overlay.highlight.current is p.traces[2]
    assert p.focus == selected.path
    assert overlay.annotations[0].series == selected.name
    assert export() == before
    info.clear()
    assert overlay.highlight.current is None
    assert p.focus == selected.path
    assert overlay.annotations[0].series == selected.name


@pytest.mark.parametrize("index", [0, 1, 2, 3])
def test_peak_is_global_and_in_bounds(qtbot: QtBot, tmp_path: Path, index: int) -> None:
    p = chart(qtbot, tmp_path, DARK)
    curves = [replace(c, emphasis=i == index) for i, c in enumerate(p.curves)]
    selected = curves[index]
    p.display(curves, "", "dB")
    view = p.state
    overlay = p.inspection.overlay
    for width, height in ((1040, 540), (640, 355)):
        p.window().resize(width, height)
        qtbot.waitUntil(lambda: bool(overlay.labels))
        text, rect, dot = overlay.labels[0]
        assert dot is not None and not rect.isEmpty()
        assert text.startswith(f"R{index + 1} · ±10%\n")
        assert number(selected.peak, significant=3) + " dB" in text
        assert number(selected.peak_hz / 1000, significant=4) + " kHz" in text
        assert overlay.rect().contains(rect.toAlignedRect())
        assert not rect.intersects(
            QRectF(p.plot_legend.geometry().translated(-overlay.pos()))
        )
    # Keep part of the selected trace visible, excluding its actual maximum.
    hz = (2000, 3000) if index != 2 else (5000, 10000)
    p.apply_view(replace(view, frequency=hz))
    assert p.focus == selected.path and not overlay.annotations
    assert not any(
        t.markers for t in capture(p, "Tolerance Analysis", DARK, {0}).traces
    )
    p.apply_view(view)
    assert overlay.annotations[0].hz == selected.peak_hz
    if index == 2:
        # This small deviation falls completely below the new scale.
        p.apply_view(replace(view, magnitude=(0.1, 1.5)))
        assert p.focus is None and not overlay.annotations and not p.shade.isVisible()
        assert all(line.opts["pen"].color().alpha() == 255 for line in p.traces)
        p.apply_view(view)
        assert p.focus == selected.path
    # Deselecting or hiding the selected trace restores all other pens.
    for lines in (
        [replace(c, emphasis=False) for c in curves],
        [c for c in curves if c is not selected],
    ):
        p.display(lines, "", "dB")
        assert p.focus is None and not p.shade.isVisible()
        assert not overlay.annotations and not overlay.labels
        for line in p.traces:
            pen = line.opts["pen"]
            assert pen.color().alpha() == 255
            assert pen.widthF() == 1.3 * p.devicePixelRatioF()
