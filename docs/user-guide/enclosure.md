# Enclosure design

Open **Enclosure** between Drivers and Crossover. This workspace is
optional. Opening it or switching views leaves your project unchanged.

## Explore the workspace

Start in **Design** for cabinet drawings, volume balance and port
geometry or in **Simulation** for the same configuration, tuning
controls and empty engineering plots. Both
edit the same variant. Drag the divider to adjust each view independently.
The variant controls stay above the scrolling form. Use **View → Reset
Workspace Layout** to restore the current split.

In Simulation, use **Layout** on the main toolbar or **View → Diagram
Layout**. Drag chart boundaries to resize the plots. Select a quantity
from its title. Double-click empty header space or the plot area with
the inspection cursor off, or choose **Maximize Diagram** from the
context menu. Press Escape to return. **Reset Diagram Layout** resets
the current arrangement's proportions. Crossover keeps its own layout.

The logarithmic frequency axis starts at 10 Hz and ends at 1 kHz by
default. Customize it from the chart controls. The default 2 × 2 layout shows
Frequency Response, Impedance, Cone Excursion and a fourth quantity
specific to the design. Closed Box uses Group Delay, Bass Reflex uses
Port Velocity and Passive Radiator uses Passive Radiator Excursion.
Your diagram choices are remembered separately for each enclosure type.
The axes are available for setup. Acoustic response calculations and
Resonances are still pending.

## Organize alternatives

1. Choose **Create Variant** in either view. Each new variant starts
   with one **Closed Box**.
2. Select **Enclosure type** explicitly. Assigning a driver keeps this choice.
3. Beside the name, use **Create**, **Duplicate**, **Rename** and **Delete**.
   A duplicate keeps independent dimensions, tuning and individual overrides.
   Both variants still refer to the same project drivers. Duplicate a driver
   in Project Drivers first if its data must change independently.

## Assign drivers

Use the icons beside **Drivers**. **Passive Radiators** appears only for
that enclosure type and offers the same actions for mechanical diaphragms.

- **Add from Project…** shows eligible entries. Click a row to assign it.
- **Add from Library…** filters the library by role. Choose **Add to
  Enclosure** for an independent project copy. Library PDFs remain there.
- **Quick Entry…** opens a short parameter form. Manufacturer and model
  are optional. An unnamed entry receives an available project name.

Set **Quantity** for identical active drivers. For two or more, choose a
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

Reducing quantity removes the last instances first. The trash icon on
the shared row removes the whole set. Project drivers remain available.
Choosing another model requires confirmation. Quantity is retained
and local overrides for replaced drivers are cleared. Cancel keeps the
original assignments and creates no copy.

Add passive radiators individually in either view. The heading counts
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
weight separately in Simulation.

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

Choose **Define by** in either view. Each variant keeps
both sets of inputs, even when you change the enclosure principle.

- **Dimensions** is the default. Set the cabinet dimensions, then check
  the volume balance and enter any known displacements.
- **Net Volume** accepts the final air volume directly in litres. Enter
  a positive number such as `12.75`. You can use a decimal point or comma.
  The arrow keys and focused wheel step by 0.1 L or by 1 L with Shift.
  Clear the field to leave the volume unspecified. Invalid entries restore
  the previous value on confirmation.

On first use, Net Volume copies the calculated net value when
positive and available. Otherwise the field starts blank. Later switches
restore your previous entry, including a cleared field. Hover over the
central value in Design for the full precision. In Simulation expand
**Edit dimensions** to change the calculated definition.

In Net Volume mode no dimensions are required. Driver, radiator, port and
other displacements are already accounted for in your entry. Assigning
drivers leaves the value unchanged. The drawing and displacement controls
return when you choose Dimensions. Bass Reflex port geometry remains
editable in either mode. Neither mode predicts an acoustic response.

## Set dimensions

Enter the common panel thickness and height, width and depth in millimetres.
**External** uses the overall size. **Internal clear** uses the space between
the panels. Set the thickness first for internal entry. Switching modes
does not convert or rewrite the stored cabinet. Editing thickness keeps
the selected dimensions fixed. Expand **Individual panels** to override
any of the six panels. Clear an override to inherit the common value.

**Bottom recess** lifts the floor within the existing height. Measure
from the cabinet underside to the underside of the floor panel. Zero
places them flush. This setting always keeps the external height fixed.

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
**43.55 L**. Hover over a result to inspect the full value. Volume
fields show two decimal places at rest and restore the original precision
for editing. A small positive displacement may read **0.00 L** and still
contribute to the calculation. A dash indicates an unavailable result.

Expand **Displacement** and enter litres. The numbered fields match
the assigned rows. A grey inherited value comes from the driver. A local
entry replaces that value only for this instance. Clear it to use the
project value again. **Additional** in the balance groups bracing,
crossover and other occupied volume. **Port displacement** in Design
is a read-only total for all active ports. It is already deducted.
Leave it out of **Additional**.

Net volume equals gross internal volume less the known displacements
of active drivers, active passive radiators, ports and additional items.
Blank values count as zero in the balance only. An explicit zero remains
a supplied value. Hover over the net result to check for omissions.
Partial totals include known contributions. For example, 50.00 L becomes
49.46 L with 0.54 L of driver displacement, 48.26 L with another 1.20 L
for the port, and 47.76 L after 0.50 L of bracing.

An incomplete port can leave a usable volume without a tuning frequency.
Passive tuning requires a radiator. Invalid geometry or a nonpositive
balance prevents a net result. Direct Net Volume bypasses the balance.

## Tune a Bass Reflex enclosure

Choose **Bass Reflex** and expand the matching section below the cabinet
settings in Design. You can also configure everything in Simulation.
Both views edit the same ports. Use **Edit in Simulation →** to change
the tuning mode or the target frequency.

With **Fixed port length**, edit physical length in either view. With
**Target tuning frequency**, Design shows the calculated physical length
as a read-only result. Editing port geometry recalculates the length at
the selected frequency. In Dimensions the calculation also accounts for
the resulting change in displaced air. If no length is available, check
the message in the expanded section.

1. Choose **Fixed port length** to calculate Fb or **Target tuning frequency**
   to calculate physical length. Switching copies a valid result into
   the new field. Changing the box or bore keeps the selected input fixed.
2. Enter the number of identical ports. Enter the internal diameter for
   Circular or internal width and height for Rectangular, and the wall
   thickness on one side. The open area is the sum over all ports.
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

## Tune passive radiators

Select **Passive Radiator** and assign the diaphragms in either view.
In Simulation use **Fixed added mass** to enter grams on each numbered
instance. New instances start with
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
frequency by 0.1 Hz. Hold Shift for ten times the step. Long values show
more digits on focus. Changing a principle retains inactive settings.

## Save and return

Use **Edit → Undo** or **Redo** for design changes. Selecting a variant keeps the current modified state. An explicit save remembers the
selection. Drawing view and entry convention are display choices.

Projects with variants require [format 7](../development/project-format.md#schema-7).
Alpha 6 and earlier cannot read them. Choose **Save As…** to keep an older
original. Earlier development readers may reject new volume, tuning
or balanced wiring records. Removing every variant restores the ordinary project format rules.
