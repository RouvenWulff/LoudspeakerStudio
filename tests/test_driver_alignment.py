"""Compare visible driver controls in main-window coordinates."""

from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, QSize, Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QStyle,
    QStyleOptionComboBox,
    QToolButton,
    QWidget,
)
from pytestqt.qtbot import QtBot
from test_library_layout import sample

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import (
    AcousticMeasurement,
    DriverDefinition,
    MeasurementPlane,
    Project,
    ProjectDriver,
)
from loudspeakerstudio.persistence.library import Library
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme, header_height
from loudspeakerstudio.ui.driver_measurements import DriverMeasurements
from loudspeakerstudio.ui.driver_toolbar import DriverToolbar
from loudspeakerstudio.ui.main_window import MainWindow


def open_drivers(qtbot: QtBot, tmp_path: Path, populated: bool) -> MainWindow:
    definition = DriverDefinition(model="Empty")
    if populated:
        definition = sample("Studio")
        a = definition.acoustic_measurements[0]
        vertical = AcousticMeasurement(
            a.frequency_hz,
            a.spl_db,
            a.phase_deg,
            plane=MeasurementPlane.VERTICAL,
            angle_deg=0,
        )
        definition = replace(
            definition,
            acoustic_measurements=(*definition.acoustic_measurements, vertical),
        )
    db = Library(tmp_path / "alignment.db")
    db.save(definition)
    project = Project(drivers=(ProjectDriver(name="Test", definition=definition),))
    window = MainWindow(ProjectSession(project), library_path=db.path)
    qtbot.addWidget(window)
    window.resize(1440, 900)
    window.show()
    window.drivers_button.click()
    window.driver_tabs.setCurrentIndex(1)
    QApplication.processEvents()
    return window


def inventory(area: DriverMeasurements, populated: bool) -> dict[str, tuple[int, int]]:
    """Measure the tab underline in device pixels and widget spans in Qt units."""

    def span(widget: QWidget) -> tuple[int, int]:
        assert widget.isVisible()
        return widget.mapTo(area.window(), QPoint()).x(), widget.width()

    bar = area.tabs.tabBar()
    page = area.pages[bar.currentIndex()]
    bounds = {"tabs": span(area.tabs), "bar": span(bar), "stack": span(page.stack)}
    for index in range(3):
        rect = bar.tabRect(index)
        bounds[bar.tabText(index)] = span(bar)[0] + rect.x(), rect.width()
    image = bar.grab().toImage()
    start = round(span(bar)[0] * image.devicePixelRatio())
    # Sample inside the two-unit border, away from fractional pixel edges.
    y = round(bar.tabRect(bar.currentIndex()).bottom() * image.devicePixelRatio())
    line = [
        start + x
        for x in range(image.width())
        if image.pixelColor(x, y).name().upper() == area.theme.accent
    ]
    assert line
    bounds["underline"] = line[0], len(line)
    bounds.update({name: span(b) for name, b in page.buttons.items()})
    bounds[page.summary.text()] = span(page.summary)
    if not populated:
        bounds[page.empty.text()] = span(page.empty)
        return bounds
    table = page.table
    bounds["list"] = span(table)
    bounds["viewport"] = span(table.viewport())
    header = table.horizontalHeader()
    bounds["headers"] = span(header.viewport())
    for col in range(header.count()):
        item = table.horizontalHeaderItem(col)
        assert item
        bounds[item.text()] = (
            bounds["headers"][0] + header.sectionViewportPosition(col),
            header.sectionSize(col),
        )
    return bounds


@pytest.mark.parametrize("populated", [False, True])
def test_inventory_alignment(qtbot: QtBot, tmp_path: Path, populated: bool) -> None:
    w = open_drivers(qtbot, tmp_path, populated)
    library = w.library
    assert library
    project = w.drivers.measurements
    scrollbars = set()
    for width, height in ((1440, 900), (1920, 1080)):
        w.driver_tabs.setCurrentIndex(0)
        w.resize(width, height)
        if width == 1920:
            w.drivers.moveSplitter(436, 1)
            w.drivers.moveSplitter(1076, 2)
            project.splitter.moveSplitter(530, 1)
        for tab in range(3):
            pair = []
            for view, area in enumerate((project, library.measurements)):
                w.driver_tabs.setCurrentIndex(view)
                area.tabs.setCurrentIndex(tab)
                QApplication.processEvents()
                pair.append(inventory(area, populated))
                if populated:
                    bar = area.pages[tab].table.verticalScrollBar()
                    assert bar.isVisible() == (bar.maximum() > 0)
                    scrollbars.add(bar.isVisible())
            assert pair[0] == pair[1]
    if populated:
        assert scrollbars == {False, True}


def button_states(button: QToolButton, theme: Theme) -> list[QImage]:
    """Compare rendered padding, icon and all four sides of the focus border."""
    button.setFocus(Qt.FocusReason.TabFocusReason)
    QApplication.processEvents()
    assert button.hasFocus()
    images = []
    for hover, down in ((False, False), (True, False), (False, True), (True, True)):
        button.setAttribute(Qt.WidgetAttribute.WA_UnderMouse, hover)
        button.setDown(down)
        image = button.grab().toImage()
        edge = theme.accent_hover if hover else theme.accent
        assert image.width() == image.height()
        end = image.width() - 1
        for x, y in ((0, 0), (0, end), (end, 0), (end, end)):
            assert image.pixelColor(x, y).name().upper() == edge
        images.append(image)
    button.setDown(False)
    button.setAttribute(Qt.WidgetAttribute.WA_UnderMouse, False)
    assert images[0] != images[1] and images[0] != images[2]
    return images


@pytest.mark.parametrize("theme", [LIGHT, DARK])
def test_driver_headers(qtbot: QtBot, tmp_path: Path, theme: Theme) -> None:
    w = open_drivers(qtbot, tmp_path, True)
    library = w.library
    assert library
    w.apply_theme(theme)
    w.activateWindow()
    qtbot.waitUntil(w.isActiveWindow)
    for width, height in ((1440, 900), (820, 600)):
        w.resize(width, height)
        pair = []
        for view in range(2):
            workspace = library if view else w.drivers
            w.driver_tabs.setCurrentIndex(view)
            QApplication.processEvents()
            toolbar = workspace.findChild(DriverToolbar)
            assert (
                toolbar and toolbar.accessibleName() and workspace.list.accessibleName()
            )
            titles = workspace.findChildren(QLabel, "driverHeader")
            assert {title.text() for title in titles} == {
                "Driver Properties",
                "Measurements",
            }
            for header in (toolbar, *titles):
                assert header.height() == toolbar.height()
                if not (view and library.detail.compact):
                    assert (
                        header.mapTo(w, QPoint()).y() == toolbar.mapTo(w, QPoint()).y()
                    )
                image = header.grab().toImage()
                assert (
                    image.pixelColor(2, image.height() // 2).name().upper()
                    == theme.header
                )
                assert (
                    image.pixelColor(2, image.height() - 1).name().upper()
                    == theme.border
                )
            add = workspace.buttons["new"]
            side = header_height()
            assert toolbar.height() == side + 8
            gap = (
                workspace.buttons["delete"].x()
                - workspace.buttons["duplicate"].x()
                - side
            )
            assert gap == (4 if width == 1440 else 2)
            for button in toolbar.findChildren(QToolButton):
                assert button.size() == QSize(side, side)
                assert button.iconSize() == w.drivers.buttons["new"].iconSize()
                assert button.accessibleName() == button.toolTip()
                assert button.focusPolicy() == Qt.FocusPolicy.StrongFocus
                assert abs(2 * button.y() + side - toolbar.height()) <= 2
                assert toolbar.rect().contains(button.geometry())
            positions = [
                workspace.buttons[key].mapTo(w, QPoint())
                for key in ("new", "duplicate", "delete")
            ]
            pair.append((positions, button_states(add, theme)))
        assert pair[0][0] == pair[1][0]
        assert pair[0][1] == pair[1][1]


@pytest.mark.parametrize("width", [1440, 1560, 1920])
def test_initial_classification_fits(qtbot: QtBot, tmp_path: Path, width: int) -> None:
    window = open_drivers(qtbot, tmp_path, True)
    window.resize(width, 900)
    QApplication.processEvents()
    library = window.library
    assert library
    sizes = [library.sizes()[0], *library.detail.columns.sizes()]
    if width == 1920:
        assert sizes == [382, 725, 801]
    for tab, box in enumerate(
        (window.drivers.editor.classification, library.form.category)
    ):
        window.driver_tabs.setCurrentIndex(tab)
        QApplication.processEvents()
        assert window.drivers.sizes() == sizes
        assert box.isVisible() and box.findText("Passive Radiator") >= 0
        option = QStyleOptionComboBox()
        box.initStyleOption(option)
        field = box.style().subControlRect(
            QStyle.ComplexControl.CC_ComboBox,
            option,
            QStyle.SubControl.SC_ComboBoxEditField,
            box,
        )
        assert field.width() >= max(
            box.fontMetrics().horizontalAdvance(box.itemText(i))
            for i in range(box.count())
        )
        box.showPopup()
        QApplication.processEvents()
        view = box.view()
        assert view.isVisible() and view.viewport().width() >= view.sizeHintForColumn(0)
        box.hidePopup()
