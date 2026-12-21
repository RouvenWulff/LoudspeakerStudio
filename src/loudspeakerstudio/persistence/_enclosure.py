"""Schema 7 enclosure data. All references are local to the project."""

from dataclasses import asdict
from dataclasses import fields as attributes
from decimal import Decimal, InvalidOperation
from uuid import UUID

from loudspeakerstudio.models.cabinet import Cabinet
from loudspeakerstudio.models.enclosure import (
    Balanced,
    Chamber,
    Connection,
    Enclosures,
    Instance,
    Principle,
    Role,
    Topology,
    Variant,
    VolumeDefinition,
    VolumeMode,
)
from loudspeakerstudio.models.ports import Ends, Port, Shape, TuningMode

from ._archive import Object, check, fields, scalar, sequence, uid


def _connection(raw: object) -> Topology:
    if isinstance(raw, str):
        return Connection(raw)
    pair = fields(raw, "series parallel")
    series, parallel = pair["series"], pair["parallel"]
    if type(series) is not int or type(parallel) is not int:
        raise ValueError("Expected integer branch counts.")
    return Balanced(series, parallel)


def encode_enclosures(designs: Enclosures) -> Object:
    return {
        "selected": str(designs.selected),
        "variants": [
            {
                "id": str(v.id),
                "name": v.name,
                "selected": str(v.selected) if v.selected else None,
                "chambers": [
                    {
                        "id": str(c.id),
                        "name": c.name,
                        "principle": c.principle.value,
                        "cabinet": asdict(c.cabinet),
                        **(
                            {
                                "connection": c.connection.value
                                if isinstance(c.connection, Connection)
                                else asdict(c.connection)
                            }
                            if c.connection
                            else {}
                        ),
                        **_encode_volume(c.volume),
                        "tuning": {
                            "port": asdict(c.port),
                            "radiator_mode": c.radiator_mode.value,
                            "radiator_target_hz": c.radiator_target_hz,
                        },
                        "instances": [
                            {
                                "id": str(i.id),
                                "driver": str(i.driver_id),
                                "role": i.role.value,
                                "displacement_m3": i.displacement_m3,
                                "added_kg": i.added_kg,
                            }
                            for i in c.instances
                        ],
                    }
                    for c in v.chambers
                ],
            }
            for v in designs.variants
        ],
    }


def _encode_volume(volume: VolumeDefinition | None) -> Object:
    if volume is None:
        return {}
    value = volume.manual_m3
    return {
        "volume": {
            "mode": volume.mode.value,
            "manual_m3": str(value) if value is not None else None,
        }
    }


def _volume(value: object) -> VolumeDefinition:
    data = fields(value, "mode manual_m3")
    mode = VolumeMode(data["mode"])
    raw = data["manual_m3"]
    if raw is None:
        return VolumeDefinition(mode, None)
    check(isinstance(raw, str) and len(raw) <= 80, "Expected decimal volume text")
    try:
        number = Decimal(raw)
    except InvalidOperation as exc:
        raise ValueError("Invalid volume") from exc
    check(str(number) == raw, "Expected canonical decimal volume")
    return VolumeDefinition(mode, number)


def _id(value: object) -> UUID:
    result = uid(value)
    check(str(result) == value, "Expected a canonical enclosure UUID")
    return result


def _cabinet(value: object) -> Cabinet:
    names = " ".join(f.name for f in attributes(Cabinet))
    raw = fields(value, names)
    data = asdict(Cabinet())
    for key, v in raw.items():
        data[key] = scalar(v) if v is not None else None
    return Cabinet(**data)


def _optional(raw: object) -> float | None:
    return None if raw is None else scalar(raw)


def _tuning(raw: object) -> tuple[Port, TuningMode, float | None]:
    config = fields(raw, "port radiator_mode radiator_target_hz")
    port = fields(config["port"], " ".join(f.name for f in attributes(Port)))
    data = asdict(Port())
    for name, value in port.items():
        if name == "shape":
            data[name] = Shape(value)
        elif name == "ends":
            data[name] = Ends(value)
        elif name == "mode":
            data[name] = TuningMode(value)
        elif name == "count":
            data[name] = value
        else:
            data[name] = _optional(value)
    return (
        Port(**data),
        TuningMode(config["radiator_mode"]),
        _optional(config["radiator_target_hz"]),
    )


def decode_enclosures(value: object) -> Enclosures:
    data = fields(value, "selected variants")
    variants = []
    for row in sequence(data["variants"], 256):
        v = fields(row, "id name selected chambers")
        chambers = []
        for item in sequence(v["chambers"], 256):
            extended = isinstance(item, dict) and "cabinet" in item
            tuned = extended and "tuning" in item
            has_volume = extended and "volume" in item
            c = fields(
                item,
                "id name principle instances"
                + (" cabinet" if extended else "")
                + (" volume" if has_volume else "")
                + (" tuning" if tuned else "")
                + (" connection" if tuned and "connection" in item else ""),
            )
            cabinet = _cabinet(c["cabinet"]) if extended else Cabinet()
            port, mode, target = (
                _tuning(c["tuning"]) if tuned else (Port(), TuningMode.FIXED, None)
            )
            instances = []
            for record in sequence(c["instances"], 512):
                i = fields(
                    record,
                    "id driver role"
                    + (" displacement_m3" if extended else "")
                    + (" added_kg" if tuned else ""),
                )
                displacement = i.get("displacement_m3")
                instances.append(
                    Instance(
                        _id(i["driver"]),
                        Role(i["role"]),
                        _id(i["id"]),
                        _optional(displacement),
                        _optional(i["added_kg"]) if tuned else 0.0,
                    )
                )
            chambers.append(
                Chamber(
                    c["name"],
                    Principle(c["principle"]),
                    tuple(instances),
                    _id(c["id"]),
                    cabinet,
                    _volume(c["volume"]) if has_volume else None,
                    port,
                    mode,
                    target,
                    _connection(c["connection"]) if "connection" in c else None,
                )
            )
        selected = _id(v["selected"]) if v["selected"] is not None else None
        variants.append(Variant(v["name"], tuple(chambers), selected, _id(v["id"])))
    check(bool(variants), "Schema 7 requires an enclosure variant")
    return Enclosures(tuple(variants), _id(data["selected"]))
