# Crossover results and development validation

The normal application starts with a grounded source and no driver load.
Ordinary placement leaves terminals open. Driver elements start unassigned.
Placing a part can therefore invalidate a previously complete simulation.
Graphical moves, rotation and redundant junction cleanup preserve results
when the circuit stays identical. [Direct attachment and wiring](schematic-editor.md),
insertion, deletion and disconnected movement refresh results when the
electrical inputs change. A free wire end adds no artificial load. Open
terminals and incomplete circuits retain the existing diagnostics. Movement
mode, selection and previews never enter the calculation. Driver assignment
in the desktop remains pending.

A completed wire with two free ends can have a node used only by the
drawing. The workspace ignores those declarations when comparing
simulation inputs and confirmation scopes. It reuses the computed
electrical arrays and acoustic results, updating the electrical response's
circuit snapshot for later consistency checks. Actual input changes still
invoke the solver on the full validated circuit. Floating wire geometry
cannot supply missing component connections or suppress diagnostics.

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

## Using measurements

1. In **Drivers**, select Woofer, then Tweeter. For each, use the usual
   [import review](measurement-import.md) to load actual impedance with phase
   and acoustic recordings with the correct plane and angles. No recordings
   are supplied. Do not infer voltage, calibration or timing from file names.
2. In **Crossover → References…**, confirm once that the current project
   recordings have compatible excitation, amplitude and time references.
   Check the microphone geometry and common time origin first. For unspecified
   phase formats, this includes confirming less than 180° of phase change
   between neighboring samples. If unsure, leave the box unchecked and
   obtain measurements with adequate frequency resolution. Confirmation
   cannot supply missing phase or resolve a half-turn tie.
3. Use the SPL header to switch measured directions and **Curves** to identify
   or hide individual responses and the heavier total. H and V stay separate.
   Hiding curves never changes the sum. **Show Phase** enables the dashed
   overlay on either active plot. Electrical results can remain available
   without a complete acoustic response.

No voltage or calibration entry is needed for ordinary FRD and ZMA files.
**dB rel.** uses imported levels with filter gain and project adjustments.
Changing source voltage alone does not raise these levels. This is not a
prediction of absolute SPL at that voltage. Different known measurement
voltages on unscaled curves and mixed absolute and relative scales block
summation. Distinct radiators sharing a driver assignment and range reduction
still need separate authorization where applicable.

### Recording metadata and confirmations

Manual configuration of calibration, measurement voltage and phase
representation is deferred. The simulation API retains support for known
metadata. Only calibrated recordings with known RMS voltage qualify for
absolute pressure scaling. See the [phase and voltage rules](acoustic-response.md).
The import dialog's **Advanced settings** still control parsing and column
selection. They do not establish calibration or compatible references.

A project confirmation follows the current recordings across angles and
versions. New or replaced recordings and changed declarations require a new
confirmation before those recordings participate in a sum. Other unchanged
directions remain usable. No recurring prompts are shown.

Changing declarations or confirmations marks the project modified.
The desktop saves them with the [project](project-format.md) and restores
applicable decisions on open. Source files and imported samples stay
unchanged. Saving reuses the current result. Opening recalculates it.
The global extrema preference remains separate.

## Inspecting a curve

Use secondary click or focus a plot and press Shift + F10. The shared
[diagram controls](measurement-import.md#diagram-controls) apply to Drivers
and Crossover. **Measurement Cursor** links frequency in Hz within one
workspace, even across different axis ranges and grids. Move over an
acoustic curve to select it by level. The impedance plot retains that
selection or prefers Total or 0° and then the first available curve.
The floating panel identifies simulated values with Sim. Read phase
only when enabled and defined. A dashed line can indicate frequency
even where no sample or valid interpolation exists.

Cursor and extrema readouts use one decimal place for Hz and two for
acoustic levels and impedance magnitude. Phase retains four significant
digits. Regional settings determine grouping and decimal separators.
Only displayed text is rounded.
Logarithmic axis tick labels keep their abbreviated format.

The hovered plot snaps within about half a logical pixel to the nearest
sample frequency. Both plots evaluate that same frequency. Use original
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

The current six-panel arrangement remains fixed. The [approved diagram
options](product-requirements.md#diagram-configuration) will let users
choose one, two, four or six diagrams and the type in each position.
Changing layout or maximizing a panel must preserve existing results and
inspection settings. Global layout preferences must stay separate from
measurements and project files. The current angular grids are empty
views. Future sonograms require actual directional data and a valid
reference for the selected level representation.

## Phase 4.4 — deferred validation

This comparison is still required. Project persistence and schematic editor
development may proceed before it is complete.

Compare LoudspeakerStudio and VituixCAD using identical measurement files,
circuits, loss values, drive, polarity, level and time settings. Record the
versions and frequency grids. Compare individual and combined level and phase
and complex impedance. Investigate differences in measurement references,
interpolation and simulation settings before attributing discrepancies to
either application. Compare against measurements of completed loudspeakers
where available. Obtain explicit owner approval before publishing any private
measurement data. Neither external comparison nor physical validation has
been completed.
