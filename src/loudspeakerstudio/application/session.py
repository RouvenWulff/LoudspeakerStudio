"""Manage one in-memory project without any presentation dependencies."""

from collections.abc import Callable
from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from loudspeakerstudio.models import DriverDefinition, Project, ProjectDriver

from .driver_fields import edit_field
from .measurement_target import MeasurementTarget

if TYPE_CHECKING:
    from .measurement_import import ImportPlan


class ProjectSession:
    """Hold only the current project and whether it has changed since creation.

    The caller confirms destructive actions before invoking them. Selecting a
    different version counts as an edit because the active ID is project data.
    """

    def __init__(self, project: Project | None = None) -> None:
        self._project = project if project is not None else Project()
        self._modified = False
        self.on_change: Callable[[], None] | None = None

    def _notify(self) -> None:
        if self.on_change:
            self.on_change()

    @property
    def project(self) -> Project:
        """Return the authoritative immutable project."""
        return self._project

    @property
    def modified(self) -> bool:
        """Report meaningful edits since the last new project."""
        return self._modified

    def new_project(self) -> None:
        """Start a fresh session after the caller has checked for unsaved edits."""
        self._project = Project()
        self._modified = False
        self._notify()

    def _apply(self, updated: Project) -> None:
        if updated != self._project:
            self._project = updated
            self._modified = True
            self._notify()

    def rename_project(self, name: str) -> None:
        """Change the project's display name."""
        self._apply(self.project.rename(name))

    def activate_version(self, version_id: UUID) -> None:
        """Select a version by stable ID, regardless of its display name."""
        self._apply(self.project.activate_version(version_id))

    def create_version(self) -> None:
        """Create and activate an empty design."""
        self._apply(self.project.create_version())

    def duplicate_version(self) -> None:
        """Duplicate the active design and select the copy."""
        self._apply(
            self.project.duplicate_version(self.project.active_version.version_id)
        )

    def rename_version(self, name: str) -> None:
        """Rename the active design without changing its number."""
        self._apply(
            self.project.rename_version(self.project.active_version.version_id, name)
        )

    def delete_version(self) -> None:
        """Delete the active design after confirmation by the caller."""
        self._apply(self.project.delete_version(self.project.active_version.version_id))

    def _available_name(self, base: str, number: int) -> str:
        names = {driver.name for driver in self.project.drivers}
        while f"{base} {number}" in names:
            number += 1
        return f"{base} {number}"

    def add_driver(self) -> UUID:
        """Append an empty project driver and return its selection ID."""
        driver = ProjectDriver(
            name=self._available_name("Driver", 1), definition=DriverDefinition()
        )
        self._apply(self.project.add_driver(driver))
        return driver.driver_id

    def duplicate_driver(self, driver_id: UUID) -> UUID:
        """Copy original data and settings without copying circuit assignments."""
        source = self.project.get_driver(driver_id)
        name = f"{source.name} copy"
        if any(driver.name == name for driver in self.project.drivers):
            name = self._available_name(name, 2)
        copy = ProjectDriver(
            name=name,
            definition=replace(source.definition, definition_id=uuid4()),
            settings=source.settings,
        )
        self._apply(self.project.add_driver(copy))
        return copy.driver_id

    def rename_driver(self, driver_id: UUID, name: str) -> None:
        """Preserve the project driver's identity and all version references."""
        self._apply(self.project.rename_driver(driver_id, name))

    def edit_driver_field(self, driver_id: UUID, key: str, text: str) -> None:
        """Apply one completed field edit to the latest driver snapshot."""
        if key == "name":
            self.rename_driver(driver_id, text)
            return
        updated = edit_field(self.project.get_driver(driver_id), key, text)
        self._apply(self.project.update_driver(updated))

    def remove_driver(self, driver_id: UUID) -> None:
        """Remove a confirmed driver subject to the project's reference checks."""
        self._apply(self.project.remove_driver(driver_id))

    def measurement_target(self, driver_id: UUID) -> MeasurementTarget:
        """Capture a project-owned driver snapshot before asking for user choices."""
        return MeasurementTarget(
            self.project.project_id, self.project.get_driver(driver_id)
        )

    def import_measurements(self, plan: "ImportPlan") -> None:
        """Fully validate all included sources before the single project update."""
        target = plan.target
        target.check(self.project)
        definition = plan.validate()
        target.check(self.project)
        self._apply(
            self.project.update_driver(replace(target.driver, definition=definition))
        )

    def remove_measurements(
        self, target: MeasurementTarget, slots: frozenset[int]
    ) -> None:
        """Apply a confirmed removal only to the reviewed snapshot."""
        target.check(self.project)
        driver = replace(target.driver, definition=target.without(slots))
        self._apply(self.project.update_driver(driver))
