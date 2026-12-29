"""Offscreen export through real immutable publications and isolated settings."""

from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import QBuffer, QEvent, QIODevice, QPoint, Qt
from PySide6.QtGui import QImage
from PySide6.QtPdf import QPdfDocument
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QFileDialog, QMessageBox
from pytestqt.qtbot import QtBot
from shiboken6.Shiboken import isValid
from test_comparison import wait
from test_component_properties import show
from test_live_spatial import FRONT, fixture
from test_sonogram_ui import plot
from test_wire_moves import series_pair

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import ComponentState
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.bom_dialog import BillDialog
from loudspeakerstudio.ui.diagram_layout import Kind, Position
from loudspeakerstudio.ui.diagram_legend import PlotLegend
from loudspeakerstudio.ui.diagram_selector import DropdownButton
from loudspeakerstudio.ui.export_output import destination, suggestion, write_output
from loudspeakerstudio.ui.graphics_dialog import GraphicsDialog

pytestmark = pytest.mark.usefixtures("six_diagrams")


def pages(data: bytes, landscape: bool = True) -> list[str]:
    buffer = QBuffer()
    buffer.setData(data)
    buffer.open(QIODevice.OpenModeFlag.ReadOnly)
    doc = QPdfDocument()
    doc.load(buffer)
    assert doc.pageCount()
    size = doc.pagePointSize(0)
    assert (size.width() > size.height()) == landscape
    result = [doc.getAllText(i).text() for i in range(doc.pageCount())]
    doc.close()
    return result


def test_repeated_export_controls(qtbot: QtBot) -> None:
    w = show(qtbot, ProjectSession(fixture(1, FRONT)))
    wait(qtbot, w)
    for factory in (BillDialog, GraphicsDialog, GraphicsDialog, BillDialog):
        dialog = factory(w)
        dialog.open()
        bar = dialog.findChild(QDialogButtonBox)
        assert bar
        expand = next(b for b in bar.buttons() if b.text() == "Expand Preview")
        cancel = next(b for b in bar.buttons() if b.text() == "Cancel")
        expand.click()
        assert dialog.settings_area.isHidden() and expand.text() == "Show Settings"
        expand.click()
        assert not dialog.settings_area.isHidden() and expand.text() == "Expand Preview"
        if isinstance(dialog, GraphicsDialog):
            dialog.legend.setChecked(False)
            assert not dialog.position.isEnabled()
            dialog.legend.setChecked(True)
            assert dialog.position.isEnabled()
        with qtbot.waitSignal(dialog.rejected):
            cancel.click()
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        assert not isValid(dialog)


def test_controls_and_legend(qtbot: QtBot) -> None:
    s = ProjectSession(fixture(1, FRONT))
    s.duplicate_version()
    w = show(qtbot, s)
    wait(qtbot, w)
    buttons = w.compare_controls.buttons
    assert all(
        isinstance(b, DropdownButton)
        for b in (buttons[0], w.layout_picker, w.results.spl.selector.title)
    )
    assert not any(isinstance(b, DropdownButton) for b in (*buttons[1:], w.new_button))
    assert w.group_separator.isVisible()
    w.drivers_button.click()
    assert not w.group_separator.isVisible()
    w.workspace.click()
    QApplication.processEvents()
    spl = w.results.spl
    legend = spl.plot_legend
    assert legend.isHidden()
    geometry = spl.plot.geometry()
    s.compare((s.project.crossover_versions.versions[0].version_id,))
    s.set_reference()
    wait(qtbot, w)
    for curve, (left, _) in zip(spl.curves, spl.layers, strict=True):
        pen = left.opts["pen"]
        assert pen.isCosmetic()
        assert pen.color() == curve.color(spl.theme)
        assert pen.widthF() == curve.width(spl.theme) * spl.devicePixelRatioF()
        assert any(
            it.style == curve.pen_style and it.color == pen.color()
            for it in legend.items
        )
    assert geometry == spl.plot.geometry()
    assert legend.isVisible() and legend.bounds().contains(legend.geometry())
    assert (
        "Reference" in legend.accessibleName() and "#1 ·" not in legend.accessibleName()
    )
    assert any(i.style == Qt.PenStyle.DashDotLine for i in legend.items)
    legend.check()
    legend.hide_action.trigger()
    assert legend.isHidden() and w.diagrams.impedance.plot_legend.isVisible()
    legend.auto.trigger()
    legend.corners["Bottom Right"].trigger()
    assert legend.anchor == (1.0, 1.0)
    QTest.mousePress(legend, Qt.MouseButton.LeftButton, pos=QPoint(9, 8))
    QTest.mouseMove(legend, QPoint(-35, -29))
    QTest.mouseRelease(legend, Qt.MouseButton.LeftButton, pos=QPoint(9, 8))
    assert legend.anchor[0] < 1 and legend.anchor[1] < 1
    QTest.mouseDClick(legend, Qt.MouseButton.LeftButton)
    assert w.diagrams.maximum is None
    pos = Position.TOP_LEFT
    for theme in (DARK, LIGHT):
        w.apply_theme(theme)
        w.diagrams.toggle_maximum(pos)
        QApplication.processEvents()
        assert legend.bounds().contains(legend.geometry())
    for _ in range(3):
        w.diagrams.select(pos, Kind.IMPEDANCE)
        w.diagrams.select(pos, Kind.SPL)
    wait(qtbot, w)
    assert spl.findChildren(PlotLegend) == [legend]
    assert legend.key + "position" in w.files.settings.allKeys()
    s.clear_reference()
    s.compare(())
    assert legend.isHidden()
    legend.toggle(True)
    assert legend.isVisible()


@pytest.mark.parametrize("width", [1200, 2400, 3600, 4800])
def test_schematic(qtbot: QtBot, width: int) -> None:
    s, c, r = series_pair()
    s.set_component_state(c, ComponentState.BYPASSED)
    s.set_component_state(r, ComponentState.OPEN_CIRCUIT)
    s.duplicate_version()
    s.rename_project("Δ Filter")
    w = show(qtbot, s)
    w.apply_theme(DARK)
    before = s.project
    dialog = GraphicsDialog(w)
    dialog.version.setCurrentIndex(0)
    dialog.pixels.setCurrentText(f"{width} px")
    dialog.transparent.setChecked(True)
    dialog.grid.setChecked(True)
    art = dialog.composition()
    assert art.options.theme == LIGHT and art.canvas
    assert art.canvas.symbols[c].state == ComponentState.BYPASSED
    assert art.canvas.symbols[r].state == ComponentState.OPEN_CIRCUIT
    assert all(
        art.bounds.contains(i.sceneBoundingRect()) for i in art.canvas.symbols.values()
    )
    image = QImage.fromData(dialog.encode())
    assert image.width() == width and image.pixelColor(0, 0).alpha() == 0
    dialog.format.setCurrentText("PDF")
    dialog.values.setChecked(False)
    text = pages(dialog.encode())[0].replace("\r\n", "")
    assert "C5" in text and "Ω" not in text and "Δ" in text
    dialog.reject()
    assert w.diagrams.theme == DARK and s.project is before


def test_diagram_output(qtbot: QtBot) -> None:
    s = ProjectSession(fixture(1, FRONT))
    s.duplicate_version()
    first = s.project.crossover_versions.versions[0]
    s.compare((first.version_id,))
    s.set_reference()
    w = show(qtbot, s)
    wait(qtbot, w)
    before = s.project, s.comparisons, s.reference, s.modified
    w.results.spl.plot_legend.toggle(False)
    dialog = GraphicsDialog(w)
    dialog.open()
    dialog.format.setCurrentText("PDF")
    dialog.content.setCurrentIndex(1)
    dialog.appearance.setCurrentText("Dark")
    qtbot.waitUntil(dialog.export.isEnabled, timeout=5000)
    assert not dialog.preview.image.isNull()
    text = pages(dialog.encode())[0].replace("\r\n", "")
    assert (
        "Reference" in text and first.name in text and "Hz" in text and "SPL" in text
    ), text
    dialog.legend.setChecked(False)
    assert "Reference" not in pages(dialog.encode())[0]
    dialog.legend.setChecked(True)
    dialog.version.setCurrentIndex(0)
    qtbot.waitUntil(dialog.export.isEnabled, timeout=5000)
    assert "Reference" not in pages(dialog.encode())[0]
    dialog.version.setCurrentIndex(dialog.active)
    dialog.comparisons.setChecked(False)
    dialog.reference.setChecked(False)
    for paper in ("A3", "US Letter", "A4"):
        dialog.paper.setCurrentText(paper)
        dialog.orientation.setCurrentText("Portrait")
        text = pages(dialog.encode(), False)[0]
        assert "Reference" not in text and first.name not in text
    dialog.content.setCurrentIndex(2)
    assert len(dialog.composition().options.charts) == 6
    assert "Impedance" in pages(dialog.encode(), False)[0]
    dialog.format.setCurrentText("PNG")
    assert QImage.fromData(dialog.encode()).width() == 1200
    dialog.reject()
    assert (s.project, s.comparisons, s.reference, s.modified) == before
    assert w.results.spl.plot_legend.isHidden()


def test_raster_export(qtbot: QtBot) -> None:
    s = ProjectSession(fixture(1, FRONT))
    w = show(qtbot, s)
    panel = plot(w)
    s.set_reference()
    wait(qtbot, w)
    panel.set_mode("Difference")
    wait(qtbot, w)
    w.diagrams.toggle_maximum(Position.TOP_LEFT)
    wait(qtbot, w)
    d = GraphicsDialog(w)
    d.content.setCurrentIndex(2)
    d.legend.setChecked(False)
    d.format.setCurrentText("PDF")
    charts = d.composition().options.charts
    assert len(charts) == 1 and charts[0].raster
    text = pages(d.encode())[0]
    assert "Difference" in text and "10" in text and "°" in text, text
    d.reject()


def test_dialog_file_safety(qtbot: QtBot, tmp_path: Path) -> None:
    s, _, _ = series_pair()
    w = show(qtbot, s)
    w.bom_action.trigger()
    dialog = w.findChild(BillDialog)
    assert dialog
    dialog.refresh()
    assert dialog.export.isEnabled(), dialog.info.text()
    assert "C5" in pages(dialog.encode(), False)[0]
    dialog.format.setCurrentText("CSV")
    dialog.refresh()
    assert "C5" in dialog.csv.toPlainText()
    path = tmp_path / "test.csv"
    path.write_text("before")
    with patch.object(QFileDialog, "getSaveFileName", return_value=("", "")):
        dialog.save()
    with patch.object(QFileDialog, "getSaveFileName", return_value=(str(path), "")):
        with patch.object(
            QMessageBox, "question", return_value=QMessageBox.StandardButton.No
        ):
            dialog.save()
        assert path.read_text() == "before"
        with patch.object(
            QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes
        ):
            dialog.save()
        assert "C5" in path.read_text()
    assert w.files.settings.value("export/bill/output") == "csv"
    with pytest.raises(ValueError):
        destination(tmp_path / "data.lss", "PNG", None)
    with pytest.raises(ValueError):
        destination(path, "CSV", path)
    with pytest.raises(OSError):
        write_output(tmp_path / "missing" / "invalid.pdf", b"data")
    assert suggestion("A: X/Y", 1, "SPL", "PDF") == "A_X_Y_V1_SPL.pdf"


def test_layouts_and_duplicate_instances(qtbot: QtBot) -> None:
    from loudspeakerstudio.ui.arrangements import Arrangement

    w = show(qtbot, ProjectSession(fixture(1, FRONT)))
    d = w.diagrams
    for layout in Arrangement:
        d.arrange(layout)
        wait(qtbot, w)
        QApplication.processEvents()
        dialog = GraphicsDialog(w)
        dialog.content.setCurrentIndex(2)
        art = dialog.composition()
        assert [c.rect.toRect() for c in art.options.charts] == [
            p.geometry() for p in d.panels
        ]
        assert len(art.options.charts) == len(layout.cells(None))
        assert not art.image(preview=True).isNull()
        dialog.reject()
    d.arrange(Arrangement.TWO)
    d.select(Position.TOP_RIGHT, Kind.SPL)
    wait(qtbot, w)
    a, b = d.panels
    a.plot_legend.toggle(True)
    b.plot_legend.toggle(False)
    assert a.plot_legend.isVisible() and b.plot_legend.isHidden()
    dialog = GraphicsDialog(w)
    dialog.content.setCurrentIndex(1)
    dialog.diagram.setCurrentIndex(1)
    assert dialog.composition().options.charts[0].rect.toRect() == b.geometry()
    dialog.reject()


def test_unavailable_and_cancellation(qtbot: QtBot, tmp_path: Path) -> None:
    s = ProjectSession()
    w = show(qtbot, s)
    wait(qtbot, w)
    before = w.files.settings.allKeys()
    for _ in range(3):
        w.graphics_action.trigger()
        dialog = w.findChild(GraphicsDialog)
        assert dialog
        dialog.content.setCurrentIndex(1)
        dialog.refresh()
        assert dialog.preview.image.isNull() and not dialog.export.isEnabled()
        assert "No visible" in dialog.info.text()
        dialog.reset()
        dialog.refresh()
        assert not dialog.preview.image.isNull()
        with (
            patch.object(
                QFileDialog,
                "getSaveFileName",
                return_value=(str(tmp_path / "out.png"), ""),
            ),
            patch.object(dialog, "encode", side_effect=ValueError("Invalid")),
            patch.object(QMessageBox, "warning") as warn,
        ):
            dialog.save()
            warn.assert_called_once()
            assert not (tmp_path / "out.png").exists()
        dialog.reject()
        qtbot.waitUntil(lambda: not w.findChildren(GraphicsDialog))
        assert not w.findChildren(GraphicsDialog)
    assert w.files.settings.allKeys() == before


def test_long_names_wheel_and_stale_preview(qtbot: QtBot) -> None:
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QWheelEvent

    from loudspeakerstudio.ui.comparison import version_label

    s = ProjectSession(fixture(1, FRONT))
    name = "Ü " * 120
    s.rename_version(name)
    s.duplicate_version()
    s.rename_version(name)
    s.compare((s.project.crossover_versions.versions[0].version_id,))
    w = show(qtbot, s)
    wait(qtbot, w)
    names = {
        version_label(s.project, v.version_id)
        for v in s.project.crossover_versions.versions
    }
    assert len(names) == 2
    p = w.results.spl
    legend = p.plot_legend
    assert all(n in legend.accessibleName() for n in names)
    assert legend.width() <= legend.bounds().width() * 0.6
    current = p.state
    e = QWheelEvent(
        QPointF(),
        QPointF(),
        QPoint(),
        QPoint(0, 120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(legend, e)
    assert e.isAccepted() and p.state != current
    dialog = GraphicsDialog(w)
    dialog.content.setCurrentIndex(1)
    dialog.refresh()
    dialog.transparent.setChecked(True)
    dialog.appearance.setCurrentText("Dark")
    dialog.refresh()
    qtbot.waitUntil(dialog.export.isEnabled, timeout=5000)
    assert dialog.preview.image.pixelColor(0, 0).alpha() == 0
    assert dialog.pending == dialog.revision
    dialog.reject()


def test_archive_protection(tmp_path: Path) -> None:
    path = tmp_path / "project.pdf"
    path.write_bytes(b"PK\x03\x04")
    with pytest.raises(ValueError):
        destination(path, "PDF", None)
