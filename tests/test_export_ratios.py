"""Whole-graphic sizing, paper fit and scoped preferences on synthetic data."""

from unittest.mock import patch

import numpy as np
import pytest
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from pytestqt.qtbot import QtBot
from test_bom import inventory
from test_comparison import wait
from test_component_properties import show
from test_export import pages
from test_export_corrections import render
from test_export_selection import ready
from test_live_spatial import FRONT, fixture

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.ui.bom_dialog import BillDialog
from loudspeakerstudio.ui.export_dialog import SizeError
from loudspeakerstudio.ui.export_legend import OUTSIDE
from loudspeakerstudio.ui.graphics_dialog import GraphicsDialog
from loudspeakerstudio.ui.graphics_export import Composition

HEIGHTS = {
    "1:1": 1200,
    "4:3": 900,
    "3:2": 800,
    "16:10": 750,
    "16:9": 675,
    "2:1": 600,
    "21:9": 514,
}


@pytest.mark.parametrize("mode", [0, 1, 2])
def test_output_dimensions_and_external_legends(qtbot: QtBot, mode: int) -> None:
    s = ProjectSession(fixture(1, FRONT))
    w = show(qtbot, s)
    wait(qtbot, w)
    d = GraphicsDialog(w)
    d.content.setCurrentIndex(mode)
    assert d.ratio.currentText() == ("3:2" if mode == 1 else "Automatic")
    assert [d.ratio.itemText(i) for i in range(d.ratio.count())] == [
        "Automatic",
        *HEIGHTS,
        "Custom",
    ]
    ratio_row = d.form.getWidgetPosition(d.ratio)
    width_row = d.form.getWidgetPosition(d.pixels)
    assert isinstance(ratio_row, tuple) and isinstance(width_row, tuple)
    assert ratio_row[0] == width_row[0] + 1
    d.diagram.setCurrentText("Impedance")
    d.maximum.setChecked(True)
    d.position.setCurrentText(OUTSIDE)
    d.ratio.setCurrentText("Automatic")
    assert d.composition().options.proportion is None
    with patch.object(
        s.simulation, "refresh", side_effect=AssertionError("unexpected solve")
    ):
        for ratio, height in HEIGHTS.items():
            d.ratio.setCurrentText(ratio)
            art = d.composition()
            size, plans = art.layout(False)
            assert size == QSize(1200, height)
            assert QImage.fromData(art.encode(False)).size() == size
            assert art.layout(False)[1] is plans
            if mode:
                assert len(plans) == (1 if mode == 1 else 3)
                for plan in plans:
                    assert plan.target.bottom() <= height - 15.99
                    assert plan.legend and plan.legend.outside
                    assert (
                        plan.legend.rect.bottom() * plan.scale
                        <= plan.target.height() + 1e-8
                    )
                    assert plan.legend.rect.top() > plan.box.bottom()
                    if plan.chart.title == "Impedance":
                        assert plan.annotations
                        for mark in plan.annotations:
                            assert not any(
                                plan.legend.rect.intersects(r) for r in mark.reserved()
                            )
    d.ratio.setCurrentText("4:3")
    d.pixels.setEditText("1202")
    assert d.composition().dimensions(False) == QSize(1202, 902)
    d.reject()


def test_custom_png_drafts_limits_and_restore(qtbot: QtBot) -> None:
    w = show(qtbot, ProjectSession(inventory()))
    d = GraphicsDialog(w)
    d.open()
    d.ratio.setCurrentText("Custom")
    d.pixels.setEditText("1379")
    d.height_px.setText("1001")
    QTest.keyClick(d.height_px, Qt.Key.Key_Return)
    assert d.height_px.isVisible() and not d.proportion.isVisible()
    assert "1379 × 1001 px" in d.info.text()
    assert QImage.fromData(d.encode()).size() == QSize(1379, 1001)
    saved = d.preview.image.copy()
    for height in ("", "-1", "12.5", "50", "0", "24001", "9" * 150):
        d.height_px.setText(height)
        d.refresh()
        assert d.preview.image == saved and not d.export.isEnabled() and d.info.text()
    d.pixels.setEditText("2500")
    d.height_px.setText("24000")
    d.refresh()
    assert d.export.isEnabled() and d.composition().dimensions(False) == QSize(
        2500, 24000
    )
    assert d.preview.image.height() <= 1000 and d.preview.image.width() <= 1280
    d.pixels.setEditText("2501")
    d.refresh()
    assert "60 MP" in d.info.text() and not d.export.isEnabled()
    d.reject()
    new = GraphicsDialog(w)
    assert new.ratio.currentText() == "Custom"
    assert new.composition().dimensions(False) == QSize(2500, 24000)
    new.reject()


@pytest.mark.parametrize(
    ("ratio", "orientation", "expected"),
    [("21:9", "Portrait", 21 / 9), ("Custom", "Landscape", 4 / 5)],
)
def test_pdf_fit(qtbot: QtBot, ratio: str, orientation: str, expected: float) -> None:
    w = show(qtbot, ProjectSession(fixture(1, FRONT)))
    wait(qtbot, w)
    d = GraphicsDialog(w)
    d.open()
    d.content.setCurrentIndex(1)
    d.format.setCurrentText("PDF")
    d.appearance.setCurrentText("Dark")
    d.orientation.setCurrentText(orientation)
    d.ratio.setCurrentText(ratio)
    d.proportion.setText("4:5")
    art = ready(qtbot, d)
    assert d.proportion.isVisible() == (ratio == "Custom")
    assert not d.pixels.isVisible() and not d.height_px.isVisible()
    assert art.dimensions(True) == art.page.paintRectPixels(96).size()
    with patch.object(Composition, "_plan", side_effect=AssertionError("relayout")):
        output = d.encode()
    assert "Hz" in pages(output, orientation == "Landscape")[0]
    printed = render(output)
    assert sorted([printed.width(), printed.height()]) == [1190, 1684]
    for img in (d.preview.image, printed):
        rgba = img.convertToFormat(QImage.Format.Format_RGBA8888)
        colors = np.frombuffer(rgba.constBits(), dtype=np.uint8).reshape(
            (img.height(), img.width(), 4)
        )
        y, x = np.nonzero((colors[:, :, 0] < 130) & (colors[:, :, 3] > 150))
        assert abs(int(x.max() + x.min() + 1) - img.width()) <= 3
        assert abs(int(y.max() + y.min() + 1) - img.height()) <= 3
        assert (np.ptp(x) + 1) / (np.ptp(y) + 1) == pytest.approx(expected, abs=0.01)
    if ratio == "Custom":
        old = d.preview.image.copy()
        for bad in ("1:", "0:1", "1:0", "10000:1", "-1:5", "a"):
            d.proportion.setText(bad)
            d.refresh()
            assert d.preview.image == old and not d.export.isEnabled()
    d.reject()


def test_custom_layout_sonogram_and_comparison(qtbot: QtBot) -> None:
    from test_sonogram_ui import plot

    s = ProjectSession(fixture(1, FRONT))
    s.duplicate_version()
    w = show(qtbot, s)
    plot(w)
    s.compare((s.project.crossover_versions.versions[0].version_id,))
    s.set_reference()
    wait(qtbot, w)
    d = GraphicsDialog(w)
    d.content.setCurrentIndex(2)
    d.ratio.setCurrentText("Custom")
    d.height_px.setText("1547")
    art = ready(qtbot, d)
    size, plans = art.layout(False)
    assert size == QSize(1200, 1547)
    assert any(p.chart.raster for p in plans)
    assert any("Reference" in t.key.text for p in plans for t in p.strokes)
    assert QImage.fromData(d.encode()).size() == size
    d.format.setCurrentText("PDF")
    d.proportion.setText("5:4")
    art = ready(qtbot, d)
    assert art.logical_height(art.dimensions(True), True) == 960
    assert "Sonogram" in pages(d.encode())[0]
    d.reject()


def test_scoped_preferences_and_branding(qtbot: QtBot) -> None:
    w = show(qtbot, ProjectSession(inventory()))
    settings = w.files.settings
    settings.setValue("export/graphics/shape/single/ratio", "obsolete")
    settings.setValue("export/bill/LoudspeakerStudio Branding", False)
    d = GraphicsDialog(w)
    b = BillDialog(w)
    assert d.brand.isChecked() and not b.brand.isChecked()
    b.reset()
    assert b.brand.isChecked()
    b.format.setCurrentText("CSV")
    csv = b.encode()
    b.brand.setChecked(False)
    assert b.encode() == csv and b"LoudspeakerStudio" not in csv
    b.reject()
    d.open()
    d.ratio.setCurrentText("Custom")
    d.height_px.setText("737")
    d.refresh()
    d.content.setCurrentIndex(1)
    assert d.ratio.currentText() == "3:2"
    d.ratio.setCurrentText("2:1")
    d.content.setCurrentIndex(2)
    assert d.ratio.currentText() == "Automatic"
    d.ratio.setCurrentText("1:1")
    d.content.setCurrentIndex(0)
    assert d.ratio.currentText() == "Custom" and d.height_px.text() == "737"
    d.format.setCurrentText("PDF")
    d.proportion.setText("11:9")
    QTest.keyClick(d, Qt.Key.Key_Escape)
    new = GraphicsDialog(w)
    assert new.proportion.text() == "11:9" and new.height_px.text() == "737"
    for i, expected in enumerate(["Custom", "2:1", "1:1"]):
        new.content.setCurrentIndex(i)
        assert new.ratio.currentText() == expected
    new.reset()
    for i, expected in enumerate(["Automatic", "3:2", "Automatic"]):
        new.content.setCurrentIndex(i)
        assert new.ratio.currentText() == expected
    assert not BillDialog(w).brand.isChecked()
    new.reject()


def test_unreadable_panel_rejected(qtbot: QtBot) -> None:
    w = show(qtbot, ProjectSession(fixture(1, FRONT)))
    wait(qtbot, w)
    d = GraphicsDialog(w)
    d.content.setCurrentIndex(2)
    d.ratio.setCurrentText("Custom")
    d.height_px.setText("921")
    ready(qtbot, d)
    d.pixels.setEditText("400")
    d.height_px.setText("110")
    with pytest.raises(SizeError, match="too small"):
        d.composition().image(True)
    QTest.keyClick(d.height_px, Qt.Key.Key_Return)
    qtbot.waitUntil(lambda: "too small" in d.info.text())
    d.reject()
    new = GraphicsDialog(w)
    assert new.height_px.text() == "921" and new.pixels.currentText() == "1200 px"
    new.reject()
