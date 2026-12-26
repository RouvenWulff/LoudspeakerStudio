"""Top-level visibility is observable even before the event loop starts."""

from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QSettings
from PySide6.QtWidgets import QApplication, QWidget
from pytestqt.qtbot import QtBot

from loudspeakerstudio.ui.main_window import MainWindow


def test_only_main_window_shown(
    qapp: QApplication, qtbot: QtBot, tmp_path: Path
) -> None:
    shown: list[str] = []

    class Monitor(QObject):
        def eventFilter(self, obj: QObject, event: QEvent) -> bool:
            if (
                event.type() == QEvent.Type.Show
                and isinstance(obj, QWidget)
                and obj.isWindow()
            ):
                shown.append(type(obj).__name__)
            return False

    monitor = Monitor()
    qapp.installEventFilter(monitor)
    try:
        window = MainWindow(
            settings=QSettings(str(tmp_path / "test.ini"), QSettings.Format.IniFormat),
            library_path=tmp_path / "library.db",
        )
        qtbot.addWidget(window)
        assert not shown
        assert not window.enclosure.components.tree.isWindow()
        window.show()
        qapp.processEvents()
        assert shown == ["MainWindow"]
        assert all(
            not field.isWindow() for field in window.drivers.editor.fields.values()
        )
        assert all(
            not value.isWindow() for _, value in window.enclosure.card.rows.values()
        )
    finally:
        qapp.removeEventFilter(monitor)
