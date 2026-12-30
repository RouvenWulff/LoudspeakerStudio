"""Store planar little-endian binary64 series and opaque original bytes."""

from typing import Any

import numpy as np

from loudspeakerstudio import models as m

from ._archive import MAX_ENTRY, Archive, Object, check, fields, scalar, sequence
from ._project import Measurement


def store(archive: Archive, index: int, record: Measurement) -> Object:
    arrays = [record.frequency_hz]
    row: Object = {"dtype": "<f8", "count": len(record.frequency_hz), "metadata": None}
    if isinstance(record, m.AcousticMeasurement):
        row.update(
            kind="acoustic",
            plane=record.plane.value if record.plane else None,
            angle_deg=record.angle_deg,
        )
        arrays.append(record.spl_db)
    else:
        row.update(kind="impedance")
        arrays.append(record.magnitude_ohm)
    phase = record.phase_deg
    if phase is not None:
        arrays.append(phase)
    check(sum(a.nbytes for a in arrays) <= MAX_ENTRY, "Measurement too large", "limit")
    row["channels"] = len(arrays)
    row["sha256"] = archive.put_samples(
        f"samples/{index}.f64",
        sum(a.nbytes for a in arrays),
        # Join the immutable planar channels directly into the archive payload.
        lambda: b"".join(
            memoryview(np.ascontiguousarray(array, dtype="<f8")) for array in arrays
        ),
    )
    meta = record.metadata
    if meta is not None:
        source = meta.origin
        row["metadata"] = {
            "original_filename": meta.original_filename,
            "distance_m": meta.distance_m,
            "reference": meta.reference,
            "notes": meta.notes,
            "origin": None
            if source is None
            else {
                "filename": source.filename,
                "interpretation": source.interpretation,
                "sha256": archive.put(f"sources/{index}.bin", source.content),
            },
        }
    return row


def _metadata(archive: Archive, index: int, data: Any) -> m.MeasurementMetadata | None:
    if data is None:
        return None
    row = fields(data, "original_filename distance_m reference notes origin")
    origin = None
    if row["origin"] is not None:
        o = fields(row["origin"], "filename interpretation sha256")
        pairs = []
        for pair in sequence(o["interpretation"]):
            key, value = sequence(pair, 2)
            pairs.append((key, value))
        origin = m.MeasurementOrigin(
            o["filename"],
            archive.read(f"sources/{index}.bin", o["sha256"]),
            tuple(pairs),
        )
    distance = row["distance_m"]
    return m.MeasurementMetadata(
        row["original_filename"],
        None if distance is None else scalar(distance),
        row["reference"],
        row["notes"],
        origin,
    )


def restore(archive: Archive, index: int, data: Any) -> Measurement:
    check(
        isinstance(data, dict) and data.get("kind") in ("acoustic", "impedance"),
        "Expected acoustic or impedance measurement",
    )
    acoustic = data["kind"] == "acoustic"
    row = fields(
        data,
        "kind dtype count channels metadata sha256"
        + (" plane angle_deg" if acoustic else ""),
    )
    n, k = row["count"], row["channels"]
    check(
        row["dtype"] == "<f8"
        and type(n) is int
        and n > 0
        and type(k) is int
        and k in (2, 3),
        "Invalid measurement type or dimensions",
        "samples",
    )
    raw = archive.read(f"samples/{index}.f64", row["sha256"])
    check(len(raw) == 8 * k * n, "Invalid measurement length", "samples")
    samples = np.frombuffer(raw, dtype="<f8").reshape(k, n)
    check(bool(np.isfinite(samples).all()), "Non-finite measurement", "samples")
    meta = _metadata(archive, index, row["metadata"])
    phase = samples[2] if k == 3 else None
    if acoustic:
        angle = row["angle_deg"]
        return m.AcousticMeasurement(
            samples[0],
            samples[1],
            phase,
            metadata=meta,
            angle_deg=scalar(angle) if angle is not None else None,
            plane=m.MeasurementPlane(row["plane"])
            if row["plane"] is not None
            else None,
        )
    return m.ImpedanceMeasurement(samples[0], samples[1], phase, metadata=meta)
