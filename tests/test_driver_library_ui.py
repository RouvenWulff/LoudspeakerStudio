"""Exercise native catalog controls with isolated SQLite and project settings."""

from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox
from pytestqt.qtbot import QtBot
from test_measurement_management import SAMPLE
from test_wiring import routed_network

from loudspeakerstudio import models as m
from loudspeakerstudio.application import simulation
from loudspeakerstudio.application.measurement_import import ImportPlan
from loudspeakerstudio.application.measurement_target import Group
from loudspeakerstudio.models.specifications import MeasurementDetails, Setup, Source
from loudspeakerstudio.persistence.library import Library
from loudspeakerstudio.simulation import solve_network
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.driver_images import (
    ICONS,
    decode_photo,
    load_photo,
    picture,
    thumbnail,
)
from loudspeakerstudio.ui.export_output import png
from loudspeakerstudio.ui.library import DriverLibrary
from loudspeakerstudio.ui.main_window import MainWindow


def photo(color: int) -> bytes:
    image = QImage(200, 100, QImage.Format.Format_RGB32)
    image.fill(color)
    return png(image)


@pytest.mark.parametrize("theme", [LIGHT, DARK])
@pytest.mark.parametrize("ratio", [1.0, 1.5, 2.0])
def test_assets_and_rasters(
    qtbot: QtBot, theme: Theme, ratio: float, tmp_path: Path
) -> None:
    assert len(ICONS) == 9
    for name, file in ICONS.items():
        assert file.name == (name.replace(" ", "-") or "Unclassified") + ".svg"
        item = picture(name, None, 48, ratio)
        assert item.width() == round(48 * ratio)
        assert item.devicePixelRatioF() == ratio
        assert (
            item.toImage().pixelColor(item.width() // 2, item.height() // 2).alpha() > 0
        )
    empty = picture(None, None, 48, ratio).toImage()
    assert picture("Unknown", b"bad", 48, ratio).toImage() == empty
    path = tmp_path / "user.png"
    path.write_bytes(photo(0xFF1122))
    original = load_photo(path)
    path.unlink()
    image = decode_photo(thumbnail(original), 96)
    assert image.width() == 96 and image.height() == 48
    with pytest.raises(ValueError):
        decode_photo(ICONS["Woofer"].read_bytes(), 100)
    with pytest.raises(ValueError):
        decode_photo(bytes(8 * 1024**2 + 1), 100)
    c = DriverLibrary(Library(tmp_path / "local.db", thumbnail), theme)
    qtbot.addWidget(c)
    c.resize(820, 600)
    c.show()
    assert c.list.count() == 0 and c.empty.isVisible() and not c.add.isVisible()
    c.buttons["new"].click()
    assert c.tabs.currentIndex() == 0
    for name in ICONS:
        c.form.category.setCurrentText(name or "Unclassified")
        assert not c.image.icon().isNull()
    assert not c.grab().isNull()


def test_create_edit_filter_restart_and_photograph(
    qtbot: QtBot, tmp_path: Path
) -> None:
    path = tmp_path / "ui.db"
    db = Library(path, thumbnail)
    c = DriverLibrary(db, DARK)
    qtbot.addWidget(c)
    c.resize(1100, 760)
    c.show()
    c.create_driver()
    for key, text in [
        ("manufacturer", "Studio"),
        ("model", "Lab"),
        ("fs_hz", "24,8"),
        ("xmax_m", "0"),
        ("nominal_ohm", "8"),
        ("displacement_m3", "0.8"),
        ("depth_m", "80"),
    ]:
        line = c.form.lines[key]
        line.setFocus()
        QTest.keyClicks(line, text)
    c.form.category.setCurrentText("Woofer")
    assert c.form.lines["remarks"].isVisible()
    assert not c.form.notes.isVisible()
    c.form.photo = photo(0xFFAA00)
    c.form._image()
    c.form.category.setCurrentText("Midwoofer")
    assert c.save() and c.entry and c.entry.thumbnail
    assert c.draft.specifications.photo == photo(0xFFAA00)
    assert c.draft.specifications.depth_m == 0.08
    assert c.draft.thiele_small and c.draft.thiele_small.fs_hz == 24.8
    assert c.draft.thiele_small.xmax_m == 0
    assert c.draft.specifications.displacement_m3 == 0.0008
    assert "holes" not in c.form.lines
    c.form.photo = photo(0x11BB22)
    c.form._image()
    assert c.save()
    c.duplicate()
    assert c.list.count() == 2
    c.form.remove.click()
    assert c.save() and c.draft.specifications.photo is None
    c.form.lines["diameter_m"].setText("-1.2")
    with patch.object(c, "_error") as warning:
        assert not c.save()
        warning.assert_called_once()
    c.discard()
    c.search.setText("uDIo la")
    assert c.list.count() == 2
    c.search.setText("absent")
    assert c.list.count() == 0
    c.search.clear()
    c.category.setCurrentText("Midwoofer")
    c.brand.setCurrentText("Studio")
    c.search.setText("Lab")
    QTest.keyClicks(c.form.lines["remarks"], "Updated")
    assert c.dirty and c.save()
    assert c.brand.currentText() == "Studio" and c.search.text() == "Lab"
    assert c.category.currentText() == "Midwoofer"
    assert c.list.count() == 2
    with patch.object(
        QMessageBox, "question", return_value=QMessageBox.StandardButton.Cancel
    ):
        c.delete()
        assert c.list.count() == 2
    with patch.object(
        QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes
    ):
        c.delete()
    assert len(Library(path).entries()) == 1


def test_keyboard_draft_navigation(qtbot: QtBot, tmp_path: Path) -> None:
    db = Library(tmp_path / "draft.db", thumbnail)
    for model in ("A", "B"):
        db.save(m.DriverDefinition(model=model, classification="Woofer"))
    c = DriverLibrary(db, LIGHT)
    qtbot.addWidget(c)
    c.show()
    c.edit()
    c.form.category.setCurrentText("Tweeter")
    preview = c.list.currentIndex().data(Qt.ItemDataRole.DecorationRole)
    assert not preview.isNull() and preview.cacheKey() == c.image.icon().cacheKey()
    c.form.photo = photo(0xFFAA00)
    c.form._image()
    assert (
        c.list.currentIndex().data(Qt.ItemDataRole.DecorationRole).cacheKey()
        != preview.cacheKey()
    )
    c.form.remove.click()
    assert (
        c.list.currentIndex().data(Qt.ItemDataRole.DecorationRole).cacheKey()
        == c.image.icon().cacheKey()
    )
    c.list.setFocus()
    for choice in (QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Save):
        with patch.object(QMessageBox, "question", return_value=choice):
            QTest.keyClick(c.list, Qt.Key.Key_Down)
        if choice == QMessageBox.StandardButton.Cancel:
            assert c.dirty and c.list.currentRow() == 0
            assert c.form.category.currentText() == "Tweeter"
    assert not c.dirty and c.draft.model == "B"
    QTest.keyClick(c.list, Qt.Key.Key_Up)
    assert c.draft.model == "A" and c.draft.classification == "Tweeter"
    assert c.list.currentIndex().data(Qt.ItemDataRole.DecorationRole) is None


def test_local_measurement_session(qtbot: QtBot, tmp_path: Path) -> None:
    db = Library(tmp_path / "db")
    db.save(m.DriverDefinition())
    c = DriverLibrary(db, DARK)
    qtbot.addWidget(c)
    c.show()
    assert c.measurements.isVisible()
    assert c.form.details.isVisible()
    c.form.setups[0].setCurrentText(Setup.ENCLOSURE)
    c.form.sources[0].setCurrentText(Source.TRACED)
    c.form.lines["horizontalx_m"].setText("12")
    c.measurements.tabs.setCurrentIndex(2)
    c.form.setups[2].setCurrentText(Setup.FREE)
    c.measurements.tabs.setCurrentIndex(0)
    target = c.measurements.pages[0].target
    assert target
    file = tmp_path / "test_0.frd"
    file.write_bytes(SAMPLE)
    plan = ImportPlan(target, Group.HORIZONTAL, [file])
    plan.set_angle(0, "0")
    c.measurements.session.import_measurements(plan)
    c.measurements._refresh(target)
    assert c.dirty and c.save()
    (entry,) = db.entries()
    d = db.load(entry)
    assert d.specifications.horizontal == MeasurementDetails(
        setup=Setup.ENCLOSURE, source=Source.TRACED, x_m=0.012
    )
    assert d.specifications.impedance.setup == Setup.FREE
    assert d.specifications.vertical == MeasurementDetails()
    rec = d.acoustic_measurements[0]
    assert (
        rec.metadata and rec.metadata.origin and rec.metadata.origin.content == SAMPLE
    )
    assert rec.metadata.distance_m is None
    page = c.measurements.pages[0]
    c.measurements._menu(page)
    remove = next(
        a for a in page.menu.actions() if a.text() == "Remove All Measurements"
    )
    with patch.object(QMessageBox, "exec", return_value=QMessageBox.StandardButton.Yes):
        remove.trigger()
    assert c.dirty and not c.draft.acoustic_measurements
    assert not list(c.measurements.response.samples())
    assert c.save() and file.read_bytes() == SAMPLE
    assert not db.load(db.entries()[0]).acoustic_measurements


def test_navigation_and_independence(qtbot: QtBot, tmp_path: Path) -> None:
    s, _ = routed_network(2)
    path = tmp_path / "catalog.db"
    w = MainWindow(s, library_path=path)
    qtbot.addWidget(w, before_close_func=lambda _: s.new_project())
    w.resize(w.minimumSize())
    w.show()
    w.drivers_button.click()
    QApplication.processEvents()
    assert not path.exists()
    uid = s.project.drivers[0].driver_id
    s.edit_driver_field(uid, "level_adjustment_db", "4")
    before = s.project
    with patch.object(simulation, "solve_network", wraps=solve_network) as solve:
        w.drivers.to_library.click()
        c = w.library
        assert c and c.list.count() == 1
        c.search.setText("d")
        c.search.clear()
        c.tabs.setCurrentIndex(1)
        w.driver_tabs.setCurrentIndex(0)
        w.drivers.from_library.click()
        assert w.pages.currentWidget() is c and c.tabs.currentIndex() == 1
        solve.assert_not_called()
    assert s.project is before and s.modified
    c.form.category.setCurrentText("Tweeter")
    with patch.object(
        QMessageBox, "question", return_value=QMessageBox.StandardButton.Cancel
    ):
        w.workspace.click()
    assert w.pages.currentWidget() is c and c.dirty
    with patch.object(
        QInputDialog, "getItem", return_value=("Add an independent project copy", True)
    ):
        c.add.click()
    assert w.pages.currentWidget() is w.drivers
    copied = s.project.drivers[-1]
    assert copied.settings == m.DriverSimulationSettings()
    assert copied.definition.classification == "Tweeter"
    assert s.project.get_driver(uid).definition.classification != "Tweeter"
    assert w.drivers.editor.driver_id == copied.driver_id
    s.undo()
    assert s.project == before
    s.redo()
    assert s.project.get_driver(copied.driver_id) == copied
    assert c.entry
    c.store.delete(c.entry)
    assert s.project.get_driver(copied.driver_id) == copied


def test_comparison_original_samples(qtbot: QtBot, tmp_path: Path) -> None:
    db = Library(tmp_path / "compare.db")
    s, _ = routed_network(2)
    for i, original in enumerate(s.project.drivers):
        db.save(
            replace(original.definition, definition_id=uuid4(), model=f"Driver {i}")
        )
    c = DriverLibrary(db, LIGHT)
    qtbot.addWidget(c)
    c.show()
    c.tabs.setCurrentIndex(2)
    cmp = c.compare
    assert len(cmp.pair) == 2
    assert cmp.angle.count() > 0
    for plot in (cmp.response, cmp.impedance):
        keys = list(plot.inspection_keys())
        assert len(keys) == 2 and keys[0][1] != keys[1][1]
        assert [x[0] for x in keys] == ["A · Driver 0", "B · Driver 1"]
        for i, (hz, data, phase) in enumerate(plot.samples()):
            d = cmp.pair[i]
            if plot is cmp.response:
                a = next(
                    m
                    for m in d.acoustic_measurements
                    if (m.plane, m.angle_deg) == cmp.axes[0]
                )
                assert (a.frequency_hz == hz).all() and (a.spl_db == data).all()
            else:
                z = d.impedance_measurement
                assert (
                    z
                    and (z.frequency_hz == hz).all()
                    and (z.magnitude_ohm == data).all()
                )
    cell = cmp.table.item(0, 1)
    assert cell and cell.text() == "—"
    assert not cmp.grab().isNull()
