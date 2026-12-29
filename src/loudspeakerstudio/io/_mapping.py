"""Recognize a small vocabulary of column labels and canonical units."""

import math
import re
from pathlib import Path

from loudspeakerstudio.models import MeasurementMetadata, MeasurementPlane

from ._types import (
    ColumnMapping,
    ImportSettings,
    MeasurementImportError,
    MeasurementType,
    SourceRow,
)

_FREQUENCY = {"hz", "frequencyhz", "frequencyhertz", "freqhz", "fhz"}
_SPL = {"spl", "spldb", "dbspl", "spldbspl", "leveldbspl"}
_IMPEDANCE = {
    "ohm",
    "ohms",
    "zohm",
    "zohms",
    "impedanceohm",
    "impedanceohms",
    "magnitudeohm",
    "magnitudeohms",
}
_PHASE = {
    "deg",
    "degrees",
    "phasedeg",
    "phasedegrees",
    "phaseangledegrees",
    "phaseangledeg",
}
_BARE_FREQUENCY = {"frequency", "freq", "f"}
_BARE_IMPEDANCE = {"impedance", "z"}
_BARE_MAGNITUDE = {"magnitude", "mag"}
_BARE_PHASE = {"phase"}
_KNOWN = (
    _FREQUENCY
    | _SPL
    | _IMPEDANCE
    | _PHASE
    | _BARE_FREQUENCY
    | _BARE_IMPEDANCE
    | _BARE_MAGNITUDE
    | _BARE_PHASE
)
# Only clearly generic identifiers can stand for caller-confirmed units.
# Do not rely on an exhaustive blacklist of physical quantities or prefixes.
_GENERIC = re.compile(
    r"(?i)(?:x|y|ch|channel|col|column|field|value|data)(?:[ _]?\d+)?", re.ASCII
)
_UNIT = re.compile(
    r"(?:[pnuμµkmg]?(?:hz|hertz|pa|v|a|w|ohms?|rad|s)|"
    r"db.*|radians?|volts?|amperes?|pascals?|turns?|cycles?|revolutions?|kilohertz)"
)
_OTHER_QUANTITIES = {
    "pressure",
    "voltage",
    "current",
    "amplitude",
    "gain",
    "power",
    "level",
    "relative",
    "linear",
    "lin",
    "normalized",
    "normalised",
}
_ANNOTATED = re.compile(r"([^(\[_:=]+)[(\[_:=](.+)")
_SCALE_WARNING = re.compile(
    r"(?i)\b(?:[kmg]hz|rad(?:ian)?s?|linear|lin|volts?|db(?:fs|v|u|r|a)|"
    r"normali[sz]ed|relative|rel)\b|\bimpedance\s*[(\[]?db"
)
_HINTS = {".frd": MeasurementType.ACOUSTIC, ".zma": MeasurementType.IMPEDANCE}


def validate_settings(filename: str, settings: ImportSettings) -> None:
    """Reject invalid combinations before looking at the data."""

    def invalid(message: str) -> MeasurementImportError:
        return MeasurementImportError("configuration", filename, message)

    if not isinstance(settings, ImportSettings):
        raise invalid("Expected ImportSettings")
    if settings.measurement_type is not None and not isinstance(
        settings.measurement_type, MeasurementType
    ):
        raise invalid("measurement_type must be a MeasurementType")
    if settings.header is not None and not isinstance(settings.header, bool):
        raise invalid("header must be True, False or None")
    if settings.encoding not in ("utf-8", "cp1252", "latin-1"):
        raise invalid("Choose encoding utf-8, cp1252 or latin-1")
    if settings.delimiter not in (None, "whitespace", "\t", ",", ";"):
        raise invalid("Choose a supported delimiter")
    if settings.decimal_separator not in (None, ".", ","):
        raise invalid("Choose decimal_separator '.' or ','")
    if settings.delimiter == settings.decimal_separator == ",":
        raise invalid("Comma cannot be both delimiter and decimal separator")
    if settings.metadata is not None and not isinstance(
        settings.metadata, MeasurementMetadata
    ):
        raise invalid("metadata must be MeasurementMetadata")
    if settings.plane is not None and not isinstance(settings.plane, MeasurementPlane):
        raise invalid("plane must be a MeasurementPlane")
    if settings.columns is not None:
        if not isinstance(settings.columns, ColumnMapping):
            raise invalid("columns must be a ColumnMapping")
        indices = settings.columns.indices
        if any(type(i) is not int or i < 0 for i in indices):
            raise invalid("Column indices must be non-negative integers")
        if len(set(indices)) != len(indices):
            raise invalid("Column indices must be distinct")


def _name(field: str) -> str:
    return (
        re.sub(r"[ _()\[\]|]", "", field.lower())
        .replace("ω", "ohm")
        .replace("°", "deg")
    )


def _physical_label(field: str) -> bool:
    """Identify physical labels, including unsupported annotated quantities."""
    key = _name(field)
    if key in _KNOWN or key in _OTHER_QUANTITIES or _UNIT.fullmatch(key):
        return True
    annotation = _ANNOTATED.fullmatch(field)
    if annotation:
        quantity, unit = annotation.groups()
        return _name(quantity) in _KNOWN | _OTHER_QUANTITIES or bool(
            _UNIT.fullmatch(_name(unit))
        )
    return False


def is_zma_response_pair(row: SourceRow) -> bool:
    """Recognize ZMA dependent quantities with explicit units in export order."""
    return (
        len(row.fields) == 2
        and _name(row.fields[0]) in _IMPEDANCE - {"ohm", "ohms"}
        and _name(row.fields[1]) in _PHASE - {"deg", "degrees"}
    )


def is_declaration(row: SourceRow, *, delimited: bool) -> bool:
    """Recognize column lists using the same normalized labels as mapping."""
    if len(row.fields) < 2:
        return False
    physical = [_physical_label(field) for field in row.fields]
    if sum(bool(_GENERIC.fullmatch(field)) for field in row.fields) >= 2:
        return True
    if delimited:
        return any(physical)
    # Distinguish space-separated columns from notes such as "Frequency
    # Step: 0.1 Hz" or "SPL trace". An explicit frequency unit anchors a
    # table even when the magnitude label is unfamiliar.
    keys = [_name(field) for field in row.fields]
    if any(key in _FREQUENCY and key != "hz" for key in keys) or keys[0] == "hz":
        return True
    for index, key in enumerate(keys):
        if key in _BARE_FREQUENCY or key == "hz":
            if index and physical[index - 1]:
                return True
            if index + 1 < len(keys) and physical[index + 1]:
                return True
    if keys[0] in _BARE_FREQUENCY and _UNIT.fullmatch("".join(keys[1:])):
        return True
    return any(physical) and all(
        recognized or _GENERIC.fullmatch(field)
        for recognized, field in zip(physical, row.fields, strict=True)
    )


_STATEMENT = re.compile(
    r"(?i)(frequency|freq|spl|level|pressure|impedance|z|magnitude|phase(?:\s+angle)?)"
    r"(?:\s+units?\b\s*[:=]?|\s+in\b|\s*[:=])\s*(.+)"
)


def parse_comment(
    filename: str,
    settings: ImportSettings,
    text: str,
    line: int,
    declarations: dict[str, str],
) -> bool:
    """Consume only structured units, phase mode and joint reference statements."""

    def invalid() -> MeasurementImportError:
        return MeasurementImportError(
            "format",
            filename,
            "Check declarations. Use Hz, dB SPL or ohms, and degrees.",
            line,
            token=text,
        )

    def store(key: str, value: str) -> bool:
        if declarations.setdefault(key, value) != value:
            raise invalid()
        return True

    if _name(text) in _PHASE and text.lower().startswith("phase"):
        return True
    if match := re.fullmatch(
        r"(?i)phase(?:\s+(?:mode|format|type))?\s*[:=]\s*(.+)", text
    ):
        mode = _name(match[1]).replace("-", "")
        if mode in ("wrapped", "unwrapped"):
            return store("phase_mode", mode)
        if mode in ("minimum", "minimumphase"):
            return store("phase_type", "minimum")
        if re.match(r"(?i)phase\s+(?:mode|format|type)\b", text):
            raise invalid()
    if match := re.fullmatch(r"(?i)level and timing reference\s*[:=]\s*(.*)", text):
        try:
            distance = float(match[1].removesuffix("m").strip())
        except ValueError as exc:
            raise invalid() from exc
        if not match[1].endswith("m") or not math.isfinite(distance) or distance <= 0:
            raise invalid()
        return store("level_timing_m", str(distance))
    statement = _STATEMENT.fullmatch(text)
    if not statement:
        return False
    quantity = statement[1].lower()
    unit = _name(statement[2])
    if quantity.startswith("phase"):
        allowed = {"degrees", "degree", "deg"}
    elif quantity in ("frequency", "freq"):
        allowed = {"hz", "hertz"}
    else:
        kind = settings.measurement_type or _HINTS.get(Path(filename).suffix.lower())
        if kind is MeasurementType.ACOUSTIC and quantity not in ("impedance", "z"):
            allowed = {"db", "dbspl"}
        elif kind is MeasurementType.IMPEDANCE and quantity in (
            "impedance",
            "z",
            "magnitude",
        ):
            allowed = {"ohm", "ohms"}
        else:
            raise invalid()
    if unit not in allowed:
        raise invalid()
    return True


def check_comment(
    filename: str,
    settings: ImportSettings,
    row: SourceRow,
    text: str,
    *,
    declaration: bool,
) -> None:
    """Check standalone declarations that do not describe a column layout."""
    key = _name(text)
    if key in _SPL or key == "acoustic":
        declared = MeasurementType.ACOUSTIC
    elif key in _IMPEDANCE | _BARE_IMPEDANCE:
        declared = MeasurementType.IMPEDANCE
    elif key in _KNOWN:
        return
    elif (
        declaration
        or _SCALE_WARNING.search(text)
        or (len(row.fields) == 1 and _physical_label(row.fields[0]))
        or (
            len(row.fields) == 2
            and row.fields[0].endswith((":", "="))
            and _physical_label(row.fields[0][:-1])
            and _physical_label(row.fields[1])
        )
        or (
            len(row.fields) == 3
            and row.fields[1].lower() == "in"
            and _physical_label(row.fields[0])
            and _physical_label(row.fields[2])
        )
    ):
        raise MeasurementImportError(
            "format",
            filename,
            "Unsupported scale or units. Check the export.",
            row.line,
            token=text,
        )
    else:
        return
    if declared != (
        settings.measurement_type or _HINTS.get(Path(filename).suffix.lower())
    ):
        raise MeasurementImportError(
            "format",
            filename,
            "Check whether the file contains SPL or impedance.",
            row.line,
            token=text,
        )


def is_header(row: SourceRow, settings: ImportSettings) -> bool:
    """Never infer a header from a failed numeric conversion."""
    if settings.header is not None:
        return settings.header
    return is_declaration(row, delimited=True) and all(
        re.match(r"[a-zA-ZΩ°|μµ(\[]", f) and f.lower() not in ("nan", "inf", "infinity")
        for f in row.fields
    )


def resolve_type(
    filename: str, settings: ImportSettings, header: SourceRow | None
) -> MeasurementType:
    """Use direct instructions, conventional file hints or an explicit unit label."""
    suffix = Path(filename).suffix.lower()
    if suffix not in (".frd", ".zma", ".txt", ".csv"):
        raise MeasurementImportError(
            "format", filename, "Expected an FRD, ZMA, TXT or CSV file"
        )
    kind = settings.measurement_type or _HINTS.get(suffix)
    if kind is None and header is not None:
        labels = {_name(field) for field in header.fields}
        if bool(labels & _SPL) != bool(labels & _IMPEDANCE):
            kind = (
                MeasurementType.ACOUSTIC if labels & _SPL else MeasurementType.IMPEDANCE
            )
    if kind is None:
        raise MeasurementImportError(
            "format",
            filename,
            "Cannot identify SPL or impedance. Choose the measurement type "
            "and check the units in the export.",
            header.line if header else None,
        )
    if kind is MeasurementType.IMPEDANCE and (
        settings.plane is not None or settings.angle_deg is not None
    ):
        raise MeasurementImportError(
            "configuration",
            filename,
            "Angle and plane apply only to acoustic measurements",
        )
    return kind


def resolve_columns(
    filename: str,
    settings: ImportSettings,
    header: SourceRow | None,
    first: SourceRow,
    kind: MeasurementType,
) -> ColumnMapping:
    """Check selected labels against roles, including explicit mappings."""
    row = header or first
    count = len(row.fields)
    conventional = Path(filename).suffix.lower() in _HINTS
    mapping = settings.columns
    if count < 2:
        raise MeasurementImportError(
            "columns",
            filename,
            "Expected frequency and magnitude. Check delimiter.",
            row.line,
        )
    if mapping is None:
        if count > 3 or (not conventional and header is None):
            raise MeasurementImportError(
                "format",
                filename,
                "Cannot identify the column order. Check the header and delimiter, "
                "or choose Manual under Columns in Advanced settings.",
                row.line,
            )
        mapping = ColumnMapping(0, 1, 2 if count == 3 else None)
    for index in mapping.indices:
        if index >= count:
            raise MeasurementImportError(
                "columns",
                filename,
                f"Selected column is missing from {count} fields",
                row.line,
                index + 1,
            )
    if header is None:
        return mapping

    allowed = [
        _FREQUENCY,
        _SPL if kind is MeasurementType.ACOUSTIC else _IMPEDANCE,
        _PHASE,
    ]
    if conventional or settings.measurement_type is not None:
        allowed[0] = allowed[0] | _BARE_FREQUENCY
        allowed[2] = allowed[2] | _BARE_PHASE
        if kind is MeasurementType.IMPEDANCE:
            allowed[1] = allowed[1] | _BARE_IMPEDANCE
        if conventional or settings.columns is not None:
            allowed[1] = allowed[1] | _BARE_MAGNITUDE
    for index, labels, role in zip(
        mapping.indices, allowed, ("frequency", "magnitude", "phase"), strict=False
    ):
        field = header.fields[index]
        key = _name(field)
        if key in labels:
            continue
        if (
            settings.header is True
            and settings.columns is not None
            and settings.measurement_type is not None
            and _GENERIC.fullmatch(field)
        ):
            continue
        raise MeasurementImportError(
            "format",
            filename,
            f"Cannot confirm {role} label or units. "
            "Check the selected columns and units (Hz, dB SPL or ohms, degrees).",
            header.line,
            index + 1,
            field,
        )
    return mapping
