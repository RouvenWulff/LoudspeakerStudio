"""Immutable crossover versions and ordered, project-local version management."""

from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from uuid import UUID, uuid4

from ._identity import validate_id
from .circuits import Circuit, DriverElement
from .drivers import Polarity
from .schematic import Layout

MAX_VERSIONS = 256


def _validate_number(name: str, number: int) -> None:
    if not isinstance(number, int) or isinstance(number, bool):
        raise TypeError(f"{name} must be an integer")
    if number < 1:
        raise ValueError(f"{name} must be positive")


def _entries[T](name: str, items: Sequence[T], item_type: type[T]) -> tuple[T, ...]:
    if not isinstance(items, Sequence) or isinstance(items, (str, bytes, bytearray)):
        raise TypeError(f"{name} must be an ordered sequence")
    snapshot = tuple(items)
    for index, item in enumerate(snapshot):
        if not isinstance(item, item_type):
            raise TypeError(f"{name}[{index}] must be a {item_type.__name__}")
    return snapshot


@dataclass(frozen=True, slots=True, kw_only=True)
class DriverPolarity:
    """One explicit polarity keyed by the project driver's UUID."""

    driver_id: UUID
    polarity: Polarity

    def __post_init__(self) -> None:
        validate_id("driver_id", self.driver_id)
        if not isinstance(self.polarity, Polarity):
            raise TypeError("polarity must be Polarity.NORMAL or Polarity.INVERTED")


@dataclass(frozen=True, slots=True, kw_only=True)
class CrossoverVersion:
    """One design with a stable UUID, assigned number and nonblank display name.

    Circuit and driver polarities belong to this version. Component and node
    IDs are local to it. Driver IDs refer to the shared project, which will
    resolve them and supply the current level adjustment. Incomplete circuits
    and driver references awaiting project-level validation are allowed.
    """

    number: int
    name: str
    version_id: UUID = field(default_factory=uuid4)
    circuit: Circuit = field(default_factory=Circuit)
    driver_polarities: Sequence[DriverPolarity] = ()
    layout: Layout | None = None

    def __post_init__(self) -> None:
        validate_id("version_id", self.version_id)
        _validate_number("number", self.number)
        if not isinstance(self.name, str):
            raise TypeError("name must be a string")
        if not self.name.strip():
            raise ValueError("name must contain a non-whitespace character")
        if not isinstance(self.circuit, Circuit):
            raise TypeError("circuit must be a Circuit")
        if self.layout is not None:
            if not isinstance(self.layout, Layout):
                raise TypeError("Expected a schematic layout")
            self.layout.anchors(self.circuit)
        entries = _entries("driver_polarities", self.driver_polarities, DriverPolarity)
        seen: set[UUID] = set()
        for entry in entries:
            if entry.driver_id in seen:
                raise ValueError(f"Duplicate polarity for driver_id {entry.driver_id}")
            seen.add(entry.driver_id)
        object.__setattr__(self, "driver_polarities", entries)

    def polarity_for(self, driver_id: UUID) -> Polarity:
        """Return the driver's polarity or normal without adding an entry."""
        validate_id("driver_id", driver_id)
        for entry in self.driver_polarities:
            if entry.driver_id == driver_id:
                return entry.polarity
        return Polarity.NORMAL

    def element_polarity(self, part: DriverElement) -> Polarity:
        """Resolve the symbol override before the version's driver default."""
        if part.polarity is not None:
            return part.polarity
        return self.polarity_for(part.driver_id) if part.driver_id else Polarity.NORMAL


@dataclass(frozen=True, slots=True, kw_only=True)
class CrossoverVersions:
    """Ordered, nonempty version state. Each edit returns a validated new state.

    Use initial() for a new project. To reconstruct state, supply versions in
    collection order, the active UUID and the original next_number counter,
    including any gaps left by deletion. Operations on unknown IDs raise KeyError.
    """

    versions: Sequence[CrossoverVersion]
    active_version_id: UUID
    next_number: int

    def __post_init__(self) -> None:
        versions = _entries("versions", self.versions, CrossoverVersion)
        if len(versions) > MAX_VERSIONS:
            raise ValueError(
                f"A project can contain at most {MAX_VERSIONS} crossover versions."
            )
        if not versions:
            raise ValueError("versions must contain at least one version")
        validate_id("active_version_id", self.active_version_id)
        _validate_number("next_number", self.next_number)
        ids: set[UUID] = set()
        numbers: set[int] = set()
        for version in versions:
            if version.version_id in ids:
                raise ValueError(f"Duplicate version_id {version.version_id}")
            if version.number in numbers:
                raise ValueError(f"Duplicate version number {version.number}")
            ids.add(version.version_id)
            numbers.add(version.number)
        if self.active_version_id not in ids:
            raise ValueError("active_version_id must identify an existing version")
        if self.next_number <= max(numbers):
            raise ValueError("next_number must exceed every assigned version number")
        object.__setattr__(self, "versions", versions)

    @classmethod
    def initial(cls) -> "CrossoverVersions":
        """Start with an empty, active Version 1 and reserve number 2 next."""
        first = CrossoverVersion(number=1, name="Version 1")
        return cls(versions=(first,), active_version_id=first.version_id, next_number=2)

    def _index(self, version_id: UUID) -> int:
        validate_id("version_id", version_id)
        for index, version in enumerate(self.versions):
            if version.version_id == version_id:
                return index
        raise KeyError(f"Unknown version_id {version_id}")

    def get(self, version_id: UUID) -> CrossoverVersion:
        """Look up a version by UUID regardless of name or activation."""
        return self.versions[self._index(version_id)]

    @property
    def active_version(self) -> CrossoverVersion:
        """Return the single active version."""
        return self.get(self.active_version_id)

    def _append(self, source: CrossoverVersion | None) -> "CrossoverVersions":
        number = self.next_number
        name = f"Version {number}"
        if source is None:
            version = CrossoverVersion(number=number, name=name)
        else:
            version = replace(source, version_id=uuid4(), number=number, name=name)
        return replace(
            self,
            versions=(*self.versions, version),
            active_version_id=version.version_id,
            next_number=number + 1,
        )

    def create(self) -> "CrossoverVersions":
        """Append and activate a new empty design with normal polarity."""
        return self._append(None)

    def duplicate(self, version_id: UUID) -> "CrossoverVersions":
        """Activate a new version sharing the source's immutable circuit and entries."""
        return self._append(self.get(version_id))

    def activate(self, version_id: UUID) -> "CrossoverVersions":
        """Select an existing version without reordering or editing it."""
        version = self.get(version_id)
        return replace(self, active_version_id=version.version_id)

    def update(self, version: CrossoverVersion) -> "CrossoverVersions":
        """Replace the matching version, preserving number, position and activation."""
        if not isinstance(version, CrossoverVersion):
            raise TypeError("version must be a CrossoverVersion")
        index = self._index(version.version_id)
        if version.number != self.versions[index].number:
            raise ValueError("An existing version's number cannot change")
        versions = list(self.versions)
        versions[index] = version
        return replace(self, versions=versions)

    def rename(self, version_id: UUID, name: str) -> "CrossoverVersions":
        """Preserve the supplied nonblank name verbatim. Names may repeat."""
        return self.update(replace(self.get(version_id), name=name))

    def set_polarity(
        self, version_id: UUID, driver_id: UUID, polarity: Polarity
    ) -> "CrossoverVersions":
        """Set one driver's polarity in the selected version without activating it."""
        version = self.get(version_id)
        setting = DriverPolarity(driver_id=driver_id, polarity=polarity)
        entries = list(version.driver_polarities)
        for index, entry in enumerate(entries):
            if entry.driver_id == driver_id:
                entries[index] = setting
                break
        else:
            entries.append(setting)
        return self.update(replace(version, driver_polarities=entries))

    def delete(self, version_id: UUID) -> "CrossoverVersions":
        """Keep one version or more. Prefer the predecessor on active deletion."""
        index = self._index(version_id)
        if len(self.versions) == 1:
            raise ValueError("Cannot delete the last crossover version")
        remaining = list(self.versions)
        remaining.pop(index)
        active_id = self.active_version_id
        if version_id == active_id:
            active_id = remaining[max(0, index - 1)].version_id
        return replace(self, versions=remaining, active_version_id=active_id)
