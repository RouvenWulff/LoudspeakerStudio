# Measurement references and checks

Use a common microphone position, excitation and timing reference for all
drivers on the intended baffle. Different driver positions on that same
baffle are expected. Keep the relative phase. No automatic time alignment,
distance correction or pressure rescaling is applied here.

## Recording and setup evidence

A single recording and its horizontal or vertical dataset can both state
a capture distance in metres. Conflicting values require review. The
[coherent sum](acoustic-summation.md) checks known distances, setup, baffle
dimensions, microphone axis and nonempty reference labels. Unknown entries
do not by themselves prevent ordinary crossover work. Matching labels cannot
establish calibration or prove that the recording setup really was shared.
Electrical results and valid individual responses can remain available
when the total is blocked.

A structured comment such as `* Level and timing reference: 1 m` explicitly
asserts that both pressure and timing already refer to the stated distance.
The pressure sum compares that distance without changing either recording.
Use this only if both assertions hold. SPL normalization alone does not
resolve propagation delay. The spatial planner applies the same check
to each original, both endpoints of an angular interpolation and the
inputs to a spatial average. A contradictory distance within one
recording and its parent dataset still blocks the sum.

A full turn identifies the same direction. For fractional angles the
integer remainder of the shortest round-trip decimal spelling avoids
subtraction error, so 349.9° and −10.1° match without any angular
tolerance. Integral angles use the exact binary integer remainder. Two
planes share only the front and rear axes in the workspace. The batch importer compares complete rows within the selected
plane, preserving separate raw files with identical samples and reference
evidence. Conflicting aliases require review. A file in the other plane
is retained separately. Drivers shows the raw angles. At a shared axis
one plane can supply missing phase if levels, frequencies and reference
evidence agree. A disputed direction stays unavailable even if a mirror
or interpolation could have filled the gap. A disputed front axis also
blocks normalization. Identical originals contribute once. As before,
automatic horizontal symmetry is conservative with duplicate labels.

The low-level `coherent_sum` call selects the exact recorded plane and
angle for source inspection. It rejects conflicting full-turn aliases
within that plane. It never substitutes another label or plane for a
missing original. Workspace plots use the physical directions instead.
Existing permissions for repeated drivers or reduced bands keep their
original direction. Review and confirm again when that label changes,
for example from 350° to −10°. No archived permission is expanded to
the new scope automatically.

## Phase and units

Export Hz, dB SPL or ohms, and phase in degrees. Unsupported structured
statements such as `* Phase in cycles`, `* SPL units: Pa` and
`* Frequency units: kilohertz` require a new export. The importer does
not infer units from arbitrary prose. A half turn is 180° or π radians.

New acoustic imports recognize the structured comments
`* Phase: wrapped`, `* Phase: unwrapped` and `* Phase: minimum`.
Contradictory winding declarations are rejected. Minimum phase alone
establishes neither propagation delay nor a common time origin.
The importer stores the interpretation with the original bytes. Opening
an older project does not parse archived comments again. A separate
recording declaration in the workspace still takes precedence.

For a fixed delay τ in seconds, phase in degrees is −360 f τ with f in Hz.
[Linear interpolation in Hz](acoustic-response.md) preserves this slope
when full turns are explicitly supplied. Principal phase loses the integer
turn count. The shortest arc requires less than 180° actual phase change
between adjacent knots, the [Itoh condition](https://phaidra.kug.ac.at/api/object/o%3A2521/download#page=41).
A half turn is ambiguous. A jump of at least 180° between principal
increments can signal a fold, as can multi-turn values with large steps.
The warning flags these observable cases. Hidden whole turns can remain
undetectable even on a smooth trace. Check the original resolution or
export an explicitly unwrapped measurement. No turns are invented.

For two 80 dB sources of equal delay and polarity the magnitude is twice
the individual magnitude, giving 80 + 20 log10(2) = 86.0206 dB. The
regression uses 24 and 48 points per octave and τ = 1/343.2 s. The
undeclared short-arc evaluation can lose 12.40 dB despite the identical
physical delay. A matching grid alone can hide a shared phase error.

## Electrical plausibility and parts

For RMS phasors and a load Z, mean absorbed power is
Re(V I*) = |I|² Re(Z). See [MIT, AC circuits](https://web.mit.edu/8.02t/www/TEALsim/visualizations/notes/modules/guide12.pdf).
Negative real impedance merits checking wiring, phase and calibration
for an expected passive load. The warning shows the span from first
to last affected sample. It uses Re(Z)/|Z| = cos(φ) and ignores a
numerical neighborhood of zero of width √ε on the negative side,
where ε is binary64 machine epsilon. This tolerance suppresses sign
noise near quadrature. It cannot quantify instrument uncertainty.
The electrical solver still uses the original complex load.

The parts list keeps its purchasing groups. An automatic empirical
[DCR estimate](coil-resistance.md) outside its validated interval marks
the affected designations, or the count if designations are hidden.
Check the actual winding before ordering. Manual values and estimates
inside the interval receive no extrapolation marker.
