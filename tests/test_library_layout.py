"""Populated library layouts, comparison evidence and draft safety."""

from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QLabel, QMessageBox
from pytestqt.qtbot import QtBot
from test_datasheets import sample_pdf
from test_driver_library_ui import photo
from test_measurement_management import SAMPLE
from test_wiring import routed_network

from loudspeakerstudio.application.measurement_import import ImportPlan
from loudspeakerstudio.application.measurement_target import Group
from loudspeakerstudio.models import (
    AcousticMeasurement,
    DriverDefinition,
    MeasurementMetadata,
)
from loudspeakerstudio.models.specifications import (
    MeasurementDetails,
    Setup,
    Source,
    Specifications,
)
from loudspeakerstudio.persistence.datasheets import Datasheet
from loudspeakerstudio.persistence.library import Attachment, Library
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.library import DriverLibrary


def sample(model: str) -> DriverDefinition:
    template = routed_network(2)[0].project.drivers[0].definition
    spec = Specifications(
        horizontal=MeasurementDetails(
            source=Source.OWN,
            setup=Setup.CUSTOM,
            width_m=0.3,
            height_m=0.8,
            x_m=0.15,
            y_m=0.2,
            axis="Centre",
            distance_m=1,
        ),
        impedance=MeasurementDetails(source=Source.MAKER, setup=Setup.FREE),
    )
    return replace(template, definition_id=uuid4(), model=model, specifications=spec)


@pytest.mark.parametrize("theme", [LIGHT, DARK])
def test_populated_layout(qtbot: QtBot, tmp_path: Path, theme: Theme) -> None:
    db = Library(tmp_path / "layout.db")
    for model in ("A", "B"):
        db.save(sample(model), pdf=Datasheet(model + ".pdf", sample_pdf()))
    with patch.object(db, "attachment", side_effect=AssertionError):
        c = DriverLibrary(db, theme, project_available=True)
        qtbot.addWidget(c)
        c.resize(1440, 900)
        c.show()
        QApplication.processEvents()
        assert {
            w.text() for w in c.findChildren(QLabel, "driverHeader") if w.isVisible()
        } == {"Driver Properties", "Measurements"}
        assert [
            c.tabs.tabText(i).replace("&&", "&") for i in range(c.tabs.count())
        ] == ["General & TSP", "Mechanical", "Compare"]
        assert c.search.isVisible() and c.add.isVisible() and c.list.count() == 2
        assert not c.detail.compact and not c.revert.isEnabled()
        split = c.detail.columns
        split.moveSplitter(560, 1)
        widths = split.sizes()
        initial = c.entry
        m = c.measurements
        session = m.session
        m.tabs.setCurrentIndex(2)
        assert c.form.details.isVisible()
        QTest.keyClicks(c.form.lines["remarks"], "Draft")
        c.tabs.setCurrentWidget(c.compare)
        compare = c.compare
        assert compare.other.selected and compare.other.selected != initial
        compare.angle.setCurrentIndex(1)
        with (
            patch.object(db, "load", side_effect=AssertionError),
            patch.object(m, "show_driver", side_effect=AssertionError),
            patch.object(compare, "_draw", side_effect=AssertionError),
        ):
            for width, height in ((820, 600), (1920, 1080), (1440, 900)):
                c.resize(width, height)
                c.tabs.setCurrentIndex(1)
                QApplication.processEvents()
                assert c.detail.compact == (width == 820)
                assert (
                    split.orientation() == Qt.Orientation.Vertical
                ) == c.detail.compact
                assert m.response.isVisible() and m.impedance.isVisible()
                if c.detail.compact:
                    assert c.detail.verticalScrollBar().maximum() > 0
                assert (
                    m.session is session
                    and m.tabs.currentIndex() == 2
                    and c.form.groups[2].isVisible()
                )
                assert (
                    c.entry == initial
                    and c.dirty
                    and c.form.lines["remarks"].text() == "Draft"
                )
                c.tabs.setCurrentIndex(0)
                c.tabs.setCurrentWidget(compare)
                QApplication.processEvents()
                assert (
                    c.list.isVisible()
                    and not m.isVisible()
                    and compare.angle.currentIndex() == 1
                )
                assert compare.width() >= c.detail.viewport().width() - 12
                assert compare.splitter.height() > 0.8 * compare.height()
                assert (
                    min(compare.splitter.sizes()) > 120
                    and not compare.table.isVisible()
                )
                compare.splitter.moveSplitter(compare.splitter.height() // 3, 1)
                assert compare.splitter.sizes()[0] < compare.splitter.sizes()[1]
                for i, (_, color, _) in enumerate(compare.response.inspection_keys()):
                    assert color.name() in compare.legend[i].styleSheet()
                    assert (
                        compare.legend[i].styleSheet()
                        == compare.load_labels[i].styleSheet()
                    )
                    assert color == list(compare.impedance.inspection_keys())[i][1]
                compare.parameters.click()
                assert compare.table.isVisible() and not compare.splitter.isVisible()
                compare.parameters.click()
                assert compare.splitter.isVisible()
            c.tabs.setCurrentIndex(0)
            QApplication.processEvents()
            assert split.sizes() == pytest.approx(widths, abs=2)


def test_conditions_by_record_and_dataset(qtbot: QtBot, tmp_path: Path) -> None:
    db = Library(tmp_path / "sources.db")
    a, b = sample("A"), sample("B")
    db.save(a)
    db.save(b)
    c = DriverLibrary(db, LIGHT)
    qtbot.addWidget(c)
    c.show()
    c.tabs.setCurrentWidget(c.compare)
    cmp = c.compare
    sound, load = cmp.notices
    assert not sound.full and not load.full
    spec = b.specifications

    def show(other: DriverDefinition) -> None:
        db.save(
            other, next(e.revision for e in db.entries() if e.id == b.definition_id)
        )
        c.reload(a.definition_id)

    changed = replace(
        spec.horizontal,
        source=Source.TRACED,
        setup=Setup.STANDARD,
        width_m=0.5,
        distance_m=2,
    )
    show(replace(b, specifications=replace(spec, horizontal=changed)))
    assert "Different" in sound.full and "Traced" in cmp.legend[1].full
    for i in range(2):
        assert cmp.legend[i].isVisible() and cmp.load_labels[i].isVisible()
        assert "Free Air · Manufacturer Data" in cmp.load_labels[i].toolTip()
        assert ("Own Measurement", "Traced")[i] in cmp.legend[i].toolTip()
    assert "Custom Baffle" in cmp.legend[0].full and "2 m" in cmp.legend[1].full
    for field in ("Source", "Setup", "Baffle width", "Distance", "0.5 m", "2.0 m"):
        assert field in sound.toolTip()
    assert not load.full
    show(
        replace(
            b,
            specifications=replace(
                spec,
                horizontal=MeasurementDetails(),
                impedance=replace(spec.impedance, source=Source.TRACED),
            ),
        )
    )
    assert "incomplete" in sound.full and "Different" in load.full
    show(replace(b, specifications=replace(spec, impedance=MeasurementDetails())))
    assert not sound.full and "incomplete" in load.full
    records = list(b.acoustic_measurements)
    original = records[1]
    records[1] = AcousticMeasurement(
        original.frequency_hz,
        original.spl_db,
        original.phase_deg,
        plane=original.plane,
        angle_deg=original.angle_deg,
        metadata=MeasurementMetadata(distance_m=3),
    )
    show(replace(b, acoustic_measurements=tuple(records)))
    assert not sound.full
    assert original.plane is not None and original.angle_deg is not None
    cmp.angle.setCurrentIndex(cmp.axes.index((original.plane, original.angle_deg)))
    assert "3.0 m" in sound.toolTip() and "Different" in sound.full and not load.full
    show(replace(b, acoustic_measurements=(), impedance_measurement=None))
    assert not sound.full and not load.full and not cmp.axes
    assert len(list(cmp.impedance.samples())) == 1


def discard(c: DriverLibrary, action: str) -> None:
    observed = []

    def answer() -> None:
        box = QApplication.activeModalWidget()
        assert isinstance(box, QMessageBox)
        cancel = box.button(QMessageBox.StandardButton.Cancel)
        assert cancel and cancel == box.defaultButton() == box.escapeButton()
        assert (box.windowTitle() or box.text()) == "Discard changes?"
        assert (
            (box.informativeText() or box.text())
            == "All unsaved changes to this driver will be lost.\n"
            "This action cannot be undone."
        )
        observed.append(action)
        if action == "close":
            box.close()
        elif action == "escape":
            QTest.keyClick(box, Qt.Key.Key_Escape)
        elif action == "enter":
            QTest.keyClick(box, Qt.Key.Key_Return)
        elif action == "cancel":
            cancel.click()
        else:
            next(
                button for button in box.buttons() if button.text() == "Discard Changes"
            ).click()

    def timeout() -> None:
        remaining = QApplication.activeModalWidget()
        if isinstance(remaining, QMessageBox):
            remaining.reject()
        observed.append("timeout")

    # Native Escape animates the Cancel button before closing the dialog.
    timer = QTimer()
    timer.setSingleShot(True)
    timer.timeout.connect(timeout)
    timer.start(2000)
    QTimer.singleShot(20, answer)
    c.revert.click()
    timer.stop()
    assert observed == [action]


@pytest.mark.parametrize("new", [False, True])
def test_confirm_preserves_entire_draft(
    qtbot: QtBot, tmp_path: Path, new: bool
) -> None:
    db = Library(tmp_path / "discard.db")
    saved = DriverDefinition(
        model="Saved", specifications=Specifications(photo=photo(0xFF0011))
    )
    old = Datasheet("old.pdf", sample_pdf())
    db.save(saved, pdf=old)
    c = DriverLibrary(db, LIGHT)
    qtbot.addWidget(c)
    c.show()
    assert not c.revert.isEnabled()
    if new:
        c.create_driver()
    f = c.form
    QTest.keyClicks(f.lines["model"], "Unsaved")
    QTest.keyClicks(f.lines["depth_m"], "43")
    f.photo = photo(0x0011FF)
    f._image()
    pdf = tmp_path / "new.pdf"
    pdf.write_bytes(sample_pdf(7))
    with patch.object(QFileDialog, "getOpenFileName", return_value=(str(pdf), "")):
        f.sources_panel.attach.click()
    f.sources[0].setCurrentText(Source.OWN.value)
    target = c.measurements.pages[0].target
    assert target
    file = tmp_path / "sample_0.frd"
    file.write_bytes(SAMPLE)
    plan = ImportPlan(target, Group.HORIZONTAL, [file])
    plan.set_angle(0, "0")
    c.measurements.session.import_measurements(plan)
    c.measurements._refresh(target)
    draft = f.read(c.draft)
    assert (
        draft.acoustic_measurements
        and draft.specifications.horizontal.source == Source.OWN
    )
    for action in ("cancel", "escape", "close", "enter"):
        discard(c, action)
        assert c.dirty and f.read(c.draft) == draft
        assert f.sources_panel.change == Datasheet(pdf.name, pdf.read_bytes())
        assert len(list(c.measurements.response.samples())) == 1
    discard(c, "confirm")
    assert not c.dirty and not c.revert.isEnabled() and c.draft == saved
    assert not list(c.measurements.response.samples())
    assert (
        f.photo == saved.specifications.photo
        and f.sources_panel.change is Attachment.KEEP
    )
    assert c.entry and db.attachment(c.entry) == old and len(db.entries()) == 1
