# Enclosure design

Open **Enclosure** between Drivers and Crossover. This workspace is
optional. Opening it or switching views leaves your project unchanged.

## Explore the workspace

**Simulation** opens first. Select a row in **Enclosure Designs**.
Each saved design shows its driver, enclosure type, net volume and
available tuning. Designs for the same project driver share its parameters.
The list and **Driver Parameters** scroll independently. Drag their divider
to resize them. Double-click it to restore the initial split.

Edit the selected project driver below the list. **Advanced Parameters**
and **Mechanical** are always expanded. Changes apply to the same driver
in Drivers, Crossover and all referencing variants. Empty parameters stay
empty. **Save to Library** explicitly creates a separate library entry.

**Cabinet Designer** puts the drawing and volume balance beside the
controls. **Analysis** gives more space to the diagrams. On either page
choose the complete design above the configuration. CB means Closed Box,
BR means Bass Reflex and PR means Passive Radiator. Hover to see the full
description. All three pages follow the same selection and edit the same data.
Drag dividers to resize each page independently. **View → Reset Workspace
Layout** restores the current split.

Use **Layout** on the main toolbar or **View → Diagram
Layout**. Drag chart boundaries to resize the plots. Select a quantity
from its title. Double-click empty header space or the plot area with
the inspection cursor off, or choose **Maximize Diagram** from the
context menu. Press Escape to return. **Reset Diagram Layout** restores
the Analysis default described below. On other pages it resets the
current arrangement's proportions. Crossover keeps its own layout.

The logarithmic frequency axis starts at 10 Hz and ends at 1 kHz by
default. Customize it from the chart controls. Simulation and Cabinet
Designer stack Frequency Response and Impedance. Analysis starts in
**1 + 2** for every principle. Frequency Response spans the top row.
Impedance is below it on the left and Cone Excursion on the right.
Choose Group Delay from a title, or Port Velocity for Bass Reflex.
Select **2 × 2** for a fourth simultaneous quantity.
Your diagram choices are remembered separately for each enclosure type.
Closed Box and Bass Reflex have live curves. Passive Radiator still shows
tuning only. Internal resonance analysis remains pending.

### Read the curves

Open **Curves** in Frequency Response. F3 starts enabled. F6 and F10
start disabled. Each switch applies across all three Enclosure pages
on this computer. It leaves project data, undo history and the calculation
unchanged. The points identify the calculated rising crossings of the
complete response, including an enabled series capacitor. Hide **Total**
in Bass Reflex to hide its points temporarily. A missing crossing has no
marker. A resolved value beyond the plotted range can read **Outside view**.

Short orange dashes mark Xmax and the port speed guide. Long blue
dashes mark Xmech. Read limits inside their diagrams. Highlighted segments
show where a curve exceeds a supplied limit. Xmech takes priority over
Xmax when both are exceeded. Missing travel ratings have no guide.
For more room, maximize a diagram. Hover over the **Signal** heading for
reference conditions, coil selection, derived values and impedance details.
Check flagged T/S values in Driver Parameters using their field tips.

## Choose an enclosure

Open **Enclosure type**. A star and **Recommended** mark suitable starting
points for balanced passive bass. Hover for the reason. No star means
insufficient data or no clear choice. All three options remain available.
The [method](../science/enclosure-alignment.md) checks electrical damping,
sealed volume and the vented acoustic response independently of port size.

A new design starts with Net Volume, 2.83 V RMS and no series capacitor.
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
from 0.01 to 0.1 V. The initial setting is 2.83 V per design.
Adjusting a preview saves that design in the project. Undo restores it.

Use **Advanced Parameters** for optional Z1k and Z10k. Enter total
free-air impedance magnitudes in Ω from a suitable data sheet or test.
A usable pair selects a lossy coil estimate. Otherwise the solver uses
Re and Le or, without Le, just Re. Hover over **Signal** for the chosen
model. An imported impedance or frequency response never supplies these
values. See the [comparison](../science/impedance-models.md).

Read RMS SPL at 1 m into ideal half space, input impedance, peak travel
per driver and system delay without flight time. In Analysis the dashed
and dotted lines mark supplied Xmax and Xmech respectively. The linear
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

1. Select an unused driver to preview its initial enclosure. The initial construction
   example has 800 × 235 × 340 mm outside dimensions, 19 mm panels and
   an empty bottom recess field. The target determines the actual air volume. Selecting the preview,
   saving or editing driver parameters leaves the design out of the project.
   Your first enclosure edit records the design and change together.
   One Undo returns to the preview.
2. Use **+** above the list to create a design for an existing driver or
   start a new project driver. With no active drivers, **+** starts a
   driver directly. **Add from Library** opens the matching driver or a new copy.
   Use **Enclosure type** to override the initial choice.
3. Use the pencil to name the design. Clear the name for automatic labels.
   Duplicate copies geometry, wiring, tuning and individual overrides
   into a separate design. Remove deletes only the selected design.
   Its project drivers and crossover assignments remain. Removing the
   last design for a driver restores its preview.
4. For a separately editable driver, use **Duplicate Driver** in Drivers.

## Assign drivers

Manage active drivers through **Enclosure Designs**. Extra assignment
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

Add passive radiators individually or increase the quantity of an assigned
model to copy its last instance. Reducing the quantity asks for confirmation
before removing the last instances with their local settings. The heading counts
the installed units. Each row shows available details such as diameter
and displacement. Each instance retains its own override and added mass. Switching enclosure type keeps inactive settings and excludes
inactive radiators from the balance. The pencil opens shared project data.
Only electrically driven chassis are eligible for Crossover.

### Quick Entry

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

Choose **Define by** on any page. Each variant keeps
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
You can collapse **Cabinet dimensions** on any page. Routine edits leave
the section collapsed. Net Volume hides Adjust and the entire construction
section, including displacement. These settings are kept for Dimensions
and for previewing cabinet proposals.

In **Dimensions**, choose **Adjust** to select height, width or depth.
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
dimensions. Δ shows its difference from the target. Check the tuning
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
The views omit cutouts, component positions and detailed joints.

## Read the volume balance

Gross volume uses the clear height, width and depth. For example, an
800 × 235 × 340 mm cabinet with 19 mm panels and a 30 mm recess has
732 × 197 × 302 mm of clear space. The display rounds 43.549608 L to
**43.5 L**. Gross and net volumes show one decimal. Displacements show
two. Cabinet dimensions and calculated duct lengths display
whole millimetres. Custom port sizes and fixed lengths retain fractions. Port walls and added masses show one decimal, tuning and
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

All three pages keep **Target Fb** and **Physical length** editable.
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

In Analysis select **Port Velocity** from a diagram title to read the peak in m/s for one port, averaged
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

Select **Passive Radiator** and assign the diaphragms on any page.
Use **Fixed added mass** to enter grams on each numbered
instance. Individually assigned units start with
zero extra weight. Clearing a mass makes it unknown. **Mms** comes from
the project driver. **Total** includes that instance’s extra weight.
Hover over the mechanical details for free-air Fs, Qms and Rms.

**Target tuning frequency** calculates equal additional mass per unit for
identical, equally loaded radiators. Different models or individual loads
keep manual control and may have several coupled frequencies. Set equal
loads on matching units to enable the common target. If the target needs
negative mass, lower it or review the enclosure design. Enter missing Mms,
Sd or Cms in Project Drivers. Check the physical trim and excursion limits
independently. Fb describes the radiator and air spring with active
diaphragms held still. See the [model limitations](../science/enclosure-tuning.md).

Arrow keys and the focused wheel step lengths and bore dimensions by
1 mm, count by one, wall and correction by 0.1 mm, mass by 0.1 g and
frequency by 0.1 Hz. Hold Shift for ten times the step. Changing a principle retains inactive settings.

## Save and return

Use **Edit → Undo** or **Redo** for design changes. Selecting a variant keeps the current modified state. An explicit save remembers the
selection. Drawing view and entry convention are display choices.

Projects with variants require [format 7](../development/project-format.md#schema-7).
Alpha 6 and earlier cannot read them. Choose **Save As…** to keep an older
original. Earlier development readers may reject new volume, tuning
or balanced wiring records. Removing every variant restores the ordinary project format rules.
