# Driver Library storage and data boundaries

Phase 8.1 introduces the [personal collection](../user-guide/driver-library.md).
Access requires no network, server, project or manufacturer data. The interface
provides a storage path and a thumbnail function. Models and file readers have
no Qt dependency. The solver receives the same measured inputs as before.

## Personal store

Resolve `Driver Library/drivers.sqlite3` relative to Qt's
`AppLocalDataLocation` for this user and application. Initialize an empty
database in a transaction on first access. SQLite `user_version` is 2.
Initialize only a blank version-0 database. Reject incompatible versions
and unknown structures. Never rebuild a user's collection automatically.

A version-1 migration reserves a write transaction and uses a separate
read-only connection for SQLite's backup API. The sibling backup name
begins with `drivers.sqlite3.v1-` and ends in `.bak`. Verify its version and
`quick_check` before any schema change. Create the attachment table and bump
the version within the original transaction. Existing rows need no rewrite.
An error aborts the transaction. Preserve a verified backup even after failure.

For recovery close all application instances. Preserve the affected database
and any SQLite sidecar files together in a separate location. Copy a verified
backup to the original database name in a clean directory at the original
location. Keep the backup itself intact. Reopening a version-1 copy performs
the upgrade again. The old application can only read the pre-upgrade version.
Changes made since that backup require a newer backup or portable export.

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
A failure rolls back the transaction. Import verifies the definition graph,
then validates attachments incrementally while appending rows, including
thumbnails. All rows and the final orphan check share a single transaction.
Existing IDs cause a new UUID to be issued for the incoming copy.
Repeated IDs within the same archive are invalid. Matching model names are
allowed. Export uses a read snapshot and the same verified temporary-file
replacement as [project files](project-format.md).

## PDF attachments

The `datasheets` table uses the owning driver UUID as a foreign key with
cascading deletion. Store the original filename, SHA-256 digest and bytes.
Read only the name in the list index. Normal edits retain the existing
attachment without reading its contents. Opening, duplicating and exporting
verify the digest and basic PDF structure. Deletion or replacement shares
the driver's revision check and transaction. A project copy carries the
URL and reference text only. Saving it back appends a different record.

Limit a PDF to 16 MiB. Check the filename, PDF version header, final EOF
marker, cross-reference offset, table or stream and root reference. These
are structural checks. They do not authenticate the document or verify
every page. Some unusual or damaged PDFs can be rejected. Only the user's
Open PDF action sends a temporary local file to the platform viewer. Use
a private directory, digest-based names and up to eight temporary copies.
Clean up on normal teardown. An external viewer retaining an open handle
may delay or prevent removal. No PDF engine or document scripting runs
inside LoudspeakerStudio. The external viewer controls its own behavior.

The browser action accepts explicit HTTP and HTTPS addresses with a host
and no credentials. Keep other historical references as inert text. Never
resolve file paths from a reference. No automatic download is performed.

## Exchange versions 1 and 2

| Extension | Manifest format | Content |
| --- | --- | --- |
| `.lssd` | `LoudspeakerStudio Driver` | Exactly one definition |
| `.lssl` | `LoudspeakerStudio Library` | Entire collection, including an empty one |

Use a stored ZIP with UTF-8 JSON. `manifest.json` contains `format`, integer
`schema` 1 or 2 and `sha256` over `drivers.json`. The latter holds ordered `drivers`
and `measurements` arrays. Drivers use the [schema 6 definition](project-format.md#schema-6).
Zero-based indices address measurement descriptors. These reference original
sample arrays in `samples/N.f64` and optional original files in `sources/N.bin`.
Photo indices address definitions. SHA-256 digests verify member contents.
They provide integrity checks, without establishing authorship. Read only
the expected members, directly from the container. Reject unsupported
versions, compression, unsafe paths, duplicates, unknown fields, unresolved
references, orphan members, invalid numbers and mismatched hashes.

Read version 1 from Phase 8.1. Write version 2 for a PDF or a URL stored
alongside a legacy reference. Otherwise keep version 1. Version 2 adds an
`attachments` array to `drivers.json`. Each object has a unique zero-based
driver `index`, display `name` and `sha256` for `datasheets/N.pdf`. Read
and verify the indexed member without extracting user-supplied paths.
The SQLite payload contains the definition archive without the PDF.

### Capacity and transfer

The store allows 10,000 entries. Every exchange file is subject to the
archive limits of 256 MiB overall, 64 MiB per member, 8 MiB per JSON file,
8,192 members and 4,096 measurement records. Each photograph is limited to
8 MiB, 16 million pixels and 10,000 pixels per edge in the UI. A collection
may exceed one portable archive. A failed export preserves the destination.
Use individual driver exports in that case. Large transfers run synchronously.
Sixteen 16 MiB documents alone fill the entire byte budget before container
overhead, measurements or photos. Keep the existing limit to bound memory
and validation costs. For larger collections a future multipart format
could use independently bounded volumes with one verified inventory and
all-or-nothing import. Its compatibility and recovery policy remain open.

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
The five visible fields cover outer and cutout diameter, mounting depth,
flange thickness and displacement. Preserve legacy `bolt_circle_m`, `holes`
and `hole_m` in definitions and transfers. Exclude them from editing and
comparison. The reference sketch uses fixed proportions and equal axis
scales. Available width determines whether the two views stack. Inputs
only supply the four dimension labels, with a dash for missing values. Never
derive clearances, volume, manufacturing dimensions or CNC paths from it.
The fields support preparing conventional driver data for future cabinet
work. A future model must define its required subset, losses, drive conditions,
excursion convention and treatment of missing data before calculation.
No missing value is derived. Nominal impedance never supplies a complex load.

TSP origin is independent of the three descriptive measurement records.
Each can hold setup, source, dimensions, signed X/Y coordinates, distance,
axis and remarks. The Library edits each record by replacing only its
exposed fields. Retain the stored axis, notes and any legacy impedance
geometry. Show distance for acoustic datasets and expose dimensions and
coordinates only for Custom Baffle. Keep those drafts when switching
setups. Use the front view, top-left origin, positive right and down. A standard baffle label implies no dimensions. These annotations do
not set recording calibration, time reference, phase, level, target distance,
symmetry or diffraction. Comparison overlays common measured directions on
each original frequency grid. It neither aligns reference levels nor fills gaps.

`application.measurement_conditions` describes each plotted pair separately.
Compare source, setup and any declared record reference. For acoustics,
use the selected plane and angle, distance, axis and documented baffle
geometry. Report a conflict between record and dataset distances. Treat
missing custom baffle geometry as incomplete. Ignore acoustic geometry,
microphone axis and distance for impedance. Never infer conditions from
filenames or free-form notes. Known differences take precedence over gaps
and the tooltip lists both. No pair means no warning. Matching descriptions
do not establish scientific equivalence.
