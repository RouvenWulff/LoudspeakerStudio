"""Immutable edit boundaries. Share measurements, never calculation workspaces."""

from dataclasses import dataclass, replace
from time import monotonic
from uuid import UUID, uuid4

from loudspeakerstudio.models import AcousticMeasurement, DriverElement, Project

from .rooms import protect_links
from .simulation import (
    AcousticReference,
    Confirmation,
    Context,
    WorkspaceSimulation,
    scope,
)


@dataclass(frozen=True)
class State:
    project: Project
    metadata: tuple[tuple[AcousticMeasurement, AcousticReference], ...]
    confirmed: frozenset[AcousticMeasurement]
    choices: tuple[tuple[Context, Confirmation], ...]

    @classmethod
    def read(cls, project: Project, owner: WorkspaceSimulation) -> "State":
        return cls(
            project,
            tuple(owner.metadata.items()),
            owner.confirmed,
            tuple(owner.context_choices.items()),
        )

    def apply(self, owner: WorkspaceSimulation) -> None:
        owner.metadata = dict(self.metadata)
        owner.confirmed = self.confirmed
        owner.context_choices = dict(self.choices)

    def workspace(self) -> WorkspaceSimulation:
        owner = WorkspaceSimulation(self.project.project_id)
        self.apply(owner)
        return owner

    @property
    def assignments(self) -> set[UUID]:
        return {
            p.driver_id
            for p in self.project.active_version.circuit.components
            if isinstance(p, DriverElement) and p.driver_id
        }

    def conflict(self, target: Project) -> bool:
        if self.project.active_version.version_id != target.active_version.version_id:
            return True
        drivers = {d.driver_id: d for d in target.drivers}
        polarities = {
            p.driver_id for p in self.project.active_version.driver_polarities
        }
        return any(
            uid not in drivers
            or drivers[uid].definition.passive
            != self.project.get_driver(uid).definition.passive
            or drivers[uid].definition.acoustic_measurements
            != self.project.get_driver(uid).definition.acoustic_measurements
            or drivers[uid].definition.impedance_measurement
            != self.project.get_driver(uid).definition.impedance_measurement
            for uid in self.assignments | polarities
        )

    def restore(self, current: "State") -> "State":
        """Fork changed shared settings to protect other versions."""
        project = current.project
        v = self.project.active_version
        mapping: dict[UUID, UUID] = {}
        for uid in self.assignments:
            driver = project.get_driver(uid)
            original = self.project.get_driver(uid)
            if driver.settings == original.settings:
                continue
            if any(
                other.version_id != v.version_id
                for other in project.versions_using_driver(uid)
            ):
                mapping[uid] = uuid4()
                project = project.add_driver(
                    replace(
                        original,
                        driver_id=mapping[uid],
                        name=original.name + " (restored)",
                        definition=replace(original.definition, definition_id=uuid4()),
                    )
                )
            else:
                project = project.update_driver(
                    replace(driver, settings=original.settings)
                )
        if mapping:
            parts = tuple(
                replace(p, driver_id=mapping[p.driver_id])
                if isinstance(p, DriverElement) and p.driver_id in mapping
                else p
                for p in v.circuit.components
            )
            v = replace(
                v,
                circuit=replace(v.circuit, components=parts),
                driver_polarities=tuple(
                    replace(p, driver_id=mapping.get(p.driver_id, p.driver_id))
                    for p in v.driver_polarities
                ),
            )
        project = project.update_version(replace(v, name=project.active_version.name))
        project = protect_links(self.project, project)
        choices = {k: c for k, c in current.choices if k.version_id != v.version_id}
        for context, choice in self.choices:
            if context.version_id == v.version_id and context == scope(
                self.project, context.direction
            ):
                choices[scope(project, context.direction)] = choice
        return replace(current, project=project, choices=tuple(choices.items()))


@dataclass(frozen=True)
class Entry:
    label: str
    state: State
    revision: int
    other_version: UUID


class History:
    """Revisions are unique even when editing after undo."""

    limit = 100

    def __init__(self) -> None:
        self.past: list[Entry] = []
        self.future: list[Entry] = []
        self.revision = self.saved = self._serial = 0
        self.gesture: object = None
        self._time = 0.0
        self.continuous = False

    def record(
        self, state: State, label: str, key: object = None, after: UUID | None = None
    ) -> None:
        now = monotonic()
        if (
            key is None
            or self.gesture != key
            or (not self.continuous and now - self._time > 0.45)
        ):
            self.past.append(
                Entry(
                    label,
                    state,
                    self.revision,
                    after or state.project.active_version.version_id,
                )
            )
            del self.past[: -self.limit]
        if key is None:
            self.continuous = False
        self.gesture = key
        self._time = now
        self._serial += 1
        self.revision = self._serial
        self.future.clear()

    def move(self, state: State, redo: bool) -> State:
        source, dest = (self.future, self.past) if redo else (self.past, self.future)
        entry = source.pop()
        project = state.project
        if entry.other_version != project.active_version.version_id:
            project = project.activate_version(entry.other_version)
        dest.append(
            Entry(
                entry.label,
                replace(state, project=project),
                self.revision,
                entry.state.project.active_version.version_id,
            )
        )
        self.gesture = None
        self.continuous = False
        self.revision = entry.revision
        return entry.state
