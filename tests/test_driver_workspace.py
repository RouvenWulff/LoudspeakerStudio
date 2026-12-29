"""Exercise the integrated Drivers workspace through actual Qt controls."""

from collections.abc import Iterator
from dataclasses import replace
from math import log10

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QAction, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox, QWidget
from pytestqt.qtbot import QtBot

from loudspeakerstudio.models import (
    AcousticMeasurement,
    Circuit,
    DriverDefinition,
    DriverElement,
    ImpedanceMeasurement,
    MeasurementMetadata,
    MeasurementPlane,
    Polarity,
    Project,
    ProjectDriver,
    ThieleSmallParameters,
)
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.main_window import MainWindow


@pytest.fixture
def window(qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> Iterator[MainWindow]:
    previous = QApplication.palette()
    widget = MainWindow()
    monkeypatch.setattr(
        QMessageBox, "exec", lambda self: int(QMessageBox.StandardButton.Cancel)
    )
    qtbot.addWidget(widget)
    widget.resize(1200, 780)
    widget.show()
    QApplication.processEvents()
    widget.workspace.click()
    QApplication.processEvents()
    try:
        yield widget
    finally:
        widget.session.new_project()
        widget.drivers.refresh()
        QApplication.setPalette(previous)


def _populate(
    window: MainWindow, project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Simulate an existing clean project without adding persistence to the session.
    monkeypatch.setattr(window.session, "_project", project)
    window.session.simulation.refresh(project)
    window.drivers.refresh()
    window.drivers_button.click()
    QApplication.processEvents()


def _driver() -> ProjectDriver:
    return ProjectDriver(name="Same", definition=DriverDefinition())


def test_workspace_layout_navigation_and_reset(window: MainWindow) -> None:
    original = window.session.project
    window.splitter.setSizes([500, 700])
    window.crossover.toggle.click()
    previous = window.splitter.sizes()
    window.drivers_button.setFocus()
    QTest.keyClick(window.drivers_button, Qt.Key.Key_Space)
    drivers = window.drivers
    assert drivers.isVisible() and not window.splitter.isVisible()
    assert window.drivers_button.isChecked() and not window.workspace.isChecked()
    assert drivers.orientation() == Qt.Orientation.Horizontal
    assert drivers.count() == 3
    for index in (1, 2):
        assert drivers.handle(index).isEnabled()
        assert not drivers.isCollapsible(index) or not drivers.childrenCollapsible()
    assert not window.properties_action.isEnabled()
    defaults = drivers.sizes()
    assert defaults[0] == round(sum(defaults) * 0.2)
    assert defaults[1] >= round(sum(defaults) * 0.38)
    assert defaults[2] >= 410
    drivers.setSizes([330, 300, 570])
    custom = drivers.sizes()
    assert custom != defaults
    window.workspace.click()
    assert (
        window.splitter.sizes() == previous and not window.properties_action.isChecked()
    )
    window.drivers_button.click()
    window.theme_action.trigger()
    QApplication.processEvents()
    assert drivers.sizes() == custom
    (reset,) = [
        a for a in window.findChildren(QAction) if a.text() == "Reset Workspace Layout"
    ]
    reset.trigger()
    assert drivers.sizes() == defaults
    window.workspace.click()
    assert (
        window.splitter.sizes() == previous and not window.properties_action.isChecked()
    )
    assert window.properties_action.isEnabled()
    assert window.session.project is original and not window.session.modified


def test_empty_project_add_and_empty_measurements(window: MainWindow) -> None:
    window.drivers_button.click()
    drivers = window.drivers
    assert drivers.hint.isVisible() and drivers.editor.driver_id is None
    assert not drivers.editor.isVisible()
    assert [k for k, b in drivers.buttons.items() if b.isEnabled()] == ["new"]
    area = drivers.measurements
    assert area.pages[0].empty.text() == "No driver selected"
    drivers.buttons["new"].click()
    (driver,) = window.session.project.drivers
    assert drivers.editor.driver_id == driver.driver_id
    assert drivers.list.currentItem().text() == driver.name + "\n\n"
    assert all(b.isEnabled() for b in drivers.buttons.values())
    assert window.isWindowModified() and "Drivers  0" in window.counts.text()
    assert driver.definition.thiele_small is None
    assert drivers.editor.fields["level_adjustment_db"].text() == "0"
    assert drivers.editor.fields["time_offset_s"].text() == "0"
    assert drivers.editor.fields["target_distance_m"].text() == ""
    assert "polarity" not in drivers.editor.fields
    for plot, unit in ((area.response, "dB SPL"), (area.impedance, "Ω")):
        assert plot.isVisible() and plot.unit.text() == unit
        assert plot.empty.text() == "No data"
        assert plot.frequency.logMode and not plot.frequency.labelText
        assert not plot.frequency.label.isVisible()
        assert plot.frequency.labels[0] == (log10(20), "20 Hz")
        assert plot.view.viewRange()[0] == pytest.approx([log10(20), log10(20000)])
        assert plot.plot.listDataItems() == []
    for index, name in enumerate(("Horizontal", "Vertical", "Impedance")):
        area.tabs.setCurrentIndex(index)
        assert area.tabs.tabText(index) == name
        assert area.pages[index].empty.isVisible()
        assert area.pages[index].empty.text() == "No measurements"
    assert not area.tabs.isTabVisible(3)


def test_driver_commands_and_duplicate_names(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    window.drivers_button.click()
    d = window.drivers
    d.buttons["new"].click()
    first = d.editor.driver_id
    name = d.editor.fields["name"]
    manufacturer = d.editor.fields["manufacturer"]
    manufacturer.setFocus()
    QTest.keyClicks(manufacturer, "Maker")
    d.buttons["duplicate"].click()
    second = d.editor.driver_id
    assert first != second and first is not None and second is not None
    assert manufacturer.text() == "Maker"
    assert name.text() != "Driver 1"
    assert list(d.buttons) == ["new", "duplicate", "delete"]
    name.setFocus()
    name.selectAll()
    assert name.hasFocus() and name.selectedText() == name.text()
    QTest.keyClicks(name, "Driver 1")
    QTest.keyClick(name, Qt.Key.Key_Return)
    assert d.list.item(0).text() == d.list.item(1).text()
    assert d.list.item(1).data(Qt.ItemDataRole.UserRole) == second
    model = d.editor.fields["model"]
    model.setFocus()
    QTest.keyClicks(model, "V2")
    QTest.keyClick(model, Qt.Key.Key_Tab)
    assert d.editor.classification.hasFocus()
    QTest.keyClick(d.editor.classification, Qt.Key.Key_Down)
    d.list.setCurrentRow(0)
    assert model.text() == ""
    assert window.session.project.get_driver(first).definition.classification is None
    assert (
        window.session.project.get_driver(second).definition.classification == "Tweeter"
    )
    assert d.list.item(1).text() == "Driver 1\nMaker V2\nTweeter"
    before = window.session.project
    d.buttons["delete"].click()
    assert window.session.project is before and d.editor.driver_id == first

    def confirm(box: QMessageBox) -> int:
        assert box.defaultButton() == box.button(QMessageBox.StandardButton.Cancel)
        assert box.textFormat() == Qt.TextFormat.PlainText
        return int(QMessageBox.StandardButton.Yes)

    monkeypatch.setattr(QMessageBox, "exec", confirm)
    d.buttons["delete"].click()
    assert d.editor.driver_id == second and model.text() == "V2"
    assert window.session.project.drivers == (before.get_driver(second),)
    d.buttons["delete"].click()
    assert not window.session.project.drivers
    assert d.hint.isVisible() and d.editor.driver_id is None and not name.text()


@pytest.mark.parametrize(
    "reference", ["active", "inactive", "normal", "inverted", "both"]
)
def test_remove_is_blocked(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch, reference: str
) -> None:
    driver = _driver()
    project = Project(drivers=[driver]).create_version()
    first, second = project.crossover_versions.versions
    component = DriverElement(reference="D1", driver_id=driver.driver_id)
    if reference in ("active", "inactive", "both"):
        target = second if reference == "active" else first
        project = project.set_circuit(
            target.version_id, Circuit(components=[component])
        )
    if reference in ("normal", "inverted", "both"):
        polarity = Polarity.INVERTED if reference == "inverted" else Polarity.NORMAL
        project = project.set_polarity(second.version_id, driver.driver_id, polarity)
    _populate(window, project, monkeypatch)
    notices: list[str] = []

    def block(box: QMessageBox) -> int:
        assert box.button(QMessageBox.StandardButton.Yes) is None
        notices.append(box.informativeText())
        return int(QMessageBox.StandardButton.Ok)

    monkeypatch.setattr(QMessageBox, "exec", block)
    window.drivers.buttons["delete"].click()
    assert len(notices) == 1
    assert ("#1  Version 1" in notices[0]) == (reference in ("inactive", "both"))
    assert ("#2  Version 2" in notices[0]) == (reference != "inactive")
    assert window.session.project is project and not window.session.modified


def test_precision_selection_and_no_ops(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    params = ThieleSmallParameters(le_h=0.00012345678901234567, sd_m2=5e-324)
    first = ProjectDriver(name="Same", definition=DriverDefinition(thiele_small=params))
    second = _driver()
    project = Project(drivers=[first, second]).create_version()
    _populate(window, project, monkeypatch)
    d = window.drivers
    fields = d.editor.fields
    assert float(fields["le_h"].text()) == 0.12345678901234566
    assert fields["sd_m2"].text() == "5E-320"
    for _ in range(10):
        d.list.setCurrentRow(1)
        assert not fields["le_h"].text()
        d.list.setCurrentRow(0)
    fields["level_adjustment_db"].setText("-0,00")
    QTest.keyClick(fields["level_adjustment_db"], Qt.Key.Key_Return)
    fields["fs_hz"].setText("  ")
    window.workspace.click()
    window.drivers_button.click()
    window.theme_action.trigger()
    assert d.editor.driver_id == first.driver_id
    assert window.session.project is project and not window.session.modified
    assert (
        window.session.project.get_driver(first.driver_id).definition.thiele_small
        is params
    )


def test_edit_boundaries_and_stale_selection(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    first, second = _driver(), _driver()
    original = Project(drivers=[first, second]).create_version()
    _populate(window, original, monkeypatch)
    d = window.drivers
    le = d.editor.fields["le_h"]
    le.setFocus()
    QTest.keyClicks(le, "0,25")
    assert window.session.project is original and not window.isWindowModified()
    d.list.setCurrentRow(1)
    le.editingFinished.emit()
    assert le.text() == "" and window.isWindowModified()
    assert window.session.project.get_driver(
        first.driver_id
    ).definition.thiele_small == ThieleSmallParameters(le_h=0.00025)
    assert window.session.project.get_driver(second.driver_id) is second
    le.setText("0")
    window.workspace.click()
    assert window.session.project.get_driver(
        second.driver_id
    ).definition.thiele_small == ThieleSmallParameters(le_h=0)
    window.drivers_button.click()
    assert d.editor.driver_id == second.driver_id
    le.clear()
    d.editor.finish()
    assert (
        window.session.project.get_driver(second.driver_id).definition.thiele_small
        == ThieleSmallParameters()
    )
    d.editor.notes.setFocus()
    QTest.keyClicks(d.editor.notes, "A")
    QTest.keyClick(d.editor.notes, Qt.Key.Key_Return)
    QTest.keyClicks(d.editor.notes, "B")
    QTest.keyClick(d.editor.notes, Qt.Key.Key_Tab)
    assert (
        window.session.project.get_driver(second.driver_id).definition.notes == "A\nB"
    )
    assert window.session.project.crossover_versions is original.crossover_versions


def test_invalid_and_cancelled_input(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = Project(drivers=[_driver(), _driver()])
    _populate(window, project, monkeypatch)
    d = window.drivers
    name = d.editor.fields["name"]
    name.setFocus()
    name.selectAll()
    QTest.keyClicks(name, "discard me")
    QTest.keyClick(name, Qt.Key.Key_Escape)
    assert name.text() == "Same"
    for key, text, expected in (
        ("name", " ", "Same"),
        ("fs_hz", "0", ""),
        ("time_offset_s", "1e-", "0"),
    ):
        line = d.editor.fields[key]
        line.setFocus()
        line.selectAll()
        QTest.keyClicks(line, text)
        QTest.keyClick(line, Qt.Key.Key_Return)
        assert line.text() == expected
        assert "restored" in window.statusBar().currentMessage()
    d.editor.fields["sd_m2"].setText("1e-500")
    d.list.setCurrentRow(1)
    d.editor.fields["qes"].setText("NaN")
    window.workspace.click()
    assert "Qes" in window.statusBar().currentMessage()
    assert window.session.project is project and not window.session.modified


def test_new_and_close_flush_pending_edits(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    driver = _driver()
    _populate(window, Project(drivers=[driver]), monkeypatch)
    d = window.drivers
    d.editor.fields["name"].setText("Edited")
    window.new_action.trigger()
    assert window.isWindowModified()
    assert window.session.project.get_driver(driver.driver_id).name == "Edited"
    assert d.editor.driver_id == driver.driver_id
    d.editor.notes.setPlainText("Pending")
    assert not window.close()
    assert (
        window.session.project.get_driver(driver.driver_id).definition.notes
        == "Pending"
    )
    d.measurements.tabs.setCurrentIndex(2)
    monkeypatch.setattr(
        QMessageBox, "exec", lambda self: int(QMessageBox.StandardButton.Discard)
    )
    window.new_action.trigger()
    assert not window.isWindowModified() and not window.session.project.drivers
    assert d.editor.driver_id is None and d.list.count() == 0
    assert d.measurements.tabs.currentIndex() == 0
    assert not d.editor.notes.toPlainText() and not d.editor.fields["name"].text()
    assert d.hint.isVisible()


def test_measurement_inventory_and_unknowns(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    horizontal = AcousticMeasurement(
        [20],
        [90],
        [0],
        angle_deg=-15.125,
        plane=MeasurementPlane.HORIZONTAL,
        metadata=MeasurementMetadata(
            original_filename="<original>.frd", distance_m=1.5
        ),
    )
    vertical = AcousticMeasurement([30], [80], plane=MeasurementPlane.VERTICAL)
    unknown = AcousticMeasurement([30], [80], angle_deg=0)
    impedance = ImpedanceMeasurement(
        [50], [8], metadata=MeasurementMetadata(original_filename="z.zma")
    )
    definition = DriverDefinition(
        acoustic_measurements=[horizontal, unknown, vertical],
        impedance_measurement=impedance,
    )
    driver = replace(_driver(), definition=definition)
    project = Project(drivers=[driver, _driver()])
    _populate(window, project, monkeypatch)
    d = window.drivers
    area = d.measurements
    assert not d.editor.fields["target_distance_m"].text()
    for diagram in (area.response, area.impedance):
        assert not diagram.empty.isVisible()
        (curve,) = diagram.plot.listDataItems()
        assert curve.isVisible() and curve.opts["symbol"] == "o"
        assert curve.getData()[1].tolist() == (
            [90] if diagram is area.response else [8]
        )
    assert area.tabs.isTabVisible(3)
    for index, expected in enumerate(
        [
            ["-15.125°", "<original>.frd", "Yes"],
            ["Unknown", "Unknown", "No"],
            ["z.zma", "No"],
            ["0.0°", "Unknown", "No"],
        ]
    ):
        area.tabs.setCurrentIndex(index)
        table = area.pages[index].table
        assert table.isVisible() and table.rowCount() == 1
        assert table.columnCount() == len(expected) + 1
        points = table.item(0, len(expected))
        assert points is not None and points.text() == "1"
        for column, value in enumerate(expected):
            item = table.item(0, column)
            assert item is not None and item.text() == value
    d.list.setCurrentRow(1)
    assert not area.tabs.isTabVisible(3)
    assert all(page.table.rowCount() == 0 for page in area.pages)
    assert window.session.project is project


def test_keyboard_at_minimum_size(window: MainWindow) -> None:
    window.resize(window.minimumSize())
    window.drivers_button.click()
    d = window.drivers
    d.buttons["new"].click()
    QApplication.processEvents()
    d.list.setFocus()
    mechanical = {
        "diameter_m",
        "frame_width",
        "frame_height",
        "opening_width",
        "opening_height",
        "flange_m",
        "depth_m",
        "cutout_m",
    }
    assert {
        key for key, field in d.editor.fields.items() if not field.isVisible()
    } == mechanical
    fields: list[QWidget] = [
        field for key, field in d.editor.fields.items() if key not in mechanical
    ]
    fields.insert(3, d.editor.classification)
    fields.insert(fields.index(d.editor.fields["xmech_m"]), d.editor.mounting)
    for line in [*fields, d.editor.notes_toggle, d.editor.notes]:
        previous = QApplication.focusWidget()
        assert previous is not None
        QTest.keyClick(previous, Qt.Key.Key_Tab)
        QApplication.processEvents()
        assert line.hasFocus() and not line.visibleRegion().isEmpty()
    assert d.editor.verticalScrollBar().value() > 0
    assert (
        d.editor.notes.visibleRegion().boundingRect().height()
        == d.editor.notes.height()
    )
    QTest.keyClick(d.editor.notes, Qt.Key.Key_Backtab)
    assert d.editor.notes_toggle.hasFocus()
    fs = d.editor.fields["fs_hz"]
    fs.setFocus()
    QTest.keyClick(fs, Qt.Key.Key_Tab, Qt.KeyboardModifier.ShiftModifier)
    assert d.editor.classification.hasFocus()
    assert d.measurements.response.plot.height() >= 90
    assert d.measurements.impedance.plot.height() >= 90
    d.list.itemDoubleClicked.emit(d.list.currentItem())
    assert d.editor.fields["name"].hasFocus()
    assert not d.editor.fields["name"].visibleRegion().isEmpty()


def test_deselection_never_leaves_a_hidden_command_target(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = Project(drivers=[_driver(), _driver()])
    _populate(window, project, monkeypatch)
    d = window.drivers
    d.list.clearSelection()
    assert d.editor.driver_id is None and not d.editor.isVisible()
    assert "rename" not in d.buttons
    for icon in ("duplicate", "delete"):
        assert not d.buttons[icon].isEnabled()
        d.buttons[icon].click()
    assert window.session.project is project and not window.session.modified
    d.list.item(0).setSelected(True)
    assert d.editor.driver_id == project.drivers[0].driver_id


def test_all_parameters_and_adjustments_via_keyboard(window: MainWindow) -> None:
    window.drivers_button.click()
    d = window.drivers
    d.buttons["new"].click()
    for key, text in (
        ("fs_hz", "30"),
        ("re_ohm", "5.5"),
        ("le_h", "0,44"),
        ("qms", "4"),
        ("qes", "0.5"),
        ("qts", "0.6"),
        ("vas_m3", "30"),
        ("sd_m2", "135"),
        ("mms_kg", "18"),
        ("cms_m_per_n", "0,9"),
        ("rms_kg_per_s", "2"),
        ("bl_n_per_a", "5"),
        ("xmax_m", "3,2"),
        ("level_adjustment_db", "-0.5"),
        ("time_offset_s", "1.5"),
        ("target_distance_m", "1.6"),
    ):
        line = d.editor.fields[key]
        line.setFocus()
        line.selectAll()
        QTest.keyClicks(line, text)
        QTest.keyClick(line, Qt.Key.Key_Return)
    (driver,) = window.session.project.drivers
    assert driver.definition.thiele_small == ThieleSmallParameters(
        fs_hz=30,
        re_ohm=5.5,
        le_h=0.00044,
        qms=4,
        qes=0.5,
        qts=0.6,
        vas_m3=0.03,
        sd_m2=0.0135,
        mms_kg=0.018,
        cms_m_per_n=0.0009,
        rms_kg_per_s=2,
        bl_n_per_a=5,
        xmax_m=0.0032,
    )
    assert driver.settings.level_adjustment_db == -0.5
    assert driver.settings.time_offset_s == 0.0015
    assert driver.settings.target_distance_m == 1.6
    window.workspace.click()
    window.version_actions[0].trigger()
    window.drivers_button.click()
    assert window.session.project.active_version.number == 2
    assert d.editor.driver_id == driver.driver_id
    assert d.editor.fields["qts"].text() == "0.6"
    assert window.session.project.get_driver(driver.driver_id) is driver


def _assert_clean(window: MainWindow, original: Project) -> None:
    QApplication.processEvents()
    assert window.session.project is original
    assert not window.session.modified and not window.isWindowModified()
    assert window.state.text() == "New project"


def test_empty_workspace_dirty_state_history(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = window.session.project
    _assert_clean(window, project)
    d = window.drivers
    for _ in range(3):
        window.drivers_button.click()
        _assert_clean(window, project)
        window.theme_action.trigger()
        d.setSizes([210, 390, 600])
        d.measurements.splitter.setSizes([290, 420])
        window._reset_layout()
        _assert_clean(window, project)
        window.workspace.click()
        _assert_clean(window, project)
    window.drivers_button.click()
    d.buttons["new"].click()
    assert window.session.modified and window.isWindowModified()
    monkeypatch.setattr(
        QMessageBox, "exec", lambda self: int(QMessageBox.StandardButton.Yes)
    )
    d.buttons["delete"].click()
    assert window.session.project == project and not d.list.count()
    assert window.session.modified and window.state.text() == "Unsaved changes"
    monkeypatch.setattr(
        QMessageBox, "exec", lambda self: int(QMessageBox.StandardButton.Discard)
    )
    window.new_action.trigger()
    assert window.session.project.project_id != project.project_id
    _assert_clean(window, window.session.project)


def test_driver_toolbar_and_direct_rename_with_references(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    driver = _driver()
    project = Project(drivers=[driver])
    component = DriverElement(reference="D1", driver_id=driver.driver_id)
    version = project.active_version.version_id
    project = project.set_circuit(version, Circuit(components=[component]))
    project = project.set_polarity(version, driver.driver_id, Polarity.NORMAL)
    _populate(window, project, monkeypatch)
    d = window.drivers
    assert [b.accessibleName() for b in d.buttons.values()] == [
        "Add Driver",
        "Duplicate Driver",
        "Remove Driver",
    ]
    assert all(b.accessibleName() == b.toolTip() for b in d.buttons.values())
    name = d.editor.fields["name"]
    name.setFocus()
    name.selectAll()
    QTest.keyClicks(name, "Right")
    _assert_clean(window, project)
    QTest.keyClick(name, Qt.Key.Key_Return)
    assert window.session.project.get_driver(driver.driver_id).name == "Right"
    assert window.session.project.crossover_versions is project.crossover_versions
    assert window.session.modified
    assert (
        d.editor.fields["level_adjustment_db"].accessibleName() == "Level adjustment dB"
    )


def test_classification_initialization_and_selection(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    custom = ProjectDriver(
        name="Same", definition=DriverDefinition(classification="Woo")
    )
    known = ProjectDriver(
        name="Same", definition=DriverDefinition(classification="Woofer")
    )
    project = Project(drivers=[_driver(), custom, known])
    _populate(window, project, monkeypatch)
    d = window.drivers
    combo = d.editor.classification
    assert not combo.isEditable()
    assert [combo.itemText(i) for i in range(combo.count())] == [
        "Tweeter",
        "Midrange",
        "Midwoofer",
        "Woofer",
        "Subwoofer",
        "Full Range",
        "Coaxial",
        "Passive Radiator",
        "Clear classification",
    ]
    for row in (0, 2, 1, 0, 1, 2, 0):
        d.list.setCurrentRow(row)
        assert combo.currentText() == ("", "Woo", "Woofer")[row]
        assert combo.currentIndex() == (-1, 9, 3)[row]
        combo.setFocus()
        window.theme_action.trigger()
        d.list.clearSelection()
        _assert_clean(window, project)


def test_classification_choices_reject_free_text_and_clear(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    driver = _driver()
    project = Project(drivers=[driver, _driver()])
    _populate(window, project, monkeypatch)
    d = window.drivers
    combo = d.editor.classification
    assert combo.lineEdit() is None
    combo.setFocus()
    QTest.keyClick(combo, Qt.Key.Key_Down)
    assert (
        window.session.project.get_driver(driver.driver_id).definition.classification
        == "Tweeter"
    )
    assert window.session.modified
    QTest.keyClicks(combo, "Custom / LF")
    assert combo.currentText() == "Tweeter"
    d.list.setCurrentRow(1)
    assert combo.currentText() == ""
    assert window.session.project.drivers[1] is project.drivers[1]
    d.list.setCurrentRow(0)
    assert combo.currentText() == "Tweeter"
    QTest.keyClick(combo, Qt.Key.Key_Backspace)
    QTest.keyClick(combo, Qt.Key.Key_Return)
    assert (
        window.session.project.get_driver(driver.driver_id).definition.classification
        is None
    )
    assert combo.count() == 9 and combo.currentIndex() == -1


def test_scroll_and_escape_do_not_classify(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = Project(drivers=[_driver()])
    _populate(window, project, monkeypatch)
    editor = window.drivers.editor
    combo = editor.classification
    for focus in (editor.fields["model"], combo):
        focus.setFocus()
        wheel = QWheelEvent(
            QPointF(10, 10),
            QPointF(combo.mapToGlobal(QPoint(10, 10))),
            QPoint(),
            QPoint(0, -120),
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
            Qt.ScrollPhase.ScrollUpdate,
            False,
        )
        QApplication.sendEvent(combo, wheel)
        assert not wheel.isAccepted() and combo.currentText() == ""
    QTest.keyClicks(combo, "Sub")
    QTest.keyClick(combo, Qt.Key.Key_Escape)
    assert combo.currentText() == ""
    window.workspace.click()
    _assert_clean(window, project)


def test_classification_popup_cancel_and_explicit_choice(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = Project(drivers=[_driver(), _driver()])
    _populate(window, project, monkeypatch)
    combo = window.drivers.editor.classification
    combo.setFocus()
    QTest.keyClick(combo, Qt.Key.Key_Return)
    combo.showPopup()
    QTest.keyClick(combo.view(), Qt.Key.Key_Escape)
    _assert_clean(window, project)
    assert combo.currentIndex() == -1
    combo.showPopup()
    QApplication.processEvents()
    item = combo.model().index(7, 0)
    QTest.mouseClick(
        combo.view().viewport(),
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
        combo.view().visualRect(item).center(),
    )
    assert (
        window.session.project.drivers[0].definition.classification
        == "Passive Radiator"
    )
    combo.showPopup()
    window.drivers.list.setCurrentRow(1)
    assert not combo.view().isVisible()
    assert combo.currentIndex() == -1
    assert window.session.project.drivers[1] is project.drivers[1]


def test_notes_collapse_preserves_unfinished_edit_and_identity(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    driver = ProjectDriver(name="Same", definition=DriverDefinition(notes="Original"))
    project = Project(drivers=[driver, _driver()])
    _populate(window, project, monkeypatch)
    d = window.drivers
    e = d.editor
    notes = e.notes
    toggle = e.notes_toggle
    assert toggle.isChecked() and notes.isVisible()
    notes.setFocus()
    notes.selectAll()
    QTest.keyClicks(notes, "Unfinished")
    QTest.keyClick(notes, Qt.Key.Key_Return)
    QTest.keyClicks(notes, "line")
    QTest.mouseClick(toggle, Qt.MouseButton.LeftButton)
    assert not notes.isVisible()
    _assert_clean(window, project)
    window.theme_action.trigger()
    toggle.setFocus()
    QTest.keyClick(toggle, Qt.Key.Key_Space)
    assert notes.isVisible() and notes.toPlainText() == "Unfinished\nline"
    notes.setFocus()
    QTest.keyClick(notes, Qt.Key.Key_Escape)
    assert notes.toPlainText() == "Original"
    notes.selectAll()
    QTest.keyClicks(notes, "Draft")
    toggle.click()
    e.fields["name"].editingFinished.emit()
    _assert_clean(window, project)
    d.list.setCurrentRow(1)
    assert (
        window.session.project.get_driver(driver.driver_id).definition.notes == "Draft"
    )
    assert (
        not notes.toPlainText()
        and window.session.project.drivers[1] is project.drivers[1]
    )
    toggle.click()
    assert not notes.toPlainText()
    d.list.setCurrentRow(0)
    assert notes.toPlainText() == "Draft"


def test_notes_compact_height_scroll_and_project_lifecycle(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = Project(drivers=[_driver()])
    _populate(window, project, monkeypatch)
    e = window.drivers.editor
    initial = e.notes.height()
    window.resize(1500, 1150)
    QApplication.processEvents()
    assert e.notes.height() == initial
    assert 5 <= e.notes.viewport().height() / e.notes.fontMetrics().lineSpacing() < 6
    text = "\n".join(f"Line {i}" for i in range(30))
    e.notes.setPlainText(text)
    assert e.notes.verticalScrollBar().maximum() > 0
    e.notes_toggle.click()
    _assert_clean(window, project)
    window.new_action.trigger()
    assert (
        window.session.modified
        and window.session.project.drivers[0].definition.notes == text
    )
    monkeypatch.setattr(
        QMessageBox, "exec", lambda self: int(QMessageBox.StandardButton.Discard)
    )
    window.new_action.trigger()
    assert not e.notes.toPlainText() and not window.session.project.drivers
    _assert_clean(window, window.session.project)


def test_measurement_split_preserved_and_reset(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = Project(drivers=[_driver(), _driver()])
    window.splitter.setSizes([550, 650])
    previous = window.splitter.sizes(), window.crossover.splitter.sizes()
    _populate(window, project, monkeypatch)
    d = window.drivers
    area = d.measurements
    vertical = area.splitter
    assert vertical.orientation() == Qt.Orientation.Vertical
    assert vertical.handle(1).isEnabled() and not vertical.childrenCollapsible()
    default = vertical.sizes()
    assert default[1] / sum(default) == pytest.approx(0.30, abs=0.01)
    assert abs(area.response.height() - area.impedance.height()) <= 1
    vertical.setSizes([1, 1000])
    enlarged = vertical.sizes()
    assert enlarged[1] > sum(enlarged) / 2
    assert min(area.response.plot.height(), area.impedance.plot.height()) >= 90
    d.list.setCurrentRow(1)
    d.editor.notes_toggle.click()
    window.workspace.click()
    assert (window.splitter.sizes(), window.crossover.splitter.sizes()) == previous
    window.drivers_button.click()
    window.theme_action.trigger()
    _assert_clean(window, project)
    assert vertical.sizes() == enlarged
    window._reset_layout()
    assert vertical.sizes() == default
    window.workspace.click()
    assert (window.splitter.sizes(), window.crossover.splitter.sizes()) == previous
    _assert_clean(window, project)


def test_tab_bar_background_and_active_indicator(window: MainWindow) -> None:
    window.drivers_button.click()
    bar = window.drivers.measurements.tabs.tabBar()
    for theme in (DARK, LIGHT):
        window.apply_theme(theme)
        bar.setFocus()
        QApplication.processEvents()
        image = bar.grab().toImage()
        scale = image.devicePixelRatio()
        assert (
            image.pixelColor(image.width() - 6, image.height() // 2).name().upper()
            == theme.header
        )
        x = round(bar.tabRect(bar.currentIndex()).center().x() * scale)
        assert theme.accent in {
            image.pixelColor(x, y).name().upper() for y in range(image.height())
        }


def test_driver_lines_and_legacy_classification_clear(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    legacy = ProjectDriver(
        name="Monitor",
        definition=DriverDefinition(model="Series 8", classification="Custom / LF"),
    )
    project = Project(drivers=[legacy, _driver()])
    _populate(window, project, monkeypatch)
    d = window.drivers
    assert d.list.sizeHintForRow(0) == d.list.sizeHintForRow(1)
    assert d.list.item(0).text() == "Monitor\nSeries 8\nCustom / LF"
    combo = d.editor.classification
    combo.showPopup()
    QTest.keyClick(combo.view(), Qt.Key.Key_Up)
    QTest.keyClick(combo.view(), Qt.Key.Key_Escape)
    assert not combo.view().isVisible()
    assert combo.currentText() == "Custom / LF"
    _assert_clean(window, project)
    combo.showPopup()
    QTest.keyClick(combo.view(), Qt.Key.Key_Up)
    QTest.keyClick(combo.view(), Qt.Key.Key_Return)
    assert not combo.view().isVisible()
    assert window.session.project.drivers[0].definition.classification is None
    assert d.list.item(0).text() == "Monitor\nSeries 8\n"
    d.editor.fields["model"].clear()
    d.editor.fields["manufacturer"].setText("Maker")
    d.editor.finish()
    assert d.list.item(0).text() == "Monitor\nMaker\n"
    assert d.list.currentRow() == 0 and d.editor.driver_id == legacy.driver_id


@pytest.mark.parametrize("passive", [False, True])
def test_mounting_keyboard_round_trip(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch, passive: bool
) -> None:
    window.resize(window.minimumSize())
    driver = ProjectDriver(
        name="Dimensions",
        definition=DriverDefinition(
            classification="Passive Radiator" if passive else None
        ),
    )
    _populate(window, Project(drivers=(driver,)), monkeypatch)
    d = window.drivers.editor
    f = d.fields

    def tab(source: QWidget, target: QWidget, *, back: bool = False) -> None:
        assert source.hasFocus()
        QTest.keyClick(source, Qt.Key.Key_Backtab if back else Qt.Key.Key_Tab)
        QApplication.processEvents()
        assert target.hasFocus() and not target.visibleRegion().isEmpty()

    before = f["xmax_m" if passive else "rated_w"]
    before.setFocus()
    tab(before, d.mounting)
    assert d.mounting.isChecked() == passive
    if passive:
        QTest.keyClick(d.mounting, Qt.Key.Key_Space)
    assert not f["diameter_m"].isVisible()
    QTest.keyClick(d.mounting, Qt.Key.Key_Space)
    tab(d.mounting, f["xmech_m"])
    tab(f["xmech_m"], f["diameter_m"])
    tab(f["diameter_m"], f["cutout_m"])
    tab(f["cutout_m"], f["depth_m"])
    QTest.keyClicks(f["depth_m"], "81")
    tab(f["depth_m"], f["flange_m"])
    tab(f["flange_m"], f["displacement_m3"])
    tab(f["displacement_m3"], d.rectangle)
    QTest.keyClick(d.rectangle, Qt.Key.Key_Space)
    tab(d.rectangle, f["frame_width"])
    QTest.keyClicks(f["frame_width"], "205")
    tab(f["frame_width"], f["frame_height"])
    assert window.session.project.get_driver(driver.driver_id).frame.frame_width == 205
    tab(f["frame_height"], f["frame_width"], back=True)
    tab(f["frame_width"], d.rectangle, back=True)
    QTest.keyClick(d.rectangle, Qt.Key.Key_Space)
    assert not f["frame_width"].isVisible()
    after = d.notes_toggle if passive else f["level_adjustment_db"]
    tab(d.rectangle, after)
    tab(after, d.rectangle, back=True)
    tab(d.rectangle, f["displacement_m3"], back=True)
    d.mounting.setFocus()
    QTest.keyClick(d.mounting, Qt.Key.Key_Space)
    assert not d.rectangle.isVisible()
    tab(d.mounting, before, back=True)
    assert f["depth_m"].text() == "81" and f["frame_width"].text() == "205"
