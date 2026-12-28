"""One temporary review of captured sources. ProjectSession owns the commit."""

from dataclasses import astuple, dataclass, replace
from pathlib import Path
from typing import Literal, cast

from loudspeakerstudio.io import (
    BatchImportError,
    BatchPreview,
    ColumnMapping,
    ImportDiagnostic,
    ImportPreview,
    ImportSettings,
    MeasurementImportError,
    MeasurementSource,
    MeasurementType,
    import_batch,
    import_measurement,
    preview_batch,
    preview_directory,
    preview_measurement,
)
from loudspeakerstudio.models import (
    AcousticMeasurement,
    DriverDefinition,
    ImpedanceMeasurement,
    MeasurementMetadata,
    MeasurementOrigin,
)

from .driver_fields import NumericField
from .measurement_target import Group, Measurement, MeasurementTarget
from .measurement_warnings import load_warning, phase_warning

_ANGLE = NumericField("angle_deg", "Angle", "°")
_DISTANCE = NumericField("distance_m", "Distance", "m")
_MAPPING = ("frequency", "magnitude", "phase")


def _columns(choices: dict[str, str]) -> ColumnMapping | None:
    if choices.get("mapping") != "manual":
        return None
    values = [choices.get(key, "").strip() for key in _MAPPING]
    if values[2] == "-":
        values.pop()
    if not all(s.isascii() and s.isdigit() and int(s) > 0 for s in values):
        raise ValueError("Enter column numbers from 1. Use - to omit phase.")
    return ColumnMapping(*(int(s) - 1 for s in values))


def _settings(
    kind: MeasurementType,
    choices: dict[str, str],
    angle: float | None,
    name: str,
    issues: list[ImportDiagnostic],
) -> ImportSettings:
    """Keep independent choices visible while incomplete input blocks import."""
    mapping = None
    try:
        mapping = _columns(choices)
    except ValueError as exc:
        issues.append(ImportDiagnostic("configuration", name, str(exc)))
    header_choice = choices.get("header", "")
    if header_choice not in ("", "yes", "no"):
        issues.append(ImportDiagnostic("configuration", name, "Invalid header choice."))
    header = {"yes": True, "no": False}.get(header_choice)
    meta = MeasurementMetadata(
        reference=choices.get("reference") or None,
        notes=choices.get("notes") or None,
    )
    try:
        meta = replace(meta, distance_m=_DISTANCE.parse(choices.get("distance", "")))
    except ValueError as exc:
        issues.append(ImportDiagnostic("configuration", name, f"Distance: {exc}"))
    return ImportSettings(
        measurement_type=kind,
        angle_deg=angle,
        delimiter=cast(
            Literal["whitespace", "\t", ",", ";"] | None,
            choices.get("delimiter") or None,
        ),
        decimal_separator=cast(
            Literal[".", ","] | None, choices.get("decimal_separator") or None
        ),
        encoding=cast(
            Literal["utf-8", "cp1252", "latin-1"], choices.get("encoding") or "utf-8"
        ),
        columns=mapping,
        header=header,
        metadata=meta,
    )


def _attach(settings: ImportSettings, source: MeasurementSource) -> ImportSettings:
    """Retain the choices needed to repeat detection on the original bytes."""
    explicit = settings.explicit
    assert explicit.metadata is not None and explicit.measurement_type is not None
    choices = {
        "type": explicit.measurement_type.value,
        "encoding": explicit.encoding,
        "delimiter": explicit.delimiter or "auto",
        "decimal_separator": explicit.decimal_separator or "auto",
        "header": "auto" if explicit.header is None else str(explicit.header),
        "columns": "auto"
        if explicit.columns is None
        else str(explicit.columns.indices),
        "angle": "auto" if explicit.angle_deg is None else str(explicit.angle_deg),
    }
    origin = MeasurementOrigin(source.filename, source.content, tuple(choices.items()))
    return replace(explicit, metadata=replace(explicit.metadata, origin=origin))


def _unchanged(old: Measurement | None, new: Measurement) -> bool:
    # Measurement equality is by identity. Compare immutable fields (including
    # the exact sample buffers) only for explicitly confirmed replacements.
    return old is not None and type(old) is type(new) and astuple(old) == astuple(new)


def _parsing(settings: ImportSettings) -> ImportSettings:
    """Descriptive edits cannot resolve an error in the actual samples."""
    return replace(settings, metadata=None, angle_deg=None)


@dataclass(frozen=True)
class ReviewRow:
    """One stable slot, including any diagnostics retained from full validation."""

    index: int
    filename: str
    included: bool
    angle: float | None
    preview: ImportPreview | None
    issues: tuple[ImportDiagnostic, ...]
    conflict: Measurement | None
    replacing: bool


class ImportPlan:
    """Rebuild previews from captured bytes, never from paths or inferred settings."""

    def __init__(
        self,
        target: MeasurementTarget,
        group: Group,
        paths: list[Path],
        *,
        folder: bool = False,
    ) -> None:
        self.target = target
        self.group = group
        self.shared: dict[str, str] = {}
        self.overrides: dict[int, dict[str, str]] = {}
        self.angles: dict[int, str] = {}
        self.excluded: set[int] = set()
        self._replace: dict[int, Measurement] = {}
        self._late: dict[int, tuple[ImportSettings, tuple[ImportDiagnostic, ...]]] = {}
        self._capture: BatchPreview | None = None
        self._batch: BatchPreview | None = None
        self._electrical: MeasurementSource | None = None
        self.skipped: tuple[Path, ...] = ()
        if not paths or (folder and len(paths) != 1):
            raise ValueError("Select files or a single folder.")
        if group is Group.IMPEDANCE:
            if (
                folder
                or len(paths) != 1
                or paths[0].suffix.lower() not in (".zma", ".txt", ".csv")
            ):
                raise ValueError("Select one impedance file (ZMA, TXT or CSV).")
            path = paths[0]
            if not path.is_file():
                raise ValueError(f"Cannot access a regular file at {path}")
            self._electrical = MeasurementSource.from_path(path)
            self.kind = MeasurementType.IMPEDANCE
            self.names = [path.name]
        else:
            plane = group.plane
            if plane is None:
                raise ValueError("Choose Horizontal or Vertical for acoustic files.")
            self.kind = MeasurementType.ACOUSTIC
            if folder:
                self._capture = preview_directory(paths[0], plane=plane)
            else:
                self._capture = preview_batch(paths, plane=plane)
            self.skipped = self._capture.skipped
            self.names = [item.path.name for item in self._capture.files]
            if not self.names:
                raise ValueError(
                    str(self._capture.diagnostics[0])
                    + f" Skipped {len(self.skipped)} entries."
                )
        # Use the original selection, never the number of checked rows.
        self.default_zero = (
            self._capture is not None
            and len(self._capture.files) == 1
            and self._capture.files[0].inferred_angle_deg is None
        )
        self.rows: list[ReviewRow] = []
        self._review()

    def choices(self, index: int) -> dict[str, str]:
        """Resolve only explicit overrides. Never borrow another file's detections."""
        shared = self.shared.copy()
        local = self.overrides.get(index, {})
        if "mapping" in local:
            for field in _MAPPING:
                shared.pop(field, None)
        return shared | local

    def configure(self, index: int | None, **changes: str | None) -> None:
        """None removes an override. The empty string explicitly requests auto/blank."""
        settings = (
            self.shared if index is None else self.overrides.setdefault(index, {})
        )
        for key, value in changes.items():
            if value is None:
                settings.pop(key, None)
            else:
                settings[key] = value
        if settings.get("mapping") != "manual":
            for key in _MAPPING:
                settings.pop(key, None)
        self._review()

    def include(self, index: int, included: bool) -> None:
        if included:
            self.excluded.discard(index)
        else:
            self.excluded.add(index)
            self._replace.pop(index, None)
        self._review()

    def include_all(self, included: bool) -> None:
        """Change inclusion in one review, retaining captured data and edits."""
        if included:
            self.excluded.clear()
        else:
            self.excluded = set(range(len(self.names)))
            self._replace.clear()
        self._review()

    @property
    def eligible_replacements(self) -> dict[int, Measurement]:
        """Only an occupied position may block a bulk replacement candidate."""
        return {
            row.index: row.conflict
            for row in self.rows
            if row.included
            and row.conflict is not None
            and not row.replacing
            and {issue.code for issue in row.issues} == {"existing_angle"}
        }

    def replace_all_conflicts(self) -> None:
        """Authorize only the eligible source/record pairs in this review."""
        self._replace.update(self.eligible_replacements)
        self._review()

    def set_angle(self, index: int, text: str) -> None:
        """Clearing an angle restores suffix detection. Revoke prior consent."""
        if text.strip():
            self.angles[index] = text
        else:
            self.angles.pop(index, None)
        self._replace.pop(index, None)
        self._review()

    def replace_existing(self, index: int, enabled: bool) -> None:
        row = self.rows[index]
        if enabled:
            if row.conflict is None or not row.included:
                raise ValueError("No current conflict to replace.")
            self._replace[index] = row.conflict
        else:
            self._replace.pop(index, None)
        self._review()

    @property
    def ready(self) -> bool:
        return any(r.included for r in self.rows) and not any(
            r.issues for r in self.rows
        )

    def _review(self, *, full: bool = False) -> None:
        self.advice = ""
        definition = self.target.driver.definition
        existing = tuple(definition.acoustic_measurements)
        occupied = {
            m.angle_deg: m
            for m in existing
            if m.plane is self.group.plane and m.angle_deg is not None
        }
        self._settings: dict[int, ImportSettings] = {}
        conflicts: dict[int, Measurement] = {}
        errors: dict[int, list[ImportDiagnostic]] = {}
        previews: dict[int, ImportPreview | None] = {}
        angles: dict[int, float | None] = {}
        replacing: dict[int, Measurement] = {}
        for index, name in enumerate(self.names):
            if index in self.excluded:
                continue
            issues = errors[index] = []
            angle = None
            try:
                angle = _ANGLE.parse(self.angles.get(index, ""))
            except ValueError as exc:
                issues.append(ImportDiagnostic("configuration", name, f"Angle: {exc}"))
            if self._capture is not None:
                item = self._capture.files[index]
                source = item.source
                if self.default_zero and index not in self.angles:
                    angle = 0.0
                angles[index] = (
                    angle
                    if index in self.angles or self.default_zero
                    else item.inferred_angle_deg
                )
                effective = angles[index]
                conflict: Measurement | None = (
                    occupied.get(effective) if effective is not None else None
                )
            else:
                source = self._electrical
                conflict = definition.impedance_measurement
            if conflict is not None:
                conflicts[index] = conflict
                if self._replace.get(index) is conflict:
                    replacing[index] = conflict
            choice = _settings(self.kind, self.choices(index), angle, name, issues)
            self._settings[index] = _attach(choice, source) if source else choice
        self._replace = replacing
        if self._capture is not None:
            self._batch = self._capture.review_selection(
                self._settings,
                existing=(m for m in existing if m not in replacing.values()),
            )
            for file in self._batch.files:
                previews[file.index] = file.preview
                errors[file.index].extend(file.diagnostics)
        elif self._electrical is not None and self._settings:
            try:
                preview = preview_measurement(self._electrical, self._settings[0])
                previews[0] = preview
                if preview.diagnostic:
                    errors[0].append(preview.diagnostic)
            except MeasurementImportError as exc:
                errors[0].append(exc.diagnostic)
            if 0 in conflicts and 0 not in replacing:
                errors[0].append(
                    ImportDiagnostic(
                        "configuration",
                        self.names[0],
                        "Confirm replacement of the existing impedance measurement.",
                    )
                )
        for index, (settings, late) in self._late.items():
            # A full-file alias conflict can be resolved by editing or excluding
            # *another* row. Invalidate those findings on the next review.
            if not full:
                late = tuple(issue for issue in late if issue.code != "duplicate_angle")
            if index in self._settings and _parsing(self._settings[index]) == _parsing(
                settings
            ):
                errors[index].extend(late)
        self.rows = [
            ReviewRow(
                i,
                name,
                i not in self.excluded,
                angles.get(i),
                previews.get(i),
                tuple(errors.get(i, [])),
                conflicts.get(i),
                i in replacing,
            )
            for i, name in enumerate(self.names)
        ]

    def validate(self) -> DriverDefinition:
        """Produce a complete definition or retain per-file errors for correction."""
        # Every edit already rebuilds the review. The full parser still
        # validates the captured bytes and all batch conflicts independently.
        if not self.ready:
            raise ValueError("Resolve the included files before importing.")
        original = self.target.driver.definition
        if self._batch is not None:
            try:
                result = import_batch(self._batch)
            except BatchImportError as exc:
                self._late.clear()
                for file in exc.preview.files:
                    if file.diagnostics:
                        self._late[file.index] = (
                            self._settings[file.index],
                            file.diagnostics,
                        )
                self._review(full=True)
                raise ValueError(
                    "Full validation failed. Review the marked files."
                ) from exc
            warnings = {
                entry.source.filename: warning
                for entry in result.entries
                if (warning := phase_warning(entry.measurement))
            }
            if warnings:
                first = next(iter(warnings))
                self.advice = f"{first} · {warnings[first]}"
                if len(warnings) > 1:
                    self.advice += f" ({len(warnings)} files to review)"
            retained = list(original.acoustic_measurements)
            for entry in result.entries:
                old = self._replace.get(entry.index)
                if old is None:
                    retained.append(entry.measurement)
                elif not _unchanged(old, entry.measurement):
                    assert isinstance(old, AcousticMeasurement)
                    retained[retained.index(old)] = entry.measurement
            return replace(original, acoustic_measurements=retained)
        assert self._electrical is not None
        try:
            measurement = import_measurement(
                self._electrical, self._settings[0]
            ).measurement
        except MeasurementImportError as exc:
            self._late[0] = (self._settings[0], (exc.diagnostic,))
            self._review()
            raise ValueError("Full validation failed. Review the marked file.") from exc
        assert isinstance(measurement, ImpedanceMeasurement)
        self.advice = load_warning(measurement)
        if _unchanged(original.impedance_measurement, measurement):
            return original
        return replace(original, impedance_measurement=measurement)
