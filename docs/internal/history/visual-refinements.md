# Phase 7.3-A.2 visual review

The [native feedback corrections](#native-feedback-corrections) follow
the first Apple Silicon visual review. The table below describes the
7.3-A.2 implementation. [Phase 7.4-A](../../user-guide/appearance.md) supersedes its
driver and Sum colors. Earlier measurements are retained separately.

The original comparison used the uncommitted 7.3-A.1
workspace. Both local and remote main were still at `a7eb48c` during
setup. The comparison uses the preserved A.1 tree with linked axes.
The local sibling folder `LoudspeakerStudio-Visuals-7.3-A.2-20261218`
contains the external gallery, probes and baseline patch. Open
`gallery/index.html` there and choose the theme and scale. The project
repository contains no captures or benchmark fixtures.

## Curve styles

[Curve styles](../../../src/loudspeakerstudio/ui/curve_styles.py) use the
underlying metric key, independent of the menu label or visible subset.
These are the existing result types. Availability and default selections
still come from the scientific results and presentation preferences.

| Identity | Light | Dark | Logical px |
| --- | --- | --- | ---: |
| On Axis, Sum and Crossover 0° | #202832 | #F0F3F6 | 1.8 |
| Listening Window | #16803C | #65D982 | 1.3 |
| Listening Window (Partial) | #087845 | #53DDA4 | 1.3 |
| Available-Angle Energy Average (AAEA) | #175BC4 | #599FFF | 1.3 |
| Horizontal Reflections (Partial) | #B85200 | #FFAA42 | 1.3 |
| Available-Angle DI | #D41468 | #FF609D | 1.4 |
| Horizontal Reflections DI (Partial) | #7035B8 | #BA8CFF | 1.4 |
| Sound Power | #006E85 | #45D6EA | 1.3 |
| Estimated Sound Power | #007487 | #50D6DE | 1.3 |
| SPDI | #204FB3 | #78A9FF | 1.4 |
| Estimated SPDI | #6145C2 | #B59BFF | 1.4 |
| Early Reflections | #AF5500 | #FFAD56 | 1.3 |
| Early Reflections (Partial Rear) | #A94B08 | #FFB866 | 1.3 |
| ERDI | #7C32AD | #CC89FF | 1.4 |
| ERDI (Partial Rear) | #943167 | #FFA4CA | 1.4 |
| PIR | #706100 | #DEDC63 | 1.3 |
| Driver ranks 0–3 in SPL and Acoustic Phase | #006F85, #B51A76, #39780F, #394DBB | #56D6EA, #FF79BD, #98DD68, #94A1FF | 1.3 |
| 15°, 30°, 45° | #2535C8, #AC159D, #CC1746 | #9393EC, #D979E7, #E87D98 | 1.3 / 1.2 |
| 60°, 75°, 90° | #C45B00, #598000, #00814C | #E4B567, #A7E467, #67E495 | 1.3 / 1.2 |

Levels are solid. Indices retain their dashed lines with flat ends so
small gaps stay open. Labels distinguish estimated, partial and restricted
domains. Mixed views keep the invisible index scale and DI-only views
the dedicated left scale. The neutral trace is narrower than the former
2.6 physical pixels at 1× to expose nearby contributors. Multiplying
cosmetic widths by the display ratio keeps the intended detail at 2×.
Highlighting retains hue and dash length. The 1.3 px secondary phase
overlay remains dashed.

The real two-way review prompted a swap between AAEA and Available-Angle
DI. Blue AAEA separates from orange Horizontal Reflections. A pink dashed
index separates from violet HRDI.
A slightly darker orange than the proposed Light value improves thin
line contrast. The partial window has its own green. Olive/yellow PIR
avoids a second brown beside Early Reflections. AAEA and HRDI differ
in both hue and line pattern. Green and orange and some dense angular
pairs can remain difficult to distinguish with impaired color vision.
Use the highlight, explicit names, sign and line pattern together.
No clinical color-vision evaluation was performed.

Further driver ranks follow the existing 137° progression. Off-axis
hues advance by 137.508° per 5° of absolute angle, from 187°. Light
Crossover maps that position around a continuous RGB wheel through the
six specified anchors, closing at cyan #00758D. This also covers irregular
and rear angles. Dark keeps the original HSL mapping and visibility
adjustment. At 1× and 2× a 1.3 px Light secondary stroke improved clarity
without noticeably obscuring neighbors in the dense fixture. Dark retains
1.2 px. The 0° reference stays at 1.8 px in both. Share hues across planes and
signs. In Crossover Both mode negative directions are dashed. A single
side is solid. Mirrored traces can coincide exactly. The Drivers table
uses solid lines for both signs, retaining distinguishable swatches by
reducing negative saturation from 70% to 50%. Its measured 0° retains
the existing amber key (#AC5500 / #FFC260).

## Initial visual checks before native review

The gallery contains 106 pairs in Light and Dark with the same saved
synthetic projects. It includes a routed passive two-way, 0° through 90°
in 15° steps with horizontal symmetry and no vertical recordings, a
complete 70-direction case, and an eligible two-plane front case with
symmetry and E90 enabled. The practical case can show the shared forward
axis in Vertical. A separate set of 24 rotated symbols exercises selection.
The font case uses 130% at 1×. Remaining comparisons include both 1× and 2×.
PNG inspection showed the former gear was much smaller than the available
header slot. The 18 px SVG occupies that slot without shifting Curves.
Selected labels now stand out alongside the symbol. Dense overlays still
need hover or filtering to distinguish crossings.

Minimum nominal contrast across all Spinorama inks against canvas, major
and minor grid respectively was 4.95, 3.45 and 4.32 in Light and 6.17,
3.89 and 4.98 in Dark. Ratios use linear sRGB relative luminance with
0.05 added to each luminance before division. In the rendered practical
plot, sample pixels in the trace region within 20 RGB units of each
target ink and compare their median RGB with the canvas. AAEA and HRDI
gave 5.10 and 7.27 in Light at 1× and 5.12 and 7.27 at 2×. Dark values
were 6.14 and 6.90 at 1× and 6.17 and 6.90 at 2×. These samples represent
the line cores. Edge blending, crossings and overdraw reduce local contrast.

See [interaction and selection](../ui-design-guidelines.md#delayed-curve-identification)
and [timer ownership](../../development/architecture.md#curve-highlighting). Directivity
currently exposes measured, shared-axis and mirrored responses. No
interpolated angular traces are synthesized for inspection.

## Initial offscreen performance

Apple Silicon, Python 3.13.18, PySide6 6.12.1, 1440 × 900 at 1×.
Three runs per build in alternating order with isolated settings. Ignore
five warm-up operations per group and pool the rest. Wall time includes
queued GUI processing. Component edits also wait for publication. Six
active plots throughout. Seven uses SPL in the practical workspace,
mixed uses both signs on the horizontal plot, dense uses both measured
signs in the complete case. Other sets repeat SPL or Spinorama six times.
Rapid alternates two trace positions. Popup includes entry, a forced
timeout callback in A.2, paint and exit. A.1 only had entry and exit.
The intentional dwell is excluded from that comparison. Twelve real
timeouts measured 551.9 / 556.6 ms including polling and event delivery.

| Operation | N per build | A.1 median / P95 ms | A.2 median / P95 ms |
| --- | ---: | ---: | ---: |
| seven hover | 288 | 0.104 / 0.122 | 0.105 / 0.118 |
| seven rapid | 240 | 0.204 / 0.226 | 0.209 / 0.226 |
| seven popup | 120 | 0.384 / 0.444 | 0.612 / 0.710 |
| seven cursor | 192 | 1.090 / 1.376 | 1.079 / 1.286 |
| mixed hover | 288 | 0.192 / 0.206 | 0.192 / 0.209 |
| mixed rapid | 240 | 0.292 / 0.338 | 0.300 / 0.326 |
| mixed popup | 120 | 0.472 / 0.501 | 0.730 / 0.833 |
| mixed cursor | 192 | 1.106 / 1.299 | 1.100 / 1.290 |
| select | 120 | 1.126 / 1.256 | 1.290 / 1.425 |
| axis | 120 | 23.699 / 24.554 | 22.780 / 23.415 |
| replace | 120 | 7.550 / 9.019 | 7.403 / 7.952 |
| edit | 72 | 54.288 / 56.147 | 52.901 / 53.986 |
| theme | 60 | 88.168 / 89.573 | 87.939 / 89.279 |
| six spl hover | 288 | 0.103 / 0.114 | 0.105 / 0.120 |
| six spl rapid | 240 | 0.204 / 0.228 | 0.211 / 0.231 |
| six spl popup | 120 | 0.377 / 0.426 | 0.618 / 0.710 |
| six spl cursor | 192 | 1.070 / 1.220 | 1.069 / 1.217 |
| six spin hover | 288 | 0.130 / 0.146 | 0.134 / 0.148 |
| six spin rapid | 240 | 0.232 / 0.255 | 0.239 / 0.268 |
| six spin popup | 120 | 0.414 / 0.451 | 0.707 / 0.760 |
| six spin cursor | 192 | 1.169 / 1.276 | 1.173 / 1.282 |
| dense hover | 288 | 0.394 / 0.420 | 0.397 / 0.429 |
| dense rapid | 240 | 0.496 / 0.533 | 0.504 / 0.549 |
| dense popup | 120 | 0.678 / 0.704 | 0.948 / 1.025 |
| dense cursor | 192 | 1.235 / 1.379 | 1.247 / 1.403 |

Selection changes repaint upright labels as well as the symbol, adding
0.16 ms at the median. Drawing and removing a name adds about 0.23–0.29 ms
per complete cycle. Instrumented tests verify that entry and display reuse
the six plot images and never invoke the network solver, coherent sum
or live submission. Sustained pick and cursor costs remain close to the
reference. Theme changes and completed component edits are still much
more expensive than pointer handling. Local samples do not predict
native frame times, memory behavior or performance on another platform.

## Initial validation

The original targeted run passed 136 of 137 cases. A repeat failed the
other parameter of the same sweep test. The initial asynchronous result
replaced seven injected traces with three actual directions. The test
now waits for initial publication before injection. Its hit assertions
are unchanged. Two pen assertions now require the exact revised logical
width times device ratio. Two action lists now check the new separator
before Delete. The dense measurement test still requires 37 unique keys.
No existing pixel check or scientific tolerance was relaxed.

Twenty-five [new test cases](../../../tests/test_visual_refinements.py) bring
the total to 2,245. With Qt Offscreen and warnings as errors, 2,237
passed and eight known longdouble cases skipped. All 380 targeted 2×
tests passed. The same three saved projects yielded identical names,
origins and SHA-256 digests of the frequency, level, phase and displayed
ordinate arrays across 132 plotted series. The [handover](../development-status.md)
records final native acceptance after the corrections below.

## Native feedback corrections

The local sibling directory `LoudspeakerStudio-NativeReview-7.3-A.2-20261218`
contains the verified pre-edit source archive under `backup/` and the
updated `gallery/index.html`. The latter has 94 pairs. The measurements
directory contains the two width trials. Open the full-size PNGs for
pixel-level comparisons. The count fixture includes seven disconnected
passives to verify physical counts independently of the driven paths.

The six corrections cover the Spinorama swap, Light Directivity, symbol
and caption hover, actionable diagnostics, instance counts and the
Spinorama settings menu. See [feedback and counts](../../user-guide/schematic-editor.md#feedback-and-counts)
and [settings access](../ui-design-guidelines.md#spinorama-header-in-phase-73-a2).
No label placement or new component state was introduced.

All six Dark horizontal and vertical Directivity captures at 1× and 2×
matched the corresponding input PNGs byte for byte. Across integral angles
from 0° to 180° the minimum nominal contrast against the canvas was
4.34 in Light and 6.32 in Dark. Some responses still coincide exactly.
Three saved fixtures yielded identical frequency, magnitude, phase and
projected ordinate digests, names and origin strings for 132 traces.
Twelve real label waits gave 551.0 / 551.5 ms median / P95.

The table compares the initial and revised A.2 builds under the same
offscreen conditions as the initial comparison. Each side now includes
the forced identification callback. Three runs per build alternated order.
The symbol hover probe moved between a resistor and capacitor. Timings
include event handling and paint, with no delay added for identification.

| Operation | N per build | Initial median / P95 ms | Revised median / P95 ms |
| --- | ---: | ---: | ---: |
| seven hover | 288 | 0.105 / 0.123 | 0.105 / 0.118 |
| seven rapid | 240 | 0.211 / 0.227 | 0.212 / 0.271 |
| seven popup | 120 | 0.621 / 0.760 | 0.628 / 0.771 |
| seven cursor | 192 | 1.089 / 1.283 | 1.115 / 1.550 |
| mixed hover | 288 | 0.199 / 0.240 | 0.196 / 0.223 |
| mixed rapid | 240 | 0.313 / 0.379 | 0.303 / 0.338 |
| mixed popup | 120 | 0.745 / 0.859 | 0.737 / 0.849 |
| mixed cursor | 192 | 1.128 / 1.372 | 1.109 / 1.292 |
| symbol hover | 360 | 5.409 / 5.869 | 5.705 / 6.246 |
| select | 120 | 1.288 / 1.466 | 1.317 / 1.522 |
| axis | 120 | 22.770 / 25.023 | 22.804 / 24.526 |
| replace | 120 | 7.586 / 8.867 | 7.424 / 8.301 |
| edit | 72 | 52.752 / 54.777 | 53.741 / 55.718 |
| theme | 60 | 88.769 / 96.701 | 87.786 / 93.966 |
| six spl hover | 288 | 0.108 / 0.127 | 0.107 / 0.137 |
| six spl rapid | 240 | 0.212 / 0.244 | 0.213 / 0.244 |
| six spl popup | 120 | 0.618 / 0.684 | 0.622 / 0.717 |
| six spl cursor | 192 | 1.080 / 1.638 | 1.070 / 1.231 |
| six spin hover | 288 | 0.134 / 0.144 | 0.134 / 0.165 |
| six spin rapid | 240 | 0.239 / 0.276 | 0.240 / 0.278 |
| six spin popup | 120 | 0.711 / 0.799 | 0.715 / 0.820 |
| six spin cursor | 192 | 1.175 / 1.445 | 1.186 / 1.658 |
| dense hover | 288 | 0.397 / 0.424 | 0.404 / 0.488 |
| dense rapid | 240 | 0.504 / 0.534 | 0.512 / 0.598 |
| dense popup | 120 | 0.943 / 1.038 | 0.958 / 1.273 |
| dense cursor | 192 | 1.240 / 1.479 | 1.251 / 1.498 |

A second three-run probe investigated higher P95 values for cursor
motion and dense identification. Direct pointer delivery to the schematic
gave 5.534 / 6.424 ms before and 5.797 / 6.646 ms after. The additional
caption work costs about a quarter millisecond at the median. Cursor
motion across 480 samples per build gave 1.106 / 1.375 versus
1.116 / 1.455 ms. The dense popup cycle across 360 samples per build
gave 0.962 / 1.146 versus 0.953 / 1.137 ms. The larger initial tail
increase did not recur at the same magnitude. These local runs cannot
establish native performance. The same six plot images and published
snapshot survived schematic hover. A burst of 20 wheel edits produced
no view or diagnostic show, hide or resize events. The regression tests
also check geometry and zoom when a missing impedance is restored.
