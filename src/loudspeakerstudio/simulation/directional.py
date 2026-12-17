"""Prepare original driver spectra before the existing filter and pressure sum."""

from collections.abc import Mapping
from typing import Literal
from uuid import UUID

import numpy as np

from loudspeakerstudio.models import AcousticMeasurement, Project

from .acoustic import PreparedRecording, _filter, prepare_recording
from .angular import Observation, interpolate
from .electrical import ElectricalResponse
from .spatial import Direction, DirectionalResponse, SpatialReference
from .summation import (
    FilteredPath,
    SummationDiagnostic,
    SummationReference,
    SummationResult,
    _sum,
)

type DriverPhase = Literal["system", "shortest_arc", "jointly_unwrapped"]
type Recordings = tuple[AcousticMeasurement, ...]


def coordinate(m: AcousticMeasurement) -> Direction:
    if m.plane is None or m.angle_deg is None:
        raise ValueError("Recording needs a physical direction")
    return Direction(m.plane, m.angle_deg)


def _between(
    pair: tuple[PreparedRecording, ...],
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
    for item in pair:
        angles = np.frombuffer(item.phase, np.float64)
        if item.measurement.phase_deg is None:
            raise ValueError("missing_phase")
        if not np.all(np.isfinite(angles)):
            raise ValueError("undefined_phase")
        spectrum = DirectionalResponse(
            coordinate(item.measurement),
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


class Preparation:
    """One caller-owned cache. Never retain a filtered path or an electrical result."""

    def __init__(self) -> None:
        self._aligned: dict[
            tuple[AcousticMeasurement, SummationReference, bytes], PreparedRecording
        ] = {}
        self._angles: dict[tuple[object, ...], PreparedRecording] = {}

    def _path(
        self,
        project: Project,
        electrical: ElectricalResponse,
        key: UUID,
        records: Recordings,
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
                k = m, ref, grid
                if k not in self._aligned:
                    self._aligned[k] = prepare_recording(
                        m, electrical.frequency_hz, ref.acoustic
                    )
                aligned.append(self._aligned[k])
            item = aligned[0]
            if len(records) > 1:
                spec = tuple(aligned), target, phase, gap
                if spec not in self._angles:
                    self._angles[spec] = _between(
                        tuple(aligned), target, ref, phase, gap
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
        return response, ref

    def sum_direction(
        self,
        project: Project,
        electrical: ElectricalResponse,
        target: Direction,
        inputs: Mapping[UUID, Recordings],
        refs: Mapping[AcousticMeasurement, SummationReference],
        distinct: frozenset[UUID],
        phase: DriverPhase,
        gap: float,
    ) -> SummationResult:
        """Filter validated exact originals or local driver brackets on one grid."""
        if inputs.keys() != electrical.drivers.keys() or not all(
            1 <= len(records) <= 2
            and (len(records) == 2 or coordinate(records[0]).key == target.key)
            for records in inputs.values()
        ):
            raise ValueError(
                "Expected complete driver inputs at the requested direction"
            )
        paths = {
            key: self._path(project, electrical, key, records, refs, target, phase, gap)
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
        )
