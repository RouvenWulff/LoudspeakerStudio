# Driver Library storage and data boundaries

Phase 8.1 introduces the [personal collection](../user-guide/driver-library.md).
Access requires no network, server, project or manufacturer data. The interface
provides a storage path and a thumbnail function. Models and file readers have
no Qt dependency. The solver receives the same measured inputs as before.

## Personal store

Resolve `Driver Library/drivers.sqlite3` relative to Qt's
`AppLocalDataLocation` for this user and application. Initialize an empty
database in a transaction on first access. SQLite `user_version` is 1.
Only a blank version-0 database can be initialized. Reject unknown versions,
damaged files and unexpected existing version-0 objects. A future upgrade
requires a version-specific migration. Never rebuild a user's collection
automatically. If opening fails, preserve the original and restore a known
backup with the application closed.

Each `drivers` row stores a UUID primary key, revision, manufacturer, model,
classification, nominal impedance, optional raster thumbnail and a complete
single-driver archive in `payload`. The index supplies search, sorting and
filters. Loading a record verifies the payload and its identity. Built-in
classification assets are shared. The delegate caches up to 128 icons made
from those assets or 96-pixel thumbnails. A selected draft can preview its
own image. Selecting a file verifies its raster format and dimensions with
Qt. Only the first frame is displayed. The original bytes travel with the
driver. Installed Qt codecs determine which raster formats can be displayed.

Writes acquire a short SQLite transaction with `BEGIN IMMEDIATE`. Updates
and deletes match both UUID and revision. A stale record must be reloaded.
A failure rolls back the transaction. Import reads and checks the archive
first, then appends all rows in a single transaction, including thumbnail
creation. Existing IDs cause a new UUID to be issued for the incoming copy.
Repeated IDs within the same archive are invalid. Matching model names are
allowed. Export uses a read snapshot and the same verified temporary-file
replacement as [project files](project-format.md).

## Exchange version 1

| Extension | Manifest format | Content |
| --- | --- | --- |
| `.lssd` | `LoudspeakerStudio Driver` | Exactly one definition |
| `.lssl` | `LoudspeakerStudio Library` | Entire collection, including an empty one |

Use a stored ZIP with UTF-8 JSON. `manifest.json` contains `format`, integer
`schema` 1 and `sha256` over `drivers.json`. The latter holds ordered `drivers`
and `measurements` arrays. Drivers use the [schema 6 definition](project-format.md#schema-6).
Zero-based indices address measurement descriptors. These reference original
sample arrays in `samples/N.f64` and optional original files in `sources/N.bin`.
Photo indices address definitions. SHA-256 digests verify member contents.
They provide integrity checks, without establishing authorship. Read only
the expected members, directly from the container. Reject unsupported
versions, compression, unsafe paths, duplicates, unknown fields, unresolved
references, orphan members, invalid numbers and mismatched hashes.

The store allows 10,000 entries. Every exchange file is subject to the
archive limits of 256 MiB overall, 64 MiB per member, 8 MiB per JSON file,
8,192 members and 4,096 measurement records. Each photograph is limited to
8 MiB, 16 million pixels and 10,000 pixels per edge in the UI. A collection
may exceed one portable archive. A failed export preserves the destination.
Use individual driver exports in that case. Large transfers run synchronously.

## Scientific boundaries

Keep all thirteen [manual parameters](architecture.md#manual-thiele-small-data)
optional. Store SI values and use the same decimal conversions as Drivers.
Power ratings in watts and one-way Xmax in metres have independent meanings.
Xmax lives only in the existing TSP record. Xmech and power ratings have no
automatic peak, RMS, thermal, duration or distortion conversion. Use source
remarks to document conventions. A Qts above Qms or Qes, Xmax above Xmech
or peak power below rated power prompts review. Rounding and differing test
conditions can explain a discrepancy. No warning rewrites a value.

Dimensions in metres and displacement in cubic metres are optional.
The fields support preparing conventional driver data for future cabinet
work. A future model must define its required subset, losses, drive conditions,
excursion convention and treatment of missing data before calculation.
No missing value is derived. Nominal impedance never supplies a complex load.

TSP origin is independent of the three descriptive measurement records.
Each can hold setup, source, dimensions, signed X/Y coordinates, distance,
axis and remarks. Use the front view, top-left origin, positive right and
down. A standard baffle label implies no dimensions. These annotations do
not set recording calibration, time reference, phase, level, target distance,
symmetry or diffraction. Comparison overlays common measured directions on
each original frequency grid. It neither aligns reference levels nor fills gaps.
