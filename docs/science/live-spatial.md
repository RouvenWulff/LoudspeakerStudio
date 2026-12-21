# Live spatial simulation

The synchronous API also powers [desktop analysis](#desktop-analysis).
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

- [WorkspaceSimulation.spatial](../../src/loudspeakerstudio/application/simulation.py)
  refreshes ordinary results and requests the active version. A separate
  [SpatialSnapshot](../../src/loudspeakerstudio/application/spatial.py)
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
  AAEA, two estimated metrics and six [restricted definitions](spinorama.md#practical-spinorama-with-incomplete-angular-coverage)
  to 21 `ResultQuality` objects. Each energy report retains its original
  15 entries. The additional six use that same report as input.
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
   under the existing [recording assumptions](../user-guide/simulation-workspace.md#recording-metadata-and-assumptions).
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
5. Apply any remaining system policy only to complete responses.
   Reserve failed directions first. Keep both signs when measured, even
   when unequal. Never transfer a plane or reflect front to rear. The
   individual policy below acts before step 4.
6. Supply the original off-grid inventory, failures and prescribed targets
   to `analyze_energy`. Use the existing [Spinorama definitions](spinorama.md)
   and `assess`. Angular magnitude estimates can enter energy calculations
   only at whole-system level. No estimated energy feeds a directional
   sum, reflection group or PIR.

### Driver symmetry

[`horizontal_mirrors`](../../src/loudspeakerstudio/simulation/directional.py)
maps signed physical targets to existing measurements before filtering
or summation. It uses the same modulo-360° keys as angular analysis.
For example 345° is −15°. Both signs of 0° and both signs of 180°
are physical axes. Neither is copied or counted twice. Ambiguous
off-axis aliases prevent automatic inference. Vertical data never
decide horizontal symmetry. The [driver policy](../user-guide/measurement-import.md#horizontal-symmetry)
is independent of the vertical system preference. The horizontal
system preference applies only if all assigned drivers are legacy.
This prevents a post-sum mirror from overriding real asymmetry or an
individual opt-out.

A virtual support uses the same complex samples, phase convention,
timing, polarity, grid and consent as its source at the target direction.
No conjugation, phase inversion, extra smoothing or extrapolation occurs.
Interpolation between opposite virtual and original sides cannot fill a
missing forward axis. A 0°…90° series can supply −90°…90° only. The
existing band, gap, phase, component completeness and coverage tests
still gate every metric. Missing rear evidence continues to block
regular Sound Power and dependent indices. The separate experimental
rear estimate retains its own eligibility rules.

Exact sums with a reflected path carry `driver_symmetry`. Quality
records `driver_horizontal_symmetry` and keeps the original measurements.
A cache identity includes the driver settings and original data. Live
and comparison workers publish only current requests. The temporary
reference retains its own frozen inputs. Display filters do not change
this evidence.

[Regression tests](../../tests/test_horizontal_symmetry.py) compare a
filtered two-driver system with explicit signed originals against the
same system with one-sided horizontal input. They check exact complex
paths, phase, total, resolved directions, available metrics and normalized
and absolute sonograms, plus a deliberately asymmetric pair.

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
  and summing. The [driver adapter](../../src/loudspeakerstudio/simulation/directional.py)
  calls the existing angular interpolator. Exact inputs take precedence.
  The two endpoints must have compatible references. Keep both original
  recordings and the angular query on the filtered response. An ambiguous
  half turn, missing phase or unsupported gap blocks the affected path.
  Do not fall back to a magnitude sum or interpolate across a failed input.

For example, invert the second of two unit contributions with relative
phases −60° and +60° at the ends of a 20° interval. Each endpoint has
magnitude |1 − exp(±jπ/3)| = 1. Under a justified short arc the midpoint
is |1 − exp(0)| = 0. System magnitude interpolation gives 1 instead.
The [integrated tests](../../tests/test_live_spatial.py) exercise this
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
rules until that review. Additional interpolation controls remain undecided.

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

Only the original definitions request common grids. Derive the partial
window on the Listening Window report and Available-Angle DI on the
AAEA report. Use the ER report for the horizontal pair and partial rear
level, and ERDI for the partial rear index. Keep a wider valid restricted
band unless a more complete definition takes priority. Each index uses
the two dependencies from a single assessment. If the existing solved
bands cannot support both inputs, leave the index unavailable. No new
electrical solve, independent resampling or implicit consent is involved.
See the [live comparison](#phase-722-b-live-comparison).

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

The [workspace](../../src/loudspeakerstudio/application/simulation.py)
resolves load validity, coverage and direction-specific consent before
looking for an electrical response. Matching requires the same project
and version, driven nominal circuit (including source, terminals, losses
and driver assignments), immutable impedance records and every frequency
sample. The current result, measured directions and the last spatial
snapshot can supply a band. The spatial snapshot is checked independently
because it can outlive a conventional refresh. The existing eight-entry
history still handles exact repeats. No additional history is retained.

Driver level, timing, acoustic polarity and horizontal mirroring can
change the acoustic output while leaving this network unchanged. An
acoustic recording can also change the approved grid. Rebind the exact
current circuit metadata when reusing electrical arrays and evaluate
the acoustic request with its own references and permissions. Reuse an
existing complete sum only for the same selected originals and range.
Each reference or compared version keeps its own workspace. Pass the
original project through both refreshes so projecting out inactive
branches cannot change the request identity between them. See the
[fresh-solve comparisons](../../tests/test_electrical_reuse.py).

Measurement alignment and driver angular preparation have a separate
workspace cache keyed by immutable source, reference, grid and actual
target and policy. A component value change can reuse these inputs.
Reapply transfers and recompute pressure sums, spatial metrics and
reports. Changes to measurement inventory, load identity or interpolation
policy discard that preparation. Switching to a new project ID releases both caches.
No application-global cache, worker or diagram refresh was added.

## Validation on the Intel iMac

The [integration fixtures](../../tests/test_live_spatial.py) use a 2.83 V RMS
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

Spatial settings stay local in both project schemas 3 and 4. The earlier
proposal to persist them in the project was superseded. [Schema 4](../development/project-format.md#schema-4)
instead records passive component state overrides.
[Local preferences](../../src/loudspeakerstudio/ui/preferences.py) own three
independent scientific options, all initially false. The E90 key identifies
version 1 of the experiment. QSettings restores the choices across launches,
project loads and version switches. Neither duplication nor file loading
writes these preferences. Reproduce another user's choices separately.
Both visual filters default to Positive and retain their independent
selections. Explicitly hidden Spinorama curves persist separately.
Available-Angle Energy Average starts visible when supported. Only changes
in scientific inputs or requests for missing results start analysis.
Merely opening settings does nothing.

Since [7.4-E](../development/adaptive-sonograms.md), a new generation without visible
spatial consumers skips the desktop sweep. Directivity and Sonogram
request their planes plus shared physical axes. The complete inventory
still determines conflicts. A plane-only publication contains original
and mirrored directions with no aggregate quality report. Spinorama
and explicit spatial analysis retain full coverage and diagnostics.
Revealing another plane or Spinorama can expand the current request
and reuse electrical results and sums. A current superset can survive
a layout change until the next input change.

The GUI updates the conventional reference response, impedance and
phase immediately. It retains immediate measured sweeps up to eleven
directions, covering the legacy compact sweep and range-consent cases.
The typical 13-direction front set and larger sweeps run off the GUI
thread. Every spatial aggregation uses the [single worker](../../src/loudspeakerstudio/application/live.py).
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
request. There is no edit debounce. A 3 ms GUI timer polls completion
only during work. The GUI discards superseded results even on a switch
away and back. The controller withdraws the snapshot and can keep a
[compatible plot](#presentation-during-live-edits) until publication.
Closing stops publication and cancels waiting work. A running calculation
can finish privately.
No worker touches a widget. Plot visibility, sign selection, axes,
geometry, theme and cursor changes leave the scientific inputs alone.

### Presentation during live edits

[Visual continuity](../../src/loudspeakerstudio/ui/live_presentation.py)
requires a previously published picture, a current electrical solution and
a compatible context. A partial set of angles, a restricted measurement
band or a mirrored direction can support a valid plot. Whether the plot
may stay visible is independent of the evidence required to calculate
each sample. The original measurements, symmetry, interpolation and
estimation rules still determine availability and provenance.

Compare the simulation owner, project and version IDs, driver definitions
and settings, recording identities, declarations, scoped permissions,
polarities, nodes, ground, component types, terminals, assignments, source,
inactive components, reference direction, spatial settings, range reduction
and exact electrical grid. Exclude only nominal resistance, inductance,
capacitance, DCR and ESR from the circuit comparison. A context break
revokes retention even if the user switches back before completion.
Resolving queued edits for a menu or layout change preserves compatible
panels that stayed mounted. Retired panels release their pictures.

The controller increments its generation on each new request. An occupied
eligible panel retains its plotted layers with the earlier generation ID.
The old spatial snapshot, numerical menu data and details are withdrawn.
A.1 preserves the enabled Curves button for compatible changes, including
an intentionally hidden selection. Only keys and names are needed for
pending preferences. The menu closes on a state change and rebuilds on
demand. A pending menu offers no previous diagnostics or details. Changes
to visibility apply on publication. Genuine availability and permissions
continue to come from current results.
Inspection drops hit testing, cursor readings, highlights and tips even on
theme or range changes. Current plots remain interactive. The accessible description
reports the pending state immediately. A static **Updating…** label appears
only if a replacement is still pending 500 ms after the last relevant edit.
A new edit hides the label immediately and restarts the delay, even during
a single event-loop turn. An intermediate directional frame, a deferred
Spinorama expansion and the sonogram raster stage keep the same deadline.
Each visible plot clears its own indication when its current result arrives.
A compatible image can remain visible with inspection and export disabled.
A new context discards incompatible content. Errors and genuine no-data
messages bypass the delay. The timer never starts or schedules a calculation.
Publication, retirement, failure and invalidation end retention. A new
instance starts without a previous image. Only the worker result accepted
by the existing scheduler can restore the spatial snapshot. Presentation
data never supply simulation, project storage or numerical output.

A unique original 0° with a complete current system sum, matching active
drivers, full coverage, consistent distances and no special permissions
can supply the other plane immediately. Preserve the shared measured
axis label, pressure scale and phase. A whole pending sweep can still
wait together where more directions are needed. Conflicting or duplicate
physical axes bypass the shortcut. Missing evidence, a pending check and
a genuinely empty plane have different presentations. No vertical
off-axis observation is inferred from horizontal data.

[Curve identification](../internal/ui-design-guidelines.md#delayed-curve-identification)
respects the same inspection boundary. Withdrawal cancels pending and
visible labels. A mirrored system direction retains its provenance even
when the original trace is hidden. Future [enclosure integration](../internal/enclosure.md#signal-path-and-validation)
must invalidate dependent requests when a linked variant changes.

### Checking intermediate paints

The [paint regression](../../tests/test_live_frames.py) holds back the worker
while Qt handles wheel steps and draws the plot area. It samples rendered
pixels inside the axes on each plot composite, checks the legend, axes,
geometry and placeholder, then compares the final picture with a fresh
render. The paint hook never requests another paint. Test data include
horizontal measurements every 15° from 0° to +90° with automatic driver
symmetry, unequal coverage, band limits and a second plane.

In Alpha 4 the original-only check rejected a whole publication when one
direction came from driver symmetry. The next edit could then remove curves
and rasters before the replacement arrived. Delaying the pending text left
the cleared plot visible. In a native Intel Mac replay of 24 wheel steps on
the horizontal-only two-way case, 38 of 49 horizontal sonogram paints were
empty at `061b3c3`, compared with 0 of 11 after retention. Removing the
extra clears also removed redundant paints. These counts describe Qt plot
composites. Repeat with a physical wheel during display acceptance.

A failed electrical solve preempts even a running directional update.
The failure diagnostic stays visible when that worker finishes. Only a
full spatial report can supply aggregate metrics to Spinorama.

### Reuse of measured originals

The worker receives a private copy of the workspace direction map.
Its values are immutable. Never accept arbitrary display curves or a
caller-provided sweep as evidence. Refresh invalidates entries on changes
to the electrical solve, driver settings or effective polarities. After
normal spatial planning, check the exact solve object, direction, project,
version, scoped circuit, impedance and recording identities, component
set, declaration and reference evidence, full frequency grid and band.
Require a complete original system sum. This preserves calibration,
relative-level and phase semantics, complex individual responses and
all diagnostics. Driver interpolation, conflicting axes, special range
consent and distinct-radiator permissions bypass this additional reuse.
Other bands and failed checks continue through independent preparation.
The existing reference-axis shortcut and scientific kernels are unchanged.

In the seven-angle three-way case, seven sums now cover both paths.
On a cold request, 21 immediate recording preparations remain and 18
additional spatial preparations disappear. Warm spatial preparation was
already cached. All seven read-only system level buffers are now shared
between these paths, up from one. Sharing preparation across subsequent
electrical edits would need a separate lifecycle for range and reference
changes. No such cache or broader copy removal was introduced.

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
[the analytical fixtures](../../tests/test_live_spatial.py) with their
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
including Qt and multiple fixtures. A [blocked-worker test](../../tests/test_spatial_workspace.py)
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

## Phase 7.2.2-B live comparison

Apple Silicon, Python 3.13.18, Qt 6.12.1 Offscreen, 1440 × 900. Compare
3ea7f04 to the working implementation with the same serialized projects,
component IDs, fresh local settings and warmed windows. The 7 inputs are
H+ at 15° intervals through 90°. The 13 inputs add V+ with both plane
symmetries and E90 enabled. The 70 inputs are complete. All other cases
leave the three options off. Values are **median / P95 / maximum in ms**.

### Restricted calculation only

On an already assessed 958-frequency report, five warm-ups then 50 calls
to `partial_metrics` per cell. The baseline had no such stage. This
includes all six decisions, calculations and quality records. It excludes
network, interpolation, event scheduling and rendering.

| Ways | 7 | 13 | 70 |
| --- | ---: | ---: | ---: |
| 1 | 0.966 / 1.027 / 1.093 | 1.639 / 1.714 / 1.808 | 0.315 / 0.333 / 0.369 |
| 2 | 1.017 / 1.170 / 1.501 | 1.794 / 2.146 / 2.207 | 0.320 / 0.339 / 0.393 |
| 3 | 0.995 / 1.048 / 1.099 | 1.735 / 1.931 / 2.110 | 0.333 / 0.352 / 0.405 |
| 4 | 1.014 / 1.119 / 1.160 | 1.798 / 1.901 / 1.913 | 0.345 / 0.371 / 0.412 |

Profiling found repeated log-energy reductions in the index calculation.
Keeping the immutable correction from each mean before adding its peak
reduced initial 7/13 input medians of about 2.2/4.9 ms. The existing
centered calculation remains available for means without the stored term.
[Reference checks](spinorama.md#evidence-and-limits) verified identical
existing outputs. Complete coverage skips the redundant partial curves.

### Rapid editing and overlapping requests

Five bursts of eight E24 steps on L0 per case, down on steps 1, 4 and 7,
otherwise up. Process events after each step without waiting for the
worker. Edit measures the synchronous callback. Settle measures from the
last edit through publication and three event passes. Grab measures a
separate capture of all six panels after each burst. Worker times span
the background request including thread scheduling. Depending on
replacement, 15 to 40 jobs completed per 40 edits. The last published
curves matched a fresh calculation exactly. These intervals overlap
and cannot be summed.

| Ways / inputs | Edit before | Edit after | Settle before | Settle after |
| --- | ---: | ---: | ---: | ---: |
| 1 / 7 | 13.06 / 13.64 / 14.64 | 13.35 / 19.38 / 26.58 | 51.11 / 54.03 / 54.08 | 54.17 / 59.64 / 60.88 |
| 1 / 13 | 9.69 / 13.06 / 13.18 | 10.06 / 12.57 / 12.84 | 63.28 / 66.68 / 67.29 | 56.44 / 65.44 / 66.42 |
| 1 / 70 | 11.76 / 14.75 / 16.18 | 11.85 / 14.42 / 15.61 | 129.51 / 134.61 / 135.73 | 121.14 / 123.06 / 123.50 |
| 2 / 7 | 17.40 / 18.47 / 19.43 | 17.47 / 18.67 / 19.88 | 58.36 / 58.79 / 58.84 | 58.10 / 59.24 / 59.32 |
| 2 / 13 | 11.86 / 17.48 / 19.35 | 12.64 / 17.04 / 17.35 | 63.84 / 76.56 / 79.05 | 68.46 / 75.63 / 77.41 |
| 2 / 70 | 16.28 / 21.25 / 21.85 | 16.03 / 20.36 / 21.20 | 149.93 / 156.65 / 156.83 | 136.29 / 141.04 / 141.21 |
| 3 / 7 | 25.67 / 27.86 / 27.97 | 25.51 / 27.27 / 28.04 | 74.65 / 79.05 / 79.75 | 76.95 / 79.60 / 79.68 |
| 3 / 13 | 16.20 / 24.52 / 26.30 | 16.13 / 25.08 / 25.44 | 80.22 / 98.10 / 101.37 | 80.49 / 83.56 / 84.23 |
| 3 / 70 | 25.52 / 31.62 / 32.89 | 25.13 / 32.39 / 35.25 | 188.53 / 194.95 / 195.39 | 193.56 / 198.18 / 198.49 |
| 4 / 7 | 31.82 / 33.71 / 33.96 | 31.89 / 33.11 / 33.64 | 83.19 / 83.71 / 83.77 | 84.22 / 85.43 / 85.49 |
| 4 / 13 | 19.74 / 29.43 / 29.73 | 19.84 / 29.68 / 30.18 | 84.99 / 85.64 / 85.77 | 84.54 / 111.27 / 117.80 |
| 4 / 70 | 31.08 / 36.82 / 39.80 | 30.80 / 40.55 / 73.40 | 221.00 / 222.43 / 222.69 | 218.96 / 227.13 / 229.12 |

| Ways / inputs | Worker before | Worker after | Grab before | Grab after |
| --- | ---: | ---: | ---: | ---: |
| 1 / 7 | 27.30 / 35.48 / 36.79 | 7.01 / 37.11 / 37.58 | 3.87 / 4.03 / 4.05 | 4.36 / 4.55 / 4.59 |
| 1 / 13 | 33.28 / 56.60 / 57.94 | 35.50 / 56.97 / 57.32 | 9.97 / 10.03 / 10.03 | 10.01 / 10.15 / 10.17 |
| 1 / 70 | 96.58 / 125.30 / 126.17 | 93.50 / 118.46 / 120.58 | 19.18 / 20.34 / 20.58 | 19.22 / 19.46 / 19.49 |
| 2 / 7 | 7.69 / 39.84 / 40.08 | 8.82 / 40.45 / 41.47 | 3.79 / 4.27 / 4.38 | 4.25 / 4.51 / 4.58 |
| 2 / 13 | 37.33 / 63.51 / 63.96 | 36.95 / 57.55 / 61.01 | 10.08 / 10.88 / 10.89 | 9.85 / 10.36 / 10.41 |
| 2 / 70 | 118.33 / 151.47 / 165.86 | 114.07 / 138.78 / 141.87 | 20.39 / 23.10 / 23.30 | 19.76 / 20.84 / 20.86 |
| 3 / 7 | 11.46 / 45.69 / 48.47 | 12.65 / 46.99 / 49.63 | 4.10 / 4.73 / 4.86 | 4.50 / 5.27 / 5.42 |
| 3 / 13 | 46.30 / 63.39 / 68.59 | 45.93 / 60.95 / 63.50 | 10.83 / 15.52 / 16.05 | 10.57 / 13.22 / 13.79 |
| 3 / 70 | 159.05 / 209.99 / 217.12 | 157.83 / 198.91 / 225.48 | 20.31 / 25.46 / 26.42 | 20.39 / 25.23 / 26.20 |
| 4 / 7 | 13.52 / 49.56 / 51.11 | 14.57 / 50.78 / 51.44 | 4.18 / 4.71 / 4.80 | 4.52 / 4.70 / 4.74 |
| 4 / 13 | 49.53 / 69.11 / 73.70 | 51.09 / 66.10 / 72.54 | 10.97 / 11.20 / 11.22 | 10.94 / 11.18 / 11.20 |
| 4 / 70 | 182.54 / 234.94 / 236.81 | 178.53 / 216.04 / 217.14 | 21.12 / 23.09 / 23.30 | 21.10 / 26.13 / 27.12 |

### Project and version replacement

For three ways, alternate two versions four times before waiting, six
bursts. For project replacement open the two-way and then the three-way
file without waiting between opens, five pairs. Include publication and
check the final version or project identity.

| Ways / inputs | Versions before | Versions after | Projects before | Projects after |
| --- | ---: | ---: | ---: | ---: |
| 3 / 7 | 139.30 / 140.57 / 140.85 | 142.01 / 143.51 / 143.76 | 105.13 / 106.16 / 106.26 | 114.85 / 115.11 / 115.16 |
| 3 / 13 | 136.69 / 141.47 / 142.72 | 137.48 / 138.71 / 138.88 | 136.47 / 137.01 / 137.13 | 137.25 / 137.40 / 137.42 |
| 3 / 70 | 277.16 / 282.22 / 282.87 | 269.48 / 273.31 / 274.15 | 326.67 / 350.04 / 350.68 | 323.34 / 326.88 / 327.01 |

### Interpreting variability

The first comparison saw a 73.40 ms four-way full-set edit and a
117.80 ms four-way front-set settle. Reversing run order for one and
four ways with ten bursts gave a 41.68 ms full-set edit maximum versus
59.30 before, but the four-way front-set settle maximum reached
139.72 versus 86.36 ms. That run also showed longer tails in event
processing and capture. A focused repeat with 30 bursts (240 edits per
build, four ways, 13 inputs) measured the following.

| Interval | Before | After |
| --- | ---: | ---: |
| Edit | 19.22 / 29.39 / 34.68 | 19.24 / 29.32 / 29.94 |
| Edit including event processing | 42.40 / 49.06 / 62.67 | 43.29 / 50.06 / 64.62 |
| Worker | 48.85 / 71.75 / 82.53 | 49.86 / 68.63 / 80.26 |
| Settle | 85.18 / 95.28 / 95.57 | 86.02 / 94.16 / 95.12 |
| Grab | 10.94 / 11.55 / 11.72 | 10.98 / 11.34 / 11.62 |

178 versus 177 worker jobs completed. The longer run did not reproduce
the earlier large spikes. The short runs have few tail observations and
variable overlap. Their worst cases remain relevant for native review.
No consistent large callback slowdown emerged. Offscreen timings cannot
establish perceived latency on a physical display. Check rapid edits,
wiring and project changes under normal native display load.
