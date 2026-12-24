"""Desktop lifecycle using real project archives and isolated preferences."""

import os
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox
from pytestqt.qtbot import QtBot
from test_acoustic import crossover

from loudspeakerstudio.application.measurement_import import ImportPlan
from loudspeakerstudio.application.measurement_target import Group
from loudspeakerstudio.application.project_files import PersistenceError, load_project
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.application.simulation import Confirmation
from loudspeakerstudio.dev_crossover import validation_project
from loudspeakerstudio.ui import project_actions
from loudspeakerstudio.ui.appearance import DARK, LIGHT, Theme
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.measurement_dialog import MeasurementDialog

B = QMessageBox.StandardButton


@pytest.fixture
def window(
    tmp_path: Path, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> Iterator[MainWindow]:
    previous = QApplication.palette()

    def settings(*args: str) -> QSettings:
        return QSettings(str(tmp_path / "preferences.ini"), QSettings.Format.IniFormat)

    monkeypatch.setattr(project_actions, "QSettings", settings)
    monkeypatch.setattr(QMessageBox, "exec", lambda box: int(B.Cancel))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a: ("", ""))
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a: ("", ""))
    w = MainWindow()
    qtbot.addWidget(w, before_close_func=lambda _: w.session.new_project())
    w.resize(w.minimumSize())
    w.show()
    QApplication.processEvents()
    yield w
    QApplication.setPalette(previous)


@pytest.mark.parametrize("ways", [2, 3])
def test_session_roundtrip(ways: int, tmp_path: Path) -> None:
    p, _ = crossover(ways)
    session = ProjectSession(p)
    session.duplicate_version()
    session.create_version()
    session.delete_version()
    session.activate_version(p.active_version.version_id)
    sim = session.simulation
    sim.refresh(session.project)
    path = tmp_path / "weiche.lss"
    session.save(path)
    assert not session.modified
    choice = Confirmation(compatible=True)
    sim.confirm(session.project, choice)
    assert session.modified
    before = sim.refresh(session.project)
    assert before.acoustic and before.acoustic.total and before.electrical
    session.save()
    sim.confirm(session.project, choice)
    assert not session.modified and sim.current is before
    versions = session.project.crossover_versions
    moved = path.rename(tmp_path / "Moved 驱动器.lss")
    session.new_project()
    assert session.path is None and not session.modified
    session.open_project(moved)
    assert session.project.crossover_versions == versions
    assert session.simulation.confirmation(session.project) == choice
    after = session.simulation.refresh(session.project)
    assert after.acoustic and after.acoustic.total and after.electrical
    assert (
        before.acoustic.total.values.tobytes() == after.acoustic.total.values.tobytes()
    )
    assert (
        before.electrical.input_impedance_ohm.tobytes()
        == after.electrical.input_impedance_ohm.tobytes()
    )
    assert session.path == moved and not session.modified
    session.create_version()
    assert session.modified and session.project.active_version.number == 4


@pytest.mark.parametrize("theme", [DARK, LIGHT])
def test_commands(
    window: MainWindow, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, theme: Theme
) -> None:
    w = window
    s = w.session
    w.apply_theme(theme)
    assert w.drivers.isVisible() and not s.modified and s.path is None
    keys = QKeySequence.StandardKey
    for action, key in [
        (w.new_action, keys.New),
        (w.open_action, keys.Open),
        (w.save_action, keys.Save),
        (w.save_as_action, keys.SaveAs),
    ]:
        assert action.shortcut() == QKeySequence(key)
    w.drivers.buttons["new"].click()
    s.rename_project("München / Monitor")
    w.drivers.editor.fields["name"].setText("New woofer")
    first = tmp_path / "Mein Entwurf.lss"
    copy = tmp_path / "Copy.LSS"
    names = iter([first.with_suffix(""), copy])

    def choose(
        parent: object, title: str, suggested: str, pattern: str
    ) -> tuple[str, str]:
        assert "*.lss" in pattern
        assert Path(suggested).name == (
            "München _ Monitor.lss" if not s.path else first.name
        )
        return str(next(names)), ""

    monkeypatch.setattr(QFileDialog, "getSaveFileName", choose)
    w.save_action.trigger()
    assert w.drivers.isVisible() and s.path == first and not s.modified
    assert load_project(first)[0].drivers[0].name == "New woofer"
    assert w.state.text() == "Saved" and first.name in w.windowTitle()
    assert w.project_name.accessibleName() == "München / Monitor"
    w.workspace.click()
    s.rename_project("Renamed")
    w.save_action.trigger()
    assert load_project(first)[0].name == "Renamed"
    w.save_as_action.trigger()
    assert s.path == copy and w.splitter.isVisible() and not w.isWindowModified()
    assert s.project.name == "Renamed" and w.files._recent() == [copy, first]
    w.new_action.trigger()
    assert w.drivers.isVisible() and s.path is None and not s.project.drivers
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(first), ""))
    w.open_action.trigger()
    assert s.path == first and w.splitter.isVisible() and not s.modified
    w.drivers_button.click()
    assert w.drivers.editor.fields["name"].text() == "New woofer"
    w.recent_menu.actions()[1].trigger()
    assert s.path == copy and w.splitter.isVisible() and not s.modified


@pytest.mark.parametrize("operation", ["new", "open", "recent", "close"])
@pytest.mark.parametrize("answer", [B.Cancel, B.Discard, B.Save])
def test_protected_transition(
    window: MainWindow,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    operation: str,
    answer: B,
) -> None:
    w = window
    path = tmp_path / "existing.lss"
    w.session.save(path)
    w.files.save()
    w.new_action.trigger()
    w.session.rename_project("Draft")
    draft = w.session.project
    saved = tmp_path / "draft.lss"
    prompts = []

    def respond(box: QMessageBox) -> int:
        prompts.append(box.text())
        assert box.button(B.Cancel) and box.button(B.Save) and box.button(B.Discard)
        return int(answer)

    monkeypatch.setattr(QMessageBox, "exec", respond)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(path), ""))

    def run() -> None:
        if operation == "new":
            w.new_action.trigger()
        elif operation == "open":
            w.open_action.trigger()
        elif operation == "recent":
            w.recent_menu.actions()[0].trigger()
        else:
            w.close()

    if answer == B.Save:
        run()
        assert w.isVisible() and w.session.project is draft and w.session.modified
        assert w.session.path is None and len(prompts) == 1
        prompts.clear()
        monkeypatch.setattr(
            QFileDialog, "getSaveFileName", lambda *args: (str(saved), "")
        )
    run()
    assert len(prompts) == 1
    assert saved.exists() == (answer == B.Save)
    if saved.exists():
        assert load_project(saved)[0].project_id == draft.project_id
    if answer == B.Cancel:
        assert (
            w.drivers.isVisible() and w.session.project is draft and w.session.modified
        )
    elif operation == "close":
        assert not w.isVisible()
    else:
        assert w.session.project is not draft and not w.session.modified
        assert w.drivers.isVisible() == (operation == "new")


def test_failure_atomicity(
    window: MainWindow, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    w = window
    s = ProjectSession(crossover(2)[0])
    s.simulation.refresh(s.project)
    s.simulation.confirm(s.project, Confirmation(compatible=True))
    good = tmp_path / "speaker.lss"
    s.save(good)
    w.files.open_recent(good)
    w.session.rename_project("Unsaved")
    p = w.session.project
    model = w.results.model
    current = model.current
    assert current.acoustic and current.acoustic.total
    errors = []

    def respond(box: QMessageBox) -> int:
        if box.icon() == QMessageBox.Icon.Critical:
            errors.append(box.informativeText())
        return int(B.Save)

    monkeypatch.setattr(QMessageBox, "exec", respond)
    bad = tmp_path / "bad.lss"
    bad.write_bytes(b"corrupt")
    missing = tmp_path / "missing" / "test.lss"
    w.files.open_recent(bad)
    w.files.open_recent(missing)
    w.save_as_action.trigger()
    w.open_action.trigger()
    monkeypatch.setattr(
        QFileDialog, "getSaveFileName", lambda *args: (str(missing), "")
    )
    w.save_as_action.trigger()
    assert len(set(errors)) >= 2 and len(errors) == 3
    assert w.session.path == good and w.session.modified and w.session.project is p
    assert w.splitter.isVisible() and w.results.model.current is current
    assert model.confirmation(p).compatible and w.files._recent() == [good]

    def fail(*args: object) -> None:
        raise PersistenceError("io", "test")

    monkeypatch.setattr("loudspeakerstudio.application.session.save_project", fail)
    w.new_action.trigger()
    assert w.session.project is p and w.session.modified and w.session.path == good
    assert len(errors) == 4 and not w.close()


def test_save_before_reopening_same_file(
    window: MainWindow, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    w = window
    path = tmp_path / "same.lss"
    w.session.save(path)
    w.session.rename_project("Latest")
    monkeypatch.setattr(QMessageBox, "exec", lambda box: int(B.Save))
    w.files.open_recent(path)
    assert w.session.project.name == "Latest" and not w.session.modified


def test_history(
    window: MainWindow, tmp_path: Path, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    paths = [tmp_path / f"{i}.lss" for i in range(12)]
    choices = iter(paths)
    monkeypatch.setattr(
        QFileDialog, "getSaveFileName", lambda *a: (str(next(choices)), "")
    )
    for _ in paths:
        window.save_as_action.trigger()
    window.files.open_recent(paths[3])
    expected = [paths[3], *reversed(paths[4:]), paths[2]]
    assert window.files._recent() == expected
    window.files.settings.sync()
    other = MainWindow()
    qtbot.addWidget(other)
    assert other.files._recent() == expected and other.files._directory() == tmp_path
    assert other.session.path is None and not other.session.project.drivers
    paths[3].unlink()
    other.recent_menu.actions()[0].trigger()
    assert other.session.path is None
    other.recent_menu.actions()[-1].trigger()
    assert not other.files._recent() and not other.session.modified


@pytest.mark.parametrize(
    "group,count",
    [
        (Group.HORIZONTAL, 1),
        (Group.VERTICAL, 3),
        (Group.HORIZONTAL, 24),
        (Group.IMPEDANCE, 1),
    ],
)
@pytest.mark.parametrize("theme", [DARK, LIGHT])
def test_import_height(
    window: MainWindow, tmp_path: Path, group: Group, count: int, theme: Theme
) -> None:
    window.apply_theme(theme)
    s = window.session
    paths = []
    for i in range(count):
        p = tmp_path / f"measurement_{i}.txt"
        p.write_text("20 8 0\n20000 8 0")
        paths.append(p)
    plan = ImportPlan(s.measurement_target(s.add_driver()), group, paths)
    d = MeasurementDialog(window, theme, plan, s, lambda: True)
    d.show()
    QApplication.processEvents()
    assert d.advanced.isVisible()
    d.toggle.click()
    QApplication.processEvents()
    compact = d.height()
    assert (d.table.verticalScrollBar().maximum() > 0) == (count > 8)
    if count <= 3:
        assert d.table.viewport().height() <= count * d.table.rowHeight(0) + 2
    d.toggle.click()
    QApplication.processEvents()
    assert d.advanced.isVisible() and d.height() >= compact
    assert d.height() <= d.screen().availableGeometry().height()
    for button in (d.submit, d.cancel):
        assert d.rect().contains(button.geometry())
    d.toggle.click()
    QApplication.processEvents()
    assert d.height() == compact and not d.advanced.isVisible()
    d.reject()


def test_extension_replacement_cancel(
    window: MainWindow, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    base = tmp_path / "First"
    dest = base.with_suffix(".lss")
    dest.write_bytes(b"keep")
    window.session.add_driver()
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a: (str(base), ""))
    monkeypatch.setattr(QMessageBox, "question", lambda *a: B.Cancel)
    window.save_action.trigger()
    assert window.session.modified and window.session.path is None
    assert dest.read_bytes() == b"keep" and not window.files._recent()
    monkeypatch.setattr(QMessageBox, "question", lambda *a: B.Yes)
    window.save_action.trigger()
    assert window.session.path == dest and load_project(dest)[0].drivers


def test_scaled_import_and_application_quit(tmp_path: Path) -> None:
    """A fresh Qt process is needed to change display scaling and run Quit."""
    program = """
from pathlib import Path
from PySide6.QtCore import QSettings, QTimer
from PySide6.QtWidgets import QApplication,QMessageBox
from loudspeakerstudio.application.measurement_import import ImportPlan
from loudspeakerstudio.application.measurement_target import Group
from loudspeakerstudio.ui.appearance import LIGHT
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.measurement_dialog import MeasurementDialog

from loudspeakerstudio.ui import project_actions
project_actions.QSettings = lambda *_: QSettings("ui.ini", QSettings.Format.IniFormat)
app=QApplication([])
font=app.font()
font.setPointSize(17)
app.setFont(font)
w=MainWindow()
w.show()
s=w.session
source=Path("on_0.frd")
source.write_text("20 85 0\\n20000 80 -20")
plan=ImportPlan(s.measurement_target(s.add_driver()), Group.HORIZONTAL,[source])
d=MeasurementDialog(w,LIGHT,plan,s,lambda:True)
d.show()
assert d.devicePixelRatioF()>=2
for i in range(3):
    if i:
        d.toggle.click()
    app.processEvents()
    assert d.height()<=d.screen().availableGeometry().height()
    assert d.rect().contains(d.submit.geometry())
    assert d.rect().contains(d.cancel.geometry())
    assert d.table.viewport().height()>=d.table.rowHeight(0)
    assert not d.grab().isNull()
d.reject()
requests=[]
def cancel(box):
    requests.append(box.text())
    return int(QMessageBox.StandardButton.Cancel)
QMessageBox.exec=cancel
QTimer.singleShot(0,app.quit)
QTimer.singleShot(150,lambda:app.exit(3))
assert app.exec()==3 and w.isVisible() and len(requests)==1
"""
    subprocess.run(
        [sys.executable, "-I", "-c", program],
        cwd=tmp_path,
        check=True,
        env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_SCALE_FACTOR": "2"},
        timeout=30,
    )


def test_portable_measurements(window: MainWindow, tmp_path: Path) -> None:
    s = window.session
    path = tmp_path / "test.lss"
    ProjectSession(validation_project([])).save(path)
    window.files.open_recent(path)
    frd = b"20 85 170\r\n20000 87 -170"
    zma = b"20 7 0\n20000 8 10"
    for driver in s.project.drivers:
        for group, name, data in [
            (Group.HORIZONTAL, "front_0.frd", frd),
            (Group.IMPEDANCE, "load.zma", zma),
        ]:
            file = tmp_path / name
            file.write_bytes(data)
            s.import_measurements(
                ImportPlan(s.measurement_target(driver.driver_id), group, [file])
            )
            file.unlink()
    assert s.modified
    window.save_action.trigger()
    assert not s.modified
    s.simulation.confirm(s.project, Confirmation(compatible=True))
    assert window.isWindowModified()
    before = s.simulation.current
    assert before.acoustic and before.acoustic.total and before.electrical
    window.save_action.trigger()
    assert s.simulation.current is before
    moved = path.rename(tmp_path / "Übertragbar.lss")
    window.files.open_recent(moved)
    after = s.simulation.current
    assert not window.isWindowModified() and after is not before
    assert after.acoustic and after.acoustic.total and after.electrical
    assert not after.acoustic.total.absolute
    assert (
        before.acoustic.total.values.tobytes() == after.acoustic.total.values.tobytes()
    )
    for driver in s.project.drivers:
        definition = driver.definition
        for record, raw in [
            (definition.acoustic_measurements[0], frd),
            (definition.impedance_measurement, zma),
        ]:
            assert record and record.metadata and record.metadata.origin
            assert record.metadata.origin.content == raw
            assert not record.frequency_hz.flags.writeable
    window.new_action.trigger()
    assert not window.diagrams.response.curves and not window.diagrams.impedance.curves
    assert not s.simulation.confirmed
