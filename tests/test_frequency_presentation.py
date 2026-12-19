"""One-row frequency axes and common scientific controls across workspaces."""

from dataclasses import replace
from math import log10
from unittest.mock import patch

import pytest
from PySide6.QtCore import QPointF
from PySide6.QtGui import QFont, QFontMetricsF
from pytestqt.qtbot import QtBot
from test_component_properties import show
from test_delay_ui import drain
from test_live_spatial import FRONT, fixture
from test_native_corrections import settle

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.diagram_layout import Kind, Position
from loudspeakerstudio.ui.diagram_view import Limits
from loudspeakerstudio.ui.interactive_diagram import InteractiveDiagram
from loudspeakerstudio.ui.sonogram import SonogramDiagram

pytestmark = pytest.mark.usefixtures("six_diagrams")


def check_axis(plot: InteractiveDiagram, first: str, last: str) -> None:
    axis = plot.frequency
    assert axis.logMode and not axis.labelText and not axis.label.isVisible()
    low, high = plot.state.log_frequency
    assert axis.labels[0] == (low, first)
    assert axis.labels[-1] == (high, last)
    assert all("Hz" not in text for _, text in axis.labels[1:])
    assert axis.width() == pytest.approx(plot.view.width())
    assert axis.height() < 2 * plot.metrics.height()
    assert plot.view.height() + axis.height() == pytest.approx(
        plot.plot.height() - (plot.metrics.height() // 2 + 5)
    )
    spans = axis.label_spans()
    assert len(spans) == len(axis.labels)
    edge = -float(plot.overhang)
    for i, ((x, width, text), (pos, expected)) in enumerate(
        zip(spans, axis.labels, strict=True)
    ):
        assert text == expected
        assert width > 0 and x >= edge
        edge = x + width
        if 0 < i < len(spans) - 1:
            assert pos in plot.x_grid
            assert x + width / 2 == pytest.approx(
                (pos - low) / (high - low) * plot.view.width()
            )
    assert edge <= plot.view.width() + plot.overhang
    assert not plot.grab().isNull()


@pytest.mark.parametrize(
    "limits,first,last",
    [
        ((20, 20000), "20 Hz", "20k"),
        ((200, 20000), "200 Hz", "20k"),
        ((1000, 20000), "1 kHz", "20k"),
        ((199.875, 19999.25), "199.875 Hz", "19.99925k"),
        ((1000.125, 5678.125), "1.000125 kHz", "5.678125k"),
        ((0.125, 399.5), "0.125 Hz", "399.5"),
        ((999.999999999, 1000.000000001), "999.999999999 Hz", "1.000000000001k"),
    ],
)
def test_exact_limits_across_widths(
    qtbot: QtBot, limits: Limits, first: str, last: str
) -> None:
    w = show(qtbot, ProjectSession(fixture(2, FRONT)))
    drain(qtbot, w)
    d = w.diagrams
    a = d.response
    a.apply_view(replace(a.state, frequency=limits))
    grid = list(a.x_grid)
    for width in (820, 1440, 1920, 820):
        w.resize(width, 800)
        settle()
        assert a.x_grid == grid
        for p in d.panels:
            assert p.state.frequency == limits
            assert p.frequency.labels == a.frequency.labels
            check_axis(p, first, last)
    if limits[0] == 199.875:
        assert log10(200) in grid
        assert "200" not in dict(a.frequency.labels).values()
    w.drivers_button.click()
    m = w.drivers.measurements
    m.response.apply_view(replace(m.response.state, frequency=limits))
    settle()
    check_axis(m.response, first, last)
    check_axis(m.impedance, "20 Hz", "20k")


def test_matching_controls_independent_scales_and_fonts(qtbot: QtBot) -> None:
    w = show(qtbot, ProjectSession(fixture(2, FRONT)))
    drain(qtbot, w)
    cross = w.diagrams.response
    original = cross.state
    w.drivers_button.click()
    m = w.drivers.measurements
    assert m.show_all.font().weight() == QFont.Weight.Normal
    assert m.show_all.isVisible() and m.response.caption.isVisible()
    for theme in (DARK, LIGHT):
        w.apply_theme(theme)
        settle()
        for p in (m.response, m.impedance):
            assert p.header.height() == cross.header.height()
            assert p.header.styleSheet() == cross.header.styleSheet()
            minus, plus = p.controls.minus, p.controls.plus
            assert minus.geometry().right() + 1 == plus.x()
            for button in (minus, plus):
                assert button.size() == cross.controls.minus.size()
                assert button.font().weight() == QFont.Weight.Normal
                assert button.accessibleName() and button.toolTip()
                assert p.header.rect().contains(button.geometry())
            before = p.state
            minus.click()
            assert p.state == before.adjusted(-1, True)
            plus.click()
            assert p.state == before and cross.state == original
    old = m.response.frequency.height()
    font = m.response.font()
    font.setPointSizeF(font.pointSizeF() * 1.25)
    # The window stylesheet can isolate descendants from a window-local font.
    m.response.setFont(font)
    settle()
    assert m.response.frequency.height() > old
    check_axis(m.response, "20 Hz", "20k")


def test_resize_preserves_sonogram_and_inspection_coordinates(qtbot: QtBot) -> None:
    w = show(qtbot, ProjectSession(fixture(2, FRONT)))
    w.diagrams.select(Position.TOP_LEFT, Kind.HORIZONTAL_SONOGRAM)
    drain(qtbot, w)
    a = w.diagrams.plots[Position.TOP_LEFT]
    assert isinstance(a, SonogramDiagram)
    raster = a.image.pixmap().cacheKey()
    assert raster
    c = w.results
    current, snapshot = c.model.current, c.snapshot
    a.inspection.cursor.setChecked(True)
    with (
        patch.object(c.live, "submit") as submit,
        patch.object(c.maps.executor, "submit") as rasterize,
    ):
        for width in (820, 1440, 1920):
            w.resize(width, 800)
            a.apply_view(replace(a.state, frequency=(123.25, 10000)))
            settle()
            check_axis(a, "123.25 Hz", "10k")
            metrics = QFontMetricsF(a.frequency.style["tickFont"])
            assert a.frequency.baseline + metrics.descent() <= a.frequency.height()
            sample = QPointF(3, 15)
            point = a.view.mapViewToScene(sample)
            assert a.view.sceneBoundingRect().contains(point)
            mapped = a.view.mapSceneToView(point)
            assert mapped.x() == pytest.approx(3)
            assert mapped.y() == pytest.approx(15)
            a.inspection.inspect(mapped.x(), mapped.y())
            settle()
            tip = a.inspection.overlay
            assert tip.hz == pytest.approx(1000)
            assert tip.text and tip.rect().contains(tip.panel.toAlignedRect())
            assert a.image.pixmap().cacheKey() == raster
            assert c.model.current is current and c.snapshot is snapshot
        submit.assert_not_called()
        rasterize.assert_not_called()
