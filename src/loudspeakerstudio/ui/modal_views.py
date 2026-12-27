"""Route plot and schematic menus to the owning window's export dialogs."""

from PySide6.QtWidgets import QMenu, QWidget


def exports(widget: QWidget, menu: QMenu, *, drawing: bool = False) -> None:
    def open_dialog(bill: bool = False) -> None:
        from .bom_dialog import BillDialog
        from .graphics_dialog import GraphicsDialog
        from .main_window import MainWindow

        parent: QWidget | None = widget
        while parent is not None and not isinstance(parent, MainWindow):
            parent = parent.parentWidget()
        if parent is None:
            return
        if bill:
            BillDialog(parent).open()
        else:
            GraphicsDialog(parent, widget).open()

    menu.addSeparator()
    menu.addAction("Export Graphics…", lambda: open_dialog())
    if drawing:
        menu.addAction("Export Bill of Materials…", lambda: open_dialog(True))
