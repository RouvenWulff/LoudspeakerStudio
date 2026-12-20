"""Launch LoudspeakerStudio with python -m loudspeakerstudio."""

import sys

from PySide6.QtWidgets import QApplication

from loudspeakerstudio import diagnostics
from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.ui import support
from loudspeakerstudio.ui.appearance import APP_NAME, application_icon
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.recovery import Recovery, directory


def application() -> QApplication:
    """Initialize the same identity and style for desktop and build checks."""
    app = QApplication.instance() or QApplication(sys.argv)
    if not isinstance(app, QApplication):
        raise RuntimeError(f"{APP_NAME} requires a graphical QApplication")
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setApplicationVersion(diagnostics.VERSION)
    app.setOrganizationName(APP_NAME)
    app.setStyle("Fusion")
    app.setWindowIcon(application_icon())
    return app


def main(session: ProjectSession | None = None) -> int:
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
        if session is None:
            recovery.startup()
        window.recovery = recovery
    except OSError:
        window.statusBar().showMessage(
            "Local recovery unavailable. Save your changes regularly."
        )
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
