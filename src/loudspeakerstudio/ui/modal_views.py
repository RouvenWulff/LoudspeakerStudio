"""Route exports to the nearest host of the invoking view, even across dialogs."""

from typing import Protocol, runtime_checkable

from PySide6.QtWidgets import QMenu, QWidget


@runtime_checkable
class ExportHost(Protocol):
    def export_graphics(self, source: QWidget) -> None: ...

    def export_bill(self) -> None: ...


def exports(widget: QWidget, menu: QMenu, *, drawing: bool = False) -> None:
    def open_dialog(bill: bool = False) -> None:
        # A view may move between hosts after menu construction.
        owner: QWidget | None = widget
        while owner is not None:
            if isinstance(owner, ExportHost):
                if bill:
                    owner.export_bill()
                else:
                    owner.export_graphics(widget)
                return
            owner = owner.parentWidget()

    menu.addSeparator()
    menu.addAction("Export Graphics…", lambda: open_dialog())
    if drawing:
        menu.addAction("Export Bill of Materials…", lambda: open_dialog(True))
