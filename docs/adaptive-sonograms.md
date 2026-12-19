# Adaptive sonograms and live processing in Phase 7.4-E

The reference is the accepted 7.4-D commit `d7f20c4` on Apple Silicon.
Phase 7.4-E is complete. See [native acceptance](#scientific-checks-and-acceptance).

## What runs on an edit

1. The workspace still validates the active network, solves the common
   electrical response including complex current and impedance, applies
   the driver transfer functions and forms the coherent reference sum.
   Filtered individuals, the total and their phases belong to this same
   response. SPL alone needs these dependencies. Drawing the impedance or
   acoustic phase does not require another solve on this grid.
2. [ResultsController](../src/loudspeakerstudio/ui/results.py) uses the
   mounted diagram positions, including the temporary maximum. With no
   spatial consumer, a new input skips both the immediate measured sweep
   and the spatial worker. Group Delay already runs only for requested
   paths. The old controller requested full spatial analysis even for SPL.
3. Directivity and Sonogram share exact plane sums, including both
   physical axes. Inventory, conflicts and permissions still use the
   original project. Compact sets (up to eleven recorded directions
   overall) keep their immediate plane sweep. Larger sets use the
   [worker](../src/loudspeakerstudio/application/live.py). Measured
   exceptions still go through conventional direction evaluation.
   Apply the existing symmetry policy to valid originals, reserving
   failed angles. Sign filters do not narrow the analysis.
4. Spinorama requests the complete grid, interpolation, common-band
   checks, energy, partial metrics, quality and diagnostic reports.
   Explicit spatial requests retain this behavior. An empty aggregate
   report in a plane-only publication means no aggregate was requested.
   See [live spatial analysis](live-spatial.md).
5. A changed input invalidates older publications. The spatial queue
   holds one running request and the newest replacement. A compatible
   superset can finish or stay current across layout changes. Withdraw a
   queued replacement when its last consumer leaves. Expanding demand
   reuses the electrical responses and original sums on compatible
   grids. The new view waits for missing data. Input changes while
   maximized are resolved against the current project on restore.
6. Only visible sonograms request level fields, colors and optional
   isobars. Each plot owns its overlay and inspection state. Measurement
   Cursor and Data Tips sample the original field directly.

## Display grid

The [raster worker](../src/loudspeakerstudio/ui/sonogram_raster.py)
samples the **complete** measured frequency band logarithmically and
−180° to +180° linearly. This keeps panning inside the field available
without rendering tiles. In each dimension project the entire field into
physical pixels using the current inner view size and device pixel ratio.

- Multiply plot width by pixel ratio and the ratio of field decades to
  displayed decades. Above 960 pixels subdivide each of the 959 original
  intervals once, giving 1919 columns.
- Multiply plot height by pixel ratio and 360° divided by the visible
  angular span. Up to 360 pixels keep 361 rows. Above 360 use 721 rows,
  above 720 use 1081. All grids include both endpoints and 0°.
- The six combinations retain the original sample locations to numerical
  precision. Pixel centers and path vertices use the same physical
  coordinates. No smoothing or extra scientific evidence is introduced.
  The original frequency samples, measured angles, 15° desktop gap
  rule, symmetry, normalization and positive deviations survive. Color
  lookup alone clips levels. Missing samples remain transparent.
  Marching squares excludes invalid corners, failed angles, different
  discrete bands and cells spanning a spectral null between columns.
  Very narrow features can still fall between display samples. Inspect
  the original curves and field for quantitative work.

On resize, device scaling or navigation, Qt immediately scales the
existing picture and paths. A single 80 ms timer coalesces changes across
plots. Moving within a tier or returning to it needs no replacement.
The previous picture stays inspectable for geometry-only changes.
A scientific edit follows the existing [live presentation rules](live-spatial.md#presentation-during-live-edits)
and pauses inspection of retained pixels. Changes to scale, palette and
contours keep their existing option-specific refresh.

[SonogramJobs](../src/loudspeakerstudio/ui/sonogram_jobs.py) keeps one
running numerical batch and the latest request per visible position
(at most six). The field identity, immutable options and size must match
at delivery. Equal views share Qt pixels and paths. One original float64
grid per field, angular mode and size serves different palettes and
normalizations. A batch shares normalized levels and common isobar levels.
Unused grids leave the active cache. Retired plots release their field,
picture and paths. Detached work can finish privately after closing.

Raw values plus RGBA cost about 3.97 to 23.74 MiB per distinct grid and
image pair (12 bytes per pixel). Six distinct maximum pairs would take
about 142 MiB. This estimate excludes temporaries, old images during
replacement, normalized arrays, content-dependent contour paths, Qt
copies, inspection caches and allocator overhead. It is not a process
memory ceiling.

## Measurements

An isolated export of the reference and the working tree used the same
Apple Silicon Mac, Python 3.13.18, PySide6 6.12.1, Qt Offscreen, Fusion, temporary
settings and 1440 × 900 logical window unless noted. No simultaneous test
suite. Each synthetic project used the same serialized input for every
configuration, two to four filtered paths with 70 physical directions
and different driver frequency grids. These controlled fixtures do not
represent all networks. A separate local two-way Anti.Dot check used
seven directions. No private inputs or diagnostic logs are included.

The harness sent alternating wheel steps to the selected inductor
(C5 in the private project), warmed each operation twice and processed
events through final publication and queued paints. Times below are ms.
Medians and descriptive P95 use 12 single edits for two ways, 10 for three
and four ways and eight private edits (median only). Small samples make
tails sensitive to individual stalls. GUI CPU uses the calling thread
through settle. Worker elapsed time overlaps it. Timed sections nest.
Offscreen publication and paint cannot measure monitor latency.

### Component edits

A is permanent SPL, B is the default SPL / Horizontal Directivity /
Impedance, C is the historical SPL / Acoustic Phase / Impedance /
Spinorama / Horizontal and Vertical Directivity grid. D stacks horizontal
and vertical sonograms, E maximizes horizontal, F shows six identical
horizontal views, G alternates planes across six views with independent
scales, Turbo or Classic and 3, 6 or 10 dB contours. M maximizes SPL.

| Ways and view | 7.4-D settle median / P95 | 7.4-E settle median / P95 | E callback median / P95 | GUI CPU median D → E | Spatial worker median D → E |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2 A | 59.89 / 66.17 | 18.11 / 18.47 | 8.43 / 8.69 | 21.57 → 17.87 | 49.84 → 0 |
| 2 B | 79.16 / 81.10 | 55.15 / 56.45 | 13.54 / 13.87 | 36.31 → 35.17 | 51.39 → 27.28 |
| 2 C | 101.14 / 101.86 | 101.56 / 146.75 | 14.88 / 21.46 | 57.23 → 57.40 | 53.56 → 53.99 |
| 2 D | 90.80 / 94.77 | 102.63 / 115.26 | 13.61 / 14.24 | 25.01 → 26.81 | 46.17 → 33.36 |
| 2 E | 74.83 / 75.37 | 77.92 / 78.71 | 12.93 / 13.80 | 21.45 → 22.90 | 45.74 → 21.38 |
| 2 F | 79.10 / 90.51 | 69.04 / 69.77 | 12.73 / 13.20 | 26.05 → 26.35 | 46.25 → 21.49 |
| 2 G | 127.96 / 128.69 | 182.82 / 189.51 | 13.56 / 13.95 | 33.38 → 38.32 | 46.22 → 33.41 |
| 2 M | 65.94 / 76.30 | 18.41 / 19.03 | 8.46 / 8.82 | 22.24 → 18.16 | 50.98 → 0 |
| 3 A | 95.51 / 96.30 | 22.70 / 23.26 | 11.88 / 12.23 | 26.68 → 22.45 | 82.68 → 0 |
| 3 B | 111.63 / 112.73 | 72.46 / 78.89 | 18.46 / 19.34 | 42.51 → 41.86 | 84.52 → 45.14 |
| 3 C | 134.53 / 151.54 | 137.50 / 140.11 | 19.87 / 21.69 | 65.10 → 66.25 | 86.88 → 88.92 |
| 3 D | 125.57 / 126.28 | 137.93 / 138.83 | 18.14 / 18.38 | 29.62 → 31.28 | 78.41 → 65.34 |
| 4 A | 115.90 / 117.11 | 25.33 / 25.82 | 14.34 / 14.77 | 30.27 → 24.98 | 97.08 → 0 |
| 4 B | 131.47 / 132.26 | 82.47 / 83.27 | 22.22 / 22.51 | 45.65 → 44.17 | 98.64 → 53.15 |
| 4 C | 152.80 / 153.43 | 154.69 / 174.04 | 23.81 / 25.07 | 66.71 → 69.28 | 101.37 → 104.00 |
| 4 D | 144.05 / 155.51 | 154.92 / 155.94 | 21.85 / 22.82 | 32.32 → 34.35 | 92.04 → 78.48 |
| Private B | 58.96 | 49.00 | 30.97 | 47.46 → 47.25 | 24.80 → 2.55 |
| Private C | 68.65 | 68.68 | 31.67 | 58.10 → 58.00 | 30.68 → 30.52 |

For two, three and four ways respectively, the new default saves **46%,
47% and 47%** of elapsed settle time against the six visible plots in
the same build. The prior default already saved 22%, 17% and 14% against
its six plots. Holding B fixed isolates the additional improvement of
30%, 35% and 37%. C medians rose by 0.4 to 3.0 ms and its two-way tail
increased sharply. A separate ten-edit run measured 96.58 / 101.47 ms
for that case. There is no consistent speedup for C.

A separate ten-edit probe timed first completed SPL binding or first new
sonogram pixmap. These are publication times before physical display.

| Two-way view | D first median | E first median / P95 |
| --- | ---: | ---: |
| A | 13.73 | 8.62 / 8.65 |
| B | 13.89 | 13.00 / 13.44 |
| C | 13.88 | 13.98 / 14.32 |
| D | 86.84 | 97.66 / 111.20 |
| E | 72.53 | 74.16 / 75.33 |
| F | 72.94 | 61.49 / 62.39 |
| G | 118.75 | 163.31 / 170.64 |
| M | 13.86 | 8.61 / 8.85 |

In B, three- and four-way first publication was 17.43 / 18.70 and
21.74 / 21.97 ms respectively. In C it was 18.81 / 19.28 and
23.13 / 23.63 ms. Sonogram-only views wait for their numerical batch.

Six rapid E-series steps used six bursts per case. Median time through
the final result includes the intermediate wheel callbacks.

| Ways | A D → E | B D → E | C D → E | Stacked sonograms D → E |
| --- | ---: | ---: | ---: | ---: |
| 2 | 136.75 → 58.68 | 153.98 → 114.18 | 172.45 → 173.27 | 162.57 → 173.32 |
| 3 | 211.06 → 79.35 | 235.70 → 166.06 | 253.81 → 259.95 | 235.86 → 250.09 |
| 4 | 250.95 → 97.38 | 267.09 → 193.48 | 295.82 → 299.50 | 280.24 → 286.48 |
| Private | — | 200.05 → 199.67 | 209.82 → 216.15 | — |

The private B result illustrates the limit of avoiding aggregation.
The seven-direction synchronous sweep and the electrical solve
(19.3 ms median) still run. Its burst time barely changed.

### Invocation counts and dominant work

A separate six-edit probe instrumented preparation, directional sums,
angular interpolation, energy and partial aggregation. Each synthetic
single step needed one common solve and one conventional coherent sum.
In 7.4-D even A and M also required 69 more direction sums, one angular
interpolation call, one energy analysis, one quality assessment and one
partial aggregation. Hidden Group Delay, sonogram fields, raster and
contour preparation already had zero calls.

| 7.4-E, two ways | Additional sums | Full aggregation | Fields | Level grids | Images | Isobar requests |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A, M | 0 | 0 | 0 | 0 | 0 | 0 |
| B | 35 | 0 | 0 | 0 | 0 | 0 |
| C | 69 | 1 | 0 | 0 | 0 | 0 |
| D | 69 | 0 | 2 | 2 | 2 | 0 |
| E, F | 35 | 0 | 1 | 1 | 1 | 0 |
| G | 69 | 0 | 2 | 2 | 6 | 6 |

In the three- and four-way B workloads, original directional sums took
38.1 and 44.6 ms within the spatial worker. In C they took 64.3 and
79.1 ms. C also spent about 5 ms in angular interpolation and 8 ms in
energy analysis. Network solving took about 7–10 ms on the immediate
path. Drawing more plots adds GUI work independently. In a separate
two-slot comparison, switching both Directivity line plots to the same
two planes as sonograms changed final median settle from 91.1 to 103.2,
120.4 to 137.3 and 139.8 to 155.5 ms respectively (10 edits each).
GUI CPU fell from 60.0 to 26.7, 64.4 to 31.1 and 69.0 to 33.5 ms.

### Cost of the raster

Worker trials on one two-way field included normalized levels, packed
colors and separate 3 dB isobars (one warm-up, six timed samples).
The upper trial widths approximate the final nested grids.

| Trial grid | Levels and colors median | Contours median | Estimated raw + RGBA MiB |
| --- | ---: | ---: | ---: |
| 960 × 361 | 11.07 | 5.70 | 3.97 |
| 960 × 721 | 23.16 | 11.53 | 7.92 |
| 1440 × 721 | 30.57 | 18.23 | 11.88 |
| 1920 × 721 | 38.43 | 26.76 | 15.84 |
| 1920 × 1081 | 58.38 | 40.94 | 23.75 |
| 2880 × 1441 | 110.36 | 73.16 | 47.49 |

The largest trial nearly doubled the preceding total time and memory.
The chosen cap bounds this cost. The previous minimum keeps the small
view quality. The 2× runs used ten edits each.

| View | Logical plot | Grid 1× / 2× | Batch median D → E at 1× | Batch median D → E at 2× | 2× settle median / P95 D → E |
| --- | --- | --- | ---: | ---: | ---: |
| D | 745 × 347 | 960 × 721 / 1919 × 1081 | 23.89 → 48.66 | 24.00 → 120.39 | 104.35 / 106.43 → 189.52 / 194.07 |
| E | 745 × 611 | 960 × 1081 / 1919 × 1081 | 12.07 → 36.58 | 11.84 → 60.23 | 87.86 / 89.28 → 113.28 / 115.42 |
| F | ~315 × 210 | 960 × 721 / 960 × 1081 | 12.05 → 24.49 | 12.18 → 36.77 | 92.97 / 93.64 → 96.05 / 97.26 |
| G | ~315 × 210 | 960 × 721 / 960 × 1081 | 53.95 → 114.47 | 51.89 → 172.27 | 136.07 / 141.57 → 248.91 / 265.22 |

At 1× the permanent 1 × 1 horizontal sonogram also used 960 × 1081
(77.72 ms median settle). A full-width top position used 960 × 1081 at
745 × 429 and 1919 × 1081 at 1033 × 609 in a 1920 × 1200 window.
The larger top plot took 128.76 ms versus 100.27 ms previously. G's
independent contours alone took 52.69 ms at 1× in the invocation probe.
Higher density can cost more than skipping unused scientific work saves.

### Interaction

Ten alternating maximize / restore or layout changes, ten splitter
gestures of ten increments with event processing, ten invalidated
workspace grabs, or 22 cursor motions. Layout changes alternate with
the six-position grid, including its extra slot assignments. Drag
callback time includes all ten increments. Settle includes any quiet
period and final refinement. A current image scales throughout a resize.

| Two-way operation | D settle median / P95 | E synchronous median / P95 | E settle median / P95 |
| --- | ---: | ---: | ---: |
| B maximize / restore | 20.33 / 32.96 | 7.62 / 12.67 | 20.35 / 32.92 |
| D maximize / restore | 15.23 / 26.39 | 2.17 / 3.92 | 149.98 / 157.58 |
| B layout | 40.07 / 58.27 | 8.24 / 12.59 | 47.45 / 72.09 |
| D layout | 41.68 / 70.52 | 18.59 / 30.58 | 41.50 / 70.30 |
| B splitter | 190.33 / 196.82 | 188.53 / 214.72 | 190.01 / 216.17 |
| D splitter | 59.84 / 60.62 | 60.49 / 62.01 | 176.47 / 184.65 |
| B cursor | 1.32 / 1.45 | 0.13 / 0.17 | 1.34 / 1.59 |
| E cursor | 0.93 / 1.07 | 0.07 / 0.14 | 0.95 / 1.16 |
| B grab | 14.16 / 14.52 | 13.89 / 13.98 | 14.27 / 14.34 |
| C grab | 27.44 / 27.70 | 27.18 / 27.38 | 27.55 / 27.75 |
| E grab | 1.89 / 2.21 | 1.77 / 2.12 | 2.09 / 2.48 |

Restoring a retired second plot can require its own image before the
still-visible plot reaches its new tier. No raster jobs ran for cursor
motion. The longest waits include the time to refine the final image.

A separate combined resize changed the window between 1440 × 900 and
1840 × 1100 and the editor allocation between 40% and 30% in ten
increments per gesture. Each configuration used ten gestures after two
warm-ups. No network or spatial work ran. The field identities stayed
constant and each sonogram pixmap remained nonempty at every increment.
All 30 measured two-sonogram gestures produced exactly one replacement
batch each, reaching the requested size (960 × 721 or 1919 × 1081).
The default layout produced none. Timing includes processing events
at each increment. Offscreen timing cannot establish whether a display flickers.

| Ways and view | 7.4-D gesture median | 7.4-E gesture median / P95 | 7.4-E through final quality median / P95 |
| --- | ---: | ---: | ---: |
| 2 B | 313.12 | 312.82 / 317.88 | 313.15 / 318.23 |
| 3 B | 335.27 | 333.48 / 343.46 | 333.80 / 343.79 |
| 4 B | 323.69 | 325.66 / 361.06 | 326.00 / 361.38 |
| 2 D | 159.34 | 162.41 / 163.99 | 329.20 / 367.04 |
| 3 D | 164.96 | 164.32 / 166.31 | 331.91 / 369.58 |
| 4 D | 161.04 | 164.82 / 167.27 | 331.34 / 371.51 |

## Memory

A bounded follow-up to the [7.4-C observation](diagram-layouts.md#measurements)
separated operations in one two-way process per build. Each section
started with two warm-up rounds. Five more rounds followed. Diagnostic
collection and Qt deferred deletion preceded settled samples. There is
no production collection, allocator manipulation or periodic flushing.
Rows inherit previous allocator history. Compare within each row.
Values are MiB, start → end.

| Work per round | D resident | E resident | E physical footprint |
| --- | ---: | ---: | ---: |
| Nine types across six slots | 345.25 → 361.11 | 377.44 → 418.03 | 222.75 → 223.88 |
| All layouts | 361.11 → 362.67 | 418.09 → 418.84 | 223.94 → 223.74 |
| Six maxima and restores | 364.81 → 364.88 | 419.95 → 420.05 | 224.85 → 224.92 |
| Ten row and column movements | 364.89 → 365.02 | 420.09 → 420.09 | 224.96 → 224.96 |
| Six palette changes with contours | 379.64 → 384.94 | 449.86 → 455.14 | 224.97 → 224.97 |
| Six settled component edits | 397.92 → 400.34 | 468.67 → 471.39 | 225.25 → 224.99 |
| Four theme changes | 411.58 → 411.83 | 480.72 → 482.02 | 216.42 → 214.42 |
| Activate both versions | 411.83 → 411.83 | 482.20 → 483.30 | 214.00 → 215.07 |
| Open three-way then two-way | 411.91 → 419.94 | 484.33 → 484.34 | 215.89 → 215.14 |
| Edits, maxima, splits, layouts, themes, opens | 420.39 → 433.12 | 492.64 → 493.44 | 208.69 → 208.83 |
| Types, maxima and layouts | 435.06 → 443.00 | 509.34 → 525.22 | 206.07 → 205.67 |

All 66 E samples held 3,938 widgets, 3,723 window descendants (one
additional timer), 64 ViewBoxes, 54 observed link connections and 70
cached sums. Scene items ranged from 1,086 to 1,248 with plot content.
There were zero inactive curves, layers or inspection images in the
checks, zero pending jobs or undrained workers, and zero to two active
raw grids. Separate post-warm-up Python allocation tracing over three
mixed rounds showed 0.56, 0.59 and 0.60 MiB live since tracing began in
both builds. This excludes earlier allocations and most Qt memory.

The macOS allocator statistics counter rose from 601,879 to 711,595
over eight additional D type rounds. Independent macOS `heap` enumeration
of that same test process found 514,425 → 514,439 allocated nodes and
only 19,440 more bytes. The counter alone is unreliable evidence of
retained allocations for this workload.

An invisible native Cocoa run used a synthetic project, temporary
settings, 2× scaling and the Qt do-not-show attribute before showing
the test widget internally. Over four post-warm-up rounds, raster
resident memory changed from 498.23 to 480.89 MiB, type changes from
620.55 to 714.30 MiB, and mixed changes from 787.31 to 783.45 MiB.
Mixed physical footprint went from 258.66 to 252.08 MiB. The allocator
counter rose by 404,094 while independent heap enumeration fell from
513,403 to 513,279 nodes and from 224,248,064 to 223,525,904 bytes.
Inactive sonograms retained no field, pixels or path. After closing and
processing deferred deletion there were no widgets or ViewBoxes.

The larger rasters demonstrably require more storage. Type churn and
rendering can increase resident memory much more than layout alone.
Reusable shells account for a bounded set of objects. Allocator or
graphics retention is plausible. The evidence cannot attribute all the
resident growth, establish a long-session ceiling or demonstrate a
specific ownership leak. The invisible window excludes visible compositor
behavior. Continue observing long-session memory growth during future
release validation.

## Scientific checks and acceptance

Compared 386 arrays by shape, dtype and byte digest against the reference
(114, 117, 120 and 35 across the four projects). The comparison covered
electrical results, complex transfers, individual and total responses,
angular sums, available Spinorama curves, Group Delay and available raw
and normalized fields on 257 × 181 independent coordinates. All matched.
Changing layouts, maximizing and restoring preserved the full publication.
[Regression tests](../tests/test_adaptive_sonogram.py) separately compare
limited sweeps with full ones and check mapping, contours, invalid gaps,
positive levels, inspection, sharing, replacement and shutdown.

The product owner completed native acceptance on Apple Silicon macOS.
All tested interactions felt responsive and smooth, including the adaptive
sonogram views. The timing and memory figures above come from separate
diagnostic runs.

### Future release validation

Native checks on Intel macOS, Windows and Linux remain open.
Inspect both planes in compact, wide, 1 × 1 and
temporary maximum views at available screen scales. Drag workspace and
diagram splitters, zoom both axes and compare cursor values at fixed
coordinates. Check narrow cancellations, gaps, both palettes, contours
and theme changes. Step rapidly with SPL maximized and restore. Change
measurements, projects and versions during updates. Observe redraw and
memory over a longer session, then close during rendering.
