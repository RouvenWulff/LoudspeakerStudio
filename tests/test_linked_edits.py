"""Edits from Simulation must respect the local values of each linked copy."""

from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtWidgets import QMessageBox, QWidget
from pytestqt.qtbot import QtBot

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.models import DriverDefinition, ThieleSmallParameters
from loudspeakerstudio.models.specifications import Specifications
from loudspeakerstudio.persistence.library import Library
from loudspeakerstudio.ui.appearance import LIGHT
from loudspeakerstudio.ui.simulation_picker import SimulationPicker


def copies(tmp_path: Path) -> tuple[Library, ProjectSession]:
    db = Library(tmp_path / "library.sqlite")
    d = DriverDefinition(
        model="Dual",
        specifications=Specifications(rated_w=120),
        thiele_small=ThieleSmallParameters(
            fs_hz=31, qes=0.4, qms=4, vas_m3=0.04, re_ohm=5.5, sd_m2=0.022
        ),
    )
    db.save(d)
    s = ProjectSession()
    for resistance, volume in (("5.8", "43"), ("6.1", "46")):
        s.add_from_library(d, source_key=db.entries()[0].key)
        uid = s.project.drivers[-1].driver_id
        s.edit_driver_field(uid, "re_ohm", resistance)
        s.edit_driver_field(uid, "vas_m3", volume)
    s.duplicate_driver(s.project.drivers[-1].driver_id)
    s.save(tmp_path / "linked.lss")
    return db, s


def editor(
    qtbot: QtBot, s: ProjectSession, db: Library
) -> tuple[QWidget, SimulationPicker]:
    w = QWidget()
    qtbot.addWidget(w)
    return w, SimulationPicker(w, s, LIGHT, db.path, edit=s.project.drivers[0])


@pytest.mark.parametrize(
    ("field", "value"), [("fs_hz", "32"), ("qes", "0.45"), ("qes", ""), ("xmax_m", "0")]
)
def test_local_fields(qtbot: QtBot, tmp_path: Path, field: str, value: str) -> None:
    db, s = copies(tmp_path)
    old = s.project
    _parent, dlg = editor(qtbot, s, db)
    dlg.pages[0].form.lines[field].setText(value)
    with (
        patch.object(QMessageBox, "question") as ask,
        patch.object(QMessageBox, "warning") as warn,
    ):
        dlg.submit()
        ask.assert_not_called()
        warn.assert_not_called()
    assert dlg.saved
    new = s.project
    for a, b in zip(old.drivers[:2], new.drivers[:2], strict=True):
        t = a.definition.thiele_small
        assert t
        assert b.definition.thiele_small == replace(
            t, **{field: float(value) if value else None}
        )
    assert new.drivers[2] == old.drivers[2]
    s.undo()
    assert s.project == old
    saved = db.load(db.entries()[0]).thiele_small
    assert saved and getattr(saved, field) == (float(value) if value else None)
    s.redo()
    assert s.project == new
    s.save()
    assert s.open_project(tmp_path / "linked.lss") and s.project == new


def test_confirm_same_field(qtbot: QtBot, tmp_path: Path) -> None:
    db, s = copies(tmp_path)
    initial = s.project
    entries = db.entries()
    _parent, dlg = editor(qtbot, s, db)
    dlg.pages[0].form.lines["re_ohm"].setText("7")
    with patch.object(
        QMessageBox, "question", return_value=QMessageBox.StandardButton.Cancel
    ) as prompt:
        dlg.submit()
        prompt.assert_called_once()
    assert not dlg.saved and s.project is initial and db.entries() == entries
    with patch.object(
        QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes
    ):
        dlg.submit()
    assert dlg.saved
    for item in s.project.drivers[:2]:
        assert item.definition.thiele_small and item.definition.thiele_small.re_ohm == 7
    assert s.project.drivers[2] == initial.drivers[2]


def test_revision_changes_while_confirming(qtbot: QtBot, tmp_path: Path) -> None:
    db, s = copies(tmp_path)
    initial = s.project
    entry = db.entries()[0]
    _parent, dlg = editor(qtbot, s, db)
    dlg.pages[0].form.lines["re_ohm"].setText("7")

    def concurrent(*_: object) -> QMessageBox.StandardButton:
        db.save(replace(db.load(entry), model="Concurrent"), entry)
        return QMessageBox.StandardButton.Yes

    with (
        patch.object(QMessageBox, "question", side_effect=concurrent),
        patch.object(QMessageBox, "warning") as warn,
    ):
        dlg.submit()
        warn.assert_called_once()
    assert not dlg.saved and s.project is initial
    assert db.load(db.entries()[0]).model == "Concurrent"


@pytest.mark.parametrize("remove", [False, True])
def test_optional_parameters(tmp_path: Path, remove: bool) -> None:
    from loudspeakerstudio.application import studies

    db = Library(tmp_path / "optional.db")
    spec = ThieleSmallParameters(fs_hz=33)
    original = DriverDefinition(model="Optional", thiele_small=spec if remove else None)
    key = db.save(original)
    s = ProjectSession()
    uid = s.add_from_library(original, source_key=key)
    s.edit_driver_field(uid, "re_ohm", "8")
    new = replace(original, thiele_small=None if remove else spec)
    updated = studies.revise(s.project, uid, original, new, key, new=False)
    assert updated.get_driver(uid).definition.thiele_small == ThieleSmallParameters(
        fs_hz=None if remove else 33, re_ohm=8
    )


def test_unrecoverable_metadata_is_never_committed(tmp_path: Path) -> None:
    from loudspeakerstudio.application.recovery import Journal

    db = Library(tmp_path / "data")
    d = DriverDefinition(
        model="Dual", specifications=Specifications(remarks="界" * 65000)
    )
    s = ProjectSession()
    uid = s.add_from_library(d, source_key=db.save(d))
    with pytest.raises(ValueError, match="Project limit"):
        s.edit_driver_field(uid, "notes", "," * 250000)
    for _ in range(41):
        s.duplicate_driver(uid)
    s.save(tmp_path / "before.lss")
    saved = s.project
    sources = s.library_sources.copy()
    with pytest.raises(ValueError, match="Project limit"):
        s.duplicate_driver(uid)
    assert s.project is saved and not s.modified and s.library_sources == sources
    Journal(tmp_path / "journal").write(s.state(), s.path)


def test_revision_growth_must_fit_before_library_save(
    qtbot: QtBot, tmp_path: Path
) -> None:
    from zipfile import ZipFile

    from loudspeakerstudio.persistence import _archive

    db = Library(tmp_path / "db")
    d = DriverDefinition(model="Dual", thiele_small=ThieleSmallParameters(fs_hz=31))
    key = db.save(d)
    for _ in range(8):
        key = db.save(d, db.entries()[0])
    assert key[1] == 9
    s = ProjectSession()
    s.add_from_library(d, source_key=key)
    other = s.add_driver()
    s.edit_driver_field(other, "notes", "x" * 2000)
    path = tmp_path / "last.lss"
    s.save(path)
    original = s.project
    with ZipFile(path) as archive:
        size = archive.getinfo("project.json").file_size
    _parent, dialog = editor(qtbot, s, db)
    dialog.pages[0].form.lines["fs_hz"].setText("32")
    with (
        patch.object(_archive, "MAX_JSON", size),
        patch.object(QMessageBox, "warning") as warn,
    ):
        dialog.submit()
        warn.assert_called_once()
    assert not dialog.saved and s.project is original
    assert db.entries()[0].key == key
