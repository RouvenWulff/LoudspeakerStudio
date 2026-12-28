# Enclosure design

Open **Enclosure** between Drivers and Crossover. This workspace is
optional. Opening it or switching views leaves your project unchanged.

For gated measurements, select a design using
[Extend bass response](simulation-workspace.md#low-frequency-extension)
in Crossover. Keep the cabinet settings here.

## Explore the workspace

**Simulation** opens first. Use **+** in **Simulations** to choose an
active **Project Driver**, browse and filter **Driver Library**, or
**Create Driver**. Cancel leaves the project alone. Create Driver saves a
personal library record and uses it immediately. Supply a model or maker
and the [parameters for your calculation](#closed-box-simulation).
Photos, cabinet dimensions and measurements can wait. A missing input can
leave a curve unavailable. No trial driver is inserted.

Select a row to edit **Parameters**. Open **Thiele-Small Parameters** to
inspect the data. Use **Change…** to replace the driver for this simulation.
Other simulations retain their driver. Manual settings stay in place
where possible. Automatic alignments recalculate against the new data.

**The pencil beside Thiele-Small Parameters saves to the library.**
Review the library version if it differs from the project. Saving applies
only the fields changed since opening that library record, including
any values you clear. Changing Fs preserves each linked driver's own Re
and Vas. If a copy has a different value in the very field you changed,
review the affected copies before replacing it. Cancel leaves both sides
untouched. Every simulation
using those drivers sees the change. Unrelated projects on disk keep
their data. If there is no verified record you can save a new one and
link this copy. A concurrent change can block saving. Reopen the editor
to review it. Undo or closing without saving the project leaves a successful
library save intact. For project-only edits use **Drivers**.

Simulation uses net litres. Choose Closed Box, Bass Reflex or Passive
Radiator. Each keeps its last volume and tuning. On first use check the
suggested alignment. For a passive system assign a radiator before
expecting a response. Editing an alignment-controlled value releases its
automatic constraint. Select the alignment again to restore it.

**Cabinet Designer** puts the drawing and volume balance beside the
controls. Use the complete design selector above its configuration.
CB means Closed Box, BR means Bass Reflex and PR means Passive Radiator.
**Simulation Parameters** edits the selected design directly.
**Resonances** puts cabinet projections between the same design list
and two charts for frequency locations and low-frequency response.
Drag dividers to resize each page independently. **View → Reset Workspace
Layout** restores the current split.

Use **Layout** on the main toolbar or **View → Diagram
Layout**. Drag chart boundaries to resize the plots. Select a quantity
from its title. Double-click empty header space or the plot area with
the inspection cursor off, or choose **Maximize Diagram** from the
context menu. Press Escape to return. **Reset Diagram Layout** restores
the Simulation or Resonances default. In Cabinet Designer it resets the
current arrangement's proportions. Crossover keeps its own layout.

Except in Resonances, the logarithmic frequency axis starts at 10 Hz and ends at 1 kHz by
default. Customize it from the chart controls. Cabinet Designer stacks
Frequency Response and Impedance. Simulation starts in
**1 + 2** for every principle. Frequency Response spans the top row.
Impedance is below it on the left and Cone Excursion on the right.
Choose Group Delay from a title, or Port Velocity for Bass Reflex.
Select **2 × 2** for a fourth simultaneous quantity.
Your diagram choices are remembered separately for each enclosure type.
Passive Radiator adds **Passive Radiator Excursion** as the fourth
default view in 2 × 2. Select it from a chart title in any arrangement.
The passive response is available in Alpha 8. Its mathematical validation
is complete. Physical validation against measured enclosures is pending.

### Compare designs in Simulation

Check a row to display a simulation. Click its name to edit it, even
while hidden. Arrow keys move the selection. Space toggles visibility.
Right-click for **Show only this system**, **Curve Color…**, **Reset
Curve Color** and ordering. Edit **Simulation name** above Driver or
choose **Rename**. Press Return to confirm. Clear the name to restore
automatic naming. Undo and Redo also update the list and legends. Duplicate
a variant before trying different parameters. The copy still uses the
same project driver. Edit the driver itself only for shared changes.

- With one simulation visible, colours identify physical quantities.
  With several, each simulation has its own colour. Response starts with
  totals. In **Curves**, open a variant and toggle Total, Driver or the
  available Port or Passive Radiator. Short dashes identify drivers and
  long dashes identify the secondary source. These choices are local to
  the plot and system. Hiding a variant preserves them. Legends shorten
  long names and distinguish duplicates by number. Hover for full names.
  Marker numbers refer to the rows. Equal limits may share a label.
  Only sources in the same acoustic system are added coherently.
- **Signal → Input voltage (RMS)** changes all simulations, including hidden
  rows. Resistance, capacitor, ESR, quantity and wiring stay individual.
  Equal voltage does not imply equal power. Crossover has its own input.
- Only live variants participate. The comparison and reference controls
  in [Crossover](crossover-comparison.md) are independent.
- Save the project to keep comparison voltage, variant order, visibility
  and colour. Use Undo and Redo for edits. Older projects initially use
  the first eligible simulation's voltage. Original per-design values
  remain in the file. Use **Save As** to keep an older compatible copy
  before using [format 16](../development/project-format.md#schema-16).

Use the six-panel grid for more quantities, including phase. Deliberately
repeated choices are allowed. On first use, existing Simulation settings
take precedence and previous Analysis preferences fill missing choices.

### Explore resonances

Click one cabinet or expand it to choose a chamber. **Cabinet Designer**
and **Resonances** follow the same selection. Only this chamber contributes
to the diagrams. Simulation checkmarks have no effect here. Open **Curves** in the Resonances diagram header. **Height**, **Width**
and **Depth** start enabled. Vented designs also offer **Port resonances**,
enabled initially. Choose **Tangential** or **Oblique** for combinations.
Coloured strokes identify the curves. Hover near a peak for its frequency.

Right-click this plot and choose **Axis Settings**. **Upper frequency
(calculation)** limits the root search from 1 to 20,000 Hz with 1,500 Hz
as the default. The frequency minimum and maximum set the visible interval.
Widening that interval alone cannot add roots. Use **Link frequency axes**
in the plot menu to align views. These choices persist locally. The
normalized diagram stays separate from the [absolute SPL scale](diagram-headers.md).
The legend can be moved or hidden.

The top chart shows frequency locations. Every peak is one. The common
display Q of 20 controls width only. A taller-looking cluster tells
you nothing about audibility or absorption. Cabinet dimensions determine
the rigid, sealed reference. A net volume alone cannot supply them.
For complex air spaces and braces, enable **Use idealized envelope**
only to inspect an enclosing rectangle which ignores obstacles.

Duct peaks differ from the box tuning **Fb**. Circular ducts with known
ends use an isolated outlet model. Rectangular ducts and manual corrections
use an ideal open tube of physical length. Curves omit roots from the
first transverse cut-on upwards. Nearby walls and mutual loads between
ports are outside this model.

**Frequency Response** below shows the same 10 Hz to 1 kHz calculation as
Simulation. Vented and passive systems show individual contributions and
the total from complex pressure addition. Changing the chart range does
not extend the calculation. Right-click a chart and choose
[Export Graphics…](export.md) for PNG or PDF.

Select a component and mounting face. Drag on the face or edit X and Y.
A valid move immediately changes the cabinet. A drag records one undo
step on release. Invalid placement leaves the last accepted geometry
intact. Use Undo to restore it or Redo to repeat the change. Save the
project to keep the new positions. The lumped model has no position gain.

For example, move a rear port towards half the clear height. The first
vertical standing wave has a node there, but the next has an antinode.
The [model limits](../science/internal-modes.md#position-and-port-output)
explain why the displayed frequencies and bass response stay unchanged
when only the position changes. The application does not predict
position-dependent radiated SPL, absorber effects or spatial damping.

### Read the curves

Open **Curves** in Frequency Response. F3 starts enabled. F6 and F10
start disabled. Each switch applies across all three Enclosure pages
on this computer. It leaves project data, undo history and the calculation
unchanged. The points identify the calculated rising crossings of the
complete response, including an enabled series capacitor. Hide **Total**
in Bass Reflex or Passive Radiator to hide its points temporarily. A missing crossing has no
marker. A resolved value beyond the plotted range can read **Outside view**.

Short orange dashes mark Xmax and the port speed guide. Long blue
dashes mark Xmech. Read limits inside their diagrams. Highlighted segments
show where a curve exceeds a supplied limit. Xmech takes priority over
Xmax when both are exceeded. Missing travel ratings have no guide.
For more room, maximize a diagram. Hover over the **Signal** heading for
reference conditions, coil selection, derived values and impedance details.
Check flagged T/S values in Drivers using their field tips.

## Choose an enclosure

Open **Enclosure type**. A star and **Recommended** mark suitable starting
points for balanced passive bass. Hover for the reason. No star means
insufficient data or no clear choice. All three options remain available.
The [method](../science/enclosure-alignment.md) checks electrical damping,
sealed volume and the vented acoustic response independently of port size.

A new simulation starts with net volume, project voltage and no series capacitor.
A sole Bass Reflex recommendation starts a vented design. Both, neither
or Closed Box starts a sealed one. With incomplete data the first decision
can wait for the remaining driver parameters. Choose a principle yourself
to keep it even while data are missing. Subsequent driver edits update
the recommendation and any active tuning target without switching type.

## Series resistance

**Input voltage (RMS)** applies before the complete driver array and
its common series elements. **Series resistance** starts at 0.5 Ω in
new designs. Use 0 Ω to exclude it, as in older files without this field.
Type a value or use the wheel or arrow keys for 0.1 Ω steps, 1 Ω with
Shift. Include cable resistance, inductor DCR and amplifier output
resistance once. This represents only constant resistance. It leaves
the project driver and Crossover network untouched.

Changing resistance updates the response and active automatic targets.
Fixed Volume and Manual keep their physical dimensions. A missing
connection on a multi-driver system must be resolved for loaded damping.

## Series capacitor

In **Signal**, enable **Series capacitor** for a closed (GHP) or vented
(BRHP) system. The first activation starts at 390 µF and 0 Ω ESR. Clearing
the capacitance leaves the result pending until you enter a value.
Enter a positive capacitance in µF and optionally the
equivalent series resistance (ESR) in Ω. Use arrows or a focused wheel
for 10 µF or 0.01 Ω steps. Hold Shift for 100 µF or 0.1 Ω. Type any
supported value directly. Disable the checkbox for an immediate comparison.
Both values are retained with the design.

One capacitor precedes the complete array. Input voltage includes the
drop across it. The base alignment and geometric Fb stay fixed. All
active curves and cutoffs include the filter. Inspect peaks and excursion
even if bass falls at very low frequencies. No capacitor is added to
Crossover. See the [electrical model](../science/enclosure-alignment.md#common-series-capacitor).

## Closed Box simulation

Select a woofer. A new closed design starts in **Net Volume** with **Target Qtc**
and **Butterworth (Maximally Flat)**. The volume follows the driver once
Qts and Vas are available. For a common data sheet enter Fs, Qms, Qes,
Vas and Re. Add Sd for excursion. An equivalent set is Mms, Cms, Rms,
Bl, Re and Sd. The [solver](../science/closed-box.md) also resolves
alternative combinations. Missing ratings do not prevent simulation.
For multiple identical drivers select the connection. Each cone sees the
same enclosed air. The voltage applies to the complete array.

Select **Signal → Input voltage (RMS)**. Type a positive value or
click the field and use the wheel or arrow keys. Shift changes the step
from 0.01 to 0.1 V. A new project starts at 2.83 V RMS.

Use the driver editor for optional Z1k and Z10k. Enter total
free-air impedance magnitudes in Ω from a suitable data sheet or test.
A usable pair selects a lossy coil estimate. Otherwise the solver uses
Re and Le or, without Le, just Re. Hover over **Signal** for the chosen
model. An imported impedance or frequency response never supplies these
values. See the [comparison](../science/impedance-models.md).

Read RMS SPL at 1 m into ideal half space, input impedance, peak travel
per driver and system delay without flight time. In Simulation the labelled
guides mark supplied Xmax and Xmech. The linear
model continues past these limits to identify overshoot. Its results
there do not predict safe operation. Rated power is descriptive.

The tuning section shows classical Fc and Qtc. F3, F6 and F10 refer
to the ideal mass-controlled level. The impedance extrema cover 10 to
1000 Hz. Editing parameters never writes calculated values back to the library.

### Closed Box tuning

Choose **Critically Damped** (0.500), **Bessel** (0.577),
**Butterworth (Maximally Flat)** (0.707) or **User Defined**.
Presets retain full precision. For a custom Q, type a value or use the
focused wheel or arrows in 0.001 steps, 0.01 with Shift. Target Qtc must
exceed the effective Qts with source resistance. If a target is unavailable, supply missing
data, select a reachable value or enter your own volume. There is no
substitute target. The [classical alignment](../science/closed-box.md#target-qtc)
excludes the extra frequency dependence of the coil.

**Fixed Volume** keeps your last geometry or direct volume. Changing net
volume directly also selects this mode. One Undo restores both the previous
value and the target. Select **Target Qtc** or choose an alignment again
to resume automatic tuning. Older designs without alignment data open as
Fixed Volume. Copies keep the source settings.

In **Dimensions** the **Adjust** choice marks the calculated dimension.
Other dimensions, panel changes, driver count and known displacements
can change that dimension to preserve the target. Editing the calculated
dimension yourself, including from the drawing, selects Fixed Volume.
The proposal buttons adopt whole millimetres and therefore select Fixed
Volume too. Check the resulting Qtc after adoption.

## Organize alternatives

1. Use **+** and select a driver. The new simulation appears selected and
   visible. The list pencil renames it. Clear the name for automatic labels.
2. **Duplicate** creates a visible copy with its own number, colour and
   tuning history. It shares the project driver. Edit its volume or tuning
   without changing the original. Existing crossover links keep their target.
3. **Create Cabinet** opens a separate construction copy, including its
   own driver data and the current voltage. Check dimensions and displaced
   volume in Cabinet Designer. Changes to the source do not update this copy.
   Initial dimensions are a starting point and may miss the acoustic target.
4. **Delete** removes the selected simulation. Its project driver remains.
   Check any bass extension targeting that simulation before removing it.

## Assign drivers

Use **New Simulation** or **Change…** for active drivers. Extra assignment
controls remain for empty designs, legacy volumes and incompatible
assignments. **Passive Radiator Tuning** offers the following
actions for mechanical diaphragms in a Passive Radiator enclosure.

- **Add from Project…** shows eligible entries. Click a row to assign it.
- **Add from Library…** filters the library by role. Choose **Add to
  Enclosure**. A new source creates an independent project copy.
  A unique match reuses the project driver with its current edits.
  For several matches, pick a copy from the menu. A genuine model
  replacement still requires confirmation. Library PDFs stay in the library.
  Matching uses [local source IDs](driver-library.md#copy-and-transfer).
- **Quick Entry…** opens a short parameter form. Manufacturer and model
  are optional. An unnamed entry receives an available project name.

Type **Quantity** or use minus and plus for identical active drivers.
The separate nominal impedance reading uses the specified rating and
selected connection. It never uses DC resistance or the model name. For two or more, choose a
**Connection**. Each option shows the combined nominal impedance when
available. Actual impedance varies with frequency. A missing nominal
rating leaves the choices available without an impedance label.

- **Parallel** puts each driver in its own branch. **Series** puts them
  all in one branch. These choices adapt to a change in quantity.
- **2S × 3P** connects two drivers in series in each of three parallel
  branches. Six 8 Ω drivers then give 5.33 Ω. Reversing the arrangement
  to **3S × 2P** gives 12 Ω. Hover for the branch description.
- All branches have equal length. Nine drivers allow **3S × 3P**.
  When a fixed arrangement no longer fits, choose a new connection.

Reducing quantity removes the last instances first. In the legacy
assignment tools the trash icon on a shared row removes the whole set.
Project drivers remain available. Choosing a replacement requires confirmation. Quantity is retained
and local overrides for replaced drivers are cleared. Cancel keeps the
original assignments and creates no copy.

Select one passive radiator model per volume. In Net Volume, **Quantity** changes
the number of identical units. They share a card and a trim value in
grams per unit. Reducing quantity asks before dropping trailing units.
Individual displacement overrides remain available in Dimensions.
The pencil opens shared project data. The bin unassigns the group.
Replacing a model asks for confirmation, retains quantity, clears the
target, resets trim to zero and clears displacement overrides on replaced
units. The original project drivers remain available. Switching principle
retains inactive radiator settings and excludes them from the balance.

Earlier designs can hold different radiator models or masses. Opening,
copying and saving keeps those assignments intact. The response and
common controls wait for repair. Hover over the legacy card for instance
numbers and trim values. Remove the indicated instance or select one model
from Project and confirm replacement of the group. Use **Undo** to recover
the exact former values. Save a copy before repairing an original.
Only electrically driven chassis are eligible for Crossover.

### Quick Entry

This short form is for assignment controls where offered. To create an
active driver in Simulation use **Create Driver** in the picker.

Enter the available data using a point or comma. Press Tab for the next
field. Expand **Advanced Parameters** for less common active driver inputs.
A dash indicates missing data. Explicit zeros are retained where valid.
An approximate sign marks a [derived suggestion](../science/quick-entry.md).
Check the source conventions before selecting **Include derived values
and record them in Notes**. Conflicts disable adoption. You can save the
supplied data unchanged and review it later. Red messages indicate invalid
entries that need correction.

**OK** adds a project driver and assigns it in one undoable operation.
Use Project Drivers to edit it later or explicitly **Save to Library**.
For a passive radiator enter only the original mechanical data. Add tuning
weight separately in Passive Radiator Tuning.

### Earlier development files

Use **Save As…** to preserve the original. A **Legacy volume** selector
appears only for variants with multiple stored volumes. Check each in turn.
Edits apply to the selected volume. Deleting the variant removes all its
volumes. Use **Initialize Enclosure** for an old empty variant.

A mixed set of active models shows all assignments with a warning.
Remove individual rows or explicitly confirm one replacement for the set.
Use **Review assignments…** in the status bar for classification conflicts.
Check [Crossover assignments](schematic-editor.md#assign-a-driver) too.

## Choose a volume definition

Choose **Define by** on an undivided design. Each variant keeps
both sets of inputs, even when you change the enclosure principle.

- **Dimensions** opens the dimension controls automatically. Set the cabinet dimensions, then check
  the volume balance and enter any known displacements.
- **Net Volume** is the default for new designs. It accepts the final air volume directly in litres. Enter
  a positive number such as `12.75`. You can use a decimal point or comma.
  The arrow keys and focused wheel step by 0.1 L or by 1 L with Shift.
  Clear the field to leave the volume unspecified. Invalid entries restore
  the previous value on confirmation.

For a legacy dimensional design without a manual entry, the first switch
copies the available positive net volume. In Fixed Volume, later switches
restore the prior entry, including a cleared field. Hover for extra digits.
Collapse **Construction** in the designer or **Cabinet dimensions** in the other views. Routine edits leave
the section collapsed. Net Volume hides Adjust and the entire construction
section, including displacement. These settings are kept for Dimensions
and for previewing cabinet proposals.

In **Dimensions**, choose **Adjust** to select height, width or depth.
New designs start with Depth. Existing preferences take precedence.
Choosing an axis alone does not engage automatic volume control.
Editing net volume holds the other two dimensions fixed. Use the focused
wheel or arrows for 0.1 L steps, or Shift for 1 L. The calculation includes
known displacements and recalculates a target-tuned duct. Hover over the
information icon beside Net volume to check for omissions. An infeasible fit leaves the
previous geometry intact.

To turn a direct volume into geometry, use a
[cabinet proposal](#compare-cabinet-proposals). With Fixed Volume,
switching to Dimensions restores the previous geometry.

In Net Volume mode no dimensions are required. Driver, radiator, port and
other displacements are already accounted for in your entry. Assigning
drivers in Fixed Volume leaves the value unchanged. The drawing returns when you choose Dimensions. Bass Reflex port geometry remains
editable in either mode. Both modes supply the same effective volume to Closed Box.

## Compare cabinet proposals

In Cabinet Designer choose **Net Volume** and enter a positive target.
To change panel thicknesses, bottom recess or displacements, first
edit them in **Dimensions** and then switch back to **Net Volume**. The centre compares **Compact**,
**Floorstanding** and **Low Profile** on one scale. In a narrow column,
choose one proposal at a time. Switch between Perspective, Front and
Side section. The illustration uses known driver sizes.

Read the outside height, width and depth in millimetres. Hover over them
for the unrounded solution. The net value uses the whole-millimetre
dimensions. Review the shared warning if mechanical data are missing.
Check the tuning
change where shown. **Use this design** applies the dimensions to the
current design. One Undo restores the previous geometry and target.
Returning to Net Volume recalls your independent manual value.

These [geometric starting points](../science/enclosure-tuning.md#geometric-cabinet-proposals)
carry no acoustic rating. Missing driver measurements leave fit checks
incomplete. Check actual cutouts, basket and magnet clearance, rear
radiators, port ends and reinforcement before construction. Resolve the
indicated conflict if a proposal cannot be used.

## Set dimensions

Enter the common panel thickness and height, width and depth in millimetres.
**External** uses the overall size. **Internal clear** uses the space between
the panels. Set the thickness first for internal entry. Switching modes
does not convert or rewrite the stored cabinet. Editing thickness keeps
the selected dimensions fixed. Expand **Individual panels** to override
any of the six panels. Clear an override to inherit the common value.

**Bottom recess** lifts the floor within the existing height. Measure
from the cabinet underside to the underside of the floor panel. New
designs start empty. Clear the field to restore a flush floor (0 mm).
Existing recesses are retained. The outside height stays fixed unless
it is the dependent dimension of an active alignment.

Type a value to preview the drawing and volumes. Confirm with Return or
leave the field. Arrow keys and the focused scroll wheel step dimensions
by 1 mm, or 10 mm with Shift. Thickness steps are 1 and 5 mm. Invalid
geometry suppresses the drawing and volume results until corrected.

The default **Combined** view places **Front**, **Side Section** and
**Rear** on a common baseline at one scale. Read the outside width and
height on the front, both depths in the section and the clear width and
height on the rear. The rear looks towards the front, so the cabinet's
right wall appears on the left. The hatched section shows material.
Blue dimensions indicate clear space. Dashed elevation edges indicate
hidden internal boundaries.

Select an individual view for a larger drawing with both sets of dimensions.
In a very narrow pane, scroll horizontally or widen the drawing area.
Double-click any dimension to select its field and entry convention.
Type a value to preview the updated geometry and press Return to confirm.
### Position components

Choose **Dimensions** or adopt a cabinet proposal to work on a drawing.
You can stay in **Net Volume** indefinitely. Unplaced parts receive a
starting position. Check it before building. Select an item in **Components**
or click its centre on a face. Click the outer outline or empty background
to return to **Cabinet**. This row provides dimensions, panel thicknesses,
bottom recess and common displacement. It also represents the main air
volume until a partition divides the box. In a fully divided cabinet,
select a chamber to see its acoustic inputs. Select hardware to see its
own mounting position and relevant settings. The property area scrolls
independently below the tree and remembers the position for each object.

In **Dimensions**, choose a drawing tool for a driver, port, passive
radiator, partition or internal chamber. Choose the model when prompted. Move over a suitable view, check dimensions
and click once to place. Blue indicates a possible placement. Red blocks
placement and the drawing reports the conflict. Missing mechanical data
still needs checking. Right-click during placement to turn a board, box
or rectangular opening. Escape or another tool discards the preview,
including any pending library copy. Zoom remains available. Each placement
is one Undo step. Use Ctrl+Z (Command+Z on Mac) and add Shift to redo.

Outside placement, right-click the drawing or tree for object commands.
Use the bin, Delete or Backspace to remove the selected object. Deleting a
unit retains the project driver. Removing a wall joins the air spaces and retains the
installed parts. Undo restores the previous rooms and assignments together.
Review affected Low Frequency Extension links before continuing. Cabinet
itself is protected.
The list shows the model or, if absent, the project driver name. Matching
labels are numbered in placement order. Hover for the full name and
mounting face. Missing photos use the same classification artwork as
Drivers. Scroll within the list to see additional parts.
Missing manufacturer values appear in component properties and tooltips.
An exclamation mark indicates a mechanical or acoustic conflict. Hover over the item
for details. A part outside the view remains accessible in the list.

- Look at each surface from outside. X runs right from its left edge and
  Y down from its top edge, in whole mm to the centre. The top view has
  the rear edge at the top. The bottom view has the front edge at the top.
- Drag to move. Centre lines and other centres attract each axis within
  five screen pixels. Hold Alt to bypass snapping. Escape cancels a drag.
  Releasing the mouse commits a single undoable move.
- Use the arrow keys for 1 mm steps or Shift for 10 mm. Edit **Position X**
  and **Position Y** or use **Center X** and **Center Y**. Changing the
  mounting surface keeps the coordinates. Check the new edges.
- Combined shares one scale and pan across all three views. Zoom with
  the wheel. Once enlarged, drag the background or use the middle button.
  Zoom all the way out or choose **Fit** to centre and lock the sheet.
  Choose Left, Right, Top
  or Bottom to inspect parts on those panels.
- The solid frame, dashed opening and area-equivalent diaphragm have
  different meanings. PR identifies a passive radiator. Use **Mechanical
  parameters…** to edit shared data in Drivers. Under **Mounting dimensions**
  expand **Rectangular frame or cutout** for rectangular hardware. Clear
  the corresponding diameter first. These dimensions apply to every
  instance of this project driver and do not modify the library.
  The side section projects known depths and straight ducts onto one plane.
  It combines different lateral
  locations. Two projected parts can coincide without touching.

### Build a shared cabinet

Choose **Add driver** on the drawing toolbar. In Net Volume use
**Components → +**. Pick a project reference or import a driver from
the library. Choose the sealed-back option only if you know the unit
has its own closed rear volume. This choice belongs to the installation.
It needs no air allocation. To correct it, remove that instance and add the
same project driver in the intended chamber. The project driver survives.

Adding or removing hardware in a dimensioned box keeps the outer size.
This takes over from automatic dimension fitting. Undo restores the link.
Add identical units without copying their specifications. Set electrical
wiring in Simulation. In **Net Volume**, choose the enclosure type, air
target, count and alignment directly. These are acoustic plans.

In **Dimensions**, each connected air space determines one enclosure.
Place parts directly on the desired face, regardless of the previous tree
selection. Check the highlighted destination and any opening or depth
conflicts. Moving a part across a partition changes its acoustic owner.
Sealed-back units remain under Cabinet. Their known displacement still
counts in the room behind the mounting surface.

- A room starts as Closed Box. **Add bass reflex port** creates one port
  per click and selects Bass Reflex. Another port takes the dimensions
  of the destination array. A fixed length stays fixed as count changes.
  With target tuning, check the recalculated length and fit.
- Select an individual port to edit its dimensions. If they differ, use
  **Apply to all ports in this chamber** on the desired example. Undo
  reverses the complete change. Location and rotation remain individual.
- Place a passive radiator to select Passive Radiator. Use one model and
  the same added mass per unit. Remove the last vent or radiator to return
  to Closed Box when no other loading remains.
- Separate unlike open drivers, incompatible radiators, or ports and
  radiators sharing one space. The editor keeps the hardware and reports
  the conflict. Only supported rooms can provide a response.

Select **Cabinet** for the clear interior, extra panel material, known
displacement, room count and total gross and net air. Hover over a value
for displacement omissions. Totals are rounded independently
to 0.1 L. Select a room or its hardware for individual values and applicable
tuning. In **Side Section** pick the part, wall or clear air. Use the tree
for overlapping projections. A click on the outer outline selects Cabinet.

Older shared cabinets may contain acoustic allocations with no separating
wall. The editor resolves their physical rooms on opening and requires a
new file when this changes the design. Keep the original for its planning
data. Check older crossover links and reselect any unresolved chamber.

### Construct partitions

Choose the physical design at the top. **Components** stays above the
scrollable properties. Click a chamber name, a component or a constructed
region in Front or Rear to inspect its chamber. Edit **Chamber name** in
the properties. The status bar counts all active physical units, including
sealed-back units. Passive radiators and ports are excluded.

1. Choose a dimensioned box and select **Add partition**. Start horizontally
   or right-click for a vertical cut. Click in the intended region.
   The new rooms appear automatically. Select either
   region to subdivide it further. Existing internal boxes follow the side
   containing their entire envelope. A cut through a box is blocked.
2. Select the partition in the tree or drawing. Position measures from the
   outside top or left to its leading edge in Front. Drag or use arrow
   keys, the wheel in a numeric control, or enter whole mm. Check the
   inherited thickness. Dashed lines show hidden edges. The central side
   cut hatches intersected boards. The unhatched skirt below a recessed
   floor contributes no air.
3. Set **Net volume** for a constructed chamber. Select **Adjust**
   when several boards border it. The field returns the actual volume
   at an attainable millimetre position. The outer dimensions stay fixed.
   An explicit automatic alignment fits once to the chosen partition.
   Further edits use actual geometry. Use Undo to restore the prior fit.
4. Under **Construction → Displacement**, assign the total for each extra
   category to its chamber. The initial owner is the original chamber.
   A sealed-back unit displaces air where its mounting centre enters the
   cabinet. Check the component tooltips for incomplete or uncertain fits.
5. **Remove partition** returns the board material to the air volume.
   Removing the final subdivision restores the single Cabinet.
   Never enter internal panels again as additional displacement.

Detailed joints, moving clearances and acoustic effects of location remain
unverified. Check penetrations manually for conflicting ducts. The editor displays up to
128 ports per chamber. Pairwise checks are unavailable above 512 parts.

### Add an internal chamber

Use **Add internal chamber** on the drawing toolbar. Select a driver
first for **Enclose selected driver**. Place the preview over the driver
centre on its mounting face. The full opening must fit. Select an existing
internal chamber as the parent to nest another box. A fixed construction
takes over from automatic volume alignment.

**Chamber name**, **Enclosure type** and **Net volume** belong to the
selected chamber. **Construction** describes the common shell. Expand
**Displacement** there to assign each common extra once. Use a selected
driver or radiator to inspect its own displacement override. The calculated breakdown includes
sealed-back units with drivers. Internal panels are included in each
child's outer volume. Never enter them again as extra displacement.

- Select **Mounting surface**. Face the chosen panel from outside. Width
  runs across it, height runs down it and depth starts at the parent's
  clear boundary and points inward. X/Y locate the centre from the top
  left of the cabinet face. For Top the rear is at the top of the view.
  For Bottom the front is at the top. Changing face recentres the box.
- Enter outer sizes in whole mm. Check **Full** beside any size to follow
  the parent's clear span. Coincident faces use the existing wall, including
  a through partition. Uncheck to recover the previous free size if it
  still fits. Otherwise the control uses a fitting span. Free coordinates
  stay fixed on shell resize. An impossible edit is rejected.
- Click the chamber heading or a clear part of the projected chamber.
  Drag to move in the mounting plane, or drag a free edge while the opposite
  edge stays fixed. Centre coordinates can change by half a millimetre.
  Hold Shift for symmetric sizing. Drag the rear edge in Side Section to
  change depth while the mounting face stays fixed. Hold Alt to
  suppress guides and snapping. Escape cancels a drag. Use middle drag
  to pan while zoomed. Choose **Adjust** before editing net litres when
  multiple dimensions are free. Review the rounded result. Full spans
  cannot be adjusted. A surrounding residual volume without an adjustable
  partition is read-only.
- **Remove internal chamber** returns its volume to its parent and keeps
  the installed parts. Remove nested boxes from inside out.

The centre section hatches material on the cutting plane. Dashed basket and
magnet profiles are schematic. Check mounting depth, hole size and magnet
clearance against real hardware. A component conflict invalidates the fit
even when the nominal volume is positive. Hidden edges and projected
hardware can overlap on screen without touching.

A front chamber measuring 180 × 250 × 160 mm with 19 mm panels and
a shared front encloses 142 × 212 × 141 mm of air. The parent loses
7.2 L, including 2.955336 L of new material. Only the child loses its
driver displacement from its 4.244664 L gross. Air at the sides and
behind the chamber counts together only while connected. Use a partition
when the construction would separate the remaining air. The lumped model
does not predict standing waves, narrow-passage coupling or cabinet modes.
Use **Save As** to keep an older file when rotating rectangular parts
([schema 13](../development/project-format.md#schema-13)) or for [schema 12](../development/project-format.md#schema-12)
if older readers must still open the original.

### Cabinet controls

Use the buttons above the cabinet selector to create, rename, duplicate
or delete a cabinet. **Create Cabinet** uses the simulation name and
adds a numbered suffix for a conflict. The independent copy remains
editable after the simulation changes. **Fit to View** resets the camera.
**Maximize Drawing** hides the graphs. Click again or press Escape to
restore the split. Escape cancels an active placement first.

### Add braces

In **Cabinet Designer**, choose **Dimensions**, define a valid cabinet
and click **Add brace** next to the internal chamber tool. Choose a type.
Point at the intended chamber and check its name, displacement and net
litres in the preview. In overlapping projections the smallest containing
room wins. Change view to reach another space. Right-click cycles the
three axes. Click once to place or press Escape to cancel. A red preview
indicates a conflict. Window and Shelf start from the panel thickness.
Cross, T and Bar start at 50 mm thickness with bar width equal to the
cabinet material thickness. Check that the stock fits the chosen space.

Select a brace in **Components** or on the drawing. Enter a name, type,
orientation and whole millimetres. Plate position measures the leading
face from the cabinet's left (X), top (Y) or front (Z). Pick a view
showing that axis to drag. Use the wheel over a numeric control, or
arrow keys in the drawing for 1 mm and Shift for 10 mm. Right-click
to rotate, rename, duplicate or delete. Place a duplicate away from
the original. Undo reverses a complete drag or placement.

- **Window** follows the clear chamber span. Set the uniform frame
  width or expand **Individual frame widths**. **Use uniform width**
  restores the common value. Choose one window, two with a horizontal
  or vertical divider, or four. Set the inner web separately if needed.
  Radius rounds each opening. The web and frame remain one plate.
- **Shelf** starts with a round through hole. Select a cutout, choose
  round or rectangular and edit the centre, diameter or side lengths.
  Set a positive corner radius for a rounded rectangle. Choose the matching
  Bottom, Right or Front projection to edit a cutout. Local X and Y
  start at the upper left of the plate in that view. Drag inside an
  opening on the selected shelf to move it. Keep a positive rim and at
  least one opening. Use **Add cutout** and **Remove cutout** here.
- **Cross** uses offsets from the centre of the clear rectangle. The
  joint counts once. The indicated lap is schematic.
- **T-Brace** has one continuous member and a single arm. Select its
  direction or rotate in quarter turns. Both joint offsets remain editable.
- **Bar** spans opposing surfaces. Its two positions locate the leading
  edges. For left–right, width runs toward the rear and thickness down.
  For top–bottom, width runs right and thickness toward the rear.
  For front–rear, width runs right and thickness down.

Select a brace and click **Brace Detail** in Properties. Inspect the
isolated face in mm. Drag to pan, use the wheel to zoom and right-click
to export the complete detail. **Back to Cabinet** restores the previous
projection and camera. Zoom in to read small cutouts.

The mid-width Side Section hatches only cut stock. Dashed edges can
overlap in projection. Missing mechanical dimensions require a physical
clearance check. The model tests air passages geometrically. A small
opening may have an important acoustic effect even when air connects.
No stiffness, vibration, duct coupling or standing-wave effect is predicted.

In **Displacement**, **Bracing · modelled** is already deducted. Adding
the first brace retains the previous manual amount and excludes it.
Enable **Include additional manual bracing** only for unmodelled stock,
then check its amount and allocation. Removing the last brace restores
ordinary manual accounting. Direct **Net Volume** remains the specified
air volume. Return to Dimensions to edit the retained construction.
Use **Save As** to preserve the original for older readers. T-Braces and
extended window settings need [schema 17](../development/project-format.md#schema-17).

## Read the volume balance

Gross volume uses the clear height, width and depth. For example, an
800 × 235 × 340 mm cabinet with 19 mm panels and a 30 mm recess has
732 × 197 × 302 mm of clear space. The display rounds 43.549608 L to
**43.5 L**. Gross and net volumes show one decimal. Displacements show
two. Cabinet dimensions and calculated duct lengths display
whole millimetres. Enter new panel, opening, wall and duct dimensions in whole mm. Existing fractional values survive opening and saving. Added masses show one decimal, tuning and
nominal impedance two. Very small nonzero values use scientific notation
when needed. Hover for additional digits. Focus and navigation leave the
stored values unchanged. A dash indicates an unavailable result.

Expand **Displacement** and enter litres. The numbered fields match
the assigned rows. A grey inherited value comes from the driver. A local
entry replaces that value only for this instance. Clear it to use the
project value again. **Additional** in the balance groups bracing,
crossover and other occupied volume. **Port displacement** in Cabinet Designer
is a read-only total for all active ports. It is already deducted.
Leave it out of **Additional**.

Net volume equals gross internal volume less the known displacements
of active drivers, active passive radiators, ports and additional items.
Blank values count as zero in the balance only. An explicit zero remains
a supplied value. Hover over the net result to check for omissions.
Partial totals include known contributions. For example, 50.0 L less
0.54 L of driver displacement, 1.20 L for the port and 0.50 L of bracing
leaves 47.76 L internally and displays as 47.8 L.

An incomplete port can leave a usable volume without a tuning frequency.
Passive tuning requires a radiator. Invalid geometry or a nonpositive
balance prevents a net result. Direct Net Volume bypasses the balance.

## Tune a Bass Reflex enclosure

Choose **Bass Reflex**. The first vented setup in a new design uses
**Maximally Flat**. This fits an approximately flat unfiltered response
by choosing net air volume and Fb, then calculates physical length.
The [port screen](../science/enclosure-alignment.md#port-screen)
compares straight circular ducts, starting with 2 mm walls and one
flanged end. The star in **Inner diameter** identifies the preferred
bore for the flat reference. Hover for count, estimated peak speed,
reference voltage and limitations. Verify real clearances separately.
The screen does not change the simulation voltage.

Simulation and Cabinet Designer keep **Target Fb** and **Physical length** editable.
The first actual change to either selects **Manual**. Editing volume
or the dependent dimension also takes over from the automatic fit.
Selecting **Maximally Flat** again restores the acoustic target.
A manual bore, shape or count is retained. Loss changes refit
an active alignment. In Dimensions the selected Adjust axis follows it.

1. Edit **Target Fb** to hold frequency while changing the box or port.
   The nearest usable whole-millimetre lengths are compared by frequency
   error. **Actual Fb** shows the tuning used for the curves. The target
   stays as entered. Edit **Physical length** to hold length instead.
   Both frequency displays then follow the actual geometry. One Undo
   restores the previous direction and values.
2. Select a preferred bore or type an internal diameter, including a
   fractional value. For a rectangular duct enter inside width and height.
   The count refers to identical ducts. Wall thickness is per side.
   The open area is the sum over all ports.
3. Choose **Port ends**. **One flanged** defaults to a flush external
   opening and a free internal opening. **Both unflanged** uses two free
   ends and **Both flanged** two flush ends. Flanges describe mounting
   surfaces. Flared profiles are outside this model. **Custom** takes the **sum
   for both ends of one port** in mm. Standard rectangular estimates use
   an equal-area circle. Avoid relying on them for narrow slots.
4. Read the effective length, portion inside the enclosure, total displacement
   and frequency. The physical length includes the front panel. Only the
   part inside the enclosure displaces air. End corrections affect tuning only.
   In Net Volume, missing panel data may leave displacement blank.

A note about fit is a preliminary check. Verify the actual installation,
spacing and clearances. An unavailable result appears as a dash. If the
target cannot be reached, review the area, port count and volume.

### Read the Bass Reflex simulation

**Curves** shows Driver (short orange dashes), Port (long blue dashes)
and Total (solid). Hiding a contribution affects only that diagram.
The tuning readout rounds open area and end correction to two decimal
places. The calculation uses the full values. The total includes cancellation below tuning. The impedance plot
includes the array and its common series elements. Hover over **Signal** for the two impedance
peaks and their valley when distinct, the travel dip and the separate
port SPL and speed maxima. Geometric Fb need not coincide with any of them.

In Simulation select **Port Velocity** from a diagram title to read the peak in m/s for one port, averaged
across its open area. The dashed guide starts at 17 m/s. Exceeding it
calls for review. Noise can also occur below the guide. Check the bore,
mouth radii and intended drive. Select **Group Delay** from a diagram
title to see system delay without flight time.

Expand **Advanced Loss Parameters** for the editable velocity guide and
three loss factors referenced to Fb. Ql starts at 7 as an estimate for
combined losses. Qa (absorption) and Qp (port friction) start empty.
Clear all three Q fields for ideal air and ports. Enter positive numbers
to enable losses. Reassess Ql before adding other losses. See the
[model and its limits](../science/bass-reflex.md). Treat the upper range
with care for long ducts or narrow slots.

## Tune passive radiators

Select **Passive Radiator**, assign a model and set the available net
volume. **Added mass each** sets **Fixed added mass** for every unit.
Enter zero for an unweighted diaphragm. Clearing the field leaves the
mass unknown. **Total** includes the original moving mass and trim of
one unit. Hover over the mechanical details for the free resonances
before and after loading, mechanical Q, derived values and data checks.

Edit **Target Fb** to solve for the grams to add to **each** radiator.
A negative requirement means the chosen target is too high. Lower it
or reconsider the design. Editing mass switches back to fixed loading.
Quantity or volume changes keep the independent input. Fb describes
ideal tuning with the active cones held still. Hover over **Signal** for
the observed impedance peaks, minimum input impedance frequency and
local minima of active travel. These frequencies need not coincide.

With sufficient data the tuning menu offers **Balanced** and the proposed
mass. Select it to apply. After manual edits choose **Find balanced mass**
to calculate a fresh proposal, then select the displayed value to apply.
The estimate uses the current volume, drive and travel limits. Check
actual trim hardware, available clearance and excursion. It cannot certify
safe loading or guarantee a flat response.

**Advanced Loss Parameters** accepts leakage Ql and absorption Qa
at ideal Fb. Blank means that loss path is disabled. Missing mechanical
damping gives a labelled lossless reference and no balanced proposal.
Source voltage, resistance and any series capacitor with ESR act on
the entire active array.

Frequency Response shows both groups and their phase-correct total.
Each excursion plot shows one diaphragm's peak travel. At an ideal
cancellation the total level and delay have no finite reading. Cutoffs
use the last rising crossing above the loaded free resonance in the
calculation band, avoiding a separate low-frequency lobe. See the
[model and its limits](../science/passive-radiator.md).

Arrow keys and the focused wheel step lengths and bore dimensions by
1 mm, count by one, wall by 1 mm, correction by 0.1 mm, mass by 0.1 g and
frequency by 0.1 Hz. Hold Shift for ten times the step. Changing a principle retains inactive settings.

## Save and return

Use **Edit → Undo** or **Redo** for design changes. Selecting a variant keeps the current modified state. An explicit save remembers the
selection. Drawing view and entry convention are display choices.

A saved placement, shared shell or sealed-back assignment requires
[format 10](../development/project-format.md#schema-10). Alpha 9 cannot
read it. Use **Save As…** to keep an older original. Simply viewing
a suggested arrangement leaves the format unchanged.

Projects with variants require at least [format 7](../development/project-format.md#schema-7).
Alpha 6 and earlier cannot read them. Choose **Save As…** to keep an older
original. Alpha 7 may reject files with new passive loss fields.
Earlier development readers may reject new volume, tuning
or balanced wiring records. Saved Low Frequency Extension settings require
[format 9](../development/project-format.md#schema-9), even after deleting
the linked design.

## Check the active design

Click a field or use Tab to select it before adjusting it with the wheel.
Scrolling past an inactive field moves the page. Select a reused field
again after changing the object it edits. Plot gestures are unchanged.

Check **Cabinet Designer** when a port cannot reach the inside face,
crosses another duct or meets solid material at its mouth. Inspect each
mounting panel, even with **Net Volume**. A flush end can be valid.
A nominal tuning for an unplaced port cannot confirm clearance. An
isolated duct resonance can remain available without a usable cabinet
response. Lower the upper frequency in **Resonances** if there are too
many modes. The other available plots follow the selected design.

A specified Xmax of zero rules out a positive drive recommendation.
Leave it empty only if the limit is unknown. A passive radiator can
use exactly zero added mass. See the [calculation limits](../science/audit-enclosures.md).
