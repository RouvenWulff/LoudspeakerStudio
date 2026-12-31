"""Rendering regression coverage independent of the stochastic calculation."""

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QPointF, QSettings, Qt
from PySide6.QtGui import QImage
from pytestqt.qtbot import QtBot
from test_export import pages
from test_live_spatial import toleranced

from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.curve_styles import driver
from loudspeakerstudio.ui.diagram_layout import Kind, Position
from loudspeakerstudio.ui.diagram_workspace import DiagramWorkspace
from loudspeakerstudio.ui.export_chart import capture
from loudspeakerstudio.ui.graphics_export import Composition, Graphic
from loudspeakerstudio.ui.inspection_overlay import number
from loudspeakerstudio.ui.result_plots import Curve, SensitivityDiagram
from loudspeakerstudio.ui.tolerance_bands import band_path, tint


def test_crossings_and_gaps() -> None:
    x = np.arange(7, dtype=float)
    a = np.array([1.0, -1.0, -1.0, np.nan, 1.0, 1.0, 1.0])
    b = np.full_like(a, 0.0)
    path = band_path(x, a, b)
    assert path.contains(QPointF(0.25, 0.25))
    assert path.contains(QPointF(0.75, -0.25))
    assert not path.contains(QPointF(0.5, -0.25))
    assert not path.contains(QPointF(3, 0.1))
    assert path.contains(QPointF(5, 0.1))


@pytest.mark.parametrize("theme", [LIGHT, DARK])
def test_screen_and_export(qtbot: QtBot, tmp_path: Path, theme: Theme) -> None:
    pos = Position.TOP_LEFT
    d = DiagramWorkspace(
        QSettings(str(tmp_path / "plot.ini"), QSettings.Format.IniFormat), single=pos
    )
    qtbot.addWidget(d)
    d.resize(780, 450)
    d.show()
    d.apply_theme(theme)
    panel = d.response
    hz = np.geomspace(20.0, 20_000.0, 33)
    nominal = np.full_like(hz, 82.0)
    a = Curve("Nominal", hz, nominal, nominal, total=True)
    b = Curve("Lm minus", hz, nominal - 7, nominal, dashed=True, band="limits")
    c = replace(b, name="Lm plus", rank=1, magnitude=nominal + 7)
    faint = [
        Curve(
            f"Draw {i}", hz, nominal + i, nominal, faint=True, origin="MC · 3 examples"
        )
        for i in range(1, 4)
    ]
    panel.display([a, b, c, *faint], "dB SPL")
    assert panel.bands["limits"].brush().color() == tint(theme)
    assert panel.plot_legend.isVisible() and len(panel.plot_legend.items) == 4
    assert panel.bands["limits"].path().contains(QPointF(3, 81.0))
    left = panel.layers[1][0]
    assert left.opts["pen"].style() == Qt.PenStyle.DashLine
    assert panel.layers[3][0].opts["pen"].color().alpha() < 100
    chart = capture(panel, "SPL", theme, {0})
    project = toleranced(1)
    art = Composition(
        Graphic(theme, (chart,), width=960, transparent=True), project, None
    )
    pdf = pages(art.encode(True))[0]
    assert "Lm minus" in pdf and "Lm plus" in pdf and pdf.count("3 examples") == 1
    assert panel.identification(3, "Draw 1") == "Draw 1" and "Draw" not in pdf
    image = QImage.fromData(art.encode(False))
    assert not image.isNull()
    no_fill = replace(chart, traces=tuple(replace(t, band="") for t in chart.traces))
    other = Composition(replace(art.options, charts=(no_fill,)), project, None)
    assert image != QImage.fromData(other.encode(False))
    panel.display([a, b, c], "dB SPL")
    panel.apply_view(replace(panel.state, magnitude=(84, 86)))
    assert not panel.empty.text()
    assert len(capture(panel, "SPL", theme, {0}).traces) == 2
    panel.apply_view(replace(panel.state, magnitude=(90, 100)))
    assert panel.empty.text() == "Outside view"
    assert not capture(panel, "SPL", theme, {0}).traces
    panel.release_results()
    assert not panel.bands and not panel.layers
    d.select(pos, Kind.SENSITIVITY)
    plot = d.plots[pos]
    assert isinstance(plot, SensitivityDiagram)
    q = replace(
        c,
        name="Lm",
        magnitude=np.linspace(0, 320, hz.size),
        rank=1,
        band="",
        emphasis=True,
        dashed=False,
    )
    plot.fit_levels([q])
    plot.display([q], "", "dB")
    assert plot.state.sensitivity and not plot.link_level
    assert plot.state.magnitude[0] == 0 and 320 < plot.state.magnitude[1] < 400
    assert plot.layers[0][0].opts["pen"].color() == driver(1, theme)
    plot.adjust(1, True)
    manual = plot.state.magnitude
    assert manual[1] > 320 and not plot.automatic
    plot.fit_levels([replace(q, magnitude=q.magnitude * 0.001)])
    assert plot.state.magnitude == manual
    plot.reset()
    assert plot.automatic and plot.state.magnitude[0] == 0
    assert 0.32 < plot.state.magnitude[1] < 0.5
    small = replace(q, magnitude=np.full_like(hz, 0.00012345))
    plot.fit_levels([small])
    plot.display([small], "", "dB")
    if not plot.inspection.cursor.isChecked():
        plot.inspection.cursor.trigger()
    plot.inspection.inspect(3, 0.00012345)
    text = plot.inspection.overlay.text
    assert "Lm" in text and number(0.00012345, significant=5) + " dB" in text
    sensitivity = capture(plot, "Sensitivity Analysis", theme, {0})
    assert "Estimated |ΔSPL|" in sensitivity.title
    assert sensitivity.traces[0].emphasis
