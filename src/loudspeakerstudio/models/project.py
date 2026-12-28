"""Immutable project state and cross-version driver references."""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field, replace
from uuid import UUID, uuid4

from ._identity import validate_id
from .circuits import Circuit, DriverElement
from .drivers import DriverSimulationSettings, Polarity, ProjectDriver
from .enclosure import Enclosures, Role
from .versions import CrossoverVersion, CrossoverVersions, DriverPolarity

MAX_DRIVERS = 512


def _driver_references(
    version: CrossoverVersion,
) -> Iterator[DriverElement | DriverPolarity]:
    """Include explicit normal polarity and skip unassigned driver elements."""
    for part in version.circuit.components:
        if isinstance(part, DriverElement) and part.driver_id is not None:
            yield part
    yield from version.driver_polarities


@dataclass(frozen=True, slots=True, kw_only=True)
class ResolvedDriver:
    """Derived view of one project driver and its polarity in one version.

    The driver exposes the original definition and current settings directly.
    Resolve again after editing the project. No corrections are applied.
    """

    driver: ProjectDriver
    polarity: Polarity

    def __post_init__(self) -> None:
        if not isinstance(self.driver, ProjectDriver):
            raise TypeError("driver must be a ProjectDriver")
        if not isinstance(self.polarity, Polarity):
            raise TypeError("polarity must be a Polarity")


@dataclass(frozen=True, slots=True, kw_only=True)
class AssignmentConflict:
    """An incompatible historical reference, identified independently of its label."""

    owner: UUID
    item: UUID | None
    driver_id: UUID
    electrical: bool
    label: str = field(compare=False)


@dataclass(frozen=True, slots=True, kw_only=True)
class Project:
    """An editable loudspeaker design, initially empty with Version 1 active.

    Each edit returns a validated project with the same project_id. Driver
    IDs are unique within the project. All assignments and explicit polarity
    entries must reference existing drivers, even in inactive versions.
    Incomplete circuits and missing measurements are valid editing states.
    """

    project_id: UUID = field(default_factory=uuid4)
    name: str = "Untitled"
    notes: str | None = None
    drivers: Sequence[ProjectDriver] = ()
    crossover_versions: CrossoverVersions = field(
        default_factory=CrossoverVersions.initial
    )

    enclosures: Enclosures = field(default_factory=Enclosures)
    # Derive diagnostics during the existing integrity pass. Never serialize
    # them or change the topology of a restored document.
    assignment_conflicts: tuple[AssignmentConflict, ...] = field(
        init=False, compare=False, repr=False
    )

    def __post_init__(self) -> None:
        validate_id("project_id", self.project_id)
        if not isinstance(self.name, str):
            raise TypeError("name must be a string")
        if not self.name.strip():
            raise ValueError("name must contain a non-whitespace character")
        if self.notes is not None and not isinstance(self.notes, str):
            raise TypeError("notes must be a string or None")
        if not isinstance(self.crossover_versions, CrossoverVersions):
            raise TypeError("crossover_versions must be CrossoverVersions")
        if not isinstance(self.drivers, Sequence) or isinstance(
            self.drivers, (str, bytes, bytearray)
        ):
            raise TypeError("drivers must be an ordered sequence")
        drivers = tuple(self.drivers)
        if len(drivers) > MAX_DRIVERS:
            raise ValueError(f"A project can contain at most {MAX_DRIVERS} drivers.")
        ids: dict[UUID, ProjectDriver] = {}
        issues: list[AssignmentConflict] = []
        for index, driver in enumerate(drivers):
            if not isinstance(driver, ProjectDriver):
                raise TypeError(f"drivers[{index}] must be a ProjectDriver")
            if driver.driver_id in ids:
                raise ValueError(f"Duplicate driver_id {driver.driver_id}")
            ids[driver.driver_id] = driver

        if not isinstance(self.enclosures, Enclosures):
            raise TypeError("Expected Enclosures")
        for variant in self.enclosures.variants:
            for back in variant.independent:
                if back.driver_id not in ids or ids[back.driver_id].definition.passive:
                    raise ValueError("Sealed-back components require a project driver.")
            for position, chamber in enumerate(variant.chambers, 1):
                for number, instance in enumerate(chamber.instances, 1):
                    if instance.driver_id not in ids:
                        raise ValueError(
                            f"Unknown enclosure driver {instance.driver_id}"
                        )
                    driver = ids[instance.driver_id]
                    if driver.definition.passive != (instance.role == Role.RADIATOR):
                        issues.append(
                            AssignmentConflict(
                                owner=chamber.id,
                                item=instance.id,
                                driver_id=driver.driver_id,
                                electrical=False,
                                label=f"{variant.name} · Volume {position} "
                                f"· #{number} · {driver.name}",
                            )
                        )

        for version in self.crossover_versions.versions:
            for entry in _driver_references(version):
                if entry.driver_id not in ids:
                    source = "polarity entry"
                    if isinstance(entry, DriverElement):
                        source = f"component {entry.reference} ({entry.component_id})"
                    raise ValueError(
                        f"Version {version.version_id}, {source} references "
                        f"unknown driver_id {entry.driver_id}"
                    )
                assert entry.driver_id is not None
                driver = ids[entry.driver_id]
                if driver.definition.passive:
                    label = (
                        entry.reference
                        if isinstance(entry, DriverElement)
                        else "polarity"
                    )
                    issues.append(
                        AssignmentConflict(
                            owner=version.version_id,
                            item=entry.component_id
                            if isinstance(entry, DriverElement)
                            else None,
                            driver_id=driver.driver_id,
                            electrical=True,
                            label=f"{version.name} / {label} · {driver.name}",
                        )
                    )
        object.__setattr__(self, "assignment_conflicts", tuple(issues))
        object.__setattr__(self, "drivers", drivers)

    @property
    def electrical_drivers(self) -> tuple[ProjectDriver, ...]:
        """Preserve project order, including unclassified drivers."""
        return tuple(d for d in self.drivers if not d.definition.passive)

    def chamber_role(self, driver_id: UUID) -> Role:
        return Role.for_classification(
            self.get_driver(driver_id).definition.classification
        )

    def assign_to_chamber(
        self, driver_id: UUID, *, role: Role | None = None, replace_model: bool = False
    ) -> "Project":
        """Add one instance without changing the selected chamber or its principle."""
        actual = self.chamber_role(driver_id)
        if role is not None and role is not actual:
            raise ValueError(
                "This chassis does not match the selected assignment section."
            )
        return replace(
            self,
            enclosures=self.enclosures.assign(
                driver_id, actual, replace_model=replace_model
            ),
        )

    def checked_against(self, before: "Project") -> "Project":
        """Reject new conflicts while allowing one legacy repair at a time."""
        if self.assignment_conflicts:
            prior = set(before.assignment_conflicts)
            added = [i.label for i in self.assignment_conflicts if i not in prior]
            if added:
                raise ValueError(
                    "Passive Radiator classification conflicts with "
                    + ", ".join(added)
                    + ". Reassign symbols and clear unused polarity entries. "
                    "Remove incompatible enclosure instances first. Select Passive "
                    "Radiator to access inactive instances."
                )
        return self

    def electrical_problem(self, version_id: UUID) -> str:
        """Check the original version before pruning branches or reusing a solve."""
        for issue in self.assignment_conflicts:
            if issue.electrical and issue.owner == version_id:
                return f"Passive Radiator in {issue.label}. Resolve the assignment."
        return ""

    def rename(self, name: str) -> "Project":
        """Preserve the supplied nonblank name verbatim."""
        return replace(self, name=name)

    def with_notes(self, notes: str | None) -> "Project":
        """Replace the project notes or clear them with None."""
        return replace(self, notes=notes)

    def _driver_index(self, driver_id: UUID) -> int:
        validate_id("driver_id", driver_id)
        for index, driver in enumerate(self.drivers):
            if driver.driver_id == driver_id:
                return index
        raise KeyError(f"Unknown driver_id {driver_id}")

    def get_driver(self, driver_id: UUID) -> ProjectDriver:
        """Look up the current driver by UUID, raising KeyError if absent."""
        return self.drivers[self._driver_index(driver_id)]

    def add_driver(self, driver: ProjectDriver) -> "Project":
        """Append a driver with a new ID. Display names may repeat."""
        return replace(self, drivers=(*self.drivers, driver))

    def update_driver(self, driver: ProjectDriver) -> "Project":
        """Replace only the instance with this UUID, preserving its position."""
        if not isinstance(driver, ProjectDriver):
            raise TypeError("driver must be a ProjectDriver")
        index = self._driver_index(driver.driver_id)
        drivers = list(self.drivers)
        drivers[index] = driver
        updated = replace(self, drivers=drivers)
        if self.drivers[index].definition.passive != driver.definition.passive:
            updated.checked_against(self)
        return updated

    def rename_driver(self, driver_id: UUID, name: str) -> "Project":
        """Change the display name without changing electrical assignments."""
        return self.update_driver(replace(self.get_driver(driver_id), name=name))

    def set_driver_settings(
        self, driver_id: UUID, settings: DriverSimulationSettings
    ) -> "Project":
        """Set the driver's shared settings for all versions."""
        driver = self.get_driver(driver_id)
        return self.update_driver(replace(driver, settings=settings))

    def versions_using_driver(self, driver_id: UUID) -> tuple[CrossoverVersion, ...]:
        """List each referencing version once in collection order."""
        self.get_driver(driver_id)
        return tuple(
            version
            for version in self.crossover_versions.versions
            if any(ref.driver_id == driver_id for ref in _driver_references(version))
        )

    def chambers_using_driver(self, driver_id: UUID) -> tuple[str, ...]:
        return tuple(
            f"{v.name} · Volume {v.chambers.index(c) + 1}"
            if len(v.chambers) > 1
            else v.name
            for v in self.enclosures.variants
            for c in v.chambers
            if any(i.driver_id == driver_id for i in c.instances)
        ) + tuple(
            v.name
            for v in self.enclosures.variants
            if any(i.driver_id == driver_id for i in v.independent)
        )

    def remove_driver(self, driver_id: UUID) -> "Project":
        """Reject removal until all assignments and explicit polarities are gone."""
        references = self.versions_using_driver(driver_id)
        if references:
            ids = ", ".join(str(version.version_id) for version in references)
            raise ValueError(f"Driver {driver_id} is used by versions {ids}")
        if self.chambers_using_driver(driver_id):
            raise ValueError("Unassign this driver from its enclosures first.")
        remaining = tuple(d for d in self.drivers if d.driver_id != driver_id)
        return replace(self, drivers=remaining)

    def resolve_driver(self, driver_id: UUID, version_id: UUID) -> ResolvedDriver:
        """Resolve both IDs explicitly, even for a driver awaiting placement."""
        driver = self.get_driver(driver_id)
        version = self.crossover_versions.get(version_id)
        if driver.definition.passive:
            raise ValueError("A Passive Radiator cannot be electrically driven.")
        return ResolvedDriver(driver=driver, polarity=version.polarity_for(driver_id))

    @property
    def active_version(self) -> CrossoverVersion:
        """Return the selected version, including its circuit."""
        return self.crossover_versions.active_version

    def create_version(self) -> "Project":
        """Append and activate a new empty version."""
        return replace(self, crossover_versions=self.crossover_versions.create())

    def duplicate_version(self, version_id: UUID) -> "Project":
        """Append and activate an independently editable copy."""
        versions = self.crossover_versions.duplicate(version_id)
        return replace(self, crossover_versions=versions).checked_against(self)

    def activate_version(self, version_id: UUID) -> "Project":
        """Select an existing version without reordering."""
        versions = self.crossover_versions.activate(version_id)
        return replace(self, crossover_versions=versions)

    def rename_version(self, version_id: UUID, name: str) -> "Project":
        """Rename a version without changing its number."""
        versions = self.crossover_versions.rename(version_id, name)
        return replace(self, crossover_versions=versions)

    def delete_version(self, version_id: UUID) -> "Project":
        """Delete a version using the collection's selection and numbering rules."""
        versions = self.crossover_versions.delete(version_id)
        return replace(self, crossover_versions=versions)

    def update_version(self, version: CrossoverVersion) -> "Project":
        """Replace one version by UUID and validate all driver references."""
        versions = self.crossover_versions.update(version)
        return replace(self, crossover_versions=versions).checked_against(self)

    def set_circuit(self, version_id: UUID, circuit: Circuit) -> "Project":
        """Replace a version's circuit, preserving its polarity entries."""
        version = self.crossover_versions.get(version_id)
        return self.update_version(replace(version, circuit=circuit))

    def set_polarity(
        self, version_id: UUID, driver_id: UUID, polarity: Polarity
    ) -> "Project":
        """Store an explicit polarity for one driver in one version."""
        versions = self.crossover_versions.set_polarity(version_id, driver_id, polarity)
        return replace(self, crossover_versions=versions).checked_against(self)
