"""Acoustic studies and explicit, isolated cabinet handoff. No live library reads."""

import re
from dataclasses import fields, replace
from uuid import UUID, uuid4

from loudspeakerstudio.models import DriverDefinition, ProjectDriver
from loudspeakerstudio.models.cabinet import Cabinet
from loudspeakerstudio.models.enclosure import (
    Enclosures,
    Role,
    SealedTuning,
    VolumeDefinition,
    VolumeMode,
)
from loudspeakerstudio.models.project import Project

Source = tuple[str, int, bytes]


def custom_name(name: str) -> str:
    """Recognize only generated names and their automatic copies."""
    return "" if re.fullmatch(r"Variant [0-9]+(?: copy(?: [0-9]+)?)*", name) else name


def start(designs: Enclosures, driver: UUID) -> Enclosures:
    """Apply the established first-use recommendation in tune_project on adoption."""
    result = (
        designs.add_variant()
        .set_volume(VolumeDefinition(VolumeMode.NET, None))
        .set_sealed(SealedTuning(target=True, axis="depth"))
        .start_design()
        .assign(driver, Role.DRIVER)
    )
    v = result.variant
    assert v
    return result.present(v.id, result.state(v))


def select(project: Project, uid: UUID, *, change: bool = False) -> Project:
    if project.chamber_role(uid) != Role.DRIVER:
        raise ValueError("Select an active driver.")
    designs = project.enclosures
    if change:
        v = designs.variant
        if not v or not v.acoustic or not v.chamber:
            raise ValueError("Select an acoustic simulation.")
        if v.chamber.drivers[0].driver_id == uid:
            return project
        designs = designs.assign(uid, Role.DRIVER, replace_model=True)
    else:
        designs = start(designs, uid)
    return replace(project, enclosures=designs).checked_against(project)


def title(d: DriverDefinition) -> str:
    return " ".join(filter(None, (d.manufacturer, d.model))).strip() or "Driver"


def linked(driver: ProjectDriver, key: Source) -> ProjectDriver:
    return replace(
        driver,
        library_id=UUID(key[0]),
        library_revision=key[1],
        library_generation=UUID(bytes=key[2]),
    )


def from_library(
    project: Project, d: DriverDefinition, key: Source, *, change: bool = False
) -> Project:
    if str(d.definition_id) != key[0]:
        raise ValueError("The selected library record changed.")
    matches = []
    for item in project.drivers:
        if (
            item.library_id == d.definition_id
            and item.library_generation == UUID(bytes=key[2])
            and item.library_revision == key[1]
            and item.definition
            == replace(
                d,
                definition_id=item.definition.definition_id,
                acoustic_measurements=item.definition.acoustic_measurements,
                impedance_measurement=item.definition.impedance_measurement,
            )
        ):
            matches.append(item.driver_id)
    if len(matches) > 1:
        raise ValueError("Multiple linked copies. Choose the exact Project Driver.")
    if matches:
        return select(project, matches[0], change=change)
    driver = linked(
        ProjectDriver(name=title(d), definition=replace(d, definition_id=uuid4())), key
    )
    return select(project.add_driver(driver), driver.driver_id, change=change)


def revise(
    project: Project,
    uid: UUID,
    original: DriverDefinition,
    d: DriverDefinition,
    key: Source,
    *,
    new: bool,
) -> Project:
    """Keep project-only measurements and attachments across T/S edits."""
    source = project.get_driver(uid)
    if d.passive or str(d.definition_id) != key[0]:
        raise ValueError("Select an active library driver.")
    if not new and (
        source.library_id != d.definition_id
        or source.library_generation != UUID(bytes=key[2])
    ):
        raise ValueError("The library record has changed.")
    updates = []
    for driver in project.drivers:
        if driver.driver_id != uid and (
            new
            or driver.library_id != source.library_id
            or driver.library_generation != source.library_generation
        ):
            updates.append(driver)
            continue
        old = driver.definition
        changes = {
            field.name: getattr(d, field.name)
            for field in fields(d)
            if field.name not in ("definition_id", "specifications")
            and getattr(original, field.name) != getattr(d, field.name)
        }
        specs = {
            field.name: getattr(d.specifications, field.name)
            for field in fields(d.specifications)
            if getattr(original.specifications, field.name)
            != getattr(d.specifications, field.name)
        }
        revised = replace(
            old, specifications=replace(old.specifications, **specs), **changes
        )
        name = title(revised) if driver.name == title(old) else driver.name
        updates.append(linked(replace(driver, definition=revised, name=name), key))
    return replace(project, drivers=tuple(updates)).checked_against(project)


def cabinet(project: Project) -> Project:
    """Capture an independent target including the original drive and driver data."""
    designs = project.enclosures
    source = designs.variant
    if not source or not source.acoustic:
        raise ValueError("Select an acoustic simulation.")
    copied = designs.add_variant(duplicate=True)
    v = copied.variant
    assert v and v.chamber
    ids: dict[UUID, UUID] = {}
    for instance in v.chamber.instances:
        if instance.driver_id in ids:
            continue
        d = project.get_driver(instance.driver_id)
        clone = replace(
            d,
            driver_id=uuid4(),
            definition=replace(d.definition, definition_id=uuid4()),
            library_id=None,
            library_generation=None,
            library_revision=None,
        )
        ids[d.driver_id] = clone.driver_id
        project = project.add_driver(clone)
    room = replace(
        v.chamber,
        cabinet=Cabinet(
            height=0.8,
            width=0.235,
            depth=0.34,
            thickness=0.019,
            bracing=0,
            crossover=0,
            additional=0,
        )
        if v.chamber.cabinet == Cabinet()
        else v.chamber.cabinet,
        instances=tuple(
            replace(i, driver_id=ids[i.driver_id]) for i in v.chamber.instances
        ),
    )
    base = source.name
    if not custom_name(base) and room.drivers:
        base = project.get_driver(room.drivers[0].driver_id).name[:160]
    used = {
        item.name.casefold() for item in designs.variants if item.simulation is None
    }
    name = base
    number = 1
    while name.casefold() in used:
        number += 1
        tail = f" ({number})"
        name = base[: 160 - len(tail)] + tail
    target = replace(
        v,
        name=name,
        chambers=(room,),
        simulation=None,
        cabinet_copy=True,
        voltage_rms_v=designs.drive,
    )
    return replace(
        project, enclosures=replace(copied, variants=(*designs.variants, target))
    )
