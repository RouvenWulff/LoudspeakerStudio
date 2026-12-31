"""Check native row ownership and dialog release without forcing collection."""

import weakref
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QApplication, QListWidget, QListWidgetItem
from pytestqt.qtbot import QtBot
from shiboken6.Shiboken import isValid
from simulation_examples import example
from test_comparison import wait
from test_component_properties import show
from test_enclosure_ui import window
from test_live_spatial import FRONT, fixture

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import DriverDefinition, ProjectDriver
from loudspeakerstudio.ui.drivers import _describe
from loudspeakerstudio.ui.graphics_dialog import GraphicsDialog


def test_preview_does_not_retain_its_dialog(qtbot: QtBot) -> None:
    w = show(qtbot, ProjectSession(fixture(1, FRONT)))
    wait(qtbot, w)
    for _ in range(3):
        dialog = GraphicsDialog(w)
        dialog.open()
        results = dialog.results
        retired = weakref.ref(dialog)
        dialog.reject()
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        assert not isValid(dialog)
        del dialog
        # Keeping an export job alive must not pin the window or its images.
        assert results.controller is None
        assert retired() is None


def test_native_row_items_released_on_project_change(
    qtbot: QtBot, tmp_path: Path
) -> None:
    w = window(qtbot, tmp_path)
    path = tmp_path / "rooms.lss"
    example(27).save(path)
    for _ in range(3):
        assert w.session.open_project(path)
        w.enclosure_button.click()
        e = w.enclosure
        e._select_design(1)
        layouts = (e.drivers.rows, e.inputs.rows)
        assert all(layout.count() for layout in layouts)
        widgets = []
        for layout in layouts:
            item = layout.itemAt(0)
            assert item is not None
            widget = item.widget()
            assert widget is not None
            widgets.append(widget)
        # Detached layout items can leak in PySide. A surviving Python
        # wrapper cannot establish whether a native QWidgetItem was freed.
        drivers, inputs = layouts
        with (
            patch.object(drivers, "removeWidget", wraps=drivers.removeWidget) as row,
            patch.object(inputs, "removeWidget", wraps=inputs.removeWidget) as field,
        ):
            e._select_design(4)
            row.assert_any_call(widgets[0])
            field.assert_any_call(widgets[1])
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        assert not any(map(isValid, widgets))
        w.session.new_project()


def test_rebuilt_driver_fields_forward_gesture_boundaries(
    qtbot: QtBot, tmp_path: Path
) -> None:
    w = window(qtbot, tmp_path)
    path = tmp_path / "fields.lss"
    example(27).save(path)
    assert w.session.open_project(path)
    w.enclosure_button.click()
    e = w.enclosure
    for _ in range(3):
        e._select_design(1)
        panel = e.inputs
        assert panel.driver_keys
        field = panel.inputs[panel.driver_keys[0]]
        retired = weakref.ref(field)
        with patch.object(
            w.session, "gesture_boundary", wraps=w.session.gesture_boundary
        ) as notify:
            for active in (True, False):
                field.boundary.emit(active)
                notify.assert_called_once_with(active)
                assert w.session.history.continuous is active
                notify.reset_mock()
        e._select_design(4)
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        assert not isValid(field)
        del field
        assert retired() is None


def test_row_icon_matches_driver_and_scale(qtbot: QtBot) -> None:
    view = QListWidget()
    qtbot.addWidget(view)
    item = QListWidgetItem(view)
    item.setData(Qt.ItemDataRole.UserRole + 1, True)
    driver = ProjectDriver(
        name="Bass", definition=DriverDefinition(classification="Woofer")
    )
    _describe(item, driver)
    original = item.icon().cacheKey()
    assert original
    _describe(item, replace(driver, name="Renamed"))
    assert item.icon().cacheKey() == original and "Renamed" in item.text()
    changed = replace(driver, definition=DriverDefinition(classification="Tweeter"))
    _describe(item, changed)
    other = item.icon().cacheKey()
    assert other != original
    with patch.object(view, "devicePixelRatioF", return_value=1.5):
        _describe(item, changed)
        hi = item.icon().cacheKey()
        assert hi != other
        _describe(item, changed)
        assert item.icon().cacheKey() == hi
    _describe(item, changed)
    assert item.icon().cacheKey() != hi
    assert item.data(Qt.ItemDataRole.UserRole + 1) is True
