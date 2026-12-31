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

The single-part comparison includes the existing nominal solve and two
fresh endpoint solves. All-part limit combinations accumulate pointwise
extrema over the nominal result and every vertex of the independent
interval box. At most 4,096 corners are allowed. A search over multiple
continuous parameters would need control of resonances and cancellation
across the entire box. Neither a finite sampling mesh nor a local
optimizer supplies that guarantee. There is no global worst-case claim.

## Estimated one-component sensitivity

At each sampled frequency the target is the maximum of
|20 log10(|P(t)| / |P(0)|)| for a single varied component. All other
parts stay nominal. The table then selects the greatest finite grid value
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
candidates at different frequencies. Only this stationary-point search
uses per-frequency component values. Endpoints and ±0.5 control points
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

One worker processes one trial at a time with at most one waiting
replacement. The UI cancels superseded work and checks the project and
nominal identities before publication. Continuous input defers all-part
work for 160 ms. A preview uses the first 24 samples. Display changes
can reuse the completed matrix. Draws and levels have a combined 128 MiB
allocation guard per experiment. Quantiles process 64 frequency columns
at a time. This guard excludes the solver, UI, temporary work buffers
and other program memory. Graphics export waits for final results.

## Verification

- [Independent circuits](../../tests/test_tolerance_reference.py) exercise
  series networks, a loaded bridge, complex summation, fixed losses,
  cancellation, interior resonance and invalidation of nominal inputs.
- [Sampling tests](../../tests/test_tolerance_statistics.py) check
  distributions, streams, pointwise intervals and individual full solves.
- [Interaction](../../tests/test_tolerance_workflow.py),
  [properties](../../tests/test_tolerance_properties.py) and
  [graphics](../../tests/test_tolerance_plot.py) cover edits, selection,
  replacement jobs, saved projects, crossed traces, gaps and export.
