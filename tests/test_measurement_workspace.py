"""Exercise the Drivers inventory, review and removal through Qt events."""

from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtCore import QLibraryInfo, QMimeData, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QLineEdit,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
)
from pytestqt.qtbot import QtBot

from loudspeakerstudio.models import (
    AcousticMeasurement,
    DriverDefinition,
    ImpedanceMeasurement,
    MeasurementMetadata,
    MeasurementPlane,
    Project,
    ProjectDriver,
)
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.measurement_dialog import MeasurementDialog

H = MeasurementPlane.HORIZONTAL
V = MeasurementPlane.VERTICAL
YES = int(QMessageBox.StandardButton.Yes)
CANCEL = int(QMessageBox.StandardButton.Cancel)
CHECKED = Qt.CheckState.Checked
UNCHECKED = Qt.CheckState.Unchecked


@pytest.fixture
def window(qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> Iterator[MainWindow]:
    previous = QApplication.palette()
    widget = MainWindow()
    monkeypatch.setattr(QMessageBox, "exec", lambda self: CANCEL)
    qtbot.addWidget(widget, before_close_func=lambda _: widget.session.new_project())
    widget.resize(1320, 890)
    widget.show()
    QApplication.processEvents()
    try:
        yield widget
    finally:
        widget.session.new_project()
        widget.drivers.refresh()
        QApplication.setPalette(previous)


def _start(w: MainWindow, full: bool = False) -> Project:
    definition = DriverDefinition()
    if full:
        rows = [
            AcousticMeasurement(
                [25],
                [90],
                angle_deg=a,
                plane=p,
                metadata=MeasurementMetadata(original_filename=f"File{i}"),
            )
            for i, (p, a) in enumerate(
                [(H, 100), (V, 0), (None, 5), (H, -2), (H, 0), (None, None), (H, 10)]
            )
        ]
        definition = DriverDefinition(
            acoustic_measurements=rows,
            impedance_measurement=ImpedanceMeasurement([3], [2]),
        )
    project = Project(
        drivers=[
            ProjectDriver(name="Twin", definition=definition),
            ProjectDriver(name="Twin", definition=DriverDefinition()),
        ]
    )
    w.session._project = project
    w.session.simulation.refresh(project)
    w.drivers.refresh()
    w.drivers_button.click()
    w.drivers.measurements.splitter.setSizes([350, 400])
    QApplication.processEvents()
    return project


def _dialog(w: MainWindow) -> MeasurementDialog:
    QApplication.processEvents()
    (dialog,) = [d for d in w.findChildren(MeasurementDialog) if d.isVisible()]
    return dialog


def _cell(table: QTableWidget, row: int, column: int) -> QTableWidgetItem:
    item = table.item(row, column)
    assert item is not None
    return item


def _data(tmp_path: Path, name: str, content: bytes = b"10 85 0\n20 87 30") -> Path:
    p = tmp_path / name
    p.write_bytes(content)
    return p


def test_empty_disabled_actions_and_cancel(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    window.drivers_button.click()
    area = window.drivers.measurements
    assert all(not b.isEnabled() for page in area.pages for b in page.buttons.values())
    assert all(not page.acceptDrops() for page in area.pages)
    window.drivers.buttons["new"].click()
    before = window.session.project
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a: ("", ""))
    monkeypatch.setattr(QFileDialog, "getOpenFileNames", lambda *a: ([], ""))
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *a: "")
    for i in range(3):
        area.tabs.setCurrentIndex(i)
        page = area.pages[i]
        assert not page.buttons["delete"].isEnabled()
        assert ("folder" in page.buttons) == (i != 2)
        for b in page.buttons.values():
            assert not b.icon().isNull() and b.toolTip()
            b.click()
    assert window.session.project is before and not window.findChildren(
        MeasurementDialog
    )


@pytest.mark.parametrize("tab", [0, 1])
@pytest.mark.parametrize("folder", [True, False])
def test_picker_target_preview_keyboard_and_inventory(
    window: MainWindow,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    tab: int,
    folder: bool,
) -> None:
    before = _start(window)
    a = _data(tmp_path, "z_90.frd")
    b = _data(tmp_path, "other.frd", b"10 94")
    area = window.drivers.measurements
    area.tabs.setCurrentIndex(tab)
    page = area.pages[tab]
    monkeypatch.setattr(
        QFileDialog, "getOpenFileNames", lambda *a_: ([str(a), str(b)], "")
    )
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *a_: str(tmp_path))
    QTest.keyClick(page.buttons["folder" if folder else "files"], Qt.Key.Key_Space)
    d = _dialog(window)
    assert (
        d.plan.target.driver is before.drivers[0] and d.plan.group.plane is [H, V][tab]
    )
    assert not d.advanced.isVisible() and not d.submit.isEnabled()
    index = d.plan.names.index(b.name)
    d.table.setCurrentCell(index, 2)
    d.table.editItem(_cell(d.table, index, 2))
    editor = d.table.findChild(QLineEdit)
    assert editor is not None
    QTest.keyClicks(editor, "-3,75")
    QTest.keyClick(editor, Qt.Key.Key_Return)
    QApplication.processEvents()
    assert d.submit.isEnabled() and d.plan.rows[index].angle == -3.75
    _cell(d.table, index, 2).setText("90")
    assert not d.submit.isEnabled()
    d.table.setCurrentCell(index, 0)
    QTest.keyClick(d.table, Qt.Key.Key_Space)
    assert d.submit.isEnabled() and not d.plan.rows[index].included
    b.unlink()
    QTest.keyClick(d.table, Qt.Key.Key_Space)
    assert not d.submit.isEnabled()
    _cell(d.table, 1 - index, 2).setText("0")
    assert d.submit.isEnabled()
    d.submit.click()
    assert window.session.modified and window.isWindowModified()
    assert page.table.rowCount() == 2 and "0° present" in page.summary.text()
    assert [_cell(page.table, 0, j).text() for j in range(4)] == [
        "0.0°",
        a.name,
        "Yes",
        "2",
    ]
    assert [_cell(page.table, 1, j).text() for j in range(4)] == [
        "90.0°",
        b.name,
        "No",
        "1",
    ]
    assert area.pages[1 - tab].table.rowCount() == 0
    assert window.session.project.drivers[1] is before.drivers[1]
    window.workspace.click()
    window.drivers_button.click()
    assert page.table.rowCount() == 2 and len(area.response.plot.listDataItems()) == 2
    monkeypatch.setattr(
        QMessageBox, "exec", lambda self: int(QMessageBox.StandardButton.Discard)
    )
    window._new_project()
    assert (
        not window.session.modified and not page.target and page.table.rowCount() == 0
    )


# The integer overload is required by Qt 6.11 and deprecated in Qt 6.12.
_EnterPosition = QPointF if QLibraryInfo.version().minorVersion() >= 12 else QPoint


def _drag(urls: list[QUrl]) -> tuple[QMimeData, QDragEnterEvent, QDropEvent]:
    data = QMimeData()
    data.setUrls(urls)
    args = (
        Qt.DropAction.CopyAction,
        data,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    return (
        data,
        QDragEnterEvent(_EnterPosition(2, 2), *args),
        QDropEvent(QPointF(2, 2), *args),
    )


@pytest.mark.parametrize("tab,folder", [(0, True), (1, False), (2, False)])
def test_local_drop_imports_once(
    window: MainWindow, tmp_path: Path, tab: int, folder: bool
) -> None:
    before = _start(window)
    f = _data(tmp_path, "a.zma" if tab == 2 else "v_0.frd")
    area = window.drivers.measurements
    area.tabs.setCurrentIndex(tab)
    page = area.pages[tab]
    data, enter, drop = _drag([QUrl.fromLocalFile(str(tmp_path if folder else f))])
    QApplication.sendEvent(page, enter)
    assert enter.isAccepted() and data.hasUrls()
    QApplication.sendEvent(page, drop)
    assert drop.isAccepted() and window.session.project is not before
    assert page.table.rowCount() == 1 and not window.findChildren(MeasurementDialog)
    window.session.undo()
    assert not window.session.modified and window.session.project is before


@pytest.mark.parametrize(
    "bad",
    ["remote", "network", "mixed", "multiple", "folder", "expired", "unsupported"],
)
def test_invalid_drop_reports_problem(
    window: MainWindow, tmp_path: Path, bad: str
) -> None:
    before = _start(window)
    area = window.drivers.measurements
    area.tabs.setCurrentIndex(2)
    page = area.pages[2]
    file = _data(tmp_path, "a.zma")
    urls = [QUrl.fromLocalFile(str(file))]
    if bad == "remote":
        urls.append(QUrl("https://example.invalid/a.zma"))
    elif bad == "network":
        urls = [QUrl("file://remote/mnt/scan.zma")]
    elif bad == "mixed":
        urls.append(QUrl.fromLocalFile(str(tmp_path)))
    elif bad == "multiple":
        urls *= 2
    elif bad == "folder":
        urls = [QUrl.fromLocalFile(str(tmp_path))]
    elif bad == "unsupported":
        urls = [QUrl.fromLocalFile(str(tmp_path / "acoustic.frd"))]
    data, enter, drop = _drag(urls)
    page.dragEnterEvent(enter)
    if bad in ("remote", "network"):
        assert not enter.isAccepted()
    else:
        assert enter.isAccepted()
        if bad == "expired":
            window.drivers.list.setCurrentRow(1)
        page.dropEvent(drop)
    assert data.hasUrls() and window.statusBar().currentMessage()
    assert not window.findChildren(MeasurementDialog)
    assert window.session.project is before and not window.session.modified


def test_advanced_settings_are_deliberate(window: MainWindow, tmp_path: Path) -> None:
    _start(window)
    first = _data(
        tmp_path, "a_0.frd", b"11 81 0\n12 82 1\n13 83 2\n14 84 3\n15 85 4\n16 100 1"
    )
    second = _data(tmp_path, "b_2.csv", b"SPL;Hz;Phase (\xb0)\n82,5;12;20")
    page = window.drivers.measurements.pages[0]
    page.dropped.emit([first, second])
    d = _dialog(window)
    assert d.toggle.isChecked() and d.table.currentRow() == 1
    d.table.setCurrentCell(0, 1)
    panel = d.advanced
    assert "auto" in panel.sample.toPlainText()
    QTest.keyClicks(panel.inputs["distance"], "1.2")
    d.table.setCurrentCell(1, 1)
    panel.scope.setCurrentIndex(1)
    for k, v in [
        ("encoding", "cp1252"),
        ("delimiter", ";"),
        ("header", "yes"),
        ("decimal_separator", ","),
        ("mapping", "manual"),
    ]:
        combo = panel.selectors[k]
        combo.setCurrentIndex(combo.findData(v))
    for k, v in [
        ("frequency", "2"),
        ("magnitude", "1"),
        ("phase", "3"),
        ("notes", "original"),
    ]:
        QTest.keyClicks(panel.inputs[k], v)
    assert (
        "[2] Hz" in panel.sample.toPlainText()
        and "explicit" in panel.sample.toPlainText()
    )
    assert d.submit.isEnabled()
    d.table.setCurrentCell(0, 1)
    d.toggle.click()
    assert (
        d.plan.rows[0].preview
        and "delimiter" in d.plan.rows[0].preview.settings.inferred
    )
    d.submit.click()
    assert not window.session.modified and d.isVisible() and not d.submit.isEnabled()
    assert "a_0.frd:6:1" in d.info.toPlainText()
    assert not _cell(d.table, 0, 1).icon().isNull()
    assert d.toggle.isChecked()
    combo = panel.selectors["delimiter"]
    combo.setCurrentIndex(combo.findData("whitespace"))
    assert d.submit.isEnabled()
    d.submit.click()
    a, b = window.session.project.drivers[0].definition.acoustic_measurements
    assert a.spl_db[-1] == 100 and b.spl_db[0] == 82.5
    assert a.metadata and b.metadata and b.metadata.notes == "original"
    assert a.metadata.distance_m == b.metadata.distance_m == 1.2


@pytest.mark.parametrize("tab", [0, 2])
def test_replacement_is_explicit(
    window: MainWindow, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, tab: int
) -> None:
    before = _start(window, True)
    area = window.drivers.measurements
    area.tabs.setCurrentIndex(tab)
    page = area.pages[tab]
    path = _data(tmp_path, "new.zma" if tab else "new_0.frd")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a: (str(path), ""))
    monkeypatch.setattr(QFileDialog, "getOpenFileNames", lambda *a: ([str(path)], ""))
    page.buttons["files"].click()
    d = _dialog(window)
    assert d.table.isColumnHidden(2) == bool(tab)
    assert not d.submit.isEnabled()
    _cell(d.table, 0, 4).setCheckState(CHECKED)
    assert d.submit.isEnabled() and "1 replacement" in d.summary.text()
    _cell(d.table, 0, 4).setCheckState(UNCHECKED)
    assert not d.submit.isEnabled() and window.session.project is before
    _cell(d.table, 0, 4).setCheckState(CHECKED)
    d.submit.click()
    assert window.session.modified and path.exists()
    assert page.target
    m = page.target.records()[-1 if tab else 4]
    assert m.metadata and m.metadata.original_filename == path.name
    assert len(page.target.records()) == 8


def test_keyboard_range_and_control_selection_sorted_removal(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = _start(window, True)
    page = window.drivers.measurements.pages[0]
    t = page.table
    t.setFocus()
    t.setCurrentCell(0, 0)
    QTest.keyClick(t, Qt.Key.Key_Down, Qt.KeyboardModifier.ShiftModifier)
    assert page.selected() == {3, 4}
    QTest.mouseClick(
        t.viewport(),
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.ControlModifier,
        t.visualItemRect(_cell(t, 3, 0)).center(),
    )
    assert page.selected() == {3, 4, 0}
    page.menu.aboutToShow.emit()
    action = page.menu.actions()[0]
    action.trigger()
    assert window.session.project is before and not window.session.modified

    def confirm(box: QMessageBox) -> int:
        assert box.defaultButton() == box.button(QMessageBox.StandardButton.Cancel)
        assert "Twin" in box.text() and "Selected (Horizontal)" in box.text()
        assert "remove: 3" in box.text()
        assert {line.split(" · ")[-1] for line in box.detailedText().splitlines()} == {
            "File3",
            "File4",
            "File0",
        }
        return YES

    monkeypatch.setattr(QMessageBox, "exec", confirm)
    action.trigger()
    assert page.selected() == set() and "0° absent" in page.summary.text()
    assert t.rowCount() == 1 and _cell(t, 0, 1).text() == "File6"
    assert window.isWindowModified()


@pytest.mark.parametrize(
    "tab,action,removed",
    [
        (0, 0, {3}),
        (0, 1, {3, 4, 0, 6}),
        (1, 1, {1}),
        (2, 0, {-1}),
        (3, 1, {2, 5}),
        (3, -1, set(range(-1, 7))),
    ],
)
def test_remove_scopes(
    window: MainWindow,
    monkeypatch: pytest.MonkeyPatch,
    tab: int,
    action: int,
    removed: set[int],
) -> None:
    before = _start(window, True)
    area = window.drivers.measurements
    area.tabs.setCurrentIndex(tab)
    page = area.pages[tab]
    assert page.target
    records = page.target.records()
    if tab == 3:
        assert set(page.buttons) == {"delete"} and not page.acceptDrops()
    page.table.setCurrentCell(0, 0)
    page.menu.aboutToShow.emit()
    actions = page.menu.actions()
    assert len(actions) == (3 if tab == 2 else 4)

    def confirm(box: QMessageBox) -> int:
        assert actions[action].text() in box.text()
        assert f"remove: {len(removed)}" in box.text()
        assert len(box.detailedText().splitlines()) == len(removed)
        return YES

    monkeypatch.setattr(QMessageBox, "exec", confirm)
    actions[action].trigger()
    assert window.session.modified and page.target
    assert set(page.target.records().values()) == {
        v for i, v in records.items() if i not in removed
    }
    assert area.tabs.isTabVisible(3) == (2 not in removed)
    assert window.session.project.drivers[1] is before.drivers[1]


@pytest.mark.parametrize(
    "change", ["driver", "tab", "workspace", "project", "reselect"]
)
def test_stale_preview_cannot_commit(
    window: MainWindow, tmp_path: Path, change: str
) -> None:
    _start(window)
    area = window.drivers.measurements
    area.pages[0].dropped.emit([_data(tmp_path, "a_1.txt", b"Hz SPL\n1.000 84")])
    d = _dialog(window)
    d.advanced.selectors["decimal_separator"].setCurrentIndex(1)
    assert d.submit.isEnabled()
    if change in ("driver", "reselect"):
        window.drivers.list.setCurrentRow(1)
        if change == "reselect":
            window.drivers.list.setCurrentRow(0)
    elif change == "project":
        window._new_project()
    elif change == "tab":
        area.tabs.setCurrentIndex(1)
    else:
        window.workspace.click()
    before = window.session.project
    d.submit.click()
    assert not window.session.modified and window.session.project is before
    assert not d.submit.isEnabled()
    d.reject()


@pytest.mark.parametrize("change", ["selection", "driver", "project", "before_trigger"])
def test_stale_confirmation(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    before = _start(window, True)
    page = window.drivers.measurements.pages[0]
    page.table.setCurrentCell(0, 0)
    page.menu.aboutToShow.emit()
    if change == "before_trigger":
        page.table.setCurrentCell(1, 0)

    def confirm(box: QMessageBox) -> int:
        assert change != "before_trigger"
        if change == "selection":
            page.table.setCurrentCell(1, 0)
        elif change == "driver":
            window.drivers.list.setCurrentRow(1)
        else:
            window._new_project()
        return YES

    monkeypatch.setattr(QMessageBox, "exec", confirm)
    page.menu.actions()[0].trigger()
    assert not window.session.modified
    if change == "project":
        assert not window.session.project.drivers
    else:
        assert window.session.project is before


def test_move_only_drop_is_rejected(window: MainWindow, tmp_path: Path) -> None:
    before = _start(window)
    page = window.drivers.measurements.pages[0]
    data = QMimeData()
    path = _data(tmp_path, "a_0.frd")
    data.setUrls([QUrl.fromLocalFile(str(path))])
    event = QDragEnterEvent(
        _EnterPosition(5, 5),
        Qt.DropAction.MoveAction,
        data,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    page.dragEnterEvent(event)
    assert not event.isAccepted() and path.exists()
    assert window.session.project is before and not window.findChildren(
        MeasurementDialog
    )


@pytest.mark.parametrize(
    "tab,description",
    [
        (0, "Horizontal Measurements"),
        (1, "Vertical Measurements"),
        (2, "Impedance Measurement"),
    ],
)
def test_review_title_and_controls(
    window: MainWindow, tmp_path: Path, tab: int, description: str
) -> None:
    before = _start(window)
    area = window.drivers.measurements
    area.tabs.setCurrentIndex(tab)
    area.pages[tab].dropped.emit(
        [_data(tmp_path, "sample.zma" if tab == 2 else "sample_0.frd", b"20 invalid")]
    )
    d = _dialog(window)
    assert d.windowTitle() == f"Import {description} – Twin"
    assert d.plan.target.driver.driver_id == before.drivers[0].driver_id
    assert all(
        button.isVisible() == (tab != 2)
        for button in (d.select_all, d.deselect_all, d.replace_all)
    )
    assert not d.replace_all.isEnabled()
    d.reject()
    assert window.session.project is before and not window.session.modified


def test_inclusion_shortcuts_distinguish_skips_and_preserve_choices(
    window: MainWindow, tmp_path: Path
) -> None:
    before = _start(window, True)
    _data(tmp_path, "unrelated.zma")
    _data(tmp_path, "a_10.frd")
    path = _data(tmp_path, "b.frd", b"51 95\n103 91")
    area = window.drivers.measurements
    area.pages[0].dropped.emit([tmp_path])
    d = _dialog(window)
    assert not d.select_all.isEnabled() and d.deselect_all.isEnabled()
    assert (
        "2 included" in d.summary.text() and "2 unresolved issues" in d.summary.text()
    )
    assert "1 skipped" in d.summary.text() and "0 excluded" in d.summary.text()
    _cell(d.table, 1, 2).setText("3,25")
    d.toggle.click()
    QTest.keyClicks(d.advanced.inputs["distance"], "1.5")
    d.table.setCurrentCell(1, 1)
    d.advanced.scope.setCurrentIndex(1)
    QTest.keyClicks(d.advanced.inputs["reference"], "kept")
    d.replace_all.click()
    assert d.submit.isEnabled()
    path.write_bytes(b"bad")
    QTest.keyClick(d.deselect_all, Qt.Key.Key_Space)
    assert "0 included" in d.summary.text() and "2 excluded" in d.summary.text()
    assert "1 skipped" in d.summary.text() and "0 replacements" in d.summary.text()
    assert not d.submit.isEnabled() and not d.replace_all.isEnabled()
    assert not d.deselect_all.isEnabled()
    d.select_all.click()
    assert not d.submit.isEnabled() and "1 unresolved issue" in d.summary.text()
    assert not d.plan.rows[0].replacing and d.plan.rows[1].angle == 3.25
    assert d.advanced.inputs["reference"].text() == "kept"
    assert window.session.project is before and not window.session.modified
    d.replace_all.click()
    d.submit.click()
    (added,) = [
        m
        for m in window.session.project.drivers[0].definition.acoustic_measurements
        if m.angle_deg == 3.25
    ]
    assert added.metadata and added.metadata.origin
    assert added.metadata.origin.content == b"51 95\n103 91"
    assert added.metadata.distance_m == 1.5 and added.metadata.reference == "kept"
    assert any(
        item.getData()[1].tolist() == [95, 91]
        for item in area.response.plot.listDataItems()
    )


def test_bulk_consent_excludes_ambiguous_and_invalid_positions(
    window: MainWindow, tmp_path: Path
) -> None:
    before = _start(window, True)
    page = window.drivers.measurements.pages[0]
    page.dropped.emit(
        [
            _data(tmp_path, "a_0.frd"),
            _data(tmp_path, "b_-0.frd"),
            _data(tmp_path, "c_100.frd"),
            _data(tmp_path, "d_10.frd"),
            _data(tmp_path, "bad_-2.frd", b"37 inf"),
            _data(tmp_path, "free_20.frd"),
        ]
    )
    d = _dialog(window)
    _cell(d.table, 3, 0).setCheckState(UNCHECKED)
    assert set(d.plan.eligible_replacements) == {2}
    assert not _cell(d.table, 2, 1).icon().isNull()
    d.replace_all.click()
    assert _cell(d.table, 2, 1).icon().isNull()
    assert [r.index for r in d.plan.rows if r.replacing] == [2]
    assert not d.replace_all.isEnabled() and not d.submit.isEnabled()
    assert all(
        any(e.code == "duplicate_angle" for e in r.issues) for r in d.plan.rows[:2]
    )
    _cell(d.table, 1, 0).setCheckState(UNCHECKED)
    _cell(d.table, 3, 0).setCheckState(CHECKED)
    assert set(d.plan.eligible_replacements) == {0, 3}
    _cell(d.table, 2, 2).setText("-2")
    assert not any(r.replacing for r in d.plan.rows)
    _cell(d.table, 4, 0).setCheckState(UNCHECKED)
    assert set(d.plan.eligible_replacements) == {0, 2, 3}
    assert not d.submit.isEnabled()
    d.replace_all.click()
    assert d.submit.isEnabled() and "3 replacements" in d.summary.text()
    assert window.session.project is before and not window.session.modified
    d.cancel.click()
    assert window.session.project is before and not window.session.modified


def test_atomic_bulk_replacement_and_plot_refresh(
    window: MainWindow, tmp_path: Path
) -> None:
    before = _start(window, True)
    area = window.drivers.measurements
    page = area.pages[0]
    old = area.response.plot.listDataItems()
    original_z = area.impedance.plot.listDataItems()
    page.dropped.emit(
        [
            _data(tmp_path, "a_0.frd", b"21 81\n43 91"),
            _data(tmp_path, "b_10.frd", b"30 77\n60 99"),
            _data(tmp_path, "c_100.frd", b"20 85\n22 86\n24 87\n26 88\n28 89\n27 90"),
        ]
    )
    d = _dialog(window)
    assert not d.submit.isEnabled()
    QTest.keyClick(d.replace_all, Qt.Key.Key_Space)
    assert d.submit.isEnabled() and "3 replacements" in d.summary.text()
    d.submit.click()
    assert "c_100.frd:6:1" in d.info.toPlainText()
    assert window.session.project is before and not window.session.modified
    assert area.response.plot.listDataItems() == old
    assert not d.submit.isEnabled() and not d.replace_all.isEnabled()
    _cell(d.table, 2, 0).setCheckState(UNCHECKED)
    d.submit.click()
    assert window.session.modified and not d.isVisible()
    new = area.response.plot.listDataItems()
    assert len(new) == 4 and len(set(new) & set(old)) == 2
    assert sorted(tuple(item.getData()[1]) for item in new) == [
        (77, 99),
        (81, 91),
        (90,),
        (90,),
    ]
    assert area.impedance.plot.listDataItems() == original_z
    current = window.session.project.drivers[0].definition
    assert (
        current.acoustic_measurements[0]
        is before.drivers[0].definition.acoustic_measurements[0]
    )
    assert (
        current.acoustic_measurements[1]
        is before.drivers[0].definition.acoustic_measurements[1]
    )


def test_impedance_changes_preserve_acoustic_filter_and_removal_updates_plots(
    window: MainWindow, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _start(window, True)
    area = window.drivers.measurements
    page = area.pages[0]
    area.response.controls.plus.click()
    area.impedance.controls.minus.click()
    views = area.response.state, area.impedance.state
    page.table.setCurrentCell(1, 0)
    (selected,) = area.response.plot.listDataItems()
    assert selected.name().startswith("0.0°")
    area.tabs.setCurrentIndex(2)
    zpage = area.pages[2]
    zpage.dropped.emit([_data(tmp_path, "z.zma", b"51 8\n62 7")])
    d = _dialog(window)
    _cell(d.table, 0, 4).setCheckState(CHECKED)
    d.submit.click()
    (z,) = area.impedance.plot.listDataItems()
    assert z.getData()[1].tolist() == [8, 7] and not area.impedance.empty.isVisible()
    assert area.response.plot.listDataItems() == [selected]
    monkeypatch.setattr(QMessageBox, "exec", lambda self: YES)
    zpage.menu.aboutToShow.emit()
    zpage.menu.actions()[0].trigger()
    assert not area.impedance.plot.listDataItems() and area.impedance.empty.isVisible()
    assert area.response.plot.listDataItems() == [selected]
    area.tabs.setCurrentIndex(0)
    page.menu.aboutToShow.emit()
    page.menu.actions()[0].trigger()
    curves = area.response.plot.listDataItems()
    assert len(curves) == 3 and selected not in curves and not page.selected()
    page.menu.aboutToShow.emit()
    page.menu.actions()[1].trigger()
    assert area.response.empty.isVisible() and not area.response.plot.listDataItems()
    area.tabs.setCurrentIndex(3)
    assert len(area.response.plot.listDataItems()) == 2
    area.pages[3].menu.aboutToShow.emit()
    area.pages[3].menu.actions()[-1].trigger()
    assert not area.response.plot.listDataItems() and not area.tabs.isTabVisible(3)
    assert (area.response.state, area.impedance.state) == views


def test_show_all_from_impedance_preserves_view_and_project(window: MainWindow) -> None:
    project = _start(window, full=True)
    area = window.drivers.measurements
    page = area.pages[0]
    assert not area.show_all.isEnabled()
    assert area.response.caption.text() == "Horizontal · 4"
    axes = area.response.view.viewRange()
    impedance = area.impedance.plot.listDataItems()
    for diagram in (area.response, area.impedance):
        assert not diagram.toolTip() and not diagram.plot.toolTip()
    page.table.selectRow(0)
    assert area.response.caption.text() == "Horizontal · 1 of 4"
    area.tabs.setCurrentIndex(2)
    area.pages[2].table.selectRow(0)
    assert area.show_all.isEnabled()
    QTest.keyClick(area.show_all, Qt.Key.Key_Space)
    assert not area.show_all.isEnabled() and not page.selected()
    assert area.tabs.currentIndex() == 2 and area.pages[2].selected()
    assert area.response.caption.text() == "Horizontal · 4"
    assert len(area.response.plot.listDataItems()) == 4
    assert area.response.view.viewRange() == axes
    assert area.impedance.plot.listDataItems() == impedance
    assert window.drivers.editor.driver_id == project.drivers[0].driver_id
    assert window.session.project is project and not window.session.modified


def test_import_issues_on_unselected_rows(window: MainWindow, tmp_path: Path) -> None:
    project = _start(window)
    paths = [
        _data(tmp_path, "ok_0.frd"),
        _data(tmp_path, "bad_20.frd", b"100 invalid"),
        _data(tmp_path, "unknown.frd"),
    ]
    window.drivers.measurements.pages[0].dropped.emit(paths)
    dialog = _dialog(window)
    table = dialog.table
    labels = []
    for i in range(table.columnCount()):
        label = table.horizontalHeaderItem(i)
        assert label is not None
        labels.append(label.text())
    assert labels == ["Use", "Source file", "Angle (°)", "Angle from", "Replace"]
    assert table.currentRow() == 1 and not dialog.submit.isEnabled()
    table.setCurrentCell(0, 1)
    assert _cell(table, 0, 1).icon().isNull()
    assert "Preview only" in dialog.info.toPlainText()
    for row in (1, 2):
        file = _cell(table, row, 1)
        assert not file.icon().isNull()
        assert "Review required" in file.data(Qt.ItemDataRole.AccessibleTextRole)
        assert file.text() == paths[row].name
    table.setCurrentCell(1, 1)
    assert "invalid" in dialog.info.toPlainText()
    _cell(table, 2, 2).setText("30")
    assert _cell(table, 2, 1).icon().isNull()
    assert not dialog.submit.isEnabled()
    dialog.reject()
    assert window.session.project is project


@pytest.mark.parametrize(
    "filename,angle,label",
    [("ref.frd", 0, "Default"), ("ref_-15.frd", -15, "Filename")],
)
def test_single_angle_source(
    window: MainWindow, tmp_path: Path, filename: str, angle: int, label: str
) -> None:
    _start(window)
    page = window.drivers.measurements.pages[0]
    path = _data(tmp_path, filename)
    page.dropped.emit([path])
    (original,) = window.session.project.drivers[0].definition.acoustic_measurements
    assert original.angle_deg == angle and not window.findChildren(MeasurementDialog)
    page.dropped.emit([path])
    d = _dialog(window)
    assert not d.submit.isEnabled() and d.plan.rows[0].angle == angle
    assert _cell(d.table, 0, 3).text() == label
    _cell(d.table, 0, 2).setText("45")
    assert _cell(d.table, 0, 3).text() == "Edited"
    d.submit.click()
    kept, m = window.session.project.drivers[0].definition.acoustic_measurements
    assert kept is original and m.angle_deg == 45


@pytest.mark.parametrize("tab", [0, 1])
def test_direct_selection_is_atomic_and_persistent(
    window: MainWindow, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, tab: int
) -> None:
    window.session.add_driver()
    window.drivers_button.click()
    before = window.session.project
    area = window.drivers.measurements
    area.tabs.setCurrentIndex(tab)
    files = [
        _data(
            tmp_path,
            f"s_{a}.txt",
            b"Freq[Hz] dBSPL Phase[Deg]\n6.0000 41.923 -133.012\n7.5 42.013 +125.654",
        )
        for a in range(0, 91, 15)
    ]
    monkeypatch.setattr(
        QFileDialog, "getOpenFileNames", lambda *args: ([str(p) for p in files], "")
    )
    changes: list[int] = []
    area.changed.connect(lambda: changes.append(area.pages[tab].table.rowCount()))
    area.pages[tab].buttons["files"].click()
    assert changes == [7] and not window.findChildren(MeasurementDialog)
    assert len(list(area.response.samples())) == 7
    s = window.session
    s.undo()
    assert s.project is before
    s.redo()
    path = tmp_path / "import.lss"
    s.save(path)
    assert s.open_project(path)
    records = s.project.drivers[0].definition.acoustic_measurements
    assert [m.angle_deg for m in records] == list(range(0, 91, 15))
    for m in records:
        assert m.plane is [H, V][tab] and m.phase_deg is not None
        assert m.spl_db.tolist() == [41.923, 42.013]
        assert m.phase_deg.tolist() == [-133.012, 125.654]


def test_late_problem_keeps_whole_selection_and_original_bytes(
    window: MainWindow, tmp_path: Path
) -> None:
    before = _start(window)
    good = _data(tmp_path, "ok_0.frd")
    late = _data(
        tmp_path, "late_25.csv", b"Hz;SPL\n1;80\n2;81\n3;82\n4;83\n5;84\n6;100.000"
    )
    page = window.drivers.measurements.pages[0]
    page.dropped.emit([good, late])
    d = _dialog(window)
    assert window.session.project is before and not d.submit.isEnabled()
    assert len(d.plan.rows) == 2 and not d.plan.rows[0].issues
    assert d.table.currentRow() == 1 and d.advanced.isVisible()
    text = d.info.toPlainText()
    assert "late_25.csv:7:2" in text and "Point or Comma" in text
    assert "decimal_separator" not in text
    good.write_bytes(b"changed")
    d.advanced.scope.setCurrentIndex(1)
    decimal = d.advanced.selectors["decimal_separator"]
    decimal.setCurrentIndex(decimal.findData("."))
    assert d.submit.isEnabled()
    d.submit.click()
    a, b = window.session.project.drivers[0].definition.acoustic_measurements
    assert a.spl_db[0] == 85 and b.spl_db[-1] == 100
    window.session.undo()
    assert window.session.project is before


def test_cancel_review_leaves_driver_unchanged(
    window: MainWindow, tmp_path: Path
) -> None:
    before = _start(window)
    page = window.drivers.measurements.pages[0]
    page.dropped.emit([_data(tmp_path, "a_0.frd"), _data(tmp_path, "b_0.frd")])
    d = _dialog(window)
    _cell(d.table, 1, 2).setText("45")
    assert d.submit.isEnabled()
    QTest.keyClick(d, Qt.Key.Key_Escape)
    d.accept()
    assert window.session.project is before and not window.session.modified


@pytest.mark.parametrize("action", ["cancel", "stale", "success"])
def test_large_import_delayed_progress(
    window: MainWindow, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, action: str
) -> None:
    from threading import Event

    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QProgressDialog

    from loudspeakerstudio.application.measurement_import import ImportPlan

    before = _start(window)
    area = window.drivers.measurements
    path = _data(
        tmp_path, "large_0.frd", b"# " + b" " * (256 * 1024) + b"\n10 85\n20 86"
    )
    finished = Event()
    original = ImportPlan.validate

    def validate(plan: ImportPlan) -> DriverDefinition:
        definition = original(plan)
        assert finished.wait(5)
        return definition

    def on_progress() -> None:
        progress = QApplication.activeModalWidget()
        if not isinstance(progress, QProgressDialog):
            return
        timer.stop()
        if action == "cancel":
            progress.close()
        if action == "stale":
            area.tabs.setCurrentIndex(1)
        finished.set()

    timer = QTimer()
    timer.timeout.connect(on_progress)
    monkeypatch.setattr(ImportPlan, "validate", validate)
    timer.start(30)
    try:
        area.pages[0].dropped.emit([path])
    finally:
        timer.stop()
    assert finished.is_set() and window.isEnabled()
    assert not window.findChildren(MeasurementDialog)
    assert (window.session.project is before) == (action != "success")
    assert not any(d.isVisible() for d in window.findChildren(QProgressDialog))


def test_shared_axis_label_preserves_horizontal_filter(window: MainWindow) -> None:
    project = _start(window, True)
    driver = project.drivers[0]
    area = window.drivers.measurements
    page = area.pages[0]
    page.table.setCurrentCell(1, 0)
    (selected,) = area.response.plot.listDataItems()
    rows = list(driver.definition.acoustic_measurements)
    rows[1] = AcousticMeasurement([25], [82], plane=V, angle_deg=0)
    conflict = replace(
        driver, definition=replace(driver.definition, acoustic_measurements=rows)
    )
    for target, label in ((conflict, "0.0° · Conflict"), (driver, "0.0°")):
        window.session._apply(project.update_driver(target))
        area.show_driver(target)
        assert _cell(page.table, 1, 0).text() == label
        assert area.response.plot.listDataItems() == [selected]
