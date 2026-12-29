"""Owner corrections verified with synthetic circuits and rendered paper."""

from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
from PySide6.QtCore import QBuffer, QIODevice, QRectF, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtPdf import QPdfDocument
from PySide6.QtWidgets import QApplication, QFileDialog, QPushButton
from pytestqt.qtbot import QtBot
from test_bom import inventory
from test_comparison import wait
from test_component_properties import show
from test_export import pages
from test_live_spatial import FRONT, H, fixture

from loudspeakerstudio.application.bom import bill
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import (
    Capacitor,
    Circuit,
    ComponentState,
    Inductor,
    Project,
    Resistor,
)
from loudspeakerstudio.simulation.spatial import Direction
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.bom_dialog import BillDialog, _paper_preview
from loudspeakerstudio.ui.bom_pdf import print_table, purchasing_pdf
from loudspeakerstudio.ui.diagram_legend import Entry
from loudspeakerstudio.ui.diagram_view import DiagramView
from loudspeakerstudio.ui.export_chart import Chart, Trace, capture, plan_chart, project
from loudspeakerstudio.ui.export_legend import AUTO, OUTSIDE, POSITIONS
from loudspeakerstudio.ui.graphics_dialog import GraphicsDialog
from loudspeakerstudio.ui.graphics_export import Composition, Graphic
from loudspeakerstudio.ui.schematic_symbols import value_label


def render(data: bytes, index: int = 0) -> QImage:
    b = QBuffer()
    b.setData(data)
    b.open(QIODevice.OpenModeFlag.ReadOnly)
    doc = QPdfDocument()
    doc.load(b)
    size = doc.pagePointSize(index).toSize() * 2
    image = doc.render(index, size)
    doc.close()
    assert not image.isNull()
    return image


def pixels(image: QImage, color: str) -> int:
    rgba = image.convertToFormat(QImage.Format.Format_RGBA8888)
    array = np.frombuffer(rgba.constBits(), dtype=np.uint8).reshape((-1, 4))
    return int(np.count_nonzero(np.all(array == QColor(color).getRgb(), axis=1)))


def paper(image: QImage) -> None:
    assert image.pixelColor(5, 5) == QColor("white")
    assert pixels(image, "white") > image.width() * image.height() * 0.70
    assert pixels(image, LIGHT.text) > 100
    assert pixels(image, LIGHT.wordmark) > 10


def expand(dialog: BillDialog | GraphicsDialog) -> None:
    button = next(
        b for b in dialog.findChildren(QPushButton) if b.text() == "Expand Preview"
    )
    button.click()
    QApplication.processEvents()
    assert dialog.settings_area.isHidden()


@pytest.mark.parametrize("appearance", ["system", "light", "dark"])
def test_print_preview(qtbot: QtBot, appearance: str) -> None:
    w = show(qtbot, ProjectSession(inventory(63)))
    getattr(w, appearance + "_action").trigger()
    original = w.appearance
    d = BillDialog(w)
    d.open()
    assert d.paper.currentText() == "A4" and d.orientation.currentText() == "Portrait"
    assert not {"State", "Disconnected"}.intersection(d.columns)
    assert d.brand.isChecked()
    d.group.setCurrentText("Individual")
    d.refresh()
    assert d.export.isEnabled(), d.info.text()
    assert d.page.maximum() > 1
    paper(d.preview.image)
    assert d.preview.image.height() > d.preview.image.width()
    expand(d)
    d.page.setValue(2)
    d.refresh()
    paper(d.preview.image)
    data = d.encode()
    paper(render(data, 1))
    text = " ".join(pages(data, False))
    assert "State" not in text and "Disconnected" not in text and "Unit" not in text
    assert "LoudspeakerStudio" in "".join(text.split())
    d.orientation.setCurrentText("Landscape")
    d.paper.setCurrentText("US Letter")
    d.refresh()
    assert d.preview.image.width() > d.preview.image.height()
    paper(d.preview.image)
    assert len(pages(d.encode())) > 1
    d.brand.setChecked(False)
    assert "LoudspeakerStudio" not in "".join(pages(d.encode())[0].split())
    d.reset()
    assert d.orientation.currentIndex() == d.paper.currentIndex() == 0
    assert d.brand.isChecked()
    assert "LoudspeakerStudio" in "".join(pages(d.encode(), False)[0].split())
    d.reject()
    assert original == w.appearance


def test_independent_preferences(qtbot: QtBot, tmp_path: Path) -> None:
    p = Project()
    p = p.set_circuit(
        p.active_version.version_id,
        Circuit(components=[Resistor(reference="R1", resistance_ohm=4.7)]),
    )
    w = show(qtbot, ProjectSession(p))
    d = BillDialog(w)
    d.orientation.setCurrentText("Landscape")
    d.refresh()
    assert d.columns["ESR (Ω)"].isChecked()
    with patch.object(
        QFileDialog, "getSaveFileName", return_value=(str(tmp_path / "sheet.pdf"), "")
    ):
        d.save()
    assert (tmp_path / "sheet.pdf").is_file()
    assert not w.files.settings.contains("export/graphics/Orientation")
    other = BillDialog(w)
    assert other.orientation.currentText() == "Landscape"
    assert other.columns["ESR (Ω)"].isChecked()
    other.reject()
    graphics = GraphicsDialog(w)
    assert graphics.orientation.currentText() == "Landscape"
    graphics.reject()


def test_specifications(qtbot: QtBot) -> None:
    p = Project()
    parts: list[Inductor | Resistor | Capacitor] = [
        Inductor(reference="L1", inductance_h=0.00068),
        Inductor(reference="L2", inductance_h=0.000022),
        Inductor(reference="L3", inductance_h=0.0027),
        Capacitor(reference="C1", capacitance_f=1.8e-6),
        Resistor(reference="R1", resistance_ohm=4.7),
    ]
    p = p.set_circuit(p.active_version.version_id, Circuit(components=parts))
    b = bill(p, group=False)
    headings, *rows = print_table(b, frozenset(), ".")
    assert headings == ["Designation", "Component", "Value", "Qty.", "Total"]
    assert [row[2] for row in rows] == ["1.8 µF", "680 µH", "22 µH", "2.7 mH", "4.7 Ω"]
    labels = {part.reference: value_label(part, p).replace(",", ".") for part in parts}
    assert all(row[2] == labels[row[0]] for row in rows)
    assert all(row[-2:] == ["1", "2"] for row in rows)
    assert b.summary == "2 Loudspeakers · 10 Components" and not b.note
    assert {"DCR (Ω)", "ESR (Ω)", "Tolerance (%)"} <= set(b.table()[0])
    c = Capacitor(reference="C2", capacitance_f=22e-6, esr_ohm=0, tolerance_percent=20)
    p = p.set_circuit(
        p.active_version.version_id,
        Circuit(
            components=[
                c,
                Inductor(
                    reference="L1",
                    inductance_h=0.00039,
                    dcr_ohm=0.23,
                    state=ComponentState.BYPASSED,
                ),
            ]
        ),
    )
    active = bill(p, speakers=1)
    assert active.summary == "1 Loudspeaker · 1 Component" and active.note
    assert "DCR" not in print_table(active, frozenset(), ".")[0]
    both = bill(p, inactive=True)
    titles, cap, coil = print_table(both, frozenset(), ".")
    assert titles == [
        "Designation",
        "Component",
        "Value",
        "DCR",
        "ESR",
        "Tolerance",
        "Qty.",
        "Total",
    ]
    assert cap[2:6] == ["22 µF", "", "0 Ω", "20 %"]
    assert coil[:4] == ["L1 (Bypassed)", "Inductor", "390 µH", "0.23 Ω"]
    assert "ESR" not in print_table(both, frozenset({"ESR (Ω)"}), ",")[0]
    assert "Bypassed" in print_table(both, frozenset({"Designations"}), ".")[2][0]
    text = "".join(
        pages(purchasing_pdf("Δ", both, frozenset(), "A4", True, "."), False)[0].split()
    )
    assert "390µH" in text and "0.23Ω" in text and "20%" in text, text


@pytest.mark.parametrize("theme", [LIGHT, DARK])
@pytest.mark.parametrize("mode", [0, 1, 2])
def test_wordmark(qtbot: QtBot, theme: Theme, mode: int) -> None:
    w = show(qtbot, ProjectSession(fixture(1, [Direction(H, 0)])))
    wait(qtbot, w)
    d = GraphicsDialog(w)
    d.open()
    d.content.setCurrentIndex(mode)
    d.appearance.setCurrentText("Dark" if theme == DARK else "Light")
    d.transparent.setChecked(True)
    d.brand.setChecked(True)
    d.pixels.setCurrentIndex(0)
    d.refresh()
    qtbot.waitUntil(d.export.isEnabled, timeout=5000)
    expand(d)
    for image in (d.preview.image, QImage.fromData(d.encode())):
        header = image.copy(0, 0, image.width(), round(image.width() * 0.04))
        assert pixels(header, theme.wordmark) > 5 and pixels(header, theme.text) > 10
        assert image.pixelColor(0, 0).alpha() == 0
    d.format.setCurrentText("PDF")
    data = d.encode()
    assert pixels(render(data), theme.wordmark) > 5
    assert "LoudspeakerStudio" in "".join(pages(data)[0].split())
    d.brand.setChecked(False)
    assert "LoudspeakerStudio" not in "".join(pages(d.encode())[0].split())
    d.reject()


def line(name: str, level: float) -> Trace:
    return Trace(
        Entry(name, QColor("black"), Qt.PenStyle.SolidLine, 2),
        np.array([20.0, 20000.0]),
        np.full(2, level, dtype=float),
        False,
        False,
    )


def test_segment_crossing_and_manual_corners(qtbot: QtBot) -> None:
    rect = QRectF(0, 0, 820, 400)
    state = DiagramView((0, 100))
    trace = line("Driver 1", 95)
    chart = Chart("SPL", rect, state, (trace,))
    auto = plan_chart(chart, rect, AUTO, False, False)
    assert auto.legend and not auto.legend.outside
    assert auto.legend.rect.top() > auto.box.center().y()
    for i, position in enumerate(POSITIONS[1:5]):
        forced = plan_chart(chart, rect, position, False, False)
        assert forced.legend
        r = forced.legend.rect
        assert forced.box.contains(r)
        assert (r.center().x() > forced.box.center().x()) == bool(i % 2)
        assert (r.center().y() > forced.box.center().y()) == (i >= 2)
        stroke = forced.strokes[0]
        assert stroke.x[0] < r.left() < r.right() < stroke.x[1]
        assert stroke.crosses(r, forced.box) == (i < 2)
    box = QRectF(0, 0, 300, 100)
    center = QRectF(147, 47, 6, 6)
    gap = replace(
        trace, hz=np.geomspace(20, 20000, 3), values=np.array([50, np.nan, 50])
    )
    assert not project(gap, state, box).crosses(center, box)
    isolated = replace(gap, values=np.array([np.nan, 50, np.nan]))
    assert project(isolated, state, box).crosses(center, box)
    assert project(line("thick", 45), state, box).crosses(center, box)
    assert not project(line("far", 42), state, box).crosses(center, box)
    wrap = replace(trace, phase=True, secondary=True, values=np.array([170.0, -170.0]))
    assert not project(wrap, state, box).crosses(center, box)


@pytest.mark.parametrize("pdf", [False, True])
def test_dense_fallback_and_wrapped_names(qtbot: QtBot, pdf: bool) -> None:
    rect = QRectF(0, 0, 500, 400)
    hz = np.geomspace(20, 20000, 101)
    sweep = replace(
        line("Reference · " + ("LongName" * 10), 0),
        hz=hz,
        values=np.arange(101, dtype=np.float64) % 2 * 100.0,
    )
    first = Chart("SPL", rect, DiagramView((0, 100)), (sweep, line("Driver 2", 20)))
    other = replace(first, rect=rect.translated(0, 410), traces=(line("Driver 3", 40),))
    project_data = fixture(1, FRONT)
    options = Graphic(LIGHT, (first, other), width=2400)
    art = Composition(options, project_data, None)
    size, plans = art.layout(pdf)
    a, b = plans
    assert a.legend and a.legend.outside and len(a.legend.labels[0]) > 1
    assert "".join(a.legend.labels[0]).replace(" ", "") == sweep.key.text.replace(
        " ", ""
    )
    assert b.legend and not b.legend.outside
    assert a.legend.rect.top() > a.box.bottom() + 25
    assert a.legend.rect.bottom() * a.scale <= a.target.height()
    assert a.target.bottom() < b.target.top()
    assert b.target.bottom() < size.height() * 1200 / size.width()
    if pdf:
        assert size == art.page.paintRectPixels(96).size()
        assert "Driver2" in "".join(pages(art.encode(True))[0].split())
    else:
        assert size.width() == 2400
        assert (
            size.height()
            > Composition(replace(options, legend=False), project_data, None)
            .dimensions(False)
            .height()
        )
        assert QImage.fromData(art.encode(False)).size() == size


def test_external_pdf_uses_width_before_shrinking(qtbot: QtBot) -> None:
    rect = QRectF(0, 0, 410, 250)
    traces = tuple(line(f"Reference · Woofer {i} · +15°", 50) for i in range(32))
    chart = Chart("Horizontal Directivity", rect, DiagramView((0, 100)), traces)
    pdf = plan_chart(chart, rect, OUTSIDE, False, True)
    png = plan_chart(chart, rect, OUTSIDE, False, False)
    assert pdf.legend and png.legend
    assert pdf.legend.columns > png.legend.columns
    assert (
        pdf.legend.rect.left() >= 0
        and pdf.legend.rect.right() * pdf.scale <= rect.width()
    )
    assert pdf.legend.rect.bottom() * pdf.scale <= rect.height()
    assert pdf.scale > rect.height() / (165 + png.legend.rect.height() + 4)
    assert pdf.box.height() >= 107 - 1e-8


def test_directivity_layout_and_export_controls(qtbot: QtBot) -> None:
    w = show(qtbot, ProjectSession(fixture(1, FRONT)))
    wait(qtbot, w)
    panel = w.diagrams.horizontal
    expected = ["0°", *(f"+{i}°" for i in range(15, 91, 15))]
    assert [item.text for item in panel.plot_legend.items] == expected
    assert "Horizontal" in panel.identification(1, "")
    panel.plot_legend.corners["Bottom Right"].trigger()
    original = panel.plot_legend.anchor, panel.geometry(), panel.state
    d = GraphicsDialog(w)
    d.open()
    d.content.setCurrentIndex(2)
    d.pixels.setCurrentText("4800 px")
    d.refresh()
    assert d.position.currentText() == AUTO and d.position.isEnabled()
    art = d.composition()
    assert len(art.options.charts) == 3
    for pdf in (False, True):
        size, plans = art.layout(pdf)
        plot = next(p for p in plans if "Horizontal" in p.chart.title)
        key = plot.legend
        assert key and not key.outside and plot.box.contains(key.rect)
        assert [x[0] for x in key.labels] == expected
        assert all(line.crosses(plot.box, plot.box) for line in plot.strokes)
        assert all(not line.crosses(key.rect, plot.box) for line in plot.strokes)
        assert not art.image(preview=True, as_pdf=pdf).isNull()
        data = art.encode(pdf)
        if pdf:
            text = "".join(pages(data)[0].split())
            assert "+75°" in text and "Horizontal·+75°" not in text
        else:
            assert QImage.fromData(data).width() == size.width() == 4800
        assert art.layout(pdf)[1] is plans
    d.position.setCurrentText(OUTSIDE)
    d.refresh()
    qtbot.waitUntil(d.export.isEnabled, timeout=5000)
    preview = d.preview_art
    assert preview and preview.options.position == OUTSIDE
    image = d.preview.image.copy()
    expand(d)
    assert d.preview.image == image
    with patch.object(
        Composition, "_plan", side_effect=AssertionError("unexpected relayout")
    ):
        assert QImage.fromData(d.encode()).size() == preview.dimensions(False)
    for pdf in (True, False):
        for plot in d.composition().layout(pdf)[1]:
            assert (
                plot.legend
                and plot.legend.outside
                and plot.legend.rect.top() > plot.box.bottom()
            )
    d.legend.setChecked(False)
    assert not d.position.isEnabled()
    assert all(not p.legend for p in d.composition().layout(False)[1])
    d.reject()
    assert original == (panel.plot_legend.anchor, panel.geometry(), panel.state)


def test_angle_identity_and_system_suppression(qtbot: QtBot) -> None:
    w = show(qtbot, ProjectSession(fixture(1, FRONT)))
    wait(qtbot, w)
    p = w.diagrams.horizontal
    for angle, slot, owner, value in (
        (-12.75, 3, "Reference", "−12.75°"),
        (8.125, 1, "Version 1", "+8.125°"),
    ):
        p.curves[0] = replace(
            p.curves[0],
            name=f"{angle}° (relative)",
            plane="Vertical",
            angle=angle,
            slot=slot,
            owner=owner,
            origin="System symmetry",
        )
        assert p.legend_name(0) == owner + " · " + value + " (relative) · Mirrored"
        assert "Vertical" in p.identification(0, "")
        c = capture(p, "Vertical Directivity", LIGHT, {slot})
        assert len(c.traces) == 1 and plan_chart(c, c.rect, AUTO, False, False).legend
    spl = w.results.spl
    curves = capture(spl, "SPL", LIGHT, {0})
    assert len(curves.traces) == 2
    for trace in curves.traces:
        single = replace(curves, traces=(trace,))
        assert (plan_chart(single, curves.rect, AUTO, False, True).legend is None) == (
            trace.key.text == "Sum"
        )
    imp = w.diagrams.impedance
    imp.apply_view(replace(imp.state, show_phase=False))
    chart = capture(imp, "Impedance", LIGHT, {0})
    assert len(chart.traces) == 1 and chart.traces[0].key.text == "System"
    assert not plan_chart(chart, chart.rect, AUTO, False, True).legend
    assert plan_chart(chart, chart.rect, AUTO, True, True).legend
    assert plan_chart(chart, chart.rect, POSITIONS[1], False, True).legend
    d = GraphicsDialog(w)
    d.content.setCurrentIndex(1)
    d.diagram.setCurrentIndex(
        next(
            i
            for i, c in enumerate(d.selections)
            if c.visible and w.diagrams.plots[c.pos] is imp
        )
    )
    assert d.composition().layout(False)[1][0].legend is None
    d.always.setChecked(True)
    assert d.composition().layout(False)[1][0].legend
    d.position.setCurrentText(OUTSIDE)
    d.format.setCurrentText("PDF")
    d.refresh()
    qtbot.waitUntil(d.export.isEnabled, timeout=5000)
    assert d.preview_art
    plan = d.preview_art.layout(True)[1][0]
    assert plan.legend and plan.legend.outside
    assert "System" in "".join(pages(d.encode())[0].split())
    d.reject()
    for slot in (1, 3):
        imp.curves[0] = replace(
            imp.curves[0], slot=slot, owner="Reference" if slot == 3 else "Version 1"
        )
        chart = capture(imp, "Impedance", LIGHT, {slot})
        assert plan_chart(chart, chart.rect, AUTO, False, False).legend


def test_pdf_preview_paper_preserves_ink_and_transparent_edges() -> None:
    image = QImage(3, 1, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    image.setPixelColor(1, 0, QColor(0, 0, 0, 128))
    image.setPixelColor(2, 0, QColor(18, 30, 44))
    result = _paper_preview(image)
    assert [result.pixelColor(x, 0).getRgb() for x in range(3)] == [
        (255, 255, 255, 255),
        (127, 127, 127, 255),
        (18, 30, 44, 255),
    ]
    assert image.pixelColor(0, 0).alpha() == 0
    with pytest.raises(ValueError, match="Cannot render"):
        _paper_preview(QImage())
