"""State published on load must already be safe for synchronous consumers."""

from decimal import Decimal
from pathlib import Path

import pytest
from PySide6.QtCore import QSettings
from pytestqt.qtbot import QtBot
from test_extension import setup
from test_interactive_cabinet import example

from loudspeakerstudio.application import studies
from loudspeakerstudio.application.construction import add_airspace
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import elements
from loudspeakerstudio.models.enclosure import Role, VolumeDefinition, VolumeMode
from loudspeakerstudio.ui.main_window import MainWindow


@pytest.mark.parametrize("fail", [False, True])
def test_guard_before_callbacks(tmp_path: Path, fail: bool) -> None:
    p = tmp_path / "shared.lss"
    src = ProjectSession(example())
    src.edit_enclosure(add_airspace(src.project), "Share")
    src.edit_enclosure(
        src.project.enclosures.set_volume(
            VolumeDefinition(VolumeMode.NET, Decimal(".005"))
        ).assign(src.project.drivers[0].driver_id, Role.DRIVER),
        "Driver",
    )
    src.save(p)
    raw = p.read_bytes()
    s = ProjectSession()

    def observer() -> None:
        s.on_change = None
        assert s.path == s.geometry_original == p
        assert not s.modified and not s.history.past and not s.history.future
        if fail:
            raise RuntimeError("observer")
        with pytest.raises(OSError):
            s.save()

    s.on_change = observer
    if fail:
        with pytest.raises(RuntimeError, match="observer"):
            s.open_project(p)
    else:
        assert s.open_project(p)
    with pytest.raises(OSError):
        s.save()
    alias = p.with_name(p.name.upper())
    if not alias.exists():
        alias.hardlink_to(p)
    assert alias.samefile(p)
    with pytest.raises(OSError):
        s.save(alias)
    assert p.read_bytes() == raw


@pytest.mark.parametrize("page", [0, 1, 2])
@pytest.mark.parametrize("cabinet", [True, False])
def test_open_preserves_selection(
    qtbot: QtBot, tmp_path: Path, page: int, cabinet: bool
) -> None:
    s = ProjectSession()
    driver = s.add_driver()
    s.adopt_study(s.project, studies.select(s.project, driver), "Study")
    selected = s.project.enclosures.selected
    assert selected
    s.adopt_study(s.project, studies.cabinet(s.project), "Cabinet")
    if not cabinet:
        s.select_enclosure(selected)
    path = tmp_path / "selected.lss"
    s.save(path)
    w = MainWindow(
        settings=QSettings(str(tmp_path / "local.ini"), QSettings.Format.IniFormat),
        library_path=tmp_path / "db",
    )
    qtbot.addWidget(w)
    w.show()
    w.enclosure_button.click()
    w.enclosure.tabs.setCurrentIndex(page)
    received = []

    def record() -> None:
        received.append(w.session.project.enclosures.selected)
        w._refresh()

    w.session.on_change = record
    assert w.session.open_project(path)
    assert received == [s.project.enclosures.selected]
    assert not w.session.modified
    w.session.on_change = w._refresh
    w.session.save()
    check = ProjectSession()
    assert (
        check.open_project(path)
        and check.project.enclosures.selected == s.project.enclosures.selected
    )
    w.enclosure_button.click()
    variant = w.session.project.enclosures.variant
    assert variant and (variant.acoustic if page == 0 else variant.simulation is None)


def test_deleted_target_stays_inactive_on_restore(tmp_path: Path) -> None:
    s, uid, link, _ = setup()
    s.set_extension(uid, link)
    s.set_reference()
    s.edit_enclosure(s.project.enclosures.delete_variant(), "Delete")

    def check() -> None:
        current = elements(s.project)[0].extension
        assert current and not current.enabled and current.start_hz == link.start_hz
        assert not s.simulation.refresh(s.project).extended

    check()
    s.undo()
    assert elements(s.project)[0].extension == link
    s.redo()
    check()
    s.restore_reference()
    check()
    path = tmp_path / "inactive.lss"
    s.save(path)
    s.new_project()
    assert s.open_project(path)
    check()


def test_confirmation_limit_restores_previous_decisions(tmp_path: Path) -> None:
    from dataclasses import replace

    from test_acoustic import crossover
    from test_project_files import H

    from loudspeakerstudio.application.simulation import Confirmation, scope
    from loudspeakerstudio.models import AcousticMeasurement

    p, _ = crossover(2)
    drivers = tuple(
        replace(
            d,
            definition=replace(
                d.definition,
                acoustic_measurements=tuple(
                    AcousticMeasurement(
                        [50, 150], [80, 79], [1, 2], angle_deg=i, plane=H
                    )
                    for i in range(33)
                ),
            ),
        )
        for d in p.drivers
    )
    p = replace(p, drivers=drivers)
    for _ in range(31):
        p = p.duplicate_version(p.active_version.version_id)
    s = ProjectSession(p)
    for v in p.crossover_versions.versions:
        vp = p.activate_version(v.version_id)
        for i in range(32):
            s.simulation.context_choices[scope(vp, (H, i))] = Confirmation(reduced=True)
    path = tmp_path / "session.lss"
    s.save(path)
    assert s.open_project(path)
    old = s.state()
    s.simulation.direction = (H, 32)
    with pytest.raises(ValueError, match="1024"):
        s.simulation.confirm(s.project, Confirmation(reduced=True))
    assert s.state() == old and not s.modified and not s.history.past


def test_project_limit_rebinds_controls(qtbot: QtBot, tmp_path: Path) -> None:
    from unittest.mock import patch

    from PySide6.QtWidgets import QMessageBox
    from test_enclosure_ui import window

    from loudspeakerstudio.application.simulation import scope
    from loudspeakerstudio.persistence import project as storage

    source, owner, _, _ = setup()
    path = tmp_path / "limited.lss"
    source.save(path)
    w = window(qtbot, tmp_path)
    s = w.session
    assert s.open_project(path)
    w.crossover.canvas.symbols[owner].setSelected(True)
    editor = w.crossover.properties.extension
    before = s.state()
    with (
        patch.object(storage, "MAX_FILE", path.stat().st_size),
        qtbot.waitSignal(editor.rejected, timeout=500),
    ):
        editor.enable.click()
    assert not editor.enable.isChecked() and s.state() == before
    with (
        patch.object(storage, "MAX_FILE", path.stat().st_size),
        patch.object(QMessageBox, "warning") as warn,
    ):
        w.results._permit(scope(s.project, None), "reduced", True)
        warn.assert_called_once()
    assert s.state() == before
    w.drivers_button.click()
    measurements = w.drivers.measurements
    combo = measurements.pages[0].symmetry
    combo.setCurrentText("Enabled")
    combo.activated.emit(combo.currentIndex())
    s.save()
    before = s.state()
    with (
        patch.object(storage, "MAX_FILE", path.stat().st_size),
        qtbot.waitSignal(measurements.rejected, timeout=500),
    ):
        combo.setCurrentText("Disabled")
        combo.activated.emit(combo.currentIndex())
    assert combo.currentText() == "Enabled"
    assert s.state() == before and not s.modified


def test_missing_direction_cannot_be_confirmed(qtbot: QtBot, tmp_path: Path) -> None:
    from dataclasses import replace

    from PySide6.QtWidgets import QMenu
    from test_acoustic import A, element, project_for
    from test_enclosure_ui import window

    from loudspeakerstudio.application.simulation import Confirmation
    from loudspeakerstudio.models import (
        AcousticMeasurement,
        DriverDefinition,
        ImpedanceMeasurement,
        MeasurementPlane,
        ProjectDriver,
    )

    h = MeasurementPlane.HORIZONTAL
    rows = [
        AcousticMeasurement(
            [20, 20000], [level, level], [0, 0], plane=plane, angle_deg=360
        )
        for level, plane in [(80, h), (70, MeasurementPlane.VERTICAL)]
    ]
    d = ProjectDriver(
        name="D",
        definition=DriverDefinition(
            acoustic_measurements=tuple(rows),
            impedance_measurement=ImpedanceMeasurement([20, 20000], [8, 8], [0, 0]),
        ),
    )
    p = project_for([d], [replace(element(d, A), reference=f"D{i}") for i in range(2)])
    path = tmp_path / "d.lss"
    ProjectSession(p).save(path)
    w = window(qtbot, tmp_path)
    s = w.session
    assert s.open_project(path)
    menu = QMenu()
    w.results._permissions(menu, (h, 0), s.simulation.current)
    assert menu.isEmpty()
    s.simulation.direction = (h, 0)
    with pytest.raises(ValueError, match="directions"):
        s.simulation.confirm(s.project, Confirmation(repeated=True))
    assert not s.modified and not s.simulation.context_choices
    s.simulation.direction = (h, 360)
    s.simulation.confirm(s.project, Confirmation(repeated=True))
    s.save()
    assert s.open_project(path) and len(s.simulation.context_choices) == 1


def test_replacement_does_not_inherit_file_or_references(tmp_path: Path) -> None:
    s = ProjectSession()
    original = tmp_path / "source.lss"
    s.save(original)
    raw = original.read_bytes()
    s.rename_project("Changed")
    replacement = ProjectSession().project

    def observe() -> None:
        assert s.simulation.project_id == s.project.project_id == replacement.project_id
        assert s.path is None and s.modified and not s.history.past
        assert not s.simulation.context_choices and not s.simulation.metadata
        s.on_change = None
        s.save(tmp_path / "other.lss")

    s.on_change = observe
    s._apply(replacement)
    assert original.read_bytes() == raw
    assert (tmp_path / "other.lss").is_file()
