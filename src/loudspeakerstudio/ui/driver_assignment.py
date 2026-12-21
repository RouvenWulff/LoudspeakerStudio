"""Choose an assignment without publishing any changes to the document."""

from uuid import UUID

from PySide6.QtCore import Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QDialog, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from loudspeakerstudio.models import Project

from .dropdown import Dropdown


def driver_names(project: Project, *, electrical: bool = False) -> dict[UUID, str]:
    """Use list positions to disambiguate duplicate driver names in previews too."""
    drivers = project.electrical_drivers if electrical else project.drivers
    unique = len({d.name for d in drivers}) == len(drivers)
    return {
        d.driver_id: d.name if unique else f"#{index} · {d.name}"
        for index, d in enumerate(drivers, 1)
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

    def drivers(
        self, project: Project, selected: UUID | None, *, electrical: bool = True
    ) -> None:
        """Show duplicate names with their list positions, bind by UUID."""
        self.clear()
        index = -1
        for uid, name in driver_names(project, electrical=electrical).items():
            if uid == selected:
                index = self.count()
            self.addItem(name, uid)
        self.setPlaceholderText(
            "Reassign radiator"
            if selected and index < 0 and electrical
            else "Unassigned"
        )
        self.setCurrentIndex(index)
        self.setEnabled(self.count() > 0)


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
        if eligible := project.electrical_drivers:
            layout.addSpacing(6)
            self.existing = Choice("Project driver")
            self.existing.drivers(project, eligible[0].driver_id)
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
