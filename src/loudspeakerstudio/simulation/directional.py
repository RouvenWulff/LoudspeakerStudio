"""Prepare original driver spectra before the existing filter and pressure sum."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Literal
from uuid import UUID

import numpy as np

from loudspeakerstudio.models import (
    AcousticMeasurement,
    HorizontalSymmetry,
    MeasurementPlane,
    Project,
    ProjectDriver,
)

from .acoustic import (
    AcousticResponse,
    PreparedRecording,
    _filter,
    _filter_arrays,
    _resolve,
    prepare_recording,
)
from .angular import Observation, interpolate
from .electrical import ElectricalResponse
from .spatial import Direction, DirectionalResponse, Real, SpatialReference
from .summation import (
    FilteredPath,
    SummationDiagnostic,
    SummationReference,
    SummationResult,
    _DriveCache,
    _sum,
)

type DriverPhase = Literal["system", "shortest_arc", "jointly_unwrapped"]
type Recordings = tuple[AcousticMeasurement, ...]


def coordinate(m: AcousticMeasurement) -> Direction:
    if m.plane is None or m.angle_deg is None:
        raise ValueError("Recording needs a physical direction")
    return Direction(m.plane, m.angle_deg)


def horizontal_mirrors(driver: ProjectDriver) -> dict[float, AcousticMeasurement]:
    """Map missing signed directions to original records, never to derived copies."""
    mode = driver.settings.horizontal_symmetry
    if mode is None or mode is HorizontalSymmetry.DISABLED:
        return {}
    samples: dict[float, AcousticMeasurement] = {}
    duplicates: set[float] = set()
    for record in driver.definition.acoustic_measurements:
        if record.plane is not MeasurementPlane.HORIZONTAL or record.angle_deg is None:
            continue
        plane, angle = coordinate(record).key
        if plane == "axis":
            continue
        if angle in samples:
            duplicates.add(angle)
        samples[angle] = record
    if mode is HorizontalSymmetry.AUTOMATIC and (
        duplicates or any(a < 0 for a in samples)
    ):
        return {}
    return {
        -a: m for a, m in samples.items() if -a not in samples and a not in duplicates
    }


def _between(
    pair: tuple[PreparedRecording, ...],
    directions: tuple[Direction, ...],
    target: Direction,
    ref: SummationReference,
    phase: DriverPhase,
    gap: float,
) -> PreparedRecording:
    left, right = pair
    if phase == "system" or ref.amplitude is None or ref.timing is None:
        raise ValueError("unconfirmed_driver_phase")
    if phase == "jointly_unwrapped" and ref.acoustic.phase_mode != "unwrapped":
        raise ValueError("unconfirmed_driver_phase")
    observations = []
    for item, direction in zip(pair, directions, strict=True):
        angles = np.frombuffer(item.phase, np.float64)
        if item.measurement.phase_deg is None:
            raise ValueError("missing_phase")
        if not np.all(np.isfinite(angles)):
            raise ValueError("undefined_phase")
        spectrum = DirectionalResponse(
            direction,
            SpatialReference(ref.amplitude, ref.acoustic.absolute),
            np.frombuffer(item.hz, np.float64),
            np.frombuffer(item.level, np.float64),
        )
        observations.append(
            Observation(
                spectrum,
                angles,
                timing=ref.timing,
                mode="wrapped" if phase == "shortest_arc" else "unwrapped",
            )
        )
    (query,) = interpolate(
        observations,
        [target],
        max_gap_deg=gap,
        assume_shortest_arc=phase == "shortest_arc",
    )
    if query.spectrum is None or query.phase_deg is None:
        raise ValueError(", ".join(query.diagnostics))
    if not np.isfinite(query.phase_deg).all():
        raise ValueError("undefined_phase")
    return PreparedRecording(
        left.measurement,
        left.reference,
        tuple(dict.fromkeys(left.issues + right.issues)),
        left.interpolated or right.interpolated,
        left.hz,
        query.spectrum.level_db.tobytes(),
        query.phase_deg.tobytes(),
        right.measurement,
        query,
    )


@dataclass(frozen=True, slots=True)
class _Rows:
    items: tuple[PreparedRecording, ...]
    levels: Real
    phases: Real


class Preparation:
    """One caller-owned cache. Never retain a filtered path or an electrical result."""

    def __init__(self) -> None:
        self._drives = _DriveCache()
        self._rows: dict[UUID, _Rows] = {}
        self._aligned: dict[
            tuple[AcousticMeasurement, SummationReference, bytes], PreparedRecording
        ] = {}
        self._angles: dict[tuple[object, ...], PreparedRecording] = {}

    def _align(
        self, m: AcousticMeasurement, ref: SummationReference, grid: bytes, hz: Real
    ) -> PreparedRecording:
        k = m, ref, grid
        if k not in self._aligned:
            self._aligned[k] = prepare_recording(m, hz, ref.acoustic)
        return self._aligned[k]

    def _filter_rows(
        self,
        project: Project,
        electrical: ElectricalResponse,
        key: UUID,
        items: tuple[PreparedRecording, ...],
    ) -> list[AcousticResponse]:
        first = items[0]
        version = project.active_version.version_id
        resolved = _resolve(project, version, electrical, key, first.measurement)
        owned = resolved.driver.definition.acoustic_measurements
        if any(item.measurement not in owned for item in items):
            raise ValueError("Recording outside driver assignment")
        rows = self._rows.get(key)
        if rows is None or rows.items != items:
            rows = _Rows(
                items,
                np.stack([np.frombuffer(item.level, np.float64) for item in items]),
                np.stack(
                    [np.frombuffer(item.wrapped_phase, np.float64) for item in items]
                ),
            )
            self._rows[key] = rows
        issues = list(first.issues)
        level = rows.levels.copy()
        values = _filter_arrays(
            resolved, key, electrical, first.reference, level, rows.phases, issues
        )
        notes = tuple(issues)
        return [
            AcousticResponse(
                project.project_id,
                version,
                key,
                resolved.driver.driver_id,
                item.measurement,
                item.reference,
                electrical.diagnostics,
                notes,
                item.hz,
                level[i].tobytes(),
                values[i].tobytes(),
                item.interpolated,
            )
            for i, item in enumerate(items)
        ]

    def sum_exact(
        self,
        project: Project,
        electrical: ElectricalResponse,
        rows: Sequence[tuple[Direction, Mapping[UUID, Recordings], frozenset[UUID]]],
        refs: Mapping[AcousticMeasurement, SummationReference],
    ) -> list[SummationResult]:
        """Batch aligned originals. An empty list requests scalar evaluation.

        Preserve per-direction compatibility, drive and cancellation checks.
        Bound the retained matrix to one block per component. Mixed evidence,
        mirrored inputs and numerical failures take the diagnostic path.
        """
        hz = electrical.frequency_hz
        if len(rows) < 4 or len(rows) * hz.size * len(electrical.drivers) > 300_000:
            return []
        if any(inputs.keys() != electrical.drivers.keys() for _, inputs, _ in rows):
            return []
        grid = hz.tobytes()
        paths: list[dict[UUID, FilteredPath]] = [{} for _ in rows]
        for key in electrical.drivers:
            items = []
            for direction, inputs, _ in rows:
                group = inputs[key]
                if len(group) != 1 or coordinate(group[0]).key != direction.key:
                    return []
                m = group[0]
                try:
                    items.append(self._align(m, refs[m], grid, hz))
                except ValueError:
                    return []
            if any(
                item.reference != items[0].reference or item.issues != items[0].issues
                for item in items
            ):
                return []
            try:
                responses = self._filter_rows(project, electrical, key, tuple(items))
            except ValueError:
                return []
            for path, response in zip(paths, responses, strict=True):
                path[key] = response, refs[response.measurement]
        return [
            _sum(
                project,
                project.active_version.version_id,
                electrical,
                d.plane,
                d.angle_deg,
                refs,
                distinct,
                path,
                drive_cache=self._drives,
            )
            for (d, _, distinct), path in zip(rows, paths, strict=True)
        ]

    def _path(
        self,
        project: Project,
        electrical: ElectricalResponse,
        key: UUID,
        records: Recordings,
        directions: tuple[Direction, ...],
        refs: Mapping[AcousticMeasurement, SummationReference],
        target: Direction,
        phase: DriverPhase,
        gap: float,
    ) -> FilteredPath:
        ref = refs[records[0]]
        if any(refs[m] != ref for m in records):
            return SummationDiagnostic("incompatible_recordings", (key,))
        grid = electrical.frequency_hz.tobytes()
        aligned = []
        try:
            for m in records:
                aligned.append(self._align(m, ref, grid, electrical.frequency_hz))
            item = aligned[0]
            if len(records) > 1:
                spec = tuple(aligned), directions, target, phase, gap
                if spec not in self._angles:
                    self._angles[spec] = _between(
                        tuple(aligned), directions, target, ref, phase, gap
                    )
                item = self._angles[spec]
            response = _filter(
                project, project.active_version.version_id, electrical, key, item
            )
        except ValueError as exc:
            code = (
                str(exc)
                if str(exc)
                in {"missing_phase", "undefined_phase", "unconfirmed_driver_phase"}
                else "invalid_response"
            )
            return SummationDiagnostic(code, (key,), detail=str(exc))
        if any(
            coordinate(m).key != d.key for m, d in zip(records, directions, strict=True)
        ):
            response = replace(response, mirrored=True)
        return response, ref

    def sum_direction(
        self,
        project: Project,
        electrical: ElectricalResponse,
        target: Direction,
        inputs: Mapping[UUID, Recordings],
        supports: Mapping[UUID, tuple[Direction, ...]],
        refs: Mapping[AcousticMeasurement, SummationReference],
        distinct: frozenset[UUID],
        phase: DriverPhase,
        gap: float,
    ) -> SummationResult:
        """Filter validated exact originals or local driver brackets on one grid."""
        if inputs.keys() != electrical.drivers.keys() or not all(
            1 <= len(records) <= 2
            and (len(records) == 2 or supports[key][0].key == target.key)
            and all(
                coordinate(m).key == d.key
                or (
                    d.plane is MeasurementPlane.HORIZONTAL
                    and d.key[0] != "axis"
                    and coordinate(m).key == (d.plane.name, -d.key[1])
                )
                for m, d in zip(records, supports[key], strict=True)
            )
            for key, records in inputs.items()
        ):
            raise ValueError(
                "Expected complete driver inputs at the requested direction"
            )
        paths = {
            key: self._path(
                project,
                electrical,
                key,
                records,
                supports[key],
                refs,
                target,
                phase,
                gap,
            )
            for key, records in inputs.items()
        }
        return _sum(
            project,
            project.active_version.version_id,
            electrical,
            target.plane,
            target.angle_deg,
            refs,
            distinct,
            paths,
            drive_cache=self._drives,
        )
