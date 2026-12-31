# Diagram headers and frequency axes

An absolute **dB SPL** axis starts at 60–110 dB with 5 dB major divisions.
**Reset View** restores this 50 dB span. This applies to project and library
measurements, Enclosure pages and Crossover including comparisons. The
wheel shifts both limits in 5 dB steps. Shift + wheel changes just the
upper limit. You can also use −/+, or set both limits in **Axis Settings**.
Level changes, new curves, recalculations and maximization leave the
chosen scale intact. Values beyond it remain in the data. Relative and
normalized results, DI and sonogram colour scales use their own rules.

The application uses the [header design](../internal/ui-design-guidelines.md#diagram-headers-in-phase-74)
for all six Crossover positions and shares range controls with Drivers. See [workspace controls](simulation-workspace.md#workspace-layout)
for keyboard access and local preferences.

| Diagram | Curves | Reference and range |
| --- | --- | --- |
| SPL | Sum, drivers and [component tolerances](component-tolerances.md) in Curves | dB SPL or dB rel. |
| Tolerance Analysis | Components at their specified tolerances | Estimated absolute SPL change in dB |
| Acoustic Phase | Sum and drivers | Degrees, bounded phase |
| Impedance | Options in plot menu | Ω, separate phase scale and extrema options |
| Spinorama | Grouped results, details and unavailable reasons | Acoustic levels and DI, or DI (dB) alone |
| Horizontal and Vertical Directivity | Direction, Show All and available angles | Level reference or dB for mixed references |
| Horizontal and Vertical Sonogram | Settings in plot menu | dB re 0° or unnormalized reference, no header range buttons |
| Group Delay | System and active drivers | Conventional delay in ms |

The level reference can fall back to dB where a more specific label is
unavailable. The [error presentation](../development/error-presentation.md) retains
compatible references and positions while withdrawing invalid curves.
Spatial Calculation Settings… stays in the Spinorama context menu.
One direction choice applies per plot. Changing it preserves the underlying
angular selections. A plot with measurements only on the other side still
offers the filter. Existing scientific settings, angle conventions, Palette A,
measured phase and project schema 3 remain in effect.

## Native review corrections

Drivers retains angle counts, Show All, independent view limits and imports.
Both workspaces share a 28-pixel header at the standard font. The range
buttons are 24-pixel squares with a shared seam and regular symbols. The
first implementation added six pixels around the pair. Four now suffice.
Curves and Show All use regular text, normally 22 pixels high. Crossover
fits the title and reserves the unit and range controls. It centers Curves
across the entire header, clamped to the available interval. Short titles
keep the triangle, full tooltip and accessible name. No space is reserved
for absent actions.

Frequency limits and grid lines retain their logarithmic positions. The
first label includes the actual lower boundary and its unit, for example
20 Hz, 45.875 Hz or 1.034254 kHz. Other labels stay compact. The frequency
axis has one row. The number centers on the tick where possible and the
unit follows. Long endpoints extend inward to clear chart edges. If the
two limits alone exceed the available width, the renderer compresses
their text horizontally. Very long limits may be harder to read at minimum
size. Wider views restore space for intermediate labels. Linked plots
use the narrowest visible member at each identical interval and column span.

## Geometry

Measured on Apple Silicon with Qt Offscreen and Fusion. A is 7.4-A at
`a408e2d`, B is the saved initial 7.4-B worktree and C includes review
corrections. Sizes are logical pixels. At 1× and 2× the same window and
font yielded identical logical geometry. All measured plot widths stayed
constant. The minimum window was 820 × 600 or 828 × 630 at 125% on all
three builds.

| Control at 1440 × 900 | A | B | C |
| --- | --- | --- | --- |
| Crossover header height | 28 | 30 | 28 |
| Curves | 56 × 22 | 57 × 24 | 55 × 22 |
| Each Crossover range button | 24 × 24 | 26 × 24 | 24 × 24 |
| Drivers header height | 28 | 28 | 28 |
| Drivers Show All | 62 × 20 | 62 × 20 | 62 × 22 |
| Each Drivers range button | 24 × 24 | 24 × 24 | 24 × 24 |
| Frequency axis height | 38.4 | 38.4 | 22 |
| Frequency axis height at 125% | 40.8 | 40.8 | 26 |

At 125% Crossover header heights were 28, 32 and 28. Curves measured
65 × 25, 65 × 26 and 63 × 24. Drivers retained a 28-pixel header.
The table separates the complete panel from its inner ViewBox. Gains
use the actual ViewBox width times the recovered height, relative to B.

| Window | Font | Plot | Panel | View width | View height A / B / C | Gain in px² | Gain |
| --- | --- | --- | --- | ---: | --- | ---: | ---: |
| 1440 × 900 | 100% | Frequency Response | 642 × 275 | 577 | 196.6 / 196.6 / 213.0 | 9462.8 | 8.34% |
| 1440 × 900 | 100% | SPL | 430 × 272 | 365 | 193.6 / 191.6 / 210.0 | 6716.0 | 9.60% |
| 820 × 600 | 100% | Frequency Response | 363 × 170 | 298 | 91.6 / 91.6 / 108.0 | 4887.2 | 17.90% |
| 820 × 600 | 100% | SPL | 244 × 172 | 179 | 93.6 / 91.6 / 110.0 | 3293.6 | 20.09% |
| 1920 × 1200 | 100% | Frequency Response | 858 × 380 | 793 | 301.6 / 301.6 / 318.0 | 13005.2 | 5.44% |
| 1920 × 1200 | 100% | SPL | 574 × 372 | 509 | 293.6 / 291.6 / 310.0 | 9365.6 | 6.31% |
| 1440 × 900 | 125% | Frequency Response | 642 × 271 | 568 | 188.2 / 188.2 / 203.0 | 8406.4 | 7.86% |
| 1440 × 900 | 125% | SPL | 430 × 269 | 356 | 186.2 / 182.2 / 201.0 | 6692.8 | 10.32% |
| 828 × 630 | 125% | Frequency Response | 394 × 177 | 320 | 94.2 / 94.2 / 109.0 | 4736.0 | 15.71% |
| 828 × 630 | 125% | SPL | 246 × 179 | 172 | 96.2 / 92.2 / 111.0 | 3233.6 | 20.39% |
| 1920 × 1200 | 125% | Frequency Response | 858 × 376 | 784 | 293.2 / 293.2 / 308.0 | 11603.2 | 5.05% |
| 1920 × 1200 | 125% | SPL | 574 × 369 | 500 | 286.2 / 282.2 / 301.0 | 9400.0 | 6.66% |

## Interaction measurements

Three runs per build on the same Apple Silicon Mac with Qt Offscreen,
Fusion, Python 3.13.18 and PySide6 6.12.1. Each cell reports the median of
three per-run medians and the median of three per-run 95th percentiles,
in milliseconds. Each run starts with two warm-ups. Startup covers showing
a newly constructed window in an existing QApplication. Most tests use
a 1440 × 900 two-way synthetic crossover with a complete angular sweep.
Error recovery uses a front sweep. Samples include settling events and
background jobs. Six steps alternate the wheel direction without waiting
for publication between steps. Resizing alternates 1140 × 760 and 1440 × 900.

| Operation | Samples per run | B median / p95 | C median / p95 |
| --- | ---: | ---: | ---: |
| Window startup | 8 | 98.90 / 99.72 | 102.12 / 110.65 |
| Switch diagram | 20 | 6.03 / 6.95 | 6.14 / 6.56 |
| Open SPL Curves | 16 | 0.33 / 0.43 | 0.33 / 0.43 |
| Open Directivity Curves | 16 | 0.56 / 0.59 | 0.56 / 0.59 |
| Direction filter | 16 | 24.19 / 31.58 | 24.59 / 32.13 |
| Range buttons | 16 | 29.72 / 30.17 | 30.29 / 30.54 |
| Linked frequency navigation | 12 | 36.31 / 36.96 | 36.53 / 36.72 |
| Measurement Cursor | 24 | 1.28 / 1.50 | 1.25 / 1.46 |
| Dynamic highlighting | 24 | 0.28 / 0.33 | 0.29 / 0.37 |
| Appearance change | 12 | 116.02 / 118.54 | 117.49 / 118.82 |
| Window resize | 14 | 42.72 / 46.55 | 42.79 / 46.30 |
| Component step | 12 | 104.64 / 129.89 | 105.19 / 121.64 |
| Six rapid steps | 10 | 191.03 / 201.19 | 192.35 / 202.34 |
| Error and recovery | 10 | 96.57 / 97.29 | 97.21 / 100.22 |

Window startup took about 3 ms longer at the median. A separate call
profile of window construction and first display recorded 14 frequency
label fits in C, including the initial measurement plots. Both versions
issued four PyQtGraph axis picture draws, 23 Crossover header arrangements
and 59 widget stylesheet assignments per window. The measurements do
not isolate a single cause. Linked navigation and resize medians changed
by less than 0.3 ms. The small samples limit tail estimates. Recheck
responsiveness and cold startup natively.

Across three rounds through all 54 combinations per run, both versions
held 3,988 widgets, 54 plot shells, 54 frequency-link connections, six
inspection images and no stale inactive plots. The two Drivers range layouts
add two persistent window descendants. Inspection image storage increased
from 2,497,972 to 2,518,588 bytes with the taller plot widgets. Long-term
native memory profiling remains open.

Ten rounds of opening unchanged menus and selecting the current direction
preserved all six plot cache keys and a sonogram image. Instrumentation
observed no solve, coherent sum, model refresh, spatial submission or
raster preparation. Existing tests now check the frequency unit on the
first tick, the painted label spans and the different action and range
button heights. The [frequency tests](../../tests/test_frequency_presentation.py)
cover arbitrary endpoints, density, independent controls and sonogram
inspection. Numerical acceptance criteria remain unchanged.

## Native acceptance

Native checks on Apple Silicon macOS covered compact headers, centered Curves,
regular-weight actions, shared grouped scaling controls in Drivers and
Crossover, consolidated Directivity filters, inline frequency units,
the larger plotting area and menu resource management fixes.

Open **View → Diagram Axes** to configure axis links.
Its **Synchronize SPL Axes** and **Synchronize Frequency Axes** actions
still control Crossover links. Drivers retains independent ranges.
The [menu test](../../tests/test_main_window.py) checks this label, the
existing actions, their order, default states and keyboard operation.

### Checklist for future native reviews

Use these checks for repeat reviews. The acceptance above records the
reported scope without inferring results for each individual check.

- Check both themes and System Default on a Retina screen. Restart and
  verify appearance, direction and individual curve choices.
- Compare Drivers and Crossover range controls and Show All. Inspect
  inline units from 20 Hz, 200 Hz, 1 kHz and fractional limits. Try
  identical and independent frequency ranges, extrema and secondary phase.
- Compare minimum and normal sizes and a larger font. Read units, title
  tooltips and triangles. Check hover, focus, disabled and pressed states.
- Select different and duplicate types with mouse and keyboard. Use Tab,
  Space, the two range buttons, wheel, trackpad, modifiers, links and Reset View.
- Try both Directivity planes with many angles. Change sides, hide 0° and
  return. Inspect Spinorama details, mixed and DI-only views, impedance
  phase, both sonogram settings and conventional Group Delay.
- Step a component rapidly, enter and recover from an invalid circuit,
  check for flicker or stale traces and repeat navigation and theme changes.
  Check Measurement Cursor and highlighting throughout.
