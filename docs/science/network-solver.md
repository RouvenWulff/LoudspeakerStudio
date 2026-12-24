# Electrical network solver

The solver handles linear steady-state AC networks from the existing
[Circuit model](../development/architecture.md#electrical-circuits) in memory. The
[desktop workspace](../user-guide/simulation-workspace.md) uses the same solver.

The engineering target is accurate, responsive analysis of freely wired
passive loudspeaker crossovers with measured complex driver impedances.
General-purpose SPICE features, arbitrary-precision network solving and
universal solvability are outside this scope. Bounded precision checks
protect the float64 and complex128 calculation. Extreme regression cases
must produce reliable results or an explicit diagnostic.

## Public API

`solve_network(circuit, frequency_hz, driver_impedances=None)` in
`loudspeakerstudio.simulation` returns a `NetworkResult`. Supply a nonempty,
strictly increasing vector of finite positive float64 frequencies in Hz.
One point is sufficient. Inputs require no project, diagram or Qt runtime.

These rules apply to the entire supplied circuit. Before resolving loads
the [single-source desktop workspace](../development/architecture.md#simulation-workspace-integration)
projects an unfinished drawing onto the paths between source terminals.
This step is independent of branch values and leaves the solver's validation
and numerical acceptance criteria unchanged.

```python
from uuid import uuid4

from loudspeakerstudio.models import (
    ACVoltageSource,
    Circuit,
    CircuitNode,
    DriverElement,
    ImpedanceMeasurement,
)
from loudspeakerstudio.simulation import (
    ResolvedImpedance,
    common_frequency_coverage,
    interpolate_impedance,
    solve_network,
)

g, a = CircuitNode(), CircuitNode()
source = ACVoltageSource(
    reference="V1",
    positive_node_id=a.node_id,
    negative_node_id=g.node_id,
    voltage_rms_v=2,
)
load = DriverElement(
    reference="D1",
    driver_id=uuid4(),
    positive_node_id=a.node_id,
    negative_node_id=g.node_id,
)
net = Circuit(nodes=[g, a], components=[source, load], ground_node_id=g.node_id)
record = ImpedanceMeasurement([20, 20000], [8, 8], [0, 0])
coverage = common_frequency_coverage([record])
hz = coverage.grid()
response = ResolvedImpedance(hz, interpolate_impedance(record, hz))
result = solve_network(net, hz, {load.component_id: response})
assert result.branch_currents_a[load.component_id][0] == 0.25
assert result.source_currents_a[source.component_id][0] == -0.25
```

The example uses a synthetic constant response. The caller resolves the
assignment and retains the [coverage report and any interpolation errors](../development/architecture.md#coverage-and-explicit-reduction).
Each driver element needs exactly one response keyed by **component UUID**.
`ResolvedImpedance` snapshots its frequency and impedance arrays. Grid values
must match exactly after conversion. No second interpolation, selection,
extrapolation or nominal fallback occurs. The caller owns provenance and
must supply unsmoothed complex data with measured phase. An already resolved
vector alone cannot establish provenance.

`NetworkResult.frequency_hz` holds the input grid. The tuple
`driver_component_ids` identifies driver branches in ascending UUID order for
[single-input response analysis](electrical-response.md). The following
read-only mappings expose complex128 RMS vectors in frequency grid order. Immutable byte
snapshots separate the results from caller-owned arrays.

| Property | UUID key | Quantity |
| --- | --- | --- |
| `node_voltages_v` | Connected node or reference | Potential relative to ground, V |
| `branch_voltages_v` | Component | Positive potential minus negative potential, V |
| `branch_currents_a` | Component including source | Current entering the positive terminal, A |
| `source_currents_a` | Source | Same signed source current, A |

A delivering source can have a negative reference current. Ground is exactly
zero. Either source terminal may be away from ground. Driver orientation is
electrical and independent of acoustic polarity. The `diagnostics` tuple
retains the [assumed DCR and ESR](../development/architecture.md#complex-impedance-foundations)
reports once per applicable part.

## Inductor series resistance

Whether entered, [estimated](coil-resistance.md) or saved from a past reference,
the stored resistance enters `Z = R + j 2π f L` once. The solver neither
looks up parts nor infers physics from construction. The small-signal
model omits saturation, hysteresis, frequency-dependent core losses,
nonlinear distortion and temperature effects. A linked missing resistance
blocks the participating branch. Only an unspecified manual or legacy
loss permits the existing assumed-zero diagnostic. Inductance tolerance
uses the existing percentage and endpoint validation. Nominal solutions
do not propagate L or DCR tolerances. See [sources, checks and limits](../development/coil-references.md).

## Topology and equations

Use the positive-exponent convention exp(+jωt), RMS phasors and SI units.
A resistor, inductor, capacitor or driver contributes a branch admittance
Y = 1/Z in siemens. Analytical impedances are evaluated on the supplied
grid. Negative real parts are retained. For each branch define the column
d with +1 at its positive node and −1 at its negative node, omitting the
reference row. A shared node is an ideal connection. A finite impedance
across one node has zero voltage and current.

At each frequency assemble G as the sum of Y d dᵀ over loads. Collect source
columns in B. For each independent voltage source form e from its RMS
magnitude and phase in degrees using the same polar conversion as measurements.
Solve for non-reference potentials v and ideal source currents i.

```text
[ G   B ] [ v ]   [ 0 ]
[ Bᵀ  0 ] [ i ] = [ e ]
```

The first block enforces Kirchhoff's current law. The second enforces
the source voltage differences. Recover each passive current as Y dᵀv.
The same stamps cover series, parallel, shunt, bridged and multi-driver
circuits. See [TU Wien on modified nodal analysis](https://www.iue.tuwien.ac.at/phd/grasser/node10.html)
for introducing source currents and voltage constraints. The signs here
follow the terminal orientation defined above.

Unused node declarations have no electrical role. Every component requires
both terminals. A node with one connected terminal can be valid. A connected
passive network without a source has the homogeneous solution if nonsingular.
Only one reference node is used. All component nodes must reach it. A loop
of ideal voltage sources has either contradictory constraints or undetermined
circulating current, including a redundant zero-volt loop. Reject both.
A zero-volt source between distinct nodes is allowed when its current is
unique. The model has no zero-ohm resistor. Zero driver impedance, including
an interpolation zero, cannot establish an ideal short and is rejected.

## Reliability policy

### Independent electrical blocks

Remove the reference vertex for the connectivity partition after validating
the complete circuit. Each remaining connected component and its incident
ground branches form a separate MNA block. Ground has fixed potential, so
these blocks share no unknown or equation. Check KCL at their ground
terminals separately. Reassemble by original UUID. A block failure still
invalidates the entire request.

The original global voltage scale let an unloaded 10¹⁵ V source mask a
1 A imbalance in a separate 1 V divider sharing only ground. For 10⁻²⁰ Ω
and 1 Ω in series, both non-ground potentials round to 1 V in float64.
Their difference loses the voltage needed to recover the first current.
Reject this result with `current_balance` regardless of the other source.
An unloaded source attached to either divider node remains in the same
block. Its large potential previously defeated the block-level check.
The excitation cap below rejects both variants without inventing a drop.

### Admittance and current summation

With 1 V across 2⁻⁶⁰ Ω, 1 Ω and −2⁻⁶⁰ Ω in parallel, the unit conductance
can disappear between two large contributions. Ordinary accumulation
previously returned either 0 A or −1 A source current depending on order.
Summing the same way in the residual could hide the error.

Group contributions per matrix entry and compute a shared value for each
symmetric pair. Use compensated addition for signed sums of three or more
terms, including each node's reported currents. TwoSum recovers the rounding
remainder of each addition on both Cartesian axes. Add the accumulated
remainders back once. For k terms the rounding uncertainty in the correction
is estimated by 2kε times the sum of remainder magnitudes. Recompute both
axes with `math.fsum` when this could affect a stamp at relative precision
ε on either axis or change the initial KCL decision. Nonnegative envelope
sums are used only for scale estimates. Source currents remain direct MNA
unknowns.

Even an accurate sum cannot restore bits lost when computing reciprocals.
For a stamp S with E = Σ|Y|, cross-check when 8√ε E > |S|. This compares
an estimated 8ε E reciprocal error against a √ε relative target. Recompute
Σ conj(Z)/|Z|² with exact rational arithmetic on the stored components,
then round once. Reject disagreement exceeding √ε times the reference
magnitude, including any disagreement at exact zero. The sum of denominator
bit lengths is capped at 65,536 per check to bound the common denominator
and intermediate work. Unrepresentable reference values or exhausted limits
produce an explicit diagnostic. Frequent severe cancellation can cost more
than the ordinary vectorized path.

### Scaled system and local acceptance

Dense batched `numpy.linalg.solve` uses direct factorization. There is no
explicit inverse, least-squares fallback or regularization. Normalize
impedances by their largest absolute Cartesian component before taking
reciprocals. Alongside A, accumulate E, the entrywise sum of absolute
stamp contributions before cancellation. Divide rows by their maximum
E entry and then columns by the corresponding updated maximum. Apply row
scaling to the right-hand side and undo column scaling on the solution.
This limits the influence of unit choices and retains the scale of large
opposing contributions near resonance.

For the scaled system A x = b, use the following engineering screens.

- Let ε be float64 machine epsilon, n the number of unknowns and m the
  branch count. Use δ = 8(n + m)ε as a first-order rounding budget.
  A stamp can sum up to m terms and a dense solve accumulates errors
  over n elimination steps. The factor eight allows for the real
  operations of complex products and additions. It is a safety margin,
  not a rigorous pivot-growth bound.
- Reject zero scale, singular systems and unusable singular values.
  Require δ ‖E‖F / σ_min(A) ≤ √ε. The Frobenius norm bounds the spectral
  norm of an entrywise perturbation bounded by δ E, and the reciprocal
  smallest singular value measures worst-case solution amplification.
  The target reserves roughly half the float64 digits for scaled normwise
  accuracy. It also screens cancellation hidden in the assembled matrix.
- Independently require |(A x − b)ᵢ| ≤ δ (Σⱼ Eᵢⱼ ‖x‖∞ + |bᵢ|).
  This normwise check includes homogeneous rows. A small residual alone
  cannot establish reliable voltages.
- Check the returned current of each load by multiplying it by the original
  impedance and comparing with the terminal potential difference. Require
  |ZI − ΔV| ≤ √ε |ΔV|. Check each source drop against its own excitation
  with the same relative tolerance. For a zero-volt constraint use 8ε times
  the magnitude of the positive terminal potential.
- At each node, compare the compensated signed current sum with √ε times
  the smallest nonzero incident current magnitude. An all-zero set must
  balance exactly. This conservative comparison targets loss of even a
  small contribution between large opposing currents.
- Nominally unloaded branches can carry only subtraction noise. If the
  strict check fails, estimate a voltage uncertainty U of 8ε times the
  number of block nodes plus incident branches (counted together), times
  the smaller of the largest potential magnitude in that block and its
  smallest nonzero source magnitude. With no active source, U is zero.
  This conservative cap keeps a large unloaded source from granting a
  larger tolerance than the rounding budget of the weakest excitation.
  It can reject a solvable network with widely differing excitations.
  Divide U by the largest incident load |Z| to bound current uncertainty.
  If all currents are within this noise scale, allow that scale. Otherwise
  cap any extra allowance by √ε times the smallest remaining nonzero
  current after excluding load drops within U from **scale selection only**.
  Every current remains in the signed sum. No allowance is added at
  source-only nodes. No test changes a voltage, current or impedance.

A finite KCL violation triggers one [compensated refinement of the
original branch equations](current-balance.md) on the affected samples
only. The matrix and its scaling remain fixed. Current corrections
include the residual of each original impedance equation. Final drops
come from the returned node potentials. If the final binary64 current sum fails,
[check the actual last-addition tails](current-balance.md#alpha-7-final-current-rounding)
against the original bound and require missing branches to remain
distinguishable. All nodes including ground and all independent branch
and source checks remain mandatory. An unexplained failure rejects the
full request.

The distinction between residuals, conditioning and forward error follows
the [LAPACK Users' Guide on linear equation error bounds](https://netlib.org/lapack/lug/node81.html).
The thresholds above are project numerical choices. They can reject extreme
but solvable systems and cannot guarantee relative accuracy of individual
near-zero currents or differences between nearly equal node voltages.
The checks concern the supplied float64 and complex128 samples. They cannot
recover information lost before the solve or guarantee bitwise identity
between different factorizations.
Subnormal values have limited precision. Check the original data separately
for physical plausibility.

## Diagnostics and limits

Failure is atomic. No partial curve or replacement samples are returned.
Malformed arrays can raise `TypeError` or `ValueError` at input conversion.
The model already rejects unknown node references. `NetworkError` is a
`ValueError` with `code`, `component_ids`, `node_ids` and optional
`frequency_hz`. A system-wide numerical failure identifies the participating
network and one failing frequency. Validation order need not find the
earliest failing frequency. A backend failure reproducible only in a batch
identifies its starting frequency.

| Examples | Meaning |
| --- | --- |
| `missing_ground`, `empty_network`, `open_terminal`, `floating_network` | Incomplete or disconnected network |
| `shorted_source`, `source_loop` | Inconsistent or non-unique source constraints |
| `unassigned_driver`, `missing_impedance`, `unexpected_impedance`, `incompatible_grid` | Assignment or resolution mismatch |
| `zero_driver_impedance`, `invalid_impedance` | Unsupported zero or invalid sample |
| `sum_range`, `admittance_precision` | Summation or exact reference outside numerical limits |
| `reactance_range`, `admittance_range`, `stamp_overflow`, `current_underflow` | Numerical representation failure |
| `singular`, `ill_conditioned`, `residual`, `current_balance`, `constitutive`, `source_constraint` | Unreliable system or failed physical check |

The grid cap is 1,000,000 points. At most 512 branches and 128 unknowns
bound stamping and cubic dense factorization work. At most 4,000,000
complex output samples (nodes plus twice the branches, multiplied by grid
length) limit one output copy to 64 MB. Immutable snapshots, inputs and
working arrays require additional memory. A batch has at most 1,024
frequencies and 262,144 complex matrix entries (4 MiB per matrix).
These limits target small crossovers. They are computational limits only.

## Verification and performance

[Reference tests](../../tests/test_network.py) include closed-form filters,
Thévenin bridge voltages, an independent complex mesh-current system,
floating sources, multiple loads, lossless resonance, ill-conditioning,
underflow and injected incorrect solutions. Crossover examples include a
three-way filter with synthetic complex driver samples and an incomplete
midrange connection, series and shunt notch circuits, a series resonator
with unloaded Q of 100 and an RC Zobel network across an inductive load.

On macOS 15.3.2 ARM64, Python 3.13.18, NumPy 2.5.5, the median per
`solve_network` call over seven groups of ten after one warm-up was measured
on the default 958-point grid. Timing includes validation and snapshots.
The circuit and resolved synthetic 8 Ω loads were prepared before timing.

| Network | Branches including 2.83 V source | Original measurement | Before correction | After correction |
| --- | ---: | ---: | ---: | ---: |
| Two-way, mirrored series/shunt LC sections (1 mH, 10 µF) | 7 | 5.22 ms | 5.18 ms | 5.46 ms |
| Same plus third load, 0.2 mH series, 30 µF shunt and 12 Ω / 7 Ω bridges | 12 | 6.70 ms | 6.77 ms | 7.58 ms |

The paired rerun showed approximately 5% and 12% additional time,
respectively. After the additional source-magnitude cap, the same
benchmarks measured 5.46 ms and 7.60 ms. These timings are local observations. No Intel, Windows or Linux solver
benchmark has been established.
