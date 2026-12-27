# LoudspeakerStudio UI design guidelines

The [product requirements](product-requirements.md) define the intended
workflow. These guidelines distinguish those requirements from the current
visual defaults, which can change after native desktop review.

## Native workspace review

These rules apply to new workspaces and major revisions.

1. Inspect Drivers and Driver Library for selection, hierarchy, toolbar
   spacing and hover. Use Simulation for aligned form fields, units and
   disclosure controls. Use Cabinet Designer for projected construction,
   placement and selection. Use Crossover for diagram headers, axes,
   legends, comparison actions, cursors, context menus and layout gestures.
2. Start from the production PySide6 components, application fonts, shared
   styles and theme and curve tokens. Preserve keyboard focus, active-row
   stripe, independent visibility, stable colour identity, scroll position
   and resizable panes. Give elided names a usable route to the full text.
   Avoid nested frames, decorative cards, oversized headings and custom
   colour schemes. Keep diagnostics concise with detail on demand.
3. Render the native widgets at 1366 × 768 and larger sizes through
   2560 × 1440, including HiDPI and both themes. Exercise empty and dense
   states, long names, narrow splits and switched diagrams. Verify updated
   results, accessible controls, readable units and absence of overlap.
   Prefer automated offscreen tests. Use targeted native checks where
   platform appearance or interaction matters. Compare with the production
   references and address differences before handover. Record the platform,
   evidence and remaining limits separately from owner acceptance.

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

### Window Geometry & Position Persistence

Follow the [window requirements](product-requirements.md#window-geometry--position-persistence). Center a
sensibly sized first window in the available area of an appropriate
screen. Exclude the menu bar, Dock, taskbar and other reserved areas.
Restore the last valid normal position and size on restart, then restore
maximization where appropriate. Preserve normal bounds while maximized.

Validate saved bounds against current screens and scaling. If a monitor
is disconnected or resolution or scale changes, recover an inaccessible
window on a suitable available screen. Keep the title bar and window
controls reachable. Check macOS, Windows and Linux. Store geometry
application-wide, independently of projects and splitters. Moving and
resizing must preserve the project modified flag and splitter preferences.

## Appearance selection in Phase 7.4-A

The maintainer [accepted the appearance and Palette A](../user-guide/appearance.md#native-acceptance)
on Apple Silicon macOS. Keep the cross-platform checks below.

The [approved appearance preferences](product-requirements.md#appearance-preferences-in-phase-74-a)
replace the session-only theme selector. In **View → Appearance**,
show **System Default**, **Light** and **Dark** as mutually exclusive
choices. The check mark represents the saved preference. When following
the system, leave **System Default** checked as the effective colors change.
Apply explicit choices immediately and keep them through system changes.
Returning to **System Default** should immediately match the system.

Keep the sun/moon toolbar control synchronized with the effective theme.
For example, when the system supplies dark mode, activating the control
applies and saves **Light** and checks it in the menu. On restart, resolve
the local preference before showing the window. Check for startup flashes,
including on first launch and after an invalid setting. Verify both themes
across workspaces and diagram resets on macOS, Windows and Linux.

## Current visual defaults

### Color and branding

Follow the system by default. Display Dark if Qt reports Unknown.
See [application appearance](../user-guide/appearance.md) for role assignments.
Define colors in
[`ui/appearance.py`](../../src/loudspeakerstudio/ui/appearance.py). Use the Qt palette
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
| Schematic interaction including contacts, previews and selection | `#65CCE3` | `#0055D4` |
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
[`assets/logo.png`](../../assets/logo.png) for About. Preserve the wordmark
in the header and exports.

For application and window icons, use the approved Variant 03
“Frequenzweiche” [artwork](../../assets/icons/app.svg). The shared Qt icon
includes the original PNGs at 16, 24, 32, 48, 64, 128, 256 and 1024 px.
Keep the [miniature](../../assets/icons/app-mini.svg) and its dedicated
16 px PNG intact. Let secondary windows inherit the icon. See the
[Windows packaging checks](../windows-alpha.md#application-icon).

In About, show the complete artwork at up to 400 logical pixels wide on a
dark background in both themes. Preserve its proportions and use the artwork
as the only visible heading. Show the installed version, development build
designation when applicable, description and license below it. Use the active
theme for the dialog body, repository link and Close button. Open the external
browser only when the user activates the link. Support Tab, Return and Escape.

### Dropdown placement

Use `Dropdown` for all application selection fields, including editable
widths, export, driver, measurement, spatial and sonogram choices.
The shared style disables Qt's menu-style combo popup. Use the same
geometry helper for the layout picker and diagram title choices.
Prefer the area below the control on its current
screen. If it does not fit, use the larger side, clamp to usable screen
geometry in logical coordinates and scroll long lists. Keep the selected
item visible. Escape cancels and Return confirms the highlighted item.
Keep native dialogs, menu bars, submenus and context menus under Qt and
platform control. Verify macOS focus, scroll and display transitions
physically. Offscreen tests cover logical geometry only.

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

Use a common header height of at least 28 logical pixels. Follow the
[scientific header spacing](#diagram-headers-in-phase-74) for diagrams. Separate panels with one-pixel rules. Keep the version row
above the vertical splitter, with 5 pixels of vertical inset, 2 pixels
between controls and 18-pixel line icons in equal square buttons.

Use a flat version selector with a thin border and a visible down chevron.
Retain Qt's popup, arrow-key navigation and selection behavior. Show a
distinct hover fill or border, a stronger pressed state and an accent focus
outline. Keep disabled symbols recognizable. Use the same icon weight and
spacing across both themes. Scope styling to avoid changing native dialogs.

### Splitters and properties

On first launch, divide Crossover's available width 40% left and 60% right,
excluding the handle. After layout, apply saved proportions when available.
Persist manual changes to this split, the Drivers columns and the split
inside Measurements as application-wide preferences. Keep Component
Properties at its preferred expanded logical height. Honor minima on
smaller windows and other displays without replacing the saved sizes.
New Project, Open, version changes, theme changes and workspace navigation
must preserve the preferred arrangement. Reset only the visible workspace.
Dragging a splitter must preserve schematic zoom and scene coordinates.

Within the left workspace, reserve the height of the properties header and
five normal form rows, with room for Custom tolerance. Leave remaining
space for the schematic. Keep the viewport stable across selection changes.
Remember a manual height globally in logical pixels. Allow scrolling. Use
6-pixel handles with directional cursors and hover feedback. Respect minimum
sizes during window resizing. Do not reset a user's split on resize.

Click anywhere in the flat properties header, press Space when focused or
use **View → Component Properties**. Show a right chevron when collapsed
and a down chevron when expanded. Release the content space to the schematic,
disable the vertical handle while collapsed and restore the expanded height
when expanded. **View → Reset Workspace Layout** expands the panel and resets
both splits, including the global height preference. An empty selection
displays **No component selected**.

### Enclosure workspace

Place [Enclosure](enclosure.md#one-project-and-four-conceptual-views)
between Drivers and Crossover. Use **Simulation | Cabinet Designer |
Resonances** in secondary navigation. Share typography, imagery, toolbars
and selection stripe. Only Simulation has variant visibility checkboxes.
Place Simulation name above Driver. Keep physical hierarchy in Resonances
and show one active cabinet chamber. Retain the Crossover reference
toolbar there alone. The planned cabinet target has a different purpose.

Across all workspaces avoid permanent technical captions below charts.
Keep units, labels, legends and markers. Use headers, tooltips, contextual
warnings and documentation for model scope. Keep actionable errors visible.
Use the shared Export Graphics dialog for diagram and schematic actions.
Use shared check indicators in forms and item views. Verify the empty
outline, enabled, partial, hover, keyboard focus and disabled states on
canvas, panel and selection backgrounds at 1× and 2× in both themes.

Give Resonances a 23/37/40 split between selection and controls, cabinet
projections and the two charts. Use axial families by default and optional
tangential and oblique groups. Label display Q and normalized frequency
locations separately from the position-independent response. Keep source
placement linked to the active construction. A valid drag is one command.
Keep model scope in tooltips and report actual limits in context.

Use the original quantity pens for a single live system, including the
Crossover impedance ink and its markers. Use the primary solid total,
short orange driver and long blue secondary source dashes. Preserve
limit and warning colours. Compare named simulations in stable inks.
Use solid totals, short driver dashes and long secondary dashes. Put a
curve-coloured stripe inside marker boxes. Group cutoffs above the knee
where possible and prefer a common lower row over mixed placement.
Order labels by the solved frequency, even when curves swap order. Keep
the samples fixed. Prefer a single baseline with at least six logical
pixels between boxes. Reserve labels and the legend before placing notices.
Keep resonance groups in header **Curves**, the calculation ceiling in
**Axis Settings** and **Link frequency axes** in the plot menu. Recheck
theme inheritance after recreating a panel or changing principle.

Start **Simulations | Parameters | Graphs** at 20/25/55 with aligned
headings. Preserve saved widths. Only the middle pane scrolls through
driver, collapsed read-only T/S, array, enclosure, tuning, losses and
signal. Display small volumes as readable decimals. Match the row number
to compact markers and use names in legends. Prefer aligned labels and numeric fields, with accessible
minus and plus controls around editable quantities. Show the resulting
nominal impedance separately. Place radiator assignment within its tuning
section. Display gross and net litres to one decimal, displacements,
nominal impedance and tuning to two. Keep the same precision on focus.
Use an information icon for omissions. Reserve messages for real issues.

Cabinet Designer compares three proposals in direct volume mode. Use a
common baseline and scale, with a selector for narrow columns. Keep
diagrams visible and show achieved volume and deviation before adoption.
Combined shows Front, Side Section and Rear at common scale. Retain the
individual views and double-click dimension editing. In direct mode,
show manual volume and require explicit transfer to fit a dimension.
Keep two stacked plots in Cabinet Designer and start Simulation at 1 + 2.
Use a wide response above impedance and cone excursion. Reset Diagram
Layout restores that starting point in Simulation. Mark recommended choices
only inside the Enclosure type popup.
Share the graphical picker and maximize gestures with Crossover. Keep
each page's ranges and split preferences independent.

### Driver Library

The native Drivers and Crossover workspaces determine type, colors, spacing,
controls, focus, scrolling and diagram behavior. Phase 8.1.1 supersedes V6
for navigation. Place **Project Drivers** and **Driver Library** directly
below the main navigation in Drivers. Keep three columns in Project Drivers.
Give the Library list, **Driver Properties** and **Measurements** the
same adjustable widths as Project Drivers. In both views place the list
toolbar in the first header without repeating the tab title. Center square
buttons and headings in a common header eight logical pixels taller than
the buttons. Use the same background and bottom border across the row.
Keep shared actions aligned by reserving the Library Edit position in
Project Drivers. Reduce four-pixel gaps to two when space is tight.
Share the saved proportions and preserve them in compact mode and Compare.
Stack the last two in a scrollable area at narrow widths. Retain view state
on navigation and offer Save, Discard and Cancel for drafts. Confirm direct
Discard separately with Cancel as the default.

Keep collection actions, search, filters and sorting on the left. Omit
favorites and counts. Filter only the list, retaining the current editor.
Show only **No drivers found.** inside the list for zero matches. Keep
keyboard focus in the search field. Place the photo or classification icon and library
actions above General & TSP, Mechanical and Compare. Keep Source expanded
with one optional PDF and a separate URL. Allow Notes to collapse.
Use a permanent section heading for Measurement Details below the file
inventory. Reserve under-plot provenance for Compare. Show five mechanical
fields and a fixed illustration
whose labels use the field names. Stack the two views where necessary.

Keep both measurement diagrams and the inventory divider aligned with
Project Drivers. Share the saved vertical split across both tabs. Start
with 70% for the plots. Fit details inside the remaining area by shortening
the file list. Scroll details separately so the measurement tabs, actions,
status, file columns and empty message stay aligned. Compare spans both
detail columns. Use independent search with thumbnails, consistent A/B
colors, per-plot provenance and compact messages with details on hover.
Let the user resize the plots and toggle the parameter table.

### Drivers workspace

Order the current header as LoudspeakerStudio, project name with edit icon,
**Drivers**, **Enclosure**, then **Crossover**. Separate the project controls from navigation.
Elide long names and expose the full name on hover and to assistive technology.
Start empty projects in Drivers. Open saved files in Crossover.
Underline the active view. Keep the active crossover version, driver selection
and all workspace layouts across navigation and theme changes. **View → Reset Workspace
Layout** applies to the visible workspace only.

Start with three resizable columns at 20%, 38% and 42% of the available
width. Allow extra room for classification at the current font size
when space permits. Honor saved widths. Keep the headers and both plots visible at the minimum window size.

- **Project Drivers** shows a classification icon beside three lines per item.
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
  For Passive Radiator show mechanical parameters and dimensions, hide
  adjustments and measurement controls and retain hidden data. Follow the
  [assignment rules](enclosure.md#assignment-rules) across all workspaces.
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
- Route local drops and file pickers through the same [import review](../user-guide/measurement-import.md).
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
and have no effect on samples. Polarity belongs to the symbol in its version.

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
uses the same two positions. Preserve all [stored orientations](../development/architecture.md#schematic-geometry-and-rendering).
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

Show the proposed driver name in the
preview using the active version's first unused electrical driver.
Allow changes in **Component Properties**. When all entries are in use,
offer **Create new driver**, **Assign existing driver**
and **Cancel** in a compact dialog. Omit assignment for an empty list.
Keep the user in **Crossover**. Follow the [assignment and confirmation
rules](product-requirements.md#driver-assignment-in-phase-64).

### Wiring and multiple selection

Use the [schematic gestures](../user-guide/schematic-editor.md). A dashed path and rings
show a pending wire and its targets. Show a solid interrupted conductor,
the oriented symbol and rings at both pins for series insertion. Show
amber at a pin that consumes a free end and remains open. Keep interaction
text at the bottom left inside the viewport, with 12 logical pixels of
horizontal and 9 of vertical inset. Wrap long instructions and keep
persistent diagnostics separate. Reject ambiguous hits with a message.
Errors take priority over instructions. Show a selected wire with a
heavier stroke.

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
Give both buttons accessible labels and tooltips. Start with **Disconnect on
move** unless the user has selected **Keep connections**. Restore either
saved choice without writing on startup. Alt (Option on macOS)
temporarily reverses the mode. Name the effective action during the drag.
Preview translated symbols and dashed paths over the original drawing.
Use dashed amber rings at cuts and amber rings at newly open ends. Keep
unselected external leads in place at the cut. Preview any consumed
destination span and the surviving branch legs separately.
Show **Reconnect** and highlight each eligible pin or wire end that
will attach, including exposed contacts in mixed selections. Keep the
remaining open ends amber. Only a single aligned component can show
**Insert in wire**. Keep the movement mode visible alongside the action.
Use red only for actual editing errors.

### Engineering grids and plot ranges

Keep 15 scene units per grid interval and 60 between terminals. The
default transformation of 0.90 gives 13.5 and 54 logical pixels at 100%.
Scale symbols, wires and text together. Double the
visible interval until dots remain at least 11 pixels apart when zooming
out. Keep snapping on the original grid. Measure hit distances for
clicking wiring targets in logical screen pixels. Leave the workspace
proportions unchanged.

Start a blank schematic with the source center three grid intervals
from the left and five from the top. Leave three free grid intervals above the positive
terminal. Align the Ground anchor with the connected negative
terminal without a wire or marker. Centre the voltage below the source
and its directly attached Ground with six scene units of clearance.
Include straight returns up to three grid steps below the negative terminal. Keep
the label with the source if Ground moves away. Display the localized
value followed immediately by V (2,83V or 2.83V). Omit the reference
and RMS suffix on the drawing. The electrical value remains RMS.
Preserve existing placements and routes. Never zoom to fit automatically.

Place **−**, the clickable whole percentage, **+** and the four-corner
**Zoom to Fit** icon before the movement controls. Reserve a stable
three-digit percentage width. At narrow widths shrink tool widths and
placement artwork within the same row. Keep both movement buttons at
28 × 28. See [zoom and navigation](../user-guide/schematic-editor.md#zoom-and-navigation).

Use the same 25%–500% limits for all zoom operations. At the pointer,
Cmd/Ctrl + wheel uses the toolbar levels and native pinch stays continuous.
Keep fitting continuous and anchored at the upper-left viewport point. Step from the displayed whole percentage
and disable the corresponding button at either displayed limit.
Pan with the middle button, two-finger scrolling in both axes or Space
and primary-button drag. Use a closed hand while dragging. Keep the view
through workspace and theme changes. Keep the simulation hint stationary.
Restore the logical upper-left corner and zoom per project and version
across layout passes. Store them locally. Viewing and selecting a version
preserve the current modification flag.

Fix the top and left navigation limits at the initial viewport corner.
For a new design this is grid origin (0, 0). If an existing drawing
extends past either edge, allow enough room to reach its outermost
symbols, labels and routes with one grid interval of clearance. Keep
the limits fixed in scene coordinates during ordinary zoom. Allow
extra viewing margin for explicit fitting and restoration. Allow travel to
the right and down across the full supported drawing area.

Clamp each axis independently for all pan and zoom gestures. Keep the
pointer anchor on each unconstrained axis. Stop at the boundary without
elastic overscroll and respond immediately when the user reverses direction.

Qt device labels and scroll deltas vary by platform. Phased scrolling
and recognized touchpads pan. Use pixel deltas when available, otherwise
angle deltas. For value changes require an unphased mouse event, no
synthesis, no buttons or modifiers, no horizontal motion and a nonzero
vertical detent in multiples of 120. Estimated vertical pixels may occur
alongside a conventional mouse angle. Treat other unmodified input as
panning. Devices that emit identical events remain indistinguishable.
Suppress wheel input during a native gesture sequence and for 50 ms
after a pinch update to filter overlapping events. A separate scroll
within that short interval may also be ignored.

Use Cmd on macOS and Ctrl on Windows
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
the schematic editing color for active targets. Use the dedicated
[selection treatment](#selection-and-line-styles-in-phase-73-a2) for symbols. Draw open
terminals as amber rings and connected anchors as small filled points.
Use the same amber for open wire ends and locally unattached Ground
terminals, including after disconnection. The shared electrical reference
alone cannot close a Ground ring. An attached Ground uses the usual
contact marker, with the direct source return exception described above.
Larger dots mark actual branches. Bends, joined wire ends and plain
crossings have no dot.

Keep displayed references and localized engineering values upright on every quarter
turn. Stack the bold designation above the secondary value for resistors,
inductors and capacitors. Center the stack above a horizontal symbol and
left-align them to the right of a vertical symbol. Use the same layout for
previews. Clear the symbol and terminals without altering the drawing grid.
Use the driver's name as its second line. Leave Ground unlabeled. Selection updates Component
Properties. Direct wiring starts at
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
| Spinorama | Absolute levels 60–110 dB, DI −10 to +20 dB | 5 dB |
| Impedance | 0 to 40 Ω | 5 Ω |
| Acoustic Phase | −180° to +180° | 45° |
| Horizontal Directivity | 60 to 110 dB SPL for absolute levels | 5 dB |
| Vertical Directivity | 60 to 110 dB SPL for absolute levels | 5 dB |

Keep these initial ranges and increments. Linked acoustic plots use the
[shared default](../user-guide/simulation-workspace.md#shared-navigation).
The following limits apply only
to the primary vertical display axis in Drivers and Crossover.

| Quantity | Lowest permitted value | Highest permitted value |
| --- | ---: | ---: |
| SPL and both directivity level plots | −150 dB | +150 dB |
| Impedance magnitude | 0 Ω | 150 Ω |
| Wrapped Acoustic Phase | −180° | +180° |

Use the same inclusive limits for panning, zooming, upper-limit controls
and manual axis settings. Preserve the span when panning. Apply only
complete steps that fit, even in a fast scroll. Discard excess motion
at a boundary so the first reverse step responds immediately. Disable
a button if its next step would exceed a limit or collapse the range.
Reject an invalid manual range with feedback and keep the previous view.

Use the shared absolute SPL default and Reset View interval on every page,
including isolated contributions and absolute directivity levels. Never
fit a calibrated level axis to data. Preserve manual limits on redraw.
Use 5 dB wheel translations and Shift + wheel upper-limit steps. Leave
relative, normalized, DI and non-level scales independent.

Keep relative automatic directivity views inside the permitted range. If the
entire sweep is outside it, retain the previous range and show **Outside
view**. Preserve all original samples, calculations and physical values.
Compute extrema over the complete series and label offscreen extrema
**Outside view**. Keep the separate phase overlays independent so measured
phase can extend beyond ±180°.

Keep the numerical grid fixed while thinning tick labels for limited
space. Start in 1 + 2 with full-width SPL in the upper 60% and
Horizontal Directivity and Impedance sharing the lower 40% equally.
Keep Acoustic Phase, Spinorama and Horizontal Sonogram in the three
hidden slots.

Each Crossover title is an interactive type selector. Retain the bold
title, a small downward triangle, subtle hover background, keyboard focus
outline and full accessible name. Mark the current type among the nine
choices. Apply the [compact header](#diagram-headers-in-phase-74) to all six positions.
Changing a type updates only that position. **View → Reset Diagram
Layout** preserves all assignments and individual presentation choices.
Keep Reset Workspace Layout independent.

Fit the initial level range to the available angles in each plane. Keep
manual limits across visibility changes. Show all computable
system levels against frequency together. Use a compact **Curves** button
in each header. Include color samples, signed angles, individual toggles,
**Show All** and concise reasons for unavailable directions. Every current
and future **Curves** menu should allow individual toggles down to zero
visible curves and restore them with **Show All**. Omit bulk hiding,
including keyboard shortcuts. Keep visibility local to the diagram.
Use consistent hues for equal signed angles across planes and highlight 0°
with a heavier neutral trace. Shorten Horizontal or Vertical to H or V and
Acoustic Phase to Phase when necessary. Use H Dir. or V Dir. at minimum width. Keep both columns equally usable.
Use the Spinorama context menu for spatial settings.
Keep **Curves** stationary and enabled through compatible recalculations.
While waiting, offer only visibility preferences for the next result.
Use the [Spinorama index display](../user-guide/simulation-workspace.md#spinorama-index-display)
with dashed indices, equal dB spacing in mixed views and a left DI axis
when only indices are selected. Reserve no space on the right. Show actual
index values in dB in Data Tips. Keep project status independent of availability.

### Verification

Check both themes, keyboard focus, disabled controls and text contrast at
normal and minimum sizes. Exercise both handles, collapse and restore, and
switch themes after resizing. Check physical displays and scaling separately
on macOS, Windows and Linux. Offscreen tests cover behavior but cannot
establish native appearance, OS menu behavior or display scaling.

## Component Properties

Show fields only for one supported symbol. Use compact labelled rows,
visible units, full precision in the editor and regional labels on the
drawing. Keep E6/E12/E24 beside the designation and −/+ beside the nominal
value. Retain free entry, optional loss and a separate tolerance selector.
Reveal the percentage field for Custom. An unspecified manual loss reads Unset.
An unresolved linked resistance asks for a value.
Report rejected changes in the status bar and restore the valid text.
Show the project driver and polarity selectors only for a driver. Use
**Rotate**, **Invert**, a separator and **Delete** in the driver menu.
Synchronize the check mark and polarity field. Show upright + above and
− below for a normal right-facing driver. Reverse the marks on inversion
and move them with their terminals on rotation. Keep the name unchanged.
Keep measurement management in Drivers.

## Interactive Numeric Input Fields

The [7.4-F interaction](product-requirements.md#interactive-numeric-input-fields)
in Component Properties offers regular and Shift-based coarse steps only.
Keep direct entry, Up/Down and the existing nominal −/+ buttons available.
Describe the steps in the tooltip and accessible description. Preserve
native text shortcuts and assistive technology conventions. Group
unconfirmed numeric edits into one local undo step. Return hands a
changed value to project history. Keep plain text fields independent.
For a single passive put the three [state actions](../user-guide/schematic-editor.md#component-state)
directly in the context menu as a separated, exclusive group.

Accept wheel steps only over a field the user deliberately focused by
click or keyboard navigation. Hover alone must allow parent scrolling.
Automatic focus after component selection does not arm adjustments.
Require a new click or Tab/Shift+Tab after a change of component,
project or version. Keep drafts intact until confirmation or cancellation.
Discard residual motion when pointer or focus moves, or a menu or dialog
opens or closes. Never transfer trackpad momentum to another field.
Test a fresh intentional gesture after each interruption. Preserve direct
wheel adjustments and dragging on the schematic.

Match Component Properties to schematic E6, E12 and E24 preferred
values across decade boundaries. Use physical steps for continuous
fields such as DCR and ESR. Show the unit and accepted value immediately.
Keep text, designations, selections and tolerance menus independent.
Check rapid input, invalid edits, recovery and agreement between the
last field value, symbol, saved project and final simulation.
Apply the same rules to [future cabinet controls](enclosure.md#interactive-numeric-input-fields).

## Future capabilities

The [layout selector](../user-guide/diagram-layouts.md) controls visible diagrams. Calculated tolerance overlays remain future work.
Keep unimplemented plots inactive.

### Future schematic labels and export

Follow [coil settings](../user-guide/schematic-editor.md#coil-settings).
Show nonzero DCR below L in the same style, including previews. Omit
zero without leaving a gap. Keep the stack upright, centered above
horizontal symbols and left-aligned beside vertical ones. Use the same
presentation for estimates and manual values. Put their origin in the
tooltip. Use independent chain buttons for DCR and L tolerance.
Optional capacitor ESR labels remain future work.
Keep optional part specifications distinct from simulation inputs.
For [schematic export and parts lists](product-requirements.md#schematic-export--bill-of-materials-bom),
use the complete drawing independently of the current view, selection
and theme.

### Configurable diagrams in Phase 7

Use **Spinorama** for the [six related curves](product-requirements.md#spinorama-and-spatial-results).
CTA-2034 names the method. Include **Predicted In-Room Response** as PIR.
Distinguish standard results, estimates and insufficient coverage.

The **7.4-C** selector before New Project uses accurate miniatures for the
[eight arrangements](product-requirements.md#diagram-configuration).
Show 2 × 3, 2 × 2, 1 + 4, 1 + 2 (default), 2 + 1, 1 × 3, 1 × 2 and
1 × 1. Exclude 2 × 1. Mark the active layout clearly, add names where
helpful and support keyboard, pointer and accessible default restoration.
Keep each position's type independently selectable. Offer working types
only and retain temporarily hidden configurations.

Double-click an unused header or plot area or use the context menu to maximize
and restore. Escape restores. Keep the editor usable and recover the exact
previous arrangement, curves, axes and inspection tools. In both temporary
maximization and the persistent 1 × 1 layout, attach the header directly below
navigation. Center only the plot in the remaining area when useful for
approximately 4:3. Allow modest margins without distortion, clipping or
illegible labels. Keep frequency navigation and inspection synchronized.

**7.4-D** uses thin separators with larger transparent hit targets,
directional resize cursors and accent feedback on hover. Align paired
rows on one column boundary. Drag separators to resize adjacent regions.
Double-clicking a separator has no effect. Use clickable titles to select
diagram types. Restore the chosen layout, assignments, per-diagram display
preferences, hidden configurations and splitter proportions across
restarts and projects. Reset Diagram Layout ends temporary maximization
and restores only the selected layout's default row and column proportions.
Keep 1 × 1 unchanged when explicitly selected.
Leave diagram drag and drop for possible review after external Alpha
feedback. Named presets may follow. Avoid floating docks or unlimited panels.

[7.4-E](../development/adaptive-sonograms.md) uses bounded adaptive rasters, shares
results and releases inactive images. Keep the current picture visible
during geometry changes. Check isobar alignment after refinement. Test resizing
on the same realistic two-, three- and four-way systems with sonograms
shown and hidden. Preserve Turbo as default and retain the science.

For the separate Phase 7.3-B sonogram types, retain the logarithmic frequency
axis and identify the angle plane. Label the color scale and legend with
units and the active reference. Offer absolute and on-axis-normalized
views only with suitable data. Distinguish measured regions, supported
interpolation and missing coverage in both themes. Do not fill missing
angles with assumed data. Keep [Sonogram Settings…](../science/sonograms.md) and
global spatial settings in the context menu. Keep the right-hand legend
fixed during edits, positive angles above zero and missing cells clear.
Use the same Turbo and Classic colors in both themes. A two-tone cursor
remains visible against bright colors and gaps. See [diagram configuration](product-requirements.md#diagram-configuration).

#### Group Delay in Phase 7.3.1

Offer **Group Delay** as an additional selectable diagram in ms. Retain
six logical positions and keep wrapped **Acoustic Phase** separate. Use
**Curves** for a flat list of system and active filtered driver responses.
Initially show the system alone. Keep the zero reference subtle. Identify
the source in [delay inspection](../science/group-delay.md) and show time in ms.
Use [Palette A](product-requirements.md#scientific-curve-palette-a).
Match SPL driver colors and Sum styling. Keep valid negative values and
show gaps for unavailable results. Reuse navigation, Measurement Cursor,
diagram-specific Data Tips and dynamic highlighting.

#### Frequency grids and navigation in Phase 7.3-A.1

Use the [shared logarithmic axis](product-requirements.md#frequency-axes-in-phase-73-a1)
in compatible measurement and simulation diagrams, including Spinorama,
Group Delay and sonograms. Prefer `20 Hz, 50, 100, 200, 500, 1k, 2k, 5k, 10k, 20k`
for 20 Hz to 20 kHz. Match major and minor ticks and grid styling,
formatting, fonts and plot geometry. Compare actual plotting widths after
vertical labels and margins, including secondary axes. Keep diagram
columns equal and align plot areas where practical. For each visible
group with equivalent ranges and column spans, measure label fit on the narrowest usable
plot width. Switch all members between full and reduced label sets
together. Preserve font sizes and stable plot bounds. Prevent overlap,
needless omissions and oscillation near a width threshold.

Check small width changes in both directions around each threshold,
including minimum and maximized windows, enlarged fonts, high DPI and
both themes. Regroup after panel replacement, hiding, maximizing,
restoring or changing frequency ranges. Respect independent ranges
and synchronized navigation. Cursor motion must preserve geometry.

Provide **Synchronize SPL Axes** (initially enabled) and **Synchronize
Frequency Axes** (initially enabled) in **View → Diagram Axes**.
Keep **Link Frequency Axis** and the applicable **Link Level Axis** together
after a separator in the plot menu. Hide the latter during DI-only display.
Allow Shift + wheel to change the upper level in 5 dB steps alongside
Cmd/Ctrl + wheel. Preserve precise scrolling and the existing buttons. Remember both independently across projects and
restarts. Share the visible interval only on [compatible axes](product-requirements.md#synchronization).
Users may unlink either axis while keeping a shared Measurement Cursor.
Preserve optimized cursor and highlighting behavior across view changes.

#### Diagram headers in Phase 7.4

The [7.4-B header](../user-guide/diagram-headers.md) places the bold Crossover title
and dropdown indicator on the left. Center **Curves** relative to the
entire header and move it only as far as needed to clear the title or
right-hand controls. Place the unit and joined **− / +** pair on the
right. Impedance needs only the unit and range pair. Sonograms need only
the reference. Drivers keeps measurement information and **Show All**.
Use regular weight for actions and mathematical symbols in both workspaces.
At standard size aim for a 28-pixel header, 22-pixel action height and
24-pixel square range buttons. Allow 6 pixels at the sides and 3 in narrow
Crossover columns. Adapt to the font and align vertical centers.
Reduce margins and gaps before shortening the title. Keep its indicator,
tooltip and accessible name. Preserve units, button text and control
positions across compatible updates and error recovery.

- Keep keyboard and pointer access, **Axis Settings** and **Reset View**.
  Retain specialized settings in their menus, including sonogram options.
  Avoid extra permanent icons, decoration and a maximize button.
  Exclude interactive controls from double-click maximization.
- In Directivity, put **Direction** first in **Curves**. Mark exactly
  one of **Positive**, **Negative** or **Both**. Separate these choices
  from **Show All** and the individual angles. Retain each plot's saved
  mode, visibility across filters, provenance, colors and line styles.
  Start with Positive on first use. Omit **Hide All**.
- Preserve the [7.3-A.2 Spinorama menu design](#spinorama-header-in-phase-73-a2)
  without adding nested menus or permanent controls.

Preserve coordinated adaptive frequency labels and shared navigation.
Check keyboard focus, accessible names, long titles, both themes,
minimum and normal sizes, enlarged fonts and high-DPI scaling across
configurable layouts, maximized diagrams and both sonogram orientations.
Use compact labels or accessible overflow where needed. Keep the active
mode visible in the menu and every operation reachable.

#### Simulation feedback in Phase 7.4

Preserve the removal of [generic status tooltips and the permanent area below the schematic](product-requirements.md#simulation-diagnostics-in-phase-74).
Keep the global project status bar. Show missing inputs and corrective
actions where they matter, without resizing the workspace, repeating
modal prompts or warning about harmless inactive components. Mark
estimated curves concisely. Keep scientific context available on demand.
Preserve the Measurement Cursor, diagram-specific Data Tips and dynamic
curve highlighting.

#### Spatial controls in Phase 7.1.4

Make **Spatial Calculation Settings** easy to reach while editing a
crossover. Keep the dialog compact with three checkboxes, tooltips
and one short note on E90 suitability. Offer **Assume horizontal symmetry** and **Assume vertical
symmetry** independently, initially off. Explain that an available
opposite response may fill a missing direction in that plane and that
originals always take precedence. Update affected calculations on change
without repeated dialogs. Persist these choices across projects,
versions and restarts in application preferences. Keep view preferences independent so
changing the display never modifies the project.

Add **Estimate rear radiation** as a third independent setting, also
initially off. Explain that it estimates missing rear energy for suitable
conventional front-radiating loudspeakers. Keep the model choice simple
without exposing research variants or repeated modal confirmations.
Clearly label **Estimated Sound Power** and **Estimated SPDI**. Offer
**Available-Angle Energy Average** as a solid blue curve, visible
by default when supported. Remember explicit Spinorama selections.
Never fill an unavailable Sound Power trace with another quantity.
Show the assumption, supported directions and weight, original measurements,
reflections by plane, interpolation and [model limitations](../science/rear-energy.md).
Avoid invented uncertainty bands or accuracy promises.

Group the six [restricted results](../science/spinorama.md#practical-spinorama-with-incomplete-angular-coverage)
with their existing level or index peers. Keep the explicit Partial,
Partial Rear and Available-Angle qualifiers in selection and inspection.
Initially show the partial window when eligible. Keep the other five
opt-in. Preserve each choice through changes of domain. Hide superseded
alternatives from the active list and explain them in Result details.
Keep the independent DI-only range, dB values, hover behavior and existing
plot headers. Use direction counts and distinguish missing groups from
groups with incomplete support.

Use a short primary label such as **Estimated** next to Sound Power.
Keep simultaneous derivations in the [scientific detail](../science/result-quality.md).
An optional information view could show E90, the conventional front
radiator assumption, 37 of 70 directions, 53.94% supported weight and
46.06% estimated rear-region weight. Show horizontal symmetry, vertical
symmetry and angular interpolation as used only when they contributed.
Distinguish measured inputs from a simulated system. Use **Unavailable**
with the blocking cause for a missing curve and identify undefined bins
locally. Do not equate either with zero energy. Preserve cursor, Data Tips
and dynamic highlighting without extra permanent paragraphs or repeated
alerts. The Phase 7.2.1 layout has received native visual approval.

In each Directivity **Curves** menu, mark the active direction.
Default each plane independently to **Positive** unless a
saved selection exists. **Positive** includes 0° and positive angles,
**Negative** includes 0° and negative angles and **Both** includes all
signs. Include the shared 180° in every mode when available. Keep 0°
neutral, distinct and initially visible. Remember individual
visibility choices even for 0° when switching modes. Start with original
and available reflected angles. Allow supported interpolated curves
without showing every 5° point by default. Omit unavailable traces.
Measured negative angles need no symmetry setting.

Match colors by absolute angle. In Both draw positive angles solid and
negative angles dashed. Either single side may be solid. Use labels or
Data Tips for measured, reflected, interpolated and combined origins.
Keep hover highlighting effective for every style. Preserve this distinction
in Spinorama, sonograms and configurable diagrams. Restore the two sign
filters independently across project changes and restarts from local
settings. All display and inspection choices leave calculations and
project modification state intact.

#### Planned context menu consistency

Retain the shared conventions implemented in Phase 7.3-A.2.
Use separators between populated groups only. Keep common actions in
the same order throughout the application.

- In current and future diagrams, including Spinorama and sonograms,
  group **Axis Settings** and **Reset View** first. Separate applicable
  tools such as **Show Phase**, **Measurement Cursor** and **Show Min/Max**.
- In component, driver, wire, multi-selection and other schematic menus,
  start with **Zoom to Fit** in a separate navigation group. Keep
  destructive actions last in their own group. For a passive
  component show **Rotate**, a separator and **Delete**. For a driver
  show **Rotate** and **Invert**, then a separator and **Delete**.

When electrical states are implemented, place their mutually exclusive
choices between manipulation and the separate destructive group.
Always separate **Delete** from ordinary editing.

#### Delayed curve identification

Implemented in 7.3-A.2 for Drivers and Crossover. Retain this interaction
in future diagrams. Keep highlighting
immediate. With Measurement Cursor off, show a small name tooltip after
about **550 ms** over the same identifiable curve. Tolerate small natural
movements within the hit region. Dismiss on leaving the curve. Switching
curves starts a fresh delay. Rapid crossings must never flash labels.
Omit redundant names for a single unambiguous curve. With Measurement
Cursor on, suppress identification and give its existing Data Tip priority.
Preserve the [removal of generic status tooltips](product-requirements.md#simulation-diagnostics-in-phase-74).

Use existing identities, actual project names and available metadata.
Retain relevant measured, interpolated, mirrored, partial and estimated
distinctions. Example labels include the following.

- Spinorama — Available-Angle Energy Average (AAEA), Available-Angle DI,
  Horizontal Reflections, Horizontal Reflections DI, Listening Window,
  Sound Power and Estimated Sound Power. Keep applicable domain qualifiers.
- SPL and Acoustic Phase — Sum, D1 – assigned driver name or
  D2 – assigned driver name. Substitute the corresponding project name.
- Directivity — Horizontal · +45° or Vertical · −30°.

Reuse the existing hover hit test and highlight selection. Avoid repeated
allocation on motion, full plot redraws and simulation requests. Cancel or
revalidate pending and visible labels when the cursor, displayed curves,
diagram instance, project, version or asynchronous publication changes.
Never identify a withdrawn result. Check rapid movement, both themes,
high pixel densities and rendering performance.

#### Spinorama header in Phase 7.3-A.2

Use **Spatial Calculation Settings…** in the plot context menu after
inspection and before the axis links, separated from both groups.
Keep **Curves**, the title, unit and range controls aligned with SPL and
Acoustic Phase. The native review retired the header gear. Preserve the
command during calculation, with an empty selection and in DI-only mode.
Every instance opens the same application-wide settings with its own
diagram as dialog parent. Keep **Result details** in **Curves**.

#### Selection and line styles in Phase 7.3-A.2

Hovered and selected symbols use blue `#0055D4` in Light and cyan `#65CCE3` in Dark.
Use 2.5 scene units for the symbol, 1.8 on hover and 1.5 at rest. Color
the existing upright captions with the symbol. Preserve terminal ink,
wire geometry and diagnostic colors. Keep Ground free of new labels.
No additional component properties or selection background are needed.

Keep normal wires at 1.3 scene units. Use the symbol accent at 1.8 on
hover and 2.5 on selection. Show a contact ring in this accent before
a body or route can highlight. Preserve the amber core on open ends
and rejection messages at invalid targets.
A contact starts a wire and has no separate selection state. Highlight
one selectable route at a time. Full electrical net highlighting is
outside the approved scope.

Use `Theme.symbol_accent` for the whole interaction, including checked
tools, the first wire point, intermediate segments, snap rings, placement,
individual and group moves, and both parts of the selection rectangle.
The editor paints the rectangle in the foreground with a dashed pen and
a brush at alpha 30/255. Keep the grid and the drawing visible beneath it.
See the [rendered checks](../development/error-presentation.md#schematic-rendering).

Use [Palette A](../user-guide/appearance.md) and the [spatial styles](history/visual-refinements.md#curve-styles)
for curves, menu keys and inspection. Keep solid blue AAEA and solid
level traces, including estimates. Preserve explicit estimate labels
and dashed indices. Keep the signed Directivity convention. Preserve scientific role colors
in [comparisons](../user-guide/crossover-comparison.md#compare) and identify versions
by line pattern, [integrated legend](../user-guide/crossover-comparison.md#integrated-legends)
and inspection. In Crossover order the actions as Set Reference (or
Restore then Clear), Compare, Layout, one separator, New Project and
Appearance. Hide the contextual group with its separator in Drivers. Use the diagram title arrow for Compare and
Layout, an outlined Layout icon and no arrows on direct actions. Reserve
navigation space first. Retain accessible names and tooltips in icon mode.

Keep line legends inside the scientific rectangle, with normal type,
a 70% opaque theme background, subtle border and opaque trace samples.
Start at the upper left. Default to Automatic for visible comparisons
and references. Offer Always Show and Always Hide per instance. Wrap
complete entries across columns and open dense lists over the plot.
Keep the move cursor and accessible trace names. Do not cover curves
with a duplicate tooltip on hover. Preserve geometry when comparisons
change. Paint legends independently
of the cached plot throughout visibility changes and dragging. Keep the
sonogram scale.
For [export](../user-guide/export.md), use a compact left settings panel, a large
expandable preview, output details, suggested filename and explicit
Reset, Cancel and Export actions. Keep the dialog in the application
theme. Show BOM pages on opaque white paper, initially A4 portrait.
Keep graphic export placement separate from draggable screen legends.
Place Aspect Ratio below PNG Width. Show Height for Custom PNG, or a
unitless proportion for Custom PDF. Enable both wordmarks by default.
Center graphic titles across the whole page independently of the
right-aligned wordmark. Keep the approved foreground and red from the
output theme. Follow the [export defaults](../user-guide/export.md#remembered-settings).

## Drivers and Crossover diagram interactions

Keep **Curves** in the SPL header and the response at 0°. Start with all
available active drivers and **Sum** visible. Give each driver a distinct
color. Draw the sum slightly thicker in a light neutral for dark mode or
a dark neutral for light mode. Hiding a driver never changes the sum or
Acoustic Phase. Keep phase out of SPL, including its cursor, axis settings
and secondary-click menu. Give Acoustic Phase its own **Curves** menu for
each available driver and the complex sum. Start with all curves visible.
Use the same driver colors, neutral sum and relative line weights as SPL.
Leave gaps at wraps and undefined samples. Give blocked results concise
actionable diagnostics.
Expose **Active paths only** in the schematic accessibility description
when inactive components are excluded.

Ordinary FRD and ZMA imports require no reference dialog or checkbox.
Use **dB rel.** for uncalibrated predictions. Only calibrated results with
known excitation may claim dB SPL at a specified voltage. Keep the
[scientific assumptions](../user-guide/simulation-workspace.md#recording-metadata-and-assumptions)
distinct from explicit permissions for separate radiators and range
reduction. Offer them in SPL **Curves** or the specific angle's options
inside the directivity **Curves** menu. Keep **Advanced settings** for file parsing and column selection.

Let minimum window dimensions grow with larger system
fonts to keep room for axis labels and header controls.

Size the shared left margin from the widest signed integer within the
permitted primary ranges, one fractional digit and the regional decimal
separator. Measure the actual display font, including proportional digits.
Allow the tick text offset and rounding clearance. Include the degree sign
on the optional right axis. Where this axis already clears the last
frequency label, use the outer margin only once.

Keep the font size and numerical precision. If extra digits or unwrapped
phase need more room, fit the text horizontally within the reserved space.
Check the rendered labels for clipping at the minimum window size. Keep
the plot edges aligned within each column for matching axis configurations.
Scrolling, changing the range and inspecting curves must leave the data
rectangle stable. Allow deliberate window and splitter changes.

Place compact − and + controls beside the unit on interactive plots.
Match Cmd/Ctrl + wheel by moving only the upper limit. Pan vertically with the
ordinary wheel in 5 dB or 5 Ω steps. Use 45° for Acoustic Phase, staying
within −180° to +180°. Disable steps that would collapse the range or
exceed its bounds. Test with native macOS mice and trackpads.
See [viewport requirements](product-requirements.md#spl-mouse-wheel).

Keep Show All in Frequency Response. Provide themed secondary-click menus
and keyboard access to axis settings and reset. Where phase overlays remain
available (Drivers and Crossover Impedance), use a right-hand degree scale
and matching dashed curves.
See [diagram controls](../user-guide/measurement-import.md#diagram-controls) for limits.

### Diagram inspection

Highlight one trace in the active diagram automatically. Keep its original
color, solid or dashed style and visible coverage. Widen it by up to 1.2
logical pixels, capped at 75% of the original cosmetic pen width. A
highlighted driver can temporarily exceed the resting sum width.
Enlarge isolated sample dots without joining them. Keep cursor markers and
the Data Tip above the emphasis. Leave all other traces unchanged.

With **Measurement Cursor** off, emphasize only the closest visible trace
within five logical pixels of the pointer, including secondary phase.
Use screen distance on the respective axes. Start with the first series
in display order on exact ties, preferring its primary trace. Allow half
a pixel of tolerance at crossings to stabilize an existing selection. Clear emphasis in
empty space or on leaving the plot. Hover alone shows no measurement
markers, Data Tip or synchronized lines.

Toggle **Measurement Cursor** from either Drivers plot or any implemented
Crossover frequency diagram, including Spinorama.
Synchronize one frequency in Hz within the workspace. Project the dashed
vertical line independently onto each logarithmic axis and hide it beyond
that view. Mark the valid level, impedance or phase with a small
curve-colored circle. Identify the signed direction on angular traces. Omit
horizontal crosshairs. Select the nearest visible acoustic level and retain
it across plots. On impedance entry prefer Sum or 0° if no selection
applies, then the first available visible curve.

With the cursor on, emphasize the same series as the active Data Tip,
without the proximity limit. Where both magnitude and phase are shown,
emphasize the vertically closer valid trace of that series. Keep the
primary measurement marker and the synchronized diagrams unchanged.
Remove emphasis when the selected trace is unavailable or the pointer
leaves. Reevaluate a stationary pointer when the mode changes.

Float one compact Data Tip beside the pointer inside the active plot.
Show frequency first. Use the curve color for the marker and a narrow
accent beside the associated values. Keep text in the theme foreground.
Show only the selected curve, omitting duplicate names and identifiers.

| Diagram | Additional Data Tip content |
| --- | --- |
| Crossover SPL | Component and driver or Sum, level in dB SPL or relative dB |
| Acoustic Phase | Component and driver or Sum, acoustic phase in degrees |
| Crossover Impedance | System, total magnitude in Ω and valid electrical phase |
| Horizontal or Vertical Directivity | Signed angle in that plane and level with its reference |
| Spinorama | Curve name, estimation label where relevant and level or DI in dB |
| Drivers Frequency Response | Known measurement direction, dB SPL and valid acoustic phase |
| Drivers Impedance | Driver, measured magnitude in Ω and valid electrical phase |

Include valid corresponding phase even with the secondary trace hidden.
Omit unavailable phase. When no reading is available show frequency alone.
Cursor values may be interpolated between available samples. Keep exact
and interpolated readings visually consistent without a changing prefix.
Omit filenames and internal identifiers.
Never extrapolate. Keep the overlay transparent to pointer input.

Use one decimal place for Hz and two for dB SPL, relative dB, Ω and
phase in degrees. In Data Tips use four significant digits for positive
impedance below 0.01 Ω to preserve small nonzero values. Apply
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
through the Ω header tooltip and accessible description. Restore this
choice separately for Drivers and each impedance position across restarts.

Reposition overlays on resize and view changes. Avoid collisions with
points and labels, drawing the cursor panel last when space runs out.
Neither tool may add layout rows, resize diagrams, move splitters, adjust
axes, recalculate results or modify the project. Preserve the standard
workspace when both are off.

#### Data Tip positioning correction

The [reported vertical flip](product-requirements.md#measurement-cursor-data-tip-positioning)
came from jointly scoring both coordinates. Keep the existing horizontal
collision algorithm and offsets. Set the top to the greater of the plot
top and the pointer height minus the tip height and nine logical pixels.

Keep the tip above the cursor and retain the current top-edge containment.
Do not flip below on movement, curve selection or horizontal side changes.

Test continuous sweeps in both directions, curve changes with different
tip sizes, every plot boundary and corner, and side changes near the
right edge with ample room above. Check multiple plot sizes, high-DPI
scaling and both themes in every applicable diagram. Verify identical
horizontal positions, diagram-specific contents, synchronized cursors,
dynamic emphasis, cache reuse and cursor performance.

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

## Shared dropdowns

Use Dropdown for combo boxes, including editable widths and specialized
choices. Use the same theme-colored canvas, border, disclosure arrow, popup
and focus states. Preserve existing wheel policies and cancellation.
Keep Mirror Horizontal Measurements and its selector on one row at normal
widths. Allow the label and compact secondary note to wrap in narrow panes.
Only display the note while Automatic actually provides mirrored directions.

## Low frequency transition controls

Use one ordinary [Extend bass response](../user-guide/simulation-workspace.md#low-frequency-extension)
checkbox in Component Properties. Hide its controls completely while off.
Offer every design and keep explicit selections across navigation.
Show two draggable SPL boundaries with frequency labels only when one
selected symbol has a successfully extended response. Color just the
active sum stroke between the boundaries with the theme's symbol accent.
Use the same log-frequency mapping as the handles. Keep the plot background,
stroke style, legend, visibility, comparisons and trace order unchanged.
Behind the visible sum, show two thinner dashed alternatives for that
symbol. Use the orange and green driver colors with distinct dash patterns.
Identify the system sums on hover. Keep both out of legends and exports.
Synchronize both directions, retain focus and the insertion point during
wheel or keyboard steps and group a drag into one undo step.
Keep other plot interactions available outside the handles. Export the
response without the editing guides. Navigate to the linked chamber for
geometry changes. Do not copy its controls into Crossover.
