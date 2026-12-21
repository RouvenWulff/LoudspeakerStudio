"""Toolbar layout, splitter preferences and maximize gestures for both chart areas."""

from PySide6.QtCore import QEvent, QObject, QSettings, Qt, Signal
from PySide6.QtGui import QKeyEvent, QMouseEvent
from PySide6.QtWidgets import QApplication, QWidget

from .appearance import Theme
from .arrangements import Arrangement
from .diagram_grid import DiagramGrid
from .diagram_layout import Position
from .interactive_diagram import InteractiveDiagram


class DiagramArea[Panel: InteractiveDiagram](QWidget):
    layout_changed = Signal()

    def __init__(self, store: QSettings, layout_key: str, proportions: str) -> None:
        super().__init__()
        self.setObjectName("diagrams")
        self.store = store
        self.layout_key = layout_key
        self.grid = DiagramGrid(self, store, proportions)
        self.arrangement: Arrangement
        self.plots: dict[Position, Panel] = {}
        self.maximum: Position | None = None

    def _transition(self) -> None:
        """Mount the current workspace's plots for the new cells."""
        raise NotImplementedError

    def style_grid(self, theme: Theme) -> None:
        self.setStyleSheet(
            f"#diagrams {{background: {theme.border}}}"
            f"Separator:hover {{background: {theme.accent};}}"
        )

    def arrange(self, layout: Arrangement) -> None:
        if self.arrangement == layout:
            return
        self.arrangement = layout
        self.store.setValue(self.layout_key, layout.name)
        self.maximum = None
        self._transition()
        self.layout_changed.emit()

    def toggle_maximum(self, position: Position) -> None:
        if position not in self.plots or self.arrangement == Arrangement.SINGLE:
            return
        self.maximum = None if self.maximum else position
        self._transition()
        self.plots[position].plot.setFocus(Qt.FocusReason.OtherFocusReason)

    def restore(self) -> None:
        if self.maximum:
            self.toggle_maximum(self.maximum)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if (
            self.maximum
            and event.key() == Qt.Key.Key_Escape
            and not QApplication.activePopupWidget()
            and not QApplication.activeModalWidget()
        ):
            self.restore()
            event.accept()
            return
        super().keyPressEvent(event)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if (
            event.type() != QEvent.Type.MouseButtonDblClick
            or not isinstance(event, QMouseEvent)
            or event.button() != Qt.MouseButton.LeftButton
            or event.modifiers() != Qt.KeyboardModifier.NoModifier
            or self.arrangement == Arrangement.SINGLE
        ):
            return False
        point = event.position()
        for pos, panel in self.plots.items():
            if watched is panel.header:
                child = panel.header.childAt(point.toPoint())
                if child and child is not panel.unit:
                    return False
            elif watched is panel.plot.viewport():
                inspection = panel.inspection
                scene = panel.plot.mapToScene(point.toPoint())
                if (
                    inspection.cursor.isChecked()
                    or inspection.paused
                    or not panel.view.sceneBoundingRect().contains(scene)
                    or inspection.overlay.highlight.pick(point) is not None
                ):
                    return False
            else:
                continue
            self.toggle_maximum(pos)
            return True
        return False

    def reset_layout(self) -> None:
        """Reset only the selected layout's geometry, even while maximized."""
        if self.arrangement == Arrangement.SINGLE:
            return
        self.store.remove(f"{self.grid.prefix}/{self.arrangement.name}")
        if self.maximum:
            self.restore()
        else:
            self.grid.configure(self.arrangement)
            self.grid.activate()
