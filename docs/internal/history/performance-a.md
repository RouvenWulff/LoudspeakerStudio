# Performance Optimization A and A.1

For later Crossover axis navigation, see the [7.3-A.1 comparison](performance-axes.md).
The measurements below describe the preceding accepted checkpoint.

## A.1 live controls and index presentation

The owner completed native acceptance of A and the final A.1 corrections
on the Apple Silicon MacBook Air. Component edits no longer caused diagram
flicker. Individual changes felt immediate, rapid wheel input remained
responsive and the deferred final spatial update was acceptable. The owner
reported no further issues. The timings below come from Offscreen runs.
Performance Optimization B is deferred. Its measurement
opportunities [remain recorded](#continuous-input), especially for large
sweeps and sustained input. The separate native memory review before
sonograms remains required.

A.1 compared the uncommitted A implementation against the same code with
the [presentation refinements](../../user-guide/simulation-workspace.md#spinorama-index-display).
The baseline patch matched the A research archive. Synthetic inputs,
raw events, 38 pairs of previews, replay instructions and full tables
are in the separate local directory
`LoudspeakerStudio-Performance-A1-20261218`. All 30 serialized cases
matched the A digests exactly, including complex arrays, DI, availability,
diagnostics, provenance and summation counts.

### Header event trace

A Qt event filter observed the same button and menu objects, unchanged
text, stylesheet and geometry, and no style or polish transitions.
Suspending the plot disabled Curves and publishing enabled it again.
Each ordinary B3 change caused two enabled-state transitions and two
header paints. With all curves hidden, it also hid and showed the control.
The first change after menu population removed 14 actions. A.1 keeps
the controls, preserves visibility choices by name and populates an
explicit preference-only menu on demand during a compatible wait.

Across 12 edits per case the reference had zero enabled transitions,
button paints, header paints or removed actions with A.1. Six Spinorama
instances went from 12 enabled changes to zero per edit. The complete
70-direction case went from six to zero across Spinorama and Directivity.
The all-hidden case no longer hid the button and went from seven images
to six. Six populated panels still generated six images. Adjusting only
one plot's limits generated one image in both versions.

### A.1 timing comparison

Same B3 method as below. Three sets of 30 isolated wheel changes per
build with alternating run order. Median / P95 / maximum in milliseconds.

| Measurement | A | A.1 |
| --- | ---: | ---: |
| Main thread blocked | 20.91 / 21.91 / 22.32 | 20.93 / 22.22 / 23.68 |
| First current plot | 31.07 / 32.53 / 32.72 | 31.20 / 32.94 / 36.71 |
| Complete | 53.24 / 55.46 / 56.64 | 53.56 / 56.83 / 60.87 |
| Cumulative drawing | 16.53 / 17.30 / 17.73 | 16.66 / 19.33 / 20.18 |
| Earlier Spinorama retained | 32.63 / 34.41 / 35.01 | 32.91 / 35.38 / 37.86 |
| Blank Spinorama or Vertical | 0 | 0 |

The medians stayed close. Some upper-tail observations were higher.
Separate instrumented medians for mixed plots changed from 55.05 to
51.78 ms, DI-only from 48.03 to 52.89 ms and six DI-only copies from
40.63 to 39.64 ms. Axis change medians across 16 steps were 4.88 to
5.00 ms for mixed and 2.64 to 2.26 ms for DI-only. Short series and
the existing 8 ms polling interval limit timing interpretations. A second
DI-only check without the header event filter used 60 changes per build
in alternating order. Median time through settling was 52.31 → 52.35 ms,
with P95 of 56.22 → 55.80 ms. The apparent slowdown in the short
instrumented DI series did not persist.

Two continuous B3 series per rate still showed zero blank presentation
time. Current intermediate Spinorama frames per run at targets 5 and 10
remained 11 and 19. At 20 Hz the runs produced 21 / 15 before and
18 / 20 after. At targets 30 and 60, actual A.1 rates were 23.37–23.96
and 22.92–23.36 changes per second. Neither build drew a current
intermediate Spinorama frame at these rates. A.1 discarded 58 / 59
and 118 / 119 completed jobs respectively. Final results matched the
latest inputs. This UI work does not establish a throughput improvement.

## Scope and method

The independent Phase 7.3-A audit found 31.72 ms median empty Spinorama
and 25.87 ms empty Vertical Directivity, with 98–99% empty time during
rapid changes. Withdrawal of the spatial snapshot removed the shared
forward axis. Clearing and repopulating panels changed layout. Explicit
refresh and queued scene notifications could each regenerate the same
plot. Six measured system sums were computed twice.

Compare main at `0521852bb2aaca37e4dd6fccfc5f8a99cfc4ecb6` with
[stable plots](../../development/architecture.md#stable-live-diagrams) and
[original sum reuse](../../science/live-spatial.md#reuse-of-measured-originals).
The separate local research directory
`LoudspeakerStudio-Performance-Optimization-A-20261218` contains raw
events, synthetic inputs, scripts, cumulative patches and distribution
tables in `comparison.md` and `comparison.json`. The original audit is
unchanged. Neither directory establishes an independent backup.

Apple Silicon MacBook Air, Python 3.13.18, PySide6 6.12.1, PyQtGraph 0.14.0,
NumPy 2.5.5, SciPy 1.18.1, Qt Offscreen, 1440 × 900. Use alternating
wheel steps on L0 with 958 frequencies. The B3 reference has three ways
and seven horizontal measurements from 0° through 90° in 15° steps.
There are no vertical off-axis inputs. Capture actual plot draws, separate
new images from cached paints and exclude earlier generations from new
results. These timings include instrumentation and scheduling variability.
They cannot establish native latency. P95 from twelve trials is sensitive
to individual outliers. Do not infer a speedup from small differences.

## Isolated edits

Twelve settled edits per case after warm-up. Times in ms, median / P95 /
maximum. Blocking ends at wheel handler return. Completion requires both
current visible results and the authoritative spatial publication.
Empty time starts at placeholder paint. Retention starts at edit return
with the prior generation and ends at the next current capture. These
intervals have different starting events.

| B3 measurement | Checkpoint | Optimization A |
| --- | ---: | ---: |
| Main thread blocked | 23.77 / 24.51 / 24.62 | 20.64 / 21.32 / 21.59 |
| First changed plot | 34.17 / 35.48 / 36.09 | 30.57 / 31.96 / 31.98 |
| Spatial publication | 68.96 / 75.43 / 75.74 | 50.74 / 51.63 / 51.74 |
| Complete | 73.73 / 80.42 / 80.66 | 53.19 / 54.60 / 54.64 |
| Cumulative plot drawing | 32.80 / 33.25 / 33.29 | 15.98 / 16.58 / 16.92 |
| Empty Spinorama | 31.18 / 38.73 / 38.93 | 0 |
| Empty Vertical | 25.78 / 33.38 / 33.51 | 0 |
| Prior Spinorama retained | 0 | 32.86 / 33.89 / 34.07 |

All 192 isolated requests per build published. No pending placeholder
paint occurred on the optimized compatible paths. Selected completion
medians in ms follow. The six ordinary plots consist of two each of
SPL, phase and impedance. Their last visible plot took 48.81 → 42.53 ms.
The worker still ran for later type selection.

| System or layout | Checkpoint | Optimization A |
| --- | ---: | ---: |
| On-axis only, three ways | 46.25 | 31.06 |
| Seven angles, one / two ways | 58.33 / 61.98 | 42.68 / 45.02 |
| B3 with horizontal symmetry | 88.25 | 60.00 |
| Bilateral horizontal | 77.64 | 56.55 |
| Both planes in front | 82.03 | 60.36 |
| Both symmetries with E90 | 84.65 | 70.49 |
| 70 directions, three / four ways | 156.59 / 168.35 | 132.61 / 151.32 |
| Six SPL | 79.46 | 55.19 |
| Six Spinorama | 69.24 | 48.96 |
| Mixed independent copies | 88.05 | 53.82 |
| Six Directivity | 88.22 | 50.65 |
| Six ordinary plots | 72.65 | 51.13 |

## Stages and numerical protection

Counts are medians of ten separately instrumented B3 changes per stage.
Paint events cover the application. Images count fresh plot captures.
Completion is from the isolated timing series above.

| Cumulative stage | Images | Layout requests | Paints | Conversions | Axis passes | Complete ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Checkpoint | 15 | 23 | 84 | 21 | 8 | 73.73 |
| Stable presentation | 11 | 2 | 44 | 21 | 6 | 77.32 |
| Rendering | 6 | 2 | 39 | 21 | 0 | 54.06 |
| Final including reuse | 6 | 2 | 39 | 21 | 0 | 53.19 |

The first stage eliminated clearing without improving completion time.
The largest observed reduction followed rendering changes. Five additional
draw calls reused pixels. Six SPL copies needed 4 conversions instead of
24 and six Spinorama copies needed 3 instead of 18. Default conversions
remained at 21. Hover and cursor medians over 60 moves were 0.119 → 0.123
and 1.107 → 1.114 ms. The median for 180 replacements was 8.51 → 8.20 ms.

For 10 identical serialized projects at three values each, independent
processes hashed the complete conventional result, sweep, snapshot,
directions and quality records. This includes raw complex arrays, dtype,
shape, diagnostic sequences, eligibility, provenance and references.
All 30 comparisons matched exactly. No solver, tolerance, phase rule,
scientific eligibility criterion or resolution changed. Original system
sums fell from 13 to 7 for B3. The final stage also includes lifecycle
guards. The small timing difference alone cannot isolate summation cost.

## Continuous input

Two runs per target. Slash-separated numbers are the two runs. Arrows
compare the checkpoint with Optimization A. Intermediate publications
precede the last input. A visible current Spinorama update additionally
requires a new capture before the next edit. A result can be accepted
and already obsolete by the time Qt paints it. Count the final update
separately. Tail measures the last input through complete current output.

| Target Hz | N each | Delivered Hz | Intermediate publications | Current Spinorama draws | Completed jobs discarded | Tail ms |
| --- | ---: | --- | --- | --- | --- | --- |
| 5 | 12 | 5 / 5 → 5 / 5 | 11 / 11 → 11 / 11 | 11 / 11 → 11 / 11 | 0 / 0 → 0 / 0 | 82.55 / 82.16 → 61.93 / 69.23 |
| 10 | 20 | 10 / 10 → 10 / 10 | 19 / 19 → 19 / 19 | 19 / 19 → 19 / 19 | 0 / 0 → 0 / 0 | 76.64 / 77.39 → 59.73 / 51.89 |
| 20 | 40 | 18.80 / 18.59 → 20 / 20 | 0 / 0 → 23 / 32 | 0 / 0 → 20 / 27 | 39 / 39 → 16 / 7 | 75.62 / 76.20 → 45.64 / 53.79 |
| 30 | 60 | 18.77 / 18.66 → 24.00 / 23.71 | 0 / 0 → 0 / 2 | 0 / 0 → 0 / 0 | 59 / 59 → 59 / 57 | 76.01 / 75.12 → 53.44 / 52.33 |
| 60 | 120 | 18.55 / 18.69 → 23.70 / 23.90 | 0 / 0 → 1 / 0 | 0 / 0 → 0 / 0 | 119 / 119 → 118 / 119 | 76.24 / 75.77 → 53.73 / 53.01 |

At target 60, Spinorama was previously blank for 99.36% / 99.34% of
the run and Vertical for 99.28% / 99.26%. Both now had zero measured
blank time. The previous presentation covered 5.05 / 5.01 seconds
(99.59% / 99.58%) without a fresh current Spinorama frame. Discarded
worker CPU time was still about 626 ms per run. At target 30, the
corresponding retained intervals lasted 2.49 / 2.52 seconds.

At target 10 the full four-way case dropped from four intermediate
publications per run to two. At target 30 the E90 case produced three
current intermediate draws per run. At target 60 both larger cases
showed none. Every series finished with the latest result and matched a
fresh calculation for availability and available levels. The scheduling
limit persists. For Optimization B, profile worker occupancy, superseded
CPU time, queue replacement, publication-to-paint latency and final
latency together. Compare bounded work reduction and delivery strategies
under identical loads. Preserve the latest-request guard and immediate
conventional feedback. No scheduling redesign is part of A.

## Resource observations

After all 36 position/type pairs were warm, 180 → 1,080 selections
showed allocated process memory of 109.42 → 110.81 MB before and
109.71 → 111.51 MB after. Resident memory was 262.98 → 269.06 MB and
267.12 → 275.09 MB. The prior audit measured 109.29 → 113.14 MB through
1,800 selections. Different run lengths preclude a slope comparison.
Widget count stayed at 2,850 after warm-up, up from 2,826 with the extra
labels. Both builds had 46 ViewBoxes, 786 scene items and six images.
Inactive plots owned no data, inspection series, layers or cached images.
Up to 60 of 180 sampled array views remained reachable during rotation
in both builds with the same project active.

Across 120 project opens and 240 version switches, optimized widget count
stayed at 865 with 11 ViewBoxes. During 240 edits the six visible plots
kept up to six images. Traced Python memory between edits 40 and 240 was
3.87 → 3.90 MB, previously 5.26 → 5.28 MB. The allocator still grew
from 71.24 to 74.01 MB. These overlapping process measures use decimal
MB. They cannot isolate Qt or establish a leak. Ten bursts of 15 edits
retained one earlier plotted generation per burst. Sampled obsolete SPL
and Spinorama views were gone after settling. The last spatial snapshot
was released on creating a blank project. The subsequent
[extended review](pre-sonogram-review.md) covers 10,008 changes, native
heap counts, hidden Cocoa rendering and corrections to resource lifetimes.
The native smoke test passed on the Apple Silicon MacBook Air. The
extended native review remains open.
