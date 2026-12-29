"""Exercise export ownership and synchronous session notification boundaries."""

from unittest.mock import patch
from uuid import UUID

from PySide6.QtWidgets import QMenu, QWidget
from pytestqt.qtbot import QtBot
from test_component_properties import show
from test_live_spatial import FRONT, fixture

from loudspeakerstudio.application.session import ProjectSession
from loudspeakerstudio.ui.bom_dialog import BillDialog
from loudspeakerstudio.ui.graphics_dialog import GraphicsDialog
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.modal_views import exports


def test_export_follows_invoking_view(qtbot: QtBot) -> None:
    class Host(QWidget):
        def export_graphics(self, source: QWidget) -> None:
            calls.append((self, source))

        def export_bill(self) -> None:
            calls.append((self, None))

    calls: list[tuple[Host, QWidget | None]] = []
    first, second = Host(), Host()
    qtbot.addWidget(first)
    qtbot.addWidget(second)
    view = QWidget(QWidget(first))
    menu = QMenu(first)
    exports(view, menu, drawing=True)
    _, graphics, bill = menu.actions()
    graphics.trigger()
    view.setParent(second)
    graphics.trigger()
    bill.trigger()
    assert calls == [(first, view), (second, view), (second, None)]


def test_shell_owns_both_dialogs(qtbot: QtBot) -> None:
    window = show(qtbot, ProjectSession(fixture(1, FRONT)))
    menu = QMenu(window)
    exports(window.crossover.canvas, menu, drawing=True)
    for action, kind in (
        (window.graphics_action, GraphicsDialog),
        (window.bom_action, BillDialog),
        (menu.actions()[1], GraphicsDialog),
        (menu.actions()[2], BillDialog),
    ):
        action.trigger()
        (dialog,) = [d for d in window.findChildren(kind) if d.isVisible()]
        assert isinstance(dialog, (GraphicsDialog, BillDialog))
        assert dialog.shell is window and dialog.project is window.session.project
        assert dialog.store is window.files.settings
        dialog.reject()


def test_single_session_refresh_and_cancelled_switch(qtbot: QtBot) -> None:
    session = ProjectSession(fixture(1, FRONT))
    calls: list[UUID] = []
    original = MainWindow._refresh

    def counted(window: MainWindow) -> None:
        calls.append(window.session.project.active_version.version_id)
        original(window)

    with patch.object(MainWindow, "_refresh", counted):
        w = show(qtbot, session)
        combo = w.crossover.versions
        first = combo.currentData()
        calls.clear()
        w.version_actions[1].trigger()
        second = combo.currentData()
        assert second != first and calls == [second]
        calls.clear()
        w.compare_controls.buttons[1].click()
        ref = session.reference
        assert ref is not None and calls == [second]
        calls.clear()
        project, history = session.project, tuple(session.history.past)
        session.confirm_clear = lambda: False
        combo.setCurrentIndex(0)
        assert not calls and combo.currentData() == second
        assert session.project is project and session.reference is ref
        assert tuple(session.history.past) == history
        session.confirm_clear = lambda: True
        combo.setCurrentIndex(0)
        assert calls == [first] and session.reference is None
        assert combo.currentText() in combo.toolTip()
        assert tuple(session.history.past) == history
        calls.clear()
        w._activate(combo.currentIndex())
        assert not calls
        w.drivers_button.click()
        calls.clear()
        w.drivers.buttons["new"].click()
        assert calls == [first]
        assert w.drivers.editor.driver_id == session.project.drivers[-1].driver_id
