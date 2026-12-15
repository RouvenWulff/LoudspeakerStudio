"""Immutable targets for measurement review and destructive commands."""

from dataclasses import dataclass, replace
from enum import Enum
from uuid import UUID

from loudspeakerstudio.models import (
    AcousticMeasurement,
    DriverDefinition,
    ImpedanceMeasurement,
    MeasurementPlane,
    Project,
    ProjectDriver,
)

type Measurement = AcousticMeasurement | ImpedanceMeasurement


class Group(Enum):
    """The visible inventory determines the physical import destination."""

    HORIZONTAL = "Horizontal"
    VERTICAL = "Vertical"
    IMPEDANCE = "Impedance"
    UNKNOWN = "Unknown plane"

    @property
    def plane(self) -> MeasurementPlane | None:
        if self is Group.HORIZONTAL:
            return MeasurementPlane.HORIZONTAL
        if self is Group.VERTICAL:
            return MeasurementPlane.VERTICAL
        return None


@dataclass(frozen=True, slots=True)
class MeasurementTarget:
    """Bind the project, driver and original inventory to one review.

    Positive or zero slots index the immutable acoustic tuple before sorting.
    The separate electrical entry uses -1. Even repeated unknown records can
    be selected independently. Slots expire with this snapshot.
    """

    project_id: UUID
    driver: ProjectDriver

    def check(self, project: Project) -> None:
        if project.project_id != self.project_id or not any(
            driver is self.driver for driver in project.drivers
        ):
            raise ValueError("The project or driver changed. Start a new review.")

    @property
    def label(self) -> str:
        return self.driver.name

    def import_title(self, group: Group) -> str:
        noun = "Measurement" if group is Group.IMPEDANCE else "Measurements"
        return f"Import {group.value} {noun} – {self.label}"

    def records(self, group: Group | None = None) -> dict[int, Measurement]:
        """Return original slots in display order, with unknown angles last."""
        definition = self.driver.definition
        rows: dict[int, Measurement] = {}
        if group is not Group.IMPEDANCE:
            included = [
                (i, record)
                for i, record in enumerate(definition.acoustic_measurements)
                if group is None or group.plane is record.plane
            ]
            if group is not None:
                included.sort(
                    key=lambda pair: (
                        pair[1].angle_deg is None,
                        pair[1].angle_deg or 0.0,
                    )
                )
            rows.update(included)
        if (
            group in (None, Group.IMPEDANCE)
            and definition.impedance_measurement is not None
        ):
            rows[-1] = definition.impedance_measurement
        return rows

    def without(self, slots: frozenset[int]) -> DriverDefinition:
        """Remove exactly these reviewed occurrences, retaining all other data."""
        if any(type(i) is not int for i in slots) or not slots.issubset(self.records()):
            raise ValueError("Invalid measurement selection.")
        definition = self.driver.definition
        if not slots:
            return definition
        return replace(
            definition,
            acoustic_measurements=tuple(
                m
                for i, m in enumerate(definition.acoustic_measurements)
                if i not in slots
            ),
            impedance_measurement=None
            if -1 in slots
            else definition.impedance_measurement,
        )
