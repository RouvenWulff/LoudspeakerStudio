"""Local export choices, output geometry and popup interaction."""

import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QPushButton
from pytestqt.qtbot import QtBot
from test_bom import inventory
from test_comparison import wait
from test_component_properties import show
from test_export_corrections import render
from test_live_spatial import FRONT, fixture

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.bom_dialog import BillDialog
from loudspeakerstudio.ui.dropdown import Dropdown, popup_rect
from loudspeakerstudio.ui.export_dialog import SizeError
from loudspeakerstudio.ui.export_width import WIDTHS, parse_width
from loudspeakerstudio.ui.graphics_dialog import GraphicsDialog


def center(image: QImage, second: bool, pdf: bool, fitted: bool = False) -> float:
    rgba = image.convertToFormat(QImage.Format.Format_RGBA8888)
    data = np.frombuffer(rgba.constBits(), dtype=np.uint8).reshape(
        (image.height(), image.width(), 4)
    )
    # PDF pages have 24 pt margins, rendered here at two pixels per point.
    margin = 48 if pdf else 0
    scale = (image.width() - 2 * margin) / 1200
    if fitted:
        scale = min(scale, (image.height() - 2 * margin) / 800)
        margin = round((image.height() - 800 * scale) / 2)
    y = 32 if second else 0
    region = data[margin + int(scale * (y + 9)) : margin + int(scale * (y + 44))]
    mask = (region[:, :, 0] < 130) & (region[:, :, 3] > 120)
    if not second:
        mask[:, int(0.745 * image.width()) :] = False
    xs = np.nonzero(mask)[1]
    assert xs.size > 5
    return float((xs.min() + xs.max() + 1) / 2 - image.width() / 2)


@pytest.mark.parametrize("mode", [0, 1, 2])
def test_centered_independent_header(qtbot: QtBot, mode: int) -> None:
    s = ProjectSession(fixture(1, FRONT))
    s.rename_project("Test Speaker")
    w = show(qtbot, s)
    wait(qtbot, w)
    d = GraphicsDialog(w)
    d.content.setCurrentIndex(mode)
    for project, version in [(True, False), (False, True), (True, True)]:
        d.identify.setChecked(project)
        d.version_id.setChecked(version)
        for pdf in (False, True):
            d.format.setCurrentText("PDF" if pdf else "PNG")
            d.orientation.setCurrentIndex(int(version))
            d.pixels.setCurrentText("1500 px" if project else "900 px")
            offsets = []
            for brand in [True, False]:
                d.brand.setChecked(brand)
                art = d.composition()
                assert art.title_top == 8
                img = (
                    render(art.encode(True))
                    if pdf
                    else QImage.fromData(art.encode(False))
                )
                offsets.append(center(img, False, pdf, pdf and mode == 1))
                assert (
                    abs(center(art.image(True, pdf), False, False, pdf and mode == 1))
                    < 4
                )
            assert abs(offsets[0] - offsets[1]) < 1 and abs(offsets[0]) < 4
    d.reject()


def test_long_header_and_limits(qtbot: QtBot) -> None:
    s = ProjectSession(fixture(1, FRONT))
    s.rename_project("Project " * 18)
    w = show(qtbot, s)
    wait(qtbot, w)
    d = GraphicsDialog(w)
    d.refresh()
    assert d.composition().title_top > 38
    assert abs(center(d.preview.image, True, False)) < 4
    assert abs(center(render(d.composition().encode(True)), True, True)) < 4
    d.content.setCurrentIndex(2)
    d.pixels.setCurrentText("8192 px")
    art = d.composition()
    art.aspect = 2.4
    with pytest.raises(SizeError, match="60 MP"):
        art.image(True)
    art = d.composition()
    art.aspect = 5000000
    with pytest.raises(SizeError, match="too tall"):
        art.image(True)
    art.aspect = 0.4
    assert art.dimensions(False).width() == 8192
    assert art.image(True).width() <= 1280
    d.reject()


def test_png_entry_and_feedback(qtbot: QtBot) -> None:
    w = show(qtbot, ProjectSession(inventory()))
    d = GraphicsDialog(w)
    d.open()
    d.refresh()
    box = d.pixels
    assert box.currentText() == "1200 px" and box.currentIndex() == 2
    assert [box.itemText(i) for i in range(box.count())] == [f"{i} px" for i in WIDTHS]
    assert len(WIDTHS) == 9
    for i, width in enumerate(WIDTHS):
        box.setCurrentIndex(i)
        d.refresh()
        assert d.composition().dimensions(False).width() == width
    for width in [400, 1350, 2400, 3600]:
        box.editor.setFocus()
        box.editor.selectAll()
        QTest.keyClicks(box.editor, str(width))
        assert not d.export.isEnabled()
        with patch.object(
            QFileDialog, "getSaveFileName", return_value=("", "")
        ) as picker:
            QTest.keyClick(box.editor, Qt.Key.Key_Return)
            picker.assert_not_called()
        assert box.currentText() == f"{width} px" and d.export.isEnabled()
        assert d.composition().dimensions(False).width() == width
        if width <= 1350:
            image = QImage.fromData(d.encode())
            assert image.size() == d.composition().dimensions(False)
    previous = d.preview.image.copy()
    for bad in ("", "0", "399", "8193", "12.5", "-1234", "1" * 200):
        box.setEditText(bad)
        box.confirm()
        assert not d.export.isEnabled() and "8192" in d.info.text()
        assert d.preview.image == previous
    assert parse_width("8192 px") == 8192
    d.reject()
    other = GraphicsDialog(w)
    assert other.pixels.currentText() == "3600 px"
    other.reject()


@pytest.mark.parametrize("close", ["Cancel", "Escape", "window"])
def test_preferences(qtbot: QtBot, close: str) -> None:
    s = ProjectSession(fixture(1, FRONT))
    s.duplicate_version()
    w = show(qtbot, s)
    wait(qtbot, w)
    before = s.project, s.modified, s.history.revision, s.reference, s.comparisons
    d = GraphicsDialog(w)
    d.open()
    assert d.version.currentIndex() == d.active and d.brand.isChecked()
    d.version.setCurrentIndex(0)
    d.pixels.setEditText("1500")
    d.pixels.confirm()
    d.content.setCurrentIndex(1)
    d.diagram.setCurrentText("Impedance")
    d.format.setCurrentText("PDF")
    d.orientation.setCurrentText("Portrait")
    d.paper.setCurrentText("US Letter")
    d.position.setCurrentIndex(3)
    d.appearance.setCurrentText("Current")
    checkboxes = [
        d.legend,
        d.always,
        d.minimum,
        d.maximum,
        d.identify,
        d.version_id,
        d.reference,
        d.comparisons,
        d.brand,
        d.values,
        d.grid,
        d.transparent,
    ]
    for checkbox in checkboxes:
        checkbox.toggle()
    if close == "Cancel":
        next(b for b in d.findChildren(QPushButton) if b.text() == "Cancel").click()
    elif close == "Escape":
        QTest.keyClick(d, Qt.Key.Key_Escape)
    else:
        d.close()
    b = BillDialog(w)
    b.open()
    b.speakers.setValue(4)
    b.group.setCurrentIndex(1)
    b.sort.setCurrentIndex(2)
    b.paper.setCurrentIndex(1)
    b.orientation.setCurrentIndex(1)
    b.format.setCurrentText("CSV")
    b.decimal.setCurrentText("Point")
    b.delimiter.setCurrentText("Tab")
    for field in [b.drivers, b.inactive, b.boxes, b.brand, *b.columns.values()]:
        field.toggle()
    b.close()
    assert before == (
        s.project,
        s.modified,
        s.history.revision,
        s.reference,
        s.comparisons,
    )
    w.apply_theme(DARK)
    new = GraphicsDialog(w)
    assert new.version.currentIndex() == new.active
    assert new.content.currentIndex() == 1 and new.diagram.currentText() == "Impedance"
    assert (
        new.format.currentText() == "PDF"
        and new.orientation.currentText() == "Portrait"
    )
    assert new.paper.currentText() == "US Letter" and new.position.currentIndex() == 3
    assert (
        new.appearance.currentText() == "Current"
        and new.composition().options.theme == DARK
    )
    assert all(field.isChecked() for field in [new.always, new.grid, new.transparent])
    assert not any(
        field.isChecked()
        for field in [
            new.legend,
            new.identify,
            new.minimum,
            new.maximum,
            new.version_id,
            new.reference,
            new.comparisons,
            new.brand,
            new.values,
        ]
    )
    new.format.setCurrentIndex(0)
    assert new.pixels.currentText() == "1500 px"
    new.reset()
    new.reject()
    again = BillDialog(w)
    assert again.speakers.value() == 4 and again.group.currentIndex() == 1
    assert again.sort.currentIndex() == 2 and again.format.currentText() == "CSV"
    assert (
        again.orientation.currentText() == "Landscape"
        and again.paper.currentText() == "US Letter"
    )
    assert (
        again.decimal.currentText() == "Point"
        and again.delimiter.currentText() == "Tab"
    )
    assert (
        again.inactive.isChecked()
        and again.drivers.isChecked()
        and not again.brand.isChecked()
    )
    assert not any(f.isChecked() for f in [again.boxes, *again.columns.values()])
    again.reset()
    again.reject()
    fresh = GraphicsDialog(w)
    assert fresh.brand.isChecked() and fresh.pixels.currentText() == "1200 px"
    assert fresh.minimum.isChecked() and fresh.maximum.isChecked()
    assert fresh.composition().options.theme == LIGHT
    fresh.reject()
    assert BillDialog(w).speakers.value() == 2


def test_directory_and_legacy(qtbot: QtBot, tmp_path: Path) -> None:
    w = show(qtbot, ProjectSession(inventory()))
    store = w.files.settings
    store.setValue("export/graphics/Width", "2400 px")
    store.setValue("export/graphics/LoudspeakerStudio Branding", False)
    store.setValue("export/graphics/Orientation", "Portrait")
    store.setValue("export/graphics/ink", "obsolete")
    store.setValue("export/graphics/minimum", "nonsense")
    store.setValue("export/graphics/Show Impedance Maximum", False)
    store.setValue("export/bill/count", "-12")
    dirs = []
    for i, dialog in enumerate((GraphicsDialog(w), BillDialog(w))):
        dialog.refresh()
        if isinstance(dialog, GraphicsDialog):
            assert (
                dialog.pixels.currentText() == "2400 px"
                and not dialog.brand.isChecked()
            )
            assert (
                dialog.orientation.currentText() == "Portrait"
                and dialog.appearance.currentText() == "Light"
            )
            assert dialog.minimum.isChecked() and not dialog.maximum.isChecked()
            dialog.brand.setChecked(True)
        else:
            assert isinstance(dialog, BillDialog) and dialog.speakers.value() == 2
        directory = tmp_path / str(i)
        directory.mkdir()
        dirs.append(directory)
        with patch.object(
            QFileDialog, "getSaveFileName", return_value=(str(directory / "out"), "")
        ):
            dialog.save()
        assert any(directory.iterdir())
    graphics = GraphicsDialog(w)
    assert graphics.brand.isChecked()
    for d, folder in zip((graphics, BillDialog(w)), dirs, strict=True):
        d.refresh()
        assert Path(d.initial_path()).parent == folder
        store.setValue(d.prefix + "directory", str(folder / "missing"))
        assert d.initial_path() == d.filename.text()
        d.reject()


def test_restart(tmp_path: Path) -> None:
    script = """
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication
from loudspeakerstudio.ui import project_actions
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.graphics_dialog import GraphicsDialog
from loudspeakerstudio.ui.bom_dialog import BillDialog
import sys
app=QApplication([])
project_actions.QSettings=lambda *_:QSettings(sys.argv[1],QSettings.Format.IniFormat)
w=MainWindow()
g,b=GraphicsDialog(w),BillDialog(w)
measured = w.drivers.measurements.impedance.inspection
solved = w.diagrams.impedance.inspection
def choices():
    return (measured.extrema.isChecked(), solved.extrema.isChecked(),
            g.minimum.isChecked(), g.maximum.isChecked())
if sys.argv[2]=="write":
    assert choices() == (True, True, True, True)
    measured.extrema.trigger()
    solved.extrema.trigger()
    g.maximum.toggle()
    g.brand.setChecked(False)
    g.diagram.setCurrentText('Group Delay')
    b.speakers.setValue(4)
    b.brand.setChecked(False)
    g.ratio.setCurrentText("Custom")
    g.height_px.setText("805")
    g.confirm_shape()
    g.format.setCurrentText("PDF")
    g.proportion.setText("5:3")
    g.confirm_shape()
    g.content.setCurrentIndex(1)
    g.ratio.setCurrentText("16:9")
    w.diagrams.horizontal.plot_legend.show_action.trigger()
    w.diagrams.impedance.plot_legend.hide_action.trigger()
elif sys.argv[2]=="read":
    assert choices() == (False, False, True, False)
    assert not b.brand.isChecked() and g.ratio.currentText()=="16:9"
    g.content.setCurrentIndex(0)
    assert g.ratio.currentText()=="Custom"
    assert g.height_px.text()=="805" and g.proportion.text()=="5:3"
    assert w.diagrams.horizontal.plot_legend.mode=="show"
    assert w.diagrams.impedance.plot_legend.mode=="hide"
    assert not g.brand.isChecked() and b.speakers.value()==4
    assert g.diagram.currentText()=="Group Delay"
    w.drivers.measurements.impedance.reset()
    assert choices() == (True, False, True, False)
    w.diagrams.impedance.reset()
    assert choices() == (True, True, True, False)
    g.reset()
    assert choices() == (True, True, True, True)
else:
    assert choices() == (True, True, True, True)
g.reject()
b.reject()
w.files.settings.sync()
w.close()
"""
    for mode in ("write", "read", "after-reset"):
        subprocess.run(
            [
                sys.executable,
                "-W",
                "error",
                "-c",
                script,
                str(tmp_path / "local.ini"),
                mode,
            ],
            check=True,
            env={**os.environ, "QT_QPA_PLATFORM": "offscreen"},
            timeout=40,
        )


def test_popup_placement(qtbot: QtBot) -> None:
    screen = QRect(-1800, -120, 1400, 800)
    for y, up, h in ((0, False, 250), (580, True, 300), (200, False, 1800)):
        control = QRect(-540, y, 170, 28)
        menu = popup_rect(control, screen, 400, h)
        assert screen.contains(menu) and (menu.bottom() < control.top()) == up
    w = show(qtbot, ProjectSession(inventory()))
    d = GraphicsDialog(w)
    d.open()
    for box in (d.content, d.pixels):
        assert isinstance(box, Dropdown)
        for index in (0, box.count() // 2, box.count() - 1):
            box.setCurrentIndex(index)
            QApplication.processEvents()
            box.showPopup()
            qtbot.waitUntil(box.view().isVisible)
            popup = box.view().window()
            rect = QRect(box.mapToGlobal(box.rect().topLeft()), box.size())
            if (
                box.screen().availableGeometry().bottom() - rect.bottom()
                >= popup.height()
            ):
                assert popup.y() == rect.bottom() + 1
            assert box.view().currentIndex().row() == index
            QTest.keyClick(box.view(), Qt.Key.Key_Home)
            QTest.keyClick(box.view(), Qt.Key.Key_Escape)
            assert box.currentIndex() == index
        d.content.setCurrentIndex(0)
        d.refresh()
    d.reject()


def test_confirm_width_on_focus_loss_and_wheel(qtbot: QtBot) -> None:
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QWheelEvent

    w = show(qtbot, ProjectSession(inventory()))
    d = GraphicsDialog(w)
    d.open()
    d.refresh()
    box = d.pixels
    box.setFocus()
    QApplication.processEvents()
    box.editor.selectAll()
    QTest.keyClicks(box.editor, "4096")
    assert not d.export.isEnabled()
    d.appearance.setFocus()
    QApplication.processEvents()
    assert box.currentText() == "4096 px" and d.export.isEnabled()
    point = box.rect().center()
    motion = QWheelEvent(
        point,
        box.mapToGlobal(point),
        QPoint(),
        QPoint(0, -120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(box, motion)
    assert not motion.isAccepted()
    assert box.currentText() == "4096 px"
    d.format.setCurrentText("PDF")
    d.refresh()
    d.format.setCurrentText("PNG")
    d.refresh()
    assert d.composition().dimensions(False).width() == 4096
    d.close()
    assert GraphicsDialog(w).pixels.currentText() == "4096 px"
