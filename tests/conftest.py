"""Keep editor tests independent of the computer's saved UI preferences."""

import json
import subprocess
import sys
from pathlib import Path

import pytest


def pytest_sessionstart(session: pytest.Session) -> None:
    """Fail before collection if a second checkout would supply any imports."""
    expected = Path(__file__).resolve().parents[1] / "src/loudspeakerstudio/__init__.py"
    try:
        import loudspeakerstudio

        origins = {"pytest": Path(loudspeakerstudio.__file__)}
        # The isolated dependency and transfer tests ignore PYTHONPATH.
        for mode in ("-I", "-IB"):
            output = subprocess.check_output(
                [
                    sys.executable,
                    mode,
                    "-c",
                    "import json, loudspeakerstudio as p; "
                    "print(json.dumps(p.__file__))",
                ],
                text=True,
                timeout=30,
            )
            origins[mode] = Path(json.loads(output))
    except (ImportError, OSError, subprocess.SubprocessError) as exc:
        raise pytest.UsageError(
            "Cannot locate the test checkout in all interpreters. "
            "Run python -m pip install --editable . in this virtual environment."
        ) from exc
    for name, origin in origins.items():
        if origin.resolve() != expected.resolve():
            raise pytest.UsageError(
                f"{name} loaded {origin}, expected {expected}. "
                "Install this checkout in its own virtual environment with "
                "python -m pip install --editable ."
            )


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
