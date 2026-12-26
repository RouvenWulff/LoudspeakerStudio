# From measurements to a crossover

Start with copies of your project and original measurements. For either
Windows build follow the [German setup guide](../windows-alpha-de.md).
For a checkout see [development setup](../development/setup.md#local-development).

## Check for updates

Choose **Help → Check for Updates…** to query public GitHub releases,
including alphas. The check needs a connection and no account. It sends
no project or library data. If a newer version is available, review its
notes and choose **Open GitHub Release** or **Close**. Downloads and
installation are manual. The application never checks in the background.

## Start a project

The application starts in **Drivers** with no drivers and Version 1.
In **Crossover**, new designs contain a 2.83 V RMS source with its negative
terminal connected to Ground. The positive terminal is open.
Use **File** to start, open, save or rename a project. Use the version selector and **Version** menu
to switch, create, duplicate, rename or delete crossover versions. Drag the
dividers to resize panels. Crossover initially divides the available
width 40% for editing and 60% for diagrams. All three workspaces remember
manual divider positions on this computer across projects and restarts.
**View** controls Crossover's properties area,
the active workspace's layout reset and **Appearance**. **System Default**
follows the desktop where supported and uses Dark when Qt cannot detect
a preference. Select **Light** or **Dark** to keep a fixed theme across
restarts. The sun/moon button saves the opposite of the visible theme.
[Appearance and curve colors](appearance.md) are local to the application.

[Enclosure](enclosure.md) is optional. Skip it when working with
measurements alone. Keep a separate copy before saving enclosure data
for the first time if you still need to open a project with Alpha 6 or
earlier. In **Simulation** use **+** to [choose a driver](enclosure.md#explore-the-workspace).
Use **Save As** for new simulation data if you also use Alpha 9.

Open **Drivers** and use **+** to add an empty project driver. Edit its
name, manufacturer, model, classification, Thiele-Small parameters,
project adjustments and notes. Choose a classification from the list or use
**Clear classification**. Existing custom values remain until changed.
Choose **Passive Radiator** to edit a mechanical diaphragm for
[Enclosure](enclosure.md#assign-drivers). Electrical controls are hidden
and existing measurements remain stored. Leave a field to apply an edit in memory.
Return also completes a single-line edit. Escape cancels the current input. See the
[Drivers workspace guide](../internal/ui-design-guidelines.md#drivers-workspace)
for units, validation and removal rules.

## Reuse a driver

The local development version includes a [personal Driver Library](driver-library.md).
Under **Drivers**, choose **Project Drivers** for project edits or **Driver
Library** for reusable data and attached PDF files. From Project Drivers use
**Add from Library**, select an entry and choose **Add to Project**.
To keep a reusable copy of a project driver, select it and choose **Save to Library**.

## Import and review measurements

In **Drivers**, select a driver and a measurement tab. Use the toolbar or
drop local files onto the inventory to [review measurements](measurement-import.md).
Horizontal and Vertical accept FRD, TXT and CSV files or one folder.
Impedance accepts one ZMA, TXT or CSV file. Review angles, column assignments
and conflicts before importing. A failed validation leaves the project
unchanged. The project keeps the original bytes in memory. Confirmed
removal affects only the selected driver and leaves source files intact.

The Drivers plots show [original measured responses](measurement-import.md#view-original-measurements).
Select rows to isolate curves. Press Escape in the table or use **Show All**
in the Frequency Response header to show the whole plane again. Impedance remains
visible across tabs. The plots apply no project corrections.

Scroll over either plot to pan vertically. Use Cmd + wheel on macOS,
Ctrl + wheel on Windows/Linux or the header
− and + buttons to change its upper limit. Right-click or press Shift + F10
on the focused plot for [axis settings, reset, phase and inspection](measurement-import.md#diagram-controls).
View changes are local to the diagram and leave the project unchanged.

## Save and recover a design

**File → Save Project** asks for a filename on first use and then updates
that file. **Save Project As…** switches to the new file after a successful
save. Both keep your workspace and editable project name. You can move the
[self-contained `.lss` file](../development/project-format.md) without the original
measurements. **Open Project…** and **Open Recent** open it in Crossover
with its saved version and recording metadata. Switching existing versions
preserves the current modified state. This computer remembers the logical
schematic position and zoom separately for each project and version.

Before starting another project, opening a file or quitting, choose **Save**,
**Don’t Save** or **Cancel** for unsaved changes. Cancelling a save or a
failed save stops the pending action. [Local recovery](crossover-comparison.md#automatic-local-recovery)
keeps up to two generations of confirmed unsaved changes, independently
of your project file. Keep separate backups.
Open Recent keeps up to ten local paths. Use **Clear Recent Projects** to
forget them. Startup never reopens a file automatically.

## Draw and wire the network

Use **−** and **+** above the drawing to zoom around the viewport center
using 24 levels from 25% to 500%. Pinch and Zoom to Fit remain continuous.
Click the percentage to reset to **100%** with the upper-left corner fixed.
With the schematic focused,
press **Cmd+0** on macOS or **Ctrl+0** on Windows/Linux to reset, or
**F** for [Zoom to Fit](schematic-editor.md#zoom-and-navigation).
Fit keeps the same upper-left point. Pan first to reveal parts above or
to the left of that point.

Click a symbol to inspect it. Hold Cmd on macOS or Ctrl on Windows/Linux
and turn the wheel to zoom at the pointer. A supported trackpad pinch
also zooms. A plain wheel scrolls vertically. Shift scrolls horizontally.
With one resistor, inductor or capacitor selected, a plain wheel over the
schematic steps its nominal value. Pan with a middle-button drag, two-finger scroll
or Space and primary-button drag. In Crossover, drag a tool onto the canvas.
Keep the left button down and right-click to rotate. Release the left
button to place the previewed component.
Alternatively, click a tool or focus the canvas and press R, L, C, G or D.
Right-click to rotate the preview, click once to place or press Escape to cancel. Drag a symbol to
move it. Right-click a placed symbol for rotation or deletion. Sources
are protected from deletion.

Use **Component Properties** below the drawing to edit values, optional
DCR or ESR, tolerance, source voltage, driver assignment or symbol polarity.
New inductors use [linked coil settings](schematic-editor.md#coil-settings).
Drag the divider to set the panel height across projects. Right-click a
driver and choose **Invert** to swap its + and − markings and reverse its
acoustic contribution while keeping its wires and load.
Enter arbitrary valid values with a decimal point or comma. Press Return
to confirm or Escape to revert. E6, E12 (default) and E24 set the step
size for preferred values. The choice follows the application across projects.
Click a [numeric component field](schematic-editor.md#edit-component-properties)
or use Tab to focus it. Scroll over that field or press ↑/↓ to adjust.
Hold Shift for larger steps. Confirm typed values before stepping.
Tolerances are stored per part. Calculations use nominal values.

Driver placement proposes the first unused electrical driver in this version.
Passive radiators are skipped. Unclassified entries remain eligible.
When none remain, create an empty driver or deliberately reuse one. Cancel
leaves the project unchanged. Manage measurements in **Drivers**. See the
[editing and assignment guide](schematic-editor.md#edit-component-properties).

Click a pin, Ground, branch dot or amber wire end to start wiring.
To draw before placing components, double-click an empty grid point.
Click empty positions for optional bends. Double-click empty space
to finish with a free end. Click another terminal, end or clear wire to
connect. Double-click a wire to start a branch. Ordinary crossings and
bends have no dot. Removing a branch cleans up redundant junctions.
[Smart-Guides](schematic-editor.md#smart-guides) help you align the wire.
Larger rings mark intermediate contacts, even with guides off. Press
Escape to cancel the pending wire.

Look for contact rings when placing pins on a wire, terminal, junction
or free end. **Branch on wire** keeps the conductor continuous.
**Insert in wire** replaces a clear span with the part. It can cover the
whole straight section, even from a pin to a bend. The same previews
apply when moving one open component. Shift-click or drag an enclosure
to select whole symbols and wires. Delete or Backspace removes the
eligible selection. Unselected wires stay in place when you delete a part.
Align a replacement with the amber ends to reconnect it.
The link buttons at the right of the toolbar select
**Keep connections** or **Disconnect on move**. Alt (Option on macOS)
temporarily reverses the mode. To reconnect a detached wire or part,
align its free ends or pins with their destinations. The same applies
to exposed contacts of a mixed selection. Check for **Reconnect** and
a ring at each intended contact before release. Escape cancels the gesture.
See the [editor guide](schematic-editor.md)
and [placement guide](../internal/product-requirements.md#single-shot-placement).

## Compare and export

Use [Edit history, Set Reference and Compare](crossover-comparison.md)
to try crossover changes and inspect differences. For a permanent
alternative, duplicate a version. The **Component State** selector offers
Active, Bypassed and Open Circuit for resistors, inductors and capacitors.
Right-click a line diagram for **Legend** visibility and placement.
Automatic identifies visible comparisons and references. Choose Always
Show for individual curves. Click a legend for the complete list.
Use [Export Graphics or Export Bill of Materials](export.md) in File
for printable designs, PNG diagrams or a CSV shopping list. Export any
of the nine diagram types for an existing crossover version without
changing your workspace. Set the aspect ratio separately for drawings,
single diagrams and layouts. Single diagrams start at 3:2. Each dialog
remembers its own output settings.

[Schema 4](../development/project-format.md) preserves electrical state overrides.
[Schema 5](../development/project-format.md#schema-5) stores individual horizontal
policies. [Schema 6](../development/project-format.md#schema-6) stores extended
driver specifications or photos.
[Schema 7](../development/project-format.md#schema-7) adds enclosures.
[Schema 8](../development/project-format.md#schema-8) stores coil settings.
[Schema 9](../development/project-format.md#schema-9) stores links for
[Extend bass response](simulation-workspace.md#low-frequency-extension).
Both require Alpha 9 or later. All-active projects without any
of these additions still use schema 3. Schema 1 and 2 files open without
topology changes. Choose **Save As…** before an upgrade to keep the original.

## Set up the plots

The [results workspace guide](simulation-workspace.md) explains how to
inspect a network and describes a separate two-way development example.
For conventional
FRD and ZMA measurements with phase, relative simulation starts automatically
on electrically active paths. Ordinary imports assume a common measurement
setup and comparable excitation. Verify timing and level consistency before
relying on a sum.

In **Crossover**, use **Layout** just before **New Project** or
**View → Diagram Layout** to choose one of [eight arrangements](diagram-layouts.md).
Double-click empty header space to enlarge a diagram while keeping the
editor available. Double-click again or press Escape with focus in the
diagram to return. On first use, **1 + 2** shows SPL above Horizontal
Directivity and Impedance. Drag the dividers to resize adjacent plots.
The application remembers the layout and each arrangement's proportions
locally. Existing custom grids keep their assignments.

Click a diagram title to choose any of the nine
available types. A shortened title shows its full name on hover.
Use the centered **Curves** button to select traces where available.
In both **Drivers** and **Crossover**, the joined **−** and **+** buttons
adjust the upper axis limit. Read the frequency unit at the first tick,
for example **20 Hz** or **1 kHz**.
Copies have independent curve selections. Compatible
axes are [linked by default](simulation-workspace.md#shared-navigation).
Uncheck **Link Frequency Axis** or **Link Level Axis** in a plot menu to
navigate independently. **View → Diagram Axes** controls **Synchronize SPL Axes**
and **Synchronize Frequency Axes** across Crossover. **View → Reset Diagram Layout**
exits temporary maximization and restores the current layout's initial
row heights and column widths. Your diagram choices and the proportions
of other layouts stay intact. Double-clicking a divider has no effect.
These [display choices](simulation-workspace.md#workspace-layout) stay
on this computer. SPL shows 0° magnitude. Both SPL and Acoustic Phase have
a **Curves** menu for individual drivers and **Sum**. Choose **Spinorama**
from a title menu or reveal slot 5 in **2 × 3** on a fresh profile.
Open the Spinorama context menu and
choose **Spatial Calculation Settings…** to set system symmetry by plane
or enable experimental rear estimation.
These local choices start off and persist across projects and restarts.
Check **Curves → Result details** for applied assumptions and coverage.
Available-Angle Energy Average starts visible when supported. Its solid blue
line represents the available directions only. Read dashed directivity
indices in dB with Measurement Cursor. Select only indices to use a
[dedicated DI scale](simulation-workspace.md#spinorama-index-display).
In either Directivity plot, open **Curves**. Under **Direction**, choose
**Positive** (initial), **Negative** or **Both**. Each plot remembers its
filter and individual angles independently. **Show All** restores the
available traces for the selected direction.

## Inspect curves and maps

Choose [Group Delay](../science/group-delay.md) for the on-axis system delay
in milliseconds. **Curves** lets you show the system and each active
filtered driver independently. Check **Result details…** for missing
intervals, sampling limits and timing assumptions. The diagram leaves
the recorded phase and the crossover simulation unchanged.

Choose [Horizontal Sonogram or Vertical Sonogram](../science/sonograms.md) to
see level by frequency and angle. The default compares each direction to
0° at the same frequency. Right-click for **Sonogram Settings…**. Choose
0° to 90° for positive-only measurements. Blank areas lack evidence.
The cursor reports the unclipped level and the origin of the direction.
While resizing or zooming, the current image scales immediately. After
movement stops, [finer display grids](../development/adaptive-sonograms.md) can
show more detail within the limits of the measurements.

Hover near a curve in **Crossover** or **Drivers** to highlight its full
visible trace. Enable [Measurement Cursor](simulation-workspace.md#inspecting-a-curve)
from a plot's context menu to inspect values. The visible Crossover plots
share a frequency, as do the two Drivers plots in their own workspace.
Only the active plot highlights the selected curve and shows its Data Tip.
Manual calibration and measurement voltage controls are deferred.

## Interpret angular coverage

The [Spinorama calculations](../science/spinorama.md) provide spatial
averaging, seven regular metrics, local angular interpolation and optional
system symmetry. Both system assumptions default to off. New drivers
use [Automatic horizontal symmetry](measurement-import.md#horizontal-symmetry)
for positive-only horizontal sets. A real negative angle stops automatic
reflection. Select Enabled or Disabled per driver to override it. The
horizontal system option remains available to wholly legacy circuits.
Seven horizontal measurements from 0° to +90° at 15° intervals support
**Listening Window (Partial)** by default. In **Curves**, optionally show
**Available-Angle DI**, **Horizontal Reflections (Partial)** and its DI.
With both planes and only 180° missing from the reflection groups,
**Early Reflections (Partial Rear)** and its DI have separate entries.
These [limited domains](../science/spinorama.md#practical-spinorama-with-incomplete-angular-coverage)
cannot supply full Sound Power or PIR.
The [supplementary energy API](../science/rear-energy.md) provides an
Available-Angle Energy Average. For suitable conventional front radiators,
explicitly enabling E90 adds Estimated Sound Power and Estimated SPDI
when supported. These engineering estimates are outside CTA-2034-A.
The [result-quality API](../science/result-quality.md) reports each curve's
availability, numerical validity, angular coverage, sources, assumptions
and dependencies. It works with existing calculation results.
Use the opt-in
[live spatial request](../science/live-spatial.md) to evaluate an actual
crossover version and its assigned measurements in Python. System
magnitude interpolation is the default. Complex driver interpolation
requires explicit angular phase evidence. The [desktop integration](../science/live-spatial.md#desktop-analysis)
runs spatial analysis in the background. When sharing projects, also share the analysis settings used
to generate the results. During compatible component edits, a previous
plot can remain visible while inspection waits for the new result.
**Curves** lets you choose visibility for the next result.

With Measurement Cursor off, rest on a highlighted curve for about 550 ms for
[curve identification](../internal/ui-design-guidelines.md#delayed-curve-identification).
See [live edits](../science/live-spatial.md#presentation-during-live-edits) for
the delayed indicator and when numerical inspection becomes available again.
