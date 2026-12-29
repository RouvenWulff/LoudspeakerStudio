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
    MAX_ENTRIES,
    MAX_ENTRY,
    MAX_FILE,
    MAX_SEQUENCE,
    Archive,
    Object,
    PersistenceError,
    boolean,
    check,
    check_json_limits,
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
from ._enclosure import LEGACY_VARIANTS
from ._project import Measurement, driver_data, lookup, project_data, read_project

SCHEMA = 17
MAX_MEASUREMENTS = 4096
MAX_DECISIONS = 1024


def validate_media(project: Project) -> None:
    """Check media collection limits without encoding or copying the samples."""
    # The writer shares definitions by object identity, not UUID. Measurements
    # are separate payloads and may be shared across independent definitions.
    definitions = {id(d.definition): d.definition for d in project.drivers}
    records: set[Measurement] = set()
    members = 3  # manifest, project and references
    size = 0
    for d in definitions.values():
        # Repeated references share sample payloads, but occupy individual
        # JSON array entries. Enforce both reader budgets before an edit.
        if len(d.acoustic_measurements) > MAX_SEQUENCE:
            raise ValueError("Too many measurement references for one driver.")
        records.update(d.acoustic_measurements)
        if d.impedance_measurement is not None:
            records.add(d.impedance_measurement)
        if len(records) > MAX_MEASUREMENTS:
            raise ValueError(
                f"A project can contain at most {MAX_MEASUREMENTS} measurements."
            )
        if d.specifications.photo:
            members += 1
            size += len(d.specifications.photo)
    for record in records:
        channels = 2 if record.phase_deg is None else 3
        samples = channels * record.frequency_hz.nbytes
        origin = record.metadata.origin if record.metadata else None
        if origin and len(origin.interpretation) > MAX_SEQUENCE:
            raise ValueError("Too many interpretation entries for one measurement.")
        source = len(origin.content) if origin else 0
        if max(samples, source) > MAX_ENTRY:
            raise ValueError("A measurement or original file is too large to embed.")
        size += samples + source
        members += 2 if origin else 1
    if members > MAX_ENTRIES or size >= MAX_FILE:
        raise ValueError(
            "Too many embedded files or too much data. "
            "Remove some measurements or photos first."
        )


def requires_schema_17(project: Project) -> bool:
    return any(b.extended for v in project.enclosures.variants for b in v.braces)


def requires_schema_16(project: Project) -> bool:
    return (
        len(project.enclosures.variants) > LEGACY_VARIANTS
        or project.enclosures.simulation_voltage is not None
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
    defaults = Specifications()
    return any(d.definition.specifications != defaults for d in project.drivers)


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


def required_schema(project: Project) -> int:
    """Return the lowest writable schema preserving all current features."""
    variants = project.enclosures.variants
    if requires_schema_17(project):
        return 17
    if requires_schema_16(project):
        return 16
    if requires_schema_15(project):
        return 15
    if requires_schema_14(project):
        return 14
    if any(m.rotated for v in variants for m in v.mounts):
        return 13
    if any(v.internals for v in variants):
        return 12
    if any(v.partitions for v in variants):
        return 11
    if has_construction(project):
        return 10
    if has_extension(project):
        return 9
    if has_coil_data(project):
        return 8
    if variants:
        return 7
    if _extended(project):
        return 6
    if any(d.settings.horizontal_symmetry is not None for d in project.drivers):
        return 5
    if any(
        getattr(c, "state", ComponentState.ACTIVE) is not ComponentState.ACTIVE
        for v in project.crossover_versions.versions
        for c in v.circuit.components
    ):
        return 4
    return 3


def needs_upgrade(path: Path, project: Project) -> bool:
    """Keep the original desktop warning threshold for pre-schema-6 edits."""
    required = required_schema(project)
    if required < 6 or not path.exists():
        return False
    manifest = manifest_only(path)
    schema = manifest.get("schema")
    check(
        manifest.get("format") == "LoudspeakerStudio"
        and type(schema) is int
        and schema in range(1, SCHEMA + 1),
        "Unsupported destination project.",
        "schema",
    )
    assert isinstance(schema, int)
    return schema < required


class _SizeCheck(Archive):
    """Count the writer's uncompressed ZIP without creating or hashing media."""

    def __init__(self) -> None:
        self.size = 22  # End of central directory. No ZIP64 or archive comment.

    def put_samples(self, name: str, size: int, pack: Callable[[], bytes]) -> str:
        # ASCII names, fixed local and central headers, no extra fields.
        self.size += 30 + 46 + 2 * len(name) + size
        if self.size > MAX_FILE:
            raise ValueError("Project too large. Remove some measurements or photos.")
        return "0" * 64

    def put(self, name: str, data: bytes) -> str:
        if name.endswith(".json"):
            check_json_limits(data, name)
        return self.put_samples(name, len(data), lambda: data)


@dataclass(frozen=True, slots=True)
class _Payload:
    drivers: object
    extended: bool
    media_size: int
    records: dict[Measurement, int]
    encoded: bytes


class SizeCache:
    """One edit-only driver payload, keyed by immutable sequence identity."""

    def __init__(self) -> None:
        self._payload: _Payload | None = None

    def retain(self, project: Project) -> None:
        """Release media references when leaving the owning driver set."""
        if self._payload and self._payload.drivers is not project.drivers:
            self._payload = None

    def measure(self, z: _SizeCheck, project: Project, extended: bool) -> _Payload:
        self.retain(project)
        if self._payload and self._payload.extended == extended:
            z.size += self._payload.media_size
            return self._payload
        records: dict[Measurement, int] = {}
        start = z.size
        fields = driver_data(project, records, z, extended)
        fields["measurements"] = _record_data(z, records)
        encoded = encode(fields)
        check_json_limits(encoded, "project.json")
        self._payload = _Payload(
            project.drivers, extended, z.size - start, records, encoded
        )
        return self._payload


def validate_size(snapshot: Snapshot, cache: SizeCache | None = None) -> None:
    """Preflight metadata and ZIP limits using the actual project encoder."""
    validate_media(snapshot.project)
    try:
        _write(_SizeCheck(), snapshot, cache)
    except PersistenceError as exc:
        raise ValueError(
            "Project limit reached. Shorten notes or reduce the number of items."
        ) from exc


def _record_data(z: Archive, records: dict[Measurement, int]) -> list[Object]:
    return [_measurements.store(z, i, r) for r, i in records.items()]


def _write(z: Archive, snapshot: Snapshot, cache: SizeCache | None = None) -> None:
    project = snapshot.project
    schema = required_schema(project)
    if cache is not None and isinstance(z, _SizeCheck):
        payload = cache.measure(z, project, schema >= 6)
        records = payload.records
        # Both are nonempty compact JSON objects. Joining their fields changes
        # only key order, preserving every UTF-8 byte count and complexity token.
        # Recheck the combined document and both reference files on every edit.
        raw = encode(project_data(project, {}))[:-1] + b"," + payload.encoded[1:]
    else:
        records = {}
        drivers = driver_data(project, records, z, extended=schema >= 6)
        body = project_data(project, drivers)
        body["measurements"] = _record_data(z, records)
        raw = encode(body)
    digest = z.put("project.json", raw)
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
                "schema": schema,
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
    for item in sequence(data["decisions"], MAX_DECISIONS):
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
            type(version) is int and version in range(1, SCHEMA + 1),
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
        rows = sequence(data.pop("measurements"), MAX_MEASUREMENTS)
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
