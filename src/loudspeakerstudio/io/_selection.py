"""One-time capture for an acoustic file selection."""

import stat
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from ._types import ImportDiagnostic, MeasurementImportError, MeasurementSource

_ACOUSTIC = {".frd", ".txt", ".csv"}


@dataclass(frozen=True, slots=True)
class Selection:
    """An original selection slot, including failed attempts."""

    index: int
    path: Path
    identity: tuple[int, int] | Path
    source: MeasurementSource | None
    error: ImportDiagnostic | None


def capture(
    paths: Iterable[Path], *, discover: bool
) -> tuple[tuple[Selection, ...], tuple[Path, ...]]:
    """Skip unrelated directory entries, but retain every explicit selection."""
    files: list[Selection] = []
    skipped: list[Path] = []
    contents: dict[tuple[int, int] | Path, bytes] = {}
    for path in paths:
        identity: tuple[int, int] | Path = path
        source = None
        error = None
        if path.suffix.lower() not in _ACOUSTIC:
            if discover:
                skipped.append(path)
                continue
            error = ImportDiagnostic(
                "unsupported_type",
                path.name,
                "Select acoustic FRD, TXT or CSV files. Import impedance separately.",
            )
        else:
            try:
                info = path.stat()
                if not stat.S_ISREG(info.st_mode):
                    if discover:
                        skipped.append(path)
                        continue
                    raise ValueError("Select a regular measurement file")
                # Aliases of one file share bytes, while distinct files with the
                # same name or identical samples remain independent selections.
                if info.st_ino:
                    identity = (info.st_dev, info.st_ino)
                if identity in contents:
                    source = MeasurementSource(path.name, contents[identity])
                else:
                    source = MeasurementSource.from_path(path)
                    contents[identity] = source.content
            except MeasurementImportError as exc:
                error = exc.diagnostic
            except (OSError, ValueError) as exc:
                error = ImportDiagnostic(
                    "access", path.name, f"Cannot access file: {exc}"
                )
        files.append(Selection(len(files), path, identity, source, error))
    return tuple(files), tuple(skipped)
