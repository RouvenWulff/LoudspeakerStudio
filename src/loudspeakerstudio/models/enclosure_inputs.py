"""Inventory available enclosure inputs without choosing a simulation model."""

from dataclasses import dataclass, fields
from enum import StrEnum
from uuid import UUID

from .drivers import ELECTRICAL, ThieleSmallParameters
from .enclosure import Chamber, Role, Topology, VolumeMode, Wiring
from .project import Project
from .volume import EffectiveVolume, effective_volume


class InputState(StrEnum):
    MISSING = "missing"
    INVALID = "invalid"
    SPECIFIED = "specified"
    DERIVED = "derived"


@dataclass(frozen=True, slots=True)
class Parameter:
    """A validated supplied value retains an explicit zero and its SI field name."""

    name: str
    value: float | None

    @property
    def state(self) -> InputState:
        return InputState.MISSING if self.value is None else InputState.SPECIFIED

    @property
    def explicit_zero(self) -> bool:
        return self.value == 0


@dataclass(frozen=True, slots=True)
class InstanceInputs:
    instance_id: UUID
    driver_id: UUID
    role: Role
    role_matches: bool
    parameters: tuple[Parameter, ...]


@dataclass(frozen=True, slots=True)
class ChamberInputs:
    volume: EffectiveVolume
    instances: tuple[InstanceInputs, ...]
    connection: Topology | None
    mixed_models: bool
    wiring: Wiring

    @property
    def volume_state(self) -> InputState:
        if not self.volume.valid:
            return (
                InputState.INVALID
                if self.volume.has_invalid_inputs
                else InputState.MISSING
            )
        if self.volume.mode == VolumeMode.NET:
            return InputState.SPECIFIED
        return InputState.DERIVED


def chamber_inputs(chamber: Chamber, project: Project) -> ChamberInputs:
    """Report only active instances. Never reinterpret conflicting legacy roles."""
    instances = []
    for item in chamber.active_instances:
        definition = project.get_driver(item.driver_id).definition
        matches = project.chamber_role(item.driver_id) == item.role
        parameters = []
        if matches:
            for field in fields(ThieleSmallParameters):
                if definition.passive and field.name in ELECTRICAL:
                    continue
                parameters.append(
                    Parameter(
                        field.name, getattr(definition.thiele_small, field.name, None)
                    )
                )
            for key in ("xmech_m", "rated_w", "peak_w"):
                if not definition.passive or key not in ELECTRICAL:
                    parameters.append(
                        Parameter(key, getattr(definition.specifications, key))
                    )
        instances.append(
            InstanceInputs(
                item.id, item.driver_id, item.role, matches, tuple(parameters)
            )
        )
    nominal = (
        project.get_driver(
            chamber.drivers[0].driver_id
        ).definition.specifications.nominal_ohm
        if chamber.drivers
        else None
    )
    return ChamberInputs(
        effective_volume(chamber, project),
        tuple(instances),
        chamber.connection,
        chamber.mixed,
        chamber.wiring(
            nominal,
            compatible=all(i.role_matches for i in instances if i.role == Role.DRIVER),
        ),
    )
