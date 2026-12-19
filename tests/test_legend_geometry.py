"""Displayed sources, detailed inspection and independent export keys."""

from dataclasses import replace
from unittest.mock import patch

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QFont, QFontMetricsF
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from test_comparison import wait
from test_component_properties import show
from test_live_spatial import FRONT, fixture

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.comparison import version_label
from loudspeakerstudio.ui.diagram_layout import Position
from loudspeakerstudio.ui.diagram_legend import PlotLegend
from loudspeakerstudio.ui.graphics_dialog import GraphicsDialog


def complete(key: PlotLegend) -> None:
    assert key.isVisible() and key.bounds().contains(key.geometry())
    assert not key.toolTip()
    assert key.accessibleName().splitlines() == [item.text for item in key.items]
    assert "Drag to move" in key.accessibleDescription()
    assert key.cursor().shape() == Qt.CursorShape.SizeAllCursor
    assert key.cells, (key.bounds(), key.step, key.items)
    fm = QFontMetricsF(key.font())
    for i, c in enumerate(key.cells):
        assert key.rect().contains(c.rect)
        assert "".join(c.lines) == c.key.text
        assert all(fm.horizontalAdvance(t) + 37 <= c.rect.width() for t in c.lines)
        assert len(c.lines) * key.step <= c.rect.height()
        assert not any(c.rect.intersects(other.rect) for other in key.cells[:i])


def test_sources_follow_each_displayed_layer(qtbot: QtBot) -> None:
    s = ProjectSession(fixture(1, FRONT))
    s.duplicate_version()
    s.duplicate_version()
    w = show(qtbot, s)
    wait(qtbot, w)
    panel = w.diagrams.horizontal
    key = panel.plot_legend
    key.check()
    assert [a.text() for a in key.menu.actions()[:3]] == [
        "Automatic",
        "Always Show",
        "Always Hide",
    ]
    assert key.auto.isChecked() and key.isHidden() and len(key.items) == 7
    z = w.diagrams.impedance
    z.inspection.extrema.setChecked(True)
    markers = z.inspection.overlay.extrema
    assert markers
    z.plot_legend.hide_action.trigger()
    assert z.inspection.overlay.extrema == markers
    s.set_reference()
    wait(qtbot, w)
    assert [v.text for v in key.sources] == ["Current", "Reference"]
    complete(key)
    assert z.plot_legend.isHidden() and z.inspection.extrema.isChecked()
    s.clear_reference()
    wait(qtbot, w)
    assert key.isHidden()
    for angle in range(15, 91, 15):
        w.results.overlays.choose_angle(angle, True)
    versions = s.project.crossover_versions.versions
    s.compare(tuple(v.version_id for v in versions[:2]))
    wait(qtbot, w)
    names = {version_label(s.project, v.version_id) for v in versions}
    assert len(key.items) == 21 and len(key.cells) == 3
    assert {v.text for v in key.sources} == names
    s.set_reference()
    wait(qtbot, w)
    complete(key)
    assert len(key.items) == 28
    assert len(key.cells) == 4 and {v.text for v in key.sources} == names | {
        "Reference"
    }
    for source in key.sources:
        for sample in source.samples:
            assert sample in key.items
            assert sample.text.startswith(source.text + " · ")
            assert any(
                line.opts["pen"].color() == sample.color
                and line.opts["pen"].dashPattern() == sample.pen().dashPattern()
                for line, _ in panel.layers
            )
    # A globally active comparison cannot make an invisible layer count.
    for c, (line, _) in zip(panel.curves, panel.layers, strict=True):
        if c.slot:
            line.hide()
    key.sync()
    assert key.isHidden() and w.results.spl.plot_legend.isVisible()
    panel.refresh_curves()
    assert key.isVisible()
    key.hide_action.trigger()
    assert key.isHidden()
    d = GraphicsDialog(w)
    d.content.setCurrentIndex(1)
    d.diagram.setCurrentText("Horizontal Directivity")
    art = d.composition()
    plan = art.layout(False)[1][0]
    assert plan.legend and len(plan.legend.labels) == len(key.items) > 4
    d.legend.setChecked(False)
    key.show_action.trigger()
    assert key.isVisible() and d.composition().layout(False)[1][0].legend is None
    d.reject()


def test_adaptive_angles_and_scrollable_details(qtbot: QtBot) -> None:
    w = show(qtbot, ProjectSession(fixture(1, FRONT)))
    wait(qtbot, w)
    panel = w.diagrams.horizontal
    key = panel.plot_legend
    key.show_action.trigger()
    complete(key)
    assert [c.key.text for c in key.cells] == [
        "0°",
        *(f"+{i}°" for i in range(15, 91, 15)),
    ]
    with patch.object(key, "bounds", return_value=QRect(5, 5, 275, 93)):
        key.fit()
        complete(key)
        assert len({c.rect.x() for c in key.cells}) > 1
    key.place((0.3, 0.65))
    w.diagrams.toggle_maximum(Position.TOP_RIGHT)
    font = QFont(panel.font())
    font.setPixelSize(22)
    panel.setFont(font)
    for theme in (DARK, LIGHT):
        w.apply_theme(theme)
        QApplication.processEvents()
        key.fit()
        complete(key)
        assert key.anchor == (0.3, 0.65)
    original = panel.geometry()
    first = panel.primary[0]
    many = [replace(first, angle=float(i), name=f"{i}°") for i in range(91)]
    panel._draw(many, panel.unit.text(), "")
    with patch.object(key, "bounds", return_value=QRect(8, 8, 145, 78)):
        key.fit()
        assert (
            key.isVisible() and not key.cells and key.bounds().contains(key.geometry())
        )
        QTest.mouseClick(key, Qt.MouseButton.LeftButton)
        qtbot.waitUntil(key.details.isVisible)
        assert not key.toolTip()
        assert key.listing.accessibleName() == "All Curves"
        assert key.listing.count() == 91
        assert all(not key.listing.item(i).toolTip() for i in range(91))
        key.listing.scrollToBottom()
        assert key.listing.item(90).text() == "+90°"
        assert not key.listing.item(90).icon().isNull()
        key.details.hide()
        assert panel.geometry() == original and w.diagrams.maximum == Position.TOP_RIGHT
