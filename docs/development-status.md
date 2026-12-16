# Development status

## Handover to the Intel iMac

Phase 6.2 is complete and approved. The next development session will
continue on the Intel iMac (macOS x86_64, Python 3.13.3). Phase 6.3 —
Interactive Wiring is next and has not started.

Read [AGENTS.md](../AGENTS.md) and check `git status --short --branch`.
On clean local `main`, run `git pull --ff-only origin main` and re-read
any updated instructions and handover notes. Preserve local changes and
skip the pull if dirty. Stop on unexpected divergence or conflicts.
Use the iMac clone's own `.venv`. The ARM64 results below apply to the
MacBook Air. No full rerun is needed just to resume work.

For [Phase 6.3](product-requirements.md#direct-wiring-planned-for-phase-63),
start wiring directly from a terminal or junction without W or a Wire tool.
Keep body selection and placement separate. Crossings and coincident
terminals alone never create connections. See the [architecture](architecture.md)
and [UI guidelines](ui-design-guidelines.md). Phase 4.4 comparison with
VituixCAD and measured loudspeakers remains pending and does not block
schematic editor development.

## Committed milestones

| Completed work | Git reference |
| --- | --- |
| Python tooling, modular package layout and cross-platform CI configuration | `cee4887`, `8fad702`, `6424f7e`, `6a2185e` |
| Immutable measurements, drivers, settings, circuits and crossover versions through Phase 1.5 project integration | `4b20472` through `7c31375` |
| Desktop shell, in-memory project and version management, themes and About dialog | `38a01b9`, `6349af7` |
| Single-file acoustic and impedance import, atomic acoustic batches and angle validation | `bddd78e`, `2cf1932` |
| Drivers workspace with validated property editing | `6c06c55` |
| [Measurement review, import, replacement, removal and plotting](measurement-import.md) in Drivers | `6eeeb1c` |
| Drivers refinements and interactive measurement diagrams (2.5.1 and 2.6) | `8e727cc` |
| Complex impedance and passive electrical component foundations (3.1) | `8a2d510` |
| Frequency grids, common coverage and complex impedance interpolation (3.2) | `05751ae` |
| Electrical network solver using modified nodal analysis (3.3) | `0c1dc41` |
| Electrical transfer functions and system input impedance (3.4) | `9da0b3b` |
| Individual acoustic driver transfer functions (4.1) | `ad868d6` |
| Coherent acoustic summation (4.2) | `ae8fa58` |
| Simulation results and synchronized diagram tools (4.3 and 4.3.1) | `32aeb3c` |
| [Portable project persistence foundation](project-format.md) (5.1) | `e9fb22f` |
| Desktop file management and compact measurement import dialogs (5.2) | `c420287` |
| Schematic editor foundation and version-specific graphical layouts (6.1) | `584e3b9` |

## Phase 6.2 — Interactive Component Placement (completed and approved)

The [five placement tools](product-requirements.md#single-shot-placement)
support one-shot insertion, snapped previews, selection, movement, two-state
rotation and deletion. The approved defaults are 1 Ω, 1 mH and 10 µF.
Sources are protected. A directly attached Ground follows its source
and remains separately editable. New parts are open and drivers unassigned.
[Session transactions](architecture.md#schematic-geometry-and-rendering)
validate the version and preserve schema 2 and schema 1 reading.

The owner completed native visual and functional review and approved
Phase 6.2 including all refinements. Toolbar clicks, shortcuts and direct
drag placement share one confirmation path. The R/L/C/G/D toolbar uses
a simplified driver icon. Previews retain the full symbol. New drivers
face right with positive above negative. Rotation preserves
[legacy angle pairs](architecture.md#schematic-geometry-and-rendering).
The localized voltage (e.g. 2,83V) appears below the attached Ground.
Dense layouts may need manual spacing between values and nearby symbols.

Only local wire ends are adjusted. Unsafe bends reject the edit. There is
no obstacle avoidance, value editing, driver assignment, source insertion
or undo history. Loaded source-less versions remain source-less. Direct
terminal wiring without W or a Wire tool remains planned for Phase 6.3.

Full macOS ARM64 offscreen validation with Python 3.13.18 and warnings as
errors covered 1,273 cases (1,263 retained and 10 new). 1,265 passed,
eight existing extended-precision cases skipped and none failed. Ruff,
formatting, strict mypy, dependency and Git whitespace checks passed.
Synthetic two-way and three-way edits preserved cached results on graphical
changes and invalidated them for open parts. Both themes were inspected at
minimum size with enlarged text and 2× offscreen scaling. With a series
inductor or capacitor connected directly at the positive terminal, its
value and the source voltage remained separate. Legacy short Ground returns
also have a regression test. The toolbar and driver drag preview were
inspected in both themes at 1× and 2×. A zoomed drop over a wire preserved
the existing routes, junctions and electrical nodes.

Outstanding platform checks include physical mouse wheel zoom,
middle-button panning and toolbar drag placement on the Intel iMac.
Phase 6.2 validation on Intel macOS, Windows and Linux remains open.
Use `python -m loudspeakerstudio` for the workspace and
`python -m loudspeakerstudio.dev_schematic` for connected examples.

## Phase 6.1 — Schematic Editor Foundation (completed and approved)

The owner approved version-local immutable layouts and [schema 2](project-format.md)
with schema 1 reading. Only the application session seeds new blank designs
with a grounded 2.83 V RMS source and an open positive terminal. The
[schematic view](architecture.md#schematic-geometry-and-rendering) shows
six vector symbols, labels, explicit junctions, routes and independent
Ground symbols sharing one reference. Selection, pan and zoom are transient.
Legacy projects show an unrouted inventory and retain the original circuit.
Save As preserves a separate copy for older applications.

The owner completed native visual and functional review and approved the
compact layout, source arrangement and navigation, including the final
upper and left boundaries. The 100% grid uses
15 logical pixels and 60 between terminals. New designs start with the
source at the upper left, its RMS value alone visible and Ground directly
attached to the negative terminal. Previous routed layouts are unchanged.
Both earlier schema 2 test archives retained byte-identical member contents
on resave. No migration or change to electrical topology was needed.

Pan and zoom now stop at the initial top and left edges, allowing extra
space for existing content outside the opening view. Limits belong to
the view only. Offscreen checks covered both themes at minimum window
size and 2× scaling, immediate drag reversal, diagonal scrolling, pinch
and wheel zoom, negative coordinates and workspace changes.

Run `python -m loudspeakerstudio.dev_schematic` and switch between Two-way
and Symbols for native inspection. Zoom out for the full sheets. Phase 6.2
adds placement and movement. Property editing and undo/redo remain pending.
Direct wiring without a Wire tool is planned for Phase 6.3.

Full offscreen validation on macOS ARM64, Python 3.13.18, with warnings as
errors covered 1,232 cases (1,227 retained and five new). 1,224 passed,
eight existing extended-precision cases skipped and none failed. Ruff,
formatting, strict mypy, dependency and Git whitespace checks passed.
Two-way and three-way acoustic responses and system impedance survived
graphical round trips bit for bit. Empty and populated files written by
Phase 5.2 also opened without inserted components.

Offscreen review covered both themes, all rotations, the minimum window,
enlarged fonts, 2× scaling and synthetic two-way and three-way drawings.
Synthetic Qt tests covered pointer-anchored wheel and pinch zoom, middle
and Space drag, two-axis scrolling, gesture overlap and view preservation.
Physical mouse wheel zoom and middle-button dragging on the Intel iMac
still need verification. Qt may report ambiguous scroll events
as described in the [UI guidelines](ui-design-guidelines.md#engineering-grids-and-plot-ranges).
Phase 6.1 validation on Intel macOS, Windows and Linux remains outstanding.

## Phase 5.2 — Project File Management and UI Integration (completed and approved)

[Desktop file management](product-requirements.md#phase-52-project-navigation-and-import-dialogs)
uses the existing schema 1 API. Startup and New Project open Drivers.
Open and Open Recent validate files and restore the active version in
Crossover. Save and Save As preserve the workspace and project name.
The session tracks the associated file, edits and reference confirmations.
Pending edits are completed before saving. New, Open, Open Recent, Close
and Quit protect unsaved changes. The ten most recent paths and the last
directory are local preferences. Compact acoustic and impedance import
dialogs adapt to batch size and advanced parsing settings.

On macOS ARM64 with Python 3.13.18, the full offscreen suite with warnings
as errors covered 1,186 cases (1,156 retained and 30 new). 1,178 passed
and eight existing extended-precision cases were skipped. Ruff lint and
formatting, strict mypy, dependency and Git whitespace checks passed.
Synthetic two-way and three-way projects reproduced acoustic totals and
system impedance bit for bit. A relocated project retained FRD and ZMA
bytes and the relative sum after removal of its source files.

Offscreen checks included both themes, minimum window size, enlarged
fonts at 2× scaling and cancellation of application quit. The owner approved
the native visual and functional review, including the macOS save confirmation.
The Python icon at development startup is an accepted packaging limitation.
File operations run synchronously. Phase 5.2 validation on Intel macOS,
Windows and Linux remains outstanding.

## Phase 5.1 — Project Persistence Foundation (completed and reviewed)

The [native file API](project-format.md) saves and restores self-contained
`.lss` snapshots using schema 1. It preserves graph identities, shared
measurements, embedded source files, exact binary64 arrays, incomplete
edits, versions and reference state. Pass the corresponding simulation
workspace to save declarations and applicable confirmations. The writer
reopens and validates its temporary file before replacement.

Full offscreen validation on macOS ARM64, Python 3.13.18, with warnings
as errors collected 1,156 cases (1,084 existing and 72 new). 1,148 passed
and eight existing extended-precision cases were skipped. Ruff lint and
formatting, strict mypy, dependency and Git whitespace checks passed.
An independent round-trip check relocated synthetic two-way and three-way
projects with level, delay and polarity edits. Frequency grids, individual
responses, totals and system impedance matched bit for bit in both versions
at 0°, 15° and 30° horizontally. Tests included detached source files,
invalid archives, stale confirmations and failed replacement. No new
Intel, Windows or Linux validation.

Local medians over seven runs after one warm-up, including temporary-file
verification and file sync on save. Each synthetic driver had 37 horizontal
and 19 vertical responses plus one impedance measurement, each with
2,048 samples, phase and embedded text. Each project had three versions.
Load excludes subsequent simulation.

| Network | File bytes | Save | Load |
| --- | ---: | ---: | ---: |
| Two-way | 15,641,565 | 55.94 ms | 16.69 ms |
| Three-way | 23,462,227 | 78.70 ms | 24.92 ms |

## Phases 4.3 and 4.3.1 — completed and approved

The owner approved the combined native visual and functional review,
including the final diagram refinements and removal of the Advanced
acoustic settings button and dialog. The separate import settings remain
available.

[Simulation results workspace](simulation-workspace.md) connects the active
project snapshot to interactive SPL and system impedance plots. Ordinary
FRD and ZMA recordings with phase need no individual configuration. One
project confirmation covers compatible excitation, level, timing and the
shortest-arc assumption for unspecified phase formats. It follows unchanged
recordings across versions and directions. New or changed recordings need
fresh confirmation. Relative design preserves imported levels and applies
the electrical ratio. Manual calibration, voltage and phase representation
controls are deferred. The scientific API retains recording declarations
and known metadata. The import dialog retains advanced parsing and column
settings. Crossover → References handles the explicit phase assumption.
Phase 5.2 saves applicable confirmations. The SPL header selects measured
direction and visible curves. Show Min/Max is a persistent global preference. Automatic fitting has been removed.

Phase 4.3.1 links cursor frequency within each workspace. The floating
readout uses a consistent format for original and interpolated values.
Global impedance extrema appear directly in the plot, including labels for off-screen values. Both tools
are independent of layout, session edits and simulation. In very small
plots the cursor takes priority over static labels. See the
[inspection rules](simulation-workspace.md#inspecting-a-curve).

Use `python -m loudspeakerstudio.dev_crossover` in the project environment
for the isolated two-way development circuit. No measurements are bundled.
The normal application still starts empty.

Extrema annotations stay in the plot, including Outside view labels.
When space runs out, hovering over Ω provides the values. Regional
readouts show one decimal place for Hz, two for dB and Ω and up to four
significant digits for phase. Interpolation retains its internal flag
without a visible prefix.

Full combined offscreen validation on macOS ARM64 with Python 3.13.18
and warnings as errors collected 1,084 cases. All 1,081 previous cases
remain, with manual declaration coverage moved to the model. Three new
import-to-References cases cover cancellation, relative simulation and
rejection of missing or ambiguous phase. 1,076 passed, eight
platform-dependent extended-precision cases skipped and none failed.
Dependency consistency, Ruff lint and formatting, strict mypy and Git
whitespace checks passed. The application calculation imports without Qt.
Offscreen checks covered both workspaces and themes, 820 × 600 and
normal sizes, 150% scaling, simultaneous cursor and extrema, and clipped
extrema. Earlier placement checks also covered larger fonts. Automated
GUI validation ran offscreen. The owner performed the native review.

The final review reused the unchanged full test run. A separate Qt-free
comparison of the application results for synthetic two-way and three-way
networks checked individual complex responses, their coherent sum and
input impedance against analytical voltage dividers and parallel branches.
All six combinations of network and horizontal direction (0°, 15°, 30°)
agreed across 958 frequencies. Maximum absolute impedance error was below
4 × 10⁻¹³ Ω.

Before the project confirmation simplification, median times in ms for one direction at 958 frequencies with synthetic loads,
phase display off, 1,200 × 780 offscreen, 30 level changes after five warmups.

| Network | Application calculation | Plot update | Event processing and diagram capture | End to end |
| --- | ---: | ---: | ---: | ---: |
| Two-way | 6.60 | 5.94 | 8.48 | 21.01 |
| Three-way | 10.76 | 7.19 | 9.10 | 27.12 |

Calculation includes grid, impedance interpolation, solve and acoustic results.
Plot update uses the current result. Capture includes the entire six-panel
widget and is not a native frame-time measurement. Medians are independent.

### Phase 4.4 — deferred real-world validation

Follow the [comparison plan](simulation-workspace.md#phase-44--deferred-validation).
Use identical files and configurations in LoudspeakerStudio and VituixCAD.
Investigate differences in references, interpolation and settings. Compare
with measured finished loudspeakers where possible. Private measurements
require explicit approval before publication. This work has not started.

## Phase 4.2 — completed and reviewed

[Coherent acoustic summation](acoustic-summation.md) combines all required
driver components at one exact plane and angle. Missing contributions block
the total. Absolute and relative scales cannot be mixed. Explicit declarations
distinguish known and assumed references. Unknown excitation requires separate
confirmation. Repeated project driver assignments require confirmation of
distinct radiators. No angular integration or UI changes in Phase 4.2.

Full offscreen validation on macOS 15.3.2 ARM64 with Python 3.13.18 with
warnings as errors collected 1,043 cases (1,022 existing and 21 new).
1,035 passed and eight platform-dependent extended-precision cases were skipped.
Dependency consistency, Ruff lint and formatting and strict mypy passed.
A separate process calculated both networks without Qt. The source path check
agreed with independent path enumeration for 1,024 five-node configurations.

Synthetic two-way and three-way filters were compared with independent complex
voltage dividers and analytical acoustic sums. On 958 frequencies and three
horizontal directions, median time per calculation over seven sets of ten
runs was 1.06 / 2.45 ms for individual responses and sums from a solved
electrical response, or 6.92 / 12.02 ms including grid, load interpolation
and electrical solution. Fixture construction was excluded. Validation with
real driver measurements remains outstanding. The caller must verify the
physical basis of all compatibility declarations.

Final review confirmed the unchanged 1,043-case suite. Independent synthetic
two-way and three-way examples included woofer impedance compensation, a
tweeter notch, signed delays, gain and inverted tweeter polarity. At 0.5,
4 and 12 V RMS across three angles, individual curves, input impedance,
total level and phase agreed with analytical references. The largest
absolute complex pressure error across 17,244 total samples was below
1 × 10⁻¹² Pa. Two project drivers sharing one definition retained separate
identities and gains without requiring duplicate-assignment confirmation.

For integration, retain the electrical response for system impedance and its
validity mask. The directional result carries individual curves, references,
diagnostics and the optional total. Acoustic phase validity is given by finite
phase samples. Only complete absolute results may be labeled as system SPL.

## Phase 4.1 — completed and reviewed

[Individual acoustic responses](acoustic-response.md) use the solved circuit,
project driver and explicit version. Project-wide gain and time offset and
version-specific polarity apply once per recording. Absolute pressure requires
explicit calibration and measurement voltage. Otherwise results are relative.
Unknown phase remains unknown. No distance correction, angular synthesis,
summation or UI integration was included in Phase 4.1.

On macOS 15.3.2 ARM64 with Python 3.13.18, the full offscreen suite with
warnings as errors collected 1,022 tests (1,000 existing and 22 new).
1,014 passed and eight existing extended-precision cases were skipped.
Dependency consistency, Ruff lint and formatting, and strict mypy passed.
A separate process calculated both networks without loading Qt.

Synthetic two-way and three-way tests compare against analytical voltage
dividers with complex loads and delayed acoustic responses on 958 points.
Using the fixtures in `tests/test_acoustic.py` with three horizontal angles
per driver, median time per calculation across seven sets of ten runs was
0.84 / 1.25 ms for acoustic processing alone and 6.70 / 10.81 ms including
grid generation, load interpolation, network solve and electrical response.
Fixture construction was excluded. Cross-recording reference checks follow in Phase 4.2.

Final review confirmed the unchanged 1,022-case suite. Independent
series/parallel calculations added shunt filters to the two-way and
three-way examples. Across 43,110 complex pressure comparisons at 0.25,
5.6 and 15 V RMS with a 2 V measurement reference, signed delays, gain
adjustments and inverted tweeter polarity, maximum relative error was
below 1.1 × 10⁻¹³. These checks used synthetic data only.

Relative amplitude and unknown timing are independent. Phase representation
does not establish timing compatibility. Coherent summation requires
explicitly compatible amplitude and timing references.

## Phase 3.4 — completed and reviewed

[Electrical response analysis](electrical-response.md) derives complex driver
voltage ratios, RMS terminal voltages, gain, phase and complete input
impedance from a single-source network result. The API preserves driver
component UUIDs and diagnostics. Zero input voltage prevents normalization.
Zero transfer yields −∞ dB and undefined phase. A solved zero current
gives infinite impedance magnitude with invalid complex value and phase.
Multiple sources remain supported by the solver alone.

On macOS 15.3.2 ARM64 with Python 3.13.18, the full offscreen suite with
warnings as errors collected 1,000 tests (973 existing and 27 new).
992 passed and eight existing extended-precision cases were skipped.
Dependency consistency, Ruff lint and formatting, and mypy passed.
An isolated Python process ran the calculation without Qt. Independent
series/parallel references verified both benchmark circuits on all 958
frequencies. Median complete runtime was 6.12 ms (two-way) and 10.69 ms
(three-way). No new results for other platforms or native GUI execution.

The final review confirmed the unchanged 1,000-case suite. Additional
two-way and three-way examples combined woofer impedance compensation
with a tweeter notch. Driver ratios, terminal voltages, input current
and impedance agreed with independent series/parallel calculations at
0.2, 2.83 and 15 V RMS across all 958 frequencies.

Validation with explicitly supplied real driver measurements remains
pending. The examples use synthetic data. No acoustic processing or
desktop integration was added in Phase 3.4.

## Phase 3.3 — completed and reviewed

The Qt-independent [electrical network solver](network-solver.md) uses
modified nodal analysis on the existing circuit and an explicit grid.
Callers supply resolved complex driver loads by component UUID. Results
include immutable RMS node and branch voltages, branch and source currents,
and series resistance assumptions.

The [product scope](product-requirements.md#simulation-and-scientific-accuracy)
prioritizes interactive passive loudspeaker crossover analysis. Preserve
extreme cases as regression checks. Explicit rejection is acceptable
when reliable results cannot be established.

- A global voltage tolerance masked a 1 A KCL error in a 1 V divider with
  10⁻²⁰ Ω and 1 Ω in series. Independent blocks sharing only ground now
  have separate solves and checks. With or without the unloaded 10¹⁵ V
  source the unrepresentable voltage drop triggers `current_balance`.
  The same diagnostic now covers both non-ground attachment points of
  the unloaded source. The smallest active source magnitude caps the
  rounding allowance within a block.
- Ordinary stamp accumulation lost a 1 S contribution in 16 of 24 orders.
  Compensated Cartesian sums, bounded reciprocal checks and local branch
  validation now give −1 A for all 24 permutations of the 1 V parallel
  network with 2⁻⁶⁰ Ω, 1 Ω and −2⁻⁶⁰ Ω. See the [reliability policy](network-solver.md#reliability-policy).

On macOS 15.3.2 ARM64 with Python 3.13.18, the full offscreen suite with
warnings as errors collected 973 tests (967 existing and six new). 965
passed and eight existing extended-precision cases were skipped. Dependency
consistency, Ruff lint and formatting, and mypy passed. Additional checks
covered a three-way filter with synthetic complex loads, an unfinished
midrange branch, two notch circuits, a high-Q resonance and an RC Zobel.
Median times for 958 points were 5.46 ms for the two-way and 7.60 ms
for the bridged three-load network.
No Intel, Windows, Linux or native GUI validation for this phase.

The final application review confirmed the unchanged 973-case suite.
An additional Qt-free check used a two-way crossover with a shunt notch
and synthetic complex driver samples on two different frequency grids.
At 0.1, 2.83 and 20 V RMS with 37° excitation, source current, woofer
current and tweeter voltage agreed with independent series/parallel
calculations across all 958 frequencies. The input samples stayed intact.
This check used synthetic data and did not verify physical driver measurements.

The dense solver can reject extreme but solvable networks. Precision lost
in float64 node potentials cannot be restored by subtracting them.
Project-level measurement selection, desktop wiring, transfer functions
and acoustic calculations were outside Phase 3.3.

## Phase 3.2 — completed and reviewed

The [simulation API](architecture.md#simulation-frequency-grid-and-impedance-interpolation)
generates logarithmic grids (20 Hz to 20 kHz, 96 intervals per octave by
default), reports limiting measurements and requires explicit acceptance
of reduced coverage. Electrical impedance interpolation uses real and
imaginary parts over log frequency. It rejects missing phase and extrapolation.
Analytical components are evaluated directly. A finer grid cannot recover
missing detail. An interpolated zero does not establish a physical short.

On macOS ARM64 with Python 3.13.18, the offscreen suite with warnings as
errors collected 877 tests (803 prior to Phase 3.2, 55 initial additions
and 19 cancellation review cases). 869 passed and eight
existing extended-precision cases were skipped. Dependency consistency,
Ruff lint and formatting, and mypy passed. An isolated process ran the
documented example without loading Qt. No new native GUI or other-platform
results. Display smoothing remains a future requirement.

The [cancellation correction](architecture.md#cancellation-and-precision)
recomputes sensitive components from the stored inputs with bounded
precision and exact rational checks. Both 200 Hz review cases now return
their exact results (0.5 Ω and 0 Ω). All 1,000 additional comparisons
against 140-digit base-10 logarithm references agreed after float64
rounding. Ordinary interpolation showed no slowdown in local timing
checks at 958 and 10,000 targets. Frequent severe cancellation costs
more. Unresolved rounding and underflow to zero raise explicit errors.

The final review reproduced both corrected results and verified 180
exact rational references across 30 interior positions, including zero
and adjacent signed residuals on both axes. With rational recognition
deliberately disabled for one exact zero, the fallback reported unresolved
cancellation after 64, 128 and 256 digits. The implementation and tests
were unchanged since the full run. Collection confirmed all 877 cases.

## Approved phases

The owner approved the native visual and functional review of both phases.

- **Phase 2.5.1** refined navigation, driver rows, classification, import
  diagnostics, curve counts, Show All and native Qt compatibility.
- **Phase 2.6** standardized dropdown placement and added independent Drivers
  [diagram controls](measurement-import.md#diagram-controls), measured phase,
  fitting and reset. Crossover diagrams remain unchanged.

## Phase 3.1 — completed and reviewed

The Qt-independent [impedance API](architecture.md#complex-impedance-foundations)
evaluates nominal R, L and C components and converts measured magnitude
and phase on the original frequency grid. Missing DCR or ESR contributes
0 Ω with an optional structured assumption diagnostic. Explicit zero and
unspecified values remain distinct. Missing measured phase is an error.
The final scientific review checked the RMS and positive-exponent phasor
convention, reactance signs, units, numerical limits and measurement fidelity.
Independent checks covered 2,000 component cases and 2,000 scalar phasors.
No grid alignment, network solver or desktop integration is included.

On macOS ARM64 with Python 3.13.18, the full offscreen suite with warnings
as errors collected 803 tests (767 existing and 36 new), passed 795 and
skipped eight existing extended-precision cases. No failures. Dependency
consistency, Ruff lint and formatting, and mypy passed. An isolated Python
process exercised both calculations without loading Qt. The final targeted
review passed all 44 impedance and package tests. No new native GUI
or other-platform results for this numerical phase.

## Pending items

- [Fractional-octave smoothing](product-requirements.md#display-smoothing)
  remains a display-only requirement. Keep measurements and calculations
  unsmoothed.
- [Bass-reflex port end corrections](product-requirements.md#bass-reflex-port-end-corrections)
  are approved for future enclosure simulation. Both tuning directions
  and three correction modes are required. Model selection, UI design
  and essential validation against real enclosures belong to that phase.
- Revisit optional classification-specific icons with the owner during
  personal driver library development. No design decision has been made.

- Verify physical mouse wheel behavior on the Intel iMac, including
  ordinary scrolling and Shift + scrolling on both measurement diagrams.
- Previously observed sporadic native Qt focus failures remain unresolved.
  See the Phase 2.5.1 and 2.6 validation notes below.

## Phase 2.6 validation

On macOS 15.3.2 ARM64, Python 3.13.18 and PySide6 6.12.1, the full
offscreen suite with warnings as errors collected 767 tests, passed 759
and skipped the same eight extended-precision cases described below.
All 18 targeted native Qt checks passed. Dependency consistency, Ruff lint,
formatting and mypy passed. Native 2× captures covered dark and light
themes, phase overlays, menus and axis settings, including an 820 × 600
window with a larger font.

The native focus failures below did not recur in targeted testing.
Native dropdown confirmation and cancellation restored focus. Offscreen
popup dismissal can leave no active window even with the correct local
focus. The historical intermittent native finding remains unexplained.

Qt-injected wheel and secondary-click events cover direction, Shift, fine
deltas, duplicate suppression, momentum and menus. Automated checks
do not establish physical-device behavior or mixed-DPI screen handling.
See [input limitations](architecture.md#interactive-diagram-state).
No new platform results for Intel, Windows or Linux.

## Limits and open decisions

- Driver library
  integration, its schema, storage details and user interface remain open.
- Interactive wiring remains pending. Drivers plots show original
  measurements with adjustable views and no project corrections. Import validation
  cannot establish compatible measurement references or angular coverage.
- Circuit assignments identify the required measurements.
  Zero driver impedance currently prevents solving. Distance correction and
  derived metrics remain open. Reference evidence requires caller input.
  See [product requirements](product-requirements.md) for open
  decisions on mirroring, editor controls, diagrams and smoothing.

## Phase 2.5.1 local validation

On macOS 15.3.2 ARM64 with Python 3.13.18 and PySide6 6.12.1, both native
and offscreen `python -m pytest -W error` runs collected 758 tests each.
Each run passed 750 with 8 skipped and 0 failed. The eight existing skips
require extended precision or exponent range unavailable with this platform's
`longdouble`. All three native regressions below passed. An intermediate
GUI run also saw intermittent focus failures during editing, Tab traversal
and About link activation. They did not recur in isolated checks or the
final full run. Their cause remains unconfirmed.

Dependency consistency, Ruff lint and formatting, and mypy passed. Native
2× window captures covered both themes, a populated list, narrow layout,
large fonts and import errors. Other platforms have no new results here.

## Historical local validation

Each computer uses its own clone, local `.venv` and authenticated GitHub SSH
access. The records below do not establish results for a specific commit.

- **iMac, macOS Intel x86_64, Python 3.13.3.** The README documents initial
  environment verification on macOS 15.5 and local offscreen Qt testing.
  No current suite totals or native Qt result are recorded for this machine.
- **MacBook Air, macOS Apple Silicon ARM64, Python 3.13.18, PySide6 6.12.1.**
  The owner reported successful application startup and `pip check`.

| MacBook Air test run | Collected | Passed | Skipped | Failed |
| --- | ---: | ---: | ---: | ---: |
| `QT_QPA_PLATFORM=offscreen python -m pytest -W error` | 755 | 747 | 8 | 0 |
| Native Qt | 755 | 744 | 8 | 3 |

All three historical native failures in [test_driver_workspace.py](../tests/test_driver_workspace.py)
were reproduced on ARM64. Phase 2.5.1 addresses the following Qt behavior.

- `test_keyboard_at_minimum_size` — native Tab traversal skipped the Notes
  button. Explicit forward and reverse traversal includes Notes and the
  non-editable classification selector.
- `test_classification_popup_cancel_and_explicit_choice` — native menu
  flashing delayed popup closure. The selector disables flashing locally.
- `test_tab_bar_background_and_active_indicator` — the native document tab
  base covered the themed background. The tab bar omits that base.

Windows and Linux are configured CI targets. No remote CI results are
confirmed here.
