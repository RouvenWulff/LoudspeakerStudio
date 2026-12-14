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
