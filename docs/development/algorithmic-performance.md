# Algorithmic performance checks

The reference is the local Audit H revision `3b117d2211`. Reproduce the
[interactive workload](interactive-performance.md) with
[disposable storage](test-isolation.md). Use separate processes, reset
the inputs between trials, alternate process order and check the final
values against a fresh workspace. Never compare a cached result with a
different frequency range. Keep profiling and memory tracing separate
from the latency experiment.

## Numerical contracts

- The [network](../science/network-solver.md) still checks every frequency,
  including conditioning, branch residuals and numerical range. The two
  real divisions write into the two coordinates of a new complex array.
  The second scaling step owns that array and may overwrite it. Neither
  the stamped matrix nor the input vector is scratch space.
- The [coherent sum](../science/acoustic-summation.md) has independent
  real and imaginary coordinates. For three inputs, TwoSum returns the
  rounded sum and its exact residual under binary64 round-to-nearest
  arithmetic with gradual underflow. See Ogita, Rump and Oishi,
  [Accurate Sum and Dot Product](https://doi.org/10.1137/030601818).
  Insert the third input into the low part first. Add the resulting high
  part to the first high part. The final partials are the rounded total,
  its error and the smaller tail. When the error is zero, add the tail.
  Otherwise a same-direction tail can change a midpoint decision. Test
  whether twice the error reaches the adjacent float exactly. Compare
  both components with [math.fsum](https://docs.python.org/3/library/math.html#math.fsum)
  and independently rounded rational sums. This assumes the ordinary
  floating-point environment. It does not authorize reassociation or
  relaxed arithmetic.
- Blocks of 2,048 frequencies bound expansion workspace. Grids shorter
  than 64 samples, intermediate overflow in the optimized path and sums with more
  than three contributors retain the streaming implementation. A failure
  there still rejects the sum. One and two inputs use the original paths.
  The limit changes neither grid size nor the number of paths.
- [Spatial averaging](../science/spinorama.md) retains centered log weights,
  the reduction order and the correction term. Only fully active columns
  can bypass the boolean gather. A silent column still requires masking.
  Compare complete curves and their underlying directions after edits.
  Never replace coherent pressure sums with energy averages.
- [Sonograms](../science/sonograms.md) keep log-frequency level interpolation
  separate from angular magnitude interpolation. A direct amplitude
  conversion can change a color bin or contour at a rounding boundary.
  The log-domain operation and individual-query checks remain in force.
  The Qt handoff keeps the contiguous RGBA buffer alive through pixmap
  conversion. For two independent, uncached interpolated grids of at
  least 692,160 cells each, the existing worker may delegate one grid
  to a temporary thread. Only plain fields without contours qualify.
  Each task has a private dictionary and writes a distinct sample.
  The publisher still receives one complete batch and joins the helper
  even on failure. Cached, shared and smaller grids remain serial.
  Check opaque and transparent pixels after releasing the
  raster. Recheck on each target platform.
- [Enclosure modes](../science/internal-modes.md) keep the exact integer
  root key and rounded cutoff comparison. Only the increasing innermost
  index terminates early. The air connectivity search uses matching
  opposite faces in the same decimal plane. Require positive overlap in
  both transverse dimensions. Several coincident faces can still require
  quadratic work. Bass-reflex marker evaluations are shared only inside
  one search, with a maximum of 32 scalar states. A tuning already on the
  immutable screening grid occurs only once.
- A plain delimited measurement line may use string splitting only without
  quoting or embedded line breaks and within the CSV field limit. Decimal
  shortcuts require a settled separator. Preserve the full parser for
  ambiguous, malformed, extreme and exponential tokens. Archive payloads
  retain the checked channel order and little-endian binary64 encoding.

## Transient editor lifetime

Repeated cabinet and project changes replace driver displacement editors.
In the Intel macOS Qt 6.11.3 probe a direct connection to the gesture
method of a non-QObject retained binding allocations after disposal.
Use a callable owned by the connection, as for the other field callbacks.
Exercise both gesture transitions on newly created fields and check
deferred deletion. Compare traced allocations after many replacements
separately from private process memory. Disposing the editor does not
establish a plateau for the entire desktop process.

## Regressions

Run the following inside the guarded development environment, followed
by the full suite on the same sources.

```sh
python -m pytest -q tests/test_spatial_algorithms.py tests/test_field_optimization.py tests/test_frequency_batches.py
python -m pytest -q tests/test_enclosure_algorithms.py tests/test_measurement_fast_paths.py tests/test_project_files.py
python -m pytest -q tests/test_sonogram_ui.py tests/test_sonogram.py tests/test_wheel_frames.py
```

Include the existing extreme solver cases and the historical numerical
comparison. Confirm equal output bytes across acquisition order, alias
directions, layout changes, visibility changes and completed worker
requests. Branch-level timings on one machine do not establish another
platform's latency or actual monitor presentation.
