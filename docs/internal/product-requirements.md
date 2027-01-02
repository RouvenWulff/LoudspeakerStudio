# LoudspeakerStudio product requirements

This document describes intended behavior. The [architecture guide](../development/architecture.md)
assigns responsibilities to the existing packages. The [project guidelines](../../AGENTS.md)
apply throughout development. The [roadmap and backlog](roadmap.md)
control sequencing. The original external Alpha feature freeze limited what
shipped. See the [changelog](../../CHANGELOG.md) for actual release scope.

Unless marked otherwise, these requirements belong to the approved
initial design. Some remain unimplemented. Optional controls let users opt in. **Proposals** need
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
  Use 40% for the schematic and 60% for diagrams on first launch, measured
  across the available workspace width excluding the handle. Allow manual
  resizing without moving, centering or zooming the drawing. Restore the
  user's proportions across application restarts, projects, versions,
  workspace switches and themes. Do the same for the three Drivers columns
  and the plot/inventory split in Measurements. Keep the preferred expanded
  height of Component Properties. Temporary minimum-size constraints must
  preserve all stored preferences.
- Keep Component Properties below the schematic at a stable compact height
  based on the largest regular form. Preserve the global height set by the
  splitter through collapse and expansion. Scroll internally as needed.
  Provide a collapsible project explorer, hidden by default.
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

### Appearance preferences in Phase 7.4-A

Natively accepted by the maintainer on Apple Silicon macOS. Provide exactly one checked option in
**View → Appearance** across the application.

- **System Default** is the initial preference for new installations and
  the safe fallback for missing or invalid settings. Resolve the effective
  theme from the operating system at startup. Follow supported appearance
  changes while running, keeping **System Default** selected. When Qt
  reports an unknown scheme, display Dark and keep following the system.
- **Light** and **Dark** apply immediately and persist across restarts.
  Ignore operating system changes while an explicit choice is active.
  Returning to **System Default** immediately resumes system tracking.
- Keep the sun/moon toolbar button. Switch to the opposite of the effective
  theme, save that explicit **Light** or **Dark** choice and update the
  menu check mark, including when starting from **System Default**.

Use the existing local application preferences on macOS, Windows and
Linux. Apply the effective theme before the first main window becomes
visible to avoid a flash of the wrong theme. Preserve the preference
across projects, crossover versions, workspaces and diagram layout resets.
Keep it outside project files. Appearance changes must leave the project
state, scientific data and simulation results unchanged.

### Window Geometry & Position Persistence

Implemented for native review independently of Phase 7.4.
On first launch choose a sensible size from the available screen area
and center the window there. Respect the menu bar, Dock, taskbar and
other desktop reservations on macOS, Windows and Linux.

Persist the last valid normal size and position independently of the
maximized state. Restore both as appropriate after restart. Recover
invalid or off-screen geometry on an available display after monitor,
resolution or scaling changes, including disconnection of an external
screen. Use application-wide preferences. Preserve splitter settings
and keep window changes outside project files and modified state.
See the [restoration guidelines](ui-design-guidelines.md#window-geometry--position-persistence).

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
- Finish pending edits before saving. Selecting an existing version preserves
  both clean and modified states. Version creation, duplication, deletion,
  renaming, schematic and component edits, tolerance, polarity, assignments
  and persisted measurement decisions are content changes. Selection,
  scrolling, zoom, diagram navigation, curve visibility, preferred series
  and panel sizing or collapse are presentation choices.

- Open new empty projects in Drivers and existing projects in Crossover.
- Keep the current workspace active after Save or Save As.
- Size acoustic and impedance measurement import dialogs to their content.
  Keep small imports compact, scroll larger batches and adjust the height
  when advanced settings expand or collapse.

## Project drivers and measurements

Users must be able to define drivers directly within a project. A project
shares its driver definitions and original measurements across crossover
versions. Each project driver has its own level adjustment shared across
versions. Polarity can differ between schematic symbols in the same or different versions.

Projects can start without drivers or measurements. An unassigned driver
element is valid during editing. Every assigned driver and legacy driver polarity
must refer to an existing project driver, including in inactive versions.
Replacing one driver's definition affects every version using that driver.
Other instances retain their own definitions, even if they previously shared
the same data.

### User Driver Library

The [Driver Library](../user-guide/driver-library.md) starts empty. Maintain
it offline, independently of any project. Keep the two Drivers tabs distinct.
Use adjustable Driver Library, Driver Properties and Measurements columns.
Share their widths and the plot-to-inventory split with Project Drivers.
Keep measurement details below that divider. Preserve the regular split
while stacking the last two columns or comparing. Retain the selection,
filters, draft and scroll state of each view. Confirm direct Discard with
Cancel as the default. Keep the single navigation prompt for pending edits.

- Create, edit, duplicate and delete entries with explicit save and deletion
  controls. Search, filter and sort only the list. Keep the displayed
  entry editable when excluded. Restore its row when it matches again.
  Exclude favorites.
- Allow partial specifications, optional measurements, personal notes and
  optional photos. Default to the approved classification artwork, with
  Unclassified for empty and unfamiliar classifications.
- Combine General & TSP. Show Source permanently below Power & Limits.
  Separate TSP provenance from optional measurement setup and data source
  per horizontal, vertical and impedance dataset. Preserve original values.
- Keep one optional PDF attachment in the Library and a separate web URL.
  Preserve existing textual references. Open either resource only on request.
- Show outer and cutout diameter, mounting depth, flange thickness and
  displacement. Preserve previous mounting-hole details on disk. Keep the
  drawing geometry fixed as inputs change.
- Show both plots beside the property editor. Keep optional provenance
  in an always-open Measurement Details section. Offer distance for
  acoustic data and geometry for a custom baffle. Reserve provenance
  lines beneath diagrams for Compare.
  Retain the last acoustic plane while editing impedance. Compare across
  the two detail columns with an independent searchable second driver,
  adjustable plot heights, per-plot condition messages and an optional
  parameter table. Enclosure comparison remains future work.
- Use [local SQLite and versioned exchange files](../development/driver-library.md).
  Import and export individual drivers or the entire library. Keep existing
  entries on import. Do not ship data, scrape websites or require a network.
- Copy definitions, measurements and images into projects. Keep project names,
  adjustments and simulation policies separate. Edits and deletions on either
  side must leave other copies intact. Projects retain source text and URLs.
  Keep PDF files in the personal collection and its exports. Warn before
  overwriting a project with an Alpha 4 incompatible format. Default to Save As.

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

Sort detected angles numerically. Import complete, unambiguous selections
directly after full validation. A single file without a recognized angle
defaults to zero degrees. When a decision is needed, show the entire
selection and allow corrections before importing. Report duplicates within
the same driver and plane, including conflicts with existing measurements.
Never silently overwrite data.

Keep imported measurements intact. The [scientific symmetry options](../science/spinorama.md#independent-plane-symmetry-713-b)
require separate opt-in per plane. Never infer acoustic symmetry or label
a derived response as measured.

## Data and settings

Keep three layers separate throughout import, calculation, display and saving.

| Layer | Contents | Effect of changes |
| --- | --- | --- |
| Original measurements | Original source data, acoustic and impedance magnitudes and phases, measurement metadata and import interpretation sufficient for reproduction | Preserve unchanged. Never apply project corrections to the originals. |
| Simulation settings | Project driver level adjustment in dB, version-local symbol polarity, manual time offset and optional measurement distance correction | Start neutral. Apply only during calculation. |
| Display settings | Smoothing, axis limits, curve visibility, colors and styles, tolerance overlays, layout, cursor and independent SPL and frequency synchronization | Affect presentation only. Preserve measurements and underlying results and avoid unnecessary recalculation. |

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
placement. Store logical viewing position and zoom locally for each
project and version. Keep selection transient. On reopening, restore
the view through delayed layout changes without fitting or translating
the drawing. Fall back to normal zoom and the initial top-left bounds
with access to legacy layouts.

### Schematic zoom and navigation

Provide [local zoom controls](../user-guide/schematic-editor.md#zoom-and-navigation)
with a clickable scale readout, center-based zoom steps and a one-time fit
based on persistent content and the fixed upper-left viewport point.
Content above or left of that point requires manual panning.
Use 24 discrete levels from 25% through 500%
for the toolbar and modified mouse wheel. Allow continuous pinch and fit
within the same limits, with fit capped at 100%. Preserve selection,
movement mode, diagram axes and all simulation results. Scope the
shortcuts to the idle canvas. Both reset commands preserve the upper-left
viewport point and return to 0.90 without centering.

After external Alpha feedback, consider direct trackpad value adjustment
on schematic components. The gesture and modifiers remain undecided.
Preserve ordinary two-finger panning and consider the distance-based
[NumericEdit interaction](#interactive-numeric-input-fields).

### Single-shot placement

| Key | Pending element |
| --- | --- |
| `R` | Resistor |
| `L` | Inductor |
| `C` | Capacitor |
| `G` | Ground |
| `D` | Loudspeaker driver |

New resistors start at 1 Ω, inductors at 1 mH and capacitors at 10 µF.
New inductors use DCR-2 and an editable ±3% L default. Resistor and capacitor
tolerances and ESR remain unspecified. Place drivers using the
[assignment workflow](#driver-assignment-in-phase-64).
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

Escape cancels placement without adding anything. While idle,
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
Undo and Redo include these edits.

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

Support the [editor workflows](../user-guide/schematic-editor.md) for toolbar clicks,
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

Group **Keep connections** and **Disconnect on move** (default) at the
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

A single passive moving along a freshly disconnected lead may consume
only the clear axial span up to its destination pin. Preserve the
opposite cut, independent open ends and all genuine branches. Apply
the [same contact rules](../user-guide/schematic-editor.md#move-along-a-lead) as
series placement at the destination. Reject unsafe edits atomically.
Highlight the individual selectable route under the pointer. Preserve
wiring targets, open-end warnings and selection priority. Full electrical
net highlighting remains outside scope.

### Future rotation during movement

In a later refinement, right-click during drag of a placed component will
toggle the same two orientations as initial toolbar placement. Refresh the
movement and contact previews. Preserve polarity and all connections required
by Keep connections or Disconnect on move. Escape must restore the original
position, orientation and connectivity. Treat movement and rotation as one
atomic edit for Undo/Redo.

### Driver assignment in Phase 6.4

Apply the [classification rule](enclosure.md#assignment-rules) before
selecting candidates. During placement, clearly show the first
unused eligible entry in **Project Drivers** in list order as the proposed driver.
Use assignments in the active crossover version only. If one unused
entry remains, propose it automatically. Allow later reassignment in
**Component Properties**.

If every entry is already assigned, offer a compact dialog with
**Create new driver**, **Assign existing driver** and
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

Give each driver an **Invert** action synchronized with Component Properties.
Draw upright + and − at its terminals for every orientation. Inversion swaps
these marks and reverses the symbol's acoustic contribution exactly once.
Preserve designation, assignment, terminal identities, layout and impedance.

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

Allow free numerical entry at all times. Store the preferred stepping
series globally, initially E12. E6, E12 and E24 move to the strictly next
or previous preferred value across decades, even from a manual value. Use authoritative published series values. Do not generate approximate
values from logarithmic spacing.

Allow direct numerical input where applicable, increment and decrement
controls, keyboard adjustment and direct interaction in the schematic.
Switching series must leave the current value intact. The user decides whether
to round it. Series selection and tolerance are independent.

### Interactive Numeric Input Fields

**Phase 7.4-F** implements exactly two modes in Crossover Component
Properties. Use regular steps or hold Shift for coarse steps with the
wheel, trackpad, Up/Down or the existing nominal −/+ buttons. Command,
Control and Option/Alt have no numeric stepping role. Preserve platform
shortcuts, accessibility and free manual entry at the supported precision.

Wheel changes require both intentional focus by click or keyboard
navigation and the pointer over that field. Unfocused controls let the
parent scroll. Follow the [focus and gesture rules](ui-design-guidelines.md#interactive-numeric-input-fields)
and preserve direct wheel editing on the schematic.

Resistance, capacitance and inductance use one or five adjacent values
in the selected series. A coarse step follows five regular steps from
the same starting value and publishes only the final value. DCR and ESR
use 0.01 Ω or 0.1 Ω. Source voltage uses 0.1 V RMS or 1 V RMS. Preserve
manual precision such as 0.335 Ω when adding an increment. See
[component editing](../user-guide/schematic-editor.md#edit-component-properties).
Keep designations, text, enumerations and tolerances independent.

Accepted adjustments update the field, schematic label and project
together. Give immediate feedback for single steps. Keep scrolling
responsive through the established background simulation coordination,
bounded queues, stale-result rejection and stable diagram presentation.
Coalesce safe intermediate work while always completing the final value
or showing its validation or calculation error. Preserve scientific checks
and recovery. Prevent accumulated rounding drift. Preserve ordinary text
undo and redo. Group manual numeric changes within one unconfirmed
field edit into one local undo step. Separate confirmed changes in
project history. Group continuous adjustments into one confirmed edit in
[project history](../user-guide/crossover-comparison.md#edit-history).

Reuse the [same behavior](../development/architecture.md#interactive-numeric-input-fields)
for [future Enclosure inputs](enclosure.md#interactive-numeric-input-fields)
when the corresponding models have been validated.

### Future schematic label spacing

In the two-way native review, the L4 value almost touched driver D2.
Investigate collision-aware placement between labels, neighboring parts,
terminals and wiring including the DCR line. Test dense
layouts, all supported orientations, extra property labels, long values
and driver names, enlarged fonts, high pixel densities and several zoom
levels. Consider optional manual label offsets. Keep each label visibly
associated with its part and preserve electrical clarity. This remains
future schematic editor work.

### Future inductor labels and component specifications

Phase 8.3.3-B supersedes the proposed fixed inductor default. Follow
[coil settings](../user-guide/schematic-editor.md#coil-settings) and
[empirical resistance](../science/coil-resistance.md). Preserve legacy
values and unknown construction. Link resistance and tolerance separately
for new inductors. Show nonzero DCR below inductance. Only tooltips and
stored metadata distinguish estimates within and beyond the reference range. Keep purchasing groups
separate by construction and wire. Capacitor ESR labels and automatic
[collision handling](#future-schematic-label-spacing) remain future work.

A future component-model extension will support optional resistor power
rating (W), capacitor voltage rating (V),
manufacturer and manufacturer part number. These describe parts for
documentation and purchasing. Keep them separate from electrical inputs
such as DCR. Leave unknown specifications unspecified.

### Component electrical states

Passive components have mutually exclusive **Active**, **Bypassed**
and **Open Circuit** states. Active uses the original device. Bypassed
joins both terminals with an ideal short. Open Circuit removes the branch
electrically. A driver open state remains a future consideration. Preserve symbols, connections and original properties in every
state. Distinguish each state on the schematic. Persist the choice per
version and support Undo, Redo and immediate live updates.

Resolve connectivity before solving the coupled network. Detect ideal
voltage-source shorts and other invalid topologies and report them safely.
Never substitute extreme resistances for shorts or open branches.

### Wheel navigation and value editing in Phase 6.4

Use the same modified wheel gesture over schematic and diagram surfaces.
Keep value edits out of placement, wiring, mixed selection and drag gestures.

| Input | Schematic | Magnitude diagrams |
| --- | --- | --- |
| Plain mouse wheel | Scroll vertically unless exactly one eligible part is selected. | Pan both limits together as today. |
| Plain mouse wheel with one R, L or C selected | Step the selected value up or down in its selected E-series. | Keep ordinary vertical panning. |
| Shift + wheel | Scroll horizontally. | Leave the range unchanged. |
| Cmd + wheel on macOS, Ctrl + wheel on Windows/Linux | Zoom at the pointer regardless of selection. | Change only the upper limit using the existing direction and range rules. |

Preserve middle-button panning, two-finger trackpad panning and pinch
zoom. Ordinary trackpad scrolling must never edit values. Synchronize
Component Properties, schematic labels and simulation results after each
value change. Preserve the diagram − and + buttons, 5 dB and 5 Ω steps,
lower-limit constraints and unchanged frequency axis.

### Component tolerances

Resistors and capacitors start with undefined tolerance. New inductors use ±3%. Let users
explicitly enable and enter a validated percentage. Never infer it from the
E-series. Distinguish nominal, minimum and maximum values. Save the tolerance
with the component in its crossover version.

Current nominal simulations must reuse results on tolerance-only edits.
Offer Not specified, ±1%, ±2%, ±3% (L only), ±5%, ±10%, ±20% and Custom. Preserve
explicit zero. Store the nominal percentage independently of DCR and ESR.

**SPL analysis and display.** Offer three independent overlays in the
existing [Curves menu](../user-guide/component-tolerances.md). Start all
three off and keep the solid nominal sum visible while in use.

- Selected Component evaluates both component endpoints separately while
  holding every other part nominal.
- Monte Carlo uses independent, repeatable whole-sweep draws. Default to
  1,000 uniform trials and the pointwise central 95% interval. Keep
  observed sample extremes distinct from estimated joint extremes.
- Estimated Worst Case searches the continuous joint intervals at every
  sampled frequency. Retain feasible parameter witnesses, include known
  samples and examine interior extrema. Require verified bounds and an
  accuracy statement before making any guarantee.

Use distinct paired dashed boundaries, one shaded legend key per joint
range and visible shading in both themes. Support combined display and
graphics export. Keep preliminary results out of final exports.
Reuse completed results and finish compatible work when another overlay
is enabled. A new sample may extend the estimate with feasible results
without restarting the joint search. A display change must reuse the
sample and leave the estimate intact.

Offer Tolerance Analysis in every diagram position. Estimate the maximum
absolute SPL change per component with the others held nominal. Rank
legend entries by finite peak, show its frequency and synchronize clicks
and highlighting with the schematic. Keep every relevant component
available. Edit tolerances only through Component Properties.
Clicking a curve or its legend row selects the same component. A second
click or a click in empty plot space clears only the chart highlight.
Keep hover transient and limited to the trace. The fill, peak marker,
legend emphasis and graphics export follow the persistent selection.

| Selected component value | Frequency response line |
| --- | --- |
| Nominal | Solid |
| Negative tolerance endpoint (minimum value) | Dashed |
| Positive tolerance endpoint (maximum value) | Dashed |

Identify curves by the component value used. Increasing the component value
can lower the sound pressure level (SPL).
Neither endpoint is a guaranteed upper or lower bound on the response. Future
statistical or numerical analyses must distinguish estimates from proven bounds.

Use distinct labels for the selected endpoints, including where they cross.
Further analysis of phase, impedance and guaranteed multi-component
bounds remains outside the present SPL implementation.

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
  tolerances, adjustment modes, driver assignments and per-symbol polarity.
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
from electrical components belongs to the network calculation.

Versions reference the shared project driver by its stable identifier. Each
symbol in a version independently selects normal or inverted polarity.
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

An unresolved automatic DCR blocks its active branch.
For nominal impedance calculations only, treat unspecified manual DCR
or capacitor ESR as 0 Ω. Preserve the unspecified model value and expose
the assumption through structured diagnostics. Distinguish an explicit
zero from an assumed zero. This exception never applies to missing measured
phase. See [complex impedance foundations](../development/architecture.md#complex-impedance-foundations).

Provide derived metrics only when the implemented method and available
measurements support a scientifically defensible result. This applies to
sound power, directivity index, listening window, early reflections and
predicted in-room response. Document assumptions, required coverage and
limitations for each method. Never present an estimate from insufficient
angular coverage as an exact full-space result.

**Incomplete edits.** Evaluate the effective single-source circuit by
electrical connectivity. Preserve every element on a simple path between
source terminals. An open component, dangling lead, isolated group or loop
with only one attachment cannot change a valid path's impedance, direction
choices, frequency coverage or acoustic sum. Keep inactive parts editable
and indicate the limited scope of the result. Reevaluate on rewiring.
Preserve errors for missing active loads, invalid component data, shorts
across a source, missing reference and unsolvable networks.

**Electrical sampling.** Default to 20 Hz through 20 kHz with 96 intervals
per octave and exact endpoints. Report common coverage of explicitly required
measurements and require consent before reducing a requested range. Interpolate
measured electrical impedance linearly in real and imaginary parts over
logarithmic frequency. Preserve original samples exactly at their coordinates.
Reject missing phase and extrapolation. Evaluate analytical components directly
on the selected grid. See [scientific API](../development/architecture.md#simulation-frequency-grid-and-impedance-interpolation).

**Individual acoustic responses.** Follow the [Phase 4.1 conventions](../science/acoustic-response.md).
Interpolate dB over log frequency and phase over linear frequency using an
explicit phase mode. Require known measurement voltage and calibration for
absolute pressure. Label missing references and preserve unknown phase.

**[Coherent acoustic summation](../science/acoustic-summation.md).** Combine complex
responses only at matching stored planes and angles. Require compatible
timing and directly comparable amplitudes. Keep absolute and relative scales
separate. Require a common amplitude reference for relative responses and
an explicit excitation assumption when measurement voltage is unknown.
Record assumptions separately from known evidence. Require confirmation of
distinct radiators for repeated assignments to one project driver.
Never publish an incomplete sum as a loudspeaker response.

**Open decisions.** Define the distance correction
model and the methods and measurement requirements for each derived metric
before use.

## Simulation diagrams

Start a fresh Crossover workspace in **1 + 2** with full-width SPL
above Horizontal Directivity and Impedance. Use 60% and 40% row heights
and equal lower widths. Keep Acoustic Phase, Spinorama and Horizontal
Sonogram assigned to hidden slots 4 to 6. Preserve customized profiles on
[upgrade](../user-guide/diagram-layouts.md#local-preferences-and-reset).

Support all 54 position and
type combinations and simultaneous copies. Use the title menu to replace
one diagram at a time. Persist assignments and individual presentation
choices locally. **View → Reset Diagram Layout** restores only the
selected arrangement's initial proportions.
Keep the three scientific settings shared. Never request another solution
for a presentation change. See [workspace behavior](../user-guide/simulation-workspace.md#workspace-layout).

Keep unavailable results clearly marked
and explain why they are unavailable.
A diagram's presence in the default layout does not guarantee sufficient
measurements for its curves.

Additional diagrams require implemented methods and suitable measurements.
Polar plots remain under consideration.

### Recording settings and automatic relative simulation

Conventional passive crossover design must work with ordinary FRD and
ZMA files including phase. No per-recording setup, measurement voltage or
SPL calibration is required. In relative mode use imported acoustic levels
and the electrical voltage ratio, with project adjustments applied once.
Label the result as relative. Reserve absolute pressure at the simulated
excitation for calibrated recordings with known RMS measurement voltage.

Assume common timing, phase convention, comparable excitation and amplitude
for ordinary imports without known conflicts. Identify assumptions in the
calculation. Preserve stored reference evidence and earlier confirmations.
Do not require compatibility confirmation on import, replacement or editing.
Use shortest-arc interpolation for unspecified phase formats with actual
phase samples. Block ambiguous interpolation, missing phase, conflicting
known drives and mixed scales. Require separate permission for repeated
radiators and range reduction. Keep manual metadata controls deferred and
import parsing separate. See the [workspace guide](../user-guide/simulation-workspace.md).

Show **Sum** and all available active driver responses by default at exactly
0° in one measured plane. SPL shows magnitude only. Give Acoustic Phase
its own **Curves** menu for available individual phases and the phase of
the complex sum. Use matching driver colors and a heavier neutral sum on
both plots. Preserve gaps at undefined phase and principal phase wraps.

Show all valid directional system levels simultaneously in each directivity
panel, with 0° highlighted when present. Calculate a coherent sum separately
at each exact measured plane and signed angle. Keep each valid frequency
range. Allow supported system reflections when enabled. Identify blocked
directions individually while retaining other valid results. Each plane
has an independent compact **Curves** menu. All such menus offer individual
toggles and **Show All**, with no bulk hide command. Allow an empty selection.
Visibility never changes simulation participation or marks the project modified.

### Spinorama and spatial results

Use **Spinorama** as the diagram title. The [scientific reference](../science/spinorama.md#spinorama-sources-and-scope)
is ANSI/CTA-2034-A. Support the applicable methodology with sufficient
measurements and angular coverage. Offer these six curves together.

- On Axis
- Listening Window
- Early Reflections
- Sound Power
- Sound Power Directivity Index
- Early Reflections Directivity Index

Include **Predicted In-Room Response** (PIR) as a seventh selectable
curve. Preserve the separate PIR option for future configurable diagrams.
Sound Power and smooth directivity behavior are essential design criteria.
First calculate the complex system response independently in every required
direction. Only then perform spatial or energetic averaging. Sound Power
requires energetic averaging with appropriate solid-angle weighting.
Never average SPL values in dB to obtain power.

Keep [E90 and the Available-Angle Energy Average](../science/rear-energy.md) separate
from the regular results. Identify assumptions, measured coverage and
gaps. Never label unmeasured directions as measured or imply unsupported
standards compliance. Explain insufficient data if a result cannot be justified.

Use the [quality report](../science/result-quality.md) for each result independently.
Separate configured options from actual contributions, including through
dependent curves. Identify estimates at a glance and make coverage, source
measurements, assumptions, limitations and diagnostic causes inspectable
on demand. A calculated sum can depend entirely on measured drivers.
Distinguish unavailable curves from undefined points and valid silence.
Spatial weight conveys neither accuracy nor confidence.

Follow the [spatial analysis criteria](history/spatial-milestones.md#approved-roadmap) for practical
15° sweeps, independent horizontal and vertical symmetry and subsequent
estimation. The following scope includes future diagram work.

1. Establish Spinorama, Sound Power, directivity indices and estimated
   in-room response calculations.
2. Add electrical filter transfers and electrical phase. Retain the
   independent Acoustic Phase diagram. Separate directivity and Sound
   Power where appropriate.
3. Phase 7.2.2-B supports [limited measurement sets](../science/spinorama.md#practical-spinorama-with-incomplete-angular-coverage)
   and provides
   a partial window, available-angle index and horizontal and partial-rear
   reflection levels and indices. Use no implicit full-space estimate.
   Keep estimated PIR and H_decay as future research candidates.
4. **7.3-A – Flexible Diagram Selection and Extensible Diagram Architecture**
   is complete and natively accepted on Apple Silicon. The independent
   audit and [Performance Optimization A and A.1](history/performance-a.md) are
   complete. B is deferred. Follow the [approved sequence](roadmap.md#approved-sequence).
5. **7.3-A.1** introduces synchronized axes and common frequency labels.
6. **7.3-A.2** improves schematic selection, menus and curve styles.
   Use the [Spinorama context menu](ui-design-guidelines.md#spinorama-header-in-phase-73-a2)
   for application-wide settings. [Delayed curve identification](ui-design-guidelines.md#delayed-curve-identification)
   supplements immediate highlighting. Phase 8.3.3-B implements the inductor label.
7. **7.3-A.3** stabilizes [error presentation and schematic accents](../development/error-presentation.md).
   The maintainer accepted 7.3-A.1 through 7.3-A.3 and the current balance
   correction on Apple Silicon. [Component electrical states](#component-electrical-states)
   were delivered in 7.5-A.
8. The [resource review](history/pre-sonogram-review.md) and native smoke test
   preceded **7.3-B**. The maintainer accepted the [sonogram presentation,
   Turbo palette and workspace integration](../science/sonograms.md#native-acceptance)
   on Apple Silicon. Keep the extended native resource checks open.
9. **7.3.1** delivered [conventional Group Delay](../science/group-delay.md), accepted
   by the maintainer on Apple Silicon macOS.
10. **7.4-A** delivered [appearance preferences](#appearance-preferences-in-phase-74-a)
    and [Palette A](#scientific-curve-palette-a), accepted on Apple Silicon macOS.
    **7.4-B** completed [compact headers](#consistent-diagram-headers-and-controls) with native acceptance on Apple Silicon macOS.
    **7.4-C and D** implement [eight layouts, temporary maximization,
    splitters and persistence](../user-guide/diagram-layouts.md). **7.4-E** covers
    [adaptive rendering](#diagram-configuration).
    **7.4-F** adds [interactive numeric input fields](#interactive-numeric-input-fields).
    **7.4-G** adds [schematic zoom and navigation](#schematic-zoom-and-navigation) before the external Alpha.
11. **7.5-A** integrates [editing, comparison, temporary references and recovery](../user-guide/crossover-comparison.md).
12. **7.5-B** integrates per-plot legends, [graphical export and bills of materials](../user-guide/export.md).
    The maintainer [accepted both phases](history/phase-75-acceptance.md) on Apple Silicon macOS.

Integrate and validate the science and complete native acceptance at
each applicable stage.

Keep [tolerance analysis](#component-tolerances) independent of nominal
display preferences and of future guaranteed bounds.

### Phase 7.6-B verification

**Recovery evidence.** The independent maintainer
checklist left P-46 (intentional recovery discard), P-47 (named recovery),
P-48 (unnamed recovery) and P-49 (fallback to the second generation)
untested during native review. [Isolated automated checks](../windows-alpha.md#recovery-and-file-safety)
now exercise all four with disposable data and verify unchanged originals. See the [owner results](history/phase-75-acceptance.md#owner-results-and-focused-retest).

Also verify project portability for both [schema 3](../development/project-format.md#schema-3)
and [schema 4](../development/project-format.md#schema-4). Use an all-active version set
and one with a passive state override respectively.

1. Save a representative project with imported frequency responses,
   measured acoustic phase, horizontal and vertical angular measurements
   and complex impedance. Record driver properties, multiple crossover
   versions, passive properties and applicable states, and scientific results.
2. In an isolated test environment make the original measurement files
   unavailable. Independently open a copy of each `.lss` with no access
   to the original directories, local driver libraries or a warm application cache.
3. Verify the required measurements, driver properties and versions
   survive, then recalculate and compare the scientific results.
4. Compare the embedded samples and metadata to the originals. Check
   independence from absolute paths and external files, and avoid
   disclosing private paths. Record results for each schema and machine.

[Automated transfers](../windows-alpha.md#single-file-transfer) cover both schemas
in fresh processes. Cross-machine and Windows desktop verification remain open.

### Spatial settings and Directivity in Phase 7.1.4

Phase 7.1.4-A provides the [programmatic request](../science/live-spatial.md).
The desktop uses persistent local preferences for spatial analysis.

Provide readily accessible **Spatial Calculation Settings** with independent
**Assume horizontal symmetry**, **Assume vertical symmetry** and
**Estimate rear radiation** options, all off by default. Explain that
the last option estimates missing integrated rear energy for suitable
conventional front-radiating loudspeakers. When symmetry is enabled,
missing directions can use their opposite in that plane. Originals
always take priority. Preserve recordings.
Refresh affected live and spatial results on change without recurring
modal prompts. Persist the three scientific choices locally for the
whole application across launches, projects, versions and duplication.
These local choices never modify a design or add project fields.
A system symmetry choice cannot establish symmetry for individual drivers.

Follow the [integration review](../development/architecture.md#spatial-integration-in-714-a).

Label Estimated Sound Power and Estimated SPDI as estimates. Offer
Available-Angle Energy Average as a solid blue curve, visible by default
when available. Respect saved visibility. Use the
[mixed and DI-only mappings](../user-guide/simulation-workspace.md#spinorama-index-display).
Preserve independent DI preferences. Report scientific index values in dB
in Data Tips without a right axis.
Explain unavailable results on demand, including missing plane coverage.
Keep gaps in regular results explicit. Preserve coverage, provenance
and limitations as described in the [controls](ui-design-guidelines.md#spatial-controls-in-phase-714).

In each Directivity **Curves** menu, group **Positive**, **Negative**
and **Both** under **Direction**. Mark the current selection and
start each plane in **Positive** on first use. Include 0° in every mode,
initially visible. Preserve individual **Curves** choices across switches,
including a hidden 0°.
Show originals and available reflected counterparts by default within
the filter. Support interpolated angles without listing the entire 5°
grid by default. Omit unavailable traces. Measured negative angles must
work even with symmetry off.

Match colors at equal absolute angles. In Both use positive solid and
negative dashed lines and a distinctive neutral 0°. Single sides may
use solid lines. Indicate provenance separately in labels or Data Tips.
Retain dynamic highlighting. Persist the two filters independently in
local settings across projects and restarts. Filters, visibility, line
style, cursor and hover must preserve project state and the complete
scientific inputs and results. Carry provenance into Spinorama, sonograms
and the configurable workspace.

### Electrical and acoustic phase in Phase 7

Retain optional electrical impedance phase on the Impedance plot.
Filter Transfer should show electrical transfer magnitude with optional
electrical filter phase. Clearly distinguish acoustic phase, electrical
filter phase and impedance phase in axis labels, units, readouts and
presentation controls. Use the same interaction conventions throughout.

The [Phase 4.4 validation](../user-guide/simulation-workspace.md#phase-44--deferred-validation)
will compare AAEA with VituixCAD under reduced angular resolution and
reduced angular coverage. This remains deferred.

### Group Delay in Phase 7.3.1

After sonograms and before the configurable workspace, offer **Group Delay**
as a selectable diagram in milliseconds. Keep the six default positions.
Preserve the independent wrapped **Acoustic Phase** diagram and its gaps
at discontinuities. Do not require a shared phase and delay dual axis.

Offer conventional Group Delay for the system and each active electrically
filtered driver with adequate phase and timing. Give each curve independent
visibility. Reuse driver colors,
Sum styling, navigation, Measurement Cursor, diagram-specific Data Tips
and dynamic highlighting. Derive system delay from the coherent complex
sum. Averaging driver delays loses the effects of interference. Follow
the [scientific validation plan](../science/spinorama.md#delay-validation)
and leave unsupported intervals empty.

Start with just the system visible and a local −2 to +8 ms range.
Preserve signed delays and real offsets. Show limitations in Result details.
A valid magnitude alone cannot supply conventional delay. Preserve the
[scientific reference and excess tests](../science/group-delay.md#minimum-phase-estimate)
separately. Minimum Phase GD, Excess Group Delay, reconstruction controls,
manual tails and measurement validity metadata are deferred without a
deadline or initial external Alpha dependency.

### Future driver Phase Source

The approved default and preferred source for every imported measurement
is **Measured Phase**, including existing projects. Offer **Minimum Phase**
only by explicit selection per driver instance in the crossover editor,
preferably in Component Properties. Never replace measured phase silently.
Missing, unsupported or questionable data must never trigger automatic
reconstruction. Explain missing or unsupported phase and keep operations
requiring unavailable phase disabled.

Store the choice per instance and crossover version in the project.
Copy it independently on version duplication. Preserve the imported
recording so returning to Measured Phase is lossless. Analysis and driver
excitation are separate decisions. Selecting any future Minimum Phase GD
curve must leave the crossover simulation unchanged.

For Minimum Phase, reconstruct from the original applicable acoustic
magnitude, preserving it within independently justified numerical error.
Identify reconstruction and its limitations. Retain independent polarity,
user timing and distance corrections under documented reference conventions.
Resolve relative timing and acoustic centers without silently removing or
applying measured delay twice. Treat on-axis and off-axis data consistently.
Plan project migration before implementation. Recompute affected
coherent sums and directional results and invalidate
dependent caches. Review the [architecture and alignment questions](../development/architecture.md#future-phase-source)
before implementation. No selector, model field or migration ships in 7.3.1.

### Diagram configuration

**7.4-B** retains the standard six positions with
[compact header controls](#consistent-diagram-headers-and-controls).
The maintainer [accepted 7.4-C and 7.4-D](../user-guide/diagram-layouts.md#native-layout-validation)
on Apple Silicon macOS, including the revised reset and divider behavior.
Later packages require separate approval.

**7.4-C** provides a graphical selector. Use accurate miniature views,
an unmistakable active state, names where useful, mouse and keyboard
access and an accessible return to the default. Exclude the side-by-side
2 × 1 layout. Offer exactly these eight arrangements.

| Layout | Arrangement |
| --- | --- |
| 2 × 3 | Two aligned columns and three rows |
| 2 × 2 | Four initially equal panels |
| 1 + 4 | Full-width upper panel above a two-by-two grid |
| 1 + 2 | Default full-width upper panel above two smaller panels |
| 2 + 1 | Two smaller panels above a full-width lower panel |
| 1 × 3 | Three full-width panels stacked vertically |
| 1 × 2 | Two full-width panels stacked vertically |
| 1 × 1 | One panel |

Let users select the type independently in each position, including
multiple instances of one type. Offer only implemented views. Candidates
include frequency response, impedance, acoustic and electrical phase,
power response, directivity index, horizontal and vertical directivity,
horizontal and vertical sonograms, electrical transfer functions and
group delay. Never add a placeholder to fill the list.
An implemented view with insufficient measurements must explain the gap.

Keep independent and synchronized axes, curve visibility and interactive
legends. Double-click a noninteractive header area or empty plot space, or use the context
menu to maximize and restore. Escape restores too. Keep the crossover
editor visible and fully usable. Restore the exact previous layout,
axes, visible curves and inspection state. Reuse scientific results.

In both the chosen 1 × 1 layout and temporary maximization, keep the
header directly below workspace navigation. Center only the chart in
the remaining space as needed for approximately 4:3. Allow margins,
avoid excessive empty space and favor readable labels without clipping
or distortion. Retain linked frequency navigation and inspection.

**7.4-D** adds adjustable splitters between diagrams and local
persistence. Restore the selected layout, per-position assignments,
individual display preferences, splitter proportions and temporarily
hidden configurations across restarts and projects. Use the existing
clickable titles for type selection.
Keep separate proportions for every arrangement. Align the column boundary
across paired rows. Protect minimum sizes and recover preferred proportions
when constraints relax. Closing while maximized must restore the underlying
selection. Drag dividers to resize adjacent regions. Double-clicking a
divider must leave the display and saved preferences unchanged.

Reset Diagram Layout ends temporary maximization and persistently restores
the selected arrangement's initial proportions. Keep the selected layout,
all visible and hidden assignments, display settings, curve choices, filters,
axis ranges and links, and other layouts' proportions. Leave an explicit
1 × 1 unchanged. Preserve project data and original measurements. Consider
named presets later. Exclude unrestricted floating docks and unlimited
diagram creation. Diagram exchange by drag and drop is an optional
enhancement to reconsider after external Alpha feedback. It is outside
Phase 7.4 and imposes no requirement on the initial Alpha.

[7.4-E](../development/adaptive-sonograms.md) adapts sonogram rasters to chart size and pixel density.
Share scientific data, bound caches and raster memory, release inactive
images and avoid repeated calculation while resizing. Compare identical
realistic two-, three- and four-way systems with and without visible
sonograms. Retain the scientific model and Turbo default.

#### Scientific curve Palette A

The maintainer explicitly accepted Palette A visually on Apple Silicon
macOS. Phase 7.4-A applies these colors to compatible system and
filtered driver responses. See [identity and visual checks](../user-guide/appearance.md).

| Role | Dark Theme | Light Theme |
| --- | --- | --- |
| System response | #E8EDF2 | #202832 |
| Driver 1 | #669DFF | #245BCD |
| Driver 2 | #FFAB52 | #C45100 |
| Driver 3 | #52CE96 | #008354 |
| Driver 4 | #B397F5 | #7741BC |
| Driver 5 | #F27B82 | #BC3044 |
| Driver 6 | #D9C85C | #827200 |

Keep the system visually dominant. Preserve each driver's assigned color
across SPL, Acoustic Phase, Group Delay and compatible diagram instances,
even when other curves are hidden. Use primary blue for impedance where
appropriate and for future Minimum Phase GD. Reserve dashed orange for
future Excess Group Delay. Match identification, Data Tips, cursor markers
and highlighting to the curve. Fit version comparisons and the temporary reference into
the same hierarchy.

Use stable schematic identities before filtering. Keep slots beyond six
distinct where possible using a deterministic hue progression. Evaluate
thin overlapping curves and color vision accessibility in both themes.
Review the running application before acceptance and consider additional
labels or line patterns if needed. Separate
approval is required to change Spinorama scientific colors, angular
Directivity gradients, Turbo or Classic sonograms, schematic interaction
colors, diagnostics and warnings, branding or navigation accents.

#### Simulation diagnostics in Phase 7.4

Retain the 7.3-A.2 removal of the permanent success line below the
crossover editor. Keep generic success and calibration messages out of
diagram tooltips. Show actionable [diagnostics](../user-guide/schematic-editor.md#feedback-and-counts)
only when needed. Keep the application-wide project status
bar with save status, crossover version and relevant project statistics.

Explain what prevents calculation and how to resolve it. Identify missing
data in the affected diagram. Avoid warnings for electrically inactive
components that leave results valid. Keep scientifically relevant context,
including relative levels, available on demand and clearly mark estimated
Spinorama results. Preserve the Measurement Cursor, diagram-specific Data
Tips and dynamic highlighting. Avoid disruptive layout changes and
repeated modal dialogs.

#### Frequency axes in Phase 7.3-A.1

Use one logarithmic frequency-axis implementation across compatible
measurement and simulation plots, including Spinorama, Group Delay and
both sonograms. For 20 Hz to 20 kHz prefer major labels
`20 Hz, 50, 100, 200, 500, 1k, 2k, 5k, 10k, 20k`. Use a single row.
Give the actual lower boundary in Hz below 1000 Hz and in kHz otherwise.
Keep its number aligned with the tick where space permits. Prioritize both
endpoints over nearby intermediate labels. Share major and minor
tick rules, grid styles, label formats, axis fonts and geometry. Align
equivalent frequency coordinates across comparable plots. The maintainer
observed that a small window-width increase restored the complete label
set on diagrams that previously differed. Investigate actual plot widths
and reserved vertical-axis margins even when panel widths match.

Use equal column widths and compatible plot geometry where practical.
Group visible comparable diagrams by equivalent frequency range and column span. Choose
one common label set using the narrowest plot area in each group. Show
all preferred labels whenever they fit. Otherwise reduce density together.
Keep existing font sizes, stable geometry and optimized cursor rendering.
Avoid overlap, needless omissions and rapid switching near thresholds.
Respect independent ranges, synchronized navigation and configurable
layouts. See the [width and scaling checks](ui-design-guidelines.md#frequency-grids-and-navigation-in-phase-73-a1).

#### Consistent diagram headers and controls

Phase 7.4-B preserves the clickable title and dropdown indicator,
visible **Curves** text button, visually grouped **−** and **+** controls
where applicable, and the appropriate unit. Keep the title left and
center Curves across the complete header wherever space permits. Keep
the unit and range buttons on the right. Use the same joined range pair
and regular action weight in Drivers and Crossover.
Keep placement stable across states. Keep frequent actions direct
and specialized settings in their menus, including sonogram settings.
Keep interactive controls out of maximize gestures and omit a permanent
maximize icon. This supersedes earlier proposals to remove these controls.
Retain mouse and keyboard operation, **Axis Settings** and **Reset View**.
Combine direction mode and visibility in one menu per Directivity plot.
Mark the active mode in the menu and retain the **Curves** label.
Preserve the [7.3-A.2 Spinorama menu refinement](ui-design-guidelines.md#spinorama-header-in-phase-73-a2).
Preserve existing behavior, independent preferences, shared navigation
and coordinated adaptive frequency labels. See the approved
[header design guidelines](ui-design-guidelines.md#diagram-headers-in-phase-74).

Coordinate [context menus](ui-design-guidelines.md#planned-context-menu-consistency)
in Phase 7.3-A.2 and general UI refinement. Use consistent action order and
separate general view actions from diagram-specific tools, including in
Spinorama and sonograms. Group schematic component, driver, wire and
multi-selection actions consistently. Put destructive commands last after
a separator. Omit empty groups and redundant separators throughout.

#### Directivity sonograms

Provide distinct [horizontal and vertical frequency-angle diagrams](../science/sonograms.md) in 7.3-B.
Identify the plane, quantity, reference and units with a color scale and
legend. Offer absolute levels only with suitable reference data.
Offer on-axis normalization only
where a compatible on-axis response exists at the corresponding frequencies.
Show the distinction between measured values, supported interpolation
and unavailable regions. Never invent missing angles or treat unavailable
data as measured zero. See the [reuse assessment](../development/architecture.md#diagram-presentation).

### SPL mouse wheel

Use [Cmd on macOS and Ctrl on Windows/Linux](#wheel-navigation-and-value-editing-in-phase-64)
for range changes. Each wheel step
changes only the SPL boundaries shown below. A positive
change moves a boundary toward higher SPL values.

| Gesture | Lower boundary | Upper boundary | Displayed SPL range |
| --- | ---: | ---: | --- |
| Wheel up | +5 dB | +5 dB | Unchanged |
| Wheel down | −5 dB | −5 dB | Unchanged |
| Cmd/Ctrl + wheel up | Unchanged | +5 dB | Widens by 5 dB |
| Cmd/Ctrl + wheel down | Unchanged | −5 dB | Narrows by 5 dB |

Ordinary scrolling pans vertically. Neither gesture changes the frequency
axis or simulation data. Do not use two-axis wheel zoom by default. Apply the
[vertical display limits](ui-design-guidelines.md#engineering-grids-and-plot-ranges)
to the primary axes in Drivers and Crossover. SPL and both directivity
levels stay within ±150 dB, impedance magnitude within 0 to 150 Ω and
wrapped Acoustic Phase within ±180°. Keep default views, source data,
calculations and extrema independent of these navigation limits.

### Phase 2.6 viewport controls

Keep the SPL wheel behavior and range validation above. Add compact + and −
buttons in the diagram header equivalent to Cmd/Ctrl + wheel up and down.
Apply the same controls to impedance in 5 Ω steps. Ordinary scrolling moves
both limits together, while Cmd/Ctrl + wheel and the buttons change only the
upper limit. Keep the frequency axis and underlying values unchanged.
Verify native macOS mouse wheels and trackpads, including fine scrolling.

Provide local settings and resets on Drivers plots. In Crossover follow
the [axis links](#synchronization) for settings and resets. Apply 5 dB steps to both directivity
plots and 45° steps to Acoustic Phase within −180° to +180°. Reserve
font-based axis space to prevent tick changes from moving the data area.
Keep automatic fitting for detached relative directional views. Absolute
SPL views use 60–110 dB SPL with 5 dB steps on first use and reset. Shift
plus wheel changes the upper SPL limit by one step.
Keep frequency
logarithmic and impedance magnitude non-negative. Only Drivers plots and
Crossover Impedance offer optional dashed phase on a secondary degree axis.
Crossover SPL has no phase layer, secondary axis or phase controls.
Preserve manual limits through normal data and layout changes. View
changes must leave the project and source measurements untouched.
See [diagram controls](../user-guide/measurement-import.md#diagram-controls).

### Show Min/Max for impedance

Offer **Show Min/Max** for measured driver impedance and simulated system
impedance. For each curve, display the minimum and maximum impedance magnitude
in ohms and the corresponding frequencies in Hz. Mark both extrema unobtrusively
on the curve. Use the complete valid range of unsmoothed data, independent of
the visible frequency window. Recompute whenever the underlying data changes.

Enable the single switch by default and on **Reset View** for that plot.
Restore explicit local choices first. The older shared preference applies
only to Drivers and the original Crossover impedance position when their
own choices are absent. Persist each instance independently across restarts
without modifying project data. Keep legend visibility independent.
[Graphics export](../user-guide/export.md#impedance-annotations) retains its two separate
controls. Both default to enabled and turn on again after Graphics **Reset**.

### Optional measurement cursor

Reuse the same inspection feature in Drivers and Crossover. Show frequency,
level, impedance or acoustic phase with units. Include the actual signed
angle for directional traces. Identify simulated curves. Retain the
distinction between exact samples and interpolated display values internally.
Use the same visible format for both to avoid cursor flicker. Never invent
missing phase. Keep the readout clear of the curves wherever possible.

Share frequency across plots and show one [diagram-specific Data Tip](ui-design-guidelines.md#diagram-inspection)
on the active plot. Distinguish total system and measured driver impedance.
Include valid phase even when the secondary trace is hidden. Reuse unchanged
plot content during motion, retain the last pointer position and keep
inspection independent of simulation and project modification.

Automatically emphasize one trace in the active plot. With the cursor
enabled, follow the Data Tip selection. With it disabled, use independent
five-pixel proximity in logical display coordinates. Preserve all original
curve colors, gaps, references and other plots' marker behavior.

Reuse Spinorama frequency inspection for future Filter Transfer and
Group Delay plots. Sonograms require additional coordinate-specific
inspection using frequency, direction and the level at that position.

#### Measurement Cursor Data Tip positioning

The previous collision scoring could select a position below the
pointer to avoid another marker, even with ample room above. Keep
that scoring for horizontal placement only.

Keep the Data Tip above the pointer throughout normal movement. At the
top retain the existing containment within the plot. Remove automatic
placement below the pointer. Neither changing curves nor switching
horizontal sides may trigger a vertical flip. Preserve horizontal
placement, side switching and boundary handling in full. Retain the
existing readouts, synchronization, dynamic highlighting, rendering
caches and cursor performance across all applicable diagrams and both
themes. Follow the [positioning regression plan](ui-design-guidelines.md#data-tip-positioning-correction).

### Synchronization

Phase 7.3-A.1 provides two global visual preferences in **View → Crossover
Axes** and individual **Link Frequency Axis** and **Link Level Axis** actions
in applicable diagram menus. Start all links enabled. Unlink without a
range jump. Rejoin using the group's current bounds. Store individual
choices by position and type. Global switches preserve individual choices. Persist both across restarts
and project changes. Keep the shared cursor frequency independent of
either option. Users can disable either link for independent inspection,
including simultaneous overview and detail views.

- **Synchronize SPL Axes** starts enabled. Share the actual lower and
  upper visible limits across compatible SPL, Spinorama level, horizontal
  and vertical Directivity and future acoustic level axes. Apply vertical
  scrolling, range changes, compatible −/+ controls, manual limits and
  relevant resets to that shared range. Equal scroll increments alone
  would preserve mismatched limits.
- **Synchronize Frequency Axes** links the visible frequency interval
  for zoom, pan and manual changes across compatible SPL, Acoustic Phase,
  Impedance, Spinorama, both Directivity planes, Group Delay and both
  sonograms. Enable it by default. Keep each curve within
  its actual frequency coverage without extrapolation.

Check quantity, reference and normalization before linking levels.
Absolute, relative and normalized curves can use dB with incompatible
meanings. Preserve their original conventions. Exclude phase, impedance,
delay, Spinorama directivity indices and sonogram angles from level
synchronization. The approved independent sonogram scales use Turbo by
default and offer Classic. Keep a fixed span and upper limit during edits.
Offer optional 3, 6 and 10 dB contours and discrete angular bands. Preserve
positive differences in the cursor even when the palette saturates.
See the [workspace regression and performance requirements](../user-guide/simulation-workspace.md#shared-navigation).

When replacing an acoustic diagram, retain compatible visible limits.
For example, transfer 60–110 dB from SPL to Horizontal Directivity only
when their references and axis meanings agree. New instances join the
current linked range without resetting other views. Keep independent
settings when unlinked. Navigation changes neither the simulation
nor the project modification state.

### Version comparison and temporary reference

[Phase 7.5-A](../user-guide/crossover-comparison.md) integrates Set Reference and Compare
in Crossover. Retain one editable version, up to two comparison versions
and one independent session-only reference. Restore is undoable. Clear
keeps current edits. Neither command can resurrect the temporary reference.
Use versions for permanent alternatives. Persistent snapshots and snapshot
management are excluded. External measurement overlays and customized
line styles remain separate future considerations.

Keep derived results separate from history, recovery, local preferences
and persistent inputs. Use only scientifically compatible data for
differences. Include automatic local recovery for named and unnamed
projects without automatically overwriting original files.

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
optional. Telemetry and analytics require explicit maintainer approval.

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
  selections.

Keep the preferred diagram layout, per-position diagram types and both
[axis synchronization preferences](#synchronization) outside the project
file as [global preferences](#diagram-configuration).
Support cross-platform portability and
reproducibility within documented compatible simulation-engine versions.

Use a documented, portable data format with explicit format or schema versions
and support for future migrations. Validate projects and external data, handle
malformed files safely and never execute embedded code or use executable
serialization. Protect the existing valid project if saving fails.

Use the [versioned .lss ZIP container](../development/project-format.md). Phase 5.1
covers the current domain state and recording confirmations through the
application API. Project-specific diagram configuration remains a future
requirement. Keep current UI state and global preferences outside the file.
The [Phase 5.2 workflow](#phase-52-project-navigation-and-import-dialogs)
covers desktop integration.

## Future Import, Export and Interoperability

Investigate whether existing VituixCAD projects can be converted into
native LoudspeakerStudio projects. Keep the original project files unchanged.
Full conversion cannot be assumed before the feasibility study.

- Review available format documentation, technical compatibility, licensing
  and interoperability considerations.
- Determine how to locate and access externally referenced measurement
  files and report missing data.
- Map driver definitions, measurement data and supported electrical circuit
  topology to the native domain model. Include component values, supported
  parasitic properties, driver polarity, geometry and reference properties.
- Preserve schematic layout where possible. Report unsupported and ambiguous
  properties transparently.
- Independently compare scientific results before and after conversion.

This is a long-term feasibility study. No importer is available.

## Schematic Export & Bill of Materials (BOM)

Retain the [active-version instance counts](../user-guide/schematic-editor.md#feedback-and-counts)
before purchasing consolidation, including disconnected passives and any
bypassed or open placements.

**Phase 7.5-B is accepted on Apple Silicon macOS.** See the
[output guide](../user-guide/export.md) for supported settings and the current physical
specifications. Keep future purchasing attributes in the grouping rules
as they become available. Export the crossover
schematic, an individual diagram or the current diagram layout as PNG or
PDF only. Offer independent Light and Dark rendering, an optional
schematic grid, transparent PNG where appropriate, optional project and
version identification, component values and diagram legends. Provide
resolution and paper settings. Preserve the complete drawing independently
of viewport, zoom and selection. Allow all ten diagram types and
independent version export without changing the workspace. Keep
[output preferences](../user-guide/export.md#remembered-settings) local and independent
for each dialog. Remember the whole graphic aspect ratio per content
type, including custom PNG dimensions and custom PDF proportions.
Fit the graphic on the chosen paper without distortion. Enable branding
independently by default in both dialogs. Keep CSV free of branding.
Support primary impedance markers. Let the live Automatic key identify
visible comparisons and references, with explicit per-plot overrides.
Provide automatic collision checks,
explicit corners and a below-plot legend independently of the live view.

Offer a CSV or PDF bill of materials with optional drivers and purchasing
checkboxes. Start PDF purchasing sheets in A4 portrait. Combine values
and engineering units in print and keep numeric CSV fields separate.
Identify designations, DCR, ESR and tolerance. Make the
treatment of bypassed and open components explicit. Preserve the
following purchasing rules.

- **Component list.** Identify each component individually and sort
  designations naturally, for example R1, R2, R10.
- **Consolidated shopping list.** Retain the original designations and
  combine quantities only for identical relevant specifications. Compare
  component type, nominal value, DCR and other electrical properties,
  power and voltage ratings, wire diameter, tolerance, manufacturer and
  part number where applicable. An unspecified property cannot confirm a
  match to a specified one. Two otherwise identical 4.7 Ω, 10 W resistors
  give one entry with quantity two. A 4.7 Ω, 20 W resistor stays separate.
- **Loudspeaker count.** Multiply purchasing quantities for a stereo pair
  or larger build. Leave the individual component list, schematic and
  electrical simulation unchanged.

Numerical simulation result export in FRD, ZMA, CSV or TXT is deferred.
The CSV approval here covers purchasing data only.

## Enclosure workspace

The [Enclosure requirements](enclosure.md) define the approved scope and
[delivery sequence](roadmap.md#enclosure-after-publication). 8.6-A starts [Simulation](../user-guide/enclosure.md#explore-the-workspace)
with an explicit choice of active driver. A successful choice creates
one visible net-volume variant. Use one RMS input across the project.
Keep wiring, filters and principle history specific to each variant.
Duplicate shares the project driver. Create Cabinet captures separate
data. Preserve [assignment rules](enclosure.md#assignment-rules), nominal
wiring and legacy [volume definitions](enclosure.md#volume-definition).
Keep [Resonances](../user-guide/enclosure.md#explore-resonances) for direct
placement and cavity and duct frequencies of one selected cabinet chamber. Preserve the existing complex
response. Exclude unvalidated position, absorber and material effects.
Offer Compact, Floorstanding and Low Profile as checked geometric
proposals in Cabinet Designer. Retain one-step undoable adoption.
Keep **Drivers | Enclosure | Crossover** in one
project. Enclosure is optional. Preserve measurement-only design without
complete Thiele-Small data. Retain one Crossover workspace with optional
[Low Frequency Extension](enclosure.md#low-frequency-extension) per driver
and version, disabled by default. Allow any existing chamber
regardless of driver ID and navigate directly to it. Keep geometry in Enclosure and
synchronize Component Properties with both movable SPL boundaries.
Follow the [transition controls](ui-design-guidelines.md#low-frequency-transition-controls)
and [on-axis signal path](../science/low-frequency-extension.md).
Keep measured impedance and directional analysis unchanged.

## Deferred features

- Longer-term research into horns beyond the [approved enclosure models](enclosure.md#drivers-and-model-scope).
- Baffle geometry design and diffraction simulation, graphical driver
  placement, X/Y/Z coordinates, geometric propagation delays, acoustic-center
  geometry and individual driver orientation.
- Combining measurements taken on different driver reference axes, merging
  near-field and far-field measurements and SPL tracing tools.
- Active crossovers, DSP and automatic crossover optimization.
- Guaranteed multi-component extrema and correlated tolerance models.

### Bass-reflex port end corrections

Phase 8.2.4 provides [standard and manual end corrections](../science/enclosure-tuning.md#openings).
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
