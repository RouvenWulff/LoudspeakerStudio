"""Cross-view navigation and measurement behavior in the personal Library."""

from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox
from pytestqt.qtbot import QtBot
from test_wiring import routed_network

from loudspeakerstudio.models import (
    AcousticMeasurement,
    DriverDefinition,
    MeasurementPlane,
)
from loudspeakerstudio.models.specifications import (
    MeasurementDetails,
    Setup,
    Source,
    Specifications,
)
from loudspeakerstudio.persistence.library import Library
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.driver_drawing import Drawing
from loudspeakerstudio.ui.library import DriverLibrary
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.measurement_info import Provenance


def test_driver_tabs(qtbot: QtBot, tmp_path: Path) -> None:
    db = Library(tmp_path / "test.db")
    for i in range(3):
        db.save(DriverDefinition(model=f"Test {i}"))
    w = MainWindow(library_path=db.path)
    qtbot.addWidget(w, before_close_func=lambda _: w.session.new_project())
    w.resize(820, 600)
    w.show()
    tabs = w.driver_tabs
    assert tabs.isVisible() and not w.session.path
    assert [tabs.tabText(i) for i in range(2)] == ["Project Drivers", "Driver Library"]
    tabs.setCurrentIndex(1)
    c = w.library
    assert c and c.isVisible() and not w.session.modified
    c.search.setText("test")
    c.list.setCurrentRow(2)
    c.edit()
    QApplication.processEvents()
    bar = c.form.general.verticalScrollBar()
    bar.setValue(bar.maximum())
    value = bar.value()
    old = c.entry
    tabs.setCurrentIndex(0)
    assert w.drivers.isVisible() and w.drivers.count() == 3
    w.drivers.from_library.click()
    assert tabs.currentIndex() == 1 and w.library is c
    assert c.entry == old and c.search.text() == "test"
    assert c.tabs.currentIndex() == 0 and bar.value() == value > 0
    QTest.keyClicks(c.form.lines["remarks"], "Draft")
    with patch.object(
        QMessageBox, "question", return_value=QMessageBox.StandardButton.Cancel
    ):
        tabs.setCurrentIndex(0)
    assert tabs.currentIndex() == 1 and c.isVisible() and c.dirty
    assert c.form.lines["remarks"].text() == "Draft"
    assert old and not db.load(old).specifications.remarks
    with patch.object(
        QMessageBox, "question", return_value=QMessageBox.StandardButton.Cancel
    ) as prompt:
        assert not w.close()
        prompt.assert_called_once()
    assert w.isVisible() and c.dirty and c.form.lines["remarks"].text() == "Draft"
    with (
        patch.object(
            QMessageBox, "question", return_value=QMessageBox.StandardButton.Discard
        ) as prompt,
        patch.object(QMessageBox, "exec", side_effect=AssertionError),
    ):
        tabs.setCurrentIndex(0)
        prompt.assert_called_once()
    assert w.drivers.isVisible() and not w.session.modified
    tabs.setCurrentIndex(1)
    w.workspace.click()
    assert not tabs.isVisible()
    w.drivers_button.click()
    assert w.pages.currentWidget() is c and not c.dirty


@pytest.mark.parametrize("theme", [LIGHT, DARK])
def test_both_diagrams_and_dimensions(
    qtbot: QtBot, tmp_path: Path, theme: Theme
) -> None:
    db = Library(tmp_path / "test.db")
    d = routed_network(2)[0].project.drivers[0].definition
    a = d.acoustic_measurements[0]
    v = AcousticMeasurement(
        a.frequency_hz, a.spl_db, angle_deg=0, plane=MeasurementPlane.VERTICAL
    )
    spec = Specifications(
        diameter_m=0.2,
        cutout_m=0.17,
        depth_m=0.09,
        flange_m=0.007,
        horizontal=MeasurementDetails(setup=Setup.CUSTOM, distance_m=1, axis="Left"),
        vertical=MeasurementDetails(source=Source.OWN, axis="Above"),
        impedance=MeasurementDetails(setup=Setup.FREE, source=Source.MAKER),
    )
    db.save(replace(d, specifications=spec, acoustic_measurements=(a, v)))
    c = DriverLibrary(db, theme)
    qtbot.addWidget(c)
    c.show()
    m = c.measurements
    assert m.response.isVisible() and m.impedance.isVisible()
    assert not m.findChildren(Provenance)
    plots = m.splitter.widget(0)
    assert plots
    layout = plots.layout()
    assert layout and layout.count() == 2
    assert layout.indexOf(m.response) == 0 and layout.indexOf(m.impedance) == 1
    assert c.form.lines["horizontaldistance_m"].text() == "1"
    assert c.form.read(c.draft).specifications.horizontal.axis == "Left"
    assert c.form.details.isVisible()
    for i in (0, 1, 2):
        m.tabs.setCurrentIndex(i)
        assert m.response.isVisible() and m.impedance.isVisible()
        assert len(list(m.response.samples())) == len(list(m.impedance.samples())) == 1
        assert c.form.groups[i].isVisible()
        assert (
            c.form.setups[i].currentText()
            == (Setup.CUSTOM, Setup.UNKNOWN, Setup.FREE)[i].value
        )
        assert (
            c.form.sources[i].currentText()
            == (Source.UNKNOWN, Source.OWN, Source.MAKER)[i].value
        )
    assert c.form.details.isVisible()
    c.form.setups[2].setCurrentText(Setup.ENCLOSURE.value)
    details = c.form.read(c.draft).specifications
    assert details.impedance.setup == Setup.ENCLOSURE
    assert details.vertical.axis == "Above" and details.vertical.source == Source.OWN
    c.tabs.setCurrentIndex(1)
    drawing = c.findChild(Drawing)
    assert drawing
    for width, height in ((820, 600), (1440, 900), (1920, 1080)):
        c.resize(width, height)
        QApplication.processEvents()
        assert drawing.isVisible() and not drawing.grab().isNull()
        assert drawing.annotation(0) == "Outer diameter  200 mm"
        assert drawing.annotation(1) == "Cutout diameter  170 mm"
        assert drawing.annotation(2) == "Mounting depth  90 mm"
        assert drawing.annotation(3) == "Flange thickness  7 mm"
        with patch.object(drawing, "annotation", return_value=""):
            before = drawing.grab().toImage()
            for field in ("diameter_m", "cutout_m", "depth_m", "flange_m"):
                line = drawing.lines[field]
                original = line.text()
                for text in ("", "1", "273.325"):
                    line.setText(text)
                    assert drawing.grab().toImage() == before
                line.setText(original)
    drawing.lines["diameter_m"].clear()
    assert drawing.annotation(0) == "Outer diameter  —"


def test_search_commit_only_and_partial_measurements(
    qtbot: QtBot, tmp_path: Path
) -> None:
    db = Library(tmp_path / "test.db")
    db.save(DriverDefinition(manufacturer="A"))
    c = DriverLibrary(db, LIGHT)
    qtbot.addWidget(c)
    c.resize(820, 600)
    c.show()
    c.tabs.setCurrentIndex(2)
    cmp = c.compare
    assert not cmp.other.isEnabled() and not cmp.pair
    template = routed_network(2)[0].project.drivers[0].definition
    for kind in ("Midwoofer", "Subwoofer", "Tweeter"):
        db.save(
            replace(
                template,
                manufacturer="Acme",
                model="Beta",
                classification=kind,
                definition_id=uuid4(),
            )
        )
    c.reload()
    QApplication.processEvents()
    search = cmp.other
    assert search.isEnabled() and c.entry
    primary = c.entry
    search.setFocus()
    original = search.selected
    with (
        patch.object(db, "load", side_effect=AssertionError),
        patch.object(cmp, "_draw", side_effect=AssertionError),
    ):
        for term, count in (("cmE", 3), ("BeT", 3), ("woOf", 2)):
            search.setText(term)
            assert search.results.isVisible() and search.results.count() == count
        assert search.selected == original and c.entry == primary
        search.setText("missing")
        assert "No matching" in search.results.rows.index(0).data()
        QTest.keyClick(search, Qt.Key.Key_Escape)
        assert not search.text() and not search.results.isVisible()
    QTest.keyClicks(search, "woofer")
    QTest.keyClick(search, Qt.Key.Key_Down)
    QTest.keyClick(search, Qt.Key.Key_Return)
    assert c.entry == primary and search.selected
    assert search.selected.classification == "Subwoofer"
    assert cmp.pair[1].definition_id == search.selected.id
    assert not cmp.axes and not list(cmp.response.samples())
    assert len(list(cmp.impedance.samples())) == 1
    chosen = search.selected.id
    c.tabs.setCurrentIndex(0)
    assert c.measurements.response.isVisible() and c.measurements.impedance.isVisible()
    assert not list(c.measurements.impedance.samples())
    c.tabs.setCurrentIndex(2)
    assert search.selected.id == chosen
    search.setText("tweeter")
    pos = search.results.visualRect(search.results.rows.index(0)).center()
    QTest.mouseClick(search.results.viewport(), Qt.MouseButton.LeftButton, pos=pos)
    assert search.selected.classification == "Tweeter"
    assert c.entry == primary and primary not in search.entries
