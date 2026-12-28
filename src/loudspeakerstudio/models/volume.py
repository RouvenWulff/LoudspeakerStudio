"""Evaluate the occupied volume of one chamber without acoustic assumptions."""

from dataclasses import dataclass, replace
from decimal import Decimal, localcontext
from enum import StrEnum
from functools import lru_cache
from uuid import UUID

from .braces import Assembly, Brace, assemble
from .cabinet import AXES, EXTRAS, Cabinet, Geometry, exact
from .enclosure import (
    MAX_OPENINGS,
    Chamber,
    Enclosures,
    Principle,
    Role,
    Variant,
    VolumeDefinition,
    VolumeMode,
)
from .partitions import Internal, Layout, Partition, interior, subdivide
from .ports import PortResult, TuningMode, port_result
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


def sealed_drivers(chamber: Chamber, project: Project) -> tuple[float | None, ...]:
    """Only one dimension-derived chamber may own sealed-back displacement."""
    return tuple(
        project.get_driver(i.driver_id).definition.specifications.displacement_m3
        for v in project.enclosures.variants
        if not v.shell and v.independent and any(c.id == chamber.id for c in v.chambers)
        for i in v.independent
    )


def duct_panel(v: Variant, c: Chamber) -> tuple[Cabinet, Decimal]:
    """Equivalent penetration for equal ducts, with a separate clearance limit."""
    box = v.shell or c.cabinet
    faces = {m.id: m.face for m in v.mounts}
    if c.port.count > MAX_OPENINGS:
        if v.shell:
            raise ValueError("Check duct placement before subdividing this cabinet.")
        return box, exact(box.panel("front") or 0)
    panels = [exact(box.panel(faces.get(uid, "rear")) or 0) for uid in c.openings]
    if not v.shell and (
        not any(uid in faces for uid in c.openings) or not box.geometry().clear
    ):
        return box, exact(box.panel("front") or 0)
    # The mean panel describes penetration only. Reusing the original
    # front footprint/depth checks here would invent a mounting plane.
    return Cabinet(front=float(sum(panels) / len(panels))), max(panels)


def installed_panel(c: Chamber, project: Project) -> tuple[Cabinet, Decimal | None]:
    for v in project.enclosures.variants:
        if not v.shell and v.mounts and any(r.id == c.id for r in v.chambers):
            return duct_panel(v, c)
    return c.cabinet, None


def unequal_displacement(
    c: Chamber, box: Cabinet, faces: dict[UUID, str]
) -> PortResult:
    """Only physical displacements are meaningful for unlike ducts."""
    total = Decimal()
    for uid, port in c.ducts:
        if port.mode != TuningMode.FIXED:
            return PortResult(error=c.issue, impossible=True)
        panel = Cabinet(front=box.panel(faces.get(uid, "rear")))
        item = port_result(replace(port, count=1), panel, None, direct=True)
        if item.displacement_m3 is None:
            return PortResult(error=c.issue, impossible=True)
        total += item.displacement_m3
    return PortResult(displacement_m3=total, error=c.issue)


def bracing(v: Variant, box: Cabinet) -> Assembly:
    if not v.braces:
        return Assembly()
    if not box.geometry().clear:
        return Assembly(
            errors={b.id: "Define valid cabinet dimensions." for b in v.braces}
        )
    cached = _stock(box, v.partitions, v.internals, v.braces)
    # Hardware errors are transient and may differ between equal boxes.
    return Assembly(cached.stock.copy(), cached.errors.copy())


@lru_cache(maxsize=32)
def _stock(
    box: Cabinet,
    cuts: tuple[Partition, ...],
    boxes: tuple[Internal, ...],
    braces: tuple[Brace, ...],
) -> Assembly:
    """Share one connectivity traversal across ledger, drawing and acoustic reads."""
    layout = (
        subdivide(box, cuts, boxes)
        if cuts or boxes
        else Layout(dict.fromkeys((b.room for b in braces), interior(box)), {})
    )
    return assemble(braces, layout)


def single_bracing(chamber: Chamber, project: Project) -> Variant | None:
    return next(
        (
            v
            for v in project.enclosures.variants
            if not v.shell and any(b.room == chamber.id for b in v.braces)
        ),
        None,
    )


def balance(chamber: Chamber, project: Project) -> Balance:
    """Subtract each installed instance once, giving its local override priority."""
    cabinet = chamber.cabinet
    geometry = cabinet.geometry()
    groups: list[list[float | None]] = [[], [], [getattr(cabinet, k) for k in EXTRAS]]
    issues: list[VolumeIssue] = []
    variant = single_bracing(chamber, project)
    wood = Decimal()
    if variant:
        material = bracing(variant, cabinet)
        if material.error:
            issues.append(VolumeIssue.INVALID_GEOMETRY)
        wood = material.material(chamber.id)
        if not variant.include_manual:
            groups[2][0] = 0
    if geometry.gross is None:
        issues.append(
            VolumeIssue.MISSING_GEOMETRY
            if geometry.missing
            else VolumeIssue.INVALID_GEOMETRY
        )
    groups[0].extend(sealed_drivers(chamber, project))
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
    if wood:
        occupied += wood
        totals[2] = (totals[2] or Decimal()) + wood
    remaining = None
    if geometry.gross is not None:
        if occupied >= geometry.gross:
            issues.append(VolumeIssue.NONPOSITIVE)
        else:
            remaining = geometry.gross - occupied
    port = None
    if chamber.principle == Principle.REFLEX:
        panel, thickest = installed_panel(chamber, project)
        port = port_result(
            chamber.port,
            panel,
            None if VolumeIssue.ASSIGNMENT_CONFLICT in issues else remaining,
            minimum_m=thickest,
            direct=False,
        )
        if chamber.individual:
            port = unequal_displacement(
                chamber,
                cabinet,
                {
                    m.id: m.face
                    for v in project.enclosures.variants
                    if any(r.id == chamber.id for r in v.chambers)
                    for m in v.mounts
                },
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
    next_design = designs.set_volume(VolumeDefinition(mode, value), keep_target=True)
    updated = next_design.chamber
    assert updated
    if mode == VolumeMode.NET and updated.empty_passive_plan:
        updated = replace(
            updated, principle=Principle.PASSIVE, empty_passive_plan=False
        )
    return next_design._edit(updated.physical_loading())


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
    if chamber.individual and chamber.volume_mode == VolumeMode.NET:
        return PortResult(error=chamber.issue)
    if chamber.volume_mode == VolumeMode.NET:
        panel, thickest = installed_panel(chamber, project)
        return port_result(
            chamber.port,
            Cabinet(front=panel.panel("front")) if chamber.port.whole_mm else panel,
            effective_volume(chamber, project).net_m3,
            direct=True,
            minimum_m=thickest,
        )
    result = balance(chamber, project).port
    assert result is not None
    return result


def required_gross(c: Chamber, project: Project, target: Decimal) -> Decimal:
    """Invert only known displacements, resolving port geometry at the target."""
    before = balance(c, project)
    if VolumeIssue.ASSIGNMENT_CONFLICT in before.issues:
        raise ValueError("Resolve incompatible enclosure assignments.")
    gross = target + sum(
        v
        for v in (before.drivers, before.radiators, before.additional)
        if v is not None
    )
    if c.principle == Principle.REFLEX:
        panel, thickest = installed_panel(c, project)
        port = port_result(c.port, panel, target, direct=True, minimum_m=thickest)
        if port.error or port.displacement_m3 is None:
            raise ValueError(
                port.error or "Check port wall and front panel penetration."
            )
        gross += port.displacement_m3
    return gross


def fit_net_volume(project: Project, target: Decimal, axis: str) -> Enclosures:
    """Solve for one outer dimension, checking the ordinary forward branch."""
    designs = project.enclosures
    c = designs.chamber
    if not c or axis not in AXES:
        raise ValueError("Choose the dimension to adjust.")
    fitted = fit_dimension(c, project, target, axis)
    return switch_volume(project, VolumeMode.DIMENSIONS).set_cabinet(fitted.cabinet)


def fit_dimension(c: Chamber, project: Project, target: Decimal, axis: str) -> Chamber:
    """Resolve a dependent axis without editing the selected design."""
    VolumeDefinition(VolumeMode.NET, target)
    cabinet = c.cabinet
    with localcontext(prec=50):
        area = Decimal(1)
        for key in AXES:
            allowance = cabinet.allowance(key)
            if allowance is None:
                raise ValueError("Enter panel thickness first.")
            if key != axis:
                outer = cabinet.dimension(key, False)
                if outer is None or exact(outer) <= allowance:
                    raise ValueError(f"Enter a valid fixed {key} first.")
                area *= exact(outer) - allowance
        gross = required_gross(c, project, target)
        extra = cabinet.allowance(axis)
        assert extra is not None
        if variant := single_bracing(c, project):
            # In a single rectangular room every spanning solid grows linearly.
            # Remove its varying part from both required volume and free area.
            clear = cabinet.dimension(axis, True)
            assembly = bracing(variant, cabinet)
            if clear is None or assembly.error:
                raise ValueError(assembly.error or "Check brace dimensions.")
            direction = ("width", "height", "depth").index(axis)
            occupied_area = sum(
                (
                    s.growth(direction) * 1000
                    for s in assembly.stock.values()
                    if s.brace.room == c.id
                ),
                Decimal(),
            )
            area -= occupied_area
            gross -= occupied_area * exact(clear)
            if area <= 0 or gross <= 0:
                raise ValueError("Check available space around braces.")
        fitted = replace(c, cabinet=cabinet.change(axis, float(gross / area + extra)))
        check = balance(fitted, project)
        if check.port and (check.port.error or not check.port.fits):
            raise ValueError(
                check.port.error or "The port does not fit the proposed cabinet."
            )
        if check.net is None or abs(check.net - target) > target * Decimal("1e-12"):
            raise ValueError(
                check.geometry.error
                or "Cannot reproduce this volume with the current settings."
            )
        return fitted
