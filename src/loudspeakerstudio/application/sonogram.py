"""Adapt the original Directivity sweep and the spatial worker's exact mirrors."""

from collections.abc import Mapping

from loudspeakerstudio.models import MeasurementPlane
from loudspeakerstudio.simulation.sonogram import Sonogram
from loudspeakerstudio.simulation.spatial import Direction as Polar
from loudspeakerstudio.simulation.spatial import DirectionalResponse

from .simulation import Direction, Results
from .spatial import _GROUP, SpatialSnapshot


def directional_field(
    plane: MeasurementPlane,
    sweep: Mapping[Direction, Results],
    snapshot: SpatialSnapshot,
) -> Sonogram:
    """Follow the line diagram's preference for plane-specific original sums."""
    rows: dict[float, DirectionalResponse | None] = {}
    for (p, angle), result in sweep.items():
        if p != plane:
            continue
        a = Polar(p, angle).key[1]
        record = result.acoustic
        rows[a] = (
            DirectionalResponse.from_sum(record, _GROUP)
            if record and record.total
            else None
        )
    if not any(a not in (0, 180) for a in rows):
        raise ValueError(f"No {plane.value.lower()} angles measured")
    for a in {0.0, 180.0, *(-a for a in rows)}:
        if a in rows or a == -180:
            continue
        q = snapshot.directions.get(Polar(plane, a).key)
        if (
            q
            and q.spectrum
            and q.method == ("measured" if a in (0, 180) else "symmetry")
        ):
            rows[a] = q.spectrum
    if 180 in rows:
        rows[-180] = rows[180]
    if not any(r and abs(a) not in (0, 180) for a, r in rows.items()):
        if any(
            diagnostic.code == "ambiguous_direction"
            for (p, _), result in sweep.items()
            if p == plane and result.acoustic
            for diagnostic in result.acoustic.diagnostics
        ):
            raise ValueError("Conflicting angles. Check recordings in Drivers.")
        raise ValueError("No valid directional sums")
    try:
        return Sonogram(rows, snapshot.max_gap_deg)
    except ValueError as exc:
        if str(exc) in {"incompatible_distance", "incompatible_recordings"}:
            raise ValueError(
                "Check measurement distances and setup in Drivers."
            ) from exc
        raise
