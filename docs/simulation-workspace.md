# Crossover results and development validation

The normal application starts with a grounded source and no driver load.
Ordinary placement leaves terminals open. New driver symbols use the
[assignment workflow](schematic-editor.md#assign-a-driver).
With one source the workspace solves the paths that can carry current
between its terminals. Connectivity comes from node identities. Neither
a dangling wire nor an open component pin closes a path. Unconnected
parts, floating groups and loops attached at only one node stay in the
drawing and file. **Active paths only** identifies a result that excludes
inactive components. Amber rings continue to describe local open ends.

Only participating drivers require assignments, measured complex loads
and recordings. Only these drivers contribute curves or constrain frequency
and angular coverage. Wiring a driver into a path activates the checks
immediately. A balanced bridge remains part of the calculation even at
zero current. Invalid drive, missing ground, a shorted source, missing
active loads and numerical failures still prevent a valid solve. The
workspace clears affected curves on failure.

Confirmed changes to R, L, C, DCR, ESR, drive, driver assignment or
polarity refresh the active results. Each wheel event applies all whole
steps in one update. No partial input enters the calculation. An invalid
network clears unavailable curves and displays the existing diagnostic.
An unspecified loss retains its assumed-zero diagnostic. Explicit zero
has the same nominal impedance without that assumption. Tolerance-only
changes retain the nominal electrical arrays and acoustic results.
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

The fixed grid has three rows with equal column widths.

| Left | Right |
| --- | --- |
| SPL | Acoustic Phase |
| Impedance | Power & DI |
| Horizontal Directivity | Vertical Directivity |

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
   line highlights 0° when measured in that plane. Use the color samples
   and signed labels in **Curves** to toggle individual angles or choose
   **Show All**. All **Curves** menus allow the last visible curve to be
   unchecked individually. Each panel keeps its own visibility.
   Missing recordings, phase conflicts or insufficient range are identified
   per angle in the menu. Valid directions remain visible. No direction
   is mirrored or extrapolated. Measurements and supported frequency
   intervals may differ between planes. The workspace generates no spatial
   averages. **Power & DI** remains a placeholder. The standalone
   [Spinorama calculations](spinorama.md) have no live connection yet.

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
See the [phase and voltage rules](acoustic-response.md).

No reference dialog or compatibility approval is required after import
or replacement. Existing declarations and legacy confirmation membership
round-trip with the [project](project-format.md). Automatic assumptions
never add a confirmation. Manual calibration, voltage and phase format
controls remain deferred. Import **Advanced settings** apply to parsing.

Only when applicable, use SPL **Curves** for the reference axis or the
angle-specific options under a directivity **Curves** menu to authorize a reduced frequency range or confirm that repeated
uses of one project driver represent distinct physical radiators. These
decisions change the project and apply to the specific version, effective
circuit, recordings, direction and loads. Curve visibility and angle
navigation remain display choices.

## Inspecting a curve

The shared [diagram controls](measurement-import.md#diagram-controls)
apply to both Drivers plots and all five implemented Crossover plots.
Scroll to pan vertically. Cmd + wheel on macOS or Ctrl + wheel on
Windows/Linux adjusts the upper limit, as do the header buttons.
Use 5 dB for SPL and both directivity plots, 5 Ω for impedance and
45° for Acoustic Phase. The wrapped phase view stays within ±180°.
Reduce its upper limit before panning. SPL and both directivity plots
permit −150 to +150 dB. Impedance magnitude permits 0 to 150 Ω. A step
cannot collapse the range or cross either boundary. Reversing the wheel
works immediately. **Axis Settings…** rejects invalid ranges without
applying partial edits. Directivity initially fits available directions
within the display limits. Values beyond them remain in the results.
Use secondary click, the Menu key or Shift + F10 on a focused plot for
axis settings, reset and inspection.

Move within five logical pixels of a visible trace to emphasize the entire
curve without enabling **Measurement Cursor**. Move away to clear it.
This also works on the secondary phase axis. With the cursor enabled,
the emphasized curve follows the Data Tip's selection even beyond that
distance. Only the active diagram emphasizes a trace.

**Measurement Cursor** links frequency in Hz within each workspace,
even across different axis ranges and grids. Move over an
acoustic curve to select it by level. The impedance plot retains that
selection or prefers Sum or 0° and then the first available curve.
Only the hovered diagram shows a [Data Tip](ui-design-guidelines.md#diagram-inspection).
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
Logarithmic axis tick labels keep their abbreviated format.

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
The preference defaults to off and applies to both workspaces across restarts.
Neither inspection tool changes the axis limits. **Outside view** means
samples are available outside the chosen bounds. **No data** indicates absent
results. Undefined phase, infinite impedance and −∞ level leave gaps in lines.
An all-silent response remains −∞ dB. No magnitude floor is applied.

## Planned Phase 7 presentation

Phase 7.1.4-A exposes an [explicit application request](live-spatial.md)
without changing desktop calculations. A later UI will add [Spatial Calculation Settings](product-requirements.md#spatial-settings-and-directivity-in-phase-714)
within easy reach of crossover editing. **Assume horizontal symmetry**
and **Assume vertical symmetry** start off independently. Explain that
missing angles may use the opposite response in the same plane, with
original measurements always taking priority. Recalculate affected live
and spatial results on change without repeated confirmation. All three
scientific settings belong to the active crossover version and are copied
on duplication. Review schema compatibility and migration before storage
changes. View preferences remain independent of project edits.

**Estimate rear radiation** will also start off independently. Explain
its restriction to suitable conventional front radiators. Identify both
[E90 curves](rear-energy.md) as estimates and let users select
**Available-Angle Energy Average** independently of Sound Power.

Use the [per-result report](result-quality.md) for contextual diagnostics
and optional details. Phase 7.4 will [remove redundant status messages](product-requirements.md#simulation-diagnostics-in-phase-74).
Keep ordinary, estimated and unavailable curves distinct
and preserve gaps at undefined samples. Present each index's input
coverages separately. Follow the [live calculation boundary](architecture.md#spatial-integration-in-714-a)
when refreshing the active circuit. The visible diagrams do not request these
results yet.

Each Directivity header will filter its own **Curves** selection by
**Positive**, **Negative** or **Both**. Switching preserves selections,
including the initially visible neutral 0° eligible in every mode.
Show originals and available reflected counterparts by default. Support
measured negatives with symmetry off and interpolated directions without
automatically showing the full 5° grid. Keep gaps. Match colors at ±θ
and use solid positive and dashed negative curves in Both. Single sides
may be solid. Identify provenance separately in labels or Data Tips
and preserve dynamic highlighting across styles.

Restore each plane's mode from local settings across projects and restarts.
Display filters, visibility, styling, cursor and hover leave the project
and the full scientific dataset unchanged. Preserve provenance for
Spinorama, sonograms and the configurable workspace. Phase 7.4 will
accommodate these controls alongside **Curves** and coordinate
[context menu groups](ui-design-guidelines.md#planned-context-menu-consistency).

Phase 7 calls for optional electrical impedance phase on Impedance and
electrical transfer magnitude with optional filter phase on Filter Transfer.
Distinguish both from Acoustic Phase in labels, axes and controls. Future
two-dimensional sonograms need cursor coordinates for frequency and
direction, with level read from valid coverage.

The current six-panel arrangement remains fixed. The [approved diagram
options](product-requirements.md#diagram-configuration) will let users
choose one, two, four or six diagrams and the type in each position.
Changing layout or maximizing a panel must preserve existing results and
inspection settings. Global layout preferences must stay separate from
measurements and project files. Spinorama will occupy the current Power & DI
position after live integration. Future sonograms require directional coverage
and a valid reference for the selected level representation. The
[Spinorama plan](product-requirements.md#spinorama-and-spatial-results)
specifies the calculation order, coverage requirements and estimate labels.

### Group Delay in Phase 7.3.1

Offer a selectable millisecond view for system Group Delay, supported
individual drivers and separately selectable Excess Group Delay. Use
the coherent system sum and follow the [delay validation plan](spinorama.md#delay-validation-in-phase-731).
Keep Acoustic Phase independent with its current wrap gaps. The default
layout stays at six diagrams. Reuse driver colors, Sum styling, per-curve
visibility, Measurement Cursor, Data Tips and hover highlighting.

### Data Tip positioning

The next suitable UI package will investigate the [Data Tip vertical
position change](product-requirements.md#measurement-cursor-data-tip-positioning)
alongside window geometry. Horizontal positioning remains unchanged.

### Shared navigation in Phase 7.4

Reuse shared view state and transformations for the [common logarithmic
axis](product-requirements.md#frequency-axes-in-phase-74) and two independent
[global preferences](product-requirements.md#synchronization). **Synchronize
SPL Axes** starts on and shares both visible bounds among compatible
acoustic level views. **Synchronize Frequency Axes** shares frequency
zoom, pan and manual limits. Review its default in 7.4. Keep cursor
inspection independent. Preserve data gaps, normalization and coverage.

Coordinate frequency labels across visible diagrams with equivalent
ranges using their narrowest actual plot width, even when navigation
is unlinked. Preserve independent ranges in different views.

Propagate each actual range change once, avoiding recursive updates and
redundant redraws. Invalidate only affected rendering caches. Hidden,
maximized, restored and replaced panels should honor current links and
retain independent ranges on unlinked axes. Navigation must never start
scientific calculations, alter data, components or assumptions, or mark
the project modified.

Test all four preference combinations, switching projects, restarting,
changing layouts and replacing panels. Start from different ranges.
Exercise scrolling, zooming, panning, −/+, manual limits, resets and
reversals at bounds. Verify identical linked limits, excluded axes,
stable tick alignment and gaps beyond measured coverage. Count updates,
paints, cache rebuilds and solver calls for changes and repeated identical
limits. Compare median and P95 navigation, cursor and hover times with
links on and off on dense plots in all layouts and at multiple scales.

## Phase 4.4 — deferred validation

The project owner reports that the results reviewed so far in a native
comparison with VituixCAD agreed, using real loudspeaker measurements
and a self-built crossover. This encouraging practical evidence covers
only the reviewed example. Independent, systematic numerical validation
remains intentionally deferred. No general conclusion about other
topologies or VituixCAD functionality follows from this observation.

The owner observed a difference between the LoudspeakerStudio and
VituixCAD phase screenshots. Reproduce the actual crossover configuration,
check acoustic and time references, phase conventions and wrapping, then
compare numerical responses. The screenshots alone establish no
calculation error.

Compare LoudspeakerStudio and VituixCAD using identical measurement files,
circuits, loss values, drive, polarity, level and time settings. Record the
versions and frequency grids. Compare individual and combined level and phase
and complex impedance. Investigate differences in measurement references,
interpolation and simulation settings before attributing discrepancies to
either application. Compare against measurements of completed loudspeakers
where available. Obtain explicit owner approval before publishing any private
measurement data. Systematic comparison and physical validation remain open.
