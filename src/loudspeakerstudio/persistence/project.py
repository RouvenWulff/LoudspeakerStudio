"""Portable project snapshots. No application, simulation or GUI dependencies."""

from collections.abc import Callable
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any, Literal
from uuid import UUID

from loudspeakerstudio.models import (
    AcousticMeasurement,
    ComponentState,
    DriverElement,
    Inductor,
    MeasurementPlane,
    Project,
)
from loudspeakerstudio.models.specifications import Specifications

from . import _measurements
from ._archive import (
    Archive,
    Object,
    PersistenceError,
    boolean,
    check,
    decode,
    encode,
    fields,
    install,
    manifest_only,
    reading,
    scalar,
    sequence,
    uid,
)
from ._project import Measurement, lookup, project_data, read_project

SCHEMA = 17


def requires_schema_17(project: Project) -> bool:
    return any(b.extended for v in project.enclosures.variants for b in v.braces)


def requires_schema_16(project: Project) -> bool:
    return (
        project.enclosures.simulation_voltage is not None
        or any(v.simulation or v.cabinet_copy for v in project.enclosures.variants)
        or any(d.library_id for d in project.drivers)
    )


def requires_schema_15(project: Project) -> bool:
    return any(v.braces for v in project.enclosures.variants)


def requires_schema_14(project: Project) -> bool:
    return any(
        w.x % 1 or w.y % 1 for v in project.enclosures.variants for w in v.internals
    ) or any(
        c.port_ids or c.individual or c.hybrid or c.plan or c.empty_passive_plan
        for v in project.enclosures.variants
        for c in v.chambers
    )


@dataclass(frozen=True)
class Declaration:
    recording: AcousticMeasurement
    calibration: Literal["absolute", "relative", "unknown"]
    voltage_rms_v: float | None
    phase_mode: Literal["wrapped", "unwrapped", "unknown"]
    preserve_level: bool


@dataclass(frozen=True)
class Decision:
    version_id: UUID
    direction: tuple[MeasurementPlane, float] | None
    repeated: bool
    reduced: bool


@dataclass(frozen=True)
class Snapshot:
    project: Project
    declarations: tuple[Declaration, ...] = ()
    confirmed: frozenset[AcousticMeasurement] = frozenset()
    decisions: tuple[Decision, ...] = ()


def _extended(project: Project) -> bool:
    return any(d.definition.specifications != Specifications() for d in project.drivers)


def has_extension(project: Project) -> bool:
    return any(
        isinstance(c, DriverElement) and c.extension is not None
        for v in project.crossover_versions.versions
        for c in v.circuit.components
    )


def has_coil_data(project: Project) -> bool:
    """Only opt into schema 8 for explicit coil construction or link data."""
    return any(
        isinstance(c, Inductor) and c.coil is not None
        for v in project.crossover_versions.versions
        for c in v.circuit.components
    )


def has_construction(project: Project) -> bool:
    return any(d.frame.rectangular or d.frame.slot for d in project.drivers) or any(
        v.physical for v in project.enclosures.variants
    )


def needs_upgrade(path: Path, project: Project) -> bool:
    """Ask before introducing incompatible driver, enclosure or coil data."""
    required = (
        SCHEMA
        if requires_schema_17(project)
        else 16
        if requires_schema_16(project)
        else 15
        if requires_schema_15(project)
        else 14
        if requires_schema_14(project)
        else 13
        if any(m.rotated for v in project.enclosures.variants for m in v.mounts)
        else 12
        if any(v.internals for v in project.enclosures.variants)
        else 11
        if any(v.partitions for v in project.enclosures.variants)
        else 10
        if has_construction(project)
        else 9
        if has_extension(project)
        else 8
        if has_coil_data(project)
        else 7
        if project.enclosures.variants
        else 6
        if _extended(project)
        else 0
    )
    if not required or not path.exists():
        return False
    manifest = manifest_only(path)
    schema = manifest.get("schema")
    check(
        manifest.get("format") == "LoudspeakerStudio"
        and type(schema) is int
        and schema in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, SCHEMA),
        "Unsupported destination project.",
        "schema",
    )
    assert isinstance(schema, int)
    return schema < required


def _write(z: Archive, snapshot: Snapshot) -> None:
    records: dict[Measurement, int] = {}
    enclosed = bool(snapshot.project.enclosures.variants)
    coils = has_coil_data(snapshot.project)
    linked = has_extension(snapshot.project)
    extended = (
        linked
        or coils
        or enclosed
        or _extended(snapshot.project)
        or has_construction(snapshot.project)
    )
    body = project_data(snapshot.project, records, z, extended)
    body["measurements"] = [_measurements.store(z, i, r) for r, i in records.items()]
    digest = z.put("project.json", encode(body))
    refs = {
        "project_sha256": digest,
        "confirmed": sorted(records[m] for m in snapshot.confirmed),
        "declarations": [
            {
                "record": records[d.recording],
                "calibration": d.calibration,
                "voltage_rms_v": d.voltage_rms_v,
                "phase_mode": d.phase_mode,
                "preserve_level": d.preserve_level,
            }
            for d in snapshot.declarations
        ],
        "decisions": [
            {
                "version": str(c.version_id),
                "direction": [c.direction[0].value, c.direction[1]]
                if c.direction
                else None,
                "repeated": c.repeated,
                "reduced": c.reduced,
            }
            for c in snapshot.decisions
        ],
    }
    refs_digest = z.put("references.json", encode(refs))
    z.put(
        "manifest.json",
        encode(
            {
                "format": "LoudspeakerStudio",
                "schema": SCHEMA
                if requires_schema_17(snapshot.project)
                else 16
                if requires_schema_16(snapshot.project)
                else 15
                if requires_schema_15(snapshot.project)
                else 14
                if requires_schema_14(snapshot.project)
                else 13
                if any(
                    m.rotated
                    for v in snapshot.project.enclosures.variants
                    for m in v.mounts
                )
                else 12
                if any(v.internals for v in snapshot.project.enclosures.variants)
                else 11
                if any(v.partitions for v in snapshot.project.enclosures.variants)
                else 10
                if has_construction(snapshot.project)
                else 9
                if linked
                else 8
                if coils
                else 7
                if enclosed
                else 6
                if extended
                else 5
                if any(
                    d.settings.horizontal_symmetry is not None
                    for d in snapshot.project.drivers
                )
                else 4
                if any(
                    getattr(c, "state", ComponentState.ACTIVE)
                    is not ComponentState.ACTIVE
                    for v in snapshot.project.crossover_versions.versions
                    for c in v.circuit.components
                )
                else 3,
                "project_sha256": digest,
                "references_sha256": refs_digest,
            }
        ),
    )


def _references(
    data: Object, project: Project, records: list[Measurement], digest: str
) -> Snapshot:
    fields(data, "project_sha256 confirmed declarations decisions")
    check(data["project_sha256"] == digest, "Stale reference scope", "reference")

    def acoustic(index: Any) -> AcousticMeasurement:
        m = lookup(records, index)
        if not isinstance(m, AcousticMeasurement):
            raise PersistenceError("reference", "Expected an acoustic recording")
        return m

    verified = sequence(data["confirmed"])
    confirmed = frozenset(acoustic(i) for i in verified)
    check(
        len(confirmed) == len(verified), "Duplicate recording confirmation", "reference"
    )
    declarations = []
    for item in sequence(data["declarations"]):
        d = fields(item, "record calibration voltage_rms_v phase_mode preserve_level")
        v = d["voltage_rms_v"]
        declarations.append(
            Declaration(
                acoustic(d["record"]),
                d["calibration"],
                scalar(v) if v is not None else None,
                d["phase_mode"],
                boolean(d["preserve_level"]),
            )
        )
    check(
        len({dec.recording for dec in declarations}) == len(declarations),
        "Duplicate declaration",
        "reference",
    )
    decisions = []
    for item in sequence(data["decisions"], 1024):
        c = fields(item, "version direction repeated reduced")
        direction = None
        if c["direction"] is not None:
            plane, angle = sequence(c["direction"], 2)
            direction = (MeasurementPlane(plane), scalar(angle))
        decisions.append(
            Decision(
                uid(c["version"]),
                direction,
                boolean(c["repeated"]),
                boolean(c["reduced"]),
            )
        )
    return Snapshot(project, tuple(declarations), confirmed, tuple(decisions))


def load(path: Path) -> Snapshot:
    """Decode a standalone graph. The version gate precedes schema-specific reads."""
    with reading(path) as z:
        manifest = decode(z.read("manifest.json"), "manifest.json")
        check(
            manifest.get("format") == "LoudspeakerStudio",
            "Unknown file format",
            "format",
        )
        version = manifest.get("schema")
        check(
            type(version) is int
            and version
            in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, SCHEMA),
            f"Unsupported project schema {version!r} (expected 1, 2, "
            f"3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16 or {SCHEMA})",
            "schema",
        )
        assert isinstance(version, int)
        fields(manifest, "format schema project_sha256 references_sha256")
        raw = z.read("project.json", manifest["project_sha256"])
        data = decode(raw, "project.json")
        refs = decode(
            z.read("references.json", manifest["references_sha256"]), "references.json"
        )
        rows = sequence(data.pop("measurements"), 4096)
        records = [_measurements.restore(z, i, r) for i, r in enumerate(rows)]
        project = read_project(data, records, version, z)
        return _references(refs, project, records, sha256(raw).hexdigest())


def save(
    path: Path,
    snapshot: Snapshot,
    *,
    validate: Callable[[Snapshot], object] | None = None,
) -> None:
    """Reconstruct the temporary graph before any application-specific checks."""

    def verify(temp: Path) -> None:
        restored = load(temp)
        if validate is not None:
            validate(restored)

    install(path, lambda z: _write(z, snapshot), verify)
