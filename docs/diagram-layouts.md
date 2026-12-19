# Crossover diagram layouts

## Choose a layout

In Crossover, open **Layout** just before **New Project**, or choose
**View → Diagram Layout**. Both open the same two rows of four miniatures.
The outlined icon opens the choices. Its tooltip names the layout.
The accent marks the active
choice, and a dashed outline shows keyboard focus. Click a miniature or
use the arrow keys and Return, Enter or Space. Escape cancels. Selecting
the current layout leaves the workspace intact. The toolbar control
disappears in Drivers.

Fresh profiles start in **1 + 2**. SPL fills the upper 60%. Horizontal
Directivity and Impedance split the lower 40% equally from left to right.
Slots 4, 5 and 6 start hidden with Acoustic Phase, Spinorama and Horizontal
Sonogram. Select **2 × 3** to see all six.

Slot numbers follow the original grid in reading order. A lone number
in a row uses the full width. Paired numbers initially share it equally.

| Layout | First row | Second row | Third row | Relative heights |
| --- | --- | --- | --- | --- |
| 2 × 3 | 1, 2 | 3, 4 | 5, 6 | Equal |
| 2 × 2 | 1, 2 | 3, 4 | | Equal |
| 1 + 4 | 1 | 2, 3 | 4, 5 | 40%, 30%, 30% |
| 1 + 2 | 1 | 2, 3 | | 60%, 40% |
| 2 + 1 | 1, 2 | 3 | | 40%, 60% |
| 1 × 3 | 1 | 2 | 3 | Equal |
| 1 × 2 | 1 | 2 | | Equal |
| 1 × 1 | 1 | | | Full |

The grid respects minimum chart dimensions. Each slot keeps its own
[diagram type and display choices](simulation-workspace.md#workspace-layout).
For example, switching from 2 × 3 to 2 × 2 hides slots 5 and 6. Changing
slot 2, switching to 1 × 1 and changing slot 1 leaves both changes in
place on return. No hidden type moves into a vacant position.

## Adjust the dividers

Drag a horizontal divider to change the two adjacent heights. Drag the
vertical divider to adjust both columns together across all paired rows.
For example, in **1 + 4** the bottom two rows share a column boundary.
The upper plot stays full width. At an intersection, the horizontal
divider takes priority. Hover to see the active line and resize cursor.
Double-clicking a divider leaves the layout unchanged. Only dragging
resizes adjacent regions. A single diagram has no dividers.

Each layout remembers its own proportions. If a smaller window requires
more space for a header, axes or legend, the grid limits the effective
split. Enlarge the window to recover the preferred proportions.
Resizing does not save temporary constraints.

## Temporary maximization

Double-click an unused part of a header, double-click empty space inside
the axes or choose **Maximize Diagram** from the plot menu. The same
gestures, **Restore Diagram**, or Escape with focus in the diagram bring
back the original arrangement. Use the header or context menu while the
Measurement Cursor is active. Curve hits, [integrated legends](crossover-comparison.md#integrated-legends), axis margins, control buttons
and modified clicks are excluded from plot maximization. Menus and dialogs
take Escape first. In the editor, Escape retains its normal editing role.

The editor and Component Properties remain available. Try maximizing slot 5,
selecting Horizontal Sonogram from its title, changing its options and
stepping a component. Restoring shows the updated sonogram in slot 5.
Selecting a different arrangement ends temporary maximization. The toolbar
continues to identify the underlying layout during maximization. In 1 × 1,
slot 1 already has the full area.

Both single views pin the full-width header below navigation. The plot,
axes and any sonogram legend share a centered rectangle below it. The
rectangle targets 4:3 and yields to minimum sizes. Axis margins can make
the inner data rectangle a different shape. The existing scientific
frequency mapping and angular domain remain unchanged. The
[display raster](adaptive-sonograms.md) adapts to the inner plot.

At the standard 40% editor allocation with the normal font the SPL chart
measured 488 × 366 in an 820 × 600 window, 860 × 645 at 1440 × 900 and
1148 × 861 at 1920 × 1200. All three kept a 28-pixel header. Across 72
measurements covering both single views, three window sizes, three editor
allocations, 100% and 125% fonts and 1× and 2× scaling, chart width divided
by height ranged from 1.3324 to 1.3350. Qt retained the existing 828 × 630
minimum at the larger font.

## Navigation and lifetime

The [axis switches](simulation-workspace.md#shared-navigation-in-phase-73-a1)
and individual links keep their meanings. Navigation in a maximized chart
updates its linked ranges. On return, visible members adopt the current
compatible ranges. Detached ranges, independent Group Delay time and
DI-only scales remain separate. Full-width rows choose their own frequency
label density. At matching spans and frequency limits the narrowest visible
member controls density. The first label includes Hz or kHz.

The cursor shares frequency across the visible group. Reconfiguration
clears transient highlights and tips. Only the plot receives pointer
coordinates, including when the chart moves within the centered area.

The [workspace](architecture.md#crossover-workspace) reuses the same
six logical slots and up to 54 plot widgets. Hidden plots drop their
curve layers, samples, inspection images, sonogram pictures and contours.
Current results stay with the existing controller. Other visible consumers
can keep shared fields and rasters. If the last consumer leaves, a later
return can require new display preparation. A running job can finish
after a layout change. Only current recipients get its results.

## Local preferences and reset

The arrangement survives workspace, theme, project and version changes.
The next launch restores the last selected arrangement before the first
plots appear. Closing while temporarily maximized restores the underlying
layout and proportions on restart. An explicitly selected **1 × 1** stays
selected. Project files and scientific results are independent of these
choices.

Older versions saved individual type changes but had no layout selection.
Without a selection key, a valid explicit assignment, preferences for an
original plot whose slot default changes, or legacy Spinorama or Directivity
settings preserve **2 × 3**. The application records the previously implicit
types where defaults differ. An explicit choice matching a historical default
can also be intentional and receives the same protection. A layout chosen
only for the previous session cannot be recovered. Other profiles start in
**1 + 2**. An invalid layout identifier falls back to **1 + 2** and keeps
valid individual choices. Invalid proportions fall back separately per axis.

**View → Reset Diagram Layout** exits temporary maximization and restores
the selected arrangement's initial row heights and column widths together.
The reset persists across restarts. For example, resetting **1 + 4** restores
40%, 30%, 30% heights and equal lower columns. A customized **1 + 2** keeps
its own proportions. An explicitly selected **1 × 1** has nothing to resize.

All six type assignments, including hidden slots, keep their display
settings, curve visibility, direction filters, axis ranges and links.
Appearance, schematic movement, scientific settings, projects and
versions remain intact. **Reset Workspace Layout**
only resets the [workspace dividers](simulation-workspace.md#workspace-layout)
for the current page. It preserves diagram layout and proportions.

## Regression coverage

The [layout tests](../tests/test_flexible_layouts.py) exercise the eight
arrangements, all 54 position and type combinations, duplicate plots,
keyboard and pointer interaction, current and pending results, failed
simulation and recovery, retirement and close. A pure plot move can occur
without a viewport resize during centering. The overlay moves with the
plot and reprojects the current cursor anchor. A pending pointer sample
from the old geometry is discarded.

The [splitter tests](../tests/test_diagram_splitters.py) cover all eight
arrangements, hit targets, adjacent resizing, window constraints, axis
and cursor geometry, both resets, profile migration and independent Qt
processes using isolated preferences at different display scales.

The Phase 7.4-C comparison against `8714758` checked array shapes, data types
and byte digests before and after cycling layouts, maximizing and restoring.
All 114 arrays on the synthetic full sweep and 35 on the private project
matched. These include electrical transfer, complex input impedance,
individual acoustic responses, coherent total, conventional group delay,
directional sums, available Spinorama results and sonogram levels with
and without normalization. Field comparisons used 257 frequencies and
181 angles over the available planes. The private project supported one
plane, the synthetic project both. These comparisons establish regression
equivalence for the inputs tested. Scientific coverage limits still apply.

## Measurements

These measurements describe Phase 7.4-C with the historical six-plot
startup configuration. See the [7.4-E memory follow-up](adaptive-sonograms.md#memory).

Apple Silicon macOS, Qt Offscreen, Fusion, Python 3.13.18 and PySide6
6.12.1. The baseline uses the 7.4-B commit `8714758`. The two builds
ran separately without concurrent test suites. Startup covers constructing
and showing a window in a running application. Workspace construction is
the diagram constructor within that time. Other measurements use a
1440 × 900 two-way project with a complete angular sweep. Each elapsed
time includes settling UI events and background work. Project switching
alternates two saved synthetic projects. Version switching alternates a
design and its duplicate. Component steps use the schematic wheel.

Each pair gives median and 95th percentile in milliseconds after two
warm-ups. Samples are ten per operation, twenty for the cursor and 32
for repeated layout changes. Tail estimates from small samples are
sensitive to individual slow events.

| Operation | 7.4-B | 7.4-C |
| --- | ---: | ---: |
| Window startup | 101.96 / 109.14 | 103.69 / 116.31 |
| Diagram construction | 26.69 / 33.41 | 26.26 / 33.78 |
| Resize to 1140 × 760 and back, per resize | 42.51 / 45.81 | 42.40 / 46.10 |
| Linked frequency navigation | 36.37 / 36.90 | 36.34 / 36.47 |
| Measurement Cursor | 1.24 / 1.51 | 1.27 / 1.40 |
| Appearance switch | 114.03 / 115.29 | 114.70 / 115.77 |
| Single component step | 104.90 / 121.53 | 104.85 / 123.84 |
| Six rapid E-series steps | 190.05 / 193.02 | 188.22 / 198.30 |
| Version switch | 128.20 / 135.10 | 127.51 / 152.29 |
| Open project | 176.73 / 183.06 | 175.48 / 178.04 |

First visits from the default, one observation per transition in sequence,
took 32.36 ms for 2 × 2, 45.27 for 1 + 4, 14.74 for 1 + 2, 12.30 for
2 + 1, 12.57 for 1 × 3, 10.60 for 1 × 2, 6.90 for 1 × 1 and 72.00 for
the first return to 2 × 3. Destination, source and visible types all
affect this cost. The next table measures repeated operations.

| Operation | Median / p95 in ms |
| --- | ---: |
| Cycle through all arrangements, per change | 13.28 / 71.29 |
| 1 + 4 via standard grid and back | 79.50 / 79.78 |
| 1 + 2 via standard grid and back | 84.55 / 85.60 |
| 1 × 1 via standard grid and back | 81.53 / 81.96 |
| Maximize SPL | 10.94 / 11.40 |
| Restore grid from SPL | 68.66 / 69.47 |
| Maximize Horizontal Sonogram | 9.40 / 9.93 |
| Restore grid from Horizontal Sonogram | 67.77 / 88.15 |
| Alternate SPL and Horizontal Sonogram while maximized | 16.49 / 26.77 |
| Component step with maximized SPL | 68.80 / 76.92 |
| Component step with maximized Horizontal Sonogram | 77.85 / 78.66 |
| Six Horizontal Sonograms to one and back | 20.30 / 21.09 |
| Six Group Delay plots to one and back | 29.47 / 29.90 |

Four stress rounds visited all nine types across all six slots, changing
layout and maximizing and restoring each type. After settling and garbage
collection each round had 3,935 application widgets, 64 registered ViewBoxes,
54 Crossover plot shells, 54 frequency-link toggle connections and six
inspection images. The final view of each round held one shared delay
and the spatial cache held 70 sums. No worker or pending request remained.
No inactive shell retained curve samples, inspection images or sonogram
fields. Resident memory rose from 364.1 to 388.3 MiB. Stable object counts
alone cannot establish long-term memory behavior. Recheck sustained use
and component-step latency natively.

A separate 30-sample check of single steps gave 103.63 / 104.65 ms
on the baseline and 104.26 / 116.53 ms on the final build. Six rapid
steps measured 187.89 / 191.50 and 187.61 / 191.30 ms respectively.
The elevated single-step tail warrants a native check. The median
difference remained below 1 ms in this repeat.

In a separate ten-round stress run, resident memory increased from
360.8 to 408.9 MiB. The last three readings were 408.4, 408.4 and
408.9 MiB. The measured widget, connection, ViewBox and inactive data
counts stayed fixed. The allocator still reported more live blocks
at the end. Extend the native memory review before drawing conclusions
about long sessions.

In a matched control with six rounds of type changes alone, resident
memory went from 310.8 to 359.3 MiB on 7.4-B and from 309.1 to 350.0 MiB
on 7.4-C. Both showed increasing allocator block counts. A further
six layout-only rounds with the default assignments on 7.4-C went from
357.2 to 358.8 MiB. Those rounds retained the same 3,935 widgets,
64 ViewBoxes and 54 link connections. The comparison does not isolate
the cause of allocator growth.

## Owner review

The owner completed native acceptance of Phases 7.4-C and 7.4-D together
on Apple Silicon macOS. The accepted behavior includes the eight graphical
layouts, temporary maximization and restoration, top-aligned headers and
approximately 4:3 single plots. The 1 + 2 default shows SPL above Horizontal
Directivity and Impedance. Adjustable dividers, independent proportions,
persistent selection and geometry, and hidden slot configurations were
accepted with the final interaction changes.

Reset Diagram Layout restores only the active layout's proportions.
Reset Workspace Layout stays independent. Double-clicking a divider
leaves the layout unchanged. The owner also approved the
[risk-based validation workflow](../AGENTS.md#risk-based-validation).

### Regression checklist

- Try Layout and View → Diagram Layout in both themes. Check focus,
  keyboard cancellation, active marks, narrow widths and Drivers.
- Set different views in the six slots. Hide and restore some through
  2 × 2 and 1 × 1. Compare linked and independent ranges.
- Maximize slot 5 and switch to Horizontal Sonogram. Adjust a component
  and change the editor width. Check the header, legend and cursor.
- Try both double-click targets, context actions and Escape, including
  with menus, a dialog and an active schematic edit.
- Change the row and column proportions in 1 + 2 and 2 × 2 independently.
  Check the shared column in 1 + 4. Double-click a divider, confirm
  nothing changes and drag it again.
- Quit while maximized and check the underlying layout, picker and
  proportions on restart. Repeat with an explicit 1 × 1.
- Reset the workspace and confirm that the diagram splits survive.
  Maximize slot 3 in 1 + 4 and reset the diagram layout. Verify the
  original 1 + 4 proportions and unchanged plot choices. Restart and
  check that other layouts still have their customized proportions.
