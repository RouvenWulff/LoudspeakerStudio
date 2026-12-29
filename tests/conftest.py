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
    if "qtbot" not in request.fixturenames and "PySide6.QtCore" not in sys.modules:
        return
    from PySide6.QtCore import QCoreApplication, QEvent, QSettings, QStandardPaths

    from loudspeakerstudio.ui import inspection, project_actions

    # pytest-qt closes registered windows with deleteLater(). processEvents()
    # alone can leave those deletions until a later test enters a local loop.
    if QCoreApplication.instance() is not None:
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    root = Path(request.getfixturevalue("tmp_path")).resolve(strict=True)
    path = root / "local.ini"

    def local_store(*_: object) -> QSettings:
        if path.resolve() != path or (path.exists() and path.stat().st_nlink != 1):
            raise RuntimeError("Unsafe test settings destination")
        settings = QSettings(str(path), QSettings.Format.IniFormat)
        settings.setFallbacksEnabled(False)
        if Path(settings.fileName()).resolve() != path:
            raise RuntimeError("Unexpected test settings destination")
        return settings

    def destination(location: QStandardPaths.StandardLocation) -> str:
        # Keep the application defaults for library, recovery and diagnostics
        # inside this test even when the caller did not inject a path.
        folder = root / location.name
        if folder.resolve() != folder:
            raise RuntimeError("Unsafe test storage destination")
        return str(folder)

    monkeypatch.setattr(project_actions, "QSettings", local_store)
    monkeypatch.setattr(inspection, "QSettings", local_store)
    monkeypatch.setattr(QStandardPaths, "writableLocation", staticmethod(destination))


@pytest.fixture
def six_diagrams(tmp_path: Path) -> None:
    """Exercise the original six simultaneous plots on an existing user profile."""
    from PySide6.QtCore import QSettings

    from loudspeakerstudio.ui.diagram_layout import LEGACY_DEFAULTS, assignment

    store = QSettings(str(tmp_path / "local.ini"), QSettings.Format.IniFormat)
    for position, kind in LEGACY_DEFAULTS.items():
        store.setValue(assignment(position), kind.value)
    store.sync()
