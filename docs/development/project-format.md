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
`geometry`, `samples`, `serialization`). The message describes the failure and `entry`
identifies an archive member where available. Keep the existing session
until the entire load succeeds.

The session calls `open_snapshot` before asking to discard or save pending
edits. This step resolves shared shells, checks mounted hardware assignments
and determines whether the original file needs migration protection. A
failed resolution raises `PersistenceError` with code `geometry` and keeps
the current project, history, file association and simulation. A shared
cabinet can assign up to 128 physical ports to one chamber. This also applies
when several earlier planning volumes merge. A standalone legacy acoustic
design with a greater port count may still open without that assignment.
Before accepting a shared-shell edit or offering a journal generation, check
that unpartitioned planning volumes can resolve on the next open. An invalid
generation leaves the preceding valid recovery available.

The local journal's separate `info.json` carries a boolean `migrated` with
the absolute path when preserving a planning-volume original. Recovering a
generation still starts an unsaved session. Preserve this guard across
subsequent snapshots and reject aliases of the original path until Save As
succeeds elsewhere. Older local journals without the field do not record
whether this migration occurred. Invalid flags and paths invalidate that
generation. A saturated sixteen-digit generation counter fails before
publication, preserving the last readable generation.

## Choosing the project format

The [project writer](../../src/loudspeakerstudio/persistence/project.py)
uses `required_schema(project)` for the manifest, mandatory definition fields
and the desktop overwrite decision. Save, Save As and local recovery use the
same writer. Read schemas 1–17 and write the lowest sufficient schema from
3 through 17. Starting at 6, every definition contains `specifications`,
including when the optional values are empty. No missing rating is inferred.

The desktop warns before replacing an older project when the target schema
is at least 6. Changes within schemas 1–5 retain the historical policy,
including a 3→5 save without a prompt. Use **Save As…** to preserve older
readers' access to the original. A new path, the same version or a lower
target version requires no upgrade confirmation. The
[compatibility matrix](../../tests/test_project_compatibility.py) exercises
all reader versions against every writable version.
[Dialog tests](../../tests/test_project_dialogs.py) cover overwrite, copy,
cancellation and real recovery decisions.

### Optional 8.3.1 inputs

Project, driver and library records accept optional positive
`z1k_ohm` and `z10k_ohm` in `thiele_small`. The current writer
omits the pair when both are absent. An unknown point can be null.
Each schema 7 variant can carry a positive `voltage_rms_v`. An absent
field means 2.83 V RMS and that default is omitted on save. No response
arrays, resolved values or fitted coefficients are stored. No schema
number changed. Keep copies for older strict readers which cannot open
files with the additional keys.

### Optional 8.3.2-D inputs

New variants initialize `resistance_ohm` to 0.5. Omission always means
zero for compatibility. Only nonzero values are written. Duplicates
inherit the actual common resistance. A missing capacitor record starts
disabled with a 390 µF preset and zero ESR. Explicit null capacitance
remains unknown, even when disabled and re-enabled.

In `tuning.port`, `mode` identifies the authoritative input. In target
mode derive length from the request and in fixed mode derive frequency
from length. The optional booleans `whole_mm` and `auto_size` default to
false on read. New vent presets enable both. The first selects fabrication
rounding in target mode. The second permits stock bore and count updates
under automatic alignment. A custom geometry disables this permission.
Do not round fixed dimensions on load. Earlier strict development readers
may reject the new keys. Retain the original when saving for comparison.

### Optional 8.3.2-A inputs

A variant may carry `capacitor` with boolean `enabled`, positive `farads`
or null (awaiting input), and nonnegative `esr` in ohms. Originally
the defaults were false, null and zero. See the 8.3.2-D preset above.
Disabled designs keep entered values. A chamber's
`reflex_mode` is `new` before first vent setup, `flat` for automatic
tuning or `manual` for conventional independent inputs. The optional
`initial` flag marks an undecided new sealed design. The reader defaults
to manual and already decided. Loading never runs a recommendation edit.
Duplicate preserves settings and clears the pending first choice.
All additions stay in development schema 7.

### Optional 8.3.2 inputs

Each chamber may have a `sealed` object containing boolean `target`,
`alignment` (critical, bessel, butterworth or user), optional positive
`custom` Qtc or null and `axis` (height, width or depth). Absence means
Fixed Volume with the previous geometry and volume unchanged. The ordinary
volume or cabinet fields retain the last valid fit. Preset Qs come from
the alignment identifier. New sealed designs explicitly request Butterworth.
Inactive settings survive principle changes.

The existing tuning port accepts optional `ql`, `qa`, `qp` and
`velocity_limit`. Defaults are 7, null, null and 17 m/s peak. A null
Q disables its loss, including an explicit null Ql. Omit defaults only.
No computed response, peak or transfer is archived. Keep schema 7 and
retain an original for older readers with strict key validation.

## Enclosure comparison session

8.5-R2 adds no schema fields. Direct Simulation edits, variant order,
duplicates and explicitly applied mounts use normal project data.
Comparison visibility, common drive, snapshots, uncommitted position
trials and frequency curves stay outside the file. Layout migration
reads local settings only. Existing LFE links keep their target IDs.

## Schema 17

Use this Alpha 10 schema only when a brace has kind `T`, a nonzero
`turn`, a `pattern` other than `1` or an explicit `web`. Keep ordinary
schema 15 brace records unchanged, including in mixed arrays. An extended
record adds all three keys. Quarter turns 0 through 3 indicate up, right,
down and left in the local U,V plane. Patterns `1`, `2H`, `2V` and `4`
mean single, horizontal divider, vertical divider and both. A null web
inherits width. An explicit web is a positive integer in mm. Preserve
inactive settings on type changes. Missing extension fields in ordinary
records mean zero turns, a single window and inherited web. Older schemas
cannot describe T stock. No migration of old dimensions or axes occurs.

Simulation names and direct mount edits use existing fields. Plot-local
contribution choices and last workspace selections use QSettings.
[Regression cases](../../tests/test_acceptance_corrections.py) exercise
the conditional format and remapped identities.

## Schema 16

Unless 17 is required, select 16 for the following fields. Other files retain
the lowest sufficient schema. The 8.5-R2 comparison rules above describe
the previous session-only implementation.

- An optional `simulation_voltage` (finite positive RMS volts) on enclosures
  is the common Simulation drive, retained even with no remaining designs.
  With no key, use the first eligible acoustic design in saved order or
  2.83 V when none exists. Preserve all original `voltage_rms_v` values
  including conflicting ones. These remain useful for historical and
  construction data. Reordering simulations pins the effective drive.
- A variant may carry `simulation` with a unique zero-based rank, Boolean
  visibility, automatic colour or explicit RGB hex, and remembered inactive
  net volumes by principle. The active volume belongs to the chamber.
  Sealed settings, vent geometry and radiator masses already have separate
  records. Keep driver, array and electrical inputs shared across principle
  changes within that variant. A cabinet handoff uses `cabinet_copy` and
  separate driver and component identities.
- Existing homogeneous single net volumes with active drivers and no
  physical ownership, hybrid or individual ports can appear in Simulation.
  Do not convert a dimensioned, braced or subdivided cabinet on opening.
  Keep component UUIDs and LFE links. Never match by row number.
- More than 256 variants require at least schema 16, even without
  simulation settings. The overall limit remains 8,192 enclosure entries,
  counting design IDs, chambers, partitions, braces, independent drivers,
  explicit port IDs and instances together.
- Optional driver fields `library_id`, `library_generation` and
  `library_revision` travel together. Embed definitions as before.
  Persist no database paths. Absent or stale identities cannot authorize
  overwriting a different record.

Crossover references, caches and workspace
layout stay outside the file. Use Save As for interoperability with older
readers. Version 16 is a development format.

## Schema 15

Write only for variants with explicit construction braces. Preserve the
minimum compatible schema otherwise. A braced variant has a `braces`
array (up to 128) and Boolean `include_manual`. Its existing cabinet
`bracing` value remains independent and is additional only when enabled.
The last removal clears this flag. A direct net plan may retain dormant stock.

Each brace carries unique UUID `id`, chamber UUID `room`, optional
display text `name` (empty for automatic numbering), `kind` (Window,
Shelf, Cross or Bar), `axis` (0 X, 1 Y, 2 Z) and world mm `point` (X,Y,Z).
The axis selects the leading plate face or bar direction. A bar uses the
other two coordinates as its transverse origin and the axial reference
to select a free span. Partition splits use the reference point. A merge
retargets the retired room. A copied variant receives fresh identities.

Whole-mm parameters are `thickness`, common `width`, `radius`, `edges`
(empty or four widths in low/high U, low/high V order), `dx`, `dy`
and up to 64 `holes`. Each hole stores centre `x`, `y`, `width`, `height`,
`radius` and Boolean `circular`. Circles use equal diameters and zero
rectangle radius. Local U,V map to Z,Y for X, X,Z for Y and X,Y for Z.
Inactive parameters survive a type switch. Derived spans, volume,
clearance results and UI state stay outside these records. Validate the
existing shared ledger against resolved stock on load. Preserve conflicting
designs for repair and block invalid acoustic input.

## Schema 14

Use the lowest sufficient schema. Version 14 supports half-mm internal
centre coordinates and optional chamber fields. Sizes remain positive
whole millimetres. Reject other fractions and invalid identities.

- `port_ids` lists stable UUIDs in duct order when the usual slot sequence
  no longer describes the physical openings. Copying a design remaps them.
- `individual` retains one port record per opening when dimensions differ.
  The first matches the ordinary port record. Keep the common count.
- `hybrid` marks a vented room with installed passive radiators. Preserve
  both component types and block unsupported acoustic calculations.
- `plan` carries a previously entered volume definition during subdivision.
  Its target never contributes physical air.
- `empty_passive_plan` remembers a manually chosen passive plan with no
  installed diaphragm. The dimensioned box stays closed until populated.

Validate the original ledger before resolving older shared construction.
If physical resolution changes a project, protect the source path and
require Save As. Independent historical volumes without a shared shell
retain their original records. No measurement or driver definition is
rewritten by geometry resolution.

## Schema 13

Write only if a mount needs a quarter turn. Its optional Boolean
`rotated` is true when the local width and height axes of the frame
and opening exchange places. False is omitted. Earlier files default
to the original orientation and retain their minimum schema. Reject the
field before schema 13 and reject non-Boolean values. The shared driver
definition, duct dimensions and tuning remain unchanged. Preserve the
incompatible-overwrite prompt. The camera, tool and preview stay local.

## Schema 12

Write only when a variant has internal chambers. Keep the schema 11
partition array (possibly empty) and three owners. The optional physical
`internals` array contains up to 255 ordered records. Each specifies
`source` (parent chamber UUID), `other` (existing acoustic UUID receiving
geometry), `face`, positive integer mm `x`, `y`, `width`, `height`,
`depth`, `thickness` and Boolean `full_width`, `full_height`, `full_depth`.
Keep the free values even while linked. Never serialize preview bounds,
material cells, alerts, schematic profiles or camera state.

Replay partitions first. With none, the first source occupies the shell.
Resolve parents in order, rejecting multiple placements, unknown owners,
cycles, overlaps, insufficient space and disconnected air. Validate stored
net volumes on restore. Duplication remaps both chamber references.
Older projects have no implicit internals. Preserve the previous minimum
schema and require confirmation before an incompatible overwrite.

## Schema 11

Use only for explicit partitions. Preserve earlier schemas for files without
them. The physical object adds an ordered `partitions` list (maximum 255)
and three `owners` chamber UUIDs in bracing, crossover, additional order.
A cut has a unique `id`, a current leaf `source`, a distinct, unallocated
`other` chamber, Boolean `horizontal` and positive integer `position` and
`thickness` in mm. Each cut passes through the full depth of its parent.
The first source occupies the initial interior. Replay in order, rejecting
unknown references, invalid cuts and nonpositive spans. Duplicate designs
remap all chamber, partition, component and allocation identities. Check
derived volumes against the physical ledger on project restore. Never
infer a partition from older acoustic volumes.

## Schema 10

Write this format for physical construction data or project driver frames.
The optional driver `frame` stores `frame_width`, `frame_height`,
`opening_width` and `opening_height` in positive whole millimetres or
null. Neither pair may coexist with its corresponding circular diameter.
These dimensions belong to the project driver, shared by its instances.

Retain the schema 9 signal path and all older options. A variant may contain
a `physical` object with three required keys.

- `shell` holds the shared rectangular Cabinet in SI units or null for a
  single cabinet or separate historical envelopes. Shared chambers must
  have explicit net definitions, which may be incomplete while editing.
- `independent` is an ordered list of sealed-back installations. Each
  record has an `id` and an electrical project `driver` UUID. Its definition
  remains shared. Check existence, type, removal and duplicate IDs.
- `mounts` is a sparse list of `id`, `face`, `x` and `y`. Faces use the
  existing lower-case panel names. Coordinates are signed integer
  millimetres from the outer top left as viewed from that panel.
  Negative positions remain editable. Each ID must resolve uniquely
  to an owned instance or an equal duct slot. Derive a slot UUID with
  UUIDv5, chamber namespace and UTF-8 name `port/N` with zero-based N.
  Keep dormant mounts. Reducing a count drops trailing slots.

Cloning a design remaps all local owners and retains driver references.
It leaves existing crossover links on the original. Preserve original data during [physical resolution](#schema-14). Viewing proposals, selecting a face, panning and
zooming add no records. Use the normal upgrade warning before overwriting
an older file. Reject construction fields in older schema variants.

## Schema 9

Use schema 9 only if a driver symbol in any version stores an optional
`extension` object. It contains Boolean `enabled`, paired variant and chamber
UUIDs (`design`, `chamber`, both nullable) and finite `start_hz`, `end_hz`
with 20 ≤ start < end ≤ 1000. Keep disabled settings and unresolved UUIDs
after design deletion. A chamber requires a design. A design without
chambers can be selected with a null chamber. Both null means no selection.
Resolve by the stored IDs independently of driver identity. Reassigning
the symbol retains its settings. Never serialize blended samples,
comparison curves, selection, markers or caches. Keep schema 8 coil fields and store enclosures when present.
Absent settings leave the path measured. Opening an older project or
previewing the only matching design does not create an extension object.
The desktop warns before upgrading an older archive. Use Save As to
preserve the original for older readers.

## Schema 8

Without extension settings, write schema 8 for any configured inductor.
Use the extended definition encoding and include the existing enclosure
object when variants exist. Older parts may coexist without a `coil`
object. Preserve their original fields, including nulls and explicit zeros.
The desktop warns before replacing an older archive. Save As keeps a
copy readable by Alpha 8.

The optional inductor `coil` object records `family`, integer `wire_um`,
independent Boolean `auto_dcr` and `auto_tolerance`, and nullable DCR
`source`, `article` and `revision`. Both construction fields are required
for either link. The existing `dcr_ohm` and `tolerance_percent` fields
are authoritative. Validate combinations and types, never consult the
current model on load. A linked null DCR has no source and requires
resolution. New estimates use source `Empirical`, revision `DCR-2` and no
article. Continue to accept historical `Quint Audio`, `Jantzen Audio`
and `Interpolation` snapshots, including unresolved automatic links.
The optional Boolean `relink_dcr_on_edit` is written only when true.
It requires null DCR and a disabled DCR link. An explicit clear sets
it. A real L, type or wire change restores the link once construction
is complete. A manual number (including zero) or explicit relink cancels
the pending state. Treat absence as false and never infer it from null.
Preserve DCR-1 and unrounded historical estimates exactly. New DCR-2
estimates store the final resistance rounded half up to 0.01 Ω with a
minimum automatic value of 0.01 Ω. The reference interval follows from
the revision, family and gauge.
The 8.3.3-B development reader cannot decode the new source name or field.
Use Save As to preserve a copy for older readers. A manual resistance has no reference provenance. See
[reference selection](coil-references.md). Without coil settings the
previous schema rules below apply unchanged.

## Schema 7

Projects with enclosure variants but no coil or extension settings use schema 7.
It includes schema 6 driver specifications and an `enclosures` object
in `project.json`. Its `selected` UUID refers to one of the ordered
`variants`. Each variant has an ID, a name, an ordered `chambers` list
and a selected chamber UUID, null only for an empty list. Each chamber
stores its ID, name, principle (`closed_box`, `bass_reflex` or
`passive_radiator`) and ordered `instances`. An instance has its own ID,
a project driver UUID and a role (`driver` or `passive_radiator`).
The Passive Radiator principle activates the stored radiator instances.
Other principles retain them with their original IDs and overrides.
Use a separate copy for older development readers that reject dormant
radiators. No new schema or stored flags are needed. Classification and
assignment conflicts are derived on load across all variants and versions.
Preserve valid IDs and original topology for explicit repair. Unknown IDs,
unrecognized roles and malformed records still fail validation.

The 8.2.2 writer adds a required `cabinet` object per chamber and nullable
`displacement_m3` per instance. The reader also accepts the initial
unreleased schema 7 representation without either addition. It restores
unentered dimensions, a flush floor and no overrides in memory. Loading
does not rewrite a file. The 8.2.1 development reader will reject the new
fields. Use a separate destination to retain compatibility with that build.
No prompt distinguishes development revisions of schema 7.

Phase 8.2.3-B adds an optional `volume` object alongside `cabinet`. Omission
means Dimensions with no prior use of Net Volume. On first entry, store
exactly `mode` (`dimensions` or `net_volume`) and `manual_m3`. Keep this
object when returning to Dimensions. Null specifies a blank manual value
and prevents automatic reseeding. The first visit and subsequent
manual edits store independent snapshots.

Encode a supplied SI value as canonical Python Decimal text, limited to
80 characters and 64 coefficient digits. This avoids binary rounding of
decimal input. Reject nonpositive, nonfinite and out-of-float64-range
values, noncanonical strings and JSON numbers in that field. Existing
cabinet and displacement numbers retain their representation. The
extension requires the cabinet record. Older development builds may
reject it, so use Save As before editing. Projects without variants or coil settings
retain their existing schema selection.

The 8.2.4 schema 7 writer adds `tuning` alongside `cabinet` and `added_kg`
on every instance. Require both extensions together. Earlier development
projects start with one unconfigured circular port, mixed ends, fixed
length and fixed added mass with no extra weight. A null mass is missing.
Electrical instances always store zero. Retain the inactive values across
principle and shape changes. Only inputs are serialized.

- `tuning.port` stores `shape` (circular or rectangular), `ends` (unflanged,
  mixed, flanged or manual), `mode` (fixed or target), positive integer
  `count` up to 1,000,000, and nullable SI numbers `diameter_m`, `width_m`,
  `height_m`, `wall_m`, `length_m`, `correction_m` and `target_hz`.
- `tuning.radiator_mode` and `tuning.radiator_target_hz` hold the separate
  fixed or target choice and optional target. A shared mass edit updates
  all radiator `added_kg` slots together. Quantity is the number of placements.
  Distinct driver UUIDs or unequal stored trims indicate a legacy group.
  Read and write these records unchanged until explicit repair. Computed
  trims in target mode are transient until switching to fixed mode.
- In 8.3.3 optional `tuning.radiator_ql` and `tuning.radiator_qa` are
  written as a pair when either loss is set. Each is positive or null.
  Both absent means ideal box paths. Original Alpha 7 readers reject the
  extra keys. No change to vent losses, inactive placements or schema number.
- Nonzero tuning quantities use the same numerical bounds as the cabinet.
  Zero is allowed for wall thickness, manual total correction and added
  mass. These storage bounds do not certify physical feasibility.

In 8.2.6 the optional `connection` beside `tuning` retains the 8.2.5
strings `series` and `parallel` across quantity changes. A hybrid stores
exactly `{"series": 2, "parallel": 3}` for two units in series in each
of three equal branches. Require integer factors greater than one whose
product equals the count of active instances of a single model. Reject
mismatches on load. A population edit that invalidates a hybrid clears
the choice. Absence means unspecified. No calculated rating, assumed
displacement or diagram preference is serialized.

A normal new variant has one volume. Keep all earlier
volumes, selections, instance IDs, mixed models and overrides on load.
The selected project driver UUID identifies one model. Quantity is the
number of active driver instances. Replacing a model retains instance
IDs and clears incompatible overrides. Compatibility is forward only
within development schema 7. Save a separate copy before editing.

Cabinet lengths in metres are `height`, `width`, `depth` (external),
`thickness`, `recess`, `front`, `rear`, `left`, `right`, `top` and `bottom`.
Volumes in cubic metres are `bracing`, `crossover` and `additional`. Every
key is present. Null means missing or inherited, except that recess is
always numeric. A zero displacement is explicit. Reject negative, nonfinite
and nonnumeric entries. Nonzero cabinet values must fall between 1e-15
and 1e6 in SI units. Preserve incomplete designs and combinations that
leave no positive space for correction. Recompute all derived quantities
on load. Never serialize a drawing, rounded readout, inferred driver volume
or combined cabinet across chambers. See the [conventions](../internal/enclosure.md#cabinet-design-and-volume-balance).

Validate all selections, unique non-nil enclosure identities and every
project driver reference, including inactive variants. Reject unknown
fields and invalid roles. Limit each collection to 256 variants, 256
chambers per variant and 512 instances per chamber, with at most 8,192
enclosure identities in the project. Reject blank or nonprintable names
and names longer than 160 characters. Preserve selection on explicit save
without treating navigation as a content edit.

The desktop warns before overwriting a schema 1–6 file with schema 7.
Choose **Save As…** by default. Alpha 6 and earlier cannot read schema 7.
After removing all variants, a retained shared drive still requires schema
16. Other features continue to determine the minimum version as usual.

## Schema 6

Without variants or coil settings, the writer selects schema 6 if a definition has non-default
[extended specifications](driver-library.md#scientific-boundaries). Each
definition then carries a `specifications` object with nominal impedance,
ratings, Xmech, mechanical dimensions and displacement, TSP origin, datasheet,
remarks, independent horizontal, vertical and impedance details and a nullable
`photo` digest. Photo bytes use the zero-based definition index. Xmax stays
in `thiele_small`. Personal notes remain on the definition. No library
database, thumbnail, revision or image path is required.

The reader accepts schemas 1 through 7. Earlier definitions receive empty
specifications in memory. Without variants or extended values, the writer chooses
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

Without variants or extended data, the writer selects 5 when any driver
has a horizontal policy.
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
if there are no variants and no driver requires schema 5 or 6.
The reader rejects unknown states and state fields on sources or drivers.
Schemas 1–3 have no state field. They migrate to Active in memory without
editing the original file. The writer uses schema 3 when every passive
is Active, there are no variants and no driver requires schema 5 or 6.
Older readers reject schema 4, preventing silent loss of
electrical changes. All existing graph, measurement, polarity and
reference records keep their encoding. History, comparisons and temporary
references never enter the archive or [local recovery](../user-guide/crossover-comparison.md#automatic-local-recovery).

## Schema 3

The format version is independent of the application release. A file is
a single uncompressed ZIP with ASCII member names, no archive comment,
encryption, ZIP64 or extra fields. JSON is UTF-8. Apart from the extensions
in schemas 4–7, all fields are
required, including nullable fields. Use JSON null for missing values.
Use ordinary UUID strings and the documented enum values. Unknown fields,
duplicate JSON keys, invalid references, non-finite numbers and unsupported
versions are errors.

| Member | Contents |
| --- | --- |
| `manifest.json` | `format` = `LoudspeakerStudio`, integer `schema` = 3, 4, 5, 6 or 7, `project_sha256` and `references_sha256` |
| `project.json` | Project graph and ordered measurement descriptors |
| `references.json` | Project digest, recording declarations and confirmed assumptions |
| `samples/N.f64` | One planar numerical payload for measurement index N |
| `sources/N.bin` | Exact imported bytes if measurement N has an origin |
| `photos/N.bin` | Original photograph for definition N in schema 6 or later, if present |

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
null in schemas 2–7. Show an unrouted inventory in stored order, with component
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
`measurements`, `versions`, `active` and `next_number`. Schema 7 requires
`enclosures`. Schemas 8 and 9 include it when populated. All table indices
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

Check driver and crossover version limits before publishing an edit.
Media checks count each definition object once for photos, and each
distinct measurement object once for samples and optional original bytes.
A copied driver can share recordings with its source. Its independent
definition requires a separate photo entry. Before accepting a project edit,
run the actual metadata encoder with a counting archive. It checks the
JSON byte and delimiter budgets and counts the uncompressed payload,
22 end bytes and 30 local plus 46 central header bytes per entry, with
each ASCII name counted twice. Keep this count aligned with the writer.

An edit with the same immutable driver sequence can reuse one session-local
encoding of driver and measurement fields, their record numbering and media
byte count. A change of extended encoding or sequence identity invalidates
that entry. Joining the two nonempty compact JSON objects replaces two braces
with one comma. Field order can differ in this counting pass. The complete
document still goes through both byte and delimiter checks, including escaped
text. Project fields, references, decisions and the manifest are encoded on
each check. Actual saves always use the full writer and reopen the result.
A shared measurement consumes one distinct payload but each occurrence
counts toward the reader limit of 8,192 references in a definition. Check
that limit and the 8,192 interpretation pairs per source before committing
the edit as well.
The preflight also checks decisions and reference expansion. A linked
library save must include the next revision in that check. Saving still
validates the completed archive. Disk and permission failures remain possible.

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
