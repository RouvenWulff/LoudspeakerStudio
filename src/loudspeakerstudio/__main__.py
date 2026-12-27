"""Launch LoudspeakerStudio with python -m loudspeakerstudio."""

import sys
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QMessageBox

from loudspeakerstudio import diagnostics
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.ui import support
from loudspeakerstudio.ui.appearance import APP_NAME, application_icon
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.recovery import Recovery, directory


def application() -> QApplication:
    """Initialize the same identity and style for desktop and build checks."""
    # File arguments belong to the desktop entry point, never to Qt's option parser.
    app = QApplication.instance() or QApplication(sys.argv[:1])
    if not isinstance(app, QApplication):
        raise RuntimeError(f"{APP_NAME} requires a graphical QApplication")
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setApplicationVersion(diagnostics.VERSION)
    app.setOrganizationName(APP_NAME)
    from .ui.check_style import CheckStyle

    app.setStyle(CheckStyle())
    app.setWindowIcon(application_icon())
    return app


def open_document(window: MainWindow, arguments: list[str]) -> None:
    """Dispatch a single literal path in this process, without shell expansion."""
    if len(arguments) != 1 or Path(arguments[0]).suffix.lower() not in {
        ".lss",
        ".lssd",
        ".lssl",
    }:
        QMessageBox.warning(window, APP_NAME, "Open one .lss, .lssd or .lssl file.")
        return
    try:
        path = Path(arguments[0]).absolute()
        if not path.is_file():
            raise OSError
    except (OSError, ValueError):
        QMessageBox.warning(window, APP_NAME, "File missing or inaccessible.")
        return
    if path.suffix.lower() == ".lss":
        window.files.open_recent(path)
    else:
        window.import_document(path)


def main(
    session: ProjectSession | None = None, *, arguments: list[str] | None = None
) -> int:
    """Start the desktop application and keep the window alive until exit."""
    app = application()
    try:
        diagnostics.install(support.directory())
    except OSError:
        handler_unavailable = True
    else:
        handler_unavailable = False
    window = MainWindow(session)
    if handler_unavailable:
        window.statusBar().showMessage("Local diagnostics unavailable.")
    try:
        recovery = Recovery(window, directory())
        # Leave earlier recovery journals available for the next ordinary launch.
        if session is None and not arguments:
            recovery.startup()
        window.recovery = recovery
    except OSError:
        window.statusBar().showMessage(
            "Local recovery unavailable. Save your changes regularly."
        )
    window.show()
    if arguments:
        QTimer.singleShot(0, lambda: open_document(window, arguments))
    return app.exec()


if __name__ == "__main__":
    sys.exit(main(arguments=sys.argv[1:]))
