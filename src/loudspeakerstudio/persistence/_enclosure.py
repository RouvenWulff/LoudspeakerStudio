"""Schema 7 enclosure data. All references are local to the project."""

from dataclasses import asdict
from dataclasses import fields as attributes
from decimal import Decimal, InvalidOperation
from uuid import UUID

from loudspeakerstudio.models.cabinet import Cabinet
from loudspeakerstudio.models.enclosure import (
    Alignment,
    Balanced,
    Capacitor,
    Chamber,
    Connection,
    Enclosures,
    Instance,
    Principle,
    ReflexMode,
    Role,
    SealedTuning,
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


_ACOUSTIC = ("ql", "qa", "qp", "velocity_limit", "whole_mm", "auto_size")


def _port_data(port: Port) -> Object:
    data = asdict(port)
    defaults = Port()
    for key in _ACOUSTIC:
        if data[key] == getattr(defaults, key):
            del data[key]
    return data


def encode_enclosures(designs: Enclosures) -> Object:
    return {
        "selected": str(designs.selected),
        "variants": [
            {
                "id": str(v.id),
                **({"resistance_ohm": v.resistance_ohm} if v.resistance_ohm else {}),
                **(
                    {"voltage_rms_v": v.voltage_rms_v}
                    if v.voltage_rms_v != 2.83
                    else {}
                ),
                **(
                    {"capacitor": asdict(v.capacitor)}
                    if v.capacitor != Capacitor(farads=390e-6)
                    else {}
                ),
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
                        **(
                            {"reflex_mode": c.reflex_mode.value}
                            if c.reflex_mode != ReflexMode.MANUAL
                            else {}
                        ),
                        **({"initial": True} if c.initial else {}),
                        **_encode_volume(c.volume),
                        **(
                            {"sealed": asdict(c.sealed)}
                            if c.sealed != SealedTuning()
                            else {}
                        ),
                        "tuning": {
                            "port": _port_data(c.port),
                            "radiator_mode": c.radiator_mode.value,
                            "radiator_target_hz": c.radiator_target_hz,
                            **(
                                {
                                    "radiator_ql": c.radiator_ql,
                                    "radiator_qa": c.radiator_qa,
                                }
                                if c.radiator_ql is not None
                                or c.radiator_qa is not None
                                else {}
                            ),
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


def _capacitor(raw: object) -> Capacitor:
    d = fields(raw, "enabled farads esr")
    return Capacitor(d["enabled"], _optional(d["farads"]), scalar(d["esr"]))


def _sealed(raw: object) -> SealedTuning:
    data = fields(raw, "target alignment custom axis")
    return SealedTuning(
        data["target"],
        Alignment(data["alignment"]),
        _optional(data["custom"]),
        data["axis"],
    )


def _optional(raw: object) -> float | None:
    return None if raw is None else scalar(raw)


def _tuning(
    raw: object,
) -> tuple[Port, TuningMode, float | None, float | None, float | None]:
    losses = isinstance(raw, dict) and "radiator_ql" in raw
    config = fields(
        raw,
        "port radiator_mode radiator_target_hz"
        + (" radiator_ql radiator_qa" if losses else ""),
    )
    raw_port = config["port"]
    port = fields(
        raw_port,
        " ".join(
            f.name
            for f in attributes(Port)
            if f.name not in _ACOUSTIC
            or isinstance(raw_port, dict)
            and f.name in raw_port
        ),
    )
    data = asdict(Port())
    for name, value in port.items():
        if name == "shape":
            data[name] = Shape(value)
        elif name == "ends":
            data[name] = Ends(value)
        elif name == "mode":
            data[name] = TuningMode(value)
        elif name in ("count", "whole_mm", "auto_size"):
            data[name] = value
        else:
            data[name] = _optional(value)
    return (
        Port(**data),
        TuningMode(config["radiator_mode"]),
        _optional(config["radiator_target_hz"]),
        _optional(config.get("radiator_ql")),
        _optional(config.get("radiator_qa")),
    )


def decode_enclosures(value: object) -> Enclosures:
    data = fields(value, "selected variants")
    variants = []
    for row in sequence(data["variants"], 256):
        voltage = isinstance(row, dict) and "voltage_rms_v" in row
        v = fields(
            row,
            "id name selected chambers"
            + (
                " resistance_ohm"
                if isinstance(row, dict) and "resistance_ohm" in row
                else ""
            )
            + (" voltage_rms_v" if voltage else "")
            + (" capacitor" if isinstance(row, dict) and "capacitor" in row else ""),
        )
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
                + (" initial" if extended and "initial" in item else "")
                + (" reflex_mode" if extended and "reflex_mode" in item else "")
                + (" sealed" if extended and "sealed" in item else "")
                + (" tuning" if tuned else "")
                + (" connection" if tuned and "connection" in item else ""),
            )
            cabinet = _cabinet(c["cabinet"]) if extended else Cabinet()
            port, mode, target, pr_ql, pr_qa = (
                _tuning(c["tuning"])
                if tuned
                else (Port(), TuningMode.FIXED, None, None, None)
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
                    _sealed(c["sealed"]) if "sealed" in c else SealedTuning(),
                    ReflexMode(c.get("reflex_mode", "manual")),
                    c.get("initial", False),
                    pr_ql,
                    pr_qa,
                )
            )
        selected = _id(v["selected"]) if v["selected"] is not None else None
        variants.append(
            Variant(
                v["name"],
                tuple(chambers),
                selected,
                _id(v["id"]),
                scalar(v.get("voltage_rms_v", 2.83)),
                _capacitor(v["capacitor"])
                if "capacitor" in v
                else Capacitor(farads=390e-6),
                scalar(v.get("resistance_ohm", 0)),
            )
        )
    check(bool(variants), "Schema 7 requires an enclosure variant")
    return Enclosures(tuple(variants), _id(data["selected"]))
