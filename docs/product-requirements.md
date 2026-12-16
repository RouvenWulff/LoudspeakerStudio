# LoudspeakerStudio product requirements

This document describes intended behavior. The [architecture guide](architecture.md)
assigns responsibilities to the existing packages. The [project guidelines](../AGENTS.md)
apply throughout development.

Unless marked otherwise, the requirements below are **approved for the
initial release**. Optional controls let users opt in. **Proposals** need
approval, **open decisions** need clarification and **deferred features** are
outside this release. The requirements describe planned functionality.

## Product scope

LoudspeakerStudio is an open-source desktop application for professional loudspeaker
design, simulation and optimization. Target platforms are macOS on Intel and
Apple Silicon, Windows and Linux.

The initial release focuses exclusively on measurement-based loudspeaker
simulation and passive crossover development. Experienced loudspeaker
developers are the primary users. Optional assistance should help beginners
without restricting experienced users. Prioritize scientific accuracy,
reproducibility, responsiveness and efficient engineering workflows.

### Main workflow

1. Create a project.
2. Define project drivers.
3. Import acoustic and impedance measurements.
4. Design a passive crossover.
5. Adjust component values.
6. Analyze simulation results.
7. Compare crossover versions.
8. Save and reopen the self-contained project to continue work.

## Main window

Use the general workflow familiar to VituixCAD users while giving LoudspeakerStudio
its own visual design. Do not copy proprietary assets or implementation details.

- Place the schematic editor on the left and simulation diagrams on the right.
  Start near a 35% / 65% width split with an adjustable divider.
- Put a collapsible component properties editor below the schematic. Provide
  a collapsible project explorer, hidden by default.
- Put workspace navigation at the top and status information at the bottom.
  Integrate tools and additional workspaces into the main window. Allow future
  workspaces without showing placeholders for deferred features.
- Keep the interface compact and information-dense. Provide an English
  interface that can support additional languages later.
- Support high-DPI displays, light and dark themes, accessible colors and
  controls, and consistent typography, spacing and terminology. Use the
  [theme-specific red accents](ui-design-guidelines.md#color-and-branding)
  sparingly.
- Keep the interface responsive during simulations. Provide interactive
  diagrams with clearly labeled physical quantities and units.

### Phase 5.2 project navigation and import dialogs

Use the platform File menu, standard shortcuts and native file dialogs.
Keep the New Project header action equivalent to the menu command.

- Save to the associated `.lss` path or ask for one on first save. Save As
  changes the association only after success. Keep the project name separate.
- Keep the last directory and ten most recent distinct paths in local
  preferences. Allow clearing history and never reopen files at startup.
- Protect New, Open, Open Recent, Close and Quit with Save, Don’t Save
  and Cancel. Stop on failed or cancelled saves. Validate before replacing
  the current project and retain it on failure.
- Finish pending edits before saving. Track reference changes and active
  version selection. Keep visual navigation independent of modified state.

- Open new empty projects in Drivers and existing projects in Crossover.
- Keep the current workspace active after Save or Save As.
- Size acoustic and impedance measurement import dialogs to their content.
  Keep small imports compact, scroll larger batches and adjust the height
  when advanced settings expand or collapse.

## Project drivers and measurements

Users must be able to define drivers directly within a project. A project
shares its driver definitions and original measurements across crossover
versions. Each project driver has its own level adjustment shared across
versions. Its polarity can differ between versions.

Projects can start without drivers or measurements. An unassigned driver
element is valid during editing. Every assigned driver and explicit polarity
must refer to an existing project driver, including in inactive versions.
Replacing one driver's definition affects every version using that driver.
Other instances retain their own definitions, even if they previously shared
the same data.

### User Driver Library

The User Driver Library is optional, initially empty, local and maintained by
the user. All library functions must work offline. Support the following tasks.

- Create, edit, duplicate, delete, search and filter personal driver entries.
- Enter Thiele-Small parameters manually and associate their own frequency
  response and impedance measurements with an entry.
- Import and export individual entries and the personal library.
- Reuse entries across multiple projects.

Adding a library driver copies its definition and required measurement data
into the project. Later changes to or deletion of the library entry must
never affect existing projects. Project adjustments must never change the
library entry. Thiele-Small data does not enable enclosure simulation in
this release.

LoudspeakerStudio must not ship a predefined driver database, provide a centrally
maintained online database, scrape manufacturer websites automatically or
require cloud services. The project assumes no responsibility for maintaining
manufacturers' driver specifications.

Library storage belongs to `persistence`. Driver models remain independent of
storage, UI and simulation algorithms. **Open decisions** include the library
schema, exact storage format and user interface.

During development of the personal driver library, revisit classification-specific
driver icons with the project owner. They remain an optional, undecided design idea.

### Measurement assumptions

Measure drivers individually in the intended baffle or test enclosure with
the microphone in the same position, typically 1 m away on the tweeter
reference axis. The measurements must preserve a common timing reference,
relative acoustic phase and compatible amplitude references. Explain these
conditions to users. Flag missing or incompatible references before presenting
results that depend on them.

Under these conditions, relative propagation delays and the measured baffle
effects are already in the responses. Do not automatically apply driver
position, acoustic-center or baffle diffraction corrections. Never replace
valid imported phase automatically with a minimum-phase reconstruction.

### Measurement import

Support FRD, ZMA, TXT and CSV. Identify the data type, columns and units for
frequency, magnitude and phase as applicable to acoustic response or impedance.
Allow manual column assignment for ambiguous TXT and CSV files.

Import one file, multiple files or a complete folder of angular measurements.
Handle horizontal and vertical sets separately. The user or the selected
import area determines the plane. Never infer it from the filename.

For angle detection, remove the extension and read the complete numeric suffix
after the last underscore as an angle in degrees. Allow arbitrary prefixes,
signed angles, variable digit counts, irregular spacing and incomplete sets.

| Filename | Angle |
| --- | ---: |
| `HT_00.frd` | 0° |
| `HT_15.frd` | 15° |
| `HT_30.frd` | 30° |
| `HT_-15.frd` | −15° |
| `Tweeter_05.frd` | 5° |
| `ScanSpeak_D3004_120.frd` | 120° |

Sort detected angles numerically. Preview the import and let users correct
angles or assign missing ones manually. Report duplicate measurements within
the same driver and plane, including conflicts with existing measurements.
Never silently overwrite data.

**Open decision.** If mirroring is offered, default it to off and require
explicit opt-in separately for each plane. Distinguish mirrored data from
measurements. Never assume symmetric radiation automatically.

## Data and settings

Keep three layers separate throughout import, calculation, display and saving.

| Layer | Contents | Effect of changes |
| --- | --- | --- |
| Original measurements | Original source data, acoustic and impedance magnitudes and phases, measurement metadata and import interpretation sufficient for reproduction | Preserve unchanged. Never apply project corrections to the originals. |
| Simulation settings | Project driver level adjustment in dB, version-specific driver polarity, manual time offset and optional measurement distance correction | Start neutral. Apply only during calculation. |
| Display settings | Smoothing, axis limits, curve visibility, colors and styles, tolerance overlays, layout, cursor and frequency-axis synchronization | Affect presentation only. Preserve measurements and underlying results and avoid unnecessary recalculation. |

Distinguish unknown metadata from explicitly specified values. Document the
physical assumptions behind distance correction before use. It must never
silently add a propagation delay. See [crossover versions](#crossover-versions)
for the scope of each setting.

## Passive crossover editor

The primary editor is a freeform schematic. Allow arbitrary topologies built
from supported elements without requiring predefined filter structures.

- Support resistors, capacitors with optional equivalent series resistance
  (ESR), inductors with optional DC resistance (DCR), loudspeaker drivers,
  voltage sources, ground references, wires and electrical junctions.
- Support placement, movement, rotation, grid and connection snapping,
  orthogonal wire routing and explicit, unambiguous junctions. Assign
  reference designators such as `R1`, `L1` and `C1` automatically.
- Represent electrical connections explicitly. Graphical overlap alone must
  never connect elements. A wire crossing must not create an unintended
  junction. Preserve connectivity during moves wherever technically possible.
- Allow multiple selection, copy, cut, paste, duplication, deletion, undo,
  redo, direct value editing, canvas navigation and zoom.
- Validate the electrical network and explain incomplete or invalid circuits
  so users can identify what to fix.

### Schematic foundation

Start each new desktop project and new blank version with one ideal V1
at 2.83 V RMS and zero phase. Connect its negative terminal to the version's
reference and attach an independent Ground symbol at the negative terminal
without a separate wire. Start at the upper left with free space above the
open positive terminal. Show the localized voltage with a V suffix below the
source and attached Ground. Retain the RMS interpretation and internal
designator. This incomplete design has no simulation result. Do not initialize
copies or loaded designs again.

Each version owns independent graphical positions, quarter turns, routes
and junctions. Duplicates retain their source layout. Any number of local
Ground symbols may share the same reference node and coexist with continuous
ground wiring. Preserve electrical identities regardless of graphical
placement. Keep view navigation and selection transient.

### Single-shot placement

| Key | Pending element |
| --- | --- |
| `R` | Resistor |
| `L` | Inductor |
| `C` | Capacitor |
| `G` | Ground |
| `D` | Loudspeaker driver |

New resistors start at 1 Ω, inductors at 1 mH and capacitors at 10 µF.
Tolerance, DCR and ESR remain unspecified. Drivers start unassigned in
Phase 6.3.1. See the [approved Phase 6.4 workflow](#driver-assignment-in-phase-64).
Use the first available positive suffix per type within the version.
Start with open terminals except for previewed direct attachments or
series insertion. Ground symbols share the version reference, creating
that node only if missing.

Drag any of the five toolbar tools onto the schematic for immediate
one-shot placement on release. With the left button held, each right
press toggles the displayed orientation. Update snapped pins, polarity
and contact, branch or series feedback immediately. A manual turn overrides
automatic alignment for the remaining placement. Only the left release
commits the final preview. Escape, an invalid destination or release
outside the canvas cancels the operation. Require a visible contact or
insertion preview to split a wire on drop. Click and keyboard placement remain
available as follows.

1. Click a toolbar symbol or press the shortcut to attach a preview
   immediately to the mouse cursor.
2. Move the cursor to position the preview. It follows the cursor and snaps
   to the grid.
3. Right-click to toggle between the starting orientation and its 90°
   clockwise alternative. Start drivers facing right with positive above
   negative, passives horizontal and Ground upright.
4. Left-click to place exactly one element and immediately return to selection
   mode. Each additional placement requires a new explicit action.

Escape cancels placement without adding anything. Outside placement mode,
right-click opens the normal context menu. Single-letter shortcuts must
never intercept text or numeric input.

Select a body to inspect it. Drag to move, use the context menu to toggle
orientation or delete, or press Delete or Backspace. Delete only explicitly
selected wires. Preserve the paths, lengths and bends of unselected leads,
even between two removed symbols. Leave amber ends at exposed contacts.
Allow a replacement component to attach across a gap without bridging
the gap automatically. A direct pin contact leaves no invented wire.
Keep real branches and simplify obsolete junctions. Repartition affected
nodes, preserve alternative paths and validate the entire selection as
one edit. Invalidate affected simulation results. Reject unsafe changes
without modifying the project.

Allow existing sources to move and rotate. Protect every source from
deletion. There is no source insertion tool, shortcut or automatic recovery
for loaded designs without a source. The solver retains multi-source support.
The first Ground at a source's grounded negative anchor moves and turns with
the source. It can also be moved, rotated or deleted separately. Moving it
away ends the graphical association. The electrical reference is unchanged.
Property editing and undo/redo remain future work.

### Direct wiring

Click an available terminal or explicit junction to start a connection
directly. A body click selects the component. Use forgiving targets at
every zoom level. No Wire tool or W shortcut is required.

While idle, double-click an empty grid position to start a free wire.
Show an amber origin and a grid-aligned orthogonal preview. Click empty
grid positions for waypoints. Double-click empty space to finish a
persistent free end. Require distinct endpoints and nonzero legs. Save,
extend, move, select, branch, insert into and delete free wires like any
other route. Unattached geometry must preserve calculations and diagnostic
validity without introducing a ground, component or load.
Click a terminal, Ground, junction, free end or clear wire to connect.
A single click on a wire selects it. A double-click on a clear segment
starts a branch. Commit the tap only on successful completion. Consume
a double-click once. Escape cancels the entire operation. Previews and
unconfirmed waypoints must never change a project or calculation.

Use amber rings for open component pins and free wire ends, small points
for connected terminals and larger dots for actual branches. Ordinary
crossings, bends and joined ends have no dot. Connecting two ends preserves
their complete path. Clean up obsolete anchors within the edit. Retain
required attachments and alternative paths. Keep red for errors.

### Series insertion and group editing

Support the [editor workflows](schematic-editor.md) for toolbar clicks,
drag placement, keyboard tools and moving one open component. Allow one
or both pins to connect directly to unambiguous wires, junctions, free
ends or terminals. Preserve each identity without zero-length wires.
A tap preserves through continuity. Ground connects to the common reference.
Body overlap and ambiguous crossings must never establish connections.

Require a clear span for series insertion. Give it priority over direct
attachment. Preserve orientation pairs and polarity. Replace only the
intervening conductor. Allow the pins to span an entire straight section
in either direction, horizontally or vertically. Accept unambiguous
bends, terminals and junctions exactly at the pins. Preserve boundary
branches and all remaining paths without creating zero-length leads.
Reject insufficient length, interior branches and ambiguous crossings.
Keep the two sides separate unless another
conductive path connects them. Removing a part must leave the gap.

Shift-click toggles membership. A rectangular drag on empty space encloses
complete symbols independent of their captions and whole routes including
bends. Shift adds the rectangle. Report counts for mixed selections.
Delete, Backspace and the context menu remove eligible objects together.
Protect voltage sources and retain project drivers and recordings.

Group **Keep connections** (default) and **Disconnect on move** at the
right of the toolbar. Alt (Option on macOS) temporarily reverses the mode.
Apply both to symbols, wires and mixed groups. Preserve internal routes,
relative positions, shared Ground and alternative paths. Adapt external
leads locally in connected mode. Explicit detachment splits shared nodes
as needed, leaves unselected external wires behind and opens separated
ends. Move selected wires with the group. Keep groups and selected wires
independent of incidental destination overlaps.

Use shared snapped target rules for detached parts, individual wires,
wire groups and mixed selections. Preview each unambiguous open pin or
external wire end after resolving the proposed cuts. Preserve internal
connections, wire lengths and bends, polarity, values, orientation and
identities. Allow one or both ends to reconnect. Ignore overlapping bodies,
interior crossings and ambiguous contacts. Allow a single part to enter a
clear span in series when both pins align. Apply detachment, translation and attachment
as one validated edit. Escape or an unsafe cut preserves the original
version, including ambiguous unrouted legacy connections. Group rotation,
duplication, clipboard and bulk property editing remain outside Phase 6.3.

### Driver assignment in Phase 6.4

Approved for the next phase. During placement, clearly show the first
unused entry in **Project Drivers** in list order as the proposed driver.
Use assignments in the active crossover version only. If one unused
entry remains, propose it automatically. Allow later reassignment in
**Component Properties**.

If every entry is already assigned, offer a compact dialog with
**Create new project driver**, **Assign existing project driver** and
**Cancel**. For an empty list offer only creation and cancellation.
Creation adds an empty definition using the existing project naming
conventions to **Drivers** and assigns it to the new schematic element
without leaving **Crossover**. Commit creation, placement and assignment
together. Temporary previews and cancellation must leave no new entries.

Allow explicit reuse of a project driver. Each schematic element retains
its own electrical identity and references the shared measurement data.
Keep all scientific safeguards and confirmation requirements for repeated
use and independent acoustic sources. Removing the schematic element
must preserve its project driver and original measurements.

### Circuit templates

Offer an optional template library alongside freeform editing. Insert ordinary
components and connections that remain individually editable. Labels must
describe electrical networks without promising an acoustic slope or alignment
for a real driver.

**Proposed initial selection.** First- through fourth-order low-pass and
high-pass networks, L-pad attenuators, Zobel impedance compensation, series
and parallel RLC correction networks and baffle step compensation networks.
The exact selection remains open.

### Component values

Support Free value, E6, E12 and E24. Free value accepts any valid numerical
component value. In series modes, step between standardized values across
decades. Use authoritative published series values. Do not generate approximate
values from logarithmic spacing.

Allow direct numerical input where applicable, increment and decrement
controls, keyboard adjustment and direct interaction in the schematic.
Switching series must leave the current value intact. The user decides whether
to round it. Series selection and tolerance are independent.

### Wheel navigation and value editing in Phase 6.4

Approved for Phase 6.4. The current editor still uses the wheel for zoom
and the current diagrams use Shift for range changes.

| Input | Schematic | Magnitude diagrams |
| --- | --- | --- |
| Plain mouse wheel | Scroll vertically unless exactly one eligible part is selected. | Pan both limits together as today. |
| Plain mouse wheel with one R, L or C selected | Step the selected value up or down in its selected E-series. | Keep ordinary vertical panning. |
| Shift + wheel | Scroll horizontally. | Retire the Shift range shortcut. |
| Cmd + wheel on macOS, Ctrl + wheel on Windows/Linux | Zoom at the pointer regardless of selection. | Change only the upper limit using the existing direction and range rules. |

Preserve middle-button panning, two-finger trackpad panning and pinch
zoom. Ordinary trackpad scrolling must never edit values. Synchronize
Component Properties, schematic labels and simulation results after each
value change. Preserve the diagram − and + buttons, 5 dB and 5 Ω steps,
lower-limit constraints and unchanged frequency axis.

### Component tolerances

Resistors, inductors and capacitors start with undefined tolerance. Let users
explicitly enable and enter a validated percentage. Never infer it from the
E-series. Distinguish nominal, minimum and maximum values. Save the tolerance
with the component in its crossover version.

Offer a frequency response overlay for one selected component. Hold every
other component value fixed for all three simulations.

| Selected component value | Frequency response line |
| --- | --- |
| Nominal | Solid |
| Negative tolerance endpoint (minimum value) | Dashed |
| Positive tolerance endpoint (maximum value) | Dashed |

Identify curves by the component value used. Increasing the component value
can lower the sound pressure level (SPL).
Neither endpoint is a guaranteed upper or lower bound on the response. Future
statistical or numerical analyses must distinguish estimates from proven bounds.

**Proposal.** Optional shading between the endpoint curves could help compare
them, provided it does not suggest guaranteed bounds.

## Crossover versions

A project must support multiple independently editable versions from the
initial release. Create and activate `Version 1` with a new project.

- Let users create an empty version or duplicate an existing one. Activate
  the new version immediately without requiring a naming dialog.
- Assign `Version 2`, `Version 3` and so on using a persistent, monotonically
  increasing number. Never reuse deleted numbers or renumber other versions
  after deletion or renaming. Use stable internal identifiers independent of
  names.
- Allow activation and optional renaming of any version. Names must contain
  a non-whitespace character and may repeat. Renaming preserves the assigned
  number. Exactly one version is active.
- Confirm deletion in the application. Keep at least one version. Deleting
  the active version selects its predecessor in collection order, or the next
  version if the first was deleted. Deleting another version keeps the selection.
- Each version owns its schematic, electrical connectivity, component values,
  tolerances, adjustment modes, driver assignments and per-driver polarity.
  A duplicate retains those choices and can be edited independently. Empty
  and unfinished circuits are valid. Polarity defaults to normal.
- Keep the preferred diagram layout and the type in each position in
  global user preferences. Choose project comparison versions separately
  for each compatible diagram. Make comparison curves visually distinct
  from tolerance curves.

**Approved ownership.** The project driver owns the single level adjustment
for measurement alignment, initially 0 dB. This supersedes the earlier proposal
for independent gain in each version. Changing this value affects every version
using that driver. Two instances sharing a driver definition can have different
adjustments. Version operations must leave these settings intact. Attenuation
from electrical components belongs to the future network calculation.

Versions reference the shared project driver by its stable identifier. Each
version independently selects normal or inverted polarity for that driver.
Neither setting changes original measurements or library entries.

Manual time offset belongs to the project driver across all versions.
Positive values delay the response. Distance correction remains provisionally
assigned to the project driver and is unsupported in Phase 4.1.

## Simulation and scientific accuracy

The electrical solver targets interactive design of passive loudspeaker
crossovers. Support free interconnection of the available RLC components
and measured complex driver loads. Prioritize complex multi-way filters,
notch filters, impedance compensation and high-Q resonances. Report incomplete
edits and numerically unreliable networks explicitly. Extreme regression
cases must yield verified results or a clear diagnostic. General-purpose
SPICE simulation and arbitrary-precision network solving are outside the
product scope.

Analyze the explicit passive network with measured, frequency-dependent
complex driver impedances. Calculate complex electrical transfer functions,
system input impedance and electrical phase. Apply the transfer functions to
the complex acoustic responses and sum the filtered driver responses
coherently. Calculate angular responses from compatible measurements.

- Run calculations independently of Qt or any UI framework. Update results
  automatically after valid simulation-relevant changes. Keep the interface
  responsive during calculations.
- Use established electroacoustic models. Document equations, sources,
  assumptions, limitations and any approximations. Check numerical stability
  and physical plausibility. Never present placeholders as valid calculations.
- Use SI units internally unless a documented numerical requirement calls
  for an exception. Convert units explicitly at application boundaries.
  Distinguish peak, peak-to-peak and RMS values. Apply consistent conventions
  for complex numbers, phase and logarithmic quantities.
- Preserve phase throughout the calculation. Use unsmoothed inputs and
  unsmoothed intermediate and final results.
- Explain missing, invalid or insufficient data and identify affected results.
  Never silently substitute nominal resistance for missing measured impedance
  or fabricate acoustic or angular data.

For nominal impedance calculations only, treat unspecified inductor DCR
or capacitor ESR as 0 Ω. Preserve the unspecified model value and expose
the assumption through structured diagnostics. Distinguish an explicit
zero from an assumed zero. This exception never applies to missing measured
phase. See [complex impedance foundations](architecture.md#complex-impedance-foundations).

Provide derived metrics only when the implemented method and available
measurements support a scientifically defensible result. This applies to
sound power, directivity index, listening window, early reflections and
predicted in-room response. Document assumptions, required coverage and
limitations for each method. Never present an estimate from insufficient
angular coverage as an exact full-space result.

**Electrical sampling.** Default to 20 Hz through 20 kHz with 96 intervals
per octave and exact endpoints. Report common coverage of explicitly required
measurements and require consent before reducing a requested range. Interpolate
measured electrical impedance linearly in real and imaginary parts over
logarithmic frequency. Preserve original samples exactly at their coordinates.
Reject missing phase and extrapolation. Evaluate analytical components directly
on the selected grid. See [scientific API](architecture.md#simulation-frequency-grid-and-impedance-interpolation).

**Individual acoustic responses.** Follow the [Phase 4.1 conventions](acoustic-response.md).
Interpolate dB over log frequency and phase over linear frequency using an
explicit phase mode. Require known measurement voltage and calibration for
absolute pressure. Label missing references and preserve unknown phase.

**[Coherent acoustic summation](acoustic-summation.md).** Combine complex
responses only at matching stored planes and angles. Require compatible
timing and directly comparable amplitudes. Keep absolute and relative scales
separate. Require a common amplitude reference for relative responses and
explicit confirmation of comparable excitation for unknown measurement voltage.
Record assumptions separately from known evidence. Require confirmation of
distinct radiators for repeated assignments to one project driver.
Never publish an incomplete sum as a loudspeaker response.

**Open decisions.** Define the distance correction
model and the methods and measurement requirements for each derived metric
before use.

## Simulation diagrams

The current Crossover workspace starts with six diagram instances in
two columns and three rows.

| Left | Right |
| --- | --- |
| SPL / Frequency Response | Power Response and Directivity Index |
| Impedance | Acoustic Phase |
| Horizontal Directivity | Vertical Directivity |

Keep unavailable results clearly marked and explain why they are unavailable.
A diagram's presence in the default layout does not guarantee sufficient
measurements for its curves.

**Open decision.** Additional planned diagram types include electrical filter
transfer functions, listening window, polar plots, group delay, early
reflections and predicted in-room response. Which are available at launch
depends on implemented methods and suitable measurements.

### Recording settings and reference confirmation

Conventional passive crossover design must work with ordinary FRD and
ZMA files including phase. No per-recording setup, measurement voltage or
SPL calibration is required. In relative mode use imported acoustic levels
and the electrical voltage ratio, with project adjustments applied once.
Label the result as relative. Reserve absolute pressure at the simulated
excitation for calibrated recordings with known RMS measurement voltage.

Obtain one explicit project confirmation of compatible excitation, amplitude
and timing for the current acoustic recordings. Reuse it across directions,
versions and component edits. New, replaced or requalified recordings require
fresh evidence. Never override known conflicts or invent missing phase.
For unspecified phase formats the same confirmation must explicitly cover
the shortest-arc assumption. Keep distinct-radiator and reduced-range
approvals separate where applicable.

Defer manual configuration of calibration, measurement voltage and phase
representation. Retain the scientific model for known recording metadata
and future absolute predictions. Future manual controls should support
series defaults and individual overrides. Keep the existing import dialog's
advanced parsing and column settings separate. Use References in Crossover
for the explicit project confirmation. Include recording metadata and
applicable project-specific confirmations in native files.
Keep direction and curve selection directly on the SPL diagram. See the
[workspace guide and deferred Phase 4.4 comparison](simulation-workspace.md).

### Diagram configuration

**Approved for Phase 7.** Provide a compact layout selector that preserves
plot space. The following arrangements are proposed defaults.

| Diagram count | Arrangement |
| ---: | --- |
| 1 | One full-size view |
| 2 | Two vertically stacked views |
| 4 | Two columns by two rows |
| 6 | Two columns by three rows |

Let users select the type independently in each position, including
multiple instances of one type. Offer only implemented views. Candidates
include frequency response, impedance, acoustic and electrical phase,
power response, directivity index, horizontal and vertical directivity,
horizontal and vertical sonograms, electrical transfer functions and,
once implemented, group delay. Never add a placeholder to fill the list.
An implemented view with insufficient measurements must explain the gap.

Support rearranging and resizing diagrams, independent axis settings,
curve visibility and interactive legends. Double-clicking a diagram header
or using a compact maximize/restore icon temporarily fills the diagram
workspace with that diagram. Restore the prior arrangement, axis settings,
visible curves and inspection tool settings. Reuse existing results.
Presentation changes must leave the electrical and acoustic results intact.

Store the preferred layout and the type in each position as global user
preferences. Restore them at application startup and when opening another
project. Allow a return to the default arrangement. Keep temporary
maximization separate from the preferred layout. Neither a layout change
nor a type selection may modify project data or original recordings.

#### Directivity sonograms

Provide horizontal and vertical frequency-angle views. Identify the plane,
quantity, reference and units with a color scale and legend. Offer absolute
levels only with suitable reference data. Offer on-axis normalization only
where a compatible on-axis response exists at the corresponding frequencies.
Show the distinction between measured values, supported interpolation
and unavailable regions. Never invent missing angles or treat unavailable
data as measured zero. See the [reuse assessment](architecture.md#phase-7-diagram-presentation).

### SPL mouse wheel

The table gives the current gestures. [Phase 6.4](#wheel-navigation-and-value-editing-in-phase-64)
will replace Shift with Cmd or Ctrl for range changes. Each wheel step
changes only the SPL boundaries shown below. A positive
change moves a boundary toward higher SPL values.

| Gesture | Lower boundary | Upper boundary | Displayed SPL range |
| --- | ---: | ---: | --- |
| Wheel up | +5 dB | +5 dB | Unchanged |
| Wheel down | −5 dB | −5 dB | Unchanged |
| Shift + wheel up | Unchanged | +5 dB | Widens by 5 dB |
| Shift + wheel down | Unchanged | −5 dB | Narrows by 5 dB |

Ordinary scrolling pans vertically. Neither gesture changes the frequency
axis or simulation data. Do not use two-axis wheel zoom by default. Validate
minimum and maximum display ranges. **Open decision.** No numerical limits
from a prototype are approved.

### Phase 2.6 viewport controls

Keep the SPL wheel behavior and range validation above. Add compact + and −
buttons in the diagram header equivalent to Shift + wheel up and down.
Apply the same controls to impedance in 5 Ω steps. Ordinary scrolling moves
both limits together, while Shift + wheel and the buttons change only the
upper limit. Keep the frequency axis and underlying values unchanged.
Verify native macOS mouse wheels and trackpads, including fine scrolling.

For Drivers and Crossover magnitude diagrams, provide independent menus
for atomic axis settings, reset and optional phase. Omit automatic fitting. Keep frequency
logarithmic and impedance magnitude non-negative. Display original phase
on a separate degree axis using dashed lines in the matching curve color.
Preserve manual limits through normal data and layout changes. View
changes must leave the project and source measurements untouched.
See [diagram controls](measurement-import.md#diagram-controls).

### Show Min/Max for impedance

Offer **Show Min/Max** for measured driver impedance and simulated system
impedance. For each curve, display the minimum and maximum impedance magnitude
in ohms and the corresponding frequencies in Hz. Mark both extrema unobtrusively
on the curve. Use the complete valid range of unsmoothed data, independent of
the visible frequency window. Recompute whenever the underlying data changes.

Use one application-wide visibility preference for both contexts. Restore it
across application restarts. Keep it out of project files and leave the
project's modified state unchanged when toggled.

### Optional measurement cursor

Reuse the same inspection feature in Drivers and Crossover. Show frequency,
SPL or impedance and available phase with units. Identify simulated curves. Retain the
distinction between exact samples and interpolated display values internally.
Use the same visible format for both to avoid cursor flicker. Never invent
missing phase. Keep the readout clear of the curves wherever possible.

### Synchronization

Provide two independent, optional controls for compatible diagrams.

- A synchronized cursor marks the same frequency across diagrams.
- Synchronized frequency axes propagate changes to the visible frequency range.

Keep vertical axes independent. Users must be able to retain an overview
and a detail view simultaneously, even with a shared cursor.

### Display smoothing

Future smoothing affects visualization only. Each compatible diagram has
its own setting, initially **None**. Offer **1/1**, **1/2**, **1/3**,
**1/6**, **1/12**, **1/24** and **1/48 octave**. Save and restore each
selection with the project. Keep smoothing independent of simulation grid
resolution. Never modify original measurements or feed smoothed values
into scientific calculations.

**Open decision.** Define and document the algorithm, mathematical domain and
applicability by diagram type. Never apply magnitude smoothing indiscriminately
to phase, complex impedance or other incompatible quantities.

## Projects and external data

Users must be able to manage, save and reopen projects offline and import
and export measurements and other external files. Cloud services must remain
optional. Telemetry and analytics require explicit project owner approval.

A single portable project file must contain everything required to continue
work without external measurement paths or the personal library. Avoid
duplicating shared measurements across versions. Save and restore all of the
following project data.

- Project metadata, driver definitions, required original measurement data
  and the metadata needed to reproduce the import and simulation.
- Project driver identifiers and their shared level adjustments.
- All crossover versions in order with identifiers, assigned numbers, names,
  schematics, connectivity, component values, tolerances, adjustment modes,
  driver assignments and polarities. Preserve all other applicable settings.
- The active version identifier and next automatic number, even after deleting
  the highest-numbered version.
- Future project-specific diagram settings such as frequency and SPL axes,
  smoothing, curve visibility and styles, tolerance display, comparison
  selections and both synchronization settings.

Keep the preferred diagram layout and per-position diagram types outside
the project file as [global preferences](#diagram-configuration).
Support cross-platform portability and
reproducibility within documented compatible simulation-engine versions.

Use a documented, portable data format with explicit format or schema versions
and support for future migrations. Validate projects and external data, handle
malformed files safely and never execute embedded code or use executable
serialization. Protect the existing valid project if saving fails.

Use the [versioned .lss ZIP container](project-format.md). Phase 5.1
covers the current domain state and recording confirmations through the
application API. Project-specific diagram configuration remains a future
requirement. Keep current UI state and global preferences outside the file.
The [Phase 5.2 workflow](#phase-52-project-navigation-and-import-dialogs)
covers desktop integration.

## Deferred features

- Enclosure simulation, including closed boxes, bass reflex, passive
  radiators, transmission lines, horns and bandpass systems. Enclosure-based
  cone excursion and port velocity analysis are also deferred.
- Baffle geometry design and diffraction simulation, graphical driver
  placement, X/Y/Z coordinates, geometric propagation delays, acoustic-center
  geometry and individual driver orientation.
- Combining measurements taken on different driver reference axes, merging
  near-field and far-field measurements and SPL tracing tools.
- Active crossovers, DSP and automatic crossover optimization.
- Multi-component worst-case and Monte Carlo tolerance analysis.
- Separate immutable simulation snapshots.

### Bass-reflex port end corrections

Future vented enclosure simulation must support geometry-dependent port
end corrections. Distinguish the physical port length from the effective
acoustic length. Support both calculation directions in each mode. Given
the physical port length, calculate the tuning frequency. Given a target
tuning frequency, calculate the required physical port length.

| Mode | Treatment of acoustic length |
| --- | --- |
| Standard | Use a conventional bass-reflex calculation with inner and outer end corrections. |
| Geometry corrected | Account for the port and cabinet geometry when calculating the acoustic length correction. |
| Manual correction | Apply an acoustic length correction specified by the user. |

Investigate and account for the following influences during model development.

- Conventional corrections at the inner and outer openings.
- Distances from each opening to adjacent cabinet walls.
- Ports that share one or more walls with the cabinet.
- Round and rectangular cross-sections, including slot ports.
- Clearance between the port opening and an opposing cabinet wall.
- Flares and rounded openings where supported by scientific evidence.

Evaluate published analytical approaches. Where necessary, assess numerical
acoustic methods or validated precomputed correction tables. Exclude
unsupported empirical factors. Validation against measurements of real
enclosures is essential. Document the validated range of geometries and
conditions and limit accuracy claims to that evidence.

The final mathematical approach and UI design remain open until the
enclosure simulation phase.
