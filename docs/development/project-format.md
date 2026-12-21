# LoudspeakerStudio project files

The desktop uses the Qt-independent file API through
`ProjectSession.save` and `ProjectSession.open_project`. The session passes
its measurement reference state on every save. Explicit saves include the
current active version UUID. Opening uses this saved selection. Viewing
another version neither dirties a clean project nor clears pending edits.
File association, recent paths, current workspace, global preferences and
calculation caches remain outside the project file.
This separation also applies to the [diagram layout and type
preferences](../internal/product-requirements.md#diagram-configuration). They are
local preferences and add no fields to the project. The global E-series
preference, Component Properties height and all splitter proportions likewise
stay outside the archive. They apply across projects and versions. Angular
and phase curve visibility is local to the current workspace session.

All placement, orientation, route vertices, junctions and free ends remain
version content. Viewing preferences are local to the computer. QSettings
keys under `schematic/views/<project UUID>/<version UUID>` store logical
the exact logical pixel offsets and zoom. Earlier scene-coordinate
records remain readable. The offset form avoids a division and subsequent
multiplication by a non-integral zoom on every restore. Copies with the same identifiers
share a view on that computer. Moving the file to another computer need
not carry this preference. In its absence, including for older projects,
use normal zoom and the initial top-left bounds with clearance for legacy
geometry. No layout is translated.

## Application interface

```python
from pathlib import Path

from loudspeakerstudio.application.project_files import load_project, save_project
from loudspeakerstudio.models import Project

path = Path("example.lss")
save_project(path, Project(name="Example"))
project, workspace = load_project(path)
save_project(path, project.rename("Revision"), workspace)
```

Pass a destination `Path` including the `.lss` extension. Functions use the
path as supplied. Always supply the corresponding `WorkspaceSimulation`
when saving a design with declarations or confirmations. Omitting it means
there is no reference state to store. The owner UUID must match. A new
workspace acquires its owner on first refresh. Load returns a fresh immutable
project and a fresh workspace bound to it. Call `workspace.refresh(project)`
to calculate when needed. Loading performs no simulation and does not
replace a running session.

Catch `PersistenceError` from `loudspeakerstudio.application.project_files`.
Its `code` distinguishes filesystem errors (`io`, `cleanup`), invalid containers
(`archive`, `missing`, `corrupt`, `integrity`, `limit`), incompatible formats
(`format`, `schema`) and invalid content (`json`, `invalid_data`, `reference`,
`samples`, `serialization`). The message describes the failure and `entry`
identifies an archive member where available. Keep the existing session
until the entire load succeeds.

## Schema 6

The writer selects schema 6 only when a definition has non-default
[extended specifications](driver-library.md#scientific-boundaries). Each
definition then carries a `specifications` object with nominal impedance,
ratings, Xmech, mechanical dimensions and displacement, TSP origin, datasheet,
remarks, independent horizontal, vertical and impedance details and a nullable
`photo` digest. Photo bytes use the zero-based definition index. Xmax stays
in `thiele_small`. Personal notes remain on the definition. No library
database, thumbnail, revision or image path is required.

The reader accepts schemas 1 through 6. Earlier definitions receive empty
specifications in memory. Without extended values, the writer still chooses
3, 4 or 5 under the rules below. The published Alpha 4 reader rejects 6.
When the desktop would replace a schema 1–5 file with schema 6, it offers
**Save As…** by default, **Upgrade and Save** or **Cancel**. Choosing another
existing legacy destination goes through the same check. Opening a file
does not write it. A new destination, an existing schema 6 file or a save
that remains compatible needs no upgrade prompt. This is a desktop save
policy. The lower-level file API has no dialog.

A reference or a single URL uses `datasheet`. If a separate URL accompanies
legacy text, the optional `datasheet_url` field preserves both in schema 6.
The earlier local 8.1 reader can reject that additional field. Keep a separate
copy for testing in that build. The current reader accepts both representations.
The [Library's PDF](driver-library.md#pdf-attachments) never enters a project.
An attachment alone cannot change the project's schema.

## Schema 5

Without extended data, the writer selects 5 when any driver has a horizontal policy.
Its optional driver field `horizontal_symmetry` is exactly `Automatic`,
`Enabled` or `Disabled`. It belongs to the project driver, even when two
assignments share a definition. All measurement descriptors, digests and
original arrays keep their existing encoding. Derived directions are
recomputed, including after recovery. No older reader can safely discard
this decision. Use Save As to preserve a copy for older builds.

Absence means legacy system processing, including in mixed archives.
Schemas 1–4 never contain this field. Merely opening and saving them does
not introduce an individual policy. The first horizontal import into an
empty legacy series starts Automatic. A deliberate selection persists
through removal and reimport. See [policy and scope](../user-guide/measurement-import.md#horizontal-symmetry).

## Schema 4

A passive component may carry a `state` string. **Active** is the
default when omitted. The writer emits **Bypassed** or **Open Circuit**
only for those states, and selects schema 4 when any version needs one
and no driver requires schema 5 or 6.
The reader rejects unknown states and state fields on sources or drivers.
Schemas 1–3 have no state field. They migrate to Active in memory without
editing the original file. The writer uses schema 3 when every passive
is Active and no driver requires schema 5 or 6. Older readers reject schema 4, preventing silent loss of
electrical changes. All existing graph, measurement, polarity and
reference records keep their encoding. History, comparisons and temporary
references never enter the archive or [local recovery](../user-guide/crossover-comparison.md#automatic-local-recovery).

## Schema 3

The format version is independent of the application release. A file is
a single uncompressed ZIP with ASCII member names, no archive comment,
encryption, ZIP64 or extra fields. JSON is UTF-8. Apart from the schema 4, 5 and 6 extensions, all fields are
required, including nullable fields. Use JSON null for missing values.
Use ordinary UUID strings and the documented enum values. Unknown fields,
duplicate JSON keys, invalid references, non-finite numbers and unsupported
versions are errors.

| Member | Contents |
| --- | --- |
| `manifest.json` | `format` = `LoudspeakerStudio`, integer `schema` = 3, 4, 5 or 6, `project_sha256` and `references_sha256` |
| `project.json` | Project graph and ordered measurement descriptors |
| `references.json` | Project digest, recording declarations and confirmed assumptions |
| `samples/N.f64` | One planar numerical payload for measurement index N |
| `sources/N.bin` | Exact imported bytes if measurement N has an origin |
| `photos/N.bin` | Original photograph for definition N in schema 6, if present |

Digests are lowercase SHA-256 hex over member bytes. The manifest checks
both JSON payloads. Each measurement descriptor checks its sample data
and any embedded source. The reference document also carries the digest
of the complete project JSON, including those payload hashes, to prevent
accidental reuse with another snapshot. CRC and digests detect corruption.
They do not authenticate authors or prevent deliberate rewriting.

### Version-local drawings and backward compatibility

The reader also accepts schema 1 with its original
fields and schema 2 with a required `layout` field on each version.
Schema 3 keeps that layout and requires one additional field on every
driver element. Its `polarity` is `normal`, `inverted` or null. A null
value inherits the version's setting for the assigned project driver,
defaulting to normal. Schema 1 and 2 omit this field and use inheritance.
Their per-driver table alone cannot represent opposite polarities for
two symbols using one recording. Saving writes the new schema, while
opening alone leaves the original bytes intact. The same project digest
covers the drawing and symbol polarity. Measurement storage is unchanged.

R, L and C already include `tolerance_percent` and `adjustment_mode`.
Preserve the latter for compatibility. Stepping uses the application
preference. Null tolerance and null DCR/ESR retain their unspecified
meaning. Explicit zero persists independently in each field.

A schema 1 version has no layout. Treat it as null without inserting
components, Ground, junctions or wires. The same rule applies to explicit
null in schemas 2–6. Show an unrouted inventory in stored order, with component
index i at grid position (9 × ((i mod 3) − 1), 7 × floor(i / 3)) and
rotation zero. This fallback never changes the circuit or dirty flag.
Saving preserves null until a real layout is supplied. Older releases
that support only schemas 1 or 2 cannot read schema 3. Use Save As to
retain the original file for those releases.

A non-null layout has four arrays, each limited to 8,192 entries. The
existing JSON and archive limits also apply.

- `parts` and `grounds` contain `owner`, `position` and `rotation`.
  Owners identify each circuit component exactly once or a distinct
  Ground instance. All Grounds resolve the enclosing version's `ground`.
- `junctions` contain `owner`, `position` and an existing electrical
  `node` UUID. Graphical owner and route UUIDs are unique within a version.
- `routes` contain `id`, `start`, `end` and `bends` (up to 8,192 points).
  Endpoints store `owner` and `role` (`positive`, `negative`, `ground` or
  `junction`). Resolve positions from the owners. Both endpoints must
  already share a non-null electrical node. Each segment must be orthogonal
  and nonzero. No geometric crossing implies connectivity.
- Positions and bends are [x, y] integer grid pairs bounded to ±90,000
  per coordinate. Rotation is clockwise in integer degrees (0, 90, 180,
  270). See [schematic conventions](architecture.md#schematic-geometry-and-rendering).

The compact 15-unit grid changes only the mapping to the screen. Existing
integer positions, bends, rotations and IDs are unchanged. Earlier schema 2
source-to-Ground routes remain valid. Fresh designs use separate placements
at a shared terminal position with an explicit electrical reference and
no zero-length route. Neither representation requires a schema change.

[Editor transactions](../user-guide/schematic-editor.md) retain the drawing fields
introduced in schema 2. A branch splits a route at an explicit junction. A series insertion
removes the span between the pins. Zero, one or two routes can remain
depending on whether either pin reaches a route endpoint. Direct contacts
at the boundaries need no zero-length route. Electrical
membership is stored on the components and junctions. No geometric inference
is needed on load. Directly touching terminals keep distinct owners and
store the same non-null node and coincident anchor positions. A single
leg at a junction without a pin represents a persistent open wire end.
A free wire uses two such endpoints on the same declared node. An
unattached wire network has no component membership or implicit ground.
The existing route ID, bends and anchor IDs survive save and reopen.
Joining ends can replace two routes with one bent route. A branch dot
is a display decision based on local connections, never a stored flag.
A cut with ambiguous unrouted membership is rejected. Movement mode,
marquees, wiring previews, provisional cuts and pending bends stay in the view.
A first edit of an older unrouted design materializes its displayed
inventory without synthesizing wires or adding a source. Pending tools,
previews, selection, unfinished drags and navigation stay outside the file.
Moving a directly attached Ground separately preserves the reference node.

### Graph and measurements

`project.json` holds `id`, `name`, `notes`, `drivers`, `definitions`,
`measurements`, `versions`, `active` and `next_number`. All table indices
are zero-based and local to this snapshot. Only domain UUIDs are durable
identifiers. The [schema mapping](../../src/loudspeakerstudio/persistence/_project.py)
lists the exact permitted scalar fields and component tags.

- Each driver has an ID, name, definition index and settings for level,
  time offset and optional target distance. A definition stores its UUID,
  manufacturer, model, classification, notes, optional Thiele-Small values,
  ordered acoustic indices and optional impedance index. References to one
  definition share one restored object. Independently edited definitions
  may have the same historical UUID and still require separate rows.
- A version stores its UUID, assigned number, name, node IDs, ground,
  ordered components and explicit driver polarities. There is currently
  no separate version description field. Preserve numbering gaps and the
  next automatic number. Resolve ground, nodes and component IDs locally
  within each version. Preserve open terminals, unassigned drivers and
  incomplete circuits. Component tags distinguish resistor, capacitor,
  inductor, source and driver. Values use domain units including RMS volts,
  degrees and SI component values. Unset losses remain distinct from zero.
- Each original measurement object gets one row, even across definitions.
  Distinct recordings with identical bytes remain separate. The row gives
  `kind`, `dtype` = `<f8`, positive `count`, `channels`, `sha256` and
  nullable `metadata`. Acoustic rows also have nullable `plane` and
  `angle_deg`. Metadata preserves original filename, distance, reference
  text, notes and optional origin with filename, ordered interpretation
  pairs and source digest. Only decisions retained by the import model are
  available. Dialog drafts and discarded files are outside the project.
- A channel contains exactly `count` consecutive little-endian IEEE 754
  binary64 values. The first is frequency in Hz, the second is dB SPL or
  ohms, and an optional third holds measured degrees. Two channels mean
  absent phase. Three include measured zeros and any original wraps.
  The loader checks type, shape, exact byte length and finiteness. Domain
  constructors check frequency ordering, positivity and graph invariants
  and rebuild read-only data. No reimport, external file access, smoothing,
  interpolation, angle conversion or recalibration is involved.

### References and exclusions

`declarations` maps acoustic recording indices to calibration, RMS voltage,
phase representation and the relative level policy. `confirmed` lists the
exact acoustic indices covered by a legacy compatibility confirmation
for excitation, level, timing and, where required, the short-arc assumption.
It is separate from known metadata. Replacing a recording, even with an
identical copy, excludes the new object from that set. Changing a
declaration via `workspace.declare` revokes the affected confirmation.
These records round-trip independently of ordinary relative simulation.
Automatic compatibility assumptions never create stored confirmations.

`decisions` stores distinct-radiator and reduced-range permissions by
version UUID and direction (plane and angle or null). On save only exact
matches to the effective nominal circuit, assignments, recordings and loads survive.
The scope excludes tolerance metadata, symbol polarity and drawing-only
floating nodes. A polarity change still updates the acoustic result.
Loading reconstructs the scope from the bound project. Existing simulation
checks still reject incompatible scales, conflicting known drives, unavailable
phase and ambiguous interpolation. See [reference rules](../user-guide/simulation-workspace.md).

Exclude computed results, caches, UI selections, active workspace, theme,
window geometry, plot state, cursor and application preferences including Show
Min/Max. Project-specific display settings are future work. Recalculate
with the same scientific conventions and engine version when comparing
results. Schema compatibility alone cannot guarantee identical solver output
across engine changes.

## Spatial preferences

Spatial Calculation Settings are local application preferences. These
three options are separate from the schema 5 driver policy. Opening, duplicating
or switching a version leaves this computer's options in effect. Changing
them leaves all project archive members and the modified flag untouched.
For reproducibility, communicate the three selected options separately
and check the [actual assumptions](../science/result-quality.md) for each result.

## Limits and failure handling

The reader checks the ZIP end record and bounds the central directory
before building the member index. It reads only prescribed members and
never extracts paths or treats filenames as instructions. Only stored
members are accepted, so there is no decompression step. Reused, missing,
duplicate and orphan members are errors. No pickle or dynamic class loading
is involved.

| Archive resource | Maximum |
| --- | ---: |
| File and combined member payloads | 256 MiB |
| Single member | 64 MiB |
| Central directory and member count | 1 MiB and 8,192 |
| Each JSON document | 8 MiB and 250,000 combined comma, opening bracket and opening brace bytes, including text |
| Measurements | 4,096 |
| Drivers and definitions | 512 each |
| Versions | 256 |
| Scoped decisions | 1,024 |
| Other individual lists | 8,192 |

Reference reconstruction limits repeated lookups to an estimated two
million units. For each scoped decision count one plus the project driver
count plus the assigned driver's acoustic record count per assigned branch.
These are resource limits, not physical bounds. They accommodate multiway
angle series with embedded files while limiting memory and work on damaged
input. Limits apply together. Working memory can exceed the file size during
reconstruction and save verification.

Saving creates a unique temporary file in the destination directory,
finishes the ZIP, flushes and calls `fsync`, closes it, then reopens it
through the reader and checks application state before `os.replace`.
Serialization, validation, flush or replacement failure leaves an existing
destination intact on filesystems supporting atomic replacement. Cleanup
is attempted on failure. Windows file locks or permissions may prevent
replacement. The temporary file is closed before replacement on every
platform. No in-place overwrite, cross-volume copy, backup or retry occurs.
Concurrent writers are not coordinated. Filesystem semantics apply on
network drives. There is no directory sync or guarantee against power loss,
external modification or temporary files left by process termination.

Future schema readers should dispatch on the manifest version in
`persistence.project.load` before applying version-specific field checks.
Migrate only documented prior versions with explicit validation and
regression fixtures.
