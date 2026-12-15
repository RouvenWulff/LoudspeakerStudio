"""Public values at the single-file measurement import boundary."""

from dataclasses import dataclass, field, replace
from enum import Enum
from pathlib import Path
from typing import Literal

from loudspeakerstudio.models import (
    AcousticMeasurement,
    ImpedanceMeasurement,
    MeasurementMetadata,
    MeasurementPlane,
)

type Delimiter = Literal["whitespace", "\t", ",", ";"]
type DecimalSeparator = Literal[".", ","]
type ErrorCode = Literal[
    "access",
    "encoding",
    "configuration",
    "format",
    "columns",
    "structure",
    "number",
    "domain",
    "empty",
    "unsupported_type",
    "unresolved_angle",
    "duplicate_angle",
    "existing_angle",
    "duplicate_source",
    "plane_conflict",
]


class MeasurementType(Enum):
    """The physical quantity in the magnitude column."""

    ACOUSTIC = "acoustic"
    IMPEDANCE = "impedance"


@dataclass(frozen=True, slots=True)
class ImportDiagnostic:
    """One import problem. Physical lines and field positions start at one."""

    code: ErrorCode
    filename: str
    message: str
    line: int | None = None
    column: int | None = None
    token: str | None = None

    def __str__(self) -> str:
        location = self.filename
        if self.line is not None:
            location += f":{self.line}"
        if self.column is not None:
            location += f":{self.column}"
        detail = "" if self.token is None else f" ({self.token[:80]!r})"
        return f"{location}: {self.message}{detail}"


class MeasurementImportError(ValueError):
    """A failed import with a structured diagnostic and no partial measurement."""

    def __init__(
        self,
        code: ErrorCode,
        filename: str,
        message: str,
        line: int | None = None,
        column: int | None = None,
        token: str | None = None,
    ) -> None:
        self.diagnostic = ImportDiagnostic(code, filename, message, line, column, token)
        super().__init__(str(self.diagnostic))


@dataclass(frozen=True, slots=True)
class MeasurementSource:
    """Immutable original file content, reusable after a preview or file change."""

    filename: str
    content: bytes = field(repr=False)

    def __post_init__(self) -> None:
        if not isinstance(self.filename, str) or not self.filename:
            raise ValueError("filename must be a nonempty string")
        if not isinstance(self.content, bytes):
            raise TypeError("content must be immutable bytes")

    @classmethod
    def from_path(cls, path: Path) -> "MeasurementSource":
        """Read a single file as bytes without retaining its directory."""
        try:
            content = path.read_bytes()
        except (OSError, ValueError) as error:
            raise MeasurementImportError(
                "access", path.name, f"Cannot read file: {error}"
            ) from error
        return cls(path.name, content)


@dataclass(frozen=True, slots=True)
class ColumnMapping:
    """Zero-based selection, never a unit override. None excludes phase."""

    frequency: int
    magnitude: int
    phase: int | None = None

    @property
    def indices(self) -> tuple[int, ...]:
        """Selected columns in domain constructor order."""
        pair = (self.frequency, self.magnitude)
        return pair if self.phase is None else (*pair, self.phase)


@dataclass(frozen=True, slots=True)
class ImportSettings:
    """Import choices with provisional values kept separate from confirmations.

    Construct with explicit choices only. After preview, use
    replace(settings.explicit, delimiter=...) to confirm just the delimiter.
    """

    measurement_type: MeasurementType | None = None
    columns: ColumnMapping | None = None
    delimiter: Delimiter | None = None
    decimal_separator: DecimalSeparator | None = None
    header: bool | None = None
    encoding: Literal["utf-8", "cp1252", "latin-1"] = "utf-8"
    metadata: MeasurementMetadata | None = None
    angle_deg: float | None = None
    plane: MeasurementPlane | None = None
    _detected: tuple[tuple[str, object], ...] = field(
        default=(), repr=False, kw_only=True
    )

    @property
    def inferred(self) -> frozenset[str]:
        """Names still set to their original, automatically detected values."""
        unchanged = set()
        for name, value in self._detected:
            current = getattr(self, name)
            # False compares equal to 0 in Python, even inside a dataclass.
            # Keep ill-typed replacements visible to configuration validation.
            if type(current) is not type(value):
                continue
            if isinstance(current, ColumnMapping) and any(
                type(index) is not int for index in current.indices
            ):
                continue
            if current == value:
                unchanged.add(name)
        return frozenset(unchanged)

    @property
    def explicit(self) -> "ImportSettings":
        """Keep caller choices and request fresh detection for inferred fields."""
        if not self._detected:
            return self
        inferred = self.inferred
        return replace(
            self,
            measurement_type=None
            if "measurement_type" in inferred
            else self.measurement_type,
            columns=None if "columns" in inferred else self.columns,
            delimiter=None if "delimiter" in inferred else self.delimiter,
            decimal_separator=None
            if "decimal_separator" in inferred
            else self.decimal_separator,
            header=None if "header" in inferred else self.header,
            angle_deg=None if "angle_deg" in inferred else self.angle_deg,
            _detected=(),
        )

    def _with_detection(self, resolved: "ImportSettings") -> "ImportSettings":
        """Record inferred values so changing one field cannot confirm others."""
        names = (
            "measurement_type",
            "columns",
            "delimiter",
            "decimal_separator",
            "header",
            "angle_deg",
        )
        detected = tuple(
            (name, getattr(resolved, name))
            for name in names
            if getattr(self, name) is None and getattr(resolved, name) is not None
        )
        return replace(resolved, _detected=detected)


@dataclass(frozen=True, slots=True)
class SourceRow:
    """Physical line number and fields before numerical conversion."""

    line: int
    fields: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ImportPreview:
    """Up to five rows. Reusing settings leaves inferred choices unconfirmed."""

    source: MeasurementSource
    settings: ImportSettings
    header: SourceRow | None
    column_count: int
    rows: tuple[SourceRow, ...]
    diagnostic: ImportDiagnostic | None

    @property
    def candidate_columns(self) -> ColumnMapping | None:
        """Show a conventional layout for review without authorizing its use."""
        if self.settings.columns is not None:
            return self.settings.columns
        if self.header is None and self.column_count in (2, 3):
            return ColumnMapping(0, 1, 2 if self.column_count == 3 else None)
        return None


@dataclass(frozen=True, slots=True)
class MeasurementImport:
    """Complete validated measurement, resolved interpretation and source bytes."""

    source: MeasurementSource
    settings: ImportSettings
    measurement: AcousticMeasurement | ImpedanceMeasurement
