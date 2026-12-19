# Appearance and scientific curves in Phase 7.4-A

## Local choice and effective theme

**View → Appearance** offers System Default, Light and Dark. The toolbar
button always saves the opposite of the effective theme as an explicit
selection. Return to System Default in the menu to resume desktop tracking.

[Appearance](../src/loudspeakerstudio/ui/preferences.py) reads
`appearance/preference` from the existing local QSettings instance.
Only the strings `system`, `light` and `dark` are recognized.
Missing or invalid values select System Default without an automatic
write. Module imports create no settings. The choice survives a restart,
project or version change, workspace switch and diagram reset. The
project, undo history, schema 3 and scientific inputs are independent.

[MainWindow](../src/loudspeakerstudio/ui/main_window.py) resolves the
effective theme before the first show. It reads
[Qt's platform color scheme](https://doc.qt.io/qt-6/qstylehints.html#colorScheme-prop)
without setting a platform override or inferring the desktop choice from
the application palette. Qt can report a change before updating its
palette. A queued connection reads the latest hint and rechecks the
current preference. Only an effective transition repaints the workspace.
Explicit choices ignore notifications. Unknown uses the historical Dark
appearance while keeping system tracking enabled. Desktop support depends
on Qt and its platform integration. Offscreen returned Unknown here.

Active diagrams restyle in place. Curve menus rebuild their color keys on
opening. A visible curve menu closes on a theme change. Hidden diagram
instances release drawing resources and pick up a changed theme on return.
Open About and measurement import dialogs refresh their custom styling.
The scheme connection is released on accepted close.

The private two-way regression compared 15 grids, complex responses,
conventional delays and masks against the prior reference byte for byte.
A second check examined ten consecutive theme changes with three delay
curves. All 221 distinct buffers in the current results, spatial snapshot
and delay cache retained their identity and contents. Network solve,
coherent sum, model refresh and live submission counts were all zero.

## Curve identity

[Palette A](product-requirements.md#scientific-curve-palette-a) lives in
[curve styles](../src/loudspeakerstudio/ui/curve_styles.py). The complete
active version circuit supplies a slot per schematic component UUID before
filtering the active paths, successful responses or visible curves. Two
symbols can use the same imported measurement and retain separate colors.

- D1 through D6 reserve the six approved slots. A numbered reference Dn
  keeps its slot across reordering, duplication, switching versions and
  reopening. Removing an earlier number leaves a hole for reuse.
- For other labels, keep surviving assignments where free, then allocate
  remaining slots in stored circuit order. Numbered references take
  priority. Renumbering, custom labels and conflicting designations can
  therefore change colors after structural edits or reopening. No color
  metadata enters the project.
- D7 starts at 187° hue and subsequent slots advance by 137.508° with
  the existing lightness adjustment. D7 and D8 are #187D8B and #9C1C68
  in Light, #67D6E4 and #E779BA in Dark. Similar colors are possible
  in larger sets. Line styles and widths remain unchanged.

SPL, Acoustic Phase and conventional Group Delay use the same keys for
the 1.8 logical pixel system trace and 1.3 pixel driver traces. Impedance
and extrema use primary blue. The optional phase retains its dashed pen
and independent degree scale. Inspection markers, highlighting, menu
swatches and delayed identification use the same trace identity. Explicit
Data Tips retain priority over the approximately 550 ms hover label.

In Drivers, measured impedance uses blue and acoustic records without
an angle use series slots. Table swatches and curves agree. Measured 0°
stays amber and signed angles retain their own colors. Spinorama On Axis
and Crossover Directivity 0° retain #F0F3F6 in Dark, separately from
the system's #E8EDF2. Other [spatial styles](visual-refinements.md#curve-styles),
sonogram palettes, schematic accents, diagnostics and branding are unchanged.

### Identity checks at the checkpoint

A project driver owns the measurement assignment and a persistent
`driver_id`. Its display name can change or repeat. A schematic driver
symbol has a separate persistent `component_id` and an editable designation
such as D1. Duplicating a crossover version preserves these component IDs.
Multiple symbols can share one project driver and still have distinct
colors. Visibility filters have no part in slot assignment.

Ten Offscreen cases used a two-way project, saved and reopened each
variant, then loaded it again in a separate application process.
With D1 followed by D2, changing display names, renaming either symbol
or both to custom designations, sharing one recording and switching
between duplicate versions preserved the blue and orange assignments.
Hiding individual curves also preserved both identities.

The distinction matters when numbers become available again.

- Rename D1 to Woofer and insert a new D1. The new symbol takes blue,
  D2 stays orange and Woofer moves to the third slot. Removing that new
  symbol leaves Woofer in slot three during the session. Reopening puts
  it back in the first free slot.
- Rename both symbols and delete the first. The survivor keeps orange
  in memory but takes blue after reload. Swapping the two numbers before
  replacing both with custom labels can also reverse colors on reload.

Schema 3 stores the current designations, identities and circuit order.
It has no history of earlier numbers. Two edit histories can therefore
produce the same saved circuit with different session colors. A UUID
alone cannot recover the former number. The accepted mapping remains
unchanged. Consider portable slot history only under a future design
decision if this matters in practice.

## Rendered review

The external local gallery contains 41 pairs comparing the base with
7.4-A, including a private two-way, synthetic three- and four-way systems,
six and eight identities, crossing traces, inspection, both workspaces
and reactivation. The 2× minimum-window example uses 828 × 630
logical pixels and 125% application font size. The partial Spinorama and
combined spatial, angular and Turbo/Classic comparison PNGs were byte
identical across revisions in each theme.

Against the canvas, nominal driver colors 1–6 have relative luminance
contrast ratios of 4.64–6.43 in Light and 6.52–10.30 in Dark. These
figures use linear sRGB and (lighter + 0.05) / (darker + 0.05). Thin
antialiased edges and grid crossings have lower local contrast. The
neutral sum remains prominent. Exact overlaps can hide another trace.

For an indicative color vision review, render the six-driver chart
with the [Machado matrices](https://raw.githubusercontent.com/colour-science/colour/develop/colour/blindness/datasets/machado2010.py)
at severity 1 for protanomaly and deuteranomaly. Transform pen and
canvas colors in linear sRGB, clip, then encode to sRGB. Leave labels
and grids intact. Blue/violet and orange/yellow can become difficult
to separate, particularly at crossings. Use identification, Data Tips
and curve isolation. Consider optional direct labels or alternate line
patterns after owner review. No clinical evaluation or palette change
is implied.

## Local measurements

Apple Silicon, Python 3.13.18, PySide6 6.12.1, Fusion and Qt Offscreen.
Compare `a26ad68` with 7.4-A using isolated settings. Fresh processes
measured imports through the first event cycles, excluding interpreter
launch. Four samples per condition alternated revision order. Medians
were 836 → 688 ms for Light, 781 → 676 ms for Dark and 772 → 685 ms
for System Default. The baseline had only session themes. It required
applying Light after constructing a dark window and used Dark as the
System Default comparator. Import caches differ between the extracted
baseline and working tree. These observations cannot establish a native
startup speedup.

The following medians in milliseconds use an existing application, two
warmups unless noted, and event processing through settled results.
The final paired run used a 1440 × 900 two-way project. The mixed grid
contained SPL, Group Delay, impedance, Spinorama and both sonograms.

| Operation | Samples | Standard before → after | Mixed before → after |
| --- | ---: | ---: | ---: |
| Window creation with Light | 8 | 153.52 → 105.63 | — |
| Window creation with Dark | 8 | 109.05 → 100.33 | — |
| Window creation with System Default | 8 | 100.73 → 99.89 | — |
| Toolbar switch | 10 | 85.93 → 89.05 | 80.92 → 86.26 |
| Further switches | 40 | 84.38 → 85.33 | 82.53 → 85.24 |
| Reactivation after theme change, including first return | 10 | 8.02 → 8.05 | 8.51 → 8.69 |
| Component adjustment | 10 | 57.08 → 56.89 | 55.72 → 56.75 |
| Measurement Cursor | 24 | 1.18 → 1.11 | 1.09 → 1.11 |
| Highlight movement | 24 | 0.28 → 0.28 | 0.28 → 0.31 |
| Linked frequency navigation | 10 | 19.67 → 20.12 | 15.04 → 15.35 |
| Version switch | 8 | 44.51 → 44.32 | 48.51 → 49.28 |
| Reopen project | 8 | 66.21 → 68.71 | 79.90 → 83.02 |

The 40-switch p95 was 94.40 → 92.13 ms and 88.55 → 94.48 ms
respectively. An earlier run had a larger standard median difference
(82.56 → 90.79 ms) and a smaller mixed difference (82.19 → 81.69 ms).
A follow-up of 160 mixed switches yielded block medians of 84.47,
81.52, 81.21 and 81.67 ms. No sustained slowdown emerged. The process
footprint rose from 150.49 to 156.52 MiB between switches 40 and 160.
Each check found 1,058 widgets, 1,170 child objects, 208 scene items,
six cursor images totaling 2,469,788 bytes, nine shells and no stale
inactive resources. One scheme subscription remained until close, then
zero.

A separate 400-switch comparison used complete two-plane coverage and
two populated sonograms. Between switches 40 and 400 the allocator's
reported used memory rose from 94.27 to 108.56 MiB on the baseline and
94.63 to 108.62 MiB on 7.4-A. Physical footprint varied more, from
177.92 to 190.67 MiB and 181.38 to 205.50 MiB respectively. These
overlapping measurements cannot be added. In both runs the sonogram
pixmap keys stayed constant, and both panels released their fields and
images when replaced. Widget, scene, subscription and cached image counts
stayed constant over the samples. The similar allocator trend predates
7.4-A. Its origin and native long-session footprint remain open.

## Native acceptance

The product owner completed native acceptance of Phase 7.4-A on Apple
Silicon macOS and explicitly approved the appearance of scientific
Palette A. This acceptance applies to that platform. The following
checks remain a guide for regression and other platforms. Individual
native outcomes were not recorded. Extended memory validation remains open.

- Launch with first-use and saved choices. Check the first visible frame,
  menu, sun/moon action, tooltip, keyboard operation and restart.
- Change the actual desktop scheme under System Default and each override.
  Return to System Default with the opposite desktop theme already active.
- Inspect Drivers, Crossover, open dialogs, schematic, properties, menus,
  inspection, diagnostics and reactivated plots at normal and enlarged
  sizes. Check both device scales and dense crossings.
- Change projects, versions, selections and layouts. Verify unchanged
  dirty state, diagram interactions and responsiveness during prolonged use.
  Repeat on other desktop platforms before making compatibility claims.
