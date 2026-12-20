"""Local toolbar preference across independent editors and real wired moves."""

from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from test_component_properties import show
from test_wire_moves import series_pair
from test_wiring import node, pin
from test_wiring_ui import ALT, KEY, LEFT, RIGHT

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.schematic import SchematicCanvas, scene_point

MODE = "schematic/movementMode"


def check_mode(canvas: SchematicCanvas, disconnect: bool) -> None:
    assert canvas.view.disconnect_mode is disconnect
    assert canvas.tools.modes[disconnect].isChecked()
    assert not canvas.tools.modes[not disconnect].isChecked()


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "obsolete",
        "KEEP",
        "keep ",
        True,
        17,
        ["keep"],
        ["disconnect"],
        {"mode": "keep"},
    ],
)
def test_safe_default(qtbot: QtBot, tmp_path: Path, value: object) -> None:
    path = tmp_path / "isolated.ini"
    store = QSettings(str(path), QSettings.Format.IniFormat)
    if value is not None:
        store.setValue(MODE, value)
    canvas = SchematicCanvas(store)
    qtbot.addWidget(canvas)
    check_mode(canvas, True)
    store.sync()
    if value is None:
        assert not path.exists()
    else:
        assert store.value(MODE) == value


def test_first_wired_drag(qtbot: QtBot) -> None:
    source, uid, _ = series_pair(5)
    s = ProjectSession(source.project)
    w = show(qtbot, s)
    canvas = w.crossover.canvas
    check_mode(canvas, True)
    v = canvas.view
    start = v.mapFromScene(scene_point((12, 3)))
    end = v.mapFromScene(scene_point((12, 9)))
    QTest.mousePress(v.viewport(), LEFT, pos=start)
    QTest.mouseMove(v.viewport(), end)
    assert v.dragging and v.detaching
    QTest.mouseRelease(v.viewport(), LEFT, pos=end)
    assert s.modified
    assert all(node(s, terminal) is None for terminal in (pin(uid), pin(uid, True)))
    assert not w.files.settings.contains(MODE)


@pytest.mark.parametrize("value", ["keep", "disconnect"])
def test_restore_without_writing(qtbot: QtBot, tmp_path: Path, value: str) -> None:
    store = QSettings(str(tmp_path / "existing.ini"), QSettings.Format.IniFormat)
    store.setValue(MODE, value)
    store.sync()
    with patch.object(store, "setValue", wraps=store.setValue) as write:
        canvas = SchematicCanvas(store)
        qtbot.addWidget(canvas)
        check_mode(canvas, value == "disconnect")
        write.assert_not_called()


@pytest.mark.parametrize("disconnect", [True, False])
@pytest.mark.parametrize("option", [True, False])
def test_restored_wired_move(qtbot: QtBot, disconnect: bool, option: bool) -> None:
    source, uid, _ = series_pair(5)
    project = source.project
    first = show(qtbot, ProjectSession(project))
    store = first.files.settings
    store.setValue("unrelated", "preserved")
    canvas = first.crossover.canvas
    check_mode(canvas, True)
    with (
        patch.object(first.session.simulation, "refresh") as simulation,
        patch.object(first.results, "refresh") as results,
        patch.object(first.results.live, "submit") as spatial,
    ):
        QTest.mouseClick(canvas.tools.modes[disconnect], LEFT)
        assert store.value(MODE) == ("disconnect" if disconnect else "keep")
        simulation.assert_not_called()
        results.assert_not_called()
        spatial.assert_not_called()
    check_mode(canvas, disconnect)
    assert first.session.project is project and not first.session.modified
    store.sync()
    assert first.close()

    s = ProjectSession(project)
    w = show(qtbot, s)
    w.resize(1440, 1000)
    QApplication.processEvents()
    assert w.files.settings is not store
    canvas = w.crossover.canvas
    check_mode(canvas, disconnect)
    expected = "disconnect" if disconnect else "keep"
    assert w.files.settings.value(MODE) == expected
    assert w.files.settings.value("unrelated") == "preserved"
    v = canvas.view
    port = v.viewport()
    start = v.mapFromScene(scene_point((12, 3)))
    end = v.mapFromScene(scene_point((12, 9)))
    QTest.mousePress(port, LEFT, pos=start)
    QTest.mouseMove(port, v.mapFromScene(scene_point((12, 6))))
    assert v.detaching is disconnect
    QTest.keyPress(v, KEY.Key_Alt)
    QTest.mouseMove(port, end)
    assert v.moving == uid and v.dragging
    assert v.detaching is not disconnect
    check_mode(canvas, disconnect)
    assert w.files.settings.value(MODE) == expected
    QTest.keyRelease(v, KEY.Key_Alt)
    assert v.moving == uid and v.detaching is disconnect
    QTest.keyClick(v, KEY.Key_Escape)
    QTest.mouseRelease(port, LEFT, pos=end)
    assert s.project is project and not s.modified

    mods = ALT if option else Qt.KeyboardModifier.NoModifier
    QTest.mousePress(port, LEFT, mods, start)
    QTest.mouseMove(port, end)
    QTest.mouseRelease(port, LEFT, mods, end)
    assert s.modified
    QTest.mouseClick(port, RIGHT, pos=end)
    assert v.menu.actions()
    v.menu.close()
    for terminal in (pin(uid), pin(uid, True)):
        assert (node(s, terminal) is None) == (disconnect ^ option)
    check_mode(canvas, disconnect)
    assert w.files.settings.value(MODE) == expected


@pytest.mark.parametrize("disconnect", [True, False])
def test_preference_follows_editor(
    qtbot: QtBot, tmp_path: Path, disconnect: bool
) -> None:
    s = ProjectSession()
    w = show(qtbot, s)
    canvas = w.crossover.canvas
    QTest.mouseClick(canvas.tools.modes[disconnect], LEFT)
    root = s.project.active_version.version_id
    s.duplicate_version()
    check_mode(canvas, disconnect)
    s.activate_version(root)
    s.save(tmp_path / "original.lss")
    s.new_project()
    check_mode(canvas, disconnect)
    assert s.open_project(tmp_path / "original.lss")
    w.drivers_button.click()
    w.workspace.click()
    w.apply_theme(LIGHT)
    w.apply_theme(DARK)
    w.reset_diagrams.trigger()
    check_mode(canvas, disconnect)
    assert not s.modified
    independent = SchematicCanvas()
    qtbot.addWidget(independent)
    check_mode(independent, True)
