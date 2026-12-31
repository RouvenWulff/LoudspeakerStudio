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
    ComponentState,
    DriverDefinition,
    DriverElement,
    HorizontalSymmetry,
    MeasurementPlane,
    Polarity,
    Project,
    ProjectDriver,
)
from loudspeakerstudio.models.circuits import BassExtension
from loudspeakerstudio.models.enclosure import Enclosures, Role
from loudspeakerstudio.models.schematic import (
    DEFAULT_SOURCE,
    Layout,
    Placement,
    Point,
    Target,
)

from . import component_fields, schematic, wiring
from .box_alignment import tune_project
from .driver_fields import edit_field
from .editing import History, State
from .measurement_target import MeasurementTarget
from .project_files import (
    SizeCache,
    open_snapshot,
    save_project,
    validate_layout_edit,
    validate_size,
)
from .rooms import protect_links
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
    placement = Placement(source.component_id, DEFAULT_SOURCE, 90)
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
    version changes the current view and preserves outstanding edits.
    """

    def __init__(self, project: Project | None = None) -> None:
        self._project = project if project is not None else _start(Project())
        self._sizes = SizeCache()
        self.library_sources: dict[UUID, UUID] = {}
        self._modified = False
        self._path: Path | None = None
        self.geometry_original: Path | None = None
        self.simulation = WorkspaceSimulation(self.project.project_id)
        self.simulation.on_reference_change = self._changed
        self.history = History()
        self.reference: State | None = None
        self.comparisons: tuple[UUID, ...] = ()
        self.confirm_clear: Callable[[], bool] | None = None
        self._previous = self.state()
        self.on_change: Callable[[], None] | None = None

    def _notify(self) -> None:
        self._sizes.retain(self.project)
        valid = {v.version_id for v in self.project.crossover_versions.versions}
        self.comparisons = tuple(
            uid
            for uid in self.comparisons
            if uid in valid and uid != self.project.active_version.version_id
        )
        self._previous = self.state()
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
        if self.geometry_original and (
            target.resolve() == self.geometry_original.resolve()
            or target.exists()
            and self.geometry_original.exists()
            and target.samefile(self.geometry_original)
        ):
            raise OSError(
                "Save the geometry update to a new file to preserve the original."
            )
        save_project(target, self.project, self.simulation)
        self.geometry_original = None
        self.end_gesture()
        self.history.saved = self.history.revision
        self._path = target
        self._modified = False
        self._notify()

    def open_project(
        self, path: Path, approve: Callable[[], bool] | None = None
    ) -> bool:
        """Validate before prompting. A nested Save may overwrite the chosen file."""
        path = path.absolute()
        project, simulation, migrated = open_snapshot(path)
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
                    project, simulation, migrated = open_snapshot(path)
        self._replace(project, simulation, path, migrated=migrated)
        return True

    def new_project(self) -> None:
        """Start a fresh session after the caller has checked for unsaved edits."""
        project = _start(Project())
        self._replace(project, WorkspaceSimulation(project.project_id), None)

    def _replace(
        self,
        project: Project,
        simulation: WorkspaceSimulation,
        path: Path | None,
        *,
        recovered: bool = False,
        migrated: bool = False,
    ) -> None:
        self.geometry_original = path if migrated else None
        self.library_sources.clear()
        self.history = History()
        self.reference = None
        self.comparisons = ()
        self.simulation.on_reference_change = None
        self.simulation = simulation
        self.simulation.on_reference_change = self._changed
        self._project = protect_links(project, project)
        self._path = None if recovered else path
        self._modified = recovered
        if recovered:
            self.history.saved = -1
        self._notify()

    def state(self) -> State:
        return State.read(self.project, self.simulation)

    def recover(self, state: State, *, geometry_original: Path | None = None) -> None:
        """A recovery starts an unsaved session without an overwrite target."""
        # A recovered session must have a valid conventional result even
        # when opened in Drivers without any active Crossover consumers.
        simulation = state.workspace()
        simulation.refresh(state.project)
        self._replace(
            state.project,
            simulation,
            geometry_original,
            recovered=True,
            migrated=geometry_original is not None,
        )

    def gesture_boundary(self, begin: bool) -> None:
        self.history.gesture = None
        self.history.continuous = begin

    def end_gesture(self) -> None:
        self.gesture_boundary(False)

    def _release(self) -> bool:
        if self.reference and (not self.confirm_clear or not self.confirm_clear()):
            return False
        self.reference = None
        return True

    def _protect(self, target: State) -> bool:
        ref = self.reference
        if not ref:
            return True
        if (
            ref.conflict(target.project)
            or target.metadata != ref.metadata
            or target.confirmed != ref.confirmed
        ):
            return self._release()
        return True

    def _changed(self) -> None:
        # The workspace calls back after a recording declaration has changed.
        after = self.state()
        self._previous.apply(self.simulation)
        validate_size(after.project, after.workspace())
        if self._protect(after):
            self.history.record(self._previous, "Change Measurement References")
            after.apply(self.simulation)
            self._modified = True
        self._notify()

    def prepare_edit(self, updated: Project) -> Project:
        """Check the final tuned project before any library or history write."""
        if (
            updated.enclosures is not self.project.enclosures
            or updated.drivers is not self.project.drivers
        ):
            updated = protect_links(self.project, tune_project(updated, self.project))
        if updated.enclosures is not self.project.enclosures:
            validate_layout_edit(updated)
        if updated != self.project:
            cache = self._sizes if updated.drivers is self.project.drivers else None
            validate_size(updated, self.simulation, cache)
        return updated

    def _apply(
        self,
        updated: Project,
        label: str = "Edit Project",
        key: object = None,
        *,
        source: tuple[UUID, UUID] | None = None,
    ) -> None:
        if updated.project_id != self.project.project_id:
            # A different document must not inherit the previous file target,
            # reference declarations or history, even during a live refresh.
            simulation = WorkspaceSimulation(updated.project_id)
            validate_layout_edit(updated)
            validate_size(updated, simulation)
            if self._release():
                # Keep live views attached to their current simulation owner.
                self.simulation.refresh(updated)
                self._replace(updated, self.simulation, None, recovered=True)
            return
        updated = self.prepare_edit(updated)
        if updated == self.project:
            return
        before = self.state()
        if not self._protect(replace(before, project=updated)):
            return
        self.history.record(before, label, key, updated.active_version.version_id)
        if source:
            self.library_sources[source[0]] = source[1]
        self._project = updated
        self._modified = True
        self._notify()

    def undo(self, redo: bool = False) -> None:
        entries = self.history.future if redo else self.history.past
        if not entries or not self._protect(entries[-1].state):
            return
        target = self.history.move(self.state(), redo)
        target.apply(self.simulation)
        self._project = target.project
        self._modified = self.history.saved != self.history.revision
        self._notify()

    def redo(self) -> None:
        self.undo(True)

    def compare(self, ids: tuple[UUID, ...]) -> None:
        versions = self.project.crossover_versions
        if (
            len(set(ids)) != len(ids)
            or len(ids) > 2
            or versions.active_version.version_id in ids
        ):
            raise ValueError("Choose up to two other versions")
        for uid in ids:
            versions.get(uid)
        self.end_gesture()
        self.comparisons = ids
        self._notify()

    def set_reference(self) -> None:
        if self.reference is None:
            problem = self.project.electrical_problem(
                self.project.active_version.version_id
            )
            if problem:
                raise ValueError(problem)
            self.end_gesture()
            self.reference = self.state()
            self._notify()

    def clear_reference(self) -> None:
        self.end_gesture()
        self.reference = None
        self._notify()

    def restore_reference(self) -> None:
        if self.reference is None:
            return
        current = self.state()
        target = self.reference.restore(current)
        validate_size(target.project, target.workspace())
        self.reference = None
        self.end_gesture()
        if target.project != self.project or dict(target.choices) != dict(
            current.choices
        ):
            self.history.record(current, "Restore Reference")
            self._project = target.project
            target.apply(self.simulation)
            self._modified = True
        self._notify()

    def set_component_state(self, owner: UUID, state: ComponentState) -> None:
        v = self.project.active_version
        part = component_fields.component(v, owner)
        if not isinstance(part, component_fields.PASSIVES):
            raise ValueError("Choose a passive component")
        updated = component_fields.update(v, replace(part, state=state))
        label = {
            ComponentState.ACTIVE: "Activate",
            ComponentState.BYPASSED: "Bypass",
            ComponentState.OPEN_CIRCUIT: "Open",
        }[state]
        self._apply(self.project.update_version(updated), label + " Component")

    def rename_project(self, name: str) -> None:
        """Change the project's display name."""
        self._apply(self.project.rename(name), "Rename Project")

    def activate_version(self, version_id: UUID) -> None:
        """Navigate without changing the dirty state. Save the active ID on save."""
        if self.project.active_version.version_id != version_id:
            target = self.project.activate_version(version_id)
            if not self._release():
                return
            self.end_gesture()
            if version_id in self.comparisons:
                self.comparisons = tuple(
                    self.project.active_version.version_id if i == version_id else i
                    for i in self.comparisons
                )
            self._project = target
            self._notify()

    def create_version(self) -> None:
        """Create and activate a design with the source and reference only."""
        self._apply(_start(self.project.create_version()), "Create Version")

    def place_symbol(
        self,
        tool: schematic.Tool,
        point: Point,
        angle: int | None = None,
        *,
        series: bool = False,
        direct: bool = False,
        driver_id: UUID | None = None,
        create_driver: bool = False,
        template: schematic.Passive | None = None,
    ) -> UUID:
        """Publish placement, optional driver creation and assignment together."""
        project = self.project
        if driver_id is not None or create_driver:
            if tool != schematic.Tool.D or (create_driver and driver_id is not None):
                raise ValueError("Choose one driver assignment for a driver symbol.")
        elif tool is schematic.Tool.D:
            # The GUI resolves exhausted lists before calling. Programmatic
            # construction can still represent an unassigned legacy symbol.
            proposed = component_fields.proposal(project)
            driver_id = proposed.driver_id if proposed else None
        version, owner = schematic.insert(
            project.active_version,
            tool,
            point,
            angle,
            series=series,
            direct=direct,
            template=template,
        )
        if create_driver:
            driver = self._empty_driver()
            project = project.add_driver(driver)
            driver_id = driver.driver_id
        if driver_id is not None:
            version = component_fields.assign(project, version, owner, driver_id)
        self._apply(project.update_version(version), "Place Component")
        return owner

    def edit_component(
        self, owner: UUID, key: str, text: str, *, stepping: bool = False
    ) -> None:
        """Confirm a single engineering field in the active version."""
        v = self.project.active_version
        part = component_fields.edit(component_fields.component(v, owner), key, text)
        name = next(
            (
                f.label
                for f in component_fields.FIELDS.get(type(part), ())
                if f.key == key
            ),
            {
                "reference": "Designation",
                "coil_type": "Coil type",
                "wire_um": "Wire diameter",
                "dcr_link": "Resistance link",
                "tolerance_link": "Tolerance link",
            }.get(key, "Tolerance"),
        )
        self._apply(
            self.project.update_version(component_fields.update(v, part)),
            "Change " + name,
            (v.version_id, owner, key) if stepping else None,
        )

    def step_component(self, owner: UUID, series: str, steps: int) -> None:
        """Apply one wheel event as one immutable edit."""
        v = self.project.active_version
        part = component_fields.stepped(
            component_fields.component(v, owner), series, steps
        )
        field = component_fields.FIELDS[type(part)][0]
        self._apply(
            self.project.update_version(component_fields.update(v, part)),
            "Change " + field.label,
            (v.version_id, owner, field.key, series),
        )

    def set_extension(
        self, owner: UUID, settings: BassExtension, *, gesture: str = ""
    ) -> None:
        """Keep transition drags and wheel steps in the ordinary command history."""
        version = self.project.active_version
        part = component_fields.component(version, owner)
        if not isinstance(part, DriverElement) or part.driver_id is None:
            raise ValueError("Select an assigned driver.")
        updated = component_fields.update(version, replace(part, extension=settings))
        self._apply(
            self.project.update_version(updated),
            "Change Low Frequency Extension",
            (version.version_id, owner, "extension", gesture) if gesture else None,
        )

    def assign_driver(self, owner: UUID, driver_id: UUID) -> None:
        """Reassign the recording without changing the wiring."""
        v = component_fields.assign(
            self.project, self.project.active_version, owner, driver_id
        )
        self._apply(self.project.update_version(v), "Assign Driver")

    def set_component_polarity(self, owner: UUID, polarity: Polarity) -> None:
        """Change only this symbol, including when several use one recording."""
        v = self.project.active_version
        part = component_fields.component(v, owner)
        if not isinstance(part, DriverElement) or not isinstance(polarity, Polarity):
            raise ValueError("Choose a valid driver polarity.")
        if v.element_polarity(part) != polarity:
            updated = component_fields.update(v, replace(part, polarity=polarity))
            self._apply(self.project.update_version(updated), "Change Polarity")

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
        self._apply(self.project.update_version(v), "Connect Wire")

    def delete_wire(self, route_id: UUID) -> None:
        """Remove one path and resolve its former electrical node."""
        v = wiring.cut(self.project.active_version, {route_id})
        self._apply(self.project.update_version(v), "Delete Wire")

    def delete_selection(self, owners: set[UUID], wire_ids: set[UUID]) -> None:
        """Remove all eligible selected objects as one edit."""
        v = wiring.cut(self.project.active_version, wire_ids, owners=owners)
        self._apply(self.project.update_version(v), "Delete Selection")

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
        self._apply(self.project.update_version(v), "Move Components")

    def transform_symbol(self, owner: UUID, point: Point | None = None) -> None:
        """Move once, or rotate one quarter turn when point is omitted."""
        version = schematic.transform(self.project.active_version, owner, point)
        self._apply(
            self.project.update_version(version),
            "Rotate Component" if point is None else "Move Component",
        )

    def delete_symbol(self, owner: UUID) -> None:
        """Remove one symbol and retain its wiring in one edit."""
        version = schematic.remove(self.project.active_version, owner)
        self._apply(self.project.update_version(version), "Delete Component")

    def set_layout(self, layout: Layout) -> None:
        """Validate a complete layout and adopt it as one immutable edit."""
        version = replace(self.project.active_version, layout=layout)
        self._apply(self.project.update_version(version), "Edit Layout")

    def duplicate_version(self) -> None:
        """Duplicate the active design and select the copy."""
        self._apply(
            self.project.duplicate_version(self.project.active_version.version_id),
            "Duplicate Version",
        )

    def rename_version(self, name: str) -> None:
        """Rename the active design without changing its number."""
        self._apply(
            self.project.rename_version(self.project.active_version.version_id, name),
            "Rename Version",
        )

    def delete_version(self) -> None:
        """Delete the active design after confirmation by the caller."""
        self._apply(
            self.project.delete_version(self.project.active_version.version_id),
            "Delete Version",
        )

    def _available_name(self, base: str, number: int) -> str:
        names = {driver.name for driver in self.project.drivers}
        while f"{base} {number}" in names:
            number += 1
        return f"{base} {number}"

    def _empty_driver(self) -> ProjectDriver:
        return ProjectDriver(
            name=self._available_name("Driver", 1), definition=DriverDefinition()
        )

    def add_driver(self) -> UUID:
        """Append an empty project driver and return its selection ID."""
        driver = self._empty_driver()
        self._apply(self.project.add_driver(driver), "Add Driver")
        return driver.driver_id

    def edit_enclosure(
        self, designs: Enclosures, label: str, key: object = None
    ) -> None:
        """Record one design command through ordinary project history."""
        updated = replace(self.project, enclosures=designs).checked_against(
            self.project
        )
        self._apply(updated, label, key)

    def adopt_study(self, base: Project, updated: Project, label: str) -> None:
        if base is not self.project:
            raise ValueError("The project changed. Select the driver again.")
        self._apply(updated.checked_against(base), label)

    def place_component(
        self, base: Project, proposed: Project, source: tuple[UUID, UUID] | None = None
    ) -> None:
        """Publish a staged assignment and its mount as one history entry."""
        if base is not self.project:
            raise ValueError("Project changed. Choose the component again.")
        updated = proposed.checked_against(base)
        self._apply(updated, "Place Cabinet Component", source=source)

    def assign_to_chamber(
        self,
        driver_id: UUID,
        *,
        role: Role | None = None,
        replace_model: bool = False,
        keep_dimensions: bool = False,
    ) -> None:
        updated = self.project.assign_to_chamber(
            driver_id, role=role, replace_model=replace_model
        )
        if keep_dimensions:
            updated = replace(updated, enclosures=updated.enclosures.keep_dimensions())
        self._apply(updated, "Assign Driver")

    def clear_unused_polarities(self, driver_id: UUID) -> None:
        """Explicitly remove legacy polarity entries only after symbols are resolved."""
        project = self.project
        for v in project.versions_using_driver(driver_id):
            if any(
                isinstance(c, DriverElement) and c.driver_id == driver_id
                for c in v.circuit.components
            ):
                raise ValueError(f"Reassign the driver in {v.name} first.")
            project = project.update_version(
                replace(
                    v,
                    driver_polarities=tuple(
                        p for p in v.driver_polarities if p.driver_id != driver_id
                    ),
                )
            )
        self._apply(project, "Clear Unused Polarity")

    def select_enclosure(
        self, uid: UUID, *, chamber: bool = False, room: UUID | None = None
    ) -> None:
        """Remember the selection on save without recording an edit."""
        designs = self.project.enclosures
        selected = (
            designs.select_chamber(uid) if chamber else replace(designs, selected=uid)
        )
        if room is not None:
            selected = selected.select_chamber(room)
        if selected != designs:
            self.end_gesture()
            self._project = replace(self.project, enclosures=selected)
            self._notify()

    def add_from_library(
        self,
        definition: DriverDefinition,
        *,
        source_key: tuple[str, int, bytes] | None = None,
        to_chamber: bool = False,
        independent: bool = False,
        keep_dimensions: bool = False,
        replace_model: bool = False,
        role: Role | None = None,
    ) -> UUID:
        """Adopt one independent definition with fresh project defaults."""
        driver_id = self.create_driver_copy(
            definition,
            "Add from Library",
            source_key=source_key,
            source=definition.definition_id,
            role=role,
            to_chamber=to_chamber,
            independent=independent,
            keep_dimensions=keep_dimensions,
            replace_model=replace_model,
        )
        return driver_id

    def create_driver_copy(
        self,
        definition: DriverDefinition,
        label: str,
        *,
        role: Role | None,
        source: UUID | None = None,
        source_key: tuple[str, int, bytes] | None = None,
        to_chamber: bool = True,
        independent: bool = False,
        keep_dimensions: bool = False,
        replace_model: bool = False,
    ) -> UUID:
        """Publish the new driver only after its intended assignment succeeds."""
        if role is not None and not to_chamber:
            raise ValueError("An assignment section requires an enclosure.")
        base = " ".join(
            filter(None, (definition.manufacturer, definition.model))
        ).strip() or ("Passive Radiator" if definition.passive else "Driver")
        name = (
            self._available_name(base, 2)
            if any(d.name == base for d in self.project.drivers)
            else base
        )
        driver = ProjectDriver(
            name=name, definition=replace(definition, definition_id=uuid4())
        )
        if source_key is not None:
            from .studies import linked

            if str(definition.definition_id) != source_key[0]:
                raise ValueError("The library driver changed.")
            driver = linked(driver, source_key)
        project = self.project.add_driver(driver)
        if independent:
            project = replace(
                project, enclosures=project.enclosures.sealed_back(driver.driver_id)
            )
        elif to_chamber:
            project = project.assign_to_chamber(
                driver.driver_id, role=role, replace_model=replace_model
            )
        if keep_dimensions and to_chamber:
            project = replace(project, enclosures=project.enclosures.keep_dimensions())
        self._apply(
            project, label, source=(driver.driver_id, source) if source else None
        )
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
            frame=source.frame,
        )
        updated = self.project.add_driver(copy)
        origin = self.library_sources.get(driver_id)
        self._apply(
            updated,
            "Duplicate Driver",
            source=(copy.driver_id, origin) if origin else None,
        )
        return copy.driver_id

    def rename_driver(self, driver_id: UUID, name: str) -> None:
        """Preserve the project driver's identity and all version references."""
        self._apply(self.project.rename_driver(driver_id, name), "Rename Driver")

    def edit_driver_field(self, driver_id: UUID, key: str, text: str) -> None:
        """Apply one completed field edit to the latest driver snapshot."""
        if key == "name":
            self.rename_driver(driver_id, text)
            return
        updated = edit_field(self.project.get_driver(driver_id), key, text)
        self._apply(self.project.update_driver(updated), "Change Driver Properties")

    def remove_driver(self, driver_id: UUID) -> None:
        """Remove a confirmed driver subject to the project's reference checks."""
        self._apply(self.project.remove_driver(driver_id), "Remove Driver")

    def set_horizontal_symmetry(
        self, driver_id: UUID, mode: HorizontalSymmetry
    ) -> None:
        """Change one driver's policy through the ordinary undoable project edit."""
        driver = self.project.get_driver(driver_id)
        settings = replace(driver.settings, horizontal_symmetry=mode)
        if settings != driver.settings:
            self._apply(
                self.project.update_driver(replace(driver, settings=settings)),
                "Change Horizontal Symmetry",
            )

    def measurement_target(self, driver_id: UUID) -> MeasurementTarget:
        """Capture a project-owned driver snapshot before asking for user choices."""
        return MeasurementTarget(
            self.project.project_id, self.project.get_driver(driver_id)
        )

    def import_measurements(
        self,
        plan: "ImportPlan",
        *,
        run_validation: Callable[[Callable[[], DriverDefinition]], DriverDefinition]
        | None = None,
    ) -> None:
        """Validate before a single update on the calling thread."""
        target = plan.target
        target.check(self.project)
        definition = (
            plan.validate() if run_validation is None else run_validation(plan.validate)
        )
        target.check(self.project)
        driver = target.driver
        settings = driver.settings
        if (
            settings.horizontal_symmetry is None
            and not any(
                m.plane is MeasurementPlane.HORIZONTAL
                for m in driver.definition.acoustic_measurements
            )
            and any(
                m.plane is MeasurementPlane.HORIZONTAL
                for m in definition.acoustic_measurements
            )
        ):
            settings = replace(
                settings, horizontal_symmetry=HorizontalSymmetry.AUTOMATIC
            )
        self._apply(
            self.project.update_driver(
                replace(driver, definition=definition, settings=settings)
            ),
            "Import Measurements",
        )

    def remove_measurements(
        self, target: MeasurementTarget, slots: frozenset[int]
    ) -> None:
        """Apply a confirmed removal only to the reviewed snapshot."""
        target.check(self.project)
        driver = replace(target.driver, definition=target.without(slots))
        self._apply(self.project.update_driver(driver), "Remove Measurements")
