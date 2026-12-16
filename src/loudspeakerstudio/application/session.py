"""Manage one project and its file association without any presentation dependencies."""

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from loudspeakerstudio.models import (
    ACVoltageSource,
    Circuit,
    CircuitNode,
    DriverDefinition,
    Project,
    ProjectDriver,
)
from loudspeakerstudio.models.schematic import Layout, Placement, Point, Target

from . import schematic, wiring
from .driver_fields import edit_field
from .measurement_target import MeasurementTarget
from .project_files import load_project, save_project
from .simulation import WorkspaceSimulation

if TYPE_CHECKING:
    from .measurement_import import ImportPlan


def _start(project: Project) -> Project:
    """Seed only a newly created blank design, never a restored snapshot."""
    ground = CircuitNode()
    source = ACVoltageSource(
        reference="V1", voltage_rms_v=2.83, negative_node_id=ground.node_id
    )
    circuit = Circuit(
        nodes=(ground,), components=(source,), ground_node_id=ground.node_id
    )
    placement = Placement(source.component_id, (3, 5), 90)
    layout = Layout(
        parts=(placement,),
        grounds=(Placement(uuid4(), placement.anchor(False)),),
    )
    return project.update_version(
        replace(project.active_version, circuit=circuit, layout=layout)
    )


class ProjectSession:
    """Own the current snapshot, reference state and last successful file association.

    The caller confirms destructive actions before invoking them. Selecting a
    different version counts as an edit because the active ID is project data.
    """

    def __init__(self, project: Project | None = None) -> None:
        self._project = project if project is not None else _start(Project())
        self._modified = False
        self._path: Path | None = None
        self.simulation = WorkspaceSimulation(self.project.project_id)
        self.simulation.on_reference_change = self._changed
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
        """Report meaningful edits since creation, load or save."""
        return self._modified

    @property
    def path(self) -> Path | None:
        """Return the associated file, independent of the editable display name."""
        return self._path

    def save(self, path: Path | None = None) -> None:
        """Associate only after successful validated replacement."""
        target = self.path if path is None else path.absolute()
        if target is None:
            raise ValueError("Choose a project file first")
        save_project(target, self.project, self.simulation)
        self._path = target
        self._modified = False
        self._notify()

    def open_project(
        self, path: Path, approve: Callable[[], bool] | None = None
    ) -> bool:
        """Validate before prompting. A nested Save may overwrite the chosen file."""
        path = path.absolute()
        project, simulation = load_project(path)
        if self.modified and approve is not None:
            if not approve():
                return False
            if not self.modified and self.path is not None:
                try:
                    overwritten = path.samefile(self.path)
                except OSError:
                    # Revalidate if the selected file changed during the prompt.
                    overwritten = True
                if overwritten:
                    project, simulation = load_project(path)
        self._replace(project, simulation, path)
        return True

    def new_project(self) -> None:
        """Start a fresh session after the caller has checked for unsaved edits."""
        project = _start(Project())
        self._replace(project, WorkspaceSimulation(project.project_id), None)

    def _replace(
        self, project: Project, simulation: WorkspaceSimulation, path: Path | None
    ) -> None:
        self.simulation.on_reference_change = None
        self.simulation = simulation
        self.simulation.on_reference_change = self._changed
        self._project = project
        self._path = path
        self._modified = False
        self._notify()

    def _changed(self) -> None:
        self._modified = True
        self._notify()

    def _apply(self, updated: Project) -> None:
        if updated != self._project:
            self._project = updated
            self._changed()

    def rename_project(self, name: str) -> None:
        """Change the project's display name."""
        self._apply(self.project.rename(name))

    def activate_version(self, version_id: UUID) -> None:
        """Select a version by stable ID, regardless of its display name."""
        self._apply(self.project.activate_version(version_id))

    def create_version(self) -> None:
        """Create and activate a design with the source and reference only."""
        self._apply(_start(self.project.create_version()))

    def place_symbol(
        self,
        tool: schematic.Tool,
        point: Point,
        angle: int | None = None,
        *,
        series: bool = False,
        direct: bool = False,
    ) -> UUID:
        """Place one symbol, optionally splicing an eligible wire."""
        version, owner = schematic.insert(
            self.project.active_version,
            tool,
            point,
            angle,
            series=series,
            direct=direct,
        )
        self._apply(self.project.update_version(version))
        return owner

    def connect_wire(
        self,
        start: Target | Point,
        end: Target | Point,
        via: tuple[Point, ...] = (),
        *,
        open_start: bool = False,
        open_end: bool = False,
    ) -> None:
        """Commit a route between pins, taps or new free ends in one edit."""
        v = wiring.connect(
            self.project.active_version,
            start,
            end,
            via,
            open_start=open_start,
            open_end=open_end,
        )
        self._apply(self.project.update_version(v))

    def delete_wire(self, route_id: UUID) -> None:
        """Remove one path and resolve its former electrical node."""
        v = wiring.cut(self.project.active_version, {route_id})
        self._apply(self.project.update_version(v))

    def delete_selection(self, owners: set[UUID], wire_ids: set[UUID]) -> None:
        """Remove all eligible selected objects as one edit."""
        v = wiring.cut(self.project.active_version, wire_ids, owners=owners)
        self._apply(self.project.update_version(v))

    def move_symbols(
        self,
        owners: set[UUID],
        delta: Point,
        *,
        disconnect: bool = False,
        wire_ids: set[UUID] | None = None,
        series: bool = False,
        direct: bool = False,
    ) -> None:
        """Validate and publish a single movement transaction."""
        v = schematic.move(
            self.project.active_version,
            owners,
            delta,
            disconnect=disconnect,
            wire_ids=wire_ids,
            direct=direct,
            series=series,
        )
        self._apply(self.project.update_version(v))

    def transform_symbol(self, owner: UUID, point: Point | None = None) -> None:
        """Move once, or rotate one quarter turn when point is omitted."""
        version = schematic.transform(self.project.active_version, owner, point)
        self._apply(self.project.update_version(version))

    def delete_symbol(self, owner: UUID) -> None:
        """Remove one symbol and retain its wiring in one edit."""
        version = schematic.remove(self.project.active_version, owner)
        self._apply(self.project.update_version(version))

    def set_layout(self, layout: Layout) -> None:
        """Validate a complete layout and adopt it as one immutable edit."""
        version = replace(self.project.active_version, layout=layout)
        self._apply(self.project.update_version(version))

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
