"""Launch LoudspeakerStudio with python -m loudspeakerstudio."""

import sys
from importlib.metadata import version

from PySide6.QtWidgets import QApplication

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.ui.appearance import APP_NAME
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.recovery import Recovery, directory


def main(session: ProjectSession | None = None) -> int:
    """Start the desktop application and keep the window alive until exit."""
    app = QApplication.instance() or QApplication(sys.argv)
    if not isinstance(app, QApplication):
        raise RuntimeError(f"{APP_NAME} requires a graphical QApplication")
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setApplicationVersion(version("loudspeakerstudio"))
    app.setOrganizationName(APP_NAME)
    app.setStyle("Fusion")
    window = MainWindow(session)
    app.setWindowIcon(window.windowIcon())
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
