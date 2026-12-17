"""Keep editor tests independent of the computer's saved UI preferences."""

import pytest


@pytest.fixture(autouse=True)
def local_ui_preferences(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    if "qtbot" not in request.fixturenames:
        return
    from PySide6.QtCore import QSettings

    from loudspeakerstudio.ui import project_actions

    path = str(request.getfixturevalue("tmp_path") / "local.ini")
    monkeypatch.setattr(
        project_actions,
        "QSettings",
        lambda *_: QSettings(path, QSettings.Format.IniFormat),
    )
