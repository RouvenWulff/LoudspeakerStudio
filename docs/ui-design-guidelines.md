# LoudspeakerStudio UI design guidelines

The [product requirements](product-requirements.md) define the intended
workflow. These guidelines distinguish those requirements from the current
visual defaults, which can change after native desktop review.

## Approved product and interaction requirements

- Keep engineering work in one resizable window. Use compact navigation at
  the top, project status at the bottom, the crossover at left and diagrams
  at right. Reserve dialogs for focused decisions. Only offer working actions.
- Prioritize space for the schematic and diagrams. Use restrained separators,
  flat controls and clear typography. Avoid gradients, bevels, oversized cards
  and decorative animations.
- Let users resize panels in each workspace and adjust the schematic and properties
  independently. Keep the properties header accessible when collapsed.
  Theme changes preserve the layout, project, active version and modified flag.
- Use English labels and explicit physical units. Keep unknown data distinct
  from measured zero. Never draw sample results to fill an empty diagram.
  Keep the reason for unavailable results accessible.
- Identify versions by UUID. When names repeat, show assigned numbers to
  distinguish them. Keep deletion of the last version unavailable. Confirm
  destructive edits and make cancellation safe.
- Respect platform keyboard conventions. Scope R, L, C, G and D to the
  focused schematic. Keep controls keyboard accessible, with a visible focus
  indicator, meaningful names and tooltips for icon-only actions. Use text or
  shape as well as color to communicate selection and expanded state.

## Current visual defaults

### Color and branding

Start in dark mode. Offer light mode in the header and **View → Theme**.
Theme selection is local to the session. Define colors in
[`ui/appearance.py`](../src/loudspeakerstudio/ui/appearance.py). Use the Qt palette
for standard widgets and scoped styles for workspace controls. Apply the
same colors to custom painting and PyQtGraph.

| Role | Dark | Light |
| --- | --- | --- |
| Application background | `#1C2128` | `#E9EDF1` |
| Schematic and plot background | `#151A20` | `#FFFFFF` |
| Panel header | `#242A32` | `#F0F2F5` |
| Border, separator and pressed button | `#303842` | `#CDD4DC` |
| Major grid | `#343D47` | `#D2D8DF` |
| Minor grid | `#252C34` | `#EDF0F3` |
| Primary text | `#E4E8ED` | `#25313D` |
| Secondary text and axes | `#9DAAB8` | `#647487` |
| Brand color | `#B30505` | `#B30505` |
| Interactive accent and keyboard focus | `#E34B4B` | `#B30505` |
| Accent hover | `#F06464` | `#D10B0B` |
| Header wordmark, “Studio” | `#F06464` | `#B30505` |
| Hover and selection background | `#3A4654` | `#D7E0EA` |
| Disabled control | `#707E8F` | `#8592A0` |
| Open terminal ring | `#E8A94F` | `#A15A06` |
| Schematic selection and editing | `#65CCE3` | `#006D89` |
| Schematic dots | `#475463` | `#ADB9C6` |

The LoudspeakerStudio brand color is fixed at RGB (179, 5, 5). Use the
interactive accent for the active workspace underline and focus outlines.
Use the hover accent for splitter handles, the version selector border and
focused buttons under the pointer. Keep neutral button fills and use separate
cues for warnings, errors and destructive actions.

Use the compact LoudspeakerStudio wordmark in the header. In dark mode,
the lighter red keeps “Studio” legible against the application background.
Show the full product name and subtitle, **Loudspeaker Engineering Software**,
in the window title. Use the original
[`assets/logo.png`](../assets/logo.png) for About and the window icon.

In About, show the complete artwork at up to 400 logical pixels wide on a
dark background in both themes. Preserve its proportions and use the artwork
as the only visible heading. Show the installed version, development build
designation when applicable, description and license below it. Use the active
theme for the dialog body, repository link and Close button. Open the external
browser only when the user activates the link. Support Tab, Return and Escape.

### Dropdown placement

Use the shared list popup for crossover versions, driver classification
and import settings. Prefer the area below the control on its current
screen. If it does not fit, use the larger side, clamp to usable screen
geometry in logical coordinates and scroll long lists. Keep the selected
item visible. Escape cancels and Return confirms the highlighted item.

### Typography, spacing and controls

Use the platform system font and Qt logical pixels. Allow header height to
grow with font metrics. Keep labels readable at smaller sizes by reducing
label density before reducing font size.

| Role | Treatment |
| --- | --- |
| Wordmark | Bold, two points above the system size |
| Active workspace | Bold with a short accent underline |
| Panel title | Bold, vertically centered, aligned left |
| Controls | Regular system font, primary text |
| Axis labels and units | Regular, secondary text, units aligned right in the header |
| Secondary information | Regular, muted, with a clear background behind text |
| Status bar | Single compact row, primary state and secondary counts |

Use a common header and control height of at least 28 logical pixels. Give
diagram titles and units 10 pixels of outside inset and at least 6 pixels
between them. Separate panels with one-pixel rules. Keep the version row
above the vertical splitter, with 5 pixels of vertical inset, 2 pixels
between controls and 18-pixel line icons in equal square buttons.

Use a flat version selector with a thin border and a visible down chevron.
Retain Qt's popup, arrow-key navigation and selection behavior. Show a
distinct hover fill or border, a stronger pressed state and an accent focus
outline. Keep disabled symbols recognizable. Use the same icon weight and
spacing across both themes. Scope styling to avoid changing native dialogs.

### Splitters and properties

In Crossover, apply the initial 35% left / 65% right split after the first window layout.
Within the left workspace, allocate 65% of the remaining height to the
schematic and 35% to Component Properties, including its header. Use
6-pixel handles with directional cursors and hover feedback. Respect minimum
sizes during window resizing. Do not reset a user's split on resize.

Click anywhere in the flat properties header, press Space when focused or
use **View → Component Properties**. Show a right chevron when collapsed
and a down chevron when expanded. Release the content space to the schematic,
disable the vertical handle while collapsed and restore the previous proportion
when expanded. **View → Reset Workspace Layout** expands the panel and resets
both proportions. The scroll area currently displays **No component selected**.

### Drivers workspace

Order the header as LoudspeakerStudio, project name with edit icon,
**Drivers**, then **Crossover**. Separate the project controls from navigation.
Elide long names and expose the full name on hover and to assistive technology.
Start empty projects in Drivers. Open saved files in Crossover.
Underline the active view. Keep the active crossover version, driver selection
and both layouts across navigation and theme changes. **View → Reset Workspace
Layout** applies to the visible workspace only.

Start with three resizable columns at 20%, 35% and 45% of the available
width. Keep the headers and both plots visible at the minimum window size.

- **Project Drivers** uses three lines of equal total height per item.
  Emphasize the name, use smaller text for manufacturer and model, and
  subdue the classification. Leave missing lines blank. Elide long text
  independently and preserve the selected background and red edge.
  The toolbar offers Add, Duplicate and Remove in that order.
  Edit **Driver name** directly or double-click a driver to focus that
  field. Names can repeat. Selection follows the
  project driver UUID. New drivers and copies become selected immediately.
  Block removal for circuit assignments and explicit polarity entries,
  including normal polarity in inactive versions. List each affected version
  by number and name. Confirm unreferenced removal with Cancel as the default.
- **Driver Properties** scrolls independently. Keep the project driver name
  separate from model. Start **Classification** blank for an unclassified
  driver. Preserve existing custom values verbatim for that driver only.
  Allow clearing the field or selecting Tweeter, Midrange,
  Midwoofer, Woofer, Subwoofer, Full Range, Coaxial or Passive Radiator.
  Use **Clear classification**, Delete or Backspace to clear the value.
  Scrolling over the field must leave its value unchanged. Keep Thiele-Small
  parameters in their existing row order with a wider gap between the two
  columns than between each value and its unit. Use one column in narrow
  panels. Align numbers to the right.
- **Notes** starts expanded with room for about five lines at the system
  font size. Scroll longer notes within the editor. Click the header or
  press Space on it to fold or expand. The toggle preserves unfinished
  text without committing it. Leaving another field completes only that
  field. Switching drivers or workspaces also completes folded notes.
- **Measurements** starts with equal Frequency Response and Impedance
  plots at about 35% each and a measurement inventory at 30%. Drag the
  horizontal divider to resize both plots together. Keep the split across
  driver, workspace and theme changes. Reset Workspace Layout in Drivers
  restores both the column widths and the measurement split. Use the panel
  header color across the full tab bar and underline the active tab in red.
  Horizontal and Vertical show numerically sorted angles, filenames, phase
  availability and point counts. Impedance omits angle. Show **Unknown
  plane** only for records without a plane. Preserve missing information
  and distinguish **Outside view** from **No data**.
- Show original SPL for the selected acoustic plane. Filter by selected
  rows, default to the whole plane and clear the selection with Escape.
  Preserve the plane and filter on the Impedance tab. Keep measured
  impedance visible independently. Use matching line keys in the table
  and a compact plane and curve count in the plot header. Show a subset
  as selected count out of total. **Show All** clears the acoustic selection
  even on Impedance. Disable it when the selection is empty. Keep generic
  tooltips off plot surfaces. Reserve
  amber and a slightly heavier stroke for measured 0° responses.
- Keep the measurement toolbar directly below the tabs. Offer files and
  folder for each acoustic plane, one file for impedance and removal only
  for Unknown plane. Show counts and indicate whether 0° is present in
  each known plane. Use tooltips for long filenames.
- Route local drops and file pickers through the same [import review](measurement-import.md).
  Name the driver and destination. Label sample status separately from full
  validation. Place an accessible warning icon beside affected filenames,
  including unselected rows. Show details below the table. Keep advanced settings
  collapsed initially. Show the driver's name without internal identifiers.
  Separate included, excluded and skipped counts from unresolved issues
  and replacements. Keep bulk inclusion separate from explicit replacement
  approval. Skip ambiguous positions when approving conflicts together.
- Allow extended row selection. The trash menu separates the selection,
  current plane or impedance, and all measurements on this driver. Confirm
  the scope, target and count with Cancel as the default. Provide file
  details for review.

| Display | Stored value |
| --- | --- |
| Fs (Hz), Re (Ω), Qms, Qes, Qts, Rms (kg/s), Bl (Tm) | Same number, with Bl in N/A |
| Le (mH), Vas (l), Mms (g), Cms (mm/N), Xmax (mm) | Multiply by 10⁻³ for H, m³, kg, m/N and m |
| Sd (cm²) | Multiply by 10⁻⁴ for m² |
| Level adjustment (dB), time offset (ms), target distance (m) | dB, seconds (multiply by 10⁻³), meters |

Use a decimal point or comma without grouping. Scientific notation is
accepted. Blank optional quantities mean unknown. Le and Xmax also allow
explicit zero. Enter Qts independently. The signed level and time offset
start at zero. The optional target distance is separate from original
measurement distances. Adjustments belong to this driver across versions
and have no effect on samples. Polarity remains version-specific.

Return completes a single-line edit. In Notes it inserts a line break.
Tab moves to the next control. Leaving a field completes the edit. Escape
restores the previous text. Before changing drivers or workspaces, starting
a new project or closing the window, finish pending input against its
original driver. Restore the last accepted value for invalid or incomplete
input and explain the rejection in the status bar. Only accepted changes
mark the project as modified. Check for unsaved changes after this step.
Removing the last driver leaves the project modified. New Project clears
the modified flag, driver selection, editor and inventory.

### Schematic placement

Below the version controls, show Resistor (R), Inductor (L), Capacitor (C),
Ground (G) and Driver (D). Use the canvas paths for the passive parts
and Ground. Give the toolbar driver a large right-facing body and cone
outline without leads or polarity marks. Keep the same line weight and
contrast as the other tools. Use the complete schematic symbol in every
preview and in the drawing.

Underline the active button and draw a grid-snapped foreground preview.
Changing tools replaces it. Start R/L/C horizontally and Ground upright.
Use a right-facing cone and vertical driver terminals with positive above
negative in the preview and drawing. Right-click toggles between
the initial orientation and its clockwise quarter turn. The context menu
uses the same two positions. Preserve all [stored orientations](architecture.md#schematic-geometry-and-rendering).
Left-click places one symbol and selects it. Escape cancels. Keep text
editing and navigation independent. Reserve lead ends for direct wiring.

Alternatively, hold the primary button on a toolbar icon and drag into
the canvas. Use Qt's platform drag distance to distinguish a click from
a drag. Show the same snapped preview in the viewport. While the primary
button stays down, each secondary press toggles the visible orientation.
Refresh pin positions, contact rings and placement feedback immediately.
Keep the chosen angle even over a wire. Suppress context menus and ignore
secondary releases. Release the primary button inside to place and select
exactly one part. Escape, an invalid drop or release
outside the viewport cancels the drag. Suppress the subsequent click
even if the pointer returns to the original button. Only the **Insert in wire**
preview authorizes a series connection. Ring each proposed attachment.
Distinguish **Connect terminals**, **Branch on wire**, **Connect ground**,
**Place open** and **Place ground**. Body overlap alone keeps pins open.

Resolve attachment and insertion from the final snapped position,
orientation, terminal locations and existing contacts and conductors.
Use the same geometry for preview and confirmation across all placement
gestures. Once snapped, pointer distance must have no further effect.
Allow an exact fit between two boundaries, including a terminal and a
bend. Keep the interior clear and reject ambiguous targets.

Drag a body with its original pointer offset. Keep the saved drawing visible
under the preview until release. Escape or release outside cancels the move.
Use right-click or Shift+F10 on a single selection for **Rotate** and,
except for sources, deletion. Delete and Backspace also remove the selected symbol.
Report unsafe wire changes in the status bar. Allow access to overhanging
artwork while keeping placement centres within the initial drawing limits.

### Driver placement in Phase 6.4

This approved workflow is pending. Show the proposed driver name in the
preview using the active version's first unused **Project Drivers** entry.
Allow changes in **Component Properties**. When all entries are in use,
offer **Create new project driver**, **Assign existing project driver**
and **Cancel** in a compact dialog. Omit assignment for an empty list.
Keep the user in **Crossover**. Follow the [assignment and confirmation
rules](product-requirements.md#driver-assignment-in-phase-64).

### Wiring and multiple selection

Use the [schematic gestures](schematic-editor.md). A dashed path and rings
show a pending wire and its targets. Show a solid interrupted conductor,
the oriented symbol and rings at both pins for series insertion. Show
amber at a pin that consumes a free end and remains open. Keep the
mode label on the opposite half of the viewport from the pointer. Reject
ambiguous hits with a message. Show a selected wire with a heavier stroke.

Single-click selects a wire. Double-click starts a provisional branch
on a clear wire. While idle, double-click empty space to start at a snapped
amber ring. Preserve single-click clearing and drag selection. During
wiring a click on empty space adds a waypoint and a double-click there
finishes an amber free end. Click that end to extend
it. Joining ends removes both amber rings. Preserve actual branches and
remove obsolete dots during the edit.

Use a translucent rectangle with a dashed outline for enclosure selection.
Include complete symbols without captions and entire routes with bends in
either drag direction. Shift adds an enclosure or toggles one item. Draw
selected routes below contact markers. Show mixed counts in Component
Properties. Delete, Backspace or the context menu acts on the entire
eligible selection. Keep unselected leads at their original positions.
Mark newly open ends with amber rings, including both ends of a wire
between deleted parts. Keep branch dots only for actual branches.
Use **Connect terminals** for a replacement spanning the gap.

Keep the five component tools on the left in order. Let the gap after
Driver expand and keep the two link buttons together at the right edge.
Use 16-pixel icons in 28 × 28 logical pixel targets on the existing row.
Distinguish the active mode with a muted fill and a one-pixel underline.
Give both buttons accessible labels and tooltips. Start with **Keep connections**.
**Disconnect on move** stays selected until changed. Alt (Option on macOS)
temporarily reverses the mode. Name the effective action during the drag.
Preview translated symbols and dashed paths over the original drawing.
Use dashed amber rings at cuts and amber rings at newly open ends. Keep
unselected external leads in place on detachment, even at shared branches.
Show **Reconnect** and highlight each eligible pin or wire end that
will attach, including exposed contacts in mixed selections. Keep the
remaining open ends amber. Only a single aligned component can show
**Insert in wire**. Keep the movement mode visible alongside the action.
Use red only for actual editing errors.

### Engineering grids and plot ranges

Use 15 logical pixels per grid interval and 60 between terminals at 100%.
The paths, leads, Ground and junctions are 25% smaller than the initial
20-pixel design. Keep the initial view transform at unity. Double the
visible interval until dots remain at least 11 pixels apart when zooming
out. Keep snapping on the original grid. Measure hit distances for
clicking wiring targets in logical screen pixels. Leave the workspace
proportions unchanged.

Start a blank schematic with the source centre 45 pixels from the left
and 75 from the top. Leave three free grid intervals above the positive
terminal. Align the Ground anchor with the connected negative
terminal without a wire or marker. Centre the voltage below the source
and its directly attached Ground with six logical pixels of clearance.
Include straight returns up to three grid steps below the negative terminal. Keep
the label with the source if Ground moves away. Display the localized
value followed immediately by V (2,83V or 2.83V). Omit the reference
and RMS suffix on the drawing. The electrical value remains RMS.
Preserve existing placements and routes. Never zoom to fit automatically.

In Phase 6.3.1 zoom at the pointer with the wheel or native pinch from 25% to 500%.
Pan with the middle button, two-finger scrolling in both axes or Space
and primary-button drag. Use a closed hand while dragging. Keep the view
through workspace and theme changes. Keep the simulation hint and
applicable References action stationary.

Fix the top and left navigation limits at the initial viewport corner.
For a new design this is grid origin (0, 0). If an existing drawing
extends past either edge, allow enough room to reach its outermost
symbols, labels and routes with one grid interval of clearance. Keep
the limits fixed in scene coordinates as zoom changes. Allow travel to
the right and down across the full supported drawing area.

Clamp each axis independently for all pan and zoom gestures. Keep the
pointer anchor on each unconstrained axis. Stop at the boundary without
elastic overscroll and respond immediately when the user reverses direction.

Qt device labels and scroll deltas vary by platform. Phased scrolling
and recognized touchpads pan. Use pixel deltas when available, otherwise
angle deltas. Unphased angle-only input zooms. With both deltas and no
phase, a vertical detent in multiples of 120 without horizontal pixel
movement is treated as a wheel. Other pixel input pans. Ambiguous drivers
may therefore produce the other action. Process only one delta per event.
Suppress wheel input during a native gesture sequence and for 50 ms
after a pinch update to filter overlapping events. A separate scroll
within that short interval may also be ignored.

**Approved for Phase 6.4 only.** Use Cmd on macOS and Ctrl on Windows
and Linux for modified wheel gestures throughout the application.
Zoom at the pointer with this modifier regardless of selection. Use
Shift for horizontal schematic scrolling. A plain wheel scrolls vertically
unless a single R, L or C is selected, when it steps that part through
the selected E-series. Refresh properties, value labels and simulation
together. Preserve middle-button and two-finger panning and pinch zoom.
Keep trackpad scrolling independent of value editing. Follow the
[wheel conventions](product-requirements.md#wheel-navigation-and-value-editing-in-phase-64).

Draw a rectangular resistor, coil, parallel capacitor plates, circular
sine source, loudspeaker cone and three-line Ground with scalable strokes.
Mark source and driver polarity. Use theme text for normal symbols and
the schematic editing color for selection and active targets. Draw open
terminals as amber rings and connected anchors as small filled points.
Use the same amber for open wire ends and locally unattached Ground
terminals, including after disconnection. The shared electrical reference
alone cannot close a Ground ring. An attached Ground uses the usual
contact marker, with the direct source return exception described above.
Larger dots mark actual branches. Bends, joined wire ends and plain
crossings have no dot.

Keep displayed references and localized engineering values upright on every quarter
turn. Put them above and below horizontal parts or beside vertical parts.
Show the assigned driver name where known. Selection updates Component
Properties. Detailed editing is deferred. Direct wiring starts at
a terminal or junction without a mode switch. See the [interaction
requirements](product-requirements.md#direct-wiring).

Use logarithmic frequency coordinates from 20 Hz to 20 kHz initially. Place
major lines at 1, 2 and 5 times each power of ten and minor lines at the other
integer multiples within the viewport. Map each frequency using its base-10
logarithm. Use halfway minor intervals on linear vertical axes. Keep axes
more distinct than grids and leave higher contrast available for future curves.

| Diagram | Initial vertical viewport | Major step |
| --- | --- | --- |
| SPL | 60 to 110 dB SPL | 5 dB |
| Power & DI | No shared ordinate or assumed power reference | None |
| Impedance | 0 to 40 Ω | 5 Ω |
| Acoustic Phase | −180° to +180° | 45° |
| Horizontal Directivity | −180° to +180° | 30° |
| Vertical Directivity | −180° to +180° | 30° |

These are display defaults only. Keep the numerical grid fixed while thinning
tick labels for limited space. The current workspace uses two columns
and three rows.
All six Crossover plots start with **No data**. Empty angular axes imply no measured
coverage. Keep project status independent of plot availability.

### Verification

Check both themes, keyboard focus, disabled controls and text contrast at
normal and minimum sizes. Exercise both handles, collapse and restore, and
switch themes after resizing. Check physical displays and scaling separately
on macOS, Windows and Linux. Offscreen tests cover behavior but cannot
establish native appearance, OS menu behavior or display scaling.

## Future capabilities

Component property editing and configurable diagram layouts remain future work.
Future fields may include reference, type, nominal value, DCR or ESR, tolerance
and adjustment mode. Add them only with functional model-backed editing.
Keep unimplemented plots inactive.

### Configurable diagrams in Phase 7

These are approved future interactions. Use a compact layout selector
that leaves the plotting area available. Offer one full-size view, two
stacked vertically, four in a 2 × 2 grid or six in two columns and three
rows as proposed defaults. Let each position select its own working type.
Include frequency response, impedance, acoustic and electrical phase,
power response, directivity index, horizontal and vertical directivity
and sonograms, electrical transfer functions and group delay as each
becomes functional. Omit unsupported types from the selector.

Double-click a diagram header or use its compact maximize/restore icon
to fill the diagram workspace temporarily. Both actions must also restore
the previous layout. Preserve each diagram's axes, visible curves and
inspection tools. Layout changes leave simulation results unchanged.
Restore the preferred layout and type arrangement across restarts and
project changes from global user preferences. Keep these choices separate
from project data and original measurements.

For horizontal and vertical sonograms, retain the logarithmic frequency
axis and identify the angle plane. Label the color scale and legend with
units and the active reference. Offer absolute and on-axis-normalized
views only with suitable data. Distinguish measured regions, supported
interpolation and missing coverage in both themes. Do not fill missing
angles with assumed data. See [diagram configuration](product-requirements.md#diagram-configuration).

## Drivers and Crossover diagram interactions

Keep direction and Curves in the SPL header. Use a heavier amber line
for the total and consistent driver colors across directions. Preserve the
two splitters. Use the empty drafting surface for simulation feedback and
References. Ordinary FRD and ZMA imports must need no metadata forms.
Provide one project checkbox for compatible excitation, level and time
references. Explain the phase assumption when applicable and reuse the
decision across versions and directions. Do not prompt on routine edits.
Keep the measurement toolbar focused on import and removal. Defer manual
calibration, voltage and phase representation controls. Use **References…**
for the explicit phase interpolation assumption. Preserve **Advanced
settings** in the import dialog for file parsing and column selection.
Use **dB rel.** for uncalibrated predictions. Only calibrated results with
known excitation may claim dB SPL at a specified voltage.

Let minimum window dimensions grow with larger system
fonts to keep room for axis labels and header controls.

Place compact − and + controls in the magnitude headers beside the unit.
Match Shift + wheel by moving only the upper limit. In Phase 6.4 replace
Shift with Cmd or Ctrl and retain both buttons. Pan vertically with the
ordinary wheel in 5 dB or 5 Ω steps. Test with native macOS mice and trackpads.
See [viewport requirements](product-requirements.md#spl-mouse-wheel).

Keep Show All in Frequency Response. Provide a themed secondary-click
menu and keyboard access to axis settings, reset and phase visibility.
Use a right-hand degree scale and matching dashed curves when phase is on.
See [diagram controls](measurement-import.md#diagram-controls) for limits.

### Diagram inspection

In Drivers and Crossover, toggle **Measurement Cursor** from either plot.
Synchronize one frequency in Hz within the workspace. Project the dashed
vertical line independently onto each logarithmic axis and hide it beyond
that view. Mark the magnitude with a small curve-colored circle. Omit
horizontal crosshairs. Select the nearest visible acoustic level and retain
it across plots. On impedance entry prefer Total or 0° if no selection
applies, then the first available visible curve.

Float a compact theme-matched readout beside the pointer, inside the plot.
Show frequency, angle or driver name or Total, qualified dB and Ω, and
only enabled, valid phase in degrees. Mark simulated values with Sim.
Cursor values may be interpolated between available samples. Keep exact
and interpolated readings visually consistent without a changing prefix.
Omit filenames and internal identifiers.
Never extrapolate. Keep the overlay transparent to pointer input.

Use exactly one decimal place for Hz and two for dB SPL, relative dB
and Ω in inspection readouts. Retain four significant digits for phase,
omitting unnecessary trailing zeros. Apply
the operating system's regional decimal and thousands separators even
when the interface is English. For example, display 1486.88 Hz as
1.486,9 Hz in German and 1,486.9 Hz in US English. Keep full precision
for selection, interpolation, synchronization, extrema and positioning.
Keep abbreviated logarithmic axis ticks such as 1k and 10k.

**Show Min/Max** marks global unsmoothed impedance extrema with matching
circles and compact two-line labels showing value and frequency. Prefer
placing each above its point with a thin leader. Check the visible magnitude
and phase paths in screen coordinates and leave clearance for both. Use
free space elsewhere if needed. Keep static labels steady during pointer
movement. Prefer a free upper corner for a clipped extremum and add
**Outside view** without a boundary marker. Restore the marker on re-entry.
When no label fits, retain any visible marker and make both values available
through the Ω header tooltip and accessible description. Keep this preference
global across restarts.

Reposition overlays on resize and view changes. Avoid collisions with
points and labels, drawing the cursor panel last when space runs out.
Neither tool may add layout rows, resize diagrams, move splitters, adjust
axes, recalculate results or modify the project. Preserve the standard
workspace when both are off.


### Project files and import dialogs

Keep the editable project name in the header. Include the associated
filename in the native title and use the platform modified indicator.
Show New project, Unsaved changes or Saved beside the active version.
Use the native File menu and platform shortcuts. Disambiguate matching
recent filenames with full paths. Confirm replacement when adding the
extension changes the destination to an existing file.

Finish pending fields before saving or asking about changes. Default to
Cancel in the unsaved changes prompt. Offer Save and Don’t Save, and
keep the current project if the nested save is cancelled or fails.

Start new empty projects in Drivers and open saved projects in Crossover.
Save and Save As must leave the workspace unchanged. Both acoustic and
impedance import dialogs should fit their content, scroll large batches
and resize vertically as advanced settings open and close. Use actual row,
font and header sizes. Allow up to eight rows before scrolling, fewer on
small displays. Keep the action row outside any scrolling review area.
See the
[approved requirements](product-requirements.md#phase-52-project-navigation-and-import-dialogs).
