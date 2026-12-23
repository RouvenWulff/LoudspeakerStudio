# Current balance across widely separated branch currents

**Native verification on Apple Silicon.** Inserting C5 and changing its
capacitance both worked in the original two-way project on a MacBook Air.
Subsequent checks covered the [error presentation](../development/error-presentation.md) on the same machine.

## Alpha 7 final current rounding

The [two-way regression](../../tests/test_two_way_return.py) uses 2.83 V RMS,
a low-pass path with a shunt RC and series capacitor, and a high-pass path
with a shunt LCR and a resistive pad. At 20 Hz with two 4 Ω loads the
smallest return current is 2.06531119 × 10⁻¹⁰ A and the largest is
0.36532478 A. After one correction the compensated sum of **returned**
currents on Intel macOS was 4.81067 × 10⁻¹⁷ A. The original limit was
3.07755 × 10⁻¹⁸ A. The 8 Ω version passed 20 Hz but failed at the next
regular sample. Component conversion, ordering and backend can affect
the last bits. The regression checks the solution, not a particular
floating-point failure sequence.

The [scaled matrix screen](network-solver.md#scaled-system-and-local-acceptance)
limits normwise backward error and checks the smallest singular value.
The componentwise matrix measure uses |Ax−b| divided entrywise by
|A||x|+|b| (see [LAPACK](https://netlib.org/lapack/lug/node81.html)).
At an incident-current equation the corresponding denominator is
Σ|I|. A small ratio there still permits losing a weak branch. A fixed
absolute current allowance would also depend on drive level. The
absolute and relative convergence checks used for nonlinear iteration
in [ngspice](https://mirrors.mit.edu/macports/distfiles/ngspice/ngspice-27-manual.pdf#page=40)
address a different question. Neither test replaces local KCL here.

Keep the initial solve and the existing compensated refinement below.
On the refined subset alone let I be the original complex current,
d the computed correction, J = fl(I+d) and t = (I+d)−J. Recover t with
TwoSum independently on each axis using the existing subtraction-tail
routine with operands I and −d. Under round-to-nearest and ordinary
finite arithmetic, t is the actual addition remainder, at most half a
local spacing per axis (see [Goldberg](https://docs.oracle.com/cd/E19957-01/806-3568/ncg_goldberg.html)
and the arithmetic references below). It is bounded by the rounding of
each individual update. It is never inferred from an observed KCL error.

For each node including the return, use signs s, the existing local bound B
(including the existing voltage-noise policy), and the smallest nonzero
returned magnitude m. First accept an ordinary passing KCL as before.
Only if that final comparison fails, require all three conditions

~~~text
R = B + Σ |t|
|Σ s J| ≤ R
|Σ s J + Σ s t| ≤ B
2 R < m
~~~

Both sums use compensated arithmetic. The first inequality is the triangle
bound on the displayed currents. The second tests the corrected currents
before the last addition rounded away their low parts. The third keeps
the disks of radius R around balance and around a missing contribution
disjoint. It preserves the rejection of the 1 Ω / 2⁶⁰ Ω parallel case.
No nonzero scale means no exception. The 4 Ω example gave 5.51162 × 10⁻¹⁷ A
of absolute tails and 5.73 × 10⁻³⁰ A of remaining imbalance. The public
complex128 values have **not** acquired that many significant digits.

The original guards on branch underflow, the original ZI equation, lost
voltage drops, source constraints, correction size, conditioning and both
matrix residuals still apply. The test only attributes the last rounding
step. It cannot certify arbitrary compensated errors in several branches,
subnormal arithmetic or an ill-resolved input. Reject unexplained errors.
No topology changes, added resistance, second correction or wider solve.

### Independent checks for Alpha 7

A separate 70-digit decimal series/parallel reduction rebuilt all RLC
values from nominal SI quantities and evaluated both ladders, without
matrix stamps, MNA or production impedance evaluation. It used the same
driver load samples. Eleven cases covered 2, 4, 6, 8 and 16 Ω pairs,
mixed loads, coil and capacitor losses, synthetic complex loads and
[Speakerbench L16RNX data](impedance-models.md) on either path. For each
of 958 frequencies use the original order and three seeded permutations
of nodes and loads. Maximum differences on this Intel macOS run follow.
Relative differences exclude exact zero. Absolute differences include it.

| Quantity | Absolute | Relative |
| --- | ---: | ---: |
| Node potential | 3.57e-14 V | 1.41e-12 |
| Branch current | 1.01e-14 A | 5.98e-12 |
| Input current | 1.01e-14 A | 2.19e-14 |
| Input impedance | 1.97e-13 Ω | 2.17e-14 |
| Driver transfer | 1.27e-14 | 1.41e-12 |

Worst magnitude and phase differences were below 5.18e-11 dB and
1.94e-10 degrees. The maximum absolute node imbalance on returned
currents was 1.07e-14 A or less. Maximum imbalance relative to total
incident magnitude was below 3e-12. These measurements do not establish
a general forward-error bound. The original private C5 archive was
unavailable here. Its earlier results below are historical.

In an additional fault injection run, 299 refined return samples across
five pairs of loads exceeded the initial smallest-current bound. All
passed the three tests above with independent real and imaginary sums.
Holding the genuine tails fixed, the validator rejected the removal,
addition of jI and imaginary bias of 10⁻⁷ |I| on
each of 17 individual currents, and both signs of a 4R source perturbation.
This covers 15,847 individual rejections. Errors below the permitted
local residual and correlated faults can evade a balance test.

## Original correction and scope

A valid two-way filter with a newly inserted series capacitor exposed a
historical failure at the common return. The wire split and electrical
connectivity were correct. The same saved network failed on five builds
back to a7eb48c. A separate synthetic example also failed at 20 Hz.
At 10 µF the scaled 10 × 10 matrix had full rank and condition number
6.615 at 20 Hz. The scaled linear residual passed. However, the residual
of the signed currents at ground was 1.2861 fA. A 41.61 nA branch set a
0.6200 fA limit while two other currents were of order 0.5 A. Compensated
summation correctly detected the imbalance. Rounding had already entered
through admittance stamps, scaling and the solve, especially the source
current. One failed sample invalidated the entire request.

The [solver policy](network-solver.md#reliability-policy) still applies.
No topology, input, tolerance, ground check, grid, API, cache key, project
format or dependency changes. The method is independent of Qt and uses
the original complex128 load impedances and source phasors supplied to
each MNA block. It cannot recover information lost in those inputs.

## Experiments and selection

We compared these approaches on the same initial failing samples. The
first two used 40-digit decimal complex residuals and updates with the
original equilibrated binary64 correction solve. The direct control
rebuilt admittances, stamps, row and column scales, pivoted elimination,
voltages, currents and input impedance from the original binary inputs
at 40 digits. A separate 70-digit series/parallel calculation provided
the reference. All KCL counts below use rounded complex128 outputs.

| Experiment | Remaining failures at 10 µF / 1 µF | Time in ms at 10 µF / 1 µF | Peak traced KiB at 10 µF / 1 µF |
|---|---:|---:|---:|
| Refinement of rounded stamps, one step | 8 / 133 | 17 / 65 | 153 / 378 |
| Same, three steps | 8 / 133 | 33 / 124 | 153 / 389 |
| Original branch equations, one step | 0 / 0 | 10 / 35 | 105 / 344 |
| Same, three steps | 0 / 0 | 18 / 68 | 108 / 355 |
| Direct decimal solve | 0 / 0 | 36 / 137 | 147 / 314 |
| Two separate binary64 paths, recombined | 22 / 155 | 18 / 18 | 4849 / 4852 |

These are single exploratory timings with separate tracemalloc runs,
excluding initial detection. The split control solved both whole grids
and checked recombination on the affected subset. The other candidates
processed only 47 or 179 rows. These prototype measurements describe
relative costs and Python-visible allocations, not process RSS or a
controlled performance ranking of the split and subset algorithms.

At 10 µF the maximum absolute corrections across the mixed voltage and
current vector for stamp refinement fell from 3.74e-15 through 1.74e-30
to 1.80e-38 in their respective SI units. The same eight failures remained.
Convergence on a rounded matrix did not establish branch accuracy.
Branch refinement fell from 3.79e-15 to 3.43e-30 and 5.49e-40. Its
first step already matched the independently rounded currents and
input impedance on the failed subset. The direct control reached the
same accuracy at higher cost. Additional decimal arithmetic in the
application would complicate packaging or introduce Python-level loops.

The two paths are independent given both fixed source and ground
potentials. Their shared source current and return still need a joint
check after recombination. A bridge between paths or a shared unknown
potential couples their equations. No new structural partition was
adopted. The existing partition at ground is retained.

## Production correction

Only finite failures of the existing current balance test enter the
correction. The initial validation collects the union of affected sample
indices across all nodes, including ground. No accepted sample is solved
again. Other failures remain fatal.

Let D be the reduced oriented incidence matrix of the loads, B the
source incidence matrix, Z the diagonal impedances, e the excitation,
v the node potentials, i the load currents and j the signed ideal source
currents. Compute a branch current defect g and one MNA correction.

```text
g = (Dᵀv − Z i) / Z                         (elementwise)
[ D Z⁻¹ Dᵀ  B ] [ δv ]   [ −D(i + g) − B j ]
[ Bᵀ        0 ] [ δj ] = [ e − Bᵀv          ]

v' = v + δv
j' = j + δj
i' = i + (g + (Dᵀδv) / Z)
```

The left side reuses the already screened scaled matrix, with the
same row and column conversions. NumPy's batched solve does not return
reusable factors. One additional factorization per affected sample
avoids retaining factors for every successful sample. No second SVD is
needed. The source current remains an independent unknown. No branch
is adjusted to close a sum.

[`_branch_residual.py`](../../src/loudspeakerstudio/simulation/_branch_residual.py)
recovers low parts of the potential differences and the four real
products in complex Z i. TwoSum and Dekker splitting with 2²⁷ + 1
for 53 significant bits retain information through cancellation.
The current and its defect enter the compensated node sum separately.
The final current update combines low parts before adding to the old
current. Recomputing load currents solely from rounded node potentials
failed at six samples in the 1 µF high-precision voltage control.

This is a compensated residual with a binary64 solve and update.
It does not promise full double-double precision. The underlying error
transformations assume ordinary round-to-nearest arithmetic without
overflow or destructive underflow. Extreme products and subnormals can
limit recovery. Nonfinite defects and failed physical checks are fatal.
No extended hardware precision or platform-specific code is required.

The step is limited to one. The correction equation must pass the
same scaled residual screen. Changes beyond √ε of the scaled solution
maximum or √ε of an individual source current are outside the scope
of roundoff repair. The final scaled solution is checked against the
original right-hand side. Branch drops are recomputed from **returned**
potentials. A lost drop cannot be rescued by returning an incompatible
nonzero current. The final complex128 values must pass the original
constitutive, excitation, range and all-node KCL checks, with the final rounding rule above in Alpha 7. Stagnation
or any remaining violation ends the request with a diagnostic mapped
back to the original batch index. No point is omitted or interpolated.

The design follows the residual and correction distinction in
[Carson and Higham, 2017](https://doi.org/10.1137/17M1122918) and
[Carson and Higham, 2018](https://doi.org/10.1137/17M1140819).
For arithmetic transformations see [Ogita, Rump and Oishi, 2005](https://ogilab.w.waseda.jp/ogita/math/doc/2005_OgRuOi.pdf).
The project-specific branch formulation, one-step limit and safeguards
are engineering decisions. The papers do not guarantee this KCL criterion.

## Representation limit

At 1 V, parallel 1 Ω and 2⁶⁰ Ω loads draw 1 A and 2⁻⁶⁰ A.
The nearest binary64 source current is −1 A. The remaining 2⁻⁶⁰ A
exceeds √ε × 2⁻⁶⁰ = 2⁻⁸⁶ A. Even allowing slight variations of both
large real currents within their physical accuracy, their sum near ±1 A
is a multiple of 2⁻⁵³ A. No such multiple can cancel the small term
to the required accuracy. No voltage noise exception applies. Additional
internal precision cannot fix this output lattice. The regression
requires rejection. The Alpha 7 disjoint-disk guard also rejects this case.

## Validation

- 93 historical configurations passed across the complete 958-point grid.
  The saved two-way network needed 179, 130, 91, 62, 47, 37, 11, 0 and 0
  corrections at 1, 2.2, 4.7, 8.2, 10, 12, 22, 47 and 100 µF respectively.
  The original, unmodified validator independently accepted the new
  returned arrays. All 557 corrected rows matched the 70-digit reference
  rounded to complex128 for all branch currents. All 8,065 previously
  accepted rows preserved every potential, drop and current byte for byte.
- Repeated the 958 individual solves, 32 node permutations and 32 fresh
  placements at four values each, 48 combined node and component order
  cases and six reconstructions of the historical synthetic crossover.
  Interactive insertion at two positions, explicit rewiring, removal,
  separate and combined paths, ideal and complex loads and save/reload
  are included. Three previously successful synthetic display fixtures
  preserved all 132 trace hashes and metadata.
- [Permanent tests](../../tests/test_branch_refinement.py) use analytical
  grid responses, rational bridge reduction, an independent exact mesh
  system for coupled three- and four-way filters, row selection, injected
  errors, cancellation and representability limits. The existing extreme
  cases, notches, impedance compensation and invalid circuits remain.
  No private data is needed.

| Quantity across nine values | Maximum absolute error | Maximum relative error |
|---|---:|---:|
| Potential | 5.23e-14 V | 1.77e-14 |
| Branch current | 8.07e-15 A | 2.89e-13 |
| Delivered source current | 8.07e-15 A | 3.83e-14 |
| Input impedance | 5.14e-13 Ω | 3.83e-14 |
| Driver transfer | 4.17e-15 | 1.78e-14 |
| Individual acoustic response | 1.07e-9 relative amplitude units | 1.08e-13 |
| Coherent sum | 1.07e-9 relative amplitude units | 2.40e-14 |
| Available spatial curves | 1.43e-13 dB | Use absolute dB differences |

Relative maxima exclude exact zeros. Absolute checks include ground.
The smallest nonzero branch magnitude was 4.16 nA. The acoustic check
used independently interpolated measured responses at seven horizontal
angles and the reference transfers. Spatial checks propagated independent
terminal voltages through the same downstream spatial algorithms with
horizontal reflection both off and on. They covered 126 available curves
and checked availability and provenance. This isolates electrical error,
without independently revalidating the spatial algorithms or claiming
missing angular coverage.

## Matched performance

macOS 15.3.2 ARM64, Python 3.13.18, NumPy 2.5.5, Qt Offscreen.
The baseline is the verified uncommitted snapshot. Inputs and environment
were shared. Each cell gives median / P95 / maximum in milliseconds after
warmup. The solver rows include validation and result creation with
resolved loads prepared outside the timer. The old 10 and 1 µF paths
ended in an error, whereas the new paths delivered a complete result.

| Case | Runs | Baseline | Corrected | Refined samples per action |
|---|---:|---|---|---:|
| Without extra capacitor | 60 | 14.15 / 14.44 / 14.46 | 14.01 / 14.27 / 15.29 | 0 |
| 100 µF | 60 | 16.21 / 16.51 / 16.69 | 16.12 / 16.43 / 16.88 | 0 |
| 10 µF | 60 | 16.30 / 16.69 / 17.55 | 17.45 / 18.74 / 47.26 | 47 |
| 1 µF | 60 | 16.29 / 17.17 / 41.00 | 18.48 / 18.92 / 31.00 | 179 |
| Three ways | 60 | 6.87 / 7.11 / 7.27 | 6.85 / 7.16 / 7.25 | 0 |
| Four ways | 60 | 8.59 / 8.89 / 9.71 | 8.57 / 8.80 / 8.93 | 0 |
| Unchanged refresh, 10 µF | 60 | 0.189 / 0.210 / 0.331 | 0.188 / 0.203 / 0.251 | 0 |
| Unchanged refresh, 1 µF | 60 | 0.188 / 0.199 / 0.201 | 0.191 / 0.203 / 0.229 | 0 |
| E-series wheel, 10 µF | 24 | 138.83 / 148.35 / 159.51 | 66.99 / 68.20 / 70.07 | 37–47 |
| Six rapid ticks, 10 µF | 20 | 759.19 / 788.32 / 801.19 | 204.59 / 207.65 / 218.12 | 252 |
| E-series wheel, 1 µF | 24 | 133.86 / 135.89 / 148.97 | 69.18 / 70.59 / 71.46 | 170–179 |
| Six rapid ticks, 1 µF | 20 | 745.89 / 779.64 / 828.17 | 213.29 / 217.64 / 255.24 | 1,047 |
| Four-way wheel | 20 | 56.95 / 57.70 / 57.77 | 53.44 / 57.73 / 57.97 | 0 |
| Version switch | 15 | 63.23 / 73.31 / 82.64 | 64.18 / 65.86 / 68.03 | Ordinary fixture |
| Project switch | 15 | 72.54 / 77.64 / 78.03 | 67.84 / 71.14 / 71.16 | Ordinary fixture |

Each refined point took one step. Six ticks mean six electrical requests.
No changed inputs were cached as unchanged. Peak traced allocations for
the 10 and 1 µF solves were 8.01 MB versus 8.03 MB previously. The
vectorized compensated calculation adds about 1.15 and 2.19 ms in
median wall time respectively, including successful result construction.
Individual maxima vary. No timing threshold is a scientific test.

Wheel timings include event delivery, synchronous refresh and draining
the latest live spatial publication. Switch tests held the spatial worker,
changed context and verified that the stale snapshot was cleared and the
new IDs matched. They include remaining worker time after release.
The old failure path and restored diagrams do different work. These
are offscreen latency observations, not native frame times.

Only Apple Silicon was exercised. Its longdouble and float64 both have
52 explicit mantissa bits. Repeat the full suite, precision and order
cases, rejected limits, spatial comparisons, timings and native wheel
checks on Intel macOS, Windows and Linux with their own BLAS/LAPACK
backends. The exact set of refined samples can vary by backend.

## Post-suite review

A separate 70-digit audit of 5,000 randomized complex branch equations
included 2,000 pairs of nearly equal potentials and independent magnitude
scales from 2⁻²⁵ to 2²⁵. The largest absolute defect error divided by
the original current magnitude was 8.51e-32. This checks cancellation
in the compensated arithmetic over ordinary ranges. It gives no general
bound for subnormals, extreme inputs or ill-conditioned networks.

A repeat with a timer around the correction itself isolated the cost
of the extra work. Across 120 measured calls after five warmups at
10 µF the median / P95 / maximum was 1.06 / 1.12 / 1.15 ms for the
correction and 17.48 / 17.82 / 18.62 ms overall. At 1 µF the same
statistics were 2.25 / 2.45 / 2.80 ms and 18.66 / 19.02 / 66.97 ms.
The occasional large overall maximum did not recur inside the measured
correction. Its precise cause remains undetermined.
