# Live spatial simulation

The synchronous 7.1.4-A API also powers [desktop analysis](#desktop-analysis).
The scientific modules remain Qt-free. The project schema and dependencies
are unchanged.

## Request and result

Use the workspace that owns the project's recording declarations and
directional permissions. Call again after changing the active version
or circuit. Reading the returned snapshot requires no further simulation.

```python
from loudspeakerstudio.application.spatial import SpatialSettings

settings = SpatialSettings(horizontal=True, vertical=True, estimate_rear=True)
snapshot = workspace.spatial(project, settings, max_gap_deg=15)
window = snapshot.quality["Listening Window"]
if window.available:
    hz = window.curve.frequency_hz
    db = window.curve.level_db
    evidence = window.coverage
else:
    causes = window.diagnostics
```

This example opts into all three assumptions. Each defaults to false.
In this Python API the supplied options apply to this request only. They neither change
the project nor become defaults for any version. The user must judge the
suitability of the [E90 model](rear-energy.md#definition-and-eligibility)
and the gap limit. A 15° limit accommodates typical sweeps and cannot
establish an error bound. Select a smaller limit for rapid changes.

- [WorkspaceSimulation.spatial](../src/loudspeakerstudio/application/simulation.py)
  refreshes ordinary results and requests the active version. A separate
  [SpatialSnapshot](../src/loudspeakerstudio/application/spatial.py)
  carries project and version IDs, policy, inactive IDs, original
  directional recordings per component, loads, electrical solutions by
  frequency range, and any overall problem or network failure.
- `directions` indexes [physical keys](spinorama.md#coordinates-and-support).
  Inspect each `AngularResult` for availability, actual observations and
  phase. Treat absent keys as unsupported. The system path queries all
  142 unique 5° targets plus original off-grid keys. The driver path keeps
  computed, mirrored and explicitly failed keys. Neither path feeds a 5°
  interpolation back into a 10° calculation. Exact angular lookup of a
  calculated sum does not mean a measured loudspeaker. Follow the sum's
  individual paths and the [support classifications](result-quality.md).
- `quality` maps the seven regular curve names, five reflection groups,
  AAEA and two estimated metrics to their own `ResultQuality` objects.
  Read the curve's **own** grid. Read dependencies from that result when
  inspecting an index or PIR. A dependency can use a narrower grid than
  its standalone counterpart. `reports` retains the initial assessment
  and subsequent assessments at required common ranges. The first
  report alone can contain grid conflicts resolved by a later report.
- Inspect `report.failed_sums` for component and frequency evidence,
  `curve.reason` for original calculation errors and `bin_state(i)`
  for numerical validity. Exact silence has level −∞ and undefined
  phase. A zero-over-zero index is undefined. Unavailable data supplies
  no fabricated pressure, phase or replacement curve.

## Calculation order

1. Use the existing driven-circuit projection and network solver. Keep
   inactive components in diagnostics only. A driver on a source-terminal
   path stays required, including at a voltage null. Preserve invalid
   source, open-circuit, missing-load and repeated-radiator checks.
2. Resolve original directions separately for each active symbol.
   Horizontal and vertical 0° share one forward key. Both signs and
   planes of 180° share the rear key. Reduce exact turns, without angular
   rounding. Require equal frequency, level and phase arrays, the same
   declared reference, reference text and distance for aliases. Keep
   all originals. For equal evidence select horizontal before vertical,
   then the smaller original angle. A conflict reserves the direction
   with an ambiguity diagnostic. No file order, average or implicit
   priority can reconcile conflicting evidence.
3. Identify the actual recordings or adjacent driver brackets. Resolve
   compatible frequency coverage before using the existing electrical
   transfer functions. Interpolate impedance in Cartesian components
   on log frequency. Align acoustic dB on log frequency and phase in Hz
   under the existing [recording assumptions](simulation-workspace.md#recording-metadata-and-assumptions).
   The solver can run before angular processing because the network is
   independent of acoustic observation angle.
4. Choose the angular path below. Apply transfer, level adjustment,
   voltage policy, time offset and per-symbol polarity once per driver.
   Both paths use the same acoustic filter, compatibility checks and
   complex pressure sum as ordinary exact recording calculations.
   Missing active contributions block the system at that direction.
   Preserve relative level assumptions. Reject mixed scales, incompatible
   excitation and inconsistent known distances. Metadata text cannot
   establish timing or calibration.
5. Apply symmetry only to complete system responses. Reserve failed
   directions first. Keep both signs when measured, even when unequal.
   An offset source or complementary driver lobes can produce a symmetric
   sum without either driver being symmetric. Never reflect a driver,
   substitute another plane or reflect front to rear.
6. Supply the original off-grid inventory, failures and prescribed targets
   to `analyze_energy`. Use the existing [Spinorama definitions](spinorama.md)
   and `assess`. Angular magnitude estimates can enter energy calculations
   only at whole-system level. No estimated energy feeds a directional
   sum, reflection group or PIR.

### Choice of angular evidence

- `driver_phase="system"` is the conservative default for ordinary
  imports without a cross-angle phase declaration. Sum exact physical
  directions and use local linear system magnitude interpolation for
  energy. It cannot resolve interior interference nulls. The system's
  interpolated phase remains unavailable. If one driver has a recording
  at an angle and another lacks it, reserve that target. The missing
  contribution requires additional evidence.
- `driver_phase="shortest_arc"` explicitly asserts a phase change below
  180° between adjacent recordings throughout the evaluated band.
  `driver_phase="jointly_unwrapped"` asserts common turn counts across
  angles and additionally requires unwrapped recording declarations.
  Frequency unwrapping alone cannot justify either assertion. Use a
  common valid policy for the participating dataset. No driver-specific
  phase inference is made.
- With these declarations, use each driver's own bracket before filtering
  and summing. The [driver adapter](../src/loudspeakerstudio/simulation/directional.py)
  calls the existing angular interpolator. Exact inputs take precedence.
  The two endpoints must have compatible references. Keep both original
  recordings and the angular query on the filtered response. An ambiguous
  half turn, missing phase or unsupported gap blocks the affected path.
  Do not fall back to a magnitude sum or interpolate across a failed input.

For example, invert the second of two unit contributions with relative
phases −60° and +60° at the ends of a 20° interval. Each endpoint has
magnitude |1 − exp(±jπ/3)| = 1. Under a justified short arc the midpoint
is |1 − exp(0)| = 0. System magnitude interpolation gives 1 instead.
The [integrated tests](../tests/test_live_spatial.py) exercise this
difference, opposing wrap conventions and unequal native sweeps.

### Evidence required before adding interpolation controls

Inspect `snapshot.driver_phase` for the requested policy, including the
conservative `system` default. For each supported cell inspect the angular
query, the originals and the contributing driver paths. System magnitude
interpolation retains its bracket. Actual driver interpolation retains
`path.angular.method` and the corresponding quality assumption. A direction
recorded for every driver needs no angular interpolation even when a
policy is enabled.

Before adding a selector, compare all three paths on representative real
loudspeaker measurements and multiway crossovers. Use dense signed sweeps
with documented timing and angular phase continuity where available.
Withhold directions, predict them from coarser sweeps and compare with
the original responses. Vary crossover frequency, polarity and delay.
Check interference in the crossover region, the position and depth of
angular nulls, directivity and derived Spinorama curves. Report missing
evidence and separate errors in phase, magnitude and spatial averages.
Frequency unwrapping alone cannot establish angular continuity.

Keep the normal workflow simple. Avoid mandatory calibration, repeated
confirmation dialogs and unsupported phase assumptions. Review how to
explain affected ranges and reuse valid reduced-range permissions without
silently broadening them or interrupting each edit. Keep existing consent
rules until that review. No new interpolation controls are approved here.

## Frequency coverage and missing data

The nominal grid is 20 Hz to 20 kHz at 96 intervals per octave, 958 bins.
Use explicit existing directional reduction permissions for all selected
inputs or pass `allow_reduction=True` to consent to intersections for
this calculation only. This flag grants no permission to reuse one
driver as multiple physical radiators. Preserve the existing project's
recording-specific confirmations. A view change grants no consent.

First evaluate each complete system direction on its permitted overlap of
active loads and actual recordings. Use the established frequency grid
anchored at the lower endpoint, including an exact single common sample
where applicable. For incompatible grids intersect each metric's demand,
including angular supports and all dependencies of derived indices. For
AAEA include all supported weighted directions. Re-evaluate the original
paths on each necessary overlap and retain the relevant report entry.
A narrow rear sweep cannot reduce the standalone Listening Window.
Retry individual mixed-grid brackets on their own overlaps for the
directional view. Never resample a completed dB curve through a null.

The input model rejects nonfinite and mismatched sample arrays. There
is no marker for an undocumented gap between finite original samples.
The existing interpolation contract assumes continuity between those
samples. Invalid phase intervals are never bridged. A failed coherent
path can block a whole direction on its grid. The API does not stitch
partial frequency segments or silently drop a failed measurement to
recover AAEA. The snapshot reports actual impedance interpolation per
component and grid through `interpolated_loads`. Acoustic interpolation
is traced separately through each path and its quality origins.

An explicitly enabled E90 requires all 37 front cells and no rear
evidence. Even a single off-grid rear observation matters. Full Sound
Power supersedes E90. Partial rear coverage blocks it. E90 estimates
integrated rear energy only. It creates no 180° observation or rear
phase. The [remaining scientific restrictions](rear-energy.md#limits-and-further-validation)
apply unchanged. No general accuracy or CTA-2034-A compliance follows.

## Cache ownership

The workspace owns one latest spatial snapshot. The key includes project
and version, effective circuit and assignments, inactive IDs, polarity,
driver settings, load and recording identities, declarations, relevant
permissions, gap, phase policy, range consent and spatial options.
Samples are immutable. Replacements invalidate identity even at an
unchanged filename. Wiring, active topology, DCR, ESR and nominal values
participate through the circuit. View state never enters the request.

The calculation shares one electrical response per distinct frequency
range, including the compatible existing workspace response. Reuse an
existing complete sum only for the same selected originals and range.
Measurement alignment and driver angular preparation have a separate
workspace cache keyed by immutable source, reference, grid and actual
target and policy. A component value change can reuse these inputs.
Reapply transfers and recompute pressure sums, spatial metrics and
reports. Changes to measurement inventory, load identity or interpolation
policy discard that preparation. Switching to a new project ID releases both caches.
No application-global cache, worker or diagram refresh was added.

## Validation on the Intel iMac

The [integration fixtures](../tests/test_live_spatial.py) use a 2.83 V RMS
source, parallel branches with 8 Ω loads, series inductors with 0.5 Ω DCR
or capacitors with 0.2 Ω ESR and different native frequency counts.
For each branch independently use H = 8 / (8 + Z) with the explicit
series impedance Z. Sum the branch admittances to check input impedance.
Sum the complex pressures to check gain, polarity, delay and cancellation.
A common angular factor also permits a separate weighted energy check.
Four symmetry choices agree with direct `analyze_sweep` and `assess`
on the existing angular workspace results.

An additional local analytical comparison used two, three and four
branches with alternating positive 10° and 15° grids in both planes.
For each driver draw slope s, phase offset b, delay t, gain g and angle
coefficient c in that order using NumPy default_rng(714), uniformly
in ±0.003 per degree, ±60°, ±0.25 ms, ±3 dB and ±1.5 degrees per degree.
Use 23 + 4i native frequency points for zero-based branch i. At absolute
horizontal angle a the analytical contribution is

```text
(−1)^i H_i(f) (1 + s_i a) 10^(g_i/20) exp(j π (b_i + c_i a)/180 − j 2π f t_i)
```

With a justified short arc and system symmetry, vary L0 through 1, 1.1,
0.82, 1.5 and 1 mH. At −90° through +90° in 5° steps and 958 bins,
531,690 complex comparisons had maximum absolute error 1.11 × 10⁻¹⁴
in relative pressure units (absolute bound 2 × 10⁻¹²). All 135 available
curve arrays matched fresh calculations exactly across the 15 requests.
The final checkpoint repeated the comparison with fresh identifiers.
The maximum absolute error was 1.12 × 10⁻¹⁴ under the same bound and all
135 cached results again matched fresh calculations exactly.

A separate order check shuffled each driver's recordings six times
with NumPy default_rng(714) in two- and three-way front cases, using both
system and shortest-arc paths. All 360 comparisons preserved availability,
origins, assumptions and available level arrays. Saving a two-way case
before and after a request with all three options on produced 31 identical
archive member payloads. Reopening kept all three defaults off.

### Pipeline cost

Intel x86_64, macOS 15.5, Python 3.13.3 and NumPy 2.5.5. Use the
`fixture` helper, both symmetry settings and E90. Full cases have all 70
signed 10° directions with genuine asymmetry. Front cases have 13 original
directions in positive 15° steps including one forward axis. Use the system
path except for the three-way driver case with explicit shortest arcs.
The incomplete case omits vertical +90°. The reference conflict declares
one driver's recordings absolute at 1 V and leaves the other relative.

Each of 20 repetitions after two warm-ups measures a fresh workspace
request, an identical repeat, then a change of L0 from 1 to 1.1 mH in
that workspace. Project setup and the edit itself are outside the timer.
Values are median / P95 in ms. A separate cold allocation sample with
`tracemalloc` after garbage collection gives retained / peak MiB above
the input project. It excludes process-wide RSS.

| Case | Cold | Repeat | L0 edit | MiB |
| --- | ---: | ---: | ---: | ---: |
| 2-way full | 163.35 / 228.57 | 1.32 / 2.23 | 130.20 / 160.06 | 14.56 / 16.15 |
| 3-way full | 210.79 / 250.10 | 1.65 / 2.20 | 178.26 / 194.16 | 18.78 / 20.39 |
| 4-way full | 255.14 / 276.74 | 1.55 / 2.30 | 214.94 / 238.44 | 22.98 / 24.60 |
| 2-way front E90 | 50.19 / 56.23 | 0.55 / 1.16 | 50.95 / 61.18 | 3.48 / 4.34 |
| 3-way driver E90 | 142.76 / 160.58 | 0.74 / 0.97 | 98.34 / 114.07 | 13.31 / 14.19 |
| 3-way incomplete | 64.14 / 70.48 | 0.65 / 2.94 | 57.26 / 65.92 | 3.95 / 4.70 |
| 2-way conflict | 32.32 / 41.34 | 0.42 / 0.65 | 25.55 / 36.70 | 1.90 / 1.94 |

Cold stage medians in ms over seven separately instrumented calls follow.
Time the grid solve, alignment and filtering, angular planning and
processing, coherent summation, energy analysis and assessment separately.
Subtract nested timed calls. Other orchestration, validation, inventory,
observation construction and cache work remain in the full timer.
Independent medians do not add up to elapsed time.

| Case | Electrical | Acoustic | Angular | Sum | Spatial | Quality |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2-way full | 10.385 | 53.780 | 12.853 | 14.601 | 15.845 | 0.763 |
| 3-way full | 13.558 | 77.277 | 12.676 | 58.006 | 16.746 | 0.893 |
| 4-way full | 16.116 | 103.224 | 13.156 | 68.044 | 17.461 | 0.862 |
| 2-way front E90 | 9.994 | 9.369 | 8.257 | 2.615 | 10.305 | 0.757 |
| 3-way driver E90 | 14.097 | 34.798 | 39.237 | 33.408 | 11.115 | 0.622 |
| 3-way incomplete | 14.045 | 15.519 | 7.872 | 10.607 | 5.756 | 0.761 |
| 2-way conflict | 10.310 | 10.623 | 0.565 | 1.684 | 0.106 | 0.767 |

All seven cases called the network solver once cold, zero times on a
repeat and once on the edit. The four-way case aligned 280 paths cold
and four on edit in the ordinary refresh. The driver E90 case used 72
driver interpolations cold and none on edit, reducing median angular
work to 1.844 ms. Its cold count includes separate raw preparations of
the three forward recordings used in angular brackets. In a separate
three-way driver sweep, 25 successive L0 settings cycling from 1.00 to
1.09 mH in 0.01 mH steps with a repeated query after each edit required
25 solves and only the initial 72 angular interpolations. Returning to a
previous setting reproduced the estimated power array exactly.
A failed ordinary sum is rechecked with spatial diagnostics. Different
supported bands can require multiple solves. The range regression uses
four distinct grids.

For comparison, run the archived `afb8ce9` and current ordinary
`angular_results` on identical fixtures with deterministic UUIDs
(Python Random seed 714, repeated 128-bit draws with UUID version 4).
The solver orders nodes by UUID. Independent random IDs can
change floating-point operation order. All seven SHA-256 comparisons
matched for input impedance and available total dB, phase and complex
pressure across recorded directions. Median times over 11 cold runs
after two warm-ups were 93.39 / 83.85, 170.40 / 170.58 and 221.29 /
214.99 ms for the full two-, three- and four-way cases (baseline /
current). These ordinary calls omit the spatial request. Timing noise
precludes a speedup claim. The earlier [quality benchmark](result-quality.md#processing-cost-on-the-intel-imac)
also excluded the solver. These measurements establish no native frame
rate. Large edits still cost appreciable time. Review scheduling and
stale-result rejection before automatic graphical refresh.

## Desktop analysis

The previous schema 4 proposal is superseded. Schema 3 remains in force.
[Local preferences](../src/loudspeakerstudio/ui/preferences.py) own three
independent scientific options, all initially false. The E90 key identifies
version 1 of the experiment. QSettings restores the choices across launches,
project loads and version switches. Neither duplication nor file loading
writes these preferences. Reproduce another user's choices separately.
Both visual filters default to Positive and retain their independent
selections. Explicitly hidden Spinorama curves persist separately.
Available-Angle Energy Average starts visible when supported. Only changes
in scientific inputs request analysis. Merely opening settings does nothing.

The GUI updates the conventional reference response, impedance and
phase immediately. It retains immediate measured sweeps up to eleven
directions, covering the legacy compact sweep and range-consent cases.
The typical 13-direction front set and larger sweeps run off the GUI
thread. Every spatial aggregation uses the [single worker](../src/loudspeakerstudio/application/live.py).
The conservative system policy preserves originals and reserves failed
directions. Include the opposite of irregular measured angles as query
targets to allow system reflection outside the regular display grid.
These targets do not change the quadrature or add E90 directions.

The request captures the immutable project, current result and settings.
A detached simulation copies mutable declarations and scoped permissions,
without a GUI callback. It uses a separate worker-owned preparation and
spatial cache. Reuse the electrical response on its actual grid and
the system sums when only symmetry or rear estimation changes. Newly
required bands can still trigger a solve. A measured direction can use
its exact system sum, with conventional evaluation for exceptional
permissions and conflicts.

The main thread compares the simulation instance, conventional input
key, measurements, declarations, permissions and settings. Each relevant
change disqualifies the running result and replaces the single pending
request. There is no edit debounce. An 8 ms GUI timer polls completion
only during work. The GUI discards superseded results even on a switch
away and back. A pending chart hides previous traces, clears hit tests
and reuses graphics items on publication. Closing stops publication and
cancels waiting work. A running calculation can finish privately.
No worker touches a widget. Plot visibility, sign selection, axes,
geometry, theme and cursor changes leave the scientific inputs alone.

## Performance requirements for 7.1.4-C

The [pipeline measurements](#pipeline-cost) show why continuous edits
need separate evaluation. For the full four-way example an L0 change
took 214.94 ms median and 238.44 ms P95. The synchronous API remains
explicit in 7.1.4-A. No native interaction rate has been established.

- Profile the complete path during successive edits. Reuse unchanged
  measurement preparation and calculation stages wherever their inputs
  permit. Check for duplicate solves, filtering and angular work.
  Coalesce rapid changes while ensuring the final edit is evaluated.
- Compare synchronous scheduling with background execution if the
  measurements justify it. Only the latest valid request may publish
  results or diagnostics. Safely cancel or discard superseded work.
  Check project, version, scientific inputs and request order at
  publication, including after switching away and back.
- Exercise fast edits, out-of-order completion, errors and project or
  version changes during pending work. Compare the final response,
  coverage and provenance against an independent fresh request.
  Preserve scientific fidelity, resolution and numerical acceptance
  criteria throughout.
- Measure responsiveness of schematic editing, diagram navigation and
  the Measurement Cursor during computation on native platforms. Keep
  rendering caches and visual operations independent of scientific work.

## Apple Silicon integration measurements

ARM64 MacBook Air, CPython 3.13.18, Qt Offscreen, 1440 × 900 logical
window. All timings below are P50 / P95 / maximum in milliseconds.
These are local observations with small samples, not guarantees. Use
[the analytical fixtures](../tests/test_live_spatial.py) with their
original frequency grids and asymmetric levels. Front uses a shared
0° and six positive 15° steps per plane with both symmetries and E90.
Full uses all 70 physical directions with genuine negative angles.
Short omits vertical 90°. No angular or frequency decimation was used.

### Sequential scientific API

Ten repetitions per row. Cold includes a new workspace, hit repeats
the identical request and edit changes L0 with prepared data. Each
sequence used one, zero and one electrical solves respectively.
Memory is retained / peak additional MiB from a separate tracemalloc
pass excluding input creation.

| Ways / set | Cold | Hit | Edit | MiB |
| --- | --- | --- | --- | --- |
| 2 front | 23.30 / 23.63 / 23.75 | .14 / .17 / .18 | 21.47 / 22.75 / 23.08 | 3.48 / 4.35 |
| 2 full | 57.59 / 58.94 / 59.68 | .21 / .21 / .22 | 47.42 / 48.27 / 48.27 | 14.59 / 16.17 |
| 3 front | 31.82 / 32.34 / 32.57 | .17 / .18 / .18 | 28.98 / 29.10 / 29.12 | 4.28 / 5.15 |
| 3 full | 94.37 / 108.44 / 119.41 | .26 / .29 / .31 | 79.51 / 79.94 / 79.94 | 18.80 / 20.41 |
| 4 front | 38.34 / 39.90 / 40.51 | .19 / .21 / .21 | 34.47 / 55.55 / 71.61 | 5.09 / 5.96 |
| 4 full | 114.87 / 116.15 / 116.35 | .29 / .35 / .38 | 95.70 / 96.42 / 96.55 | 23.02 / 24.63 |
| 3 short | 26.56 / 49.94 / 68.07 | .16 / .20 / .20 | 24.22 / 25.90 / 26.78 | 3.96 / 4.71 |

### Desktop scheduling

Ten rapid L0 changes, measuring only ResultsController.refresh on the
GUI thread, excluding paint, input handling and final worker completion.
The baseline performed ordinary directional sweeps synchronously.

| Ways / set | Before integration | With live spatial analysis |
| --- | --- | --- |
| 2 front | 19.92 / 22.50 / 22.68 | 8.86 / 13.04 / 13.76 |
| 2 full | 60.55 / 68.21 / 71.14 | 11.90 / 16.08 / 16.20 |
| 3 front | 30.10 / 35.86 / 38.94 | 12.27 / 18.98 / 22.00 |
| 3 full | 103.75 / 119.39 / 128.08 | 18.78 / 24.32 / 24.61 |
| 4 front | 35.10 / 36.22 / 36.42 | 14.15 / 22.02 / 24.43 |
| 4 full | 126.66 / 205.18 / 253.81 | 22.49 / 30.38 / 31.66 |

A second instrumented pass waited for publication and drained events
after each edit. Each row represents seven requests, seven solves,
seven completed and published snapshots and zero superseded. Worker
time excludes the conventional solve. Ready includes GUI refresh,
worker, polling, publication and queued paints. Delay measures excess
over a 5 ms precise Qt timer interval, including drawing.

| Ways / set | GUI refresh | Worker | GUI publication | Ready | Delay |
| --- | --- | --- | --- | --- | --- |
| 2 front | 11.75 / 12.39 / 12.46 | 35.65 / 36.38 / 36.65 | 6.82 / 6.92 / 6.92 | 81.52 / 82.69 / 82.95 | .94 / 32.36 / 32.49 |
| 2 full | 15.54 / 15.76 / 15.79 | 63.80 / 82.75 / 90.55 | 15.99 / 16.42 / 16.51 | 166.62 / 183.34 / 190.04 | .53 / 71.26 / 87.42 |
| 3 front | 16.29 / 17.50 / 17.89 | 48.21 / 66.54 / 72.15 | 7.53 / 8.11 / 8.15 | 109.67 / 125.95 / 130.34 | .55 / 43.88 / 49.11 |
| 3 full | 22.78 / 23.16 / 23.16 | 104.89 / 109.12 / 110.21 | 16.87 / 17.14 / 17.17 | 222.22 / 225.57 / 225.61 | .00 / 95.15 / 106.94 |
| 4 front | 20.01 / 21.11 / 21.28 | 51.04 / 52.49 / 52.76 | 7.39 / 7.72 / 7.73 | 109.37 / 110.82 / 111.21 | .92 / 40.18 / 41.49 |
| 4 full | 26.37 / 27.70 / 27.95 | 120.28 / 122.31 / 122.92 | 17.59 / 17.91 / 17.91 | 237.59 / 239.26 / 239.29 | .10 / 60.50 / 97.88 |
| 3 short | 16.21 / 16.54 / 16.61 | 42.45 / 44.03 / 44.08 | 6.51 / 7.01 / 7.19 | 96.47 / 97.83 / 97.86 | .79 / 36.95 / 37.80 |

Four bursts of twelve three-way full edits per mode, processing pointer
events during calculation. Each mode issued 48 requests and 48 immediate
electrical solves. The worker completed 16 jobs, published four final
results and discarded twelve. Another 32 were replaced before execution.

| Mode | GUI refresh | Pointer and pending paints | Last edit to ready | Delay |
| --- | --- | --- | --- | --- |
| Hover | 23.96 / 28.12 / 51.42 | 12.45 / 25.05 / 27.15 | 299.14 / 300.64 / 300.86 | .87 / 38.46 / 123.98 |
| Cursor | 24.73 / 29.33 / 33.14 | 14.35 / 27.79 / 33.65 | 308.17 / 311.25 / 311.69 | .84 / 42.05 / 125.34 |

Six policy changes made zero electrical solves and published six results.
Three duplicate-and-return pairs made six solves and completed six jobs,
publishing only the three latest. The process high-water mark was 467 MiB
including Qt and multiple fixtures. A [blocked-worker test](../tests/test_spatial_workspace.py)
also replaces ten edits, switches versions, closes the design and opens
another project before release, then compares the last result with a
fresh calculation.

### Editing and project switches

A separate run without concurrent test suites exercised the actual
ProjectSession wheel-step callback, including workspace updates. It
issued five bursts of twelve E24 steps on L0, processing events after
each step. Both three-way final curves matched a fresh calculation
sample for sample. The file test opened a two-way full design followed
immediately by a three-way front design five times. Each final snapshot
belonged to the second project. Times use the same P50 / P95 / maximum
convention in ms.

| Input | Requests / solves / completed / published | Callback | Last action to settled |
| --- | --- | --- | --- |
| Front E24 | 60 / 60 / 40 / 5 | 16.07 / 25.34 / 26.11 | 77.95 / 79.14 / 79.42 |
| Full E24 | 60 / 60 / 20 / 5 | 24.31 / 32.96 / 37.70 | 274.70 / 283.83 / 285.55 |
| Project swap | 10 / 10 / 10 / 5 | 32.91 / 35.28 / 35.48 | 165.21 / 185.30 / 189.70 |

Two separate Offscreen application processes shared a temporary INI
store. The first enabled both symmetries, rear estimation and a negative
vertical filter. The second restored the choices, estimated power and
filtered vertical sweep. Test preferences were isolated from user settings.

### Rendering after publication

Three-way horizontal plot, 60 moves with event processing per mode and
12 six-panel grabs. Cursor-off motion includes dynamic highlighting.

| Set / operation | Before | After |
| --- | --- | --- |
| Front hover | .159 / 1.230 / 3.166 | .189 / .848 / 1.028 |
| Front cursor | 1.534 / 1.989 / 3.513 | 1.349 / 1.578 / 1.867 |
| Front grab | 2.376 / 2.973 / 3.481 | 1.769 / 2.111 / 2.192 |
| Full hover | 1.172 / 1.639 / 2.616 | .939 / 1.187 / 1.223 |
| Full cursor | 2.184 / 3.077 / 4.757 | 1.974 / 2.282 / 2.407 |
| Full grab | 2.228 / 2.992 / 3.047 | 1.743 / 2.004 / 2.146 |

GUI refresh medians fell substantially. Full-sweep redraw and event
delay tails remain important native acceptance risks. Check E-series
scrolling, dragging, wiring, polarity, switching designs and cursor
motion on the actual display. Offscreen numbers cannot establish
perceived responsiveness, visual quality or platform compatibility.

### Phase 7.2.1 rendering comparison

Compare the uncommitted combined package before and after the refinements
on Apple Silicon with Qt Offscreen. At 1440 × 900 logical pixels, the
Spinorama plot grew from 315 to 364 pixels wide. Both runs used three
ways, both signs, all three scientific options enabled and AAEA visible.
Each motion sample includes event processing after warm-up, 120 moves per
mode. Each edit sample measures an E24 step on L0 in a burst of 20 without
intervening paints. Times are median / P95 / maximum in milliseconds.

| Directions and action | Before | After |
| --- | --- | --- |
| 13 hover | 0.116 / 0.215 / 1.154 | 0.115 / 0.219 / 0.895 |
| 13 cursor | 1.347 / 1.522 / 1.723 | 1.350 / 1.506 / 1.692 |
| 13 edit | 12.773 / 17.405 / 24.037 | 12.784 / 17.512 / 23.231 |
| 70 hover | 0.147 / 0.271 / 0.972 | 0.146 / 0.254 / 1.000 |
| 70 cursor | 1.427 / 1.648 / 2.429 | 1.440 / 1.727 / 2.153 |
| 70 edit | 13.081 / 26.117 / 26.311 | 13.174 / 27.044 / 27.569 |

All six static image keys survived each motion run. Motion submitted
no worker requests. After each burst the final AAEA samples matched a
fresh calculation exactly. Median times were similar, with somewhat
higher full-set cursor and edit P95. A short offscreen test cannot
resolve small timing differences or establish native responsiveness.
