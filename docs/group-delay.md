# Group Delay

## Reading a delay plot

Choose **Group Delay** from any Crossover diagram title in any
[layout](diagram-layouts.md). The initial trace is the on-axis system delay.
Use **Curves** to toggle the system or an electrically filtered driver
directly. **Show All** includes drivers. **Result details…** explains
timing assumptions, gaps and reduced reliability. A selected path can
recover when valid input returns. Only conventional delay is available
in the initial external Alpha.

Use the shared logarithmic frequency axis, link controls, synchronized
Measurement Cursor and Axis Settings. Each linear time axis starts at
−2 to 8 ms to include negative values and the broad system variation
seen in two-way systems. Expand it for larger bass delays or
zoom to e.g. −0.05 to 0.05 ms for small differences. The wheel translates,
Shift + wheel and the scale buttons change the upper bound. Steps follow
the 1, 2, 5 sequence at about one tenth of the span. Reset View restores
the default range. Edits preserve the chosen range. The horizontal
zero line is a visual reference only.

A heavier neutral stroke identifies the system. Drivers retain their
SPL colors. Isolate overlapping responses with Curves. Hover highlights
a trace and identifies it after about 550 ms when several are visible.
Cursor Data Tips take priority. They identify frequency and source,
with up to five significant digits for time in ms. Over a gap the
frequency alone can remain.
Readings use scientific samples and the existing finite-neighbor
inspection rule, independent of screen paths.

## Transfer functions and timing

Use the existing [individual acoustic response](acoustic-response.md)
and [coherent sum](acoustic-summation.md) at the reference axis, 0°.
For each active path the pressure includes the actual complex electrical
transfer, excitation and level conventions, polarity and configured
time adjustment. Respect upstream coverage, calibration and timing
groups. Assumed references remain assumptions. No propagation, microphone
or measurement delay is automatically removed. An unsupported target
distance still blocks the calculation upstream. No extra conversion
from distance to time is inferred here.

For H = A exp(jφ), f in Hz, ω = 2πf, phase in radians, all delays in seconds,

    τg = −dφ/dω = −Im(H′/H)

Convert to milliseconds only for presentation. For the system H is the
final complex pressure sum. Its interference changes both magnitude
and phase. Averaging driver delays or summing separately reconstructed
drivers would lose that reference. A constant gain or polarity reversal
of a complete response leaves its delay unchanged. Reversing one driver
can change the system. For exp(−jωT), τg = T.
A negative derivative result is retained. It can reflect a time reference
or local interference and alone establishes no signal arrival time.
A numerical result cannot confirm the validity of the measurement
window, reference time, calibration or sampling resolution.

## Differentiation and phase ambiguity

Use local principal phase differences. This avoids accumulating absolute
turn counts across the sweep. For steps h₋ and h₊ in Hz and adjacent
increments δ₋ and δ₊ in radians, the negative derivative of the unique
local quadratic is

    τg[i] = −(h₊ δ₋ / h₋ + h₋ δ₊ / h₊) / (2π (h₋ + h₊)).

It is exact for quadratic phase in frequency up to rounding. It uses
actual Hz intervals even on a logarithmic grid. No derivative at either
end or through an invalid neighbor. Factor out an exactly known common
time adjustment before finding local increments and add it back in
seconds. For a single path with explicitly unwrapped recorded phase,
separate that phase by the existing linear-Hz alignment and restore
its full differences. Electrical phase and multi-path interference
still have to be resolved on the final grid.

[Smith on numerical delay](https://www.dsprelated.com/freebooks/filters/Numerical_Computation_Group_Delay.html)
describes the logarithmic derivative. [Fornberg (1988)](https://people.sc.fsu.edu/~jburkardt/m_src/differ_arbitrary/fornberg.pdf)
gives the arbitrary-grid finite-difference framework. A direct complex
difference divided by H is vulnerable to curvature, small denominators
and rotation over a step. On a 958-point audio sweep of a double 1 kHz
pole with 0.6 ms delay the peak interior errors were 1.851 µs for that
method, 0.00712 µs for a five-point quadratic least-squares fit and
0.00210 µs for the three-point phase derivative. On 121 points the
complex and phase errors rose to 101.9 and 0.133 µs.

[Phase unwrapping](https://numpy.org/doc/stable/reference/generated/numpy.unwrap.html)
selects a branch under an assumption. Samples every Δf cannot distinguish
T from T + k/Δf on integer multiples of Δf. No method here resolves
unseen full turns. Use denser measurements or independently established
unwrapped phase. Check original wrapped intervals as well as the final
grid. Treat residual rotations above 90° cautiously, exclude 162° and
above and stop at a suspected fold (adjacent principal increments differ
by more than 270°) until a separate band. These engineering guards reserve
a margin to 180° and catch typical folding sweeps. They cannot detect
every alias. The source notes retain the shortest-arc assumption.

## Coverage and reliability

Conventional delay has its own support and reduced-reliability mask.
Only the phase, frequency, level, timing and simulation evidence below
and the rotation checks above affect it. No reconstruction status enters
the diagram. Result details lists up to six intervals per category and
reports additional counts.

- Use finite, increasing positive frequencies with distinguishable log
  coordinates. Never interpolate across explicit invalid bins. An isolated
  step more than eight times both neighboring widths is treated as a gap
  on either input grid. Missing intervals can be indistinguishable from
  intentional sparse sampling. Flag original steps coarser than 1/12
  octave even after interpolation. These are engineering heuristics.
- A zero has undefined phase and no finite log magnitude. The application
  also excludes values at or below √ε times the larger of the response
  peak and strongest contributing magnitude at that frequency. For
  float64 this relative guard reserves roughly half the significand
  against cancellation or a very weak response. It can discard legitimate
  very deep stopbands. It is independent of acoustic noise and calibration.
  No floor is substituted. For comparison see [SciPy's singularity
  discussion](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.group_delay.html).
- Missing phase or timing precludes the affected delay. A suspect
  recorded rotation affects the coherent sum. Other valid driver paths
  can survive independently. Use active paths only and respect upstream
  refusals, coverage reductions and electrical failures.

## Minimum-phase estimate

The following calculations remain available for independent scientific
tests only. The diagram does not request these references. For the same
path, time origin and Hz grid, the research definitions are

    τm = −dφmin(|H|)/dω
    τe = τg − τm

Excess uses the intersection of valid samples and the union of cautions
there. Pure delay T gives τm = 0 and τe = T. Propagation, measurement
timing, all-pass networks, crossovers and interference can all contribute
to excess. A large value alone diagnoses no particular fault. A filtered
driver's magnitude alone may support a reference. Multiple magnitudes
alone cannot establish the coherent magnitude. A single active driver
can supply the system magnitude independently of its phase.

The continuous gain–phase relation assumes a real, causal minimum-phase
reference with suitable asymptotic behavior. The full axis is missing.
A finite, gated magnitude cannot identify a unique full-band reference.
See the [Seron, Braslavsky and Goodwin, Theorem 2.3.4](https://www.eng.newcastle.edu.au/~jhb519/book/FLFC.pdf#page=54)
and [Bechhoefer on zeros and all-pass factors](https://arxiv.org/abs/1107.0071).

The cited theorem uses a positive DC gain. Our finite-tail reference
has a positive magnitude limit. A true zero at DC, as in the high-pass
test, is approached through a limiting reference and checked separately
against its analytic delay. Use the log-frequency slope form of the Hilbert relation. For x = ln f,
a = ln |H| and K(t) = ln coth(|t|/2) / π,

    φmin(x) = ∫ a′(u) K(u − x) du
    T(d) = ∫[d,∞) K(t) dt = [Li₂(exp(−d)) − Li₂(−exp(−d))] / π.

The sign gives negative phase for a low-pass. Expand the log as twice
the sum of odd powers of exp(−t) divided by their orders and integrate
term by term to obtain T. A cell of constant slope has weight
T(d) − T(d + Δx), including the integrable singularity at zero.
Use SciPy's Spence function with arguments 1 ∓ exp(−d). The method
does not sample an infinite point or require an invented DC bin.

For each contiguous positive band separately, interpolate log amplitude
linearly to 4N equal log intervals, capped at 65,536. Convolve the slopes
with the symmetric cell weights by real FFT. Pad to the next power of
two covering at least 3n − 1 samples for n intervals. This implements
linear convolution. Padding supplies no missing acoustical evidence.
Interpolate continuous radians back to the original log coordinates,
then differentiate on the original Hz grid. The grid cap and finite
sampling can miss very narrow features, particularly on clustered
irregular grids. No claim of arbitrary-resolution recovery.

For each end use the secant over the nearest half octave or half the
band, whichever is smaller. Continue that slope for 16 octaves and hold
the magnitude constant farther out. Add the integrated tails analytically
as slope times T(d) − T(d + 16 ln 2). Only phase is estimated. No tail
is added to the measured data, level diagram or simulation grid. This
regular continuation approximates a terminal power law and suppresses
the abrupt slope change of a flat extension at the boundary. It can
be very wrong when an endpoint is a resonance, a noise floor or part
of a measurement window. The continuation length is computational,
without any assertion that a transducer follows it for 16 octaves.

A plausible alternative holds both tails flat immediately. Retain its
phase for a sensitivity comparison. Mark the first and last octave of
each band and bins where |ω(τm − τflat)| > 0.02 as reduced. This is a
dimensionless local phase-slope change per log frequency interval.
It is a screening heuristic without a statistical confidence level. Both continuations can miss the same out-of-band behavior.

The [real cepstrum approach](https://www.dsprelated.com/freebooks/sasp/Minimum_Phase_Filter_Design.html)
uses a real even log spectrum on an equally spaced linear grid. Keep
the zero and Nyquist quefrencies, double positive interior coefficients
and zero their negative counterparts. Our pilot used constant extensions
through DC and up to four times the highest frequency. The periodic
Hilbert transform and this causal cepstrum construction need explicit
boundary and resolution choices. For a 1 Hz to 1 MHz double pole the
cepstral peak interior delay error fell from 125.64 to 11.79 to 0.489 µs
at 4,096, 65,536 and 1,048,576 FFT points. On 20 Hz to 20 kHz it
plateaued near 10.82 µs. Increasing FFT length cannot correct a tail
model. The log integral resolves bass economically without introducing
a physical sampling rate or a periodic Nyquist seam.

## Boundary experiments

Numerical convergence answers how well the algorithm solves the chosen
extension. Physical validity depends on evidence for that extension.
Reproduce these controls without a project using the default
20 Hz to 20 kHz grid from `simulation.frequency.frequency_grid` and
`simulation.minimum_phase`. Each connected band needs at least three
positive samples. Separate integration loses the influence of other
bands. A short band may lie entirely within the boundary mask.
Only the research code uses this mask.

1. For H = (z / (1 + z))² with z = j f / 1000, compare τm with the
   analytic delay in [Validation](#validation). Between 100 Hz and
   5 kHz the peak error is about 0.214 µs, yet 351 samples are flagged.
   The production frequency grid has exact octave steps and a final
   endpoint. The table below uses geometrically spaced endpoints.
2. For the opposite case, take unity gain in the measured band. Both
   continuations yield zero. Add a triangular gain in dB outside it,
   rising from 0 dB at 5 Hz to 12 dB at 10 Hz and falling to 0 dB
   at 20 Hz, linear in log frequency. With b = 12 ln(10)/(20 ln(2))
   its exact delay contribution above 20 Hz is
   b [2K(ln(f/10)) − K(ln(f/5)) − K(ln(f/20))] / (2πf).
   At the knot nearest 100 Hz it gives about −105 µs. The peak absolute
   discrepancy outside the flagged region is about 829 µs. Agreement
   between two guesses provides no upper error bound.
3. Starting from flat tails, add the lower and upper slope terms
   separately and differentiate each. Compare the absolute value of
   their signed sum with the sum of absolute contributions. Opposite
   signs can cancel at an interior frequency. Changing both boundaries
   together hides that sensitivity. The latter sum is also conditional
   on the chosen slopes. Neither measure establishes uncertainty.
4. Move the band edge across a resonant peak in a fixed response. Compare the endpoint secant with slopes fitted over
   several spans and repeat with a wider valid recording. A local
   upslope before a peak can reverse immediately outside the band.
   A robust fit could reduce sensitivity to a single noisy endpoint
   but could suppress genuine features. Compare against known full-band
   responses before adopting one. See [Mateljan on loudspeaker estimation](https://artalabs.hr/papers/minphase-ica89.pdf).

Evaluate sensitivity criteria and tail estimators independently. Separate
the display range from trustworthy scientific bandwidth. A future study
should test additional valid measured samples outside the plot before
cropping, subject to phase, calibration, gating and noise evidence. Design
measurement validity metadata before relying on such extensions. Verify
how future Enclosure low-frequency modeling could join measured data
without double-counting or treating a model as a recording.

Independently reconstructing drivers can remove real relative timing
and change interference even when all individual magnitudes match.
Evaluate acoustic centers, delay origins, crossover sums and consistent
directional treatment before enabling [Phase Source](architecture.md#future-phase-source).
These investigations, analysis controls and manual tail choices remain
deferred without a release deadline.

### Noise, smoothing and gates

No input or delay smoothing is enabled. The local polynomial interpolates
three knots without noise regularization. Slope integration and finite
resampling are part of reconstruction. Display smoothing, visibility
and drawing optimizations never change these inputs. A future smoothing
control must specify the quantity, bandwidth, edge treatment and effect
on real peaks before adoption.

A seeded simulation on a 958-point 20 Hz to 20 kHz double high-pass
gave 110.88 µs RMS delay error from 0.1° RMS phase noise and 48.36 µs
RMS change in minimum delay from 0.01 dB RMS magnitude perturbations
over 100 Hz to 5 kHz. Gaussian filtering of just the perturbations with
σ = 1 or 3 grid samples reduced these pairs to 47.33 / 26.11 and
10.57 / 8.72 µs respectively. This controlled noise experiment does
not measure distortion of real features. Finer grids can amplify noise.

A rectangular gate before a second tap (relative amplitude 0.8, 0.3 ms)
changes the two-tap transfer into unity. The RMS changes in group and
minimum delay were 230.72 and 228.93 µs on that interior. Real windowing
also limits trustworthy low-frequency resolution. No inverse window,
gate metadata or reliable bass cutoff is inferred. Check the original
window, reference origin and noise before interpreting fine structure.
See [Room EQ Wizard on group delay and windows](https://www.roomeqwizard.com/help/help/html/graph_groupdelay.html).

## Validation

Criteria recorded before the final production evaluation cover smooth
1 kHz prototypes in the interior, 100 Hz to 5 kHz. Require affine phase
and the independent excess-phase check within 1 ns. For dense sampling
around 96 points/octave allow 0.1 µs per smooth second-order section for
phase differentiation and 0.1 µs per pole for broad-band reconstruction.
These bounds allow for curvature and the preliminary 0.0021 and 0.0134 µs
errors. Use 2 µs for the controlled finite audio-band prototype. No
such bound is applied to arbitrary recordings. Existing numerical
tolerances are unchanged.

Maximum absolute errors in µs against the independent derivative
2 / (2π 1000 (1 + (f/1000)²)) for repeated real poles. Each pair is
low-pass / high-pass. The last row uses 132 Hz to 5 kHz.

| Sweep | Samples | Group | Minimum | Flat alternative |
| --- | ---: | --- | --- | --- |
| 1 Hz to 1 MHz | 1915 | 0.00210 / 0.00210 | 0.00186 / 0.00186 | 0.203 / 20.265 |
| 20 Hz to 20 kHz | 958 | 0.00210 / 0.00210 | 0.209 / 0.215 | 10.339 / 410.608 |
| 20 Hz to 20 kHz | 121 | 0.133 / 0.133 | 0.139 / 0.145 | 10.278 / 410.141 |
| 120 Hz to 6.5 kHz | 480 | 0.00279 / 0.00279 | 31.566 / 31.587 | 40.727 / 2274.420 |

For the wide-band double pole the reconstructed phase error was at
most 2.45 × 10⁻⁶ rad in the interior. On the 958-point sweep it reached
0.000882 rad. The narrower band's error reached 0.0257 rad. Sparse
sampling can accidentally cancel some reconstruction bias.

With the pilot four-octave continuation, 1×, 4× and 8× internal
resolution produced 0.01512, 0.01332 and 0.01324 µs broad-band low-pass
errors. The small final change motivated 4×. Four octaves failed the
high-pass criteria. At 4, 10 and 16 octaves the broad-band double
high-pass error was 1.265, 0.0184 and 0.00186 µs. The 958-point case
gave 25.514, 0.604 and 0.215 µs. Extending the numerical integration
achieved convergence without relaxing the acceptance limits.

Regression tests include real and complex poles, right-half-plane
zeros, cascaded all-pass sections and pure delay. Independently
differentiate the unwrapped argument of H exp(−jφmin) to check excess.
Analytical passive two-, three- and four-way branch transfers verify
the final complex sum separately. Compare the minimum reference with
reconstruction of the analytical total magnitude. Other cases include
polarity, timing, inactive paths, cancellation, gaps, ambiguous rotations
and insufficient density. No private inputs are in the test fixtures.

## Ownership and performance

The default workspace requests no delay data. Each visible instance
keeps local choices by position, diagram type and component UUID. Driver
renames retain selection. New IDs start hidden. The system key spans
projects. Existing GROUP selections retain their original meaning. A
system key alone means deliberately hidden. With only deferred curves
selected, the system becomes visible. Unsupported choices are ignored
in memory until the user next changes visibility. Time range and frequency
link preferences remain independent. Project schema 3 is unchanged.

The active panels share the inputs from the current on-axis publication. Derive
seconds once per requested path and share the displayed ms arrays across
instances. Replace results synchronously on publication change. Invalid
circuits withdraw old curves and inspection data immediately. Retiring
the last panel releases the shared results. No delay-specific worker or
reconstruction cache is needed. Tests cover six displays, rapid edits,
error recovery, settings and release. A separate process checked that
opening, editing and inspecting diagrams left the research module unloaded.

### Measurement protocol

Apple Silicon macOS, Python 3.13.18, Qt Offscreen, 1440 × 900, 1×.
Compare the archived three-quantity implementation with the simplified
one on identical conventional selections in a synthetic passive two-way
project. Two runs in opposite order, two warm-ups per operation. Times
include event processing and waiting for pending results. Each cell gives
the earlier and current mean of run medians in ms. Edit uses 12 single
wheel changes, burst uses 12 groups of six, cursor uses 36 moves. Memory
is the mean of two macOS process footprint samples after the edit loops
in MiB. It includes Qt and allocations from preceding layouts.

| Layout | Edit | Burst | Cursor | Footprint |
| --- | ---: | ---: | ---: | ---: |
| Standard | 57.4 / 57.9 | 135.6 / 139.9 | 1.27 / 1.22 | 140 / 145 |
| System | 56.7 / 54.7 | 139.4 / 133.7 | 1.21 / 1.13 | 142 / 138 |
| System and both drivers | 60.0 / 57.6 | 142.8 / 146.2 | 1.20 / 1.11 | 139 / 138 |
| Six system plots | 45.1 / 45.5 | 123.5 / 121.3 | 1.17 / 1.23 | 162 / 146 |
| Two delays and both sonograms | 68.9 / 64.5 | 158.2 / 145.1 | 1.28 / 1.13 | 161 / 150 |

With the two driver curves enabled, 36 highlight moves yielded about
0.30 ms in both versions. Switching SPL and delay took 7.86 / 7.44 ms
(12 switches). Across layouts, current version changes took 45–71 ms
and project reopens 55–75 ms (eight each). Reset, close and scheduled
deletion together took 18–23 ms on average by layout. The initial
standard burst slowdown reversed on the repeat. Small differences in
painting, memory and edits varied between runs. There was no consistent
large slowdown attributable to conventional delay. These are local
observations, without native compositor or hardware input latency.

## Native acceptance

The product owner accepted the final conventional Group Delay implementation
on an Apple Silicon MacBook Air running macOS. This completes Phase 7.3.1.
The following checklist remains a guide for future regression reviews.

Check both themes, standard and enlarged text, minimum window size and
physical Retina scaling. Test titles, flat Curves actions and keyboard
access, overlapping traces, narrow signed ranges, wheel and trackpad,
synchronized frequency, independent time views, cursor, Data Tips,
highlight and dwell. Verify missing phase and gaps, rapid edits alongside
sonograms, electrical failure and recovery, project and version changes,
restart, layout reset and closure. Confirm measurement references.

Testing on Intel macOS, Windows and Linux and the
[Phase 4.4 comparison](simulation-workspace.md#phase-44--deferred-validation)
with matched references, gates and settings remain open. The external
research archive preserves earlier source, methods, reproducibility
instructions, timings, evidence and checksums outside the repository.
