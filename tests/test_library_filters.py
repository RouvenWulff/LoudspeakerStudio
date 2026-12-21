"""Regression coverage for independent list, editor and shared column state."""

from dataclasses import asdict, replace
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QPoint, QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QMessageBox, QPushButton
from pytestqt.qtbot import QtBot
from test_datasheets import sample_pdf
from test_driver_library_ui import photo
from test_library_layout import sample

from loudspeakerstudio.application import simulation
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import Project, ProjectDriver
from loudspeakerstudio.models.specifications import MeasurementDetails, Setup, Source
from loudspeakerstudio.persistence.datasheets import Datasheet
from loudspeakerstudio.persistence.library import DRIVER, Library
from loudspeakerstudio.ui.appearance import LIGHT
from loudspeakerstudio.ui.driver_measurements import DriverMeasurements
from loudspeakerstudio.ui.library import DriverLibrary
from loudspeakerstudio.ui.main_window import MainWindow


def collection(tmp_path: Path) -> Library:
    db = Library(tmp_path / "local.db")
    for brand, model, category in (
        ("Aster", "One", "Woofer"),
        ("Aster", "Two", "Tweeter"),
        ("Brook", "Three", "Tweeter"),
    ):
        db.save(
            replace(sample(model), manufacturer=brand, classification=category),
            pdf=Datasheet(model + ".pdf", sample_pdf()),
        )
    return db


def test_permanent_details_preserve_legacy_metadata(
    qtbot: QtBot, tmp_path: Path
) -> None:
    d = sample("Studio")
    legacy = MeasurementDetails(
        source=Source.TRACED,
        setup=Setup.STANDARD,
        axis="Reference",
        notes="Keep",
        distance_m=2,
        width_m=0.34,
        x_m=0,
    )
    db = Library(tmp_path / "original.db")
    spec = replace(
        d.specifications, horizontal=legacy, vertical=legacy, impedance=legacy
    )
    db.save(replace(d, specifications=spec))
    c = DriverLibrary(db, LIGHT)
    qtbot.addWidget(c)
    c.resize(1440, 900)
    c.show()
    f = c.form
    assert f.lines["remarks"].isVisible()
    assert not f.details.findChildren(QPushButton)
    captions = {label.text(): label for label in f.details.findChildren(QLabel)}
    heading = captions["Measurement Details"]
    assert heading.objectName() == "driverSection" and heading.isVisible()
    assert "Source notes" not in captions and "Mic / axis" not in captions
    assert not any(key.endswith(("axis", "notes")) for key in f.lines)
    assert not f.lines["horizontalwidth_m"].isVisible()
    f.setups[0].setCurrentText(Setup.CUSTOM.value)
    width = f.lines["horizontalwidth_m"]
    assert width.isVisible() and width.text() == "340"
    width.selectAll()
    QTest.keyClicks(width, "425")
    f.setups[0].setCurrentText(Setup.STANDARD.value)
    assert not width.isVisible() and f.lines["horizontaldistance_m"].isVisible()
    c.measurements.tabs.setCurrentIndex(1)
    assert heading.isVisible() and f.lines["verticaldistance_m"].isVisible()
    assert not f.lines["verticalx_m"].isVisible()
    c.measurements.tabs.setCurrentIndex(2)
    assert heading.isVisible() and f.setups[2].isVisible() and f.sources[2].isVisible()
    assert not any(
        label.isVisible()
        for label in f.details.findChildren(QLabel)
        if label.text() in ("Distance", "Baffle width", "Driver X")
    )
    c.measurements.tabs.setCurrentIndex(0)
    f.setups[0].setCurrentText(Setup.CUSTOM.value)
    assert width.isVisible() and width.text() == "425"
    f.setups[0].setCurrentText(Setup.STANDARD.value)
    QTest.keyClicks(f.lines["remarks"], "Personal")
    assert c.save() and c.entry
    expected = replace(
        spec, horizontal=replace(legacy, width_m=0.425), remarks="Personal"
    )
    assert db.load(c.entry).specifications == expected
    path = tmp_path / "test.lssd"
    db.export(path, c.entry)
    other = Library(tmp_path / "copy.db")
    other.import_file(path, DRIVER)
    assert other.load(other.entries()[0]).specifications == expected


def test_filter_keeps_draft_focus_and_comparison(qtbot: QtBot, tmp_path: Path) -> None:
    db = collection(tmp_path)
    w = MainWindow(library_path=db.path)
    qtbot.addWidget(w)
    w.resize(1440, 900)
    w.show()
    w.driver_tabs.setCurrentIndex(1)
    c = w.library
    assert c and c.entry
    original = c.entry
    QTest.keyClicks(c.form.lines["remarks"], "Draft")
    c.form.photo = photo(0x224466)
    c.form._image()
    pdf = Datasheet("draft.pdf", sample_pdf(8))
    c.form.sources_panel.change = pdf
    c.form.sources[0].setCurrentText(Source.TRACED.value)
    c.measurements.tabs.setCurrentIndex(2)
    c.tabs.setCurrentWidget(c.compare)
    c.compare.angle.setCurrentIndex(1)
    choice = c.compare.other.selected
    draft = c.form.read(c.draft)
    session = c.measurements.session
    w.activateWindow()
    c.search.setFocus()
    qtbot.waitUntil(c.search.hasFocus)
    sizes = c.sizes()
    with (
        patch.object(db, "load", side_effect=AssertionError),
        patch.object(db, "entries", side_effect=AssertionError),
        patch.object(db, "attachment", side_effect=AssertionError),
        patch.object(c.measurements, "show_driver", side_effect=AssertionError),
        patch.object(c.compare, "_draw", side_effect=AssertionError),
        patch.object(simulation, "solve_network", side_effect=AssertionError),
    ):
        for _ in range(3):
            QTest.keyClicks(c.search, "Aster")
            assert c.list.count() == 2 and c.list.currentRow() == 0
            QTest.keyClicks(c.search, " Two")
            assert c.list.count() == 1 and c.list.currentRow() == -1
            QTest.keyClicks(c.search, "x")
            assert not c.list.count() and c.no_matches.isVisible()
            assert c.no_matches.text() == "No drivers found."
            assert c.no_matches.parentWidget() is c.list.viewport()
            assert not any(
                b.text() in ("Clear search", "Reset filters")
                for b in c.findChildren(QPushButton)
            )
            assert c.search.hasFocus() and c.search.text() == "Aster Twox"
            QTest.keyClick(c.search, Qt.Key.Key_Backspace)
            assert (
                c.search.hasFocus()
                and c.search.text() == "Aster Two"
                and c.list.count() == 1
            )
            c.search.selectAll()
            QTest.keyClick(c.search, Qt.Key.Key_Backspace)
            assert c.search.hasFocus() and c.list.count() == 3
            icon = c.list.currentIndex().data(Qt.ItemDataRole.DecorationRole)
            assert c.list.currentRow() == 0 and not icon.isNull()
        c.brand.setCurrentText("Brook")
        c.category.setCurrentText("Woofer")
        assert c.no_matches.isVisible()
        c.order.setCurrentIndex(1)
        assert c.compare.isVisible() and c.compare.other.selected == choice
        assert c.compare.angle.currentIndex() == 1 and c.sizes() == sizes
        assert c.entry == original and c.dirty and c.form.read(c.draft) == draft
        assert c.form.sources_panel.change is pdf and c.measurements.session is session
        c.tabs.setCurrentIndex(0)
        assert (
            c.measurements.tabs.currentIndex() == 2
            and c.measurements.response.isVisible()
        )
        assert (
            c.form.lines["model"].isEnabled()
            and c.form.lines["remarks"].text() == "Draft"
        )
        c.category.setCurrentIndex(0)
        assert c.list.count() == 1 and c.list.currentRow() == -1
    with patch.object(
        QMessageBox, "question", return_value=QMessageBox.StandardButton.Cancel
    ):
        c.list.setCurrentRow(0)
    assert c.entry == original and c.list.currentRow() == -1 and c.dirty
    with patch.object(
        QMessageBox, "question", return_value=QMessageBox.StandardButton.Save
    ):
        c.list.setCurrentRow(0)
    assert c.entry and c.entry.model == "Three" and not c.dirty
    saved = next(e for e in db.entries() if e.id == original.id)
    # Measurement models use identity equality. Compare every stored sample byte.
    assert asdict(db.load(saved)) == asdict(draft) and db.attachment(saved) == pdf
    assert not w.session.modified


def test_hidden_action_targets_and_genuine_empty(qtbot: QtBot, tmp_path: Path) -> None:
    db = Library(tmp_path / "local.db")
    c = DriverLibrary(db, LIGHT, project_available=True)
    qtbot.addWidget(c)
    c.show()
    c.search.setText("absent")
    assert c.empty.isVisible() and not c.no_matches.isVisible()
    c.search.clear()
    c.append(sample("One"))
    c.append(sample("Two"))
    original = c.entry
    assert original
    c.search.setText("One")
    assert (
        c.list.count() == 1
        and c.list.currentRow() == -1
        and not c.no_matches.isVisible()
    )
    assert c.entry == original and c.form.general.isVisible()
    c.form.general.verticalScrollBar().setValue(120)
    top = c.form.general.verticalScrollBar().value()
    c.search.setText("absent")
    assert c.no_matches.isVisible() and c.form.general.isVisible()
    assert c.form.general.verticalScrollBar().value() == top
    c.search.setText("One")
    for action in ("duplicate", "delete"):
        assert not c.buttons[action].isEnabled()
    with patch.object(QMessageBox, "question", side_effect=AssertionError):
        c.duplicate()
        c.delete()
    assert len(db.entries()) == 2
    QTest.keyClicks(c.form.lines["remarks"], "Draft")
    c.discard()
    assert c.entry == original and c.list.currentRow() == -1
    QTest.keyClicks(c.form.lines["remarks"], "Save this")
    c.save_button.click()
    assert c.entry and c.entry.id == original.id and c.search.text() == "One"
    assert c.list.currentRow() == -1 and c.draft.specifications.remarks == "Save this"
    with qtbot.waitSignal(c.requested) as sent:
        c.add.click()
    assert sent.args == [c.draft]
    c.search.clear()
    assert c.list.currentIndex().data(Qt.ItemDataRole.UserRole) == c.entry
    c.buttons["duplicate"].click()
    assert c.entry and c.entry.id != original.id and c.entry.model == "Two"
    with patch.object(
        QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes
    ):
        c.buttons["delete"].click()
    assert len(db.entries()) == 2 and original.id in {e.id for e in db.entries()}


def test_shared_widths_and_restart(qtbot: QtBot, tmp_path: Path) -> None:
    db = collection(tmp_path)
    path = str(tmp_path / "sizes.ini")

    def open_window() -> MainWindow:
        window = MainWindow(
            settings=QSettings(path, QSettings.Format.IniFormat), library_path=db.path
        )
        qtbot.addWidget(window)
        window.resize(1440, 900)
        window.show()
        QApplication.processEvents()
        return window

    w = open_window()
    p = w.drivers
    initial = p.sizes()
    assert initial[0] == 286 and sum(initial) == 1428
    assert 543 <= initial[1] <= 1428 - 286 - 410
    settings = w.files.settings
    key = "workspace/drivers"
    assert not settings.contains(key)
    p.moveSplitter(330, 1)
    p.moveSplitter(865, 2)
    custom = p.sizes()
    assert custom != initial
    w.driver_tabs.setCurrentIndex(1)
    c = w.library
    assert c

    def widths() -> list[int]:
        return [c.sizes()[0], *c.detail.columns.sizes()]

    assert widths() == custom
    c.moveSplitter(370, 1)
    c.detail.columns.moveSplitter(480, 1)
    changed = widths()
    assert changed != custom and settings.value(key) == " ".join(map(str, changed))
    with patch.object(settings, "setValue", wraps=settings.setValue) as write:
        for _ in range(2):
            c.tabs.setCurrentWidget(c.compare)
            assert c.sizes()[0] == changed[0]
            c.tabs.setCurrentIndex(0)
            assert widths() == changed
            w.driver_tabs.setCurrentIndex(0)
            assert p.sizes() == changed
            w.driver_tabs.setCurrentIndex(1)
            assert widths() == changed
        w.resize(820, 600)
        QApplication.processEvents()
        assert c.detail.compact
        left = c.sizes()[0]
        c.tabs.setCurrentWidget(c.compare)
        assert c.sizes()[0] == left
        c.tabs.setCurrentIndex(0)
        assert c.sizes()[0] == left and c.detail.compact
        c.detail.columns.moveSplitter(390, 1)
        c.moveSplitter(250, 1)
        w.resize(1920, 1080)
        QApplication.processEvents()
        assert not c.detail.compact
        larger = widths()
        assert larger != changed
        w.driver_tabs.setCurrentIndex(0)
        assert p.sizes() == larger
        assert not any(call.args[0] == key for call in write.call_args_list)
    assert not w.session.modified
    settings.sync()
    w.close()
    again = open_window()
    assert again.drivers.sizes() == changed
    again.driver_tabs.setCurrentIndex(1)
    assert again.library
    assert [again.library.sizes()[0], *again.library.detail.columns.sizes()] == changed
    again._reset_layout()
    assert not again.files.settings.contains(key)
    again.driver_tabs.setCurrentIndex(0)
    assert again.drivers.sizes() == initial and not again.session.modified


def test_shared_measurement_geometry(qtbot: QtBot, tmp_path: Path) -> None:
    db = collection(tmp_path)
    driver = ProjectDriver(name="Test", definition=db.load(db.entries()[0]))
    project = Project(drivers=(driver,))
    path = str(tmp_path / "plots.ini")

    def open_window() -> MainWindow:
        window = MainWindow(
            ProjectSession(project),
            settings=QSettings(path, QSettings.Format.IniFormat),
            library_path=db.path,
        )
        qtbot.addWidget(window)
        window.resize(1440, 900)
        window.show()
        window.drivers_button.click()
        QApplication.processEvents()
        return window

    def geometry(area: DriverMeasurements) -> list[tuple[int, int]]:
        QApplication.processEvents()
        return [
            (widget.mapTo(area.window(), QPoint()).y(), widget.height())
            for widget in (
                area.response,
                area.response.plot,
                area.impedance,
                area.impedance.plot,
                area.splitter.handle(1),
            )
        ]

    w = open_window()
    p = w.drivers.measurements
    assert list(p.response.samples()) and list(p.impedance.samples())
    original = geometry(p)
    assert p.splitter.sizes()[0] == round(0.7 * sum(p.splitter.sizes()))
    w.driver_tabs.setCurrentIndex(1)
    c = w.library
    assert c
    m = c.measurements
    assert list(m.response.samples()) and list(m.impedance.samples())
    assert geometry(m) == original
    key = "workspace/measurements"
    for idx in (1, 2, 0):
        m.tabs.setCurrentIndex(idx)
        assert geometry(m) == original
    for setup in (Setup.STANDARD, Setup.UNKNOWN, Setup.CUSTOM):
        c.form.setups[0].setCurrentText(setup.value)
        assert geometry(m) == original
    lower = c.measurement_scroll
    lower.verticalScrollBar().setValue(lower.verticalScrollBar().maximum())
    assert (
        geometry(m) == original
        and c.form.details.visibleRegion().boundingRect().height() > 0
    )
    assert c.form.lines["horizontalx_m"].visibleRegion().boundingRect().height() > 0
    c.discard()
    c.tabs.setCurrentWidget(c.compare)
    c.compare.splitter.moveSplitter(300, 1)
    c.tabs.setCurrentIndex(0)
    assert geometry(m) == original and not w.files.settings.contains(key)
    w.driver_tabs.setCurrentIndex(0)
    p.splitter.moveSplitter(415, 1)
    moved = geometry(p)
    assert moved != original
    w.driver_tabs.setCurrentIndex(1)
    assert geometry(m) == moved
    m.splitter.moveSplitter(475, 1)
    saved = geometry(m)
    assert saved != moved
    before = w.files.settings.value(key)
    assert before == " ".join(map(str, m.splitter.sizes()))
    w.driver_tabs.setCurrentIndex(0)
    assert geometry(p) == saved
    for width, height in ((1920, 1080), (820, 600), (1440, 900)):
        w.resize(width, height)
        reference = geometry(p)
        w.driver_tabs.setCurrentIndex(1)
        QApplication.processEvents()
        if c.detail.compact:
            scroll = c.detail.verticalScrollBar()
            scroll.setValue(scroll.maximum())
        assert geometry(m) == reference
        assert min(m.response.plot.height(), m.impedance.plot.height()) >= 90
        w.driver_tabs.setCurrentIndex(0)
        assert w.files.settings.value(key) == before
    assert not w.session.modified and w.session.project is project
    w.files.settings.sync()
    w.close()
    again = open_window()
    assert geometry(again.drivers.measurements) == saved
    again.driver_tabs.setCurrentIndex(1)
    assert again.library and geometry(again.library.measurements) == saved
    again._reset_layout()
    assert geometry(again.library.measurements) == original
    assert not again.files.settings.contains(key)
    again.driver_tabs.setCurrentIndex(0)
    assert geometry(again.drivers.measurements) == original
