"""Evaluate the occupied volume of one chamber without acoustic assumptions."""

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from .cabinet import EXTRAS, Geometry, exact
from .enclosure import (
    Chamber,
    Enclosures,
    Principle,
    Role,
    VolumeDefinition,
    VolumeMode,
)
from .ports import PortResult, port_result
from .project import Project


class VolumeIssue(StrEnum):
    MISSING_NET = "missing_net"
    MISSING_GEOMETRY = "missing_geometry"
    INVALID_GEOMETRY = "invalid_geometry"
    ASSIGNMENT_CONFLICT = "assignment_conflict"
    MISSING_RADIATOR = "missing_radiator"
    DRIVER_DISPLACEMENT = "driver_displacement"
    RADIATOR_DISPLACEMENT = "radiator_displacement"
    ADDITIONAL_DISPLACEMENT = "additional_displacement"
    INVALID_PORT = "invalid_port"
    PORT_DISPLACEMENT = "port_displacement"
    NONPOSITIVE = "nonpositive"


_INVALID = frozenset(
    (
        VolumeIssue.INVALID_GEOMETRY,
        VolumeIssue.NONPOSITIVE,
        VolumeIssue.INVALID_PORT,
        VolumeIssue.ASSIGNMENT_CONFLICT,
    )
)


@dataclass(frozen=True, slots=True)
class EffectiveVolume:
    """Volume readiness only. A complete definition can still be invalid."""

    mode: VolumeMode
    net_m3: Decimal | None
    issues: tuple[VolumeIssue, ...]

    @property
    def valid(self) -> bool:
        return self.net_m3 is not None

    @property
    def has_invalid_inputs(self) -> bool:
        return any(issue in _INVALID for issue in self.issues)

    @property
    def complete(self) -> bool:
        return all(issue in _INVALID for issue in self.issues)


@dataclass(frozen=True, slots=True)
class Balance:
    geometry: Geometry
    drivers: Decimal | None
    radiators: Decimal | None
    additional: Decimal | None
    remaining: Decimal | None
    net: Decimal | None
    issues: tuple[VolumeIssue, ...]
    port: PortResult | None = None

    @property
    def warnings(self) -> tuple[str, ...]:
        messages = []
        if VolumeIssue.ASSIGNMENT_CONFLICT in self.issues:
            messages.append("Resolve incompatible enclosure assignments.")
        if VolumeIssue.NONPOSITIVE in self.issues:
            messages.append("Displacement leaves no positive volume.")
        if VolumeIssue.INVALID_PORT in self.issues:
            messages.append("Port configuration invalid.")
        return tuple(messages)

    @property
    def omission_note(self) -> str:
        missing = [
            label
            for issue, label in (
                (VolumeIssue.DRIVER_DISPLACEMENT, "driver"),
                (VolumeIssue.RADIATOR_DISPLACEMENT, "radiator"),
                (VolumeIssue.ADDITIONAL_DISPLACEMENT, "additional"),
                (VolumeIssue.PORT_DISPLACEMENT, "port"),
            )
            if issue in self.issues
        ]
        if not missing:
            return ""
        return (
            "Only known displacements are subtracted. "
            "Unspecified values count as zero (" + ", ".join(missing) + ")."
        )


def balance(chamber: Chamber, project: Project) -> Balance:
    """Subtract each installed instance once, giving its local override priority."""
    cabinet = chamber.cabinet
    geometry = cabinet.geometry()
    groups: list[list[float | None]] = [[], [], [getattr(cabinet, k) for k in EXTRAS]]
    issues: list[VolumeIssue] = []
    if geometry.gross is None:
        issues.append(
            VolumeIssue.MISSING_GEOMETRY
            if geometry.missing
            else VolumeIssue.INVALID_GEOMETRY
        )
    for instance in chamber.active_instances:
        if project.chamber_role(instance.driver_id) != instance.role:
            groups[int(instance.role == Role.RADIATOR)].append(None)
            if VolumeIssue.ASSIGNMENT_CONFLICT not in issues:
                issues.append(VolumeIssue.ASSIGNMENT_CONFLICT)
            continue
        definition = project.get_driver(instance.driver_id).definition
        volume = instance.displacement_m3
        if volume is None:
            volume = definition.specifications.displacement_m3
        groups[int(instance.role == Role.RADIATOR)].append(volume)
    for group, issue in zip(
        groups,
        (
            VolumeIssue.DRIVER_DISPLACEMENT,
            VolumeIssue.RADIATOR_DISPLACEMENT,
            VolumeIssue.ADDITIONAL_DISPLACEMENT,
        ),
        strict=True,
    ):
        if None in group:
            issues.append(issue)
    if chamber.principle == Principle.PASSIVE and not groups[1]:
        issues.append(VolumeIssue.MISSING_RADIATOR)
        groups[1].append(None)
    totals = []
    occupied = Decimal(0)
    for group in groups:
        known = sum((exact(v) for v in group if v is not None), Decimal(0))
        occupied += known
        totals.append(None if group and all(v is None for v in group) else known)
    remaining = None
    if geometry.gross is not None:
        if occupied >= geometry.gross:
            issues.append(VolumeIssue.NONPOSITIVE)
        else:
            remaining = geometry.gross - occupied
    port = None
    if chamber.principle == Principle.REFLEX:
        port = port_result(
            chamber.port,
            cabinet,
            None if VolumeIssue.ASSIGNMENT_CONFLICT in issues else remaining,
            direct=False,
        )
        if port.displacement_m3 is None:
            issues.append(
                VolumeIssue.INVALID_PORT
                if port.impossible
                else VolumeIssue.PORT_DISPLACEMENT
            )
        elif remaining is not None:
            remaining -= port.displacement_m3
            if remaining <= 0:
                remaining = None
                issues.append(VolumeIssue.NONPOSITIVE)
            elif port.net_m3 is not None:
                remaining = port.net_m3
    return Balance(
        geometry,
        totals[0],
        totals[1],
        totals[2],
        remaining,
        None if any(i in _INVALID for i in issues) else remaining,
        tuple(issues),
        port,
    )


def effective_volume(chamber: Chamber, project: Project) -> EffectiveVolume:
    """Single SI input for future solvers. Manual air volume is already net."""
    mode = chamber.volume_mode
    if mode == VolumeMode.NET:
        assert chamber.volume
        value = chamber.volume.manual_m3
        return EffectiveVolume(
            mode, value, () if value is not None else (VolumeIssue.MISSING_NET,)
        )
    result = balance(chamber, project)
    return EffectiveVolume(mode, result.net, result.issues)


def switch_volume(project: Project, mode: VolumeMode) -> Enclosures:
    """Seed only on first entry. An explicitly cleared value stays empty."""
    designs = project.enclosures
    chamber = designs.chamber
    if chamber is None:
        raise ValueError("Select an enclosure first.")
    if mode == chamber.volume_mode:
        return designs
    value = (
        chamber.volume.manual_m3 if chamber.volume else balance(chamber, project).net
    )
    return designs.set_volume(VolumeDefinition(mode, value))


def adopt_calculated(project: Project) -> Enclosures:
    """Replace the current manual definition only on an explicit request."""
    chamber = project.enclosures.chamber
    if not chamber or chamber.volume_mode != VolumeMode.NET:
        raise ValueError("Select Net Volume first.")
    value = balance(chamber, project).net
    if value is None:
        raise ValueError("A positive calculated volume is required.")
    return project.enclosures.set_volume(VolumeDefinition(VolumeMode.NET, value))


def resolve_port(chamber: Chamber, project: Project) -> PortResult:
    """Resolve the active port from the same volume used by the balance."""
    if chamber.principle != Principle.REFLEX:
        raise ValueError("Select Bass Reflex first.")
    if chamber.volume_mode == VolumeMode.NET:
        return port_result(
            chamber.port,
            chamber.cabinet,
            effective_volume(chamber, project).net_m3,
            direct=True,
        )
    result = balance(chamber, project).port
    assert result is not None
    return result
