"""Drive the native workspace with synthetic drivers and a private test library."""

from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox, QWidget
from pytestqt.qtbot import QtBot

from loudspeakerstudio.models import DriverDefinition
from loudspeakerstudio.models.enclosure import Principle, Role
from loudspeakerstudio.persistence.library import Library
from loudspeakerstudio.ui.appearance import DARK, LIGHT
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.simulation_picker import SimulationPicker


def choose(
    w: MainWindow, tab: int = 0, row: int = 0, *, change: bool = False
) -> SimulationPicker:
    e = w.enclosure
    picker = SimulationPicker(e, w.session, e.theme, w.library_path, change=change)
    picker.tabs.setCurrentIndex(tab)
    if tab == 0:
        picker.list.setCurrentRow(row)
    picker.submit()
    assert picker.result() == 1
    picker.deleteLater()
    return picker


def start(w: MainWindow) -> None:
    if not w.session.project.electrical_drivers:
        w.session.add_driver()
    choose(w)


def window(qtbot: QtBot, tmp_path: Path) -> MainWindow:
    w = MainWindow(
        settings=QSettings(str(tmp_path / "local.ini"), QSettings.Format.IniFormat),
        library_path=tmp_path / "test.db",
    )
    qtbot.addWidget(w, before_close_func=lambda _: w.session.new_project())
    w.resize(1440, 900)
    w.show()
    QApplication.processEvents()
    return w


@pytest.mark.parametrize("size", [(820, 600), (1440, 900), (1920, 1080)])
def test_empty_and_switching(
    qtbot: QtBot, tmp_path: Path, size: tuple[int, int]
) -> None:
    w = window(qtbot, tmp_path)
    w.resize(*size)
    e = w.enclosure
    w.enclosure_button.click()
    QApplication.processEvents()
    assert (
        e.empty.isVisible()
        and e.create_button.isVisible()
        and not e.details.isVisible()
    )
    assert e.tabs.currentIndex() == 0 and all(e.tabs.isTabEnabled(i) for i in range(3))
    assert [e.tabs.tabText(i) for i in range(e.tabs.count())] == [
        "Simulation",
        "Cabinet Designer",
        "Resonances",
    ]
    assert w.drivers_button.x() < w.enclosure_button.x() < w.workspace.x()
    assert all(
        x.isVisible() for x in (w.drivers_button, w.enclosure_button, w.workspace)
    )
    assert w.width() == size[0] and w.height() == size[1]
    widths = e.panes.sizes()
    assert widths[2] == 0 and all(widths[i] > 0 for i in (0, 1, 3))
    if size[0] >= 1440:
        assert widths == pytest.approx(
            [sum(widths) * x for x in (0.20, 0.25, 0, 0.55)], abs=2
        )
    assert not e.design_box.isVisible() and not hasattr(e, "variant")
    assert not e.legacy.isVisible()
    assert w.library is None and not (tmp_path / "test.db").exists()
    w.session.add_driver()
    w.session.save(tmp_path / "driver.lss")
    initial = w.session.project
    w.workspace.click()
    QApplication.processEvents()
    qtbot.waitUntil(lambda: not w.results.busy and not w.results.live.pending)
    count = len(w.findChildren(QWidget))
    model = w.session.simulation
    with patch.object(model, "refresh", wraps=model.refresh) as refresh:
        for _ in range(12):
            w.enclosure_button.click()
            assert not w.results.active
            w.workspace.click()
            QApplication.processEvents()
        assert w.results.active
        refresh.assert_not_called()
        assert len(w.findChildren(QWidget)) == count
        assert w.session.project is initial and not w.session.modified
        w.enclosure_button.click()
        choose(w)
        w.workspace.click()
        refresh.assert_not_called()
    assert w.session.modified and w.session.project.enclosures.chamber


def test_manage_design(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    first = w.session.add_driver()
    second = w.session.add_from_library(
        DriverDefinition(model="PR", classification="Passive Radiator")
    )
    w.drivers.refresh(second)
    w.enclosure_button.click()
    e = w.enclosure
    e._command("new")
    with patch.object(QInputDialog, "getText", return_value=("Monitor", True)):
        e.browser.buttons["rename"].click()
    assert e.selection.driver == first
    c = e.designs.chamber
    assert c and c.instances[0].driver_id == first
    assert e.design_box.currentText().startswith("Monitor · ")
    assert not e.legacy.isVisible()
    e.principle.setCurrentIndex(2)
    assert e.radiators.isVisible()
    e.assign_existing(second, Role.RADIATOR)
    assert e.designs.variant and e.designs.variant.name == "Monitor"
    assert e.designs.chamber and e.designs.chamber.id == c.id
    assert e.designs.chamber.instances[-1].role == Role.RADIATOR
    saved = e.designs.chamber.instances
    e.principle.setCurrentIndex(1)
    assert e.principle.currentIndex() == 1
    assert e.designs.chamber.instances == saved
    assert saved[-1].id not in e.remove_buttons
    e.principle.setCurrentIndex(2)
    assert e.designs.chamber.instances == saved
    e.remove_buttons[e.designs.chamber.instances[-1].id].click()
    assert w.session.project.get_driver(second)
    e.principle.setCurrentIndex(1)
    assert e.designs.chamber.principle == Principle.REFLEX
    e.browser.buttons["duplicate"].click()
    assert e.design_box.count() == 2
    e.design_box.setCurrentIndex(0)
    assert e.designs.chamber.id == c.id
    assert e.designs.variant and len(e.designs.variant.chambers) == 1
    with patch.object(
        QMessageBox, "exec", return_value=QMessageBox.StandardButton.Cancel
    ):
        e.browser.buttons["delete"].click()
    assert e.design_box.count() == 2
    with patch.object(QMessageBox, "exec", return_value=QMessageBox.StandardButton.Yes):
        e.browser.buttons["delete"].click()
        assert e.design_box.count() == 1
    w.undo_action.trigger()
    assert e.design_box.count() == 2
    w.redo_action.trigger()
    assert e.design_box.count() == 1
    w.drivers_button.click()
    assert w.drivers.editor.driver_id == second
    w.drivers.refresh(first)
    with patch.object(QMessageBox, "exec", return_value=QMessageBox.StandardButton.Yes):
        w.drivers._remove()
    assert w.session.project.get_driver(first)


def test_library_copy_and_layout(qtbot: QtBot, tmp_path: Path) -> None:
    db = Library(tmp_path / "test.db")
    definition = DriverDefinition(model="Synthetic", classification="Woofer")
    db.save(definition)
    w = window(qtbot, tmp_path)
    w.enclosure_button.click()
    e = w.enclosure
    choose(w, 1)
    QApplication.processEvents()
    initial = e.panes.sizes()
    e.panes.moveSplitter(510, 1)
    sizes = e.panes.sizes()
    assert sizes != initial
    assert w.library is None
    assert e.isVisible() and e.designs.chamber
    uid = e.designs.chamber.instances[0].driver_id
    assert (
        w.session.project.get_driver(uid).definition.definition_id
        != definition.definition_id
    )
    assert w.session.project.get_driver(uid).library_id == definition.definition_id
    w.session.undo()
    assert not w.session.project.drivers and e.designs.chamber is None
    w.session.redo()
    for theme in (LIGHT, DARK):
        w.apply_theme(theme)
        w.drivers_button.click()
        assert w.drivers.isVisible()
        w.enclosure_button.click()
        assert e.panes.sizes() == sizes
    w.files.settings.sync()
    other = window(qtbot, tmp_path)
    other.enclosure_button.click()
    QApplication.processEvents()
    assert other.enclosure.panes.sizes() == sizes
    other._reset_layout()
    assert other.enclosure.panes.sizes() == initial


def test_schema_upgrade_warning(qtbot: QtBot, tmp_path: Path) -> None:
    w = window(qtbot, tmp_path)
    path = tmp_path / "old.lss"
    w.session.save(path)
    original = path.read_bytes()
    w.enclosure_button.click()
    start(w)

    def cancel(dialog: QMessageBox) -> int:
        assert "schema 16" in dialog.informativeText()
        default = dialog.defaultButton()
        assert default and default.text() == "Save As…"
        return int(QMessageBox.StandardButton.Cancel)

    with patch.object(QMessageBox, "exec", cancel):
        w.save_action.trigger()
    assert path.read_bytes() == original and w.session.modified


def test_measured_crossover_and_reference_survive(qtbot: QtBot, tmp_path: Path) -> None:
    from test_comparison import wait
    from test_live_spatial import FRONT, fixture

    from loudspeakerstudio.application.session import ProjectSession

    s = ProjectSession(fixture(1, FRONT))
    s.duplicate_version()
    s.set_reference()
    s.compare((s.project.crossover_versions.versions[0].version_id,))
    w = MainWindow(s, library_path=tmp_path / "unused.db")
    qtbot.addWidget(w, before_close_func=lambda _: s.new_project())
    w.show()
    w.workspace.click()
    QApplication.processEvents()
    wait(qtbot, w)
    versions = s.project.crossover_versions
    drivers = s.project.drivers
    reference = s.reference
    comparison = s.comparisons
    result = s.simulation.current
    with patch.object(s.simulation, "refresh", wraps=s.simulation.refresh) as refresh:
        w.enclosure_button.click()
        choose(w)
        w.workspace.click()
        QApplication.processEvents()
        refresh.assert_not_called()
    assert s.project.crossover_versions is versions
    assert s.project.drivers is drivers
    assert s.reference is reference and s.comparisons == comparison
    assert s.simulation.current is result
    w.enclosure_button.click()
    s.rename_driver(drivers[0].driver_id, "Changed in project")
    with patch.object(s.simulation, "refresh", wraps=s.simulation.refresh) as refresh:
        w.workspace.click()
        assert refresh.called
