"""Rendering regression coverage independent of the stochastic calculation."""

from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from uuid import UUID

import numpy as np
import pytest
from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSettings, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from pytestqt.qtbot import QtBot
from test_export import pages
from test_live_spatial import toleranced

from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.curve_styles import driver
from loudspeakerstudio.ui.diagram_layout import Kind, Position
from loudspeakerstudio.ui.diagram_workspace import DiagramWorkspace
from loudspeakerstudio.ui.export_chart import capture, plan_chart
from loudspeakerstudio.ui.export_legend import AUTO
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
    b = Curve(
        "MC low",
        hz,
        nominal - 7,
        nominal,
        dashed=True,
        band="mc",
        tolerance=True,
        origin="Monte Carlo · 95%",
    )
    c = replace(b, name="MC high", rank=1, magnitude=nominal + 7)
    low = replace(
        b,
        name="Worst low",
        band="worst",
        origin="Estimated Worst Case",
        magnitude=nominal - 10,
    )
    high = replace(low, name="Worst high", magnitude=nominal + 10)
    minus = replace(
        b, name="Lm minus", rank=3, band="", origin="", magnitude=nominal - 2
    )
    plus = replace(minus, name="Lm plus", rank=4, magnitude=nominal + 2)
    faint = [
        Curve(
            f"Draw {i}", hz, nominal + i, nominal, faint=True, origin="MC · 3 examples"
        )
        for i in range(1, 4)
    ]
    panel.display([a, b, c, *faint, low, high, minus, plus], "dB SPL")
    assert panel.bands["mc"].brush().color() == tint(theme, "mc")
    assert panel.bands["worst"].brush().color() == tint(theme, "worst")
    assert panel.bands["mc"].zValue() > panel.bands["worst"].zValue()
    assert tint(theme, "mc").alpha() == (64 if theme == DARK else 51)
    assert tint(theme, "worst").alpha() == (26 if theme == DARK else 20)
    assert panel.plot_legend.isVisible() and len(panel.plot_legend.items) == 6
    keys = [key for key in panel.plot_legend.items if key.fill]
    assert [key.text for key in keys] == [b.origin, low.origin]
    assert keys[0].pen().dashPattern() == [4, 2]
    assert keys[1].pen().dashPattern() == [8, 3]
    for key, index in zip(keys, (1, 6), strict=True):
        pen = panel.layers[index][0].opts["pen"]
        assert key.color == pen.color() and key.color.isValid()
        assert key.color.red() == key.color.green() == key.color.blue()
        assert key.fill == panel.bands[key.family].brush().color()
        assert key.pen().dashPattern() == pen.dashPattern()
    assert b.color(theme) == c.color(theme) and low.color(theme) == high.color(theme)
    assert len({curve.color(theme).name() for curve in (a, b, low, minus, plus)}) == 5
    assert panel.bands["mc"].path().contains(QPointF(3, 81.0))
    assert panel.identification(1, "") == "MC low"
    assert panel.identification(2, "") == "MC high"
    # Check source-over composition on the real canvas, away from grid lines.
    qtbot.waitUntil(lambda: not panel.inspection.cache.image.isNull())
    frame = panel.inspection.cache.image.toImage()
    canvas = QColor(theme.canvas)
    expected: list[float] = [canvas.red(), canvas.green(), canvas.blue()]
    for level, band in ((90.68, "worst"), (86.18, "mc")):
        fill = tint(theme, band)
        expected = [v + (fill.red() - v) * fill.alphaF() for v in expected]
        pixel = (
            panel.view.mapViewToScene(QPointF(3.276, level)) * frame.devicePixelRatio()
        )
        color = frame.pixelColor(pixel.toPoint())
        actual = [color.red(), color.green(), color.blue()]
        assert actual == pytest.approx(expected, abs=2, rel=0)
    left = panel.layers[1][0]
    assert left.opts["pen"].style() == Qt.PenStyle.DashLine
    assert panel.layers[3][0].opts["pen"].color().alpha() < 100
    chart = capture(panel, "SPL", theme, {0})
    for trace in chart.traces:
        if trace.band:
            assert trace.key in keys
    project = toleranced(1)
    art = Composition(
        Graphic(theme, (chart,), width=960, transparent=True), project, None
    )
    pdf = pages(art.encode(True))[0]
    assert "Lm minus" in pdf and "Lm plus" in pdf and pdf.count("3 examples") == 1
    assert pdf.count("Monte Carlo") == 1 and pdf.count("Estimated Worst Case") == 1
    assert "MC low" not in pdf and "Worst high" not in pdf
    assert panel.identification(3, "Draw 1") == "Draw 1" and "Draw" not in pdf
    image = QImage.fromData(art.encode(False))
    assert not image.isNull()
    no_fill = replace(chart, traces=tuple(replace(t, band="") for t in chart.traces))
    other = Composition(replace(art.options, charts=(no_fill,)), project, None)
    assert image != QImage.fromData(other.encode(False))
    # Force overlapping driver and band strokes in different input orders.
    woofer = Curve("Woofer", hz, b.magnitude, nominal)
    panel.display([a, woofer, b, c, low, high], "dB SPL")
    layers = [left.zValue() for left, _ in panel.layers]
    assert (
        panel.bands["worst"].zValue()
        < layers[4]
        < panel.bands["mc"].zValue()
        < layers[2]
        < layers[1]
        < layers[0]
    )
    assert panel.layers[1][0].opts["pen"].color() == driver(0, theme)
    assert panel.layers[0][0].opts["pen"].style() == Qt.PenStyle.SolidLine
    overlap = capture(panel, "SPL", theme, {0})
    options = Graphic(theme, (overlap,), width=960, legend=False)
    reverse = replace(overlap, traces=overlap.traces[::-1])
    reversed_options = replace(options, charts=(reverse,))
    assert QImage.fromData(
        Composition(options, project, None).encode(False)
    ) == QImage.fromData(Composition(reversed_options, project, None).encode(False))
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
        origin="",
        path=UUID(int=1),
        peak=320,
        peak_hz=20000,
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
    sensitivity = capture(plot, "Tolerance Analysis", theme, {0})
    assert "Estimated |ΔSPL|" in sensitivity.title
    assert sensitivity.traces[0].emphasis


@pytest.mark.parametrize("theme", [LIGHT, DARK])
def test_ranked_component_legend(qtbot: QtBot, tmp_path: Path, theme: Theme) -> None:
    pos = Position.TOP_LEFT
    d = DiagramWorkspace(
        QSettings(str(tmp_path / "analysis.ini"), QSettings.Format.IniFormat),
        single=pos,
    )
    qtbot.addWidget(d)
    d.resize(950, 480)
    d.select(pos, Kind.SENSITIVITY)
    d.show()
    d.apply_theme(theme)
    plot = d.plots[pos]
    assert isinstance(plot, SensitivityDiagram)
    hz = np.geomspace(20, 20000, 45)
    curves = [
        Curve(
            f"R{i + 1} ±10%",
            hz,
            np.linspace(0, 0.12 * (i + 1), len(hz)),
            np.zeros_like(hz),
            path=UUID(int=i + 1),
            tolerance=True,
            rank=i,
            emphasis=i == 9,
            peak=0.12 * (i + 1),
            peak_hz=20000,
        )
        for i in range(10)
    ]
    plot.fit_levels(curves)
    plot.display(curves, "", "dB")
    legend = plot.plot_legend
    qtbot.waitUntil(legend.isVisible)
    assert len(legend.cells) == 10
    assert len({i.color.name() for i in legend.items}) == 10
    first = legend.items[0].component
    assert first and first.selected and first.title == "R10 ±10%"
    assert (
        first.frequency == "20 kHz"
        and first.level == number(1.2, significant=3) + " dB"
    )
    assert legend.columns
    assert legend.items[0].color == plot.layers[9][0].opts["pen"].color()
    assert all(legend.rect().contains(cell.rect) for cell in legend.cells)
    clicks: list[UUID] = []
    plot.component_clicked.connect(clicks.append)
    left = Qt.MouseButton.LeftButton
    where = legend.cells[1].rect.center()
    QTest.mouseClick(legend, left, pos=where)
    assert clicks == [UUID(int=9)] and not legend.details.isVisible()
    QTest.mousePress(legend, left, pos=where)
    QTest.mouseMove(legend, where + QPoint(65, 35))
    QTest.mouseRelease(legend, left, pos=where)
    assert clicks == [UUID(int=9)] and legend.anchor != (0, 0)
    with patch.object(legend, "bounds", return_value=QRect(0, 0, 940, legend.step * 7)):
        legend.fit()
        assert len(legend.cells) == 10 and len({c.rect.x() for c in legend.cells}) == 2
    with patch.object(legend, "bounds", return_value=QRect(0, 0, 185, 90)):
        legend.fit()
        assert not legend.cells and legend.isVisible()
        QTest.mouseClick(legend, left)
        qtbot.waitUntil(legend.details.isVisible)
        listing = legend.listing
        assert listing.count() == 10 and listing.currentRow() == 0
        QTest.mouseClick(
            listing.viewport(),
            left,
            pos=listing.visualItemRect(listing.item(2)).center(),
        )
        assert clicks[-1] == UUID(int=8)
    legend.fit()
    chart = capture(plot, "Tolerance Analysis", theme, {0})
    compact = plan_chart(chart, QRectF(0, 0, 400, 165), AUTO, False, True)
    assert compact.legend and not compact.legend.outside
    bounds = compact.legend.rect
    assert compact.box.contains(bounds)
    assert (
        bounds.width() * bounds.height()
        <= 0.45 * compact.box.width() * compact.box.height()
    )
    art = Composition(
        Graphic(theme, (chart,), width=960, transparent=True), toleranced(1), None
    )
    pdf = pages(art.encode(True))[0]
    # Ten legend entries and the selected component's separate peak label.
    assert "R10 · ±10%" in pdf and "R1 " in pdf and pdf.count("kHz") == 11
    assert pdf.count("R10") == 2
    assert not QImage.fromData(art.encode(False)).isNull()
    changed = [replace(c, peak=c.peak / 2, peak_hz=1550) for c in curves]
    plot.display(changed, "", "dB")
    updated = legend.items[0].component
    assert updated and updated.peak == 0.6
    assert updated.frequency == number(1.55, significant=4) + " kHz"
