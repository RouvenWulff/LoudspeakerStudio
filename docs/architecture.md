# SonicForge architecture

The packages under [`src/sonicforge/`](../src/sonicforge/) establish the
dependency boundaries for SonicForge.
Keep package imports free of startup work such as creating a Qt application,
opening a database or loading a project.

The [product requirements](product-requirements.md) define the initial
measurement-based workflow. Keep the boundaries below as workspaces are
added. Avoid abstractions or placeholder implementations for deferred features.

## Responsibilities and dependency direction

The last column lists the other SonicForge packages each package may import.
Read each row from left to right. Each name is relative to `sonicforge`.

| Package | Responsibility | Allowed internal imports |
| --- | --- | --- |
| `ui` | Handle user input and display results with PySide6 and PyQtGraph. | `application`, `models` |
| `application` | Manage project state and coordinate loading, calculation and saving. | `models`, `simulation`, `persistence`, `io` |
| `simulation` | Compute numerical and electroacoustic results with NumPy and SciPy. | `models` |
| `persistence` | Store and retrieve native projects and local user libraries. | `models` |
| `io` | Validate and convert external measurement and exchange formats. | `models` |
| `models` | Define platform-independent data, physical quantities and their constraints. | None |

Keep shared domain data in `models` so results can travel back to callers
without reverse imports. Keep Qt types, database records and file formats out
of these models. The application coordinates operations that span packages.

### Original measurements

`sonicforge.models` exposes `AcousticMeasurement` and `ImpedanceMeasurement`.
Each stores its own frequency grid in Hz, levels in dB SPL or impedance
magnitudes in ohms, and optional phase in degrees. These units preserve the
measurement representation before any conversion for simulation. Frozen
objects store samples in immutable byte buffers and expose read-only NumPy
`float64` views. The buffers are private in-memory data, independent of any
future file format.

Samples, angles and distances use `float64` precision. Floating-point inputs
may round during conversion. The precision and range of NumPy `longdouble`
depend on the platform and can match those of `float64`. Integer inputs must
retain their exact value. Reject non-finite inputs, overflow and non-finite
results. Validate dimensions, lengths and physical constraints on the converted
values. Frequencies, impedance magnitudes and distances must remain positive.
Frequencies must still increase strictly, even when rounding would merge two
distinct input frequencies.

Unknown fields remain `None`, including the optional `MeasurementMetadata`,
measurement distance, acoustic angle and `MeasurementPlane`. A missing phase
precludes coherent acoustic summation or use as a complete complex impedance.
A measured zero-degree phase is valid data. Compatibility of references across
measurements requires separate checks before simulation.

### Driver definitions and measurements

`DriverDefinition()` creates an empty, valid definition with a generated
`definition_id`. Manufacturer, model, classification and notes are optional
text. Classification has no effect on driver behavior. Optional
`ThieleSmallParameters`, acoustic measurements and a single optional
`ImpedanceMeasurement` can be supplied independently. DC resistance never
stands in for measured impedance. Validity does not imply that a particular
simulation has sufficient data.

`acoustic_measurements` takes an ordered sequence and retains its entries in
an immutable tuple. Only a known plane **and** a known angle identify a
position. Reject a repeated pair using exact equality of the stored degree
values. Positive and negative zero coincide within one plane. Horizontal and
vertical zero remain distinct. Retain every partially identified record in
input order without assigning missing coordinates. No angular grid, on-axis
sample or common frequency grid is required.

### Manual Thiele-Small data

The fields follow the [Klippel linear parameter definitions](https://docs.klippel.de/db-lab/latest/transducer-parameter-identification/lpm/lpm.html)
with SI units. For [maximum linear excursion](https://www.daytonaudio.com/images/resources/UM12-22-Review-2.pdf#page=6)
enter the one-way magnitude from rest. No peak-to-peak conversion or excursion
limit calculation is performed.

| Fields | Quantity | Unit |
| --- | --- | --- |
| `fs_hz` | Resonance frequency | Hz |
| `re_ohm`, `le_h` | DC resistance, voice coil inductance | Ω, H |
| `qms`, `qes`, `qts` | Mechanical, electrical and total quality factors | Dimensionless |
| `vas_m3`, `sd_m2` | Equivalent compliance volume, effective diaphragm area | m³, m² |
| `mms_kg`, `cms_m_per_n` | Moving mass including air load, suspension compliance | kg, m/N |
| `rms_kg_per_s`, `bl_n_per_a` | Mechanical resistance, force factor magnitude | kg/s, N/A |
| `xmax_m` | Maximum linear excursion, one way | m |

All fields default to `None`. Use the same finite float64 conversion as for
measurements. Require positive values for resonance, resistance, quality
factors, volume, area, mass, compliance and force factor magnitude. Accept
explicitly reported zero inductance or zero linear excursion as non-negative
magnitudes distinct from unknown values. Reject any nonzero parameter that
rounds to zero in storage. Check fields independently to preserve rounded
specifications. No parameter is derived or reconciled.

### Project driver instances

`ProjectDriver(name=..., definition=...)` requires a nonblank display name
and holds the immutable definition directly. Names may repeat. Each new
instance gets its own `driver_id`. Both identifier fields accept non-nil UUIDs
and default to newly generated UUIDs. Use `dataclasses.replace` for edits to
retain identity. Replacing a definition leaves existing references unchanged.
A future library copy can assign a fresh project definition ID and share
immutable measurement objects without copying sample buffers or retaining a
live link to a library entry.

For now, each instance carries a separate immutable `DriverSimulationSettings`
value in `settings`. Defaults are `Polarity.NORMAL`, 0 dB level adjustment,
0 s manual time offset and no target distance. `Polarity.INVERTED` and signed
finite adjustments are supported. A positive finite `target_distance_m` in
meters records a requested correction. `None` disables it. The original
distance may remain unknown. No setting changes the original data. The
correction method, timing implications and ownership across versions remain
open.

## Project data and ownership

Represent these distinctions in `models` independently of the storage schema.

| Scope | Data |
| --- | --- |
| Project | Driver definitions, immutable original measurements and metadata, crossover versions, active version and persistent version numbering |
| Crossover version | Stable identity independent of its name, schematic, explicit electrical connections, component values and tolerances |
| Driver instance | Simulation settings applied to the original data during calculation |
| Diagram instance | Project display configuration, including type, axes, smoothing, visible curves and comparison version selections |

Keep electrical connectivity independent of drawing coordinates. The solver
must be able to use the connections without interpreting wire crossings,
symbol positions or Qt objects. Duplicating a version must isolate its
editable circuit data while preserving access to shared project measurements.

**Proposal.** Scope driver instance settings to each crossover version.
Before fixing the schema, resolve the [ownership questions](product-requirements.md#crossover-versions)
around shared driver edits, instance identity and settings. Keep display
settings separate from all simulation inputs.

## From import to display

1. The UI supplies the file selection and measurement plane. `application`
   asks `io` to parse and validate external data. Present the interpretation
   for review, including uncertain columns, angles and conflicts. Preserve
   the original source data and the confirmed interpretation in the project.
   Adding a library driver instead copies the required data into the project
   through `application`, with no lasting dependency on the library.
2. For each requested calculation, `application` gathers the relevant circuit,
   measurements and simulation settings. It coordinates automatic updates
   after valid input changes and schedules expensive work outside the GUI
   thread. Keep thread management out of numerical algorithms.
3. `simulation` performs electrical and acoustic calculations, including
   phase handling, frequency alignment and supported derived metrics.
   Return unsmoothed results and report insufficient or incompatible inputs.
   Keep scientific calculations out of the editor and diagram code.
4. `application` shares results across diagrams using the same inputs.
   Keep results for different versions and tolerance cases distinguishable.
   Reuse valid results when a view changes. A comparison or tolerance overlay
   may need additional calculations if the requested results are unavailable.
5. `ui` handles layout, interaction and display-only transformations such
   as smoothing. Each diagram can render the same results differently
   without modifying them or feeding display values back into calculations.

Simulation functions take explicit in-memory inputs and return data. They
must run without Qt, a display, application state, a database or filesystem
access. Convert units at input and output boundaries. Use SI units internally
and document any numerical exceptions, phase conventions and amplitude
definitions.

## Cross-platform design

Target macOS on Intel and Apple Silicon, Windows and Linux. Use `pathlib` for
paths and isolate platform-specific directory selection from the models and
calculations. Keep display scaling and theme handling in `ui`. Verify each
target separately before claiming support.

## Future persistence

Keep projects and user libraries available offline. SQLite is the planned
storage engine for local libraries. Keep database queries, transactions,
schema versions and migrations within `persistence`. External format changes
should affect `io` independently of native project storage.

Use the [project contents and restoration requirements](product-requirements.md#projects-and-external-data)
as the contract for native persistence. Store shared data at project scope
without unnecessary per-version copies. Keep application preferences separate.
The proposed ZIP-based `.sfp` container remains undecided.

Validate stored and imported data before use, including internal references
and format compatibility. Never execute content from a file. Saving must
protect a previously valid project against failed writes. Document which
simulation-engine versions can reproduce saved projects.

## Testing

Follow the [local setup](../README.md#local-development) and run
`python -m pytest` from the repository root. The initial tests import each
package and check the modules loaded by importing `sonicforge.simulation`
in a fresh interpreter. This check covers startup imports only.

As features are added, test each responsibility separately.

- Test models and calculations without Qt. Document the equations, sources
  and assumptions behind each algorithm. Use independently derived reference
  values, explicit tolerances, boundary cases and invalid inputs.
- Test application workflows with in-memory data. Exercise persistence and
  file conversion with temporary files and databases, including round trips,
  malformed input, failed saves and schema upgrades. Reopen projects without
  their source files or library and check version isolation and numbering.
- Check that display-only changes preserve shared results and do not repeat
  existing calculations. Test electrical connections independently of layout.
- Use pytest-qt for interaction and rendering checks. Run integration tests
  on each target platform and record which environments were verified.
