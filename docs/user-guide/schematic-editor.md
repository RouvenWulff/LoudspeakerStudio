# Schematic editor

Open **Crossover**. A new design starts with a 2.83 V RMS source and an
attached Ground. The upper connection leaves room for horizontal resistor,
inductor and capacitor labels at the default zoom. Existing drawings keep
their positions. Work in the active version. A duplicate starts with the
same circuit and drawing and can be edited independently. Switching to
an existing version preserves any unsaved changes without creating new
ones. An explicit save records the selected version.

## Feedback and counts

Hover highlights the symbol, designation and existing values. A selection
retains a thicker stroke after the pointer leaves. Selecting one part and
hovering another leaves both identifiable. Open pins, wiring and diagnostic
colors retain their own meanings.

Connection rings, routing, placement and movement previews use the
same blue in Light and cyan in Dark as the selected symbol. A dashed
outline and translucent fill mark the selection area, including when
holding Shift. The ring around an open contact leaves its amber core
visible. A rejected connection keeps its separate warning.

Placement, movement and wiring instructions stay inside the lower left
of the drawing. Rejections take priority and long messages wrap. The
status bar and the circuit diagnostic below the drawing remain separate.

Keep the starter design and successful solves quiet. A diagnostic below
the drawing explains an invalid circuit, disconnected driver, missing
assignment, missing data or incompatible references. Correct the problem
to reclaim that space. Passive placements outside the driven paths still
count, even though the simulation excludes them. An electrically valid
passive-only circuit can show impedance without an acoustic result.

If a numerical check fails, the line identifies the check and the
frequency when available. A single known node can be described by a
connected terminal or Ground. A failure reported for a whole circuit
block cannot locate a specific faulty component. See
[interrupted results](simulation-workspace.md#interrupted-results).

The main status bar reports **Drivers** as placed driver instances in
the active version, including unassigned and repeated placements. Unused
library entries do not count. **Components** counts each resistor, capacitor
and inductor once, regardless of value, electrical participation or wiring.
Exclude sources, drivers, Ground, junctions and connections. Four resistors,
four capacitors, four inductors and two drivers give **Drivers 2 · Components 12**.
The [shopping list](export.md#export-bill-of-materials)
can consolidate purchases separately.

## Smart-Guides

When you place or move a part or driver, thin dashed lines and small rings
show the nearest aligned terminals. A horizontal and a vertical guide can
appear together. When drawing a wire, the guides follow its proposed end.
Move one grid step off the shared row or column to clear that guide.
They add no extra snapping and make no electrical connections.

Use **Smart-Guides** beside the zoom controls to hide them. The editor
starts with guides enabled and remembers your choice independently of
**Keep connections**. Guides are absent from saved projects and exports.

## Draw and correct a wire

| Gesture | Result |
| --- | --- |
| Double-click an empty grid position while idle | Start a free wire at an amber ring. |
| Click a terminal, Ground, branch dot or amber wire end | Start a wire or continue an existing one. |
| Click a wire between contacts | Select the entire route, including its bends. |
| Double-click a clear point on a wire | Start a temporary branch. The origin ring and dashed wire show the proposal. |
| Click empty space while wiring | Add a waypoint on the grid. |
| Double-click empty space while wiring | Finish with a free end. It stays in the project when saved. |
| Click a terminal, Ground, branch, free end or clear wire while wiring | Complete the connection. |
| Escape | Cancel the entire preview, including its waypoints and any proposed branch. |

No Wire tool or shortcut is needed. Each leg goes horizontally first, then
vertically if needed. Steer around obstacles with waypoints. If a leg would
immediately reverse, choose a different waypoint.

A new wire connects every terminal, Ground, free wire end and existing
branch dot exactly on its path, including bends. Larger preview rings mark
intermediate contacts even with Smart-Guides off. For example, draw from
an open wire end across the upper pins of L1, C1 and R1 to D1. All four
pins join the same node in one edit. Undo removes the entire edit. Opening
an older drawing leaves its original connections intact.

A red warning indicates an invalid route. Use waypoints to avoid a source
short, an unintended bypass or a segment already occupied by a wire.
Separate ambiguous overlapping terminals first. Crossing another wire
between contacts leaves the two wires independent. At an ambiguous
crossing, choose a clear point along one wire. To draw a connected crossing, start at a branch dot and extend
the branch through the point in the opposite direction.

An **amber ring** marks an open component pin, a free wire end or a
Ground symbol without a local connection. All Ground symbols share the
same electrical reference. Each Ground keeps its own ring until attached
to a wire or terminal. The ring returns if that local contact is broken.
A small filled point marks a connected terminal. A larger dot marks a
branch with at least three connected pins or wire legs. The attached
source return has no redundant dot. Joining two free ends makes a
continuous wire, even around a bend. After a branch is deleted the editor
combines the remaining wire sections where possible, retaining the bends.
A single remaining leg ends in an amber ring. The editor removes orphaned
branch anchors and keeps required contacts.

A free wire end can already belong to a live electrical node. The ring
describes the local end only. Driver assignment, measurements and the
validity of the simulated network are separate checks. The workspace
simulates the paths between the two source terminals. Open branches
and disconnected drivers remain editable without limiting the working
circuit. **Active paths only** indicates excluded parts. Completing a
path brings its loads and measurement requirements into effect immediately.

## Draw wires before placing components

Double-click an empty grid point. A temporary amber ring marks the free
start. Move to see the orthogonal preview. Single-click to steer the wire
or double-click another empty point to finish with two open ends. To leave
only the starting end open, finish with one click on a clear target. The
first and last points must be distinct. Press Escape at any time before
completion to discard the entire draft. A single click on empty space still
clears selection and dragging there still draws a selection rectangle.

A completed wire belongs to the active version. Save and reopen it like
any other route. Click either end to extend it, double-click its line to
start a branch, or place a terminal or Ground directly on it. For example,
draw a long horizontal wire and insert an inductor in its middle. The
remaining leads can then receive a source and a driver.

A wire with no component or Ground connection is electrically independent.
It adds no load and leaves existing results available. Once components
are attached, their actual connections determine the calculation and any
diagnostics. An open end on a wired branch can still share a live node.

## Place a component

Resistors, inductors and capacitors show their bold designation above
their localized value and unit, including during placement. An inductor
also shows its series resistance unless it is explicitly zero. The lines
sit above horizontal parts and to the right of vertical parts. They stay
upright during rotation. A driver shows its designation above its name.
Ground has no label. The source voltage stays below its attached Ground.
Leave room for nearby labels when laying out a circuit.

Click a toolbar button or focus the canvas and press R, L, C, G or D.
Right-click the preview to toggle orientation. Click once to place.
Alternatively, hold down the left mouse button on a toolbar tool and drag
it onto the canvas. While holding the left button, right-click as often
as needed to switch between the two orientations. Check the rings and
the placement message after each turn. Release the left button to place
one component. Escape or release outside the canvas cancels the drag.

In **Keep connections** mode you can also drag a single fully open part
or an unattached Ground to a target. Check the rings and label first.

| Preview | Electrical effect |
| --- | --- |
| **Place open** | No pin attaches. Overlapping bodies or captions have no effect. |
| **Place ground** | Add another local symbol for the common reference. |
| **Connect terminals** | Attach one or both aligned pins to terminals, junctions or free ends. |
| **Branch on wire** | Attach at a new tap while keeping the original conductor continuous. |
| **Connect ground** | Join the indicated target to the common reference. |
| **Insert in wire** | Replace the span between the pins and keep the remaining wire. |

For a shunt capacitor on a horizontal wire, press C, right-click once and
put the center two grid steps below the wire. Look for a ring at the upper
pin and **Branch on wire**. Click to attach it. The lower pin stays open
unless it also has a clear destination. Press G and place its anchor on
the lower pin to ground it. No extra wire is needed.

Use the snapped preview to line up the terminals. Once they are aligned,
the pointer can be off the wire. The same geometry determines the preview
and the confirmed connection for toolbar clicks, shortcuts, drops and
moves of a single open part. Ambiguous targets do not authorize a
connection. Move to a clear position if necessary.

## Edit component properties

The panel reserves a stable height for the largest ordinary form. Drag
the divider to set a preferred height across projects. Collapse and
expand with the header. Smaller heights allow scrolling. Selection and
deselection leave the drawing area unchanged.

Select a single symbol and expand **Component Properties**. Press Return,
Tab or move focus to confirm a field. Escape discards the pending text.
An invalid entry restores the previous value and reports the reason in the
status bar. Both decimal points and commas are accepted without grouping.
The short regional drawing label is for display. The field retains the
digits needed to recover the stored value.

| Selection | Fields |
| --- | --- |
| R | Designation, resistance in Ω, tolerance |
| L | Designation, inductance in mH, coil type, wire diameter, DC resistance in Ω, tolerance |
| C | Designation, capacitance in µF, optional ESR in Ω, tolerance |
| Source | Voltage in V RMS, initially 2.83 in a new design |
| Driver | Designation, project driver, Normal or Inverted polarity |
| Ground, wires, multiple symbols | Selection summary only |

Designations must be nonempty and unique in the version. Enter positive
nominal values and nonnegative losses. Clear a loss field to restore
**Unset** and the existing zero-loss assumption with its diagnostic.
Typing 0 specifies a known zero. The source accepts zero for editing,
but a zero drive cannot produce a normalized transfer.

Click the numeric field or reach it with Tab or Shift+Tab. Keep the
pointer over that same field to scroll, or use ↑/↓. Up increases the
value. Hold Shift for the larger of the two steps. The existing −/+
buttons adjust only the nominal R, L or C and also support Shift.

| Field | Regular | Shift |
| --- | ---: | ---: |
| Resistance, inductance, capacitance | 1 preferred value | 5 preferred values |
| DCR or ESR | 0.01 Ω | 0.1 Ω |
| Source voltage | 0.1 V RMS | 1 V RMS |

Choose E6, E12 (initial) or E24 beside the designation. The application
remembers the choice across projects. Changing series preserves the
stored value. Manual input stays free. From an off-series value, the
first step goes to the strictly next or previous preferred number.
For example, 1.78 mH steps to 1.5 or 1.8 mH in E12. From 0.68 mH,
Shift gives 0.27 or 1.8 mH. One action publishes only its final result.

Increasing an untouched **Unset** loss starts from the zero-loss
assumption. Decreasing it leaves it unspecified. A regular increase from
0.335 Ω gives 0.345 Ω. Steps outside the valid range leave the value
unchanged. Confirm a typed draft before stepping, even when clearing a
loss. The same editing and validation rules apply to decimal commas,
points and scientific notation.

Hover and automatic focus leave scrolling to the surrounding panel.
After switching parts, projects or versions, leaving the field's focus
or deactivating the window, click or Tab into the field again. Begin a
new trackpad gesture there. Slow two-finger movement adds up while the
fingers stay down. Each 20 logical scroll pixels gives one step, with
any remainder kept for the next movement. Reversing direction discards
the old remainder. A mouse detent gives one step. The field ignores
motion marked as momentum by Qt. Some devices omit that distinction.
[Wheel navigation on the drawing](../internal/product-requirements.md#wheel-navigation-and-value-editing-in-phase-64)
keeps its existing behavior, including horizontal scrolling with Shift.

Tolerance starts at **Not specified** for R and C and **±3%** for new
inductors. Choose ±1%, ±2%, ±3% (L only), ±5%, ±10%, ±20%
or **Custom**. Enter a percentage from 0 inclusive to 100 exclusive with
positive finite representable endpoints. Zero is explicit. The tolerance
applies only to the nominal value and survives movement, rotation, wiring,
version duplication and save/load. Tolerance edits mark the project
modified while reusing nominal results. Defined tolerances show the
minimum and maximum component values. Use the
[tolerance and sensitivity controls](component-tolerances.md) to compare
calculated responses.

With the drawing focused, copy a single selected R, L or C with Cmd+C
(Ctrl+C on Windows or Linux). Cmd+V or Ctrl+V starts the usual placement
preview. Click to place or press Escape to cancel. The in-window copy
retains the specification, losses, links, adjustment mode, state and
tolerance as they were when copied. The new symbol has its own identity
and designation. Connections follow placement, independently of the
original wiring. This does not use the system clipboard.

### Coil settings

New inductors start at 1 mH, Air Core, 1.0 mm wire, 0.51 Ω and ±3%.
Choose Air Core, I-Core or H-Core and 0.7, 1.0 or 1.4 mm wire.
The two chain buttons control DC resistance and inductance tolerance
independently. Change inductance by typing or stepping through the preferred
series. Each linked field follows inductance, type and wire changes in
the same undo step. Enter a manual resistance, including 0 Ω, to keep
that value through later changes. Clicking a linked chain freezes its
current number. Click the chain again to resume automatic calculation.
A failed relink leaves the manual value intact.

Clear the resistance field to leave it empty until the next actual
change of inductance, type or wire. That change restores automatic DCR
when both construction fields are set. You can also click the chain
to restore it immediately. Changing focus, selection or tolerance,
confirming the same value and reopening the file leave it empty.
Undo and Redo restore both the value and the link state.

Hover over the resistance, chain or symbol for its origin. The
[offline model](../science/coil-resistance.md) estimates typical round-wire
resistance for preferred and free values. The table shows the reference
intervals. Beyond these limits DCR-2 continues automatically. The tooltip
identifies extrapolation. Estimates are rounded half up to 0.01 Ω with
a minimum automatic value of 0.01 Ω. Simulation, project, schematic and parts list share that
value. Manual entries retain their precision. For a known part, enter
its measured DCR.
This matters especially for low loads and cores of a different construction.

| Wire | Air Core | I-Core | H-Core |
| --- | --- | --- | --- |
| 0.7 mm | 0.022–35 mH | 0.14–27 mH | 0.7–39 mH |
| 1.0 mm | 0.016–34 mH | 0.14–15 mH | 0.33–35 mH |
| 1.4 mm | 0.025–22 mH | 0.3–4.1 mH | 0.22–25 mH |

The editable ±3% default is for inductance. Actual resistance spread
and estimation error are separate. Check the supplier's specifications.
Inductance trials keep the nominal DC resistance fixed.

- **? Ω** means a stored legacy estimate is missing. Enter a manual value
  or change the specification. The active branch cannot be calculated yet.
- **— Ω** means an unspecified manual or legacy loss. Nominal analysis
  assumes zero with a diagnostic. An explicit 0 Ω omits the line entirely.
- Older projects keep all stored values. Choose both construction fields
  before enabling either chain. Save a separate copy for older readers.

A saved project retains its actual resistance and tolerance even when the
model changes. A later change of inductance or construction, or a
deliberate relink, uses the current model for the affected linked values.

## Assign a driver

For optional simulated bass, select the assigned driver and check
[Extend bass response](simulation-workspace.md#low-frequency-extension).

The placement preview names the first unused electrical entry from
**Project Drivers** in list order for the active version. Unclassified
drivers are eligible. Passive radiators never take a designation or a slot.
A list containing only passive radiators acts like an empty list. Click, shortcut, drag and series
insertion use the same assignment. When the list is exhausted, choose
**Create new driver**, **Assign existing driver** or **Cancel**. An empty
list offers creation and cancellation. The new empty driver is available
in **Drivers** immediately. Placement stays in **Crossover**. Cancelling
or failing placement creates neither a symbol nor a project driver.

For an older project with incompatible assignments, open **Review
assignments…** in the status bar. The saved connections remain intact.
Calculation and duplication of the affected version are blocked until
you correct the classification or reassign the symbols. Create an
electrical project driver first if needed. After replacing all symbols
for the old driver, use **Clear unused polarity…** in Project Drivers if
the warning lists a legacy polarity entry. Confirm only if you intend
to clear those entries across all versions. Undo can restore them.

Use the Driver list to change an assignment without rewiring. The same
recording can feed several independent symbols. Each retains its own
polarity. Use **Rotate**, **Invert** or **Delete** in the driver menu.
**Invert** and the polarity field control the same setting. A right-facing
driver normally shows + above and − below. Inversion swaps the upright
marks and reverses the acoustic contribution. The name, leads, assignment,
orientation and impedance stay fixed. Rotation moves both marks with
the pins and preserves the polarity setting. A repeated assignment still
requires confirmation of separate radiators in the relevant curve or
angle menu. Import and manage recordings
in **Drivers**. Deleting a symbol preserves the recordings.

## Place a series component

Center R, L, C or D directly on a single straight span. **Insert in wire**
takes priority. The preview initially aligns with the wire. Right-click
to turn it across the wire. **Place open** leaves that wire intact.
Right-click again to restore **Insert in wire**. A manual turn keeps the
chosen orientation for the rest of this placement.
The straight section must reach both pins, two grid steps on either side
of the snapped center. Either pin can land exactly on a bend, a terminal
or a branch. Branches at the pins stay connected. A pin that uses up a
free wire end stays open and amber. A shorter section, an interior tap,
an overlapping component center or an ambiguous crossing prevents insertion.
Ground, connected parts in **Keep connections** and groups cannot be inserted.

For example, start at the right pin of C1. Draw four steps to the right,
then turn upward and finish with an open end. Center C2 two steps to the
right of the C1 pin. Check **Insert in wire** and both rings. After
placement C1 touches C2 directly, the vertical wire starts at the right
pin of C2 and its upper end remains amber. The horizontal wire under C2
is gone. The same rule works on a vertical section.

A separate conductive path can still bypass an inserted component. Removing
a redundant wire may leave the circuit unchanged. Check the surrounding
network before interpreting simulation results.

## Select and move

Hover a wire to highlight just the route a click would select, including
its bends. A selected wire keeps a heavier stroke when you leave it or
hover a different route. Pins and branch dots take priority, followed by
symbol bodies and then wires. An accent ring identifies a wiring contact.
An open end still has its amber ring. Move away from an ambiguous crossing
to select either wire. Full electrical net highlighting is outside scope.

Click a body or wire to select it. Shift-click toggles membership. Drag
from empty space in either direction to enclose symbols and whole routes.
Include leads and all bends. Labels may lie outside the rectangle. Partly
enclosed wires remain intact and unselected. Shift-drag adds an enclosure.
Component Properties shows selection counts. Click empty space or press
Escape while idle to clear.

The two link buttons on the right of the toolbar set the movement mode.
Drag a selected body or wire. The original drawing stays visible under the
preview until release. **Alt** (**Option** on macOS) temporarily reverses
the selected mode. The preview names the effective action. Release the
modifier to return to the selected mode. The toolbar remembers either
choice on this computer across restarts, projects, versions, workspace
and theme changes and Reset Diagram Layout. **Disconnect on move** is the
factory default, including for missing or unrecognized settings and editors
without local storage. Both existing choices remain valid. Opening the
editor leaves `schematic/movementMode` untouched. Clicking a mode saves
`keep` or `disconnect` immediately, even when confirming the default.
Neither selecting a mode nor holding a modifier changes project data or
triggers simulation.

- **Keep connections** moves internal routes with the group.
  External wires adjust locally. Separating directly attached pins can
  produce a real wire. Drag a wire across its direction to offset it between
  fixed ends. A straight wire with both ends fixed cannot slide lengthwise.
- **Disconnect on move** keeps internal connections and moves explicitly
  selected wires. External wires stay behind at the cut. A compatible
  [destination](#move-along-a-lead) can consume part of a lead.
  Dashed amber rings identify cuts. Open ends and pins receive amber
  rings. Shared branches split as needed. Remaining paths on each side stay
  connected. All Ground symbols still share the reference. The attached
  Ground follows its source.

## Reconnect a detached part

1. Choose **Disconnect on move**. Drag one part away from its wires and
   release it on empty space. The wires keep their original endpoints.
2. Keep the same mode. Drag the part back between the amber ends. Look
   for **Reconnect** and a highlighted ring at each intended connection.
   The snapped terminals determine the targets even with an offset grip.
3. Release to reconnect both sides. If only one pin has a clear target,
   only that pin attaches. Escape cancels the whole current drag.

You can also move a connected part directly to a different pair of ends,
other terminals, a branch or a wire. The editor previews the old cuts and
new contacts together. Releasing performs one edit. A single Ground can
attach at a new destination. A detached part keeps its orientation.
**Insert in wire** is available when both leads already align with a clear
span. A body crossing a wire cannot turn the part or connect it by itself.
If an open end lies on another conductor, route the other wire clear of
that contact first. The editor cannot choose between overlapping targets.

## Move along a lead

With **Disconnect on move**, drag one resistor, inductor or capacitor
along its straight lead. When a pin advances into the lead, the editor
shortens the newly released end to meet that pin. Moving exactly onto
another terminal leaves a direct contact. A bend or real branch at the
new pin keeps its other legs. Moving onto a complete clear span still
uses **Insert in wire**. The editor never stretches the trailing wire
to close a gap in this mode.

For example, move C5 one grid step toward R1 across a one-step wire.
Expect two amber rings on the left, one on the old wire and one on C5.
On the right expect one small connected point, with no wire under C5.
The series path is open until you explicitly connect the left side.
A downstream driver can therefore still be inactive.

A covered branch, crossing or conflicting contact can block the move.
Read the message, then choose another position or edit the wire explicitly.
The editor preserves independent free ends. This partial trim applies
only to the lead released by this single passive move. It does not apply
to groups, drivers, Ground, sources or connected-mode wire adjustment.

Older saved drawings can already contain a short open spur under a lead.
Opening a project never repairs it automatically. Duplicate the version
first. Move the part clear in disconnect mode, inspect the exposed wires,
remove only a confirmed redundant spur and reconnect deliberately.
Any future recovery tool should show affected nodes and branches and
require explicit confirmation for each proposed repair.

## Reconnect wires and mixed selections

In **Disconnect on move**, grab a wire between its contacts and drag the
whole route. Its bends and length travel with it. For example, move the
wire between two capacitors away and release it. Drag the wire back until
both ends line up with the capacitor pins. Check both **Reconnect** rings
before releasing. The pointer can be anywhere along the selected wire.

Each exposed wire end or open component pin in a selection can land on
a terminal, Ground, free wire end, junction or clear wire segment. Internal
connections travel intact. An end without a clear destination stays amber.
Joined ends become a continuous wire. A side tap creates a branch dot.
Crossing a wire with the middle of a route, a body or a label has no effect.
Avoid laying the arriving lead back over an occupied length of wire.
Protected sources keep their existing movement and Ground rules.

The preview shows every proposed cut and attachment. Release to accept
the whole edit or press Escape to cancel. **Keep connections** continues
to adapt fixed leads when moving a wire.

## Delete, rotate and navigate

Press Delete or Backspace or use **Delete** from right-click or Shift+F10
(**Delete wire** for a single wire). The complete selection is processed
in one edit. Only selected wires are deleted. Even a wire between two
deleted components stays in place with two free ends. A direct contact
without a wire can leave the other pin open. A through wire remains
continuous when its last branch disappears.

To replace a series capacitor, select just its body and press Delete.
The leads stop at the two former pins. The editor leaves the gap open.
Drag a resistor, inductor or capacitor into the gap. Turn it if needed.
Look for **Connect terminals** and rings at both amber ends before
releasing the left button.

Sources are protected, including their attached Ground when both are
selected. You can delete Ground separately. Other Ground symbols keep
their shared reference and unselected leads remain in place. Removing
a driver symbol preserves the project driver and recordings. **Rotate**
toggles the two orientations of one symbol.

## Component State

Use **Component State** in Component Properties or right-click a single
resistor, inductor or capacitor. The three actions appear directly between
Rotate and Delete. The checkmark follows the current state. Selecting
it again leaves history unchanged. **Active** uses its specified
values. **Bypassed** draws a solid ideal connection through the subdued
symbol. **Open Circuit** shows an open switch and removes the branch
electrically. Terminal warnings still describe physical connections.
All three states keep the placement, value, label, losses, tolerance
and count. Use [Undo or a reference](crossover-comparison.md) to compare edits.

## Zoom and navigation

The controls immediately before the movement modes act on the drawing only.
Use **−** and **+** to move one level down or up. Click the percentage
to reset to **100%**. Plus and minus keep the viewport center within
scroll limits. Reset keeps the scene point at the upper-left corner
immediately before resetting and does nothing at exactly 100%. Toolbar
zoom first anchors the center. Pinch and modified wheel anchor the
pointer. These operations can change the corner before Reset, so the
drawing can end in a different position than before the initial zoom.
The 100% scale is 0.90.
Existing local views retain their size within the 25%–500% limits,
so the former default reads 111%.

The toolbar and Cmd/Ctrl + mouse wheel use the same 24 levels.

| Step in percentage points | Levels in percent |
| ---: | --- |
| 5 | 25, 30, 35, 40, 45, 50 |
| 10 | 60, 70, 80, 90, 100, 110, 120, 130, 140, 150 |
| 25 | 175, 200 |
| 50 | 250, 300, 350, 400, 450, 500 |

Pinch and **Zoom to Fit** are continuous. The readout rounds to whole
percentages without changing the underlying scale. The next discrete
step uses the displayed percentage. From 73%, step down to 70% or up to
80%. From 163%, step down to 150% or up to 175%.

Choose **Zoom to Fit** from the toolbar or schematic context menu, or
press **F**. Fit preserves the scene point at the upper-left corner and
scales once to the available viewport. It considers disconnected symbols,
visible captions, pins, wires and bends. The grid and temporary previews
are excluded. Fit leaves about 5% clearance at the limiting right or
bottom edge when possible and stays between 25% and 100%.

Scaling cannot reveal anything above or left of the fixed corner. Pan
manually to include those parts. A very large drawing can still extend
past the viewport at 25%. Empty views and repeated fits stay unchanged.
Fit again after editing, resizing or toggling Component Properties.

With the idle schematic focused, press **F** to fit or **Cmd+0** on macOS
(**Ctrl+0** on Windows/Linux) to reset the scale. Finish or cancel an
active edit before using the toolbar or these shortcuts.

Use Cmd + wheel on macOS or Ctrl + wheel on Windows/Linux to zoom at
the pointer. Pinch also zooms. Shift + wheel scrolls horizontally. A
plain wheel scrolls vertically unless one R, L or C is selected, when up
increases and down decreases its value. Placement, wiring, drags and
mixed selections exclude stepping. Pan with the middle button, two
fingers or Space and primary drag. Navigation adds no waypoints.

Recognized trackpads and phased gestures pan even with a part selected.
Only unmodified, unsynthesized vertical mouse detents in multiples of
120 angle units can step a value. A mouse may supply estimated pixels
alongside this angle. Devices that report identical events cannot be
distinguished. Fine wheels may pan instead. Use the buttons when unsure. Changing versions or leaving the
editor cancels unfinished work. The status bar explains rejected edits.
See the [transaction rules](../development/architecture.md#interactive-wiring-and-editing-transactions).

The logical top-left position and zoom follow each project and version
on this computer. Saving and reopening preserve the drawing independently
of these local preferences. A different window size retains the viewing
anchor within scroll limits. Without a valid local view, existing drawings
start at normal zoom on the first whole pixel inside their upper-left
limits, allowing for older layouts with negative coordinates. Subsequent
zoom operations retain fractional positions.

## Future refinement

Right-click rotation while dragging a previously placed component is
planned. Toggle between the same two orientations as toolbar placement,
update movement and connection previews and respect **Keep connections**
and **Disconnect on move**. Preserve polarity and required connections.
Escape must restore position, orientation and connectivity. Movement and
rotation should form one atomic edit for Undo/Redo.

## Limits and review

[Undo and Redo](crossover-comparison.md#edit-history) cover confirmed edits.
Obstacle avoidance, automatic label layout, wire reshaping handles,
group rotation and schematic clipboard editing remain unavailable.
Leave room for annotations. Older projects can contain valid
electrical nodes with incomplete drawings. Explicitly route missing connections
before attempting an ambiguous cut. Back up important versions before editing.

For native review, run `python -m loudspeakerstudio.dev_schematic` in the
project environment. Inspect **Two-way** and **Symbols** in both themes.
Try a series insertion on the long upper source wire, then try a branch
and a group drag. Use a fresh project to check the default Ground.
These examples include no measured driver responses.

## Check estimated coil resistance before ordering

The parts list flags estimates outside the supported data range. Check
the listed coils against the supplier's resistance. When designations
are hidden, use the affected count. Purchasing groups and manually
entered values are preserved. Ordinary interpolation has no extra warning.
