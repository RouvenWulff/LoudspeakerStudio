# Live crossover plots

The Audit I reference is commit `67565553839e1b2c79c2003ab87b435e388a4287`.
Use [isolated application checks](test-isolation.md) for all measurements.
Keep [the numerical contracts](algorithmic-performance.md) including the
original energy reduction order and the complex summation fallback.

## Calculation

* The graph cache keys the source and ordered branch endpoints after ideal
  link contraction. Its eight entries hold connectivity only. Read ground,
  component values and assignments from the current revision.
* The spatial worker retains one layout with physical direction keys,
  interpolation supports, reference choices, coverage and diagnostics.
  A changed circuit still gets a new electrical solution. Every compatible
  direction uses the corresponding common frequency band. An assignment,
  permission, recording, metadata, mirror or grid change can require a new
  layout. Keep separate reduced ranges and evidence for partial measurements.
* Dense original measurements share a stacked level and phase matrix per
  component. The transfer and delay broadcast over its aligned rows. Retain
  the order of level arithmetic, phase wrapping, polarity and coherent
  summation. The fast path covers at least four rows and at most 300,000
  component × direction × frequency samples. Unsupported rows and arithmetic
  errors select the scalar path. Both paths produce the same public responses.
* Spinorama uses fixed groups in canonical reduction order. Keep the peak
  alongside the correction term for directivity indices. The energy domain
  remains distinct from complex pressure addition.
* Sonograms reuse logarithmic grids, angular brackets and angular weights.
  A single wide interpolated plane can split at the axis. Two independent
  plain planes may instead run side by side. The threshold is 960 × 361
  cells per eligible image. At most one extra worker runs per batch. Join
  it before publication, including failures. A difference contour must
  respect nulls in either operand even between adjacent output columns.

## Interaction

The model applies every relative edit. The GUI retains a pending refresh
for the newest state. A zero timer handles the initial turn. While spatial
plots are active, a second input overtaking the pending refresh in that
turn can prioritize the latest solve ahead of obsolete paints. If the
turn yields while a spatial or raster worker is busy, the next 8 ms
collect further edits. Even an earlier priority event arriving late cannot
shorten or restart that interval. In a primary-only layout, consecutive viewport
steps less than 45 ms apart can overrun redraw. After the first immediate
edit, yield one event turn and allow a 3 ms input slice. Additional steps
do not extend that deadline. A flush or shutdown cancels the queued work.
Visible Spinorama, directional plots and sonograms share a spatial generation.
The primary plots can advance while a compatible worker finishes. During a
continuous gesture at most one successive superseded sweep is skipped.
Paused cursor readings protect the interval between a retained picture and
the next result. A changed context still invalidates outstanding work.

## Rendering and checks

Raster rendering remains the default. Set `LSS_CHART_RENDERER=opengl` before
launch to request the experimental QOpenGLWidget viewport. It requests four
samples and caches axis items in device coordinates. The original widgets,
curve data and export code remain in use. On unsupported platforms or if the
context probe fails, use the raster path. A successfully created context
alone establishes neither visual parity nor presentation time.

Exercise tests in test_active_network, test_spatial_batches,
test_sonogram_raster, test_wheel_frames, test_chart_renderer and the existing
interaction, export and HiDPI suites. Compare fresh scalar solutions after
edits, reversals, project changes and layout changes. Measure distinct values
separately from repeated reversals. Distinguish solve completion, widget
paint return, pixel readback, GL swap notification and monitor presentation.
Use independent processes in alternating order and keep capture overhead
outside native timing.
