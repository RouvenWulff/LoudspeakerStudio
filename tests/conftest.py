"""Keep editor tests independent of the computer's saved UI preferences."""

from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def local_ui_preferences(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    if "qtbot" not in request.fixturenames:
        return
    from PySide6.QtCore import QCoreApplication, QEvent, QSettings

    from loudspeakerstudio.ui import project_actions

    # pytest-qt closes registered windows with deleteLater(). processEvents()
    # alone can leave those deletions until a later test enters a local loop.
    if QCoreApplication.instance() is not None:
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    path = str(request.getfixturevalue("tmp_path") / "local.ini")
    monkeypatch.setattr(
        project_actions,
        "QSettings",
        lambda *_: QSettings(path, QSettings.Format.IniFormat),
    )


@pytest.fixture
def six_diagrams(tmp_path: Path) -> None:
    """Exercise the original six simultaneous plots on an existing user profile."""
    from PySide6.QtCore import QSettings

    from loudspeakerstudio.ui.diagram_layout import LEGACY_DEFAULTS, assignment

    store = QSettings(str(tmp_path / "local.ini"), QSettings.Format.IniFormat)
    for position, kind in LEGACY_DEFAULTS.items():
        store.setValue(assignment(position), kind.value)
    store.sync()
