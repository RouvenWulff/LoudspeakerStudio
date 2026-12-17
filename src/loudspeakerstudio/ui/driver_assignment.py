"""Choose an assignment without publishing any changes to the document."""

from uuid import UUID

from PySide6.QtCore import Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QDialog, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from loudspeakerstudio.models import Project

from .dropdown import Dropdown


def driver_names(project: Project) -> dict[UUID, str]:
    """Use list positions to disambiguate duplicate driver names in previews too."""
    unique = len({d.name for d in project.drivers}) == len(project.drivers)
    return {
        d.driver_id: d.name if unique else f"#{index} · {d.name}"
        for index, d in enumerate(project.drivers, 1)
    }


class Choice(Dropdown):
    """Keep scrolling in a narrow properties pane free of accidental edits."""

    def __init__(self, label: str) -> None:
        super().__init__()
        self.setAccessibleName(label)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def wheelEvent(self, event: QWheelEvent) -> None:
        event.ignore()

    def drivers(self, project: Project, selected: UUID | None) -> None:
        """Show duplicate names with their list positions, bind by UUID."""
        self.clear()
        index = -1
        for uid, name in driver_names(project).items():
            if uid == selected:
                index = self.count()
            self.addItem(name, uid)
        self.setPlaceholderText("Unassigned")
        self.setCurrentIndex(index)
        self.setEnabled(bool(project.drivers))


class AssignmentDialog(QDialog):
    """Resolve placement only when there is no unused project driver."""

    def __init__(self, parent: QWidget, project: Project) -> None:
        super().__init__(parent)
        self.driver_id: UUID | None = None
        self.setWindowTitle("Assign driver")
        self.setMinimumWidth(264)
        layout = QVBoxLayout(self)
        self.new_button = QPushButton("Create new driver")
        self.new_button.clicked.connect(self.accept)
        layout.addWidget(self.new_button)
        if project.drivers:
            layout.addSpacing(6)
            self.existing = Choice("Project driver")
            self.existing.drivers(project, project.drivers[0].driver_id)
            layout.addWidget(self.existing)
            self.reuse = QPushButton("Assign existing driver")
            self.reuse.clicked.connect(self._reuse)
            layout.addWidget(self.reuse)
        layout.addSpacing(6)
        cancel = QPushButton("Cancel")
        cancel.setDefault(True)
        cancel.clicked.connect(self.reject)
        layout.addWidget(cancel)

    def _reuse(self) -> None:
        self.driver_id = self.existing.currentData()
        if self.driver_id is not None:
            self.accept()
