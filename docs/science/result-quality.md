# Spatial result quality and provenance

The optional inspection step is read-only. The
[quality module](../../src/loudspeakerstudio/simulation/quality.py) consumes
completed calculation objects. It never solves a circuit, generates an
angle, interpolates a spectrum or recomputes a curve. Its reports contain
no Qt, session or file-format objects. The [live spatial request](live-spatial.md)
uses these reports per frequency range. In Spinorama open
**Curves → Result details** and select a result or reflection group.
The report presents availability, frequency range, non-finite samples,
actual origins and assumptions, supporting and missing directions,
dependencies and diagnostics. Derived indices show the input reports
for their own frequency bands. Supported weight describes coverage.
E90-v1 remains experimental. A preference being enabled says nothing
about whether the model was applied.

The unavailable entries and result details use the same evidence.
For E90 they distinguish a disabled option, regular power already
available, partial rear support, a missing plane and incomplete front
support. A shared forward direction alone cannot establish either
plane's off-axis coverage. With horizontal data only, the details identify
missing vertical front coverage and the need for support through ±90°
in both planes. Conflicting recordings or incompatible references are
reported when identified by the calculation. No substitute curve is drawn.

## Inspecting a result

```python
from loudspeakerstudio.simulation.energy import analyze_sweep, RearEstimation
from loudspeakerstudio.simulation.angular import Symmetry
from loudspeakerstudio.simulation.quality import assess

snapshot = analyze_sweep(
    originals,  # one system dataset with a single shared forward axis
    max_gap_deg=15,
    symmetry=Symmetry(horizontal=True, vertical=True),
    estimation=RearEstimation.E90_V1,
)
report = assess(snapshot)
estimate = report["Estimated Sound Power"]
if estimate.available and estimate.coverage is not None:
    supported = estimate.coverage.supported
    unknown = estimate.coverage.missing
    weight = estimate.coverage.supported_weight
    rear = estimate.estimated_rear_weight
    first_bin = estimate.bin_state(0)
else:
    causes = estimate.diagnostics
```

This example explicitly enables all three optional assumptions. Each starts
off. Use E90 only for suitable conventional front radiators. The caller
must supply the entire known inventory, including off-grid rear evidence
and failed directions. See the [calculation contract](rear-energy.md#inputs-and-result-contract).

- `assess(spinorama(responses))` covers the seven regular curves plus
  the five group names `floor`, `ceiling`, `front`, `side` and `rear`.
  `Spinorama.observations` keeps the supplied references even for failed
  queries. Pass the original sequence without removing conflicts.
- `assess(analyze_energy(queries))` or `assess(analyze_sweep(...))` adds
  Estimated Sound Power, Estimated SPDI and Available-Angle Energy
  Average (AAEA). Pass intact `AngularResult` objects to retain intervals,
  phase methods, timing and angular diagnostics. Prepared observations
  alone cannot reveal the configured symmetry flags or maximum gap.
  For sweeps, `snapshot.symmetry` and `snapshot.max_gap_deg` retain them.
- Use `report.results` by scientific curve name and `report.source` for
  the snapshot. Each `ResultQuality.curve` is the original object. Its
  `reference`, `frequency_hz`, `level_db` and `reason` stay authoritative.
  Frozen objects, read-only mappings, tuples and frozen sets link existing
  evidence. Immutable spectrum buffers are shared.

## Restricted results

Pass a complete energy assessment, including any failed sums, to the
[partial API](../../src/loudspeakerstudio/simulation/partial.py). For example,
given the original observations, inspect a single common grid with

```python
from loudspeakerstudio.simulation.energy import analyze_sweep
from loudspeakerstudio.simulation.partial import AVAILABLE_DI, partial_metrics
from loudspeakerstudio.simulation.quality import assess

report = assess(analyze_sweep(observations, max_gap_deg=15))
restricted = partial_metrics(report)
index = restricted[AVAILABLE_DI]
window, average = index.dependencies
```

The read-only mapping adds six named records without mutating the input.
For a [live snapshot](live-spatial.md), read `snapshot.quality` directly.
`partial` identifies the restricted definition even if unavailable.
`estimated` remains reserved for modeled quantities. Existing AAEA still
reports its actual subset. The two inputs of an index have separate
coverage and the same grid when successful.

`domain.template` identifies the matched sector, empty when unmatched.
For a window or reflection mean, compare its own required weights and
supported evidence with `domain.complete`, the full definition's coverage.
`included_groups`, `excluded_groups` and `partial_groups` distinguish a
missing plane from a retained but incomplete group. Inspect index inputs
for actual source angles, the reference window and AAEA subset. Follow
the [selection rules](spinorama.md#practical-spinorama-with-incomplete-angular-coverage).
`UNSUPPORTED_DOMAIN` rejects a mask and `SUPERSEDED` names the preferred
definition. A full metric retains its own missing or failed directions.
A fraction computed within a restricted mask cannot express accuracy.

## Directional evidence

The physical key uses the [existing coordinate rules](spinorama.md#coordinates-and-support).
Look up a key in `coverage.supported` to obtain its `Evidence`. Each
physical target has one weight even with multiple original directions or
drivers. The entry retains its response, angular result when supplied,
original supporting responses, exclusive support kind, contributing
origins and assumptions.

- For a direct whole-system spectrum specify `input_kind=InputKind.MEASURED`
  or `InputKind.ANALYTICAL` only with that evidence. The default
  `UNSPECIFIED` identifies an original input of unknown acquisition type.
  An exact angular match alone cannot establish physical measurement.
- An exact sum of original recordings has `Support.CALCULATED`. Follow each
  original's `source.individuals` by component UUID to the filtered driver responses
  and their original `measurements` tuple. A driver estimate retains both
  recordings and the intermediate `angular` query. The measured inputs, electrical
  transfer and coherent sum all appear in `origins`. A calculated system
  cannot claim direct whole-system measurement.
- `AcousticResponse.frequency_interpolated` records whether alignment
  actually used between-sample acoustic values. Retain the original grid,
  evaluated grid, phase convention and issues. No per-bin interpolation
  history or impedance interpolation evidence is inferred from this flag.
  The live snapshot reports interpolated impedance loads per grid.
  For driver interpolation, follow `path.angular` for the actual phase
  method. The system support kind counts each interpolated target once,
  including when a system reflection follows driver interpolation.
- A reflected or interpolated target retains its parents, including
  reflections in an interpolation bracket. `Support.REFLECTED_INTERPOLATION`
  allocates that target's weight exactly once. Horizontal and vertical
  reflection remain separate facts. Angular interpolation uses linear
  magnitude. A shortest-arc angular phase choice remains inspectable on
  `Evidence.angular`. It does not enter a magnitude-only energy average.
- `origins` distinguishes operations from the direct target classification.
  An original measured ancestor can support a derived direction. Inspect
  `Evidence.kind` to identify the target itself. `assumptions` collects
  relevant symmetry, interpolation, reference and model choices, including
  existing electrical and summation notes. Follow the retained sum for
  driver-specific references, excitation, timing and diagnostic locations.

## Coverage and dependencies

Each direct spatial definition exposes a normalized `required` weight
mapping. Its keys partition into unique `supported`, `missing` and
`invalid` keys. Use their lengths for counts. `weight_by_kind` partitions
the supported weight by mutually exclusive support kind. The complementary
weight includes missing and rejected cells. Neither count nor spatial
weight measures confidence, prediction error or the fraction of acoustic
energy at a particular frequency.

| Result | Definition and dependencies |
| --- | --- |
| On Axis | One physical forward axis |
| Listening Window | Nine equally weighted targets |
| Individual reflection group | Equal weights within that group |
| Early Reflections | Five group dependencies, each with one fifth of total weight across 26 distinct targets |
| Sound Power | The existing 70-position weights normalized over the sphere |
| SPDI | Listening Window and Sound Power |
| ERDI | Listening Window and Early Reflections |
| PIR | Listening Window, Early Reflections and Sound Power |
| AAEA | Supported subset of the Sound Power grid, renormalized over that subset |
| Estimated Sound Power | Validated front average with four side cells and optional integrated rear contribution |
| Estimated SPDI | Listening Window and Estimated Sound Power |

Indices and PIR expose separate `dependencies` and no combined coverage.
A successful dependent result inherits only the actual origins and
assumptions of its inputs. An unavailable curve has no effective origins.
Its diagnostics, individual support entries and dependencies explain the
attempt. A failed result cannot invalidate an independent calculation.

For positive 15° sweeps in both planes with a shared 0°, both symmetries
and a 15° gap limit, the Sound Power definition has 37 supported cells.
With explicitly measured originals, the partition is as follows.

| Support | Count | Full spatial weight |
| --- | ---: | ---: |
| Measured targets | 7 | 10.1337% |
| Exact reflections | 6 | 10.0731% |
| Interpolation of originals | 12 | 16.8667% |
| Interpolation using reflection | 12 | 16.8667% |
| Unsupported rear | 33 | 46.0598% |

On Axis uses one original. Listening Window is complete with mixed
support. Early Reflections lacks 180° and supports 25/26 cells carrying
14/15 of its weight. Regular Sound Power remains unavailable.
The [E90 model](rear-energy.md#definition-and-eligibility) can estimate
one integrated contribution for the unsupported 46.0598%. It leaves
37/70 supported directions and 53.9402% supported weight unchanged.

`estimation` records the selected enum, including method/version
`E90-v1` and its conventional front-radiator assumption. `estimated`,
`estimated_rear_weight` and `limitations` apply only when E90 contributed.
For Estimated SPDI inspect the power dependency for front and unknown
rear sets. Disabled, insufficient front, partial rear and superseded
estimates retain distinct reasons. There is no 180° estimate. Preserve
the [model limitations and validation tasks](rear-energy.md#limits-and-further-validation)
including uncertainty below 500 Hz. Estimates are outside CTA-2034-A.
Complete coverage alone cannot establish compliance.

AAEA and estimated power share the full Sound Power grid as the **coverage
reference**. AAEA does not require every grid cell. Only a successful
AAEA populates `report.subset`. Its supported keys give the actual subset,
and `supported_weight` is the denominator for normalized full-grid
weights. The original weights remain in `curve.average.contributions`.
`report.comparable_subset(other)` requires two successful subsets, equal
physical keys, compatible spatial references and source evidence, and
identical frequency grids. This conservative comparison still requires
the caller to check measurement conditions, assumptions and system state.

## Availability and diagnostics

`available` means the calculation supplied a curve. Use `bin_state(i)`
on demand for finite values, negative infinity, positive infinity,
undefined or unavailable. For example, a silent pressure level is valid
at −∞ dB. A zero-over-zero index is undefined (NaN). A missing curve
has no samples. `undefined_indices` scans for NaN only when requested.
Preserve valid regions and gaps. Never invent phase, floors or replacement
samples.

Structured `Diagnostic` entries retain a `Reason`, detail and an optional
physical key. Reasons cover missing and ambiguous directions, invalid
inputs, incompatible references and grids, missing phase, undefined
results, numerical range, blocked dependencies and distinct rear policy
outcomes. The adapter maps known calculation messages and keeps the
original reason. Unrecognized failures retain their details. Existing
invalid constructor inputs and duplicate original sweep keys still raise
before calculation. Prepared duplicate responses remain reportable.

An unsupported angular query outside coverage or beyond the allowed gap
is missing. A failed acquisition reserves its physical direction. Ambiguous
cells are invalid. When a group of candidate spectra conflicts on reference
or grid, no member is privileged by input order. Mark the incompatible
set invalid for that query and retain its original evidence. Independent
compatible groups remain usable. Even with a valid partial inventory,
the AAEA rules can reject the entire calculation for a known failure.

Pass failed sum directions via `unavailable` to the energy calculation.
Then pass the corresponding unsuccessful objects via
`assess(snapshot, failed_sums=failures)`. Keep one per reserved physical
key from that same system snapshot. `report.failed_sums` retains their
component, frequency, status and diagnostic details. Missing phase that
blocks coherent summation remains distinct from optional angular phase
absent on an otherwise valid magnitude. Keep other upstream failures in
the caller's snapshot. No project-wide inference can recover discarded
input evidence.

## Derived delay results

[Delay analysis](group-delay.md) consumes on-axis results separately from
spatial composites. It reuses finite and unavailable bin states, adds an
independent reduced-reliability mask and records the source assumptions.
Missing phase, a null, an unresolved rotation or a gap can interrupt a
derivative. Boundary assumptions from the separate reconstruction study
never affect the diagram. The Result details dialog explains bands, suspected folds,
nulls and timing assumptions.

## Validation

[Regression tests](../../tests/test_quality.py) cover measured, analytical
and simulated systems, input-order independence, group-specific weights,
multiple simultaneous derivations, nulls, invalid data, immutable shared
buffers and isolated imports. The [live calculation](../development/architecture.md#spatial-integration-in-714-a)
uses the same report. [Presentation](../internal/ui-design-guidelines.md#spatial-controls-in-phase-714)
uses the returned metadata. The separate [research record](rear-energy.md)
preserves the corrected crossover comparison and five measured cases.

The local reproduction also checked 160 deterministic shuffled input
sets (seed 713), comparing status, origins, diagnostics and coverage for
2,400 pairs of results. Replaying the archived C.2 comparison reproduced
all five measured cases and both corrected synthetic counts.

### Processing cost on the Intel iMac

Use a smooth synthetic level of 85 − 8.5 (f/2300)^1.2 (1 − cos θ)
in dB with f in Hz at 958 logarithmic points from 20 Hz to 20 kHz.
Direct inputs simulate supplied measurement spectra. The full
derived case uses positive 15° sweeps through 180°. The front case ends
at 90°. Enable reflection in both planes with a 15° gap limit. For incomplete
support omit V +90°. The horizontal case uses 19 front grid cells.
The ambiguous case duplicates the forward axis in the complete dataset.

Compare the archived source of commit `5898ab8` with the current source
in the same Python process. Alternate timing order over 52 calls per
case after five warm-ups. The combined column includes assessment.
Time assessment on an existing result separately. Values are median /
P95 in ms except lookup in µs. Lookup reads status, estimation, origins,
one bin and spatial weight in batches of 1,000. SHA-256 digests of
curve names, frequency grids, levels and failure messages matched for
all six cases, including all reflection groups.

| Case | C.2 ms | Combined ms | Report only ms | Lookup µs | Report retained / peak KiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| 70 direct | 15.825 / 20.645 | 16.305 / 20.161 | 0.488 / 0.632 | 1.257 / 1.635 | 66.7 / 70.0 |
| 70 derived | 24.556 / 33.468 | 24.763 / 35.569 | 0.604 / 0.951 | 1.359 / 1.714 | 70.2 / 73.5 |
| Front with E90 | 14.346 / 20.530 | 15.390 / 21.668 | 0.540 / 0.790 | 1.249 / 1.698 | 57.1 / 60.9 |
| Horizontal AAEA | 3.076 / 4.784 | 3.547 / 4.816 | 0.336 / 0.490 | 1.327 / 1.668 | 36.2 / 37.9 |
| Incomplete front | 9.070 / 10.616 | 9.789 / 11.602 | 0.504 / 0.756 | 0.533 / 0.739 | 54.9 / 58.2 |
| Duplicate axis | 1.807 / 2.186 | 2.957 / 3.339 | 1.026 / 1.294 | 0.509 / 0.629 | 71.0 / 74.3 |

The median of paired differences (combined minus C.2 for each run)
was 0.561, 0.662, 0.735, 0.374, 0.693 and 1.197 ms in table order.
It can differ from subtracting the two separate medians.

Memory is a separate traced allocation sample after garbage collection
with the input calculation already held. It excludes process-wide RSS.
Separate timing distributions include system noise. The report-only
column isolates the incremental classification cost. Ambiguous sets
can require reference and grid checks that a blocked average never ran.
The benchmark excludes circuit solving and graphical rendering.
