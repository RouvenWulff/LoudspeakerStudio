"""Qt ownership for submenus that can be replaced while their parent is open."""

from PySide6.QtWidgets import QMenu


def add_submenu(parent: QMenu, title: str) -> QMenu:
    """Give the submenu an explicit parent before adding its menu action.

    With the title overload, PySide can retain invalid wrappers for a
    deleted submenu and its actions until the parent itself is destroyed.
    Callers still retire the native submenu when rebuilding the menu.
    """
    child = QMenu(title, parent)
    parent.addMenu(child)
    return child


def clear_commands(menu: QMenu) -> None:
    """Retire only owned submenus when rebuilding a dynamic command tree.

    Clearing the root alone leaves native submenus alive. Clear each level
    before deferred deletion too, so actions enumerated by the plot shell
    release their Python wrappers while the shell is still in use.
    """
    for action in menu.actions():
        child = action.menu()
        if isinstance(child, QMenu) and child.parent() is menu:
            clear_commands(child)
            child.deleteLater()
    menu.clear()
