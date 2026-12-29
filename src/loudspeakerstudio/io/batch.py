"""Atomic acoustic imports for one driver and one explicitly chosen plane."""

import math
import re
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from decimal import Decimal
from pathlib import Path

from loudspeakerstudio.models import AcousticMeasurement, MeasurementPlane
from loudspeakerstudio.models._numeric import finite_scalar
from loudspeakerstudio.models.measurement_evidence import indexed, physical

from ._mapping import validate_settings
from ._selection import Selection, capture
from ._types import (
    ImportDiagnostic,
    ImportPreview,
    ImportSettings,
    MeasurementImportError,
    MeasurementSource,
    MeasurementType,
)
from .measurements import import_measurement, preview_measurement


def angle_from_filename(filename: str) -> float | None:
    """Keep legacy underscores and accept space suffixes only after driver roles."""
    stem = Path(filename).stem
    role = re.search(
        r"(?:^|[ _-])(?:HT|MT|TT|TMT|BB|Tweeter|Midrange|Woofer|Midwoofer|"
        r"Subwoofer|Hochtöner|Mitteltöner|Tieftöner) +([+-]?[0-9]{1,3})\Z",
        stem,
        re.IGNORECASE,
    )
    if role:
        number = int(role[1])
        return float(number) if abs(number) <= 180 else None
    _, separator, token = stem.rpartition("_")
    if not separator or not re.fullmatch(r"[+-]?[0-9]+", token):
        return None
    # Avoid int's decimal string length limit, including long runs of zeros.
    angle = float(token)
    if not math.isfinite(angle) or Decimal(token) != angle:
        return None
    return angle


@dataclass(frozen=True, slots=True)
class BatchFile:
    """One selected file with its stable original index and angle provenance."""

    _selection: Selection
    settings: ImportSettings
    inferred_angle_deg: float | None
    angle_deg: float | None
    preview: ImportPreview | None
    diagnostics: tuple[ImportDiagnostic, ...]

    @property
    def index(self) -> int:
        return self._selection.index

    @property
    def path(self) -> Path:
        return self._selection.path

    @property
    def source(self) -> MeasurementSource | None:
        return self._selection.source

    @property
    def explicit_angle_deg(self) -> float | None:
        return (
            self.settings.angle_deg
            if isinstance(self.settings, ImportSettings)
            else None
        )


@dataclass(frozen=True, slots=True)
class BatchPreview:
    """Selection order, captured bytes and provisional diagnostics for one plane."""

    plane: MeasurementPlane
    files: tuple[BatchFile, ...]
    existing: tuple[AcousticMeasurement, ...]
    skipped: tuple[Path, ...] = ()
    _discovery_error: ImportDiagnostic | None = None

    @property
    def diagnostics(self) -> tuple[ImportDiagnostic, ...]:
        """Include collection errors even when discovery supplied no files."""
        if self._discovery_error:
            return (self._discovery_error,)
        if not self.files:
            return (
                ImportDiagnostic("empty", "", "Select at least one acoustic file."),
            )
        return tuple(issue for item in self.files for issue in item.diagnostics)

    def review_selection(
        self,
        settings: Mapping[int, ImportSettings],
        *,
        existing: Iterable[AcousticMeasurement],
    ) -> "BatchPreview":
        """Recheck a subset of captured slots with new choices in one pass."""
        if not settings.keys() <= {item.index for item in self.files}:
            raise IndexError("Unknown selection slot")
        if any(type(i) is not int for i in settings):
            raise IndexError("Expected integer selection slots")
        selected = tuple(
            replace(item, settings=settings[item.index])
            for item in self.files
            if item.index in settings
        )
        return _review(replace(self, files=selected, existing=tuple(existing)))

    def with_settings(self, index: int, settings: ImportSettings) -> "BatchPreview":
        """Replace one file's choices. Use replace(file.settings, ...) for edits."""
        self._find(index)
        return _review(
            replace(
                self,
                files=tuple(
                    replace(item, settings=settings) if item.index == index else item
                    for item in self.files
                ),
            )
        )

    def with_angle(self, index: int, angle_deg: float | None) -> "BatchPreview":
        """Assign one angle explicitly, or pass None to restore filename detection."""
        item = self._find(index)
        return self.with_settings(index, replace(item.settings, angle_deg=angle_deg))

    def excluding(self, *indices: int) -> "BatchPreview":
        """Explicitly remove selection slots and recheck all remaining conflicts."""
        for index in indices:
            self._find(index)
        omitted = set(indices)
        return _review(
            replace(
                self,
                files=tuple(item for item in self.files if item.index not in omitted),
            )
        )

    def _find(self, index: int) -> BatchFile:
        if type(index) is int:
            for item in self.files:
                if item.index == index:
                    return item
        raise IndexError(f"No selected file at original index {index}")


class BatchImportError(ValueError):
    """The entire selection failed. The preview retains all available diagnostics."""

    def __init__(self, preview: BatchPreview) -> None:
        self.preview = preview
        self.diagnostics = preview.diagnostics
        super().__init__("\n".join(map(str, self.diagnostics)))


@dataclass(frozen=True, slots=True)
class AngularImport:
    """One fully validated acoustic measurement with its exact input and settings."""

    index: int
    source: MeasurementSource
    settings: ImportSettings
    measurement: AcousticMeasurement


@dataclass(frozen=True, slots=True)
class BatchImport:
    """Only newly accepted measurements, ordered by angle, without simulation claims."""

    plane: MeasurementPlane
    entries: tuple[AngularImport, ...]

    @property
    def measurements(self) -> tuple[AcousticMeasurement, ...]:
        """The acoustic_measurements sequence for a DriverDefinition."""
        return tuple(entry.measurement for entry in self.entries)

    @property
    def angles_deg(self) -> tuple[float, ...]:
        """Actual coverage, without interpolated or mirrored positions."""
        return tuple(_angle(entry.measurement) for entry in self.entries)

    @property
    def has_zero(self) -> bool:
        return 0.0 in self.angles_deg

    @property
    def distances_m(self) -> frozenset[float | None]:
        """Distinct reported distances, including None for missing distances."""
        return frozenset(
            float(m.metadata.distance_m)
            if m.metadata and m.metadata.distance_m is not None
            else None
            for m in self.measurements
        )

    @property
    def references(self) -> frozenset[str | None]:
        """Distinct reference labels. Equal text cannot prove calibration."""
        return frozenset(
            m.metadata.reference if m.metadata else None for m in self.measurements
        )


def _inspect(
    selection: Selection, settings: ImportSettings, plane: MeasurementPlane
) -> BatchFile:
    name = selection.path.name
    errors = [selection.error] if selection.error else []
    inferred = angle_from_filename(name)
    angle = inferred
    sample = None
    # Keep direction choices visible even while the column mapping is invalid.
    if isinstance(settings, ImportSettings):
        settings = settings.explicit
        if isinstance(settings.plane, MeasurementPlane) and settings.plane is not plane:
            errors.append(
                ImportDiagnostic(
                    "plane_conflict",
                    name,
                    f"Resolve the conflict with the selected {plane.value} plane.",
                )
            )
        if settings.angle_deg is not None:
            try:
                angle = finite_scalar("angle_deg", settings.angle_deg)
            except (TypeError, ValueError, OverflowError) as exc:
                angle = None
                errors.append(ImportDiagnostic("configuration", name, str(exc)))
    try:
        validate_settings(name, settings)
        if selection.source is not None:
            # Let the single-file parser identify electrical data before adding
            # any acoustic direction. Do not force a type for generic text.
            sample = preview_measurement(
                selection.source, replace(settings, plane=None, angle_deg=None)
            )
            sample = replace(
                sample,
                settings=replace(
                    sample.settings, plane=settings.plane, angle_deg=settings.angle_deg
                ),
            )
            if sample.diagnostic:
                errors.append(sample.diagnostic)
            if sample.settings.measurement_type is MeasurementType.IMPEDANCE:
                errors.append(
                    ImportDiagnostic(
                        "unsupported_type",
                        name,
                        "Import electrical impedance separately.",
                    )
                )
    except MeasurementImportError as exc:
        errors.append(exc.diagnostic)
    if angle is None and (
        not isinstance(settings, ImportSettings) or settings.angle_deg is None
    ):
        errors.append(
            ImportDiagnostic(
                "unresolved_angle",
                name,
                "Assign a finite angle in degrees for this file.",
            )
        )
    return BatchFile(selection, settings, inferred, angle, sample, tuple(errors))


def _review(batch: BatchPreview) -> BatchPreview:
    """Rebuild from the captured selections, never from paths or prior diagnostics."""
    if not isinstance(batch.plane, MeasurementPlane):
        raise TypeError("Select a horizontal or vertical MeasurementPlane")
    if not all(isinstance(m, AcousticMeasurement) for m in batch.existing):
        raise TypeError("Existing entries must be AcousticMeasurement instances")
    occupied = {
        m.angle_deg
        for m in batch.existing
        if m.plane is batch.plane and m.angle_deg is not None
    }
    files = tuple(_inspect(f._selection, f.settings, batch.plane) for f in batch.files)
    identities = Counter(f._selection.identity for f in files)
    angles = Counter(f.angle_deg for f in files)
    reviewed = []
    for item in files:
        name = item.path.name
        errors = list(item.diagnostics)
        if identities[item._selection.identity] > 1:
            errors.append(
                ImportDiagnostic(
                    "duplicate_source", name, "Select this source only once."
                )
            )
        if item.angle_deg is not None:
            position = f"{batch.plane.value} {item.angle_deg} degrees"
            if angles[item.angle_deg] > 1:
                errors.append(
                    ImportDiagnostic(
                        "duplicate_angle",
                        name,
                        f"Multiple selected files at {position}.",
                    )
                )
            if item.angle_deg in occupied:
                errors.append(
                    ImportDiagnostic(
                        "existing_angle",
                        name,
                        f"An existing measurement occupies {position}.",
                    )
                )
        reviewed.append(replace(item, diagnostics=tuple(errors)))
    return replace(batch, files=tuple(reviewed))


def preview_batch(
    paths: Iterable[Path],
    *,
    plane: MeasurementPlane,
    settings: ImportSettings = ImportSettings(),
    existing: Iterable[AcousticMeasurement] = (),
) -> BatchPreview:
    """Capture an explicit selection in input order. Retain unsupported entries."""
    selections, _ = capture(paths, discover=False)
    return _start(selections, plane, settings, existing)


def preview_directory(
    directory: Path,
    *,
    plane: MeasurementPlane,
    settings: ImportSettings = ImportSettings(),
    existing: Iterable[AcousticMeasurement] = (),
) -> BatchPreview:
    """Capture direct acoustic candidates in case-folded then exact name order."""
    try:
        paths = sorted(directory.iterdir(), key=lambda p: (p.name.casefold(), p.name))
    except (OSError, ValueError) as exc:
        error = ImportDiagnostic(
            "access", directory.name, f"Cannot list directory: {exc}"
        )
        return _review(BatchPreview(plane, (), tuple(existing), _discovery_error=error))
    selections, skipped = capture(paths, discover=True)
    return replace(_start(selections, plane, settings, existing), skipped=skipped)


def _start(
    selections: tuple[Selection, ...],
    plane: MeasurementPlane,
    settings: ImportSettings,
    existing: Iterable[AcousticMeasurement],
) -> BatchPreview:
    files = tuple(BatchFile(s, settings, None, None, None, ()) for s in selections)
    return _review(BatchPreview(plane, files, tuple(existing)))


def import_batch(batch: BatchPreview) -> BatchImport:
    """Validate every captured file and either return all new entries or raise."""
    batch = _review(batch)
    checked = []
    accepted = []
    for item in batch.files:
        errors = list(item.diagnostics)
        if (
            item.source is not None
            and item.preview is not None
            and not item.preview.diagnostic
            and item.preview.settings.measurement_type is MeasurementType.ACOUSTIC
        ):
            settings = replace(item.settings, plane=item.settings.plane or batch.plane)
            try:
                result = import_measurement(
                    item.source, replace(settings, angle_deg=item.angle_deg)
                )
            except MeasurementImportError as exc:
                errors.append(exc.diagnostic)
            else:
                assert isinstance(result.measurement, AcousticMeasurement)
                accepted.append(
                    AngularImport(
                        item.index,
                        item.source,
                        settings._with_detection(result.settings),
                        result.measurement,
                    )
                )
        checked.append(replace(item, diagnostics=tuple(errors)))
    # A five-row preview cannot prove that two different labels describe the
    # same recording. Check every alias against the complete captured data.
    _, disputed = indexed(
        (
            *(m for m in batch.existing if m.plane is batch.plane),
            *(entry.measurement for entry in accepted),
        )
    )
    for i, item in enumerate(checked):
        if (
            item.angle_deg is not None
            and physical(batch.plane, item.angle_deg) in disputed
        ):
            issue = ImportDiagnostic(
                "duplicate_angle",
                item.path.name,
                "Conflicting direction. Check angles and full turns.",
            )
            checked[i] = replace(item, diagnostics=(*item.diagnostics, issue))
    batch = replace(batch, files=tuple(checked))
    if batch.diagnostics:
        raise BatchImportError(batch)
    assert len(accepted) == len(batch.files)
    accepted.sort(key=lambda entry: _angle(entry.measurement))
    return BatchImport(batch.plane, tuple(accepted))


def _angle(measurement: AcousticMeasurement) -> float:
    assert measurement.angle_deg is not None
    return measurement.angle_deg
