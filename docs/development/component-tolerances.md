# Passive crossover tolerance calculations

See the [operating guide](../user-guide/component-tolerances.md). This
feature analyzes the current coherent reference-axis pressure sum on
the nominal calculation grid. It does not extrapolate beyond that grid,
infer manufacturer statistics or alter project values.

## Ownership and model

A snapshot of the effective driven network and the current nominal
acoustic result defines a trial. The application rejects a mismatched
nominal solution, including a changed driver gain with identical wiring.
Each trial reuses the frequency grid, interpolated complex driver loads
and prepared recordings, including an applicable bass splice. It recomputes
the electrical network, driver transfer functions and coherent complex sum
with the same gains, polarity, timing and reference checks. The simulation
layer has no Qt dependency.

For a nominal principal value x and fractional tolerance h = percent / 100,
a normalized offset t in [−1, 1] gives x(1 + ht). Endpoint arithmetic uses
the exact ratios of the supplied binary floating-point inputs before final
rounding. The existing series losses are fixed. Trial inductors use their
stored resistance and detach the automatic catalog link in the trial only.
The project, nominal cache and measurements remain unchanged. The solver
rejects invalid impedances and unresolved networks.

Selected Component uses the existing nominal solve and caches the two
endpoint responses by component ID. These traces identify component
limits. An interior SPL extremum can lie outside both traces. The
one-component influence plot also uses the
general solver. Both retain the original nominal cache. No angular sweep,
impedance plot, sonogram or other unrelated result is requested for a
tolerance trial.

## Pressure-only batches

For series/parallel networks, [compile the topology](../../src/loudspeakerstudio/simulation/passive_sweep.py)
once per snapshot. Remove the ideal source and reduce two-terminal
subnetworks in series or parallel. Each edge stores its impedance Z and
complex pressure P for a unit source-relative transfer at its terminals.
For each driver obtain P with the existing prepared recording and
acoustic filter at unity voltage transfer, including drive calibration,
time, gain and polarity. This remains defined at a zero of the nominal
electrical response. Passive edges have no acoustic contribution.

For oriented edges a and b let sₐ and sᵦ be the signs aligning their
transfer directions to the merged terminals. Kirchhoff's voltage and
current laws give the following identities.

| Connection | Impedance | Pressure per unit transfer |
| --- | --- | --- |
| Series | Zₐ + Zᵦ | (sₐ Pₐ Zₐ + sᵦ Pᵦ Zᵦ) / (Zₐ + Zᵦ) |
| Parallel | Zₐ Zᵦ / (Zₐ + Zᵦ) | sₐ Pₐ + sᵦ Pᵦ |

The final edge is oriented relative to the source. These identities
apply at every frequency for every trial. They avoid constructing a
project, solving for unrelated quantities and redoing acoustic preparation
for each sample. A numerical eligibility check compares the complex
nominal pressure to the full solver at a relative tolerance of 2 × 10⁻¹²
and zero absolute tolerance.

Bridges without such a reduction, extreme scales, very wide tolerance
intervals and circuits above 64 components use the general checked solver.
A floating-point failure or substantial cancellation in an intermediate
sum causes batch subdivision and ultimately a general solve for the
affected trajectory. The cancellation trigger compares the sum's complex
one-norm with 2 × 10⁻⁵ times the first operand's one-norm. This is a
dispatch heuristic, not a bound on error. Physical endpoints are rounded
consistently in both solvers. Very near 100% tolerance the lower half of
the interval is evaluated from its lower endpoint to avoid subtracting
almost equal numbers.

## Estimated Worst Case

For each frequency seek the minimum and maximum of the coherent sum's
magnitude over the Cartesian product of continuous component intervals.
The logarithm preserves their order for positive pressure magnitudes.
[The search](../../src/loudspeakerstudio/simulation/extrema.py) retains
both levels and complete normalized component vectors as witnesses.

1. Include the nominal circuit. Enumerate all corners up to 4,096 for
   reduced networks or 64 for general solves. Above the applicable
   budget, use that many deterministic vertex proposals including both
   opposite uniform corners. The previous all-corners method remains
   available internally for small reference comparisons.
2. Add both endpoints of each individual axis and independent randomized
   strata per coordinate. The interior design uses seed 81471 and
   min(budget, max(32, 16 n)) points for n components. Retain the best
   interior or axis and vertex proposals in each direction per frequency.
3. Include the realizing vectors of empirical minima and maxima of
   completed Monte Carlo samples for the current snapshot. These
   observations enter the objective and supply additional starting points
   if available before optimization. Later completed samples can improve
   the stored estimates pointwise without restarting the search. Each
   improvement replaces both the level and the entire realizing vector.
   Search order can therefore affect the estimate. A certified limit
   would require reporting an exceedance as an error. No plot operation
   adjusts the numerical bounds.
4. Refine several paths in parallel per frequency. Use the best vertex,
   best interior or axis point, nominal and available sample witnesses.
   Also start from the opposite vertex optimum in multi-part circuits.
   Hold other coordinates at their current joint values. For each new
   coordinate evaluate −1, 0, +1 and the interior stationary proposals
   derived below. Accept an update only from a new circuit evaluation
   that improves the requested objective. Reverse traversal order between
   sweeps. Retain the best feasible values across every path.
5. Stop after an unchanged sweep or six sweeps, with one sweep for a
   single component. Progress reflects a work budget. Neither condition
   certifies convergence. The search rejects more than 32,768 frequencies
   or 512,000 component-frequency pairs to bound working arrays.

This approach uses the exact single-coordinate structure to find interior
resonances without a dense multidimensional grid. It cannot rule out a
better solution in another region or along a joint direction. A certified
method would require validated enclosures, rounding control and global
subdivision, including near singularities and cancellations. For comparison,
[analog circuit sizing with affine arithmetic](https://websrv.cecs.uci.edu/~papers/compendium94-03/papers/2002/iccad02/pdffiles/07c_1.pdf)
uses formal enclosures and branch-and-bound. This implementation supplies
feasible numerical estimates only. It makes no claim between grid points.

## Estimated one-component influence

At each sampled frequency the target is the maximum of
|20 log10(|P(t)| / |P(0)|)| for a single varied component. All other
parts stay nominal. The plot legend reports the greatest finite grid value
and its frequency. No division by the tolerance is applied.

At a fixed frequency, only one passive branch changes. In a linear nodal
system its admittance contributes a rank-one term y vvᵀ. The determinant
and Cramer numerators are affine in y because a term containing two
columns proportional to v vanishes. With fixed loss the branch impedance
is affine in t for R and L, or a ratio of affine terms for C. Taking the
reciprocal and composing the ratios preserves that form. The driver
contributions have a common denominator and their complex linear sum
therefore has the form P(t) = (a t + b)/(c t + d) where the circuit solves
are defined.

Let l, m, r be the complex pressures at −1, 0, +1 divided by their largest
magnitude at the frequency. Solving the three interpolation equations in
homogeneous coordinates gives the following coefficients up to a common
factor.

```text
d = r − l
c = (m − r) + (m − l)
b = m d
a = m c + 2 (r − m)(m − l)
```

Write |P|² as (A t² + 2 B t + C)/(D t² + 2 E t + F) with A = |a|²,
B = Re(a conj(b)), C = |b|² and the analogous D, E, F for c, d.
The derivative numerator divided by two is

```text
(A E − B D) t² + (A F − C D) t + (B F − C E).
```

The implementation scales the coefficients and pairs the larger-magnitude
quadratic numerator with the root product to reduce cancellation. It
also handles a linear derivative. Interior proposals are checked by fresh
network solves, with a vector of branch impedances to test different
candidates at different frequencies. Only the extrema searches use per-frequency component values. Endpoints and ±0.5 control points
are always evaluated. A flat or ill-conditioned fit, a nearly repeated
root or finite grid spacing can limit the estimate.

There is no dB floor. Undefined differences and exact pressure nulls
produce gaps. Three strictly ordered samples on the same real or imaginary
axis with opposite endpoint signs also identify an interior null. A
linear fractional map takes the real line to a line or circle. Three
distinct collinear values imply a line and the ordering excludes an
intervening pole. For other orientations the root search can leave a
small residual at an exact null. Ratios consuming at least half the
float64 significand (absolute change ≥ −10 log10(machine epsilon) dB)
raise a precision warning without clipping the estimate. This warning is
a heuristic, not an error bound.

## Sampling and scheduling

The default seed is 1729. Each participating component has a separate
NumPy Generator with PCG64 initialized from [seed, component UUID as an
integer]. Keep identifiers, seed, distribution and numerical environment
fixed for repeatability. Component ordering, nominal changes and display
choices do not reseed a stream. A new sample changes the seed. Local
QSettings stores the experiment per project and crossover version. No
result matrices or new schema fields enter project files.

Uniform draws cover [−1, 1). The [truncated normal model](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.truncnorm.html)
uses a standard normal conditioned on |z| ≤ 3, with t = z / 3.
Rejection sampling discards out-of-range values. A single draw per
component and trial determines the full sweep. Central intervals use
[linear sample quantiles](https://numpy.org/doc/stable/reference/generated/numpy.quantile.html)
of levels in dB independently per frequency. The order-statistic index
is (N − 1) p with linear interpolation between adjacent observations.
Interpolation involving undefined levels may leave gaps. Min/Max uses
the observed sample alone.

One worker runs one task at a time with at most one waiting replacement.
Compatible work finishes first. Each publication checks the current
snapshot and schedules only the tasks still missing. A preview never
enters the result cache. The batch limit is 48 trials, reduced by grid
and circuit size with a 16 MiB scratch estimate.

The cache holds one project/version and nominal acoustic result. The
nominal solver tracks the active circuit, measurements, settings and grid
but ignores tolerance metadata. Compare the effective passive tolerances
separately. Changing a positive tolerance invalidates the joint results,
their witnesses and the ranking, while other parts' endpoint results
remain valid. Zero and unspecified both exclude a part from joint trials.
Hiding an overlay preserves completed data. Count, seed and distribution
identify the one retained sample matrix. Coverage changes only the
displayed summary. The estimate retains earlier improvements across draws.

Continuous input defers joint work for 160 ms when no
selected endpoint needs immediate calculation. A preview uses the first 24 samples. Display changes
can reuse the completed matrix. Draws and levels have a combined 128 MiB
allocation guard per experiment. Quantiles process 64 frequency columns
at a time. This guard excludes the solver, UI, temporary work buffers
and other program memory. Graphics export waits for final results.

## Selection and graphics

The [controller](../../src/loudspeakerstudio/ui/tolerance_results.py)
tracks the single schematic selection separately from chart focus.
Selected Component follows the former. Curve and legend clicks resolve
to the same component ID. Clearing focus leaves the endpoint request
intact. Repeated selection notifications and late worker results cannot
reinstate a dismissed highlight. The next explicit symbol click can.

The [shared picker](../../src/loudspeakerstudio/ui/curve_highlight.py)
measures distances to visible segments in logical viewport pixels.
Hover paints a temporary stroke above the cached plot. Only persistent
focus controls the shading, legend emphasis and global peak. A zoom
that excludes the peak never substitutes a local maximum. PNG and PDF
use the [chart snapshot](../../src/loudspeakerstudio/ui/export_chart.py)
without the cursor or hover overlay. See the [interaction regressions](../../tests/test_tolerance_hover.py)
and [export checks](../../tests/test_tolerance_focus.py).

## Verification

- [Joint reference cases](../../tests/test_worst_reference.py) include a
  10 Ω / 10 Ω divider, fixed losses, a moving series resonance, a rejection
  notch, a coherently opposed pair with delay, a dense grid comparison,
  feasible witness replay and the upper tolerance limit. The unloaded
  divider has ratio R₂ / (R₁ + R₂). Joint ±10% gives 0.45 to 0.55,
  or −6.935749724 to −5.192746210 dB. Equal scaling always gives 0.5,
  or −6.020599913 dB.
- [Independent circuits](../../tests/test_tolerance_reference.py) exercise
  series networks, a loaded bridge, complex summation, fixed losses,
  cancellation, interior resonance and invalidation of nominal inputs.
- [Sampling tests](../../tests/test_tolerance_statistics.py) check
  distributions, streams, pointwise intervals and individual full solves.
- [Cache tests](../../tests/test_tolerance_cache.py) count searches and
  draws, replay improved extrema and exercise both activation orders.
  [Invalidation tests](../../tests/test_tolerance_invalidation.py) compare
  with fresh simulations and force late worker results.
- [Interaction](../../tests/test_tolerance_workflow.py),
  [properties](../../tests/test_tolerance_properties.py) and
  [graphics](../../tests/test_tolerance_plot.py) cover edits, selection,
  replacement jobs, saved projects, crossed traces, gaps and export.
