# Interactive performance and regression checks

## State and work

- ProjectSession commits relative wheel steps in order. Verify the last
  component value, undo history, primary results and the last spatial job
  independently. Keep the original result resolution, diagnostics and the
  delayed progress indicator. Publish the first response
  immediately when a gesture begins or the source switches between a numeric
  field and the schematic. Within one event turn repeated steps from the
  same source and gesture can share the last update. Only a continuing
  schematic wheel gesture can yield a short 8 ms timer interval while
  directional or raster work is pending. Later steps cannot extend it.
  The event loop may deliver the timer later under load. Test
  cancellation on navigation, version change and shutdown.
  Run tests/test_wheel_frames.py and the neighboring
  spatial and sonogram tests.
- SimulationPlots reuses the visible slot for the same quantity. It updates
  available choices and restores single-system contributions independently
  from multi-system choices. When a Cabinet response changes principle,
  retire its old legend, menu, event filters and range notification before
  binding the matching settings. Retire a mismatched panel. No pool of hidden
  diagrams is needed. The comparison stores one response per visible
  chamber. Selected and unselected inputs converge after alignment, volume,
  port and electrical preparation. Keep geometry errors and all assigned
  driver definitions in the key. Legacy radiator messages depend on cabinet
  ownership. Re-evaluate those separately.
- A change of input voltage affects all visible acoustic variants. A local
  volume change affects the edited chamber. Test both with a populated
  comparison, then undo, redo, switch principles and restore custom axes.
  Check the labels, curves, cursor, selection and exported chart as well as
  the numerical response. See tests/test_panel_reuse.py.
- Preserve the original measurement bytes. The fast decimal path is limited
  to an established decimal point and a bounded ASCII form. Retain the full
  diagnostics for ambiguous, extreme and invalid inputs. Compare field values,
  error positions and physical angles. Verify component polarity, delay,
  reference, phase turns, opposed drivers, nulls and both angle planes.
  See tests/test_field_optimization.py and tests/test_measurement_quality.py.
- Recheck invalidated or removed Qt owners in isolation. Count actions and
  submenus after repeated popup, keyboard dismissal, selection and context
  changes. Test one activation per command and the destruction of the first
  menu generation. Include the accessible interface after widget destruction.
  Use tests/test_cabinet_lifecycle.py and tests/test_driver_workspace.py.
- Keep the [edit budget](project-format.md) exact near both limits and compare
  the bytes of all reloaded members. Include driver identity and schema
  transitions. See tests/test_edit_budget.py.

## Measurement protocol

A version comparison must include that version's own enclosure links in
both its overlay key and the retained view key. Compare a linked version
against an unlinked active one, edit the linked chamber, return to Crossover
and compare to a fresh calculation after undo and redo. An active but hidden
simulation cannot supply contribution settings for a different visible
system. Check this by hiding the port while only one vented system is
visible, then editing a hidden passive radiator design.

Marker placement may reuse one bounded mask of shared solid clearance
strokes. Its key is the serialized transformed path, including subpaths.
Legend, point and narrow limit reservations are recomputed. Verify masks
against a fresh raster after shifts, reordering, removal and resizing.

Start with isolated copies of the release and the candidate. Confirm the
module paths in each process. Use an isolated INI, library and project
destination. Record CPU, display availability, device scale and runtime
versions. Alternate the order of comparable runs. Keep baseline setup,
warm-up count and workload fixed. Exercise the same project population
and 1, 3, 6, 10 and 20 visible variants. Measure wall time at input,
synchronous return, first matching paint and final visible result. For
streams, measure from both the last planned and actual input. Preserve
failures, sample counts and unmatched frames. Report native runs separately.
Do not infer visual smoothness or input device latency from offscreen timing.

Avoid time limits in deterministic regression tests. Use call counts,
identity, byte comparisons, current results and meaningful action outcomes.
For memory measurements distinguish live wrappers from the native object
tree. Repeated recursive enumeration can create Python wrappers. Check the
same workload in a separate process without heap tracing. Report retained
objects and memory growth after warm-up separately from allocator peaks.

## Audit G

Use [disposable storage](test-isolation.md) before opening even the first
window. Audit G compares the verified Audit F snapshot with the integrated
local candidate on the same Intel iMac. The single offscreen coverage run
passed 4,341 tests. Eight deliberate mutations were detected. Historical
reference data, the two seeded directional and frequency-grid suites,
historical projects and fresh render comparisons were checked separately.

- Frequency batches at 256 points or more can use two extra workers and
  the caller. A concurrent batch uses the existing serial path. Keep the
  same sample order, LAPACK operations, conditioning and residual checks,
  error indices and worker drain on failure. See tests/test_frequency_batches.py.
- On actual schematic edits let Qt invalidate the changed labels. During a
  continuing gesture, a superseded directional publication may be skipped
  once. A later completion must be allowed through. Never drop the final
  update. Check fresh data and actual plotted arrays, pauses, intervening
  input and the first step of a new gesture in tests/test_interaction_integrity.py.
- Simulation binds compatible controls by principle and structure. Scope
  retained tuning forms to the workspace. Rebind the current values,
  visibility and editing state. Select a design and its chamber together.
  Check history and changed button art in tests/test_simulation_reuse.py.
  At device ratio 1, comparisons of two to ten systems may cache strokes in
  scene order. Reapplying the same cache mode discards reusable images.
  Recheck the mode on restyling as well as data changes. At 2x and for 20
  systems the measured reuse did not justify the cost. The shared Qt
  cache limit and the independent export path are unchanged.
- Prefer layout-owned removal of obsolete row widgets to transferring a
  native item with takeAt. Keep the export preview's parent reference weak.
  Reuse identical driver icons within a row by category and device ratio.
  See tests/test_native_ownership.py. Count native allocations separately
  from valid and invalid Python wrappers.

Median milliseconds in four interleaved offscreen blocks, F/G/G/F.
Isolated edits wait for completion of the previous update.

| Operation | Audit F | Audit G |
| --- | ---: | ---: |
| Simple crossover to SPL | 38.07 | 21.84 |
| Complex crossover to SPL | 92.96 | 57.58 |
| Complex crossover through both maps | 345.73 | 313.29 |
| One volume | 29.15 | 31.51 |
| Volume among six designs | 59.94 | 42.37 |
| Select among six designs | 45.50 | 31.40 |
| Change principle | 71.82 | 54.99 |
| Change chamber | 59.35 | 57.37 |

Single-volume timings varied between control blocks. The higher G median
has no isolated cause. Controlled startup used three copies with no
application bytecode. The 11 ms difference from F was small relative to
the spread across blocks. Do not compare a cached checkout with a fresh
source extraction.

In the 20 Hz three-way Cocoa probe at 2x with SPL and impedance, all
14 steps appeared in order. Changed SPL buffers per second rose from
9.83 to 13.79, measured from the first scheduled event through the last
matching buffer. Time after delivery of the last event fell from 84.69
to 53.34 ms. Time after its scheduled instant fell from 784.04 to
374.44 ms. With two maps and both direction planes the final SPL buffer
took 90.70 ms after delivery, all six plots 487.64 ms. These are Qt
paint times, excluding display scanout. Continuous 30 Hz output for
arbitrary new values and sub-150 ms full results remain open. OpenGL
changed stroke and text pixels. The tested Metal path retained CPU raster
painting. Neither prototype ships.

After 120 warm-up cycles the integrated run covered 2,464 continuous
cycles in 9,002.58 s (108,416 steps, 1,232 PNG, 1,232 PDF and 2,464 CSV
outputs). USS rose from 229.22 to 271.72 MiB. Qt object counts held
steady across 148 observations. At both native checkpoints Apple leaks
reported zero lost blocks and the heap contained 1,958 QWidgetItemV2
objects. Most of the added live allocation bytes lacked a class name.
The private memory slopes in minutes 10–60, 60–120, 90–120 and 120–150
were +0.243, +0.188, +0.144 and +0.217 MiB/min. No plateau was established.
Track native allocation origins separately before claiming a stable
ceiling. Do not mask the trend with forced collections or cache resets.

## Local engineering results

The following data describe the earlier Audit F checkpoint.

These are observations from one Intel iMac, macOS 15.5, Python 3.13.3 and
Qt 6.12.1. Main comparisons use Qt offscreen. The display was locked for
part of the work. Physical display latency and other platforms remain open.

| Operation | Alpha 11 median (ms) | Local median (ms) | Local P95 (ms) |
| --- | ---: | ---: | ---: |
| Select among six mixed designs | 300.42 | 54.62 | 75.94 |
| Switch principle | 257.26 | 88.80 | 95.87 |
| Edit volume with six designs | 75.81 | 71.48 | 77.56 |
| Switch chamber | 105.56 | 53.51 | 76.57 |
| Repaint unchanged 10 kHz modes | 93.07 | 7.96 | 8.67 |
| Complex crossover first SPL | 104.57 | 87.53 | 92.96 |
| Complex crossover with maps | 413.25 | 317.58 | 334.46 |
| Directional fields in both planes | 144.10 | 104.63 | 116.05 |

At 20 Hz, paired median backlog from the last planned input fell by
99.28% for design selection, 36.84% for volume and 42.51% for schematic
wheel changes. Check the end value and the final pixels separately.
A repeated final value may already be visible without another paint.
Record unmatched timing observations separately.

In 7,205 seconds the final mixed run completed 55,132 instrumented
operations. After warm-up, comparing the first and last 50 samples,
median RSS rose from 512.23 to 581.66 MiB and USS from 245.05 to
275.79 MiB. The traced heap changed by less than 0.01 MiB. There were
3,789 live QObject wrappers, 2,207 widgets, 48 timers and 13 descriptors
at each post-warm-up checkpoint. The control process without heap
tracing ran for 20 minutes. Counting only native children missed invalid
Python wrappers, while recursive enumeration itself could retain wrappers.
Compare counts without enumeration and use weak references to retired
actions. Keep periodic heap dumps out of the measured series where
possible. They can change the process memory curve.
