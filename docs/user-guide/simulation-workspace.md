# Crossover results and development validation

The normal application starts with a grounded source and no driver load.
Ordinary placement leaves terminals open. New driver symbols use the
[assignment workflow](schematic-editor.md#assign-a-driver).
With one source the workspace solves the paths that can carry current
between its terminals. Connectivity comes from node identities. Neither
a dangling wire nor an open component pin closes a path. Unconnected
parts, floating groups and loops attached at only one node stay in the
drawing and file. The accessible schematic description retains **Active paths
only** for excluded components. Amber rings describe local open ends.
A successful solve leaves the area below the schematic available for editing.
Read **dB rel.** and **dB SPL** on the diagrams. The [diagnostic line](schematic-editor.md#feedback-and-counts)
appears for actionable problems such as a missing load or disconnected
driver. Changing optional spatial availability leaves this area unchanged.

Only participating drivers require assignments, measured complex loads
and recordings. Only these drivers contribute curves or constrain frequency
and angular coverage. Wiring a driver into a path activates the checks
immediately. A balanced bridge remains part of the calculation even at
zero current. Invalid drive, missing ground, a shorted source, missing
active loads and numerical failures still prevent a valid solve. The
workspace clears affected curves on failure.

In the crossover editor, [linked coil settings](schematic-editor.md#coil-settings)
feed the same nominal calculation as manual DC resistance. If an active
coil shows **? Ω**, supply a value before using the results.

Confirmed changes to R, L, C, DCR, ESR, drive, driver assignment or
polarity refresh the active results. Each wheel event applies all whole
steps in one update. No partial input enters the calculation. An invalid
network clears unavailable curves and displays the existing diagnostic.
An unspecified loss retains its assumed-zero diagnostic. Explicit zero
has the same nominal impedance without that assumption. Tolerance-only
changes retain the nominal electrical arrays and acoustic results.
[Component tolerances](component-tolerances.md) explains the independent
SPL overlay, Sensitivity Analysis plot and editable ranking.
Per-symbol inversion changes the sign of that pressure contribution
before summation. The measured load and original recordings stay intact.
Reusing a definition requires the existing independent-radiator checks.

A completed wire with two free ends can have a node used only by the
drawing. The workspace ignores those declarations when comparing
simulation inputs and confirmation scopes. It reuses the computed
electrical arrays and acoustic results, updating the electrical response's
circuit snapshot for later consistency checks. Actual input changes still
invoke the solver on the validated active circuit. The original drawing,
component identities and version data remain untouched.

To exercise a **development-only** circuit in a separate
in-memory session, run the following command at the repository root with the
development environment activated.

```sh
python -m loudspeakerstudio.dev_crossover --volts 2.83 \
  --low-mh 1 --low-dcr 0.2 --low-uf 10 --low-esr 0.05 \
  --high-uf 6.8 --high-esr 0.05 --high-mh 0.33 --high-dcr 0.1
```

The example values define a validation circuit, not a recommended crossover.
The two parallel branches share one RMS voltage source and ground.

| Branch | Series element | Shunt across the driver |
| --- | --- | --- |
| LF / Woofer | L1 in mH with DCR in Ω | C1 in µF with ESR in Ω |
| HF / Tweeter | C2 in µF with ESR in Ω | L2 in mH with DCR in Ω |

Without arguments the values are 2.83 V RMS, 1 mH, 10 µF, 6.8 µF and
0.33 mH respectively, with explicitly zero series resistances. Use
`--invert-tweeter` to invert the HF acoustic polarity. Use `--help` for
all parameter names. Relaunch to change the fixture. **New Project** starts
with a fresh source and Ground after the normal unsaved-change check.

## Workspace layout

In **Crossover**, click the title above any plot to choose its type.
With the title focused, Space, Return or Down opens the menu. Use the
arrow keys and Return to select, or Escape to cancel. A mark identifies
the current choice. Selecting it again keeps the existing plot.

The [compact header](diagram-headers.md) keeps the title on the left.
Point to a shortened title to read its full name. **Curves** sits at
the center where available and shifts only to clear the title and unit.
Read the unit beside the **− / +** pair on the right.
Tab moves between controls. Space opens Curves or operates a focused
range button. Impedance options stay in its plot menu. Both sonograms
show their reference and keep **Sonogram Settings…** in the plot menu.

Choose [Diagram Layout](diagram-layouts.md) to show one to six positions
or temporarily maximize one. The initial **1 + 2** arrangement uses these
six logical slots.

| Slot | Diagram | Initial position |
| --- | --- | --- |
| 1 | SPL | Full width, upper 60% |
| 2 | Horizontal Directivity | Lower left |
| 3 | Impedance | Lower right |
| 4 | Acoustic Phase | Hidden |
| 5 | Spinorama | Hidden |
| 6 | Horizontal Sonogram | Hidden |

The lower plots initially share the width equally. Drag a divider to
change the proportions for this layout. A divider ignores double-clicks.
The last selection and proportions return on restart. See [migration
and reset](diagram-layouts.md#local-preferences-and-reset) for earlier profiles.

Choose any type in any position, including six copies. For example, put
SPL in both upper positions of 2 × 3 and use **Curves** to compare the sum with the
individual drivers. Two copies of Horizontal Directivity can show opposite
sides. Two Spinorama plots can show different levels and indices. They all
use the same solved data and the same three spatial calculation settings.
Each plot has its own highlighting and [axis links](#shared-navigation).
Measurement Cursor still shares
one frequency across the visible plots. Only the active plot shows a Data Tip.

The application remembers each position's type locally across restarts,
projects and versions. Each position and type remembers its own manual
ranges, curve choices, sign filter, optional impedance phase and extrema
where applicable. Driver selections follow the component ID. Switching
back restores detached choices and adopts linked intervals. Local automatic
fitting follows available data. Earlier Spinorama and Directivity
preferences appear at the original positions. An unknown type restores that position's default.

**View → Reset Diagram Layout** exits temporary maximization and restores
only the selected layout's initial proportions. All six assignments,
presentation choices and other layouts' proportions survive. The selected
layout and restored proportions persist across restarts. An explicit 1 × 1
remains unchanged. Neither switching nor resetting edits a project.
Use **Reset View** on a plot for its axis defaults. On impedance this
also restores **Show Min/Max** for that plot.

The first Crossover split allocates 40% to editing and 60% to diagrams.
Drag the dividers to customize the arrangement. The application stores
these proportions, the Drivers columns, the Measurements plot/inventory
split and the expanded Component Properties height on this computer.
Temporary size constraints preserve the stored choices. **View → Reset
Workspace Layout** restores defaults for the visible workspace. Schematic
zoom and viewing position remain separate per project and version.

## Using measurements

1. In **Drivers**, select Woofer, then Tweeter. For each, use the usual
   [import review](measurement-import.md) to load actual impedance with phase
   and acoustic recordings with the correct plane and angles. No recordings
   are supplied. Do not infer voltage, calibration or timing from file names.
2. In **Crossover**, connect the sources of acoustic output through the
   desired filter. The SPL plot shows the measured 0° direction with the
   most driver coverage, then the most phase data and finally horizontal
   for a tie. Recordings must match within one plane. Missing 0° data cannot be replaced by another
   angle. **Curves** toggles the individual responses and the heavier
   neutral **Sum**. Hiding a curve never changes the complex sum.
3. SPL contains magnitude alone. **Acoustic Phase** shows the reference-axis
   phases of the individual drivers and the phase of their complex sum.
   The colors match SPL. Its **Curves** menu is independent. Undefined
   samples, exact cancellation and phase wraps interrupt the line.
   Impedance retains the optional dashed **Show Phase** overlay.
4. **Horizontal Directivity** and **Vertical Directivity** show all valid
   system responses together in their respective planes. Read the system
   level versus frequency. Each angle uses its own coherent sum. A neutral
   line highlights the physical forward axis when available. Use the color samples
   and signed labels in **Curves** to toggle individual angles or choose
   **Show All**. All **Curves** menus allow the last visible curve to be
   unchecked individually. Each panel keeps its own visibility.
   Missing recordings, phase conflicts or insufficient range are identified
   per angle in the menu. Valid directions remain visible. Original
   responses take precedence over enabled system reflections.
5. **Spinorama** presents each supported result independently. Read
   acoustic levels or directivity indices on the left according to
   the [visible selection](#spinorama-index-display). Read actual DI in dB
   with **Measurement Cursor**. The solid blue
   **Available-Angle Energy Average** starts visible whenever
   supported. It averages available directions and can coincide with
   Sound Power on a full set. Estimated results are labeled in the menu
   and Data Tip. Undefined samples leave gaps. Each curve keeps its own
   frequency band. Use **Curves** to select
   results and **Result details** to inspect coverage and limitations.

No voltage or calibration entry is needed for ordinary FRD and ZMA files.
**dB rel.** uses imported levels with filter gain and project adjustments.
Changing source voltage alone does not raise these levels. This is not a
prediction of absolute SPL at that voltage. Different known measurement
voltages on unscaled curves and mixed absolute and relative scales block
summation. Distinct radiators sharing a driver assignment and range reduction
still need separate authorization where applicable.

### Recording metadata and assumptions

The application assumes comparable levels, excitation, microphone geometry,
phase convention and time origin across ordinary imports. Verify these
conditions when measuring. Inconsistent timing can turn addition into
cancellation. No voltage or time offset is inferred. The engine records
assumed groups separately from known evidence. For an unspecified phase
format with actual phase samples, assume less than 180° change between
neighbors and interpolate along the shortest arc. Missing phase and
ambiguous half turns remain unresolved. Use sufficiently dense measurements.
See the [phase and voltage rules](../science/acoustic-response.md).

No reference dialog or compatibility approval is required after import
or replacement. Existing declarations and legacy confirmation membership
round-trip with the [project](../development/project-format.md). Automatic assumptions
never add a confirmation. Manual calibration, voltage and phase format
controls remain deferred. Import **Advanced settings** apply to parsing.

Only when applicable, use SPL **Curves** for the reference axis or the
angle-specific options under a directivity **Curves** menu to authorize a reduced frequency range or confirm that repeated
uses of one project driver represent distinct physical radiators. These
decisions change the project and apply to the specific version, effective
circuit, recordings, direction and loads. Curve visibility and angle
navigation remain display choices.

## Interrupted results

When the electrical solve fails, affected diagrams show the same short
reason. Read the line below the schematic for details. Correct the
connection, value or measurement indicated there. If only a branch or
metric is unavailable, inspect the remaining valid results as usual.
Missing directions, unavailable metrics, hidden curves and pending
calculations have separate indications.

The last established unit and compatible axis group survive an interruption
in the same measurement context. Without a reliable reference the level
unit is **dB**. A new project, crossover version, driver assignment or
recording context must establish its own reference. Frequency limits,
linked and independent ranges, DI mode and visibility choices remain
editable where applicable. The restored display respects axis changes
made during the interruption.

**Curves** stays in its header and is disabled when it has no usable
entries. **Spatial Calculation Settings** stays in the Spinorama context
menu. Compatible background updates can retain an uninspectable image.
A confirmed failure removes the affected traces and inspection data,
including delayed identification and highlighting. See the
[presentation review](../development/error-presentation.md).

## Inspecting a curve

The shared [diagram controls](measurement-import.md#diagram-controls)
apply to both Drivers plots and all visible Crossover plots.
Scroll to pan vertically. Cmd + wheel on macOS or Ctrl + wheel on
Windows/Linux adjusts the upper limit, as do the header buttons.
Use 5 dB for SPL and both directivity plots, 5 Ω for impedance and
45° for Acoustic Phase. The wrapped phase view stays within ±180°.
Reduce its upper limit before panning. SPL and both directivity plots
permit −150 to +150 dB. Impedance magnitude permits 0 to 150 Ω. A step
cannot collapse the range or cross either boundary. Reversing the wheel
works immediately. **Axis Settings…** rejects invalid ranges without
applying partial edits. Detached Directivity fits available directions
within the display limits after a local reset. Values beyond them remain
in the results.
Use secondary click, the Menu key or Shift + F10 on a focused plot for
axis settings, reset and inspection.

Move within five logical pixels of a visible trace to emphasize the entire
curve without enabling **Measurement Cursor**. Move away to clear it.
This also works on the secondary phase axis. With the cursor enabled,
the emphasized curve follows the Data Tip's selection even beyond that
distance. Only the active diagram emphasizes a trace.

With the cursor off, rest on the same highlighted curve for about
550 ms to see its name and a color key. A single visible trace needs
no label. Moving to another curve starts a fresh delay. Leaving the
trace clears the name. **Mirrored** indicates a driver or system reflection. The
shared measured axis is identified separately. Spatial result names
keep their partial or estimated qualifiers. See the [palette and examples](../internal/history/visual-refinements.md).
Use **Measurement Cursor** for numbers. It takes precedence over the name.

**Measurement Cursor** links frequency in Hz within each workspace,
even across different axis ranges and grids. Move over an
acoustic curve to select it by level. The impedance plot retains that
selection or prefers Sum or 0° and then the first available curve.
Only the hovered diagram shows a [Data Tip](../internal/ui-design-guidelines.md#diagram-inspection).
SPL and Acoustic Phase identify the selected driver or coherent Sum and
show only the respective level or phase. Directivity reports the signed
direction and level. Impedance reports the total **System** magnitude and
available electrical phase even with the phase trace hidden. The Drivers
workspace distinguishes measured **Driver** impedance. A dashed line can indicate frequency
even where no sample or valid interpolation exists.

Cursor and extrema readouts use one decimal place for Hz and two for
acoustic levels, phase and ordinary impedance magnitude. Data Tips retain
four significant digits for positive impedance below 0.01 Ω.
Regional settings determine grouping and decimal separators.
Only displayed text is rounded.
The first logarithmic tick gives the actual lower frequency with Hz
below 1000 Hz or kHz from 1000 Hz. Other ticks keep compact labels.
A custom boundary can displace a nearby label while the grid stays fixed.

The hovered plot snaps within about half a logical pixel to the nearest
sample frequency. Each linked plot evaluates that frequency. Use original
values at grid points. Between samples the cursor may show interpolated
values without a changing prefix. The display follows the straight plotted
magnitude segment (dB or Ω versus log Hz). Exact and interpolated readings
remain distinct internally.
Phase uses linear Hz only for finite neighbors differing by less than
180°. Omit ambiguous intervals, gaps and extrapolation. This visual
estimate does not replace complex impedance interpolation in the solver.

**Show Min/Max** uses the entire unsmoothed impedance series. Equal extrema
use the first frequency. Labels stay inside the plot and say **Outside view**
when either coordinate lies beyond the axes. Infinite magnitude is reported
as ∞ without a finite marker. Labels prefer clear space above their point
or an upper corner for off-screen values. They avoid the displayed magnitude
and phase traces. When space is insufficient, only the visible markers
remain for affected labels. Hover over **Ω** in the impedance header to
read both extrema, including off-screen values. Neither overlay reserves
layout space.
One **Show Min/Max** switch controls both markers and defaults to on.
Drivers and each Crossover impedance plot remember their choices
independently across restarts. Hiding the legend leaves both markers
unchanged. [Graphics export](export.md#impedance-annotations) has
separate minimum and maximum options.
Neither inspection tool changes the axis limits. **Outside view** means
samples are available outside the chosen bounds. **No data** indicates absent
results. Undefined phase, infinite impedance and −∞ level leave gaps in lines.
An all-silent response remains −∞ dB. No magnitude floor is applied.

## Spatial analysis

Set [Mirror Horizontal Measurements](measurement-import.md#horizontal-symmetry)
in Drivers. Automatic starts enabled on new drivers and affects only
eligible one-sided horizontal series. Select **Both** in the horizontal
diagram to see both signs. The system horizontal option below applies
only when all assigned drivers use the legacy policy. A new individual
setting does not change the stored system preference.

Open the Spinorama plot menu with secondary click, the Menu key or
Shift + F10 and choose **Spatial Calculation Settings…**. This command
is also available with no visible results. **Assume horizontal symmetry** and
**Assume vertical symmetry** fill supported missing system directions
from the opposite side of the same plane. **Estimate rear radiation**
requests experimental E90 when eligible. Each defaults to off. These
are application preferences that survive restart, version duplication
and project changes. They do not edit the project. The compact dialog
keeps the E90 suitability note visible. Hover over each checkbox for
help. Check the assumptions for each design. [E90](../science/rear-energy.md)
estimates integrated rear energy for mainly forward-radiating designs.
With horizontal measurements alone, **Curves → Result details → Sound
Power (Estimated)** identifies missing vertical front coverage. Both
planes need support through ±90°. Enabling E90 alone cannot supply it.

For seven horizontal measurements from 0° to +90° in 15° steps, start
with the three assumptions off. With fresh preferences the plot shows
**On Axis**, **Listening Window (Partial)** and **Available-Angle Energy
Average**. Under **Curves**, optionally select **Available-Angle DI**,
**Horizontal Reflections (Partial)** or **Horizontal Reflections DI
(Partial)**. Inspect the latter's inputs in **Result details**. The
rear group uses +90° alone. No floor or ceiling is included. Complete
Early Reflections and the full window lack required directions. ERDI,
SPDI and PIR still need their complete inputs.

With all required reflection angles except 180°, **Early Reflections
(Partial Rear)** becomes selectable, as does **ERDI (Partial Rear)**
with the regular window. Both start hidden. More complete definitions
take precedence even when hidden. If coverage changes back, each entry
recovers its own choice. Display changes apply across designs, crossover
versions and restarts without editing the project or rerunning the solver.

To restore the new display defaults on an existing installation, check
**Available-Angle Energy Average** in Spinorama's **Curves** menu when
available and choose **Positive** separately in each Directivity header.
Earlier versions initially hid the average without saving that default.
An explicitly hidden Spinorama curve now stays hidden across projects
and restarts. Saved modes including **Both** are retained. No reset of
other preferences is required.

The [per-result report](../science/result-quality.md) shows coverage separately
for each input to an index. **Curves → Unavailable** gives a short
explanation for each missing result. During [live calculation](../development/architecture.md#spatial-integration-in-714-a)
a [compatible previous plot](../science/live-spatial.md#presentation-during-live-edits)
can stay visible with numerical inspection and result details suspended.
A small **Updating…** label appears on pending directional plots,
Spinorama and sonograms after 500 ms without another edit. Editing again
hides it immediately. Computation and rendering continue during input.
Current SPL, impedance, phase and eligible shared 0° remain inspectable.
Keep optional spatial coverage diagnostics in the curve menu and result details.

Open **Curves** in each Directivity plot. The **Direction** section marks
the active filter. Choose **Positive** (initial), **Negative** or **Both**.
The button tooltip also identifies the current choice. The 0° reference
and the shared 180° direction remain eligible in every mode when available.
Switching filters preserves individual selections, including a hidden 0°.
Show originals and available reflected counterparts by default. Support
measured negatives with symmetry off and interpolated directions without
automatically showing the full 5° grid. Keep gaps. Match colors at ±θ
and use solid positive and dashed negative curves in Both. Single sides
are solid. Inspect provenance by hovering over the Curves menu entries
and preserve dynamic highlighting across styles.

Restore each plane's mode from local settings across projects and restarts.
Display filters, visibility, styling, cursor and hover leave the project
and the full scientific dataset unchanged. Preserve provenance for
Spinorama, sonograms and the configurable workspace. Retain the 7.3-A.2
[context menu groups](../internal/ui-design-guidelines.md#planned-context-menu-consistency).

Impedance can display electrical phase. Keep this distinct from Acoustic
Phase. Filter Transfer with magnitude and optional filter phase is a
separate design requirement outside the current ten plot types.
The [sonogram cursor](../science/sonograms.md) reads frequency and direction from
the plot and evaluates the level from valid system data.

Select a type in any of the six positions. The menu includes separate **Horizontal Sonogram** and **Vertical
Sonogram** entries. Use **Sonogram Settings…** for palette, reference,
span, upper limit, angle range, interpolation and isobars. **Axis Settings…**
also accepts custom angular limits. **Spatial Calculation Settings…**
changes the global assumptions in every affected diagram.
The [layout options](diagram-layouts.md) provide eight
adjustable arrangements for one to six diagrams.
Changing layout or maximizing a panel must preserve existing results and
inspection settings. Global layout preferences must stay separate from
measurements and project files. Sonograms require directional coverage
and a valid reference for the selected level representation. The
[Spinorama plan](../internal/product-requirements.md#spinorama-and-spatial-results)
specifies the calculation order, coverage requirements and estimate labels.

### Group Delay

Select [Group Delay](../science/group-delay.md) for an independent linear time axis.
**Curves** starts with the system alone. Select each active filtered
driver directly or choose Show All. Result details lists coverage, time
references and sampling limitations. Use Axis Settings for explicit ms
limits, the wheel to translate and Shift + wheel or the scale buttons to change the upper limit.
Reset View restores −2 to 8 ms. Local ranges survive live edits. Use
the coherent system sum and follow the [delay validation plan](../science/spinorama.md#delay-validation).
Keep Acoustic Phase independent with its current wrap gaps. All six
slots support Group Delay. Reuse driver colors, Sum styling, per-curve
visibility, Measurement Cursor, Data Tips and hover highlighting.

### Data Tip positioning

All diagrams use the same [Data Tip placement](../internal/product-requirements.md#measurement-cursor-data-tip-positioning).
The previous collision score could favor a lower box when avoiding
markers. It still selects the horizontal position, including edge
switches. Vertical placement now uses the original nine-pixel spacing
above the pointer with containment at the top.

### Window placement

The first launch centers a desktop-sized window in the usable area.
On an accepted close the local settings retain normal geometry and the
maximized flag separately. Restoration uses logical coordinates on the
screen with greatest overlap. Missing displays or invalid bounds cause
recentering or clamping, subject to the minimum window size. Splitter
preferences are independent.

### Low Frequency Extension

Use this when windowing makes a woofer's measured bass unreliable.
Measure on axis in the intended cabinet, with phase and a consistent
timing reference. Import measured complex impedance as usual.

1. Select the assigned driver in Crossover. Check **Extend bass response**
   in **Component Properties**. It starts off. Only the checkbox is shown
   until you turn it on. Switching it off hides the controls and keeps
   the design and both frequencies for next time.
2. Choose **Enclosure Design**. All project designs are offered, including
   those using other drivers. A single matching chamber is preselected.
   For multiple matches or no match, choose explicitly. Without a design,
   use **Open in Enclosure** to [create one](enclosure.md). Until you
   choose a chamber the measured response is used.
3. Choose **Transition start** and **Transition end** in Hz where both
   responses are trustworthy. New settings start at 200 and 250 Hz when
   covered, approximately one third of an octave. Saved limits are kept.
   Below the start the prediction uses simulated bass. Above the end the
   measured response is unchanged.
   Within the band the software matches level and timing and blends smoothly.
4. Drag either vertical marker in **SPL**, enter a number or use
   the wheel in a focused field (1 Hz, Shift for 10 Hz). Keep the start
   below the end within 20–1000 Hz. When a single selected driver has a
   working extension, the blue section of the current sum marks its blend
   interval. It includes both measured and simulated data. Hiding the sum
   leaves it hidden. Deselect to hide all editing aids while keeping the
   extension active. Exports and printouts omit the aids.
5. **Open in Enclosure** goes to the linked chamber. Return to Crossover
   to see changes. Undo restores a drag as one edit. Version copies retain
   independent link settings but can refer to the same enclosure.
   Renaming a design preserves its link. An unavailable link is never
   silently replaced.

With the sum visible, compare two dashed **system sums** behind it.
Orange uses the selected driver's original measurement from half the
start frequency to the end. Green uses the aligned cabinet response
from the start to twice the end. At 200–250 Hz these ranges are
100–250 Hz and 200–500 Hz, limited to available data. Hover over a
line to identify it. Other drivers keep their current contributions.
The orange bass tail helps you judge the blend. It can include unreliable
measurements. The normal sum, including the blend, is what you export.

The cabinet simulation uses the selected design's drivers, quantity
and wiring. The symbol supplies the measured response and impedance.
A separate copy of the same driver can use the original design. Check
that the cabinet and recording are physically compatible. Within one
active crossover use a given chamber only once. If several active
symbols claim it, the affected paths stay measured to avoid counting
shared acoustic sources twice.

Choose a band with at least three actual samples. Sparse or noisy phase
can make timing sensitive to small changes. Widen the band manually only
where both responses remain reliable. If a link is unavailable,
the phase is incompatible or the overlap is insufficient, check the message
in Crossover. The affected path uses its original measurement where valid.
A link with a deleted target is inactive. Its saved reference and blend
range remain available for recovery. Restore the design with Undo or
select a replacement. The half-space model adds no finite-baffle
correction. Check the transition against a measurement on the actual
cabinet before relying on bass level or phase. Use **Save As**
to keep an older project readable by earlier versions.

The extension changes only the on-axis response and sum. Directional views
retain the measured axis. Electrical loading stays measured. Add any real
series components to the circuit yourself. Enclosure drive settings do not
carry over. Check the [method and limits](../science/low-frequency-extension.md)
before interpreting a change of cabinet.

### Spinorama index display

When both acoustic levels and directivity indices are visible, the left
scale shows acoustic levels. The dashed DI curves use the same distance
per dB. Their zero is 10% of the visible height above the bottom.
For lower and upper limits Lmin and Lmax, the display coordinate is
`Lmin + 0.10 × (Lmax − Lmin) + D` for index D in dB. With 60–110 dB
limits, −5, 0, 5, 10 and 15 dB appear at 60, 65, 70, 75 and 80.
Panning the level axis leaves DI at the same relative height. Changing
the span changes the distance per dB for both quantities. No response
tracking or second axis is involved. Extreme indices may still intersect
levels or leave the viewport. A narrow span R shows DI between −0.10 R
and +0.90 R. Clip the drawing and preserve the original values and gaps.

Select only indices in **Curves** for a full-height **DI (dB)** scale.
Its starting limits of −10 to +20 dB retain the established index
preference, leave room for negative values and provide a stable reference
across edits. Each instance remembers its own DI and level limits.
Adjust the visible scale with the wheel, header buttons or **Axis Settings**.
Reset affects the active vertical scale and frequency range. Re-enable
a level to restore its range. Hidden or withdrawn data alone do not
change modes. A pending menu offers visibility for the next result only.
A compatible previous picture remains uninspectable until publication.

### Shared navigation

**View → Diagram Axes** switches **Synchronize SPL Axes** and
**Synchronize Frequency Axes** independently. Both start on. In each
plot's context menu check **Link Frequency Axis** or **Link Level Axis**
to participate. These choices also start on. Turning off a global switch
pauses that link across Crossover and keeps individual checkmarks.

- Edit the two frequency limits in **Axis Settings…** for a logarithmic
  overview or detail. All ten types share the same bounds in Hz when
  linked. There is no separate wheel zoom or horizontal pan gesture on
  these plots. Data gaps and the limits of each recording remain intact.
- Move the acoustic range with the wheel. Shift + wheel, the existing
  Cmd/Ctrl + wheel and −/+ change just the upper bound. Each step is
  5 dB. The same lower and upper limits apply across compatible SPL,
  Directivity and acoustic or mixed Spinorama views.
- Absolute and relative levels use separate ranges. Measurement distances
  must agree, including whether they are known. Conflicting references
  disable level sharing. Empty panels can share a separate empty view.
  A DI-only selection hides the level action while preserving its setting.
  Returning to levels rejoins the current group. Phase, impedance and DI
  always keep their own vertical bounds.
- Unlinking retains the visible bounds. Relinking adopts the group's
  current interval. For example, put SPL in two positions, uncheck
  **Link Frequency Axis** on the second and set its range to 300–3500 Hz.
  The first can retain 20 Hz–20 kHz while both still share level changes.
- **Reset View** resets each linked interval for its group and each
  detached interval locally. The frequency default is 20 Hz–20 kHz.
  Absolute levels start and reset at 60–110 dB SPL, even when all
  samples lie outside the visible range. For relative levels the first
  fitted interval entirely outside the initial window can become the
  shared default. Detached relative directional views can return to
  local automatic fitting. Keep curve choices and link settings.
  **Reset Diagram Layout** restores only the current layout's proportions.
- Presentation settings stay local across restarts. On upgrade the first
  valid non-default linked interval on each axis in reading order seeds
  the group. The legacy level seed applies to the first compatible group.
  [Storage and validation](../development/architecture.md#crossover-axis-links) keep these
  choices separate from schema 3 and from scientific settings.

At equal frequency intervals, each group of full-width or half-width plots
shares labels that fit its narrowest visible member. This includes detached
copies at the same bounds. A full-width plot can show additional labels.
The Measurement Cursor still shares its frequency independently. Drivers
has separate navigation. See the [performance comparison](../internal/history/performance-axes.md).

Keep the [common logarithmic axis](../internal/product-requirements.md#frequency-axes-in-phase-73-a1)
and [synchronization rules](../internal/product-requirements.md#synchronization) for
future zoom and pan operations. Propagate each actual range change once,
avoiding recursive updates and redundant redraws. Invalidate only affected
rendering caches. Hidden, maximized, restored and replaced panels should
honor current links and retain independent ranges on unlinked axes.
Navigation must never start scientific calculations, alter data, components
or assumptions, change normalization or mark the project modified.

Test all four preference combinations, switching projects, restarting,
changing layouts and replacing panels. Start from different ranges.
Exercise scrolling, zooming, panning, −/+, manual limits, resets and
reversals at bounds. Verify identical linked limits, excluded axes,
stable tick alignment and gaps beyond measured coverage. Count updates,
paints, cache rebuilds and solver calls for changes and repeated identical
limits. Compare median and P95 navigation, cursor and hover times with
links on and off on dense plots in all layouts and at multiple scales.

## Phase 4.4 — deferred validation

A native comparison with VituixCAD using real loudspeaker measurements
and a self-built crossover showed agreement for the results reviewed
in that example. Independent, systematic numerical validation
remains intentionally deferred. No general conclusion about other
topologies or VituixCAD functionality follows from this observation.

A numerical comparison of AAEA with VituixCAD is also outstanding.
Test reduced angular resolution at fixed coverage, then reduced angular
coverage at fixed spacing. Include both reductions together. Match the
original data, references, weights, symmetry, interpolation policy and
frequency coordinates before comparing exported samples. The preliminary
visual match cannot establish numerical equivalence. This investigation
is deferred independently of the diagram work.

The LoudspeakerStudio and VituixCAD phase screenshots differed. Reproduce the actual crossover configuration,
check acoustic and time references, phase conventions and wrapping, then
compare numerical responses. The screenshots alone establish no
calculation error.

Compare LoudspeakerStudio and VituixCAD using identical measurement files,
circuits, loss values, drive, polarity, level and time settings. Record the
versions and frequency grids. Compare individual and combined level and phase
and complex impedance. Investigate differences in measurement references,
interpolation and simulation settings before attributing discrepancies to
either application. Compare against measurements of completed loudspeakers
where available. Obtain explicit permission from the rights holder before publishing any private
measurement data. Systematic comparison and physical validation remain open.

## When a direction is unavailable

Resolve conflicting equivalent angles and inconsistent recording
distances in [Drivers](measurement-import.md#check-the-recording-before-summing).
A missing sum can leave individual traces available. Confirm a restricted
band or repeated driver again if the direction changes from a raw label
such as 350° to −10°. Check a phase warning before trusting cancellations.
