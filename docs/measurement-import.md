# Single-file measurement import

Use `loudspeakerstudio.io` to read one acoustic frequency response or one
electrical impedance measurement. The API works without a GUI, project,
database or simulation. No import controls are available in the desktop shell.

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

A future dialog can display the detected values and mark them as provisional.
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
- A comma delimiter requires decimal points. Otherwise the first selected
  fractional field establishes the decimal mark unless configured. Mixed
  marks are rejected. An integer-only sample leaves an unknown mark open.
  A completed integer-only table defaults to a point.
- Thousands separators are unsupported. In automatic mode a token such as
  `1,000` in a semicolon table could mean one or one thousand. Confirm the
  decimal mark or remove grouping at the source. This guard covers one to
  three nonzero-leading integer digits followed by three fractional digits
  without an exponent. Conventional FRD and ZMA decimal points are accepted.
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

The [domain measurement rules](architecture.md#original-measurements)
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
No filename suffix or free-text comment supplies a direction or reference.

Future application code can reuse this API for each file after selection
and review, keeping the bytes and resolved settings alongside the domain
measurement in a self-contained project. Simulation will not need an
absolute source path. The current API is in-memory only. Batch handling,
angle extraction, project storage and graphical mapping are outside its scope.

## Diagnostics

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
