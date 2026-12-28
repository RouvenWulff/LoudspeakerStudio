"""Schema 7 enclosure data. All references are local to the project."""

from dataclasses import asdict
from dataclasses import fields as attributes
from decimal import Decimal, InvalidOperation
from uuid import UUID

from loudspeakerstudio.models.braces import Brace, Cutout
from loudspeakerstudio.models.cabinet import Cabinet
from loudspeakerstudio.models.enclosure import (
    MAX_ENCLOSURE_ENTRIES,
    Alignment,
    Balanced,
    Capacitor,
    Chamber,
    Connection,
    Enclosures,
    Instance,
    Mount,
    Principle,
    ReflexMode,
    Role,
    SealedTuning,
    SimulationState,
    Topology,
    Variant,
    VolumeDefinition,
    VolumeMode,
)
from loudspeakerstudio.models.partitions import Internal, Partition
from loudspeakerstudio.models.ports import Ends, Port, Shape, TuningMode

from ._archive import Object, check, fields, scalar, sequence, uid

LEGACY_VARIANTS = 256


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
        "selected": str(designs.selected) if designs.selected else None,
        **(
            {"simulation_voltage": designs.simulation_voltage}
            if designs.simulation_voltage is not None
            else {}
        ),
        "variants": [
            {
                "id": str(v.id),
                **({"cabinet_copy": True} if v.cabinet_copy else {}),
                **(
                    {
                        "simulation": {
                            "rank": v.simulation.rank,
                            "visible": v.simulation.visible,
                            "color": v.simulation.color,
                            "volumes": [
                                {"principle": key.value, **_encode_volume(volume)}
                                for key, volume in v.simulation.volumes
                            ],
                        }
                    }
                    if v.simulation
                    else {}
                ),
                **(
                    {
                        "braces": [
                            {
                                **{
                                    k: value
                                    for k, value in asdict(b).items()
                                    if b.extended or k not in ("pattern", "turn", "web")
                                },
                                "id": str(b.id),
                                "room": str(b.room),
                                "point": list(b.point),
                                "edges": list(b.edges),
                                "holes": [asdict(h) for h in b.holes],
                            }
                            for b in v.braces
                        ],
                        "include_manual": v.include_manual,
                    }
                    if v.braces
                    else {}
                ),
                **(
                    {
                        "physical": {
                            **(
                                {
                                    "partitions": [
                                        {
                                            **asdict(w),
                                            "id": str(w.id),
                                            "source": str(w.source),
                                            "other": str(w.other),
                                        }
                                        for w in v.partitions
                                    ],
                                    "owners": [str(i) for i in v.owners],
                                    **(
                                        {
                                            "internals": [
                                                {
                                                    **asdict(w),
                                                    "source": str(w.source),
                                                    "other": str(w.other),
                                                }
                                                for w in v.internals
                                            ]
                                        }
                                        if v.internals
                                        else {}
                                    ),
                                }
                                if v.constructed
                                else {}
                            ),
                            "shell": asdict(v.shell) if v.shell else None,
                            "independent": [
                                {"id": str(i.id), "driver": str(i.driver_id)}
                                for i in v.independent
                            ],
                            "mounts": [
                                {
                                    "id": str(m.id),
                                    "face": m.face,
                                    "x": m.x,
                                    "y": m.y,
                                    **({"rotated": True} if m.rotated else {}),
                                }
                                for m in v.mounts
                            ],
                        }
                    }
                    if v.physical
                    else {}
                ),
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
                        **(
                            {"port_ids": [str(i) for i in c.port_ids]}
                            if c.port_ids
                            else {}
                        ),
                        **(
                            {"individual": [_port_data(d) for d in c.individual]}
                            if c.individual
                            else {}
                        ),
                        **({"hybrid": True} if c.hybrid else {}),
                        **(
                            {"empty_passive_plan": True} if c.empty_passive_plan else {}
                        ),
                        **(
                            {"plan": _encode_volume(c.plan)["volume"]} if c.plan else {}
                        ),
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


def _physical(
    raw: object, schema: int
) -> tuple[
    Cabinet | None,
    tuple[Instance, ...],
    tuple[Mount, ...],
    tuple[Partition, ...],
    tuple[UUID, ...],
    tuple[Internal, ...],
]:
    cuts = schema >= 11 and isinstance(raw, dict) and "partitions" in raw
    data = fields(
        raw,
        "shell independent mounts"
        + (" partitions owners" if cuts else "")
        + (
            " internals"
            if cuts and schema >= 12 and isinstance(raw, dict) and "internals" in raw
            else ""
        ),
    )
    internals = []
    for entry in sequence(data.get("internals", []), 255):
        rec = fields(
            entry,
            "source other face x y width height depth thickness "
            "full_width full_height full_depth",
        )
        if schema < 14 and any(type(rec[key]) is not int for key in ("x", "y")):
            raise ValueError("Fractional centres require schema 14.")
        internals.append(
            Internal(
                _id(rec["source"]),
                _id(rec["other"]),
                rec["face"],
                rec["x"],
                rec["y"],
                rec["width"],
                rec["height"],
                rec["depth"],
                rec["thickness"],
                rec["full_width"],
                rec["full_height"],
                rec["full_depth"],
            )
        )
    walls = []
    for record in sequence(data.get("partitions", []), 255):
        t = fields(record, "id source other horizontal position thickness")
        walls.append(
            Partition(
                _id(t["source"]),
                _id(t["other"]),
                t["horizontal"],
                t["position"],
                t["thickness"],
                _id(t["id"]),
            )
        )
    drivers = []
    for record in sequence(data["independent"], 512):
        d = fields(record, "id driver")
        drivers.append(Instance(_id(d["driver"]), Role.DRIVER, _id(d["id"])))
    mounts = []
    for record in sequence(data["mounts"], 8192):
        m = fields(
            record,
            "id face x y"
            + (
                " rotated"
                if schema >= 13 and isinstance(record, dict) and "rotated" in record
                else ""
            ),
        )
        mounts.append(
            Mount(_id(m["id"]), m["face"], m["x"], m["y"], m.get("rotated", False))
        )
    return (
        _cabinet(data["shell"]) if data["shell"] is not None else None,
        tuple(drivers),
        tuple(mounts),
        tuple(walls),
        tuple(_id(i) for i in sequence(data.get("owners", []), 3)),
        tuple(internals),
    )


def _brace(raw: object, schema: int) -> Brace:
    extended = schema >= 17 and isinstance(raw, dict) and "pattern" in raw
    data = fields(
        raw,
        " ".join(
            f.name
            for f in attributes(Brace)
            if extended or f.name not in ("pattern", "turn", "web")
        ),
    )
    if not extended and data["kind"] == "T":
        raise ValueError("T-Brace needs schema 17.")
    holes = []
    for item in sequence(data["holes"], 64):
        h = fields(item, "x y width height radius circular")
        holes.append(
            Cutout(h["x"], h["y"], h["width"], h["height"], h["radius"], h["circular"])
        )
    return Brace(
        _id(data["room"]),
        data["kind"],
        data["axis"],
        tuple(sequence(data["point"], 3)),
        data["thickness"],
        data["width"],
        data["radius"],
        tuple(sequence(data["edges"], 4)),
        data["dx"],
        data["dy"],
        tuple(holes),
        data["name"],
        _id(data["id"]),
        data.get("turn", 0),
        data.get("pattern", "1"),
        data.get("web"),
    )


def _simulation(raw: object) -> SimulationState:
    row = fields(raw, "rank visible color volumes")
    volumes = []
    for item in sequence(row["volumes"], 2):
        data = fields(item, "principle volume")
        volumes.append((Principle(data["principle"]), _volume(data["volume"])))
    return SimulationState(row["rank"], row["visible"], row["color"], tuple(volumes))


def decode_enclosures(value: object, schema: int = 17) -> Enclosures:
    shared = schema >= 16 and isinstance(value, dict) and "simulation_voltage" in value
    data = fields(
        value, "selected variants" + (" simulation_voltage" if shared else "")
    )
    variants = []
    for row in sequence(
        data["variants"], MAX_ENCLOSURE_ENTRIES if schema >= 16 else LEGACY_VARIANTS
    ):
        voltage = isinstance(row, dict) and "voltage_rms_v" in row
        v = fields(
            row,
            "id name selected chambers"
            + (
                " simulation"
                if schema >= 16 and isinstance(row, dict) and "simulation" in row
                else ""
            )
            + (
                " cabinet_copy"
                if schema >= 16 and isinstance(row, dict) and "cabinet_copy" in row
                else ""
            )
            + (
                " braces include_manual"
                if schema >= 15 and isinstance(row, dict) and "braces" in row
                else ""
            )
            + (
                " physical"
                if schema >= 10 and isinstance(row, dict) and "physical" in row
                else ""
            )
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
                + "".join(
                    " " + key
                    for key in (
                        "port_ids",
                        "individual",
                        "hybrid",
                        "plan",
                        "empty_passive_plan",
                    )
                    if schema >= 14 and isinstance(item, dict) and key in item
                )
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
                    tuple(_id(x) for x in sequence(c.get("port_ids", []), 128)),
                    tuple(
                        _tuning(
                            {
                                "port": x,
                                "radiator_mode": "fixed",
                                "radiator_target_hz": None,
                            }
                        )[0]
                        for x in sequence(c.get("individual", []), 128)
                    ),
                    c.get("hybrid", False),
                    _volume(c["plan"]) if "plan" in c else None,
                    c.get("empty_passive_plan", False),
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
                *(
                    _physical(v["physical"], schema)
                    if "physical" in v
                    else (None, (), (), (), (), ())
                ),
                tuple(
                    _brace(item, schema) for item in sequence(v.get("braces", []), 128)
                ),
                v.get("include_manual", False),
                _simulation(v["simulation"]) if "simulation" in v else None,
                v.get("cabinet_copy", False),
            )
        )
    check(
        bool(variants) or shared and data["selected"] is None,
        "Missing enclosure variant",
    )
    return Enclosures(
        tuple(variants),
        _id(data["selected"]) if variants else None,
        scalar(data["simulation_voltage"]) if shared else None,
    )
