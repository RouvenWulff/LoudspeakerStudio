# LoudspeakerStudio project files

The desktop uses the Qt-independent Phase 5.1 file API through
`ProjectSession.save` and `ProjectSession.open_project`. The session passes
its measurement reference state on every save. The active crossover
version is project data. Selecting another version marks the file modified.
File association, recent paths, current workspace, global preferences and
calculation caches remain outside schema 1.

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

## Schema 1

The format version is independent of the application release. A file is
a single uncompressed ZIP with ASCII member names, no archive comment,
encryption, ZIP64 or extra fields. JSON is UTF-8. All schema fields are
required, including nullable fields. Use JSON null for missing values.
Use ordinary UUID strings and the documented enum values. Unknown fields,
duplicate JSON keys, invalid references, non-finite numbers and unsupported
versions are errors.

| Member | Contents |
| --- | --- |
| `manifest.json` | `format` = `LoudspeakerStudio`, integer `schema` = 1, `project_sha256` and `references_sha256` |
| `project.json` | Project graph and ordered measurement descriptors |
| `references.json` | Project digest, recording declarations and confirmed assumptions |
| `samples/N.f64` | One planar numerical payload for measurement index N |
| `sources/N.bin` | Exact imported bytes if measurement N has an origin |

Digests are lowercase SHA-256 hex over member bytes. The manifest checks
both JSON payloads. Each measurement descriptor checks its sample data
and any embedded source. The reference document also carries the digest
of the complete project JSON, including those payload hashes, to prevent
accidental reuse with another snapshot. CRC and digests detect corruption.
They do not authenticate authors or prevent deliberate rewriting.

### Graph and measurements

`project.json` holds `id`, `name`, `notes`, `drivers`, `definitions`,
`measurements`, `versions`, `active` and `next_number`. All table indices
are zero-based and local to this snapshot. Only domain UUIDs are durable
identifiers. The [schema mapping](../src/loudspeakerstudio/persistence/_project.py)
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
exact acoustic indices covered by the explicit compatibility confirmation
for excitation, level, timing and, where required, the short-arc assumption.
It is separate from known metadata. Replacing a recording, even with an
identical copy, excludes the new object until confirmed. Changing a
declaration via `workspace.declare` revokes the affected confirmation.

`decisions` stores distinct-radiator and reduced-range permissions by
version UUID and direction (plane and angle or null). On save only exact
matches to the original circuit, assignments, recordings and loads survive.
Loading reconstructs the scope from the bound project. Existing simulation
checks still reject incompatible scales, conflicting known drives, unavailable
phase and ambiguous interpolation. See [reference rules](simulation-workspace.md).

Exclude computed results, caches, UI selections, active workspace, theme,
geometry, plot state, cursor and application preferences including Show
Min/Max. Project-specific display settings are future work. Recalculate
with the same scientific conventions and engine version when comparing
results. Schema compatibility alone cannot guarantee identical solver output
across engine changes.

## Limits and failure handling

The reader checks the ZIP end record and bounds the central directory
before building the member index. It reads only prescribed members and
never extracts paths or treats filenames as instructions. Only stored
members are accepted, so there is no decompression step. Reused, missing,
duplicate and orphan members are errors. No pickle or dynamic class loading
is involved.

| Schema 1 resource | Maximum |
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
regression fixtures. Schema 1 implements no migrations.
