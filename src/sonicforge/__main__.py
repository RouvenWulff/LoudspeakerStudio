"""Launch SonicForge with python -m sonicforge."""

import sys

from PySide6.QtWidgets import QApplication

from sonicforge.ui.main_window import MainWindow


def main() -> int:
    """Start the desktop application and keep the window alive until exit."""
    app = QApplication.instance() or QApplication(sys.argv)
    if not isinstance(app, QApplication):
        raise RuntimeError("SonicForge requires a graphical QApplication")
    app.setApplicationName("SonicForge")
    app.setOrganizationName("SonicForge")
    app.setStyle("Fusion")
    window = MainWindow()
    app.setWindowIcon(window.windowIcon())
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
