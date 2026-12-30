"""Preview or import one original frequency response or impedance measurement."""

import math
import re
from array import array
from dataclasses import replace
from decimal import Decimal
from itertools import chain, islice
from pathlib import Path

import numpy as np

from loudspeakerstudio.models import (
    AcousticMeasurement,
    ImpedanceMeasurement,
    MeasurementMetadata,
    MeasurementOrigin,
)

from ._mapping import resolve_columns, resolve_type, validate_settings
from ._text import table
from ._types import (
    DecimalSeparator,
    ImportPreview,
    ImportSettings,
    MeasurementImport,
    MeasurementImportError,
    MeasurementSource,
    MeasurementType,
    SourceRow,
)

_NUMBER = re.compile(
    r"[+-]?(?P<mantissa>[0-9]+(?:\.[0-9]*|,[0-9]+)?|[.,][0-9]+)"
    r"(?:[eE][+-]?[0-9]+)?"
)
_GROUP = re.compile(r"[1-9][0-9]{0,2}[.,][0-9]{3}")
# Fixed-point ASCII only. At most 15 integer digits are exact as binary64,
# and the shortest nonzero fraction is far above the subnormal range.
_FIXED_COMMA = re.compile(r"[+-]?[0-9]{1,15}(?:,[0-9]{1,15})?")
_FIXED = re.compile(r"[+-]?[0-9]{1,15}(?:\.[0-9]{1,15})?")
_GROUP_LEAD = re.compile(r"[+-]?[1-9][0-9]{0,2}")
_GROUP_TAIL = re.compile(r"[0-9]{3}")
_SAMPLE_SIZE = 5


class _Decimals:
    """Collect evidence across mapped fields without buffering additional rows."""

    def __init__(self, explicit: DecimalSeparator | None, conventional: bool) -> None:
        self.separator = explicit
        self.conventional = conventional
        self.settled = explicit is not None
        self.first: tuple[int, int, str] | None = None

    def observe(self, token: str, line: int, column: int) -> None:
        if (self.conventional and self.separator == ".") or not _GROUP.fullmatch(
            token.lstrip("+-")
        ):
            self.settled = True
        elif self.first is None:
            self.first = line, column, token
        elif column != self.first[1] or (
            line != self.first[0]
            and not (token.endswith("000") and self.first[2].endswith("000"))
        ):
            # Repeated fractional precision is normal in measurement series.
            # A lone column of 1,000 / 2,000 with integer companions is ambiguous.
            self.settled = True

    def check(self, filename: str) -> None:
        if self.first and not self.settled:
            line, column, token = self.first
            raise MeasurementImportError(
                "number",
                filename,
                "Unable to determine the decimal separator. Select Point or Comma "
                "in Advanced settings, or remove thousands grouping.",
                line,
                column,
                token,
            )


def _number(filename: str, row: SourceRow, index: int, decimals: _Decimals) -> float:
    token = row.fields[index]
    # The first decimal evidence, ambiguous separators, exponents, extreme
    # values and all malformed tokens still take the diagnostic path.
    if decimals.settled:
        if decimals.separator == "." and _FIXED.fullmatch(token):
            return float(token)
        if decimals.separator == "," and _FIXED_COMMA.fullmatch(token):
            return float(token.replace(",", ".", 1))

    def invalid(message: str) -> MeasurementImportError:
        return MeasurementImportError(
            "number", filename, message, row.line, index + 1, token
        )

    match = _NUMBER.fullmatch(token)
    if not match:
        raise invalid(
            "Expected a finite decimal number" if token else "Missing numeric field"
        )
    mantissa = match["mantissa"]
    if "." in mantissa or "," in mantissa:
        separator: DecimalSeparator = "," if "," in mantissa else "."
        if decimals.separator is not None and decimals.separator != separator:
            raise invalid(
                "Unexpected decimal mark. Check Decimal in Advanced settings. "
                "Use one format throughout the file."
            )
        decimals.separator = separator
        if not decimals.settled:
            decimals.observe(token, row.line, index + 1)
    # Only a validated field can reach this substitution, never a row or header.
    literal = token.replace(",", ".", 1)
    value = float(literal)
    if not math.isfinite(value):
        raise invalid("Value is too large to represent")
    if value == 0 and any(digit in "123456789" for digit in mantissa):
        raise invalid("Nonzero value is too small to represent")
    if (
        abs(value) >= 2**53
        and token.lstrip("+-").isdigit()
        and Decimal(token) != int(value)
    ):
        raise invalid("Integer cannot be represented exactly")
    return value


def _parse(
    source: MeasurementSource, settings: ImportSettings, *, preview: bool
) -> tuple[ImportPreview, tuple[array[float], ...]]:
    """Share interpretation between a bounded sample and full validation."""
    filename = source.filename
    if isinstance(settings, ImportSettings):
        settings = settings.explicit
    validate_settings(filename, settings)
    declarations: dict[str, str] = {}
    delimiter, header, rows = table(source, settings, declarations)
    sample = tuple(islice(rows, _SAMPLE_SIZE))
    count = len(header.fields if header else sample[0].fields)
    resolved = replace(settings, delimiter=delimiter, header=header is not None)
    decimals = _Decimals(
        "." if delimiter == "," else settings.decimal_separator,
        Path(filename).suffix.lower() in (".frd", ".zma"),
    )
    diagnostic = None
    values: tuple[array[float], ...] = ()
    try:
        if not sample:
            raise MeasurementImportError(
                "format",
                filename,
                "No measurement rows after header",
                header.line if header else None,
            )
        kind = resolve_type(filename, settings, header)
        resolved = replace(resolved, measurement_type=kind)
        mapping = resolve_columns(filename, settings, header, sample[0], kind)
        resolved = replace(resolved, columns=mapping)
        indices = mapping.indices
        values = tuple(array("d") for _ in indices)
        check_grouping = (
            settings.delimiter is None
            and header is None
            and delimiter in (",", "whitespace")
            and mapping.frequency == 0
        )
        for row in chain(sample, () if preview else rows):
            if len(row.fields) != count:
                raise MeasurementImportError(
                    "structure",
                    filename,
                    f"Expected {count} fields, found {len(row.fields)}. "
                    "Check missing or extra fields.",
                    row.line,
                    min(count, len(row.fields)) + 1,
                )
            if (
                check_grouping
                and len(row.fields[0]) <= 4
                and _GROUP_LEAD.fullmatch(row.fields[0])
                and _GROUP_TAIL.fullmatch(row.fields[1])
            ):
                joiner = " " if delimiter == "whitespace" else ","
                raise MeasurementImportError(
                    "format",
                    filename,
                    "Possible grouped frequency. Confirm Delimiter in "
                    "Advanced settings or remove grouping.",
                    row.line,
                    1,
                    joiner.join(row.fields[:2]),
                )
            for index, data in zip(indices, values, strict=True):
                data.append(_number(filename, row, index, decimals))
        # A full preview window may be followed by decisive evidence. Only
        # report ambiguity once we know there are no more data rows.
        if not preview or len(sample) < _SAMPLE_SIZE:
            decimals.check(filename)
    except MeasurementImportError as error:
        if not preview:
            raise
        diagnostic = error.diagnostic
    # A sample of integers does not settle the decimal convention of later rows.
    decimal = decimals.separator if decimals.settled else None
    resolved = replace(
        resolved, decimal_separator=decimal if preview else decimal or "."
    )
    if declarations and resolved.measurement_type is MeasurementType.ACOUSTIC:
        meta = resolved.metadata or MeasurementMetadata()
        origin = meta.origin or MeasurementOrigin(source.filename, source.content)
        interpretation = tuple(
            (k, v) for k, v in origin.interpretation if k not in declarations
        )
        origin = replace(
            origin, interpretation=(*interpretation, *declarations.items())
        )
        resolved = replace(resolved, metadata=replace(meta, origin=origin))
    resolved = settings._with_detection(resolved)
    return ImportPreview(source, resolved, header, count, sample, diagnostic), values


def preview_measurement(
    source: Path | MeasurementSource, settings: ImportSettings = ImportSettings()
) -> ImportPreview:
    """Sample up to five rows. Reuse preview.source and preview.settings safely."""
    if isinstance(source, Path):
        source = MeasurementSource.from_path(source)
    return _parse(source, settings, preview=True)[0]


def _domain_error(
    preview: ImportPreview,
    values: tuple[array[float], ...],
    error: ValueError | TypeError,
) -> MeasurementImportError:
    """Locate a domain rejection only on failure, without storing every row."""
    settings = preview.settings
    mapping = settings.columns
    assert mapping is not None
    source = preview.source
    # Follow the validation order of the domain constructors, including files
    # with more than one problem. Keep only the failing row's original token.
    frequencies, magnitudes = values[:2]
    index = mapping.frequency
    offset = next((i for i, hz in enumerate(frequencies) if hz <= 0), None)
    if offset is None:
        offset = next(
            (
                i
                for i in range(1, len(frequencies))
                if frequencies[i] <= frequencies[i - 1]
            ),
            None,
        )
    if offset is None and settings.measurement_type is MeasurementType.IMPEDANCE:
        index = mapping.magnitude
        offset = next((i for i, z in enumerate(magnitudes) if z <= 0), None)
    if offset is None:
        # Numerical series have already been checked. The remaining input is
        # the caller's acoustic direction, validated by AcousticMeasurement.
        return MeasurementImportError("configuration", source.filename, str(error))
    _, _, rows = table(source, settings)
    row = next(islice(rows, offset, None))
    return MeasurementImportError(
        "domain",
        source.filename,
        str(error),
        row.line,
        index + 1,
        row.fields[index],
    )


def import_measurement(
    source: Path | MeasurementSource, settings: ImportSettings = ImportSettings()
) -> MeasurementImport:
    """Redetect unconfirmed choices and validate every row before returning."""
    if isinstance(source, Path):
        source = MeasurementSource.from_path(source)
    preview, values = _parse(source, settings, preview=False)
    resolved = preview.settings
    metadata = resolved.metadata or MeasurementMetadata()
    if metadata.original_filename is None:
        metadata = replace(metadata, original_filename=source.filename)
    # Use views of the validated double buffers. The domain still validates
    # all arrays and owns immutable copies, without rescanning mixed Python types.
    frequency, magnitude = (np.asarray(column) for column in values[:2])
    phase = np.asarray(values[2]) if len(values) == 3 else None
    measurement: AcousticMeasurement | ImpedanceMeasurement
    try:
        if resolved.measurement_type is MeasurementType.ACOUSTIC:
            measurement = AcousticMeasurement(
                frequency,
                magnitude,
                phase,
                angle_deg=resolved.angle_deg,
                plane=resolved.plane,
                metadata=metadata,
            )
        else:
            measurement = ImpedanceMeasurement(
                frequency, magnitude, phase, metadata=metadata
            )
    except (ValueError, TypeError) as error:
        raise _domain_error(preview, values, error) from error
    return MeasurementImport(source, resolved, measurement)
