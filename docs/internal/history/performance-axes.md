# Phase 7.3-A.1 navigation measurements

## Method

Apple Silicon MacBook Air, Qt Offscreen, Python 3.13.18, PySide6 6.12.1
and PyQtGraph 0.14.0. Use the [A reference setup](performance-a.md#scope-and-method)
with three filtered drivers, seven horizontal directions and 958 solved
frequencies. Offset the synthetic input levels by 80 dB for visible traces.
Use fresh local preferences at 1440 × 900. Alternate wheel direction and
start each series with four uncounted operations. Include event processing
and paints. For component and project or version changes wait for the
spatial worker to settle. The project probe replaces in-memory project
inputs, excluding disk I/O. These are elapsed times on this machine.
They do not measure native input or display latency.

The first run at a7eb48c used its default local fits. For example, Spinorama
showed 75–90 dB while SPL used 60–110 dB. Four level changes took a median
13.93 ms with different grids. To measure equivalent work, repeat the
comparison with all acoustic intervals initialized to 60–110 dB in both
builds. Use an isolated copy of the same commit, then the new workspace,
and repeat the pair. In the baseline explicitly apply the input to each
intended recipient. In 7.3-A.1 deliver it once. These compare the time to
reach the same views, including the cost of painting all affected plots.

## Results

Pooled samples across two runs per build. Times in milliseconds are
median / P95 / maximum. N is the number of operations per build.

| Operation | N | a7eb48c | 7.3-A.1 |
| --- | ---: | ---: | ---: |
| Pan four levels | 64 | 17.55 / 20.44 / 21.44 | 16.50 / 18.90 / 19.65 |
| Upper limits | 64 | 16.74 / 18.26 / 19.81 | 15.77 / 18.23 / 20.31 |
| Frequency on six | 64 | 22.56 / 30.57 / 32.23 | 22.81 / 26.72 / 28.81 |
| Precise scroll | 64 | 17.05 / 17.49 / 17.73 | 16.28 / 18.90 / 20.74 |
| Six wheel steps in one burst | 32 | 22.37 / 28.01 / 30.35 | 21.38 / 24.36 / 26.31 |
| Resize | 64 | 29.02 / 31.78 / 33.17 | 30.80 / 35.45 / 36.97 |
| Hover | 120 | 0.12 / 0.14 / 0.94 | 0.12 / 0.20 / 0.79 |
| Measurement Cursor | 120 | 1.11 / 1.44 / 2.25 | 1.20 / 2.76 / 5.83 |
| Component change | 40 | 54.48 / 58.32 / 60.39 | 55.25 / 59.88 / 60.22 |
| Version switch | 24 | 51.45 / 59.25 / 61.68 | 56.93 / 63.51 / 67.06 |
| Project change | 24 | 57.11 / 61.88 / 66.83 | 57.78 / 65.33 / 65.60 |
| Diagram replacement | 64 | 8.35 / 8.92 / 9.23 | 9.18 / 11.63 / 12.00 |
| Six acoustic panels | 64 | 28.59 / 32.56 / 33.55 | 27.48 / 31.97 / 38.62 |
| Six SPL copies | 64 | 23.29 / 26.26 / 28.11 | 22.37 / 25.48 / 28.34 |
| Three of six SPL copies | 64 | 11.95 / 12.37 / 13.38 | 11.60 / 13.43 / 14.12 |
| Toggle both link preferences | 120 | — | 0.55 / 0.65 / 0.76 |

The precise stream uses three 20-pixel vertical updates per step. A burst
delivers six alternating wheel events before processing queued paints.
Frequency bounds alternate between 20–20000 and 200–4000 Hz. Resize cycles
through eight widths between 1110 and 1480. Replacement alternates SPL and
Acoustic Phase. The six-level layout has two copies each of SPL, Spinorama
and Horizontal Directivity. For the mixed membership test three of six SPL
copies are detached. Each toggle sample switches both flags on one copy at
equal limits. The baseline offers no corresponding action.

## Rendering and investigation

A level step rebuilt four plots in the standard layout. Frequency navigation
rebuilt six. Six linked copies needed six images, three linked copies three.
A six-event burst applied 24 individual view changes and captured four
plots. Pointer motion required no new plot captures. The [regression suite](../../../tests/test_axis_links.py)
also checks that navigation never resubmits scientific work and that
identical bounds leave the cached plots intact.

An initial implementation selected the new density after the resize paint.
Crossing the threshold at 1110 and 1180 pixels caused two sets of six
captures. Resolving pending labels before the first paint reduced this
to one set of six in both directions. The coordinated layout still has a
cost. At standard width the new display draws ten major labels where
the old default preview drew five. The detailed logarithmic grid remains
independent of label density.

## Follow-up

The pooled cursor, version and replacement figures include a slower
first linked series. Check them with longer consecutive runs on both
builds. No parallel test suite ran during these probes. Times again give
median / P95 / maximum in milliseconds.

| Operation | N per build | a7eb48c | 7.3-A.1 |
| --- | ---: | ---: | ---: |
| Resize | 48 | 29.36 / 31.62 / 35.87 | 30.02 / 32.19 / 32.38 |
| Hover | 60 | 0.12 / 0.21 / 0.77 | 0.12 / 0.15 / 0.74 |
| Measurement Cursor | 180 | 1.09 / 1.29 / 1.52 | 1.07 / 1.23 / 1.51 |
| Component change | 20 | 53.96 / 56.25 / 56.30 | 55.22 / 57.40 / 60.10 |
| Version switch | 24 | 53.18 / 58.96 / 62.70 | 52.73 / 58.82 / 59.83 |
| Project change | 12 | 57.47 / 68.36 / 78.43 | 57.31 / 71.48 / 78.99 |
| Diagram replacement | 64 | 8.55 / 10.09 / 45.77 | 8.88 / 10.86 / 19.95 |

The larger cursor and version differences did not recur. Replacement
still required one new image, component changes six, and both project
and version updates seven in the sampled final operations. The linked
build still had modest extra median cost for resizing, switching plot
types and component edits in this comparison. The samples cannot isolate
scheduler or OS effects. Check sustained interaction on native displays.

The first pooled series preceded the correction to when migration writes
its marker. The follow-up includes that correction. Startup is outside
the timed intervals. A synthetic precise scroll cannot establish real
trackpad behavior. Retain the [earlier performance limits](performance-a.md#continuous-input)
and the [native memory investigation](performance-a.md#resource-observations)
before sonograms.
