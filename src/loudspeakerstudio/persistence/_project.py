"""Versioned project graph. UUIDs are explicit, table indices preserve sharing."""

from dataclasses import asdict
from dataclasses import fields as attributes
from typing import Any
from uuid import UUID

from loudspeakerstudio import models as m
from loudspeakerstudio.models.circuits import BassExtension, Coil
from loudspeakerstudio.models.drivers import Frame
from loudspeakerstudio.models.enclosure import Enclosures
from loudspeakerstudio.models.project import MAX_DRIVERS
from loudspeakerstudio.models.specifications import (
    DATASETS,
    MeasurementDetails,
    Origin,
    Setup,
    Source,
    Specifications,
)
from loudspeakerstudio.models.versions import MAX_VERSIONS

from ._archive import Archive, Object, check, fields, scalar, sequence, uid
from ._enclosure import decode_enclosures, encode_enclosures
from ._schematic import decode_layout, encode_layout

type Measurement = m.AcousticMeasurement | m.ImpedanceMeasurement
_TS = (
    "fs_hz re_ohm le_h qms qes qts vas_m3 sd_m2 mms_kg "
    "cms_m_per_n rms_kg_per_s bl_n_per_a xmax_m"
)
_COIL = " z1k_ohm z10k_ohm"
_SETTINGS = "level_adjustment_db time_offset_s target_distance_m"
_TEXT = "manufacturer model classification notes"
_PARTS: dict[type[m.Component], tuple[str, str]] = {
    m.Resistor: ("resistor", "resistance_ohm tolerance_percent adjustment_mode"),
    m.Capacitor: (
        "capacitor",
        "capacitance_f esr_ohm tolerance_percent adjustment_mode",
    ),
    m.Inductor: ("inductor", "inductance_h dcr_ohm tolerance_percent adjustment_mode"),
    m.DriverElement: ("driver", "driver_id polarity"),
    m.ACVoltageSource: ("source", "voltage_rms_v phase_deg"),
}
_TERMINALS = "reference component_id positive_node_id negative_node_id"


def lookup[T](items: list[T], index: Any) -> T:
    check(
        type(index) is int and 0 <= index < len(items),
        "Invalid table reference",
        "reference",
    )
    return items[int(index)]


def _values(model: object, names: str) -> Object:
    result = {}
    for name in names.split():
        v = getattr(model, name)
        if isinstance(v, UUID):
            v = str(v)
        elif isinstance(v, (m.ValueAdjustmentMode, m.Polarity)):
            v = v.value
        result[name] = v
    return result


def _numbers(row: Any, names: str) -> Object:
    return {k: None if v is None else scalar(v) for k, v in fields(row, names).items()}


def _version(v: m.CrossoverVersion) -> Object:
    c = v.circuit
    parts = []
    for component in c.components:
        kind, names = _PARTS[type(component)]
        parts.append({"kind": kind, **_values(component, _TERMINALS + " " + names)})
        if (
            isinstance(component, (m.Resistor, m.Inductor, m.Capacitor))
            and component.state is not m.ComponentState.ACTIVE
        ):
            parts[-1]["state"] = component.state.value
        if isinstance(component, m.DriverElement) and component.extension is not None:
            parts[-1]["extension"] = _values(
                component.extension, "enabled design chamber start_hz end_hz"
            )
        if isinstance(component, m.Inductor) and component.coil is not None:
            settings = asdict(component.coil)
            if not component.coil.relink_dcr_on_edit:
                del settings["relink_dcr_on_edit"]
            parts[-1]["coil"] = settings
    return {
        "id": str(v.version_id),
        "number": v.number,
        "layout": encode_layout(v.layout),
        "name": v.name,
        "nodes": [str(n.node_id) for n in c.nodes],
        "ground": str(c.ground_node_id) if c.ground_node_id else None,
        "components": parts,
        "polarities": [
            {"driver": str(p.driver_id), "polarity": p.polarity.value}
            for p in v.driver_polarities
        ],
    }


def _part(data: Any, schema: int) -> m.Component:
    check(isinstance(data, dict), "Expected component")
    for cls, (tag, names) in _PARTS.items():
        if data.get("kind") != tag:
            continue
        if cls is m.DriverElement and schema < 3:
            names = "driver_id"
        if (
            schema >= 4
            and cls in (m.Resistor, m.Capacitor, m.Inductor)
            and "state" in data
        ):
            names += " state"
        if schema >= 9 and cls is m.DriverElement and "extension" in data:
            names += " extension"
        if schema >= 8 and cls is m.Inductor and "coil" in data:
            names += " coil"
        row = fields(data, "kind " + _TERMINALS + " " + names)
        args: Object = {}
        for name, value in row.items():
            if name == "kind":
                continue
            if name.endswith("_id"):
                args[name] = None if value is None else uid(value)
            elif name == "extension":
                link = fields(value, "enabled design chamber start_hz end_hz")
                args[name] = BassExtension(
                    enabled=link["enabled"],
                    design=uid(link["design"]) if link["design"] is not None else None,
                    chamber=uid(link["chamber"])
                    if link["chamber"] is not None
                    else None,
                    start_hz=scalar(link["start_hz"]),
                    end_hz=scalar(link["end_hz"]),
                )
            elif name == "coil":
                keys = "family wire_um auto_dcr auto_tolerance source article revision"
                if isinstance(value, dict) and "relink_dcr_on_edit" in value:
                    keys += " relink_dcr_on_edit"
                args[name] = Coil(**fields(value, keys))
            elif name == "state":
                args[name] = m.ComponentState(value)
            elif name == "adjustment_mode":
                args[name] = m.ValueAdjustmentMode(value)
            elif name == "polarity" and value is not None:
                args[name] = m.Polarity(value)
            elif name == "reference" or value is None:
                args[name] = value
            else:
                args[name] = scalar(value)
        return cls(**args)
    raise ValueError("Unsupported component kind")


def _polarity(data: Any) -> m.DriverPolarity:
    row = fields(data, "driver polarity")
    return m.DriverPolarity(
        driver_id=uid(row["driver"]), polarity=m.Polarity(row["polarity"])
    )


def _read_version(data: Any, schema: int) -> m.CrossoverVersion:
    v = fields(
        data,
        "id number name nodes ground components polarities"
        + (" layout" if schema >= 2 else ""),
    )
    return m.CrossoverVersion(
        version_id=uid(v["id"]),
        layout=decode_layout(v.get("layout")),
        name=v["name"],
        number=v["number"],
        circuit=m.Circuit(
            nodes=[m.CircuitNode(node_id=uid(n)) for n in sequence(v["nodes"])],
            components=[_part(p, schema) for p in sequence(v["components"])],
            ground_node_id=uid(v["ground"]) if v["ground"] is not None else None,
        ),
        driver_polarities=[_polarity(p) for p in sequence(v["polarities"])],
    )


def driver_data(
    project: m.Project,
    records: dict[Measurement, int],
    archive: Archive,
    extended: bool,
) -> Object:
    definitions: list[Object] = []
    indices: dict[int, int] = {}
    drivers = []
    for d in project.drivers:
        definition = d.definition
        # Independently edited snapshots can retain the same definition UUID.
        key = id(definition)
        if key not in indices:
            indices[key] = len(definitions)
            definitions.append(
                definition_data(
                    archive, definition, records, len(definitions), extended
                )
            )
        drivers.append(
            {
                "id": str(d.driver_id),
                **(
                    {
                        "library_id": str(d.library_id),
                        "library_generation": str(d.library_generation),
                        "library_revision": d.library_revision,
                    }
                    if d.library_id
                    else {}
                ),
                "name": d.name,
                "definition": indices[key],
                **({"frame": asdict(d.frame)} if d.frame != Frame() else {}),
                "settings": _values(d.settings, _SETTINGS),
                **(
                    {"horizontal_symmetry": d.settings.horizontal_symmetry.value}
                    if d.settings.horizontal_symmetry is not None
                    else {}
                ),
            }
        )
    return {"drivers": drivers, "definitions": definitions}


def project_data(project: m.Project, payload: Object) -> Object:
    versions = project.crossover_versions
    return {
        "id": str(project.project_id),
        "name": project.name,
        "notes": project.notes,
        **payload,
        "versions": [_version(v) for v in versions.versions],
        "active": str(versions.active_version_id),
        "next_number": versions.next_number,
        **(
            {"enclosures": encode_enclosures(project.enclosures)}
            if project.enclosures.variants
            or project.enclosures.simulation_voltage is not None
            else {}
        ),
    }


def read_project(
    data: Object, records: list[Measurement], schema: int, archive: Archive
) -> m.Project:
    names = "id name notes drivers definitions versions active next_number"
    enclosed = schema == 7 or (schema >= 8 and "enclosures" in data)
    p = fields(data, names + (" enclosures" if enclosed else ""))
    definitions = read_definitions(
        archive, sequence(p["definitions"], MAX_DRIVERS), records, schema >= 6
    )
    used: set[int] = set()
    drivers = []
    for item in sequence(p["drivers"], MAX_DRIVERS):
        names = "id name definition settings"
        if schema >= 5 and isinstance(item, dict) and "horizontal_symmetry" in item:
            names += " horizontal_symmetry"
        if schema >= 10 and isinstance(item, dict) and "frame" in item:
            names += " frame"
        if schema >= 16 and isinstance(item, dict) and "library_id" in item:
            names += " library_id library_generation library_revision"
        d = fields(item, names)
        frame = (
            Frame(
                **fields(
                    d["frame"], "frame_width frame_height opening_width opening_height"
                )
            )
            if "frame" in d
            else Frame()
        )
        drivers.append(
            m.ProjectDriver(
                driver_id=uid(d["id"]),
                library_id=uid(d["library_id"]) if "library_id" in d else None,
                library_generation=uid(d["library_generation"])
                if "library_id" in d
                else None,
                library_revision=d.get("library_revision"),
                frame=frame,
                name=d["name"],
                definition=lookup(definitions, d["definition"]),
                settings=m.DriverSimulationSettings(
                    horizontal_symmetry=m.HorizontalSymmetry(d["horizontal_symmetry"])
                    if "horizontal_symmetry" in d
                    else None,
                    **_numbers(d["settings"], _SETTINGS),
                ),
            )
        )
        used.add(d["definition"])
    check(len(used) == len(definitions), "Orphan driver definition", "reference")
    return m.Project(
        project_id=uid(p["id"]),
        name=p["name"],
        notes=p["notes"],
        drivers=drivers,
        enclosures=decode_enclosures(p["enclosures"], schema)
        if enclosed
        else Enclosures(),
        crossover_versions=m.CrossoverVersions(
            versions=[
                _read_version(v, schema) for v in sequence(p["versions"], MAX_VERSIONS)
            ],
            active_version_id=uid(p["active"]),
            next_number=p["next_number"],
        ),
    )


def definition_data(
    archive: Archive,
    definition: m.DriverDefinition,
    records: dict[Measurement, int],
    number: int,
    extended: bool,
) -> Object:
    """Shared driver graph for projects, exchange and SQLite payloads."""
    z = definition.impedance_measurement
    ts = definition.thiele_small
    row: Object = {
        "id": str(definition.definition_id),
        **_values(definition, _TEXT),
        "thiele_small": _values(
            ts,
            _TS + (_COIL if ts.z1k_ohm is not None or ts.z10k_ohm is not None else ""),
        )
        if ts
        else None,
        "acoustic": [
            records.setdefault(r, len(records))
            for r in definition.acoustic_measurements
        ],
        "impedance": records.setdefault(z, len(records)) if z else None,
    }
    if extended:
        spec = definition.specifications
        info = asdict(spec)
        if not spec.datasheet_url:
            del info["datasheet_url"]
        if spec.photo is not None:
            info["photo"] = archive.put(f"photos/{number}.bin", spec.photo)
        row["specifications"] = info
    return row


def _specs(archive: Archive, number: int, data: Any) -> Specifications:
    if isinstance(data, dict):
        data.setdefault("datasheet_url", "")
    info = fields(data, " ".join(f.name for f in attributes(Specifications)))
    info["origin"] = Origin(info["origin"])
    for key in DATASETS:
        details = fields(
            info[key], " ".join(f.name for f in attributes(MeasurementDetails))
        )
        details["setup"] = Setup(details["setup"])
        details["source"] = Source(details["source"])
        info[key] = MeasurementDetails(**details)
    if info["photo"] is not None:
        info["photo"] = archive.read(f"photos/{number}.bin", info["photo"])
    return Specifications(**info)


def read_definitions(
    archive: Archive, rows: list[Any], records: list[Measurement], extended: bool
) -> list[m.DriverDefinition]:
    definitions = []
    used: set[int] = set()
    for number, item in enumerate(rows):
        row = fields(
            item,
            "id thiele_small acoustic impedance "
            + _TEXT
            + (" specifications" if extended else ""),
        )
        indices = sequence(row["acoustic"])
        acoustic = [lookup(records, i) for i in indices]
        used.update(indices)
        impedance = None
        if row["impedance"] is not None:
            impedance = lookup(records, row["impedance"])
            used.add(row["impedance"])
        ts = row["thiele_small"]
        keys = _TS
        if isinstance(ts, dict):
            keys += "".join(" " + k for k in _COIL.split() if k in ts)
        values = {key: row[key] for key in _TEXT.split()}
        values.update(acoustic_measurements=acoustic, impedance_measurement=impedance)
        definitions.append(
            m.DriverDefinition(
                definition_id=uid(row["id"]),
                specifications=_specs(archive, number, row["specifications"])
                if extended
                else Specifications(),
                thiele_small=m.ThieleSmallParameters(**_numbers(ts, keys))
                if ts is not None
                else None,
                **values,
            )
        )
    check(len(used) == len(records), "Orphan measurement", "reference")
    return definitions
