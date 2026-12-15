"""Manage one in-memory project without any presentation dependencies."""

from uuid import UUID

from loudspeakerstudio.models import Project


class ProjectSession:
    """Hold only the current project and whether it has changed since creation.

    The caller confirms destructive actions before invoking them. Selecting a
    different version counts as an edit because the active ID is project data.
    """

    def __init__(self) -> None:
        self.new_project()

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

    def _apply(self, updated: Project) -> None:
        if updated != self._project:
            self._project = updated
            self._modified = True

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
