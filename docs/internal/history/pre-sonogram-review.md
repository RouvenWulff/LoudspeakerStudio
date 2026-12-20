# Memory and performance before sonograms

**Apple Silicon, December 2026.** Automated validation passed. The owner
reported no issues during a native smoke test on the Apple Silicon
MacBook Air. The extended native review remains pending.

Retain lazy reuse of the six diagram types in six positions. The initial
cost is real. Repeated switching showed no growing population of live
diagram objects or plot images. Three separate retention problems were
reproducible at version or window boundaries. The corrections leave
calculations, tolerances, diagram selection and rendering unchanged.

## Measurement protocol

Compare a clean export of `420156362673293d99ac80534178ace807a0580b`
with the working tree in separate processes using the same project
environment on ARM64 macOS 15.3.2, Python 3.13.18 and PySide6 6.12.1.
Use temporary INI settings for each window except for deliberate restart
checks. Keep scripts, output and private project copies outside the
repository. Use synthetic inputs for [permanent tests](../../../tests/test_resource_lifecycle.py).

- Run Qt Offscreen at 1× in a 1440 × 900 logical window. Use the
  [two-way example](../../../src/loudspeakerstudio/dev_schematic.py) with a series
  resistor and synthetic 8 Ω drivers. Supply 121 samples per response,
  horizontal 0° through 90° in 15° steps, with horizontal reflection
  enabled. Wait for the spatial worker to settle.
- Starting with the default grid, select each kind in all six positions
  in turn, starting with phase and ending with SPL. Skip unchanged
  assignments. Deliver events after every change. Stop after 278 cycles
  of 36 actual changes. Sample after each selected interval and again
  after four event passes and explicit Qt DeferredDelete delivery.
  Compare matching layouts. Count application widgets, window QObject
  descendants, PyQtGraph ViewBoxes, plot scene items, frequency link
  receivers, inactive resources, cached pixel bytes and worker state.
- Read RSS and physical footprint via Mach task VM information and
  allocator counters via `malloc_zone_statistics`. Use decimal MB.
  These measures overlap. The allocator's reported capacity sometimes
  falls below its used count, so avoid inferring free memory from them.
  Run Python tracing, explicit cyclic collection and Apple heap inspection
  separately. Normal operation uses the usual Python and Qt lifetimes.
- Compare a separate Cocoa run at 2× with `WA_DontShowOnScreen`.
  Verify the window remains open and the snapshot is present at every
  checkpoint. This exercises the macOS Qt plugin and device scaling.
  The hidden run cannot measure visible presentation, compositor costs
  or native input.

## Switching results

Baseline Offscreen, after draining events. The last column is elapsed
milliseconds per selection including event delivery in the preceding
sample window. Timing columns throughout use median / P95 / P99 / maximum
for large samples, with linear percentile interpolation. Small samples
omit P99. The figures describe this machine and carry no CI thresholds.

| Changes | RSS MB | Footprint MB | Used MB | Capacity MB | N | Selection ms |
| ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 0 | 202.18 | 133.60 | 66.22 | 75.50 | – | – |
| 36 | 247.81 | 178.74 | 108.72 | 93.32 | 36 | 13.04 / 18.46 / 18.80 |
| 360 | 267.40 | 178.54 | 108.11 | 121.63 | 180 | 7.53 / 12.75 / 12.96 / 28.03 |
| 1,800 | 289.28 | 182.37 | 109.29 | 142.61 | 720 | 8.25 / 13.78 / 14.44 / 25.68 |
| 3,600 | 287.97 | 186.37 | 111.31 | 141.56 | 1,800 | 8.07 / 13.72 / 14.57 / 80.00 |
| 7,200 | 276.04 | 191.61 | 115.61 | 142.61 | 1,800 | 8.15 / 13.53 / 14.48 / 15.35 |
| 9,000 | 276.10 | 191.76 | 117.61 | 142.61 | 1,800 | 8.22 / 13.74 / 14.71 / 32.88 |
| 10,000 | 277.99 | 191.02 | 118.23 | 142.61 | 1,000 | 8.84 / 14.80 / 15.67 / 67.58 |
| 10,008 | 277.99 | 191.02 | 119.30 | 142.61 | 8 | partial interval |

The first 36 changes took the window from six to 36 diagram instances
and the application from 865 to 2,845 widgets. At 360 and 10,008 changes
there were 2,610 window descendants, 46 ViewBoxes, 768 plot items,
36 frequency link receivers, seven cached spatial sums and six plot
pixmaps (2.52 MB). The 30 idle instances held no curves, layers,
inspection series, plot images or highlight images. At 10,000 the mixed
layout had 750 items. At 10,008 the active and drained used counters
were 119.31 and 119.30 MB. Pending deletes cannot explain most of the
rise. Later selection windows were modestly slower than the earliest
warm windows, with variation in both directions. The post-change check
at 1,080 had the same counts and 7.55 / 12.70 / 12.92 / 12.99 ms for
360 changes, against 7.50 / 12.60 / 12.87 / 44.82 ms before.

### Independent checks

- Repeating the [earlier single-position experiment](../../development/architecture.md)
  from 360 to 3,600 gave 1,196 widgets and 17 ViewBoxes throughout.
  Used rose from 74.48 to 80.42 MB at 108.00 MB capacity, close in
  pattern to the earlier 77.7 to 82.1 MB observation.
- With all positions and explicit collection, used still rose from
  108.77 to 112.80 MB between 360 and 3,600. In another process
  `tracemalloc` at depth two reported 7.43 to 7.61 MB from 360 to
  1,080, including the cost of retaining the comparison snapshot.
  NumPy's traced domain was 300,018 bytes at both checkpoints.
- Apple `heap --noContent -s -z` inspected the paused test process after
  event delivery and diagnostic collection. At 360, 3,600 and 10,008
  the default zone contained 368,181 / 368,167 / 368,084 live blocks
  and 105.617 / 105.622 / 105.582 MB. Each had 39 QGraphicsView,
  39 QGraphicsScene and 77 QPixmap wrappers. The same process reported
  108.04 → 119.05 MB used through the allocator statistics API.
- Hidden Cocoa at 360 → 3,600 kept 3,300 widgets, 46 ViewBoxes and
  six images (10.29 MB). RSS was 425.33 → 437.96 MB, footprint
  201.94 → 203.71 MB and used 166.55 → 167.50 MB. The last 1,800
  changes took 12.23 / 19.68 / 20.53 / 31.01 ms.

The live heap and retained objects support bounded reuse. Allocator
accounting and retained pages are plausible contributors to the rising
counters. Their precise contributions remain unknown. The heap census
cannot exclude growth in other VM regions, graphics drivers or untested
workloads. No evidence justifies periodic collection or cache eviction.

## Ownership and editing

The following paired checks isolated three defects.

| Boundary | Before | After |
| --- | --- | --- |
| Saved project with two versions, 50 duplicate/delete and 50 create/delete cycles | 102 viewport entries in memory and in settings | 2 in each |
| Keep the session after accepted close, schedule window deletion and collect | Bound callback retained the window and 56 widgets | Callback detached, window gone and zero widgets |
| Hold the controller while a delayed worker finishes after close | Completed future held the obsolete snapshot | No future on the controller and no sampled snapshot after completion |

The canvas keeps draft views while switching versions. Only IDs present
at open or successful save are eligible for local persistence. Deleting
a draft removes its visit before the next save. Existing on-disk keys
may still serve earlier project copies and are left intact. Closing
detaches only the closing window's own callback after approval. Rejected
close keeps the session active. Shutdown invalidates pending publication,
detaches caches, cancels queued work and drops the controller's handle.
A running computation finishes on its detached input without blocking close.

- The version test included switching and driver reassignment. Another
  50 cycles switched workspaces, created a blank project and reopened
  the fixture. In 12 additional replacements per build, no sampled old
  project, version, measurement, simulation, result, electrical response
  or spatial snapshot identity survived a blank replacement and diagnostic
  collection. Weak references alone cannot probe all slotted model types.
- Over 50 window lifetimes, some wrappers survived deferred deletion
  until Python collected cycles. Four sampled window references remained
  at the final pre-collection checkpoint after the change. After collection
  there were zero sampled windows, diagrams, controllers or live workers,
  zero widgets and zero ViewBoxes. This differs from the earlier retained
  session callback which survived collection.
- Ten delayed bursts per build combined 11 edits with a version change,
  diagram replacement and project replacement. At most one job ran with
  one latest replacement pending. Five closes interrupted delivery. Five
  runs settled on the current project and version. All executor threads
  terminated after release, leaving the main Python thread. Tests also
  compare the newly published metrics with independent fresh calculations
  at [project and version boundaries](../../../tests/test_live_presentation.py).
- The mixed editing run used six SPL, six Spinorama and six Directivity
  views before settling on pairs of SPL, Spinorama and horizontal
  Directivity. Unlink one SPL and set its own limits. Show one Spinorama
  as DI only. Alternate six wheel steps, exercise inspection and linked
  limits, introduce a real current-balance failure and restore the valid
  project. Resize, move the splitter and switch theme every fourth cycle.
  Reset the layout and restore the mixed grid every tenth cycle.
- Both builds coalesced 840 submissions into 420 jobs over 105 cycles.
  At cycles 5, 52 and 105 both had 1,860 widgets, 476 plot items, 21
  frequency receivers, seven spatial sums, no stale inactive plots and
  zero sampled obsolete SPL arrays. After the changes RSS rose from
  279.61 to 362.02 MB while footprint moved through 184.24, 166.37
  and 196.14 MB. Different sizes and themes complicate comparisons.
  There was no matching growth in retained plots or sampled arrays.

## Interaction timings

Elapsed ms using a monotonic clock with event processing, including
publication for bursts and recovery. Each run discarded five warm-ups
per operation. The schematic run used a routed series pair in a
1440 × 1000 window, actual pointer events for selection and dragging,
and session commands for wire creation and deletion.

| Operation | N per build | Before median / P95 | After median / P95 / P99 / max |
| --- | ---: | --- | --- |
| Six E-series steps | 100 | 143.53 / 149.30 | 142.08 / 147.91 / 155.95 / 158.39 |
| Curve highlight | 100 | 1.31 / 1.42 | 1.31 / 1.47 / 1.51 / 1.52 |
| Measurement Cursor | 100 | 1.76 / 1.93 | 1.75 / 1.94 / 2.20 / 2.81 |
| Linked scroll and upper limit | 100 | 18.26 / 18.97 | 18.02 / 19.13 / 19.56 / 20.78 |
| Enter invalid state | 100 | 33.70 / 35.42 | 33.07 / 35.28 / 36.59 / 37.06 |
| Recover valid results | 100 | 83.44 / 88.07 | 82.76 / 91.35 / 101.71 / 107.51 |
| Resize, splitter and theme | 22 | 110.64 / 113.23 | 108.98 / 115.63 / – / 117.95 |
| Hover and select wire and component | 100 | 7.69 / 8.04 | 7.50 / 7.72 / 8.19 / 8.93 |
| Move out and back | 100 | 8.92 / 9.29 | 8.59 / 8.82 / 9.30 / 34.33 |
| Rectangle and group round trip | 100 | 9.25 / 9.76 | 8.87 / 9.12 / 9.31 / 12.07 |
| Create and delete wire | 100 | 11.95 / 12.52 | 11.53 / 11.87 / 12.26 / 34.53 |

First / last 20 post-change medians were 142.23 / 142.57 ms for
bursts, 1.78 / 1.79 for the cursor, 18.10 / 18.03 for axes and
8.97 / 8.85 for group moves. Recovery P95 rose from 88.51 to
93.78 ms across these two small windows. The results show intermittent
long operations without sustained deterioration across editing tasks.

Separately, invalidate all six plot images and grab the mixed diagram
workspace, then grab it again with caches populated. After eight warm-ups
and over 100 pairs, the first capture took 15.20 / 15.64 / 24.64 /
53.36 ms before and 15.79 / 17.80 / 18.33 / 18.61 after. The cached
capture took 1.31 / 1.44 / 1.48 / 2.04 and 1.39 / 1.74 / 2.00 /
2.27 ms respectively. These include the Qt copy. The image caches
remain effective. A single pair of runs cannot establish the cause of
the small increases. The rendering code is unchanged.

### Curve identification

The [earlier full-suite observation](../../development/error-presentation.md) included a
526 ms return from a nominal 170 ms wait. Repeat the two-pointer-event
sequence in 24 fresh windows, alternating themes and waiting for worker
completion. Time the initial grab separately. In 12 windows also drain
deferred deletion and run a 1 ms event loop before timing the hover.

| Preparation | N | Second event and settling, ms | 550 ms callback, ms |
| --- | ---: | --- | --- |
| Ordinary processing | 12 | 175.23 / 181.09 / 181.15 | 551.35 / 551.98 / 552.13 |
| Additional drain | 12 | 173.30 / 180.99 / 181.06 | 551.51 / 551.99 / 552.07 |

No early label, timer replacement, duplicate identification or busy
worker was observed. Maximum thread CPU through the second event was
2.19 ms. The initial grab reached 6.86 ms. These isolated runs cannot
attribute the earlier stall to a particular queued event, worker, paint,
collection or scheduler delay. Keep the existing event isolation, wait,
timer and [functional assertions](../../../tests/test_visual_refinements.py).

## Solver and cache timings

Use the 958-point application grid and pre-resolved impedances. The
private verification cases use measured loads, including a reconnected
lead for the case without C5. Synthetic fixtures use 8 Ω loads and
filtered paths. Time 120 calls to `solve_network` after six warm-ups
per case and build. Measure correction time inside the total. Record
wall, thread CPU and process CPU separately.

| Circuit | Before ms | After ms | After correction median / P95 ms |
| --- | --- | --- | --- |
| Two-way | 6.88 / 7.06 / 7.15 / 7.23 | 6.89 / 7.01 / 7.07 / 7.12 | no refinement |
| Private without C5 | 14.26 / 14.52 / 14.72 / 14.96 | 14.26 / 14.49 / 17.98 / 41.64 | no refinement |
| C5 10 µF | 17.65 / 17.94 / 18.07 / 19.25 | 17.73 / 18.03 / 32.22 / 47.38 | 1.08 / 1.14 |
| C5 1 µF | 18.94 / 19.21 / 19.99 / 37.76 | 18.96 / 19.31 / 20.93 / 21.76 | 2.32 / 2.48 |
| Three-way | 6.85 / 7.00 / 7.04 / 7.06 | 6.87 / 7.05 / 7.11 / 7.13 | no refinement |
| Four-way | 8.69 / 8.90 / 9.00 / 9.24 | 8.54 / 8.72 / 8.82 / 8.84 | no refinement |

The 41.64 ms call used 19.41 ms of thread and process CPU. The
47.38 ms call used 27.51 ms of thread CPU and 27.52 ms of process
CPU, with 14.66 ms elapsed inside refinement. The original 1 µF maximum
here took 30.92 ms CPU for 37.76 ms elapsed. Delays affect different
cases and sometimes occur without refinement. Scheduling or waiting
can explain part of the excess. CPU work also varied. The precise
source remains unresolved. The [scientific correction](../../science/current-balance.md)
and all acceptance rules remain unchanged.

Post-change timings below separate repeated workspace refreshes (160),
fresh session plus refresh (32), coherent summation within those fresh
refreshes (32), cached spatial requests (120) and first spatial requests
after electrical refresh (24). Warm up five calls, or three for first
spatial requests. Use the same project and default settings for each
pair. The columns give median / P95 ms and overlap in scope.

| Circuit | Cached refresh | Fresh refresh | Coherent sum | Cached spatial | First spatial |
| --- | --- | --- | --- | --- | --- |
| Two-way | 0.08 / 0.08 | 8.17 / 8.27 | 0.40 / 0.42 | 0.10 / 0.11 | 6.47 / 6.77 |
| Without C5 | 0.18 / 0.20 | 15.76 / 16.02 | 0.46 / 0.50 | 0.23 / 0.24 | 7.08 / 7.67 |
| C5 10 µF | 0.19 / 0.21 | 19.30 / 19.53 | 0.47 / 0.50 | 0.24 / 0.25 | 7.11 / 7.46 |
| C5 1 µF | 0.19 / 0.21 | 20.44 / 20.69 | 0.48 / 0.51 | 0.24 / 0.25 | 7.13 / 9.46 |
| Three-way | 0.09 / 0.10 | 8.85 / 9.14 | 0.86 / 0.89 | 0.11 / 0.12 | 9.65 / 10.06 |
| Four-way | 0.09 / 0.10 | 11.16 / 11.47 | 1.10 / 1.18 | 0.13 / 0.14 | 11.51 / 11.91 |

The slowest fresh 1 µF spatial calculation took 25.87 ms in this series.
For numerical comparisons use the same serialized fixture in both
processes. Independently generated synthetic projects have different
identities and produced different raw hashes. With identical inputs,
branch-current bytes and all eight available metric level arrays matched
for each synthetic fixture. Branch-current bytes matched for all three
private cases. The separate private regression matrix passed 93/93
both during development and at the checkpoint. In 27 freshly wired
cases the maximum ratio of current imbalance to its allowed bound
changed by at most 9.22 × 10⁻⁸. Varying only the node order reproduced
both sets of ratios. The overall maximum stayed below one in both runs.
No private data is distributed with the project.

## Movement preference

The [two toolbar choices](../../user-guide/schematic-editor.md) use the existing window
settings. At this checkpoint, missing and unsupported values selected
Keep connections. [Alpha 2](../../user-guide/schematic-editor.md) changes the fallback
to Disconnect on move and preserves both explicit preferences.
Three separate Offscreen processes sharing only an isolated INI restored
Keep, Disconnect and Keep in sequence. [Wired drag tests](../../../tests/test_movement_preference.py)
exercise the resulting connections in both modes and their inversions.
The toolbar remains the default while the drag preview shows the effective
action. The context menu has no separate move command in this revision.

Offscreen, tapping Alt alone during a stationary drag can transfer focus
to the menu bar and cancel the drag through existing focus handling.
With pointer movement while Alt is held, releasing it restored the chosen
mode during the drag. Neither sequence writes a different preference.
Check native Option and other platforms separately.

## Recommendation for Phase 7.3-B

Preserve independent assignment and settings in all six slots. Adding
horizontal and vertical sonograms could raise the lazy instance limit
from 36 to 48. Keep inactive instances lightweight. Release their raster,
overlay and data references on retirement and measure all 48 combinations
before deciding whether widget lifetime needs a different policy.

Share immutable scientific data for identical project, version, input
generation and angular settings. Keep plane, limits, normalization and
color presentation scoped to each plot. Invalidate changed calculations
on edits and reject stale publication. Theme, scale, size or palette
changes should invalidate affected pixels without rerunning the solver.
Keep expensive numerical preparation off the GUI thread with bounded
pending work. Keep Qt widget and pixmap operations on the GUI thread.

Budget pixels explicitly. At four bytes per pixel a 1200 × 800 logical
image at 2× consumes 15.36 MB. Six consume 92.16 MB before overlays,
intermediates or simultaneous old and new frames. Check whether a plot
cache duplicates a complete raster. Measure peak and settled memory on
repeated resize, publication and retirement. No sonogram infrastructure
or Performance Optimization B is included here.

## Native acceptance

The following checklist remains open for the extended review after the
successful smoke test.

1. Restart after selecting each movement mode. Move a wired component,
   hold and release Option during motion, cancel and inspect actual wires.
   Check the context menu and a stationary Option tap.
2. Switch projects, versions, workspaces and themes. Reset Diagram Layout.
   Confirm the mode survives and that zoom and pan return per saved version.
3. Alternate six identical and mixed diagrams, linked and detached limits,
   DI-only, cursor, hover labels and splitter changes on the Retina display.
4. Edit rapidly, enter and recover from a simulation error, switch project
   and close during recalculation. Check for late curves, hangs or lingering
   processes. Observe footprint after settling in a repeated layout.
5. Record native behavior separately. Intel macOS, Windows and Linux remain
   unverified by this investigation.
