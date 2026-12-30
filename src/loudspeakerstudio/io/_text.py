"""Strict decoding, physical lines and delimited measurement rows."""

import csv
import re
from collections.abc import Iterator
from io import StringIO
from itertools import chain
from pathlib import Path

from ._mapping import (
    check_comment,
    is_declaration,
    is_header,
    is_zma_response_pair,
    parse_comment,
)
from ._types import (
    Delimiter,
    ImportSettings,
    MeasurementImportError,
    MeasurementSource,
    SourceRow,
)

_SPACES = re.compile(" +")
_PREFIX = re.compile(
    r"(?i)^(data|columns?|units?|(?:measurement +)?type|quantity)\s*[:=]\s*"
)


_DATS = re.compile(
    r"\*+\s*This data was exported from the Dayton Audio Test System:\s*DATS", re.I
)
_PARAMETER = re.compile(
    r"(?:D|Re|Fs|Zm|BL|Qms|Qes|Qts|Vas|L10k|n0|dBSPL|Ms|Cms)"
    r"[ \t]+[+-]?(?:[0-9]+(?:[.,][0-9]*)?|[.,][0-9]+)(?:[eE][+-]?[0-9]+)?"
    r"(?:[ \t]+\[[^]\r\n]+\])?",
    re.I,
)


def _dats_header(
    filename: str, lines: Iterator[tuple[int, str]], line: int
) -> SourceRow:
    """Consume only the known metadata grammar. Never transfer driver parameters."""
    for line, raw in lines:
        text = raw.strip()
        if not text or text.startswith("*") or _PARAMETER.fullmatch(text):
            continue
        if text.lower().split() == ["freq", "impedance", "phase"]:
            # The native signature defines the units. The table has its own delimiter.
            return SourceRow(line, ("Freq[Hz]", "Impedance[Ohm]", "Phase[Deg]"))
        break
    raise MeasurementImportError(
        "format",
        filename,
        "Invalid DATS parameter or missing 'Freq Impedance Phase' header. "
        "Export the complete impedance table again.",
        line,
    )


def _lines(
    source: MeasurementSource, settings: ImportSettings, declarations: dict[str, str]
) -> Iterator[tuple[int, str | SourceRow]]:
    """Decode strictly and retain original line numbers, including blank lines."""
    encoding = "utf-8-sig" if settings.encoding == "utf-8" else settings.encoding
    try:
        text = source.content.decode(encoding)
    except UnicodeDecodeError as error:
        line = source.content.count(b"\n", 0, error.start) + 1
        raise MeasurementImportError(
            "encoding",
            source.filename,
            f"Invalid {settings.encoding} at byte {error.start + 1}. Check encoding.",
            line,
        ) from error
    lines = enumerate(StringIO(text, newline=None), 1)
    first = True
    for number, raw in lines:
        value = raw.rstrip("\n")
        stripped = value.lstrip()
        if not stripped:
            if "\t" in value:
                raise MeasurementImportError(
                    "structure",
                    source.filename,
                    "Empty tab-separated fields",
                    number,
                )
            continue
        if first and _DATS.fullmatch(stripped.strip()):
            header = _dats_header(source.filename, lines, number)
            if settings.header is False:
                raise MeasurementImportError(
                    "format",
                    source.filename,
                    "DATS has a column header. Enable automatic header detection.",
                    header.line,
                )
            yield header.line, header
            first = False
            continue
        first = False
        if stripped.startswith(("*", "#", "//")):
            # A marked header may use a different separator from its data.
            labels = stripped.lstrip("*#/ \t").strip()
            prefix = _PREFIX.match(labels)
            if prefix:
                labels = labels[prefix.end() :]
            if not labels:
                continue
            if parse_comment(source.filename, settings, labels, number, declarations):
                continue
            delimiter = detect_delimiter(labels)
            row = split_row(source.filename, number, labels, delimiter, first=True)
            if is_declaration(row, delimited=delimiter != "whitespace"):
                if (
                    prefix
                    and prefix[1].lower() == "data"
                    and Path(source.filename).suffix.lower() == ".zma"
                    and is_zma_response_pair(row)
                ):
                    # Some ZMA exports list only the dependent quantities.
                    # Require the conventional leading frequency and exactly
                    # three fields throughout, using the normal header checks.
                    row = SourceRow(number, ("Hz", *row.fields))
                yield number, row
            else:
                check_comment(
                    source.filename,
                    settings,
                    row,
                    labels,
                    declaration=prefix is not None and prefix[1].lower() != "data",
                )
            continue
        yield number, value


def detect_delimiter(value: str) -> Delimiter:
    """Prefer explicit separators. Embedded commas may belong to space fields."""
    if "\t" in value:
        return "\t"
    if ";" in value:
        return ";"
    if "," in value:
        if len(value.split()) == 1 or re.search(r",\s|\s,|[\"']", value):
            return ","
        if re.search(r"[a-zA-Z)\]°Ω],|,[a-zA-Z(\[|°Ω]", value):
            return ","
    return "whitespace"


def split_row(
    filename: str, line: int, value: str, delimiter: Delimiter, *, first: bool
) -> SourceRow:
    """Preserve empty delimited fields. Only spaces collapse in whitespace mode."""
    if delimiter == "whitespace":
        if "\t" in value:
            raise MeasurementImportError(
                "structure", filename, "Unexpected tab. Check delimiter.", line
            )
        if first and re.match(r"[a-zA-ZΩ°|μµ(\[]", value.lstrip()):
            # Attach bracketed units to their names only on a potential label row.
            value = re.sub(r"(?<=[a-zA-Z|]) +(?=[(\[])", "", value)
            value = re.sub(
                r"\([^()]*\)|\[[^\[\]]*\]", lambda m: m[0].replace(" ", ""), value
            )
            value = re.sub(r"(?i)db +spl\b", "dBSPL", value)
        trimmed = value.strip(" ")
        fields = tuple(
            _SPACES.split(trimmed) if "  " in trimmed else trimmed.split(" ")
        )
    elif (
        value
        and '"' not in value
        and "\r" not in value
        and "\n" not in value
        and len(value) <= csv.field_size_limit()
    ):
        # No quoting or embedded record boundary. A whole-row bound
        # guarantees the CSV field limit even for a single field.
        fields = tuple(map(str.strip, value.split(delimiter)))
    else:
        try:
            fields = tuple(
                field.strip()
                for field in next(
                    csv.reader(
                        [value], delimiter=delimiter, skipinitialspace=True, strict=True
                    )
                )
            )
        except csv.Error as error:
            raise MeasurementImportError(
                "structure", filename, f"Invalid delimited row: {error}", line
            ) from error
    return SourceRow(line, fields)


def _data_rows(
    filename: str, records: Iterator[tuple[int, str | SourceRow]], delimiter: Delimiter
) -> Iterator[SourceRow]:
    for line, text in records:
        if isinstance(text, SourceRow):
            raise MeasurementImportError(
                "structure", filename, "Unexpected additional column header", line
            )
        yield split_row(filename, line, text, delimiter, first=False)


def table(
    source: MeasurementSource,
    settings: ImportSettings,
    declarations: dict[str, str] | None = None,
) -> tuple[Delimiter, SourceRow | None, Iterator[SourceRow]]:
    """Identify a single optional header and stream the remaining data rows."""
    filename = source.filename
    records = _lines(source, settings, declarations if declarations is not None else {})
    first = next(records, None)
    header = None
    if first and isinstance(first[1], SourceRow):
        header = first[1]
        first = next(records, None)
    if first is None:
        raise MeasurementImportError(
            "format",
            filename,
            "No measurement rows. Export the complete table.",
            header.line if header else None,
        )
    if isinstance(first[1], SourceRow):
        raise MeasurementImportError(
            "structure", filename, "Multiple column declarations", first[0]
        )
    delimiter = settings.delimiter or detect_delimiter(first[1])
    if delimiter == settings.decimal_separator == ",":
        raise MeasurementImportError(
            "format",
            filename,
            "Comma cannot be both delimiter and decimal separator",
            first[0],
        )
    initial = split_row(
        filename,
        first[0],
        first[1],
        delimiter,
        first=header is None and settings.header is not False,
    )
    rest = _data_rows(filename, records, delimiter)
    if header is None and is_header(initial, settings):
        return delimiter, initial, rest
    return delimiter, header, chain((initial,), rest)
