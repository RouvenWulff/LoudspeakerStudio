# Measurement import

Use `loudspeakerstudio.io` to read one acoustic frequency response, one
electrical impedance measurement or an [acoustic batch](#acoustic-batches).
The API also works independently of the desktop and project session.

## Horizontal Symmetry

In **Drivers → Horizontal**, use **Mirror Horizontal Measurements** below
the original file table. The policy belongs to this project driver across all its circuit
assignments. A duplicated driver receives an independent copy.

- **Automatic** is the default for new drivers. With a uniquely assigned
  positive horizontal direction and no negative horizontal direction, the
  page shows **ⓘ Negative angles are mirrored.** in smaller, muted text.
  Its tooltip and accessible description read “Negative horizontal angles
  are mirrored from the corresponding positive measurements. Original
  measurement data remains unchanged.” A single real negative direction
  stops all automatic reflection. Removing the last one restores it.
- **Enabled** fills missing opposite directions from either side. An
  actual recording always wins, even when the pair disagrees.
- **Disabled** uses only recorded supports. Existing interpolation limits
  still apply. The selected display side may hide available directions.

The table, file count and raw Drivers curves always describe imports.
The [spatial calculation](../science/live-spatial.md#driver-symmetry) derives virtual
supports for Crossover results, cursors, comparisons and graphics.
A one-sided set does not establish physical symmetry. Choose Disabled
for an asymmetric baffle or placement unless the assumption is justified.

Older drivers show Disabled for individual reflection with a legacy
tooltip. Their existing local system option remains effective for a
wholly legacy circuit. Choosing a mode explicitly, including Disabled,
records an individual decision. See [schema 5](../development/project-format.md#schema-5).

## Import in Drivers

Select a project driver and choose the destination tab before picking or
dropping local files onto its measurement inventory. The tab determines
the plane or electrical quantity. Project Drivers and Driver Library
validate the whole selection. When all files are clear and no data would
be replaced, the plots update immediately without a confirmation step.
Undo removes a project batch in one step. Library edits remain in the
draft until you choose Save. Large imports can show delayed progress.
Cancel discards the pending result.

| Tab | Selection |
| --- | --- |
| Horizontal or Vertical | One or more FRD, TXT or CSV files, or one folder using [batch discovery](#acoustic-batches) |
| Impedance | One ZMA, TXT or CSV file |
| Unknown plane | Review and remove existing records only |

A single horizontal or vertical file without a recognized angle, such as
`ref.frd`, imports at 0°. For a different angle, use a filename such as
`ref_15.frd` before importing. Recognized angles take priority. In review,
**Default** identifies that 0° assignment. Clearing an edit restores the
initial angle. A batch never gains a default by excluding other rows.
An occupied angle always requires confirmation before replacement.

A three-column ZMA export may use a marked line such as
`* Data: Impedance (ohms), Phase (degrees)`. The first column is then
the conventional frequency in Hz. All rows must contain three fields.
Explicit units and order matter. Unlabelled TXT and CSV files still
require manual column selection.

### When a selection needs review

A conflict, missing angle in a batch, skipped folder entry, unclear
format or invalid value opens the entire selection. Nothing has been
imported yet. The title identifies the destination and driver. File
format issues open **Advanced settings** at the affected file.

1. Review **Use**, **Source file**, **Angle (°)**, **Angle from** and
   **Replace**. Impedance shows only the filename and replacement choice.
   Warning icons beside filenames flag issues and unresolved conflicts even
   on unselected rows. An unmarked preview is provisional. Select a row
   to read its
   diagnostics, including physical line and column where available.
   Folder discovery lists skipped entries. A successful sample covers
   at most five data rows.
2. Double-click an angle to edit it in degrees. Decimal points and commas
   are accepted. Clear the cell to retry [filename detection](#filename-angles-and-corrections).
   Clear **Use** to exclude a file. Checking it again restores its captured
   source and choices. The preview keeps the original selection order.
   **Select All** and **Deselect All** change acoustic file inclusion
   together. The summary distinguishes included files, deliberate
   exclusions, unresolved issues, replacements and entries skipped
   during discovery. One file can have several issues.
3. Resolve duplicate incoming angles by changing an angle or excluding
   a file. For an occupied position, choose **Replace**, assign a different
   angle or exclude the new file. Editing the angle or excluding the file
   clears its replacement approval. Replacing impedance also requires
   **Replace**. Cancel to leave the existing data untouched.
   **Replace All Conflicts** approves only included acoustic files whose
   sole issue is a position occupied by an existing measurement. Duplicate
   incoming angles still need individual resolution. This action grants
   no approval to later additions. Deselecting all clears approvals while
   preserving angle edits and import settings.
4. Open **Advanced settings** when the sampled interpretation needs review.
   Choose shared settings or overrides for the selected acoustic file.
   **Use shared** restores inheritance. **Automatic** requests detection
   for that file. Choose a delimiter, decimal mark, encoding or header
   handling independently. The sample labels inferred and explicit values.
   Inspect the indexed fields and headings before switching to manual
   columns. Enter **one-based** frequency, SPL or impedance, and phase
   column numbers. Enter `-` for phase to omit it deliberately. The
   underlying Python API uses zero-based indices.
5. Supply distance in meters, reference and notes only when known. Empty
   per-file text fields inherit shared values. Leave shared fields blank
   when a value applies only to individual files. No calibration or timing
   reference is assumed.
6. Choose **Validate and Import** to check every included file in full.
   Any failure preserves all existing measurements, including approved
   replacements. Resolve marked issues and retry, or cancel and reopen
   the selection to read corrected files from disk. Changes on disk never
   affect an open review.

The inventory sorts known angles numerically. Its counts and 0° indicator
describe recorded data only. They do not establish coverage, phase alignment
or suitability for simulation. See the [angular limitations](#filename-angles-and-corrections)
before interpreting periodic directions.

## View original measurements

**Frequency Response** shows SPL for the current acoustic plane. Each
color key in the table matches its curve. A measured 0° response has a
slightly thicker amber line. Select one or several rows to isolate them,
or press Escape in the table to return to the whole plane. The header shows
the count for the plane or a subset such as **Horizontal · 1 of 7**.
**Show All** clears the acoustic selection without selecting rows, changing
the axes or modifying the project. It also works on **Impedance**. Switching to
**Impedance** preserves the last acoustic plane and its selection. The
impedance magnitude stays visible on every tab. Changing driver or
rebuilding a changed inventory clears the corresponding row selection.

The initial logarithmic frequency viewport spans 20 Hz to 20 kHz. SPL spans
60 to 110 dB SPL and impedance spans 0 to 40 Ω. **No data** indicates
an empty inventory for that plot. **Outside view** means records exist
but none of their measured points falls within both axes. The acoustic
header caption tooltip reports the outside count. Plot surfaces have no
generic tooltip. A single visible point
is marked with a dot. Lines connect successive samples only for display.
Each response keeps its original frequency grid and values, with no
smoothing, resampling, normalization or project adjustments.

For extreme finite magnitudes outside the float32 drawing guard, the
renderer shows only in-view samples as individual points to avoid
overflowing graphics bounds. The original float64 data remain intact.
This display safeguard imposes no measurement-domain limit.

## Diagram controls

Frequency Response and Impedance have independent session views.
Both use the [shared range controls and frequency labels](diagram-headers.md).
The first value shows the configured lower limit in Hz or kHz. The unit
in the header describes the vertical scale. **Show All** clears the
measurement selection and leaves the view limits intact. Selection,
driver changes, imports, replacements, removals, themes, window resizing and
workspace changes preserve manually chosen limits. View changes do not mark
the project as modified. The Drivers impedance extrema preference and
workspace splitter sizes survive a restart. Manual SPL limits persist independently for Project Drivers, Driver Library
and library comparisons. Other measurement limits remain session-local. Crossover plots save their own limits and extrema choices
per [position and type](simulation-workspace.md#workspace-layout). Both primary and optional phase axes reserve label space
based on the display font. Panning through a change in digit count leaves
the plotting area in place. The Crossover workspace uses the same controls
with [quantity-specific increments](simulation-workspace.md#inspecting-a-curve).

- Scroll vertically over the plot to move both magnitude limits by 5 dB or
  5 Ω per step. Up increases and down decreases the displayed values.
  Hold Cmd on macOS or Ctrl on Windows/Linux to move only the upper
  limit. Shift + wheel also changes the upper SPL limit by 5 dB. The − and + header buttons
  make the same upper-limit change. Neither gesture moves frequency or
  phase. Limits cannot cross. The primary level axis stays within
  −150 to +150 dB and impedance magnitude within 0 to 150 Ω.
  Measured phase on the secondary axis keeps its own range.
- Open the plot menu with secondary click, the Menu key or Shift + F10
  when focused. **Axis Settings…** edits the frequency limits in Hz,
  magnitude limits and, when visible, phase limits in degrees. Use a
  decimal point or comma. Press OK to apply all fields together. Cancel
  retains the prior view. Frequency must be positive and each maximum
  must exceed its minimum. Unrenderable ranges are rejected.
- Hover near a measurement or visible phase trace to thicken it temporarily.
  With the cursor off, the closest trace within five logical pixels wins.
  With the cursor on, the emphasis follows the Data Tip's measurement.
- **Measurement Cursor** pairs both plots at one frequency. Only the hovered
  plot shows a Data Tip. Frequency Response gives the known direction and
  level. Impedance shows the measured **Driver** magnitude. Both include
  valid corresponding phase even with **Show Phase** off. Values may be
  interpolated between samples for display only.
- **Show Min/Max** starts enabled on impedance. It marks both measured
  extrema in Ω with their frequencies in Hz, using all samples including
  those outside the viewport.
  A peak above 150 Ω retains its actual value and the **Outside view** label.
  See [diagram inspection](simulation-workspace.md#inspecting-a-curve).
  No action automatically fits the data.
- **Reset View** restores 20 Hz to 20 kHz and 60–110 dB SPL or 0–40 Ω
  on the targeted plot. It keeps phase visibility and restores automatic
  phase limits. On impedance it also enables **Show Min/Max**.
- **Show Phase** starts off on both Drivers diagrams and on simulated
  impedance. Crossover SPL uses the separate Acoustic Phase plot for
  driver and summed phases. Dashed overlays use the matching
  magnitude color and the right-hand degree scale. Automatic scaling starts
  at −180° to +180° and expands for unwrapped data. A manual change
  to phase limits holds the chosen range until reset. Missing phase leaves
  the magnitude visible without a phase curve. No wrapping, unwrapping,
  reconstruction or change to the original samples occurs.

## Remove measurements

Select rows using Shift for a range or Cmd on macOS and Ctrl on Windows
or Linux for individual rows. Open the trash menu to remove selected
records, the current plane, the impedance record or all measurements on
the selected driver. All measurements includes unknown planes and impedance.
Check the scope, driver, count and file details before confirming. Cancel
keeps everything. Source files and other drivers, including duplicates,
remain intact. Removal is one [undoable edit](crossover-comparison.md#edit-history).
Save the project to retain accepted changes.

## Read, preview and validate

```python
from pathlib import Path

from loudspeakerstudio.io import (
    MeasurementImportError,
    MeasurementSource,
    import_measurement,
    preview_measurement,
)

try:
    source = MeasurementSource.from_path(Path("woofer.frd"))
    preview = preview_measurement(source)
    if preview.diagnostic is not None:
        print(preview.diagnostic)
    else:
        result = import_measurement(preview.source, preview.settings)
        print(result.measurement.frequency_hz)
except MeasurementImportError as error:
    print(error.diagnostic)
```

Both functions accept a `Path` or a `MeasurementSource(filename, content)`
and an optional `ImportSettings` argument. A path is read each time it is
passed. Use `preview.source` or the previously read source for the full import
so an external file change cannot alter the data under review.

- `ImportPreview` exposes the provisional `settings`, `header`, `column_count`,
  `candidate_columns`, up to five `rows` and an optional `diagnostic`.
  Each `SourceRow` contains a physical line number and split fields.
  A candidate for a headerless table is a suggestion only. Review the
  original bytes as needed. A preview never authorizes an ambiguous mapping.
- Preview decodes the complete source but samples only the first data rows.
  A missing diagnostic does not establish valid physical values, frequency
  order or the validity of later rows. Access, configuration, decoding and
  structural errors that prevent sampling can raise immediately.
- `import_measurement` applies the supplied options to the entire source.
  It either returns a frozen `MeasurementImport` containing `source`,
  resolved `settings` and `measurement`, or raises `MeasurementImportError`.
  No partial measurement is returned.
- The measurement is the existing `AcousticMeasurement` or
  `ImpedanceMeasurement`. Temporary numerical columns are discarded after
  the domain model takes its immutable snapshot.

### Carry choices from preview to import

`preview.settings` shows both caller choices and provisional values.
`settings.inferred` is the frozen set of names supplied by detection.
`settings.explicit` returns the caller's choices with these fields reset
to automatic detection. Both preview and full import repeat detection on
the supplied bytes for those fields. This also applies to the resolved
settings on a successful result.

The desktop dialog marks detected values as provisional.
Keep the captured source and collect only the choices the user actually
confirms. Changing a detected value with `dataclasses.replace` preserves
other fields' provenance. Assigning the same value to a detected field
leaves it provisional. To confirm that value deliberately, start from
`settings.explicit`. Do not copy all displayed values into a new constructor.

The following example assumes that the exporter has been checked and uses
spaces between columns. The sixth row might otherwise contain a grouped
frequency. Confirming the separator leaves the decimal convention automatic.

```python
from dataclasses import replace

source = MeasurementSource(
    "verified.frd", b"11 83 0\n12 84 1\n13 85 2\n14 86 3\n15 87 4\n16 100 1"
)
preview = preview_measurement(source)
assert "delimiter" in preview.settings.inferred
confirmed = replace(preview.settings.explicit, delimiter="whitespace")
result = import_measurement(preview.source, confirmed)
```

In the absence of that confirmation, both a direct import and an import
with unchanged preview settings reject the sixth row. The same rule applies
to a suspected thousands separator inside a field. Confirm only
`decimal_separator` when the exporter's decimal mark is known. Every full
import checks all rows, declarations and domain constraints again.

## Interpretation and units

| Format | Default interpretation for consistent columns |
| --- | --- |
| FRD | Frequency in Hz, SPL in dB SPL, optional acoustic phase in degrees |
| ZMA | Frequency in Hz, impedance magnitude in ohms, optional electrical phase in degrees |
| TXT, CSV | Require a clear, supported header or explicit interpretation |

Extensions are case insensitive. Only these four suffixes are supported.
A conventional two- or three-column FRD or ZMA can omit its header.
A suffix supplies a convention. It cannot prove absolute calibration, a
shared level or timing reference, or whether the exporter normalized a
curve. A headerless relative curve can look identical to an SPL curve.
Verify the exporter's quantity and reference before using the data.
No value range is used to infer type.
An explicit `measurement_type` overrides the suffix. Contradictory column
labels cause an error. Re-export unsupported units in canonical form.

For generic text, a recognized SPL or ohm label can establish the type when
only one kind is present. Automatic interpretation requires frequency,
magnitude and optional phase in that order with supported labels. A file
without a header requires both `measurement_type` and `columns`.
Reordered or additional fields require explicit mapping. A bare magnitude
in dB does not establish acoustic SPL. Electrical dB, linear amplitude, kHz,
radians and normalized responses are unsupported. No unit conversions,
calibration or reference assumptions are applied.

### Explicit interpretation

For an impedance CSV with a header such as
`Phase (deg);Run;Impedance (ohm);Frequency (Hz)`, use the following mapping.

```python
from loudspeakerstudio.io import ColumnMapping, ImportSettings, MeasurementType

settings = ImportSettings(
    measurement_type=MeasurementType.IMPEDANCE,
    columns=ColumnMapping(frequency=3, magnitude=2, phase=0),
    delimiter=";",
    decimal_separator=",",
    header=True,
)
result = import_measurement(Path("impedance.csv"), settings)
```

Column indices are **zero-based**, non-negative and distinct. They must
exist in the table. An explicit mapping selects only its named columns.
It cannot change the units of the selected fields. For example, an
additional voltage channel can be excluded, but selecting it as SPL fails.
The same applies to a commented declaration, even with an explicit type,
delimiter and mapping. No confirmation authorizes a unit conversion.
Use `phase=None` only when intentionally excluding phase. Unselected fields
may contain text. Every record must have the same number of fields, including
unselected fields. An empty, malformed or missing selected phase fails the
import even if other rows have valid phase.

## Text conventions and detection

- Strict UTF-8 is the default, with or without a UTF-8 BOM. Select
  `encoding="cp1252"` or `encoding="latin-1"` explicitly for those exports.
  There is no lossy fallback. Use LF or CRLF and one record per line.
- Empty lines and space-only lines are skipped. A row containing only tab
  separators represents empty fields. Whole-line comments start with
  `*`, `#` or `//` after optional indentation. Inline comments are unsupported.
  A semicolon is a field separator.
- Marked and unmarked column declarations, including
  `* Data: Frequency (Hertz), SPL (dB), Phase (degrees)`, are checked as
  headers with the same label normalization and role checks. A marked
  header may use a different separator from its data. Quoted CSV names,
  compact labels and short forms such as `# F(Hz) Z(Ohm)` are significant.
  Only one column declaration is allowed, including after the preview window.
- A comment such as `# Frequency response measurement` is descriptive.
  A recognizable list of measurement columns, a standalone physical unit,
  or a quantity declaration such as `// Measurement type: Impedance`
  can invalidate the interpretation. Standalone type declarations must
  agree with the explicit type or conventional suffix. For a generic file
  with such a declaration, supply the type explicitly. Unknown scales or
  conflicting declarations cannot be cleared by a later compatible header.
  The checks are deliberately conservative. For instance, a mention of
  kHz in prose can require a clearer export. Arbitrary prose cannot
  establish calibration or metadata.
- At most one column header is supported. For an unmarked first record,
  `header=None` recognizes text labels from the vocabulary below.
  `header=True` explicitly declares a label row. `header=False` treats the
  first unmarked row as data. Marked declarations are always checked.
  The parser never searches forward for the first row that happens to parse.
- Set `delimiter` to `"whitespace"` for runs of spaces, `"\t"` for tabs,
  `","` or `";"`. Without a setting, detection examines the first unmarked
  record. Tabs take priority, then semicolons. A single block containing
  commas, comma-separated labels, quoted CSV fields or commas next to spaces
  indicate comma separation. Embedded decimal commas in separate space
  fields are supported. Select the delimiter explicitly for unusual quoting.
  Tabs, commas and semicolons preserve empty fields and support ordinary
  single-line CSV double quoting. Multiline records and mixed delimiters
  are unsupported.
- A comma delimiter requires decimal points. Otherwise each file can use
  a point or comma consistently across the selected columns. Mixed marks
  are rejected even after the preview. Signs, varying precision and
  scientific notation are supported. An integer-only file defaults to a point.
- Values with three decimal places are ordinary measurements when the
  file supports that reading. For example, `6.00000 43.987 -153.123`
  uses points. Repeated fractional values or consistent marks in multiple
  columns also support a decimal reading. FRD and ZMA accept conventional
  decimal points. The importer never strips punctuation to scale a value.
- Export without thousands separators. An isolated `1,000` with integer
  companions or a single column of `1,000`, `2,000` can still be ambiguous.
  If these mean one and two, choose **Advanced settings → Decimal → Comma**.
  If they mean one thousand and two thousand, export as `1000` and `2000`.
  Use **Point** for a confirmed decimal point. Explicit choices take
  priority and every value must match. Some grouped series are
  indistinguishable from decimal data.
  For headerless comma or space data such as `20,100,0` or `1 000 85`,
  confirm the delimiter when the first two fields resemble a grouped
  frequency. A column choice alone does not confirm the delimiter. Some grouped
  values are indistinguishable from separate columns. Export without grouping.

### Column labels

Matching ignores case, spaces, underscores, parentheses, square brackets
and magnitude bars. Ω and ° are recognized. Examples include
`Freq(Hz) SPL(dB) Phase(deg)` and `Hz;|Z| [Ω];Phase [°]`.

| Role | Recognized forms after normalization |
| --- | --- |
| Frequency | hz, frequencyhz, frequencyhertz, freqhz, fhz |
| Acoustic | spl, spldb, dbspl, spldbspl, leveldbspl |
| Impedance | ohm, ohms, zohm, zohms, impedanceohm, impedanceohms, magnitudeohm, magnitudeohms |
| Phase | deg, degrees, phasedeg, phasedegrees, phaseangledegrees |

The conventional formats or an explicit type also allow bare
`Frequency`, `Freq`, `F`, `Phase` and, for impedance, `Impedance` or `Z`.
`Mag` and `Magnitude` require a conventional format or both type and mapping.
For generic identifiers, supply `header=True`, type and mapping after
checking the source units. The accepted identifiers are `X`, `Y`, `CH`,
`Channel`, `Col`, `Column`, `Field`, `Value` and `Data`, optionally numbered
as in `CH2`, `Column 2` or `Field_3`. Use a delimiter such as a semicolon
for names containing spaces. Space-delimited names must be single fields
except for bracketed units and `dB SPL`.

The importer accepts only the supported labels for each selected role or
the generic identifiers above with explicit interpretation. This prevents
unsupported units from being treated as arbitrary channel names. Examples
include kHz and MHz, Pa and mPa, V and mV, A and mA, kΩ, electrical dB,
relative or normalized dB and phase in radians. A bare dB label cannot
establish the SPL reference. Recognition is limited to common declarations
and does not implement a general unit or natural-language parser.

## Numerical and physical validation

Selected numbers allow an optional sign, ordinary decimal notation and
scientific notation with `e` or `E`. A decimal comma is replaced only inside
a validated numeric token and must be followed by digits.
Decimal and scientific literals round to float64.
Plain integer literals must be exactly representable. The parser checks
the original significand so nonzero values rounded to zero fail even for
SPL and phase. Finite representable subnormals are allowed. Non-finite
values and overflow fail.

The [domain measurement rules](../development/architecture.md#original-measurements)
apply after conversion. Frequencies must be positive and strictly increasing,
including after rounding. Impedance magnitudes must be positive. Import
preserves the original grid, values and phase wraps. Missing phase is
`None`. A supplied zero remains a measured value. Check whether an exporter
uses zero as a placeholder before using the data. Magnitude alone cannot
define complex impedance or establish coherent acoustic summation.
No data is repaired, reordered, normalized, interpolated, extrapolated,
smoothed or phase reconstructed.

## Metadata and source retention

Pass a `MeasurementMetadata` from `loudspeakerstudio.models` as `metadata`
for distance in meters, reference, notes or a recorded original filename.
If that filename is absent, the model receives the actual basename.
The separate source always retains its own filename and original bytes,
including comments, encoding and line endings. A supplied filename can
therefore differ from the file read. Unknown distance, reference and notes
stay `None`. For acoustics, supply `angle_deg` and `plane` independently
using degrees and `MeasurementPlane.HORIZONTAL` or `MeasurementPlane.VERTICAL`.
Both default to `None`. Electrical files reject either direction setting.
Single-file import never infers direction or reference from a filename or
comment. Only batch import proposes filename angles.

Desktop imports keep the filename, original bytes and interpretation
choices on the measurement through `metadata.origin`. Its `interpretation`
pairs retain the type, encoding, delimiter, decimal separator, header,
column indices and angle choice. An `auto` entry records that detection
was requested. The effective angle and plane are on the acoustic record.
These data remain available in memory without an external path.

## Single-file diagnostics

Read `error.diagnostic` or `preview.diagnostic` for the code, filename,
message and, where applicable, one-based physical line, one-based column
and the problematic token. The codes are `access`, `encoding`, `configuration`,
`format`, `columns`, `structure`, `number` and `domain`. For example, an empty
third field on line 8 gives `number` at line 8, column 3. A repeated frequency
gives `domain` at the second occurrence. Correct the source or the settings
and validate the complete file again.

## Format references and limits

These are documented exporter and importer conventions. No single normative
specification covering all variations was identified.

- [Speakerbench file documentation](https://speakerbench.com/doc/file_docs.html)
  shows FRD and ZMA examples with asterisk headers, Hz, SPL or impedance
  in ohms, and phase in degrees.
- [Room EQ Wizard measurement import](https://www.roomeqwizard.com/help/help_en-GB/html/dataimport.html)
  documents two- and three-column data, optional phase, common delimiters
  and nonuniform ascending frequency points.
- [VituixCAD help](https://kimmosaunisto.net/Software/VituixCAD/VituixCAD_help_30.html)
  describes headerless tab-separated FRD and ZMA exports and different
  possible magnitude units. Verify the source quantity before import.

The restricted label vocabulary, strict row policy, one-row minimum, extra
comment markers, encoding choices, preview limit and ambiguity checks are
LoudspeakerStudio decisions. Compatibility with every vendor variant is
outside this scope. The tests use independently constructed examples.

## Acoustic batches

A batch represents newly selected measurements for **one driver in one
plane**. Always pass a `MeasurementPlane`. No filename or directory name
selects a plane. Import electrical impedance separately with
`import_measurement`. These examples use local files and no GUI.

### Directory selection

For a directory named `horizontal` containing `HT_-30.frd`, `HT_0.frd` and
`HT_15.frd` with valid acoustic data, the following imports all three.

```python
from pathlib import Path

from loudspeakerstudio.io import import_batch, preview_directory
from loudspeakerstudio.models import DriverDefinition, MeasurementPlane

batch = preview_directory(Path("horizontal"), plane=MeasurementPlane.HORIZONTAL)
for item in batch.files:
    print(item.index, item.path.name, item.angle_deg, item.diagnostics)
result = import_batch(batch)
assert result.angles_deg == (-30.0, 0.0, 15.0)
driver = DriverDefinition(acoustic_measurements=result.measurements)
```

Discovery examines direct directory entries only, ordered by
`(name.casefold(), name)`. Regular files with FRD, TXT or CSV suffixes
are selected case-insensitively. Links to regular files are followed.
Subdirectories, special files and other extensions including ZMA are
listed in `batch.skipped`. A supported suffix makes a file a candidate.
An unrelated TXT file or a CSV identified as impedance blocks acceptance
until the caller explicitly excludes it. The batch never assumes that all
generic text files contain acoustic data.

`preview_batch(paths, plane=...)` takes an iterable of paths in selection
order. It retains explicitly selected unsupported files as errors. Both
functions capture readable candidates immediately. Each `BatchFile` has
a stable zero-based `index`, `path`, captured `source` when available,
`settings`, individual `preview` when possible, and `diagnostics`. Use the
index for edits, including when two directories have the same basename.
Indices survive exclusions and can differ from tuple offsets.

### Native DATS impedance tables

Select impedance and open the complete Dayton Audio Test System text
export. Keep its identification line and the Freq / Impedance / Phase
header. The importer recognizes parameter rows before the header but
does not apply them to the driver. Measurements are in Hz, ohms and degrees.
Only the measured table is imported. A malformed header or data row
requires a corrected export. The file line number includes the preamble.
A CLIO-compatible conversion is a separate format.

### Filename angles and corrections

Space-separated angles use a restricted driver token immediately before
the final number. For example, `HT 00.txt`, `Project TMT -15.frd` and
`Woofer +120.txt` give 0°, −15° and 120°. HT, MT, TT, TMT, BB,
Tweeter, Midrange, Woofer, Midwoofer, Subwoofer, Hochtöner, Mitteltöner
and Tieftöner accept one to three ASCII digits within ±180°. Review
ambiguous names, duplicate directions and mixed series before importing.
A number alone after an arbitrary model name does not identify a direction.

The existing underscore convention is independent of the above limits.


`angle_from_filename(filename)` examines the entire suffix after the last
underscore of the basename with its final extension removed. The grammar
is `[+-]?[0-9]+` with ASCII digits, any number of leading zeros and no
spaces. For example, `Tweeter_01_Horizontal_120.frd` gives 120°,
`HT_+005.frd` gives 5° and `HT_-30.frd` gives −30°. Earlier digits have no
effect. `HT15.frd`, `HT_15_extra.frd`, `HT_final.frd` and `HT_2.5.frd`
remain unresolved. Integers without an exact finite float64 representation
also require review. The batch API assigns no fallback. The desktop applies
the single-file default described above.

`inferred_angle_deg` keeps the filename candidate. `explicit_angle_deg`
takes precedence, including an explicit zero. `angle_deg` is the effective
angle. Supply fractional angles explicitly. Passing `None` to `with_angle`
restores detection. Invalid explicit values block import.

For a file without a usable suffix, review its position before assigning
the known angle. The following assumes a measured position of −7.5°.

```python
from pathlib import Path

from loudspeakerstudio.io import import_batch, preview_batch
from loudspeakerstudio.models import MeasurementPlane

batch = preview_batch([Path("HT_final.frd")], plane=MeasurementPlane.VERTICAL)
corrected = batch.with_angle(0, -7.5)
result = import_batch(corrected)
assert result.entries[0].source is batch.files[0].source
assert result.angles_deg == (-7.5,)
```

The existing model accepts finite degree coordinates without a prescribed
range or physical sign convention. There is no clamping or wrapping.
−180° and +180° are distinct, as are 0° and 360°. Values outside common
sweep ranges remain unchanged. Exact equality of stored angles defines a
collision in the selected plane. Thus `_0`, `_00` and `_-0` collide.
The same coordinate can occur independently in the other plane.

Under a periodic angular convention, numerically distinct angles such as
−180° and +180° or 0° and 360° may represent the same physical direction.
Import preserves both coordinates. Before angular integration or calculations
of sound power or directivity, establish the applicable convention and
account for equivalent directions to avoid weighting them twice.

### Settings and proof of origin

Both selection functions accept shared `settings=ImportSettings(...)`.
Each file starts with those explicit choices, including any supplied
metadata or angle. Use shared physical metadata only when independently
known to apply to every selected file. A shared angle on multiple files
will produce duplicates. Any explicitly configured plane must agree with
the selected plane.

`batch.with_settings(index, settings)` replaces the **entire** configuration
for that file. To keep the other shared choices, use
`batch.with_settings(item.index, replace(item.settings, delimiter=";"))`
with `replace` from `dataclasses`. Use `with_angle` to change only the angle.
Both operations return a new preview and recheck conflicts. No operation
rewrites the input file or modifies an earlier preview.

Use `batch.review_selection(settings, existing=...)` to review a subset
in one pass. Supply a mapping from original integer indices to complete
`ImportSettings` for the included files. Reuse the initial batch to
reinclude a file without reading its path again.

The embedded single-file preview retains its provisional settings.
Reusing `item.preview.settings` as shared or individual settings preserves
automatic detection. Confirm only a reviewed field via `.explicit` as in
[the single-file workflow](#carry-choices-from-preview-to-import).
A filename-derived angle is recorded in `entry.settings.inferred` as
`angle_deg` on success. A manually assigned angle is explicit. The batch
plane is always an explicit choice.

### Conflicts and atomic acceptance

Pass `existing=driver.acoustic_measurements` to either preview function
to check occupied positions. Only fully identified positions participate.
Previously stored measurements are never replaced or added to the result.
Repeated selections of the same file are detected using filesystem device
and file identifiers when available, otherwise by path. Equal data or equal
basenames alone do not establish file identity.

For two files recording the same position, the caller can explicitly
exclude one after review. This example assumes the first file was chosen
as the original to retain.

```python
from pathlib import Path

from loudspeakerstudio.io import BatchImportError, import_batch, preview_batch
from loudspeakerstudio.models import MeasurementPlane

paths = [Path("HT_0.frd"), Path("HT_00.frd")]
batch = preview_batch(paths, plane=MeasurementPlane.HORIZONTAL)
try:
    result = import_batch(batch)
except BatchImportError as error:
    if {issue.code for issue in error.diagnostics} != {"duplicate_angle"}:
        raise
    result = import_batch(error.preview.excluding(1))
assert result.angles_deg == (0.0,)
```

`batch.diagnostics` aggregates file and collection errors. In addition
to the [single-file diagnostics](#single-file-diagnostics), check for
`empty`, `unsupported_type`, `unresolved_angle`, `plane_conflict`,
`duplicate_source`, `duplicate_angle` and `existing_angle`. Read failures
use `access`. Use `error.preview.files` to associate diagnostics with
selection indices and original source locations.

A preview samples at most five data rows per file. Only `import_batch`
can accept the selection. It checks the complete sources, collects failures
across files and raises `BatchImportError` without any partial result if a
problem remains. All retries on the captured selection use the same bytes,
even if files change or disappear. Start a new selection to read revised
files or retry an access failure. Exclusion is always explicit.

### Coverage and scientific limits

`BatchImport.entries` contains one `AngularImport` per selected source in
ascending numeric angle order with its original index, source, resolved
settings and acoustic measurement. `measurements` exposes the same domain
objects in that order. `angles_deg` and `has_zero` describe actual coverage.
Irregular spacing, missing zero, different frequency grids and missing
phase are valid. No position or phase is generated and no sample is altered.

`distances_m` and `references` report distinct metadata values. Multiple
known values reveal differences and `None` indicates missing information.
Inspect individual metadata for details. Equal labels or distances do not
prove compatible amplitude, calibration or timing references. Successful
import alone cannot establish suitability for coherent summation or
directivity analysis.

## Check the recording before summing

- Export Hz, dB SPL or ohms, and phase in degrees. Correct conflicting
  labels in the export. Radians and cycles are unsupported.
- Check equivalent directions such as 350° and −10°. Matching copies can
  supply a direction once. Resolve different readings for the same
  direction before using it. Original labels remain visible in Drivers.
- Check distance, level calibration and time origin across recordings.
  A matching label alone cannot establish compatible measurement conditions.
- If the phase warning appears, inspect the original sampling density and
  delay. A sparse trace can hide entire turns. When the source really
  supplies continuous phase, export it with the comment
  `* Phase: unwrapped`. Declaring wrapped data unwrapped cannot recover
  missing turns. Old recordings retain their stored interpretation.
- For a passive driver, check calibration, wiring and phase if the real
  part of the measured impedance is negative. The warning leaves the
  measured load intact.

See [measurement checks and limits](../science/audit-measurements.md).
