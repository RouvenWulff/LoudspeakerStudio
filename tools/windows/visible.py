"""Exercise the regular desktop entry point in a disposable Windows session."""

import time
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication

from loudspeakerstudio.__main__ import application, main
from loudspeakerstudio.ui.main_window import MainWindow


def run() -> int:
    app = application()
    if app.platformName() != "windows":
        raise RuntimeError("Expected the native Windows platform")
    outcome = Path("visible.txt")

    def verify() -> None:
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget, MainWindow) and widget.isVisible():
                if widget.testAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen):
                    break
                if not widget.diagrams.plots:
                    break
                widget.drivers_button.click()
                QTimer.singleShot(100, lambda: navigate(widget))
                return
        app.exit(2)

    def navigate(window: MainWindow) -> None:
        if not window.drivers.isVisible():
            app.exit(3)
            return
        window.workspace.click()
        QTimer.singleShot(200, lambda: finish(window))

    def finish(window: MainWindow) -> None:
        if (
            window.splitter.isVisible()
            and window.diagrams.isVisible()
            and window.close()
        ):
            outcome.write_text(
                "windows: shown, diagrams, navigation, closed", encoding="ascii"
            )
        else:
            app.exit(4)

    def ready() -> None:
        if any(
            isinstance(w, MainWindow) and w.isVisible() for w in app.topLevelWidgets()
        ):
            Path("ready.txt").write_text(str(time.perf_counter()), encoding="ascii")

    QTimer.singleShot(0, ready)
    QTimer.singleShot(500, verify)
    QTimer.singleShot(30000, lambda: app.exit(5))
    return main()
