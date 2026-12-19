# Horizontal and Vertical Sonograms in Phase 7.3-B

## Reading a plot

Select **Horizontal Sonogram** or **Vertical Sonogram** from any Crossover
plot title. Compare the same plane beside Directivity or duplicate a plot
with another reference. In the [7.4-D defaults](diagram-layouts.md),
slot 6 is Horizontal Sonogram. Choose 2 × 3 to reveal it.
**Sonogram Settings…** changes the current position and type.
Each position and type remembers the reference, palette, span, upper
limits, angular range, interpolation, isobar settings and frequency link
locally across restarts.
**Spatial Calculation Settings…** changes system-wide assumptions.

Frequency runs logarithmically from left to right, initially 20 Hz to 20 kHz
unless another saved or linked range applies. The existing axis links,
coordinated labels, cursor group and Reset View apply. Angles increase
upward. Choose ±90° (default), ±45°, ±60°, ±180°, 0° to 90° or −90° to 0°.
Use **Axis Settings…** for custom limits within ±180°. SPL synchronization
and the level wheel leave degrees and color scales alone. Layout reset
restores assignments and retains local presentation preferences, including
the two upper limits and the link choice. Project schema 3 is unchanged.

**Measurement Cursor** shares frequency. The active plot also marks the
angle and reads the field at the pointer. The Data Tip identifies a system
sum at a measured angle, a mirrored direction, an interpolated bracket
(including mirror use), a discrete band with its source angle, or unavailable
data. It uses the same bounded placement as the other diagrams. No pixel or
contour supplies a scientific value.

## Directional evidence

The [application adapter](../src/loudspeakerstudio/application/sonogram.py)
consumes the Directivity sweep and exact spatial observations from the
same [live publication](live-spatial.md). It retains original measured
directions and their calculated sums. Active topology, complex electrical
transfer, driver responses, polarity, level, time and distance corrections
and coherent summation have already been applied. Keep this order even
when a crossover causes a deep cancellation. Never interpolate individual
drivers for this display. The adapter does not feed back into Spinorama.

The [Qt-free field](../src/loudspeakerstudio/simulation/sonogram.py) checks
the common level reference and spatial source evidence across a plane.
Conflicting references can therefore withhold a whole map even when a
single line can be shown separately. Unnormalized levels retain **dB SPL**
only for absolute calibration and **dB rel.** for relative measurements.
For a compatible finite 0° reference the default **dB re 0°** is

```text
D(f, θ) = L(f, θ) − L(f, 0) = 20 log10(|P(f, θ)| / |P(f, 0)|).
```

Here P is the coherent system pressure on the common scale. Valid forward
samples give exactly zero. A larger off-axis magnitude gives a positive
difference. A deep forward dip can make that difference large. Inspect
the unnormalized view alongside it. An exact directional zero is −∞ dB,
mapped to the lowest color. A zero or absent forward magnitude makes
normalization unavailable at that frequency. There is no substitute floor.
Invalid inputs are rejected upstream. Internal NaN cells denote missing
evidence and remain transparent.

- Preserve each original angular knot and sample grid. For other positive
  frequencies use the Directivity line convention of linear dB segments
  in log10 Hz, within the row's measured bounds. Break segments incident
  on −∞. Each contributing direction and the reference must support the
  requested frequency. No row expands another row's frequency coverage.
- Use signed angles in the existing measurement convention. A valid shared
  0° or rear axis can anchor either plane. A plane needs its own off-axis
  sums. A measured rear point anchors both −180° and +180°. Without it the
  seam stays open. The integrated [E90 estimate](rear-energy.md) provides
  no pixel, directional pressure or phase.
- Global symmetry can supply an exact missing direction in the same plane.
  Preserve measured asymmetry and reserve failed directions. A positive
  horizontal sweep from 0° to 90° every 15° works directly. Without symmetry
  its negative half stays blank. With horizontal symmetry it can cover ±90°.
  Neither case supplies vertical measurements.
- With interpolation on, take adjacent supported directions a and b on
  that signed axis, including approved mirrors. Require b − a at most the
  spatial gap limit (15°). For t = (θ − a)/(b − a) interpolate pressure
  magnitude as (1 − t)|Pₐ| + t|Pᵦ|. Reuse the stable log-domain magnitude
  routine in [angular.py](../src/loudspeakerstudio/simulation/angular.py)
  after aligning the needed frequencies. This preserves unequal spacing
  and exact knots, introduces no angular overshoot and estimates no phase.
  The gap limit is a project constraint. Coarse data can miss narrow lobes
  and nulls even within that limit.
- With interpolation off, display the nearest source in each band inside
  the observed extent. Split adjacent bands at their midpoint, giving ties
  to the lower angle. Limit each half-width to half the gap limit. Leave
  larger gaps open and withhold bands assigned to failed directions.
  A band reports its source value without asserting another measurement.

[Tylka, Sridhar and Choueiri](https://3d3a.princeton.edu/sites/g/files/toruqf931/files/documents/Tylka_AES139_3D3ADirectivity.pdf)
describe horizontal and vertical orbits and on-axis-normalized contour
plots. [Hughes](https://www.excelsior-audio.com/Publications/Hughes_-_Loudspeaker_Directivity_Improvement_Using_Low_Pass_%26_All_Pass_Filters_%28AES125%2C_2008-10%29.pdf)
illustrates crossover directivity in frequency-angle maps.
[Klippel's directivity training](https://www.klippel.de/training/attachments/training8/Training_8_Measurement_of_Loudspeaker_Directivity_en.pdf)
discusses angular sampling limits and
[Klippel's measurement paper](https://www.klippel.de/fileadmin/klippel/Files/Know_How/Literature/Papers/Holographic%20Nearfield%20Measurement%20of%20Loudspeaker%20Directivity.pdf)
discusses symmetry assumptions. The local gap rules, display resolution
and contour choices here are engineering decisions. Systematic numerical
comparison with VituixCAD remains deferred to Phase 4.4.

## Color and isobars

The right legend uses fixed limits during editing. Choose 15, 20, 25, 30,
40, 50 or 60 dB of span. The upper limit is independently remembered per
reference mode from −150 to +150 dB. Defaults are −30 to 0 dB normalized
and 70 to 100 dB unnormalized. Adjust the latter to the recording scale.
Use +3 or +6 dB for positive deviations. Clipping affects only the lookup
index. Both themes use the same 256 entries.

Turbo comes from PyQtGraph's bundled `colors/maps/turbo.csv` at runtime.
The installed PyQtGraph 0.14.0 file credits Anton Mikhailov and identifies
Apache-2.0. All 256 sRGB triplets matched the
[original lookup table](https://gist.github.com/mikhailov-work/ee72ba4191942acecc03fe6da94fc73f)
when checked for the 7.3-B checkpoint.
No table is vendored. The [Apache license, section 4](https://www.apache.org/licenses/LICENSE-2.0)
permits redistribution subject to its conditions. Include its license,
retain applicable attribution and notices, and identify any modified
files when packaging. The [Apache Software Foundation](https://www.apache.org/licenses/GPL-compatibility.html)
documents GPLv3 compatibility. Classic interpolates the approved sRGB
channels linearly at equally spaced stops from low to high.

```text
#180B65 #173CA5 #0084DC #00D8CC #36DC67 #D4E92C #FFC21C #F55C0E #B40924
```

Isobars start off. Choose 3, 6 or 10 dB multiples above the bottom and
through the top of the scale. The [NumPy implementation](../src/loudspeakerstudio/ui/sonogram_raster.py)
uses marching squares on the unclipped grid. Interpolate crossings
linearly on dB edges. Equality belongs to the high side. In diagonal
saddles keep the high corners disconnected, one of the two consistent
[connectivity choices](https://scikit-image.org/docs/stable/api/skimage.measure.html#skimage.measure.find_contours).
Skip cells with any missing or infinite corner, intervening failed angles
or distinct discrete bands. Isobars describe the sampled field. They do
not increase angular resolution.

## Rendering and ownership

One level field per visible plane feeds a logarithmically spaced 960-column
display grid across the union of recorded frequencies and 361 rows at 1°
spacing. This is close to the usual 958-frequency working grid. Fixed
sampling limits work and memory at 2× and keeps isobars stable on resize.
The image transform aligns cell centers and contour vertices. Nearest-cell
display avoids blending across missing data. At extreme zoom, boundaries
can differ by half a cell and isolated, sub-degree or narrow spectral
features may disappear. Inspect the continuous coordinates or original
lines for detail. Screen scale never increases measurement resolution.

[SonogramJobs](../src/loudspeakerstudio/ui/sonogram_jobs.py) accepts the
current publication and keeps one running batch plus the latest request per
visible plot. A single worker owns numerical preparation. A field identity
and immutable options identify eligible recipients. Keep one raw float64
grid per active plane and interpolation mode (about 2.64 MiB each).
Normalize once per compatible batch, reuse equal contour levels and map
packed colors with NumPy. A 960 × 361 RGBA buffer costs about 1.32 MiB.
Only the GUI thread creates QImage, QPixmap and graphics paths. Identical
views share Qt storage. The existing display cache handles cursor redraws.
A resize, navigation or inspection never resubmits the simulation or raster.

Compatible edits retain the last picture and suspend inspection until
replacement. An incompatible project, version, failed calculation or
retirement clears old data. Retiring a plot releases its paths, image,
inspection cache and field. A running obsolete job may finish with its
detached inputs. It cannot deliver to a retired plot. The worker has no
widget references. Closing drops pending work and the worker handle.

## Performance and resource checks

Compare a clean export of `2df5b02f933e4fb8437b913ecb57932f3ca32a85`
with this phase in the same environment. ARM64 macOS 15.3.2, Python
3.13.18, PySide6 6.12.1, Qt Offscreen at 1×, 1440 × 900 logical pixels
and temporary settings. All timing triples give **median / P95 / maximum**
in milliseconds. Samples follow three warm-ups unless specified. The
runs exercise real controls and worker completion, without native input,
window composition or refresh-rate guarantees.

The timing pass used the [two-way example](pre-sonogram-review.md#measurement-protocol)
with 121 input points per recording. C uses seven positive-side horizontal
directions including 0°, mirrored. G uses both planes at 10° intervals
with both shared axes (70 directions). Three- and four-way fixtures use
the filtered scientific regression systems with G coverage. The private
case selects H and an empty V. Six equal plots share H. Mixed uses six H
views with alternating palettes and spans of 15, 20, 30, 40, 50 and 60 dB.
Isobars adds 6 dB contours to the mixed case. An edit is one alternating
E-series wheel step. A burst delivers six consecutive alternating steps
before waiting. Times include processing events through the latest result.

| Configuration | Edit (16) | Burst (16) | Cursor (60) |
| --- | ---: | ---: | ---: |
| Base C | 58.88 / 63.82 / 66.65 | 141.80 / 160.61 / 188.12 | 1.19 / 1.36 / 1.57 |
| Default C | 57.41 / 59.43 / 59.92 | 139.25 / 177.11 / 204.50 | 1.45 / 1.79 / 2.07 |
| One H C | 66.28 / 70.21 / 72.76 | 145.30 / 149.69 / 150.44 | 1.25 / 1.55 / 1.71 |
| H + V G | 134.43 / 139.01 / 139.05 | 219.76 / 236.27 / 254.39 | 1.33 / 1.85 / 1.95 |
| Six H C | 47.54 / 48.17 / 48.23 | 122.83 / 123.59 / 123.75 | 1.11 / 1.37 / 1.55 |
| Mixed C | 60.23 / 75.58 / 83.42 | 132.82 / 137.17 / 144.70 | 1.14 / 1.44 / 1.53 |
| Isobars C | 82.28 / 83.37 / 83.41 | 144.63 / 153.88 / 162.49 | 1.05 / 1.25 / 1.39 |
| Private | 72.72 / 74.18 / 74.43 | 211.79 / 213.57 / 214.16 | 1.18 / 1.37 / 1.57 |
| Three-way G | 161.74 / 163.27 / 163.40 | 280.12 / 321.93 / 364.07 | 1.19 / 1.32 / 1.40 |
| Four-way G | 176.42 / 203.11 / 204.95 | 313.15 / 316.82 / 317.02 | 1.24 / 1.32 / 1.59 |

The cursor moves in frequency across the first plot. Paint invalidates all
six plot caches and grabs the workspace. Resize alternates between
1280 × 820 and 1440 × 900. Swapping alternates the first cell between
Acoustic Phase and H (Horizontal Directivity in the default layout).
Project reload and version activation include scientific refresh.

| Configuration | GUI paint (12) | Resize (12) |
| --- | ---: | ---: |
| Base C | 13.02 / 13.80 / 13.93 | 30.03 / 32.66 / 34.50 |
| Default C | 13.17 / 13.99 / 14.05 | 29.48 / 31.85 / 32.80 |
| One H C | 11.69 / 12.10 / 12.15 | 28.14 / 31.17 / 31.99 |
| H + V G | 25.97 / 26.48 / 26.59 | 44.58 / 46.72 / 47.01 |
| Six H C | 5.60 / 6.16 / 6.24 | 21.53 / 23.49 / 23.91 |
| Mixed C | 6.04 / 6.65 / 7.06 | 21.04 / 23.09 / 23.35 |
| Isobars C | 6.20 / 6.52 / 6.61 | 21.58 / 23.26 / 23.42 |
| Private | 11.68 / 12.22 / 12.27 | 27.34 / 28.93 / 29.23 |
| Three-way G | 29.69 / 30.01 / 30.09 | 44.35 / 51.70 / 56.75 |
| Four-way G | 25.33 / 26.49 / 27.35 | 40.32 / 42.95 / 42.96 |

| Configuration | Swap (40) | Version (10) | Open (10) |
| --- | ---: | ---: | ---: |
| Base C | 11.52 / 13.94 / 14.55 | 62.90 / 71.41 / 75.44 | 66.88 / 84.39 / 93.84 |
| Default C | 11.69 / 14.58 / 17.48 | 61.50 / 64.14 / 65.31 | 69.62 / 80.76 / 85.81 |
| One H C | 13.29 / 18.48 / 19.69 | 79.96 / 85.20 / 85.31 | 80.37 / 83.43 / 84.88 |
| Six H C | 6.92 / 8.59 / 8.81 | 73.93 / 79.85 / 79.94 | 81.34 / 84.78 / 86.18 |

Default editing changed little in the comparison. Six equal maps can
finish earlier than the default grid because they replace several line
plots. Six distinct contour views and more drivers cost substantially
more. Bursts on the four-way example still take hundreds of milliseconds.
These are elapsed update times. Background intervals can overlap GUI work.

A separate instrumented pass measures first H selection in fresh windows
after simulation (two warm-ups), changing palette with an existing grid,
the immediate small-angle sweep, and the spatial request on the worker.
G computes its directional sweep in the worker.

| Stage | n | C | G |
| --- | ---: | ---: | ---: |
| First H | 12 | 22.78 / 27.87 / 28.79 | 32.52 / 33.11 / 33.16 |
| Recolor through display | 16 | 8.54 / 9.10 / 9.59 | 8.68 / 8.82 / 8.88 |
| Immediate sweep | 16 | 2.67 / 2.72 / 2.75 | — |
| Spatial calculation | 16 | 26.10 / 26.88 / 27.06 | 52.93 / 74.14 / 133.47 |

The following isolated NumPy stages use H, four warm-ups and fresh
display grids for whole batches. Contours alone extract five levels from
−24 through 0 dB. The six-view batch uses the first six span presets.

| Stage | n | C | G |
| --- | ---: | ---: | ---: |
| Frequency and angular sampling | 30 | 4.85 / 5.31 / 7.42 | 9.44 / 9.71 / 9.73 |
| Normalization | 30 | 0.33 / 0.40 / 0.45 | 0.41 / 0.47 / 0.67 |
| Color mapping | 30 | 1.31 / 1.61 / 1.80 | 1.21 / 1.53 / 1.79 |
| Isobars | 30 | 3.90 / 4.37 / 4.78 | 4.71 / 5.24 / 5.34 |
| One default raster | 30 | 6.94 / 7.28 / 7.51 | 11.42 / 11.97 / 12.08 |
| Six spans with contours | 12 | 27.64 / 28.60 / 28.60 | 33.11 / 33.34 / 33.34 |

Profiling identified repeated contour work and four-channel color
lookup. Before packing the RGBA lookup and sharing contour levels across
a batch, the six-span median was 101.48 ms on C and 91.18 ms on G.
Keeping the legend column in place and removing automatic height
requests from wrapped status labels reduced median palette change time
from 50.13 to 8.54 ms on C and 81.86 to 8.68 ms on G in successive runs.
The first configurations in the final layout comparison overlapped
other automated validation. An earlier separate pass before the final
display changes measured 53.94 ms per edit on the base, 54.70 ms on the
default grid and 63.16 ms with one H. Small differences between runs
should be interpreted cautiously.

### Memory and retirement

The table gives median / P95 / maximum in MiB across 32 settled updates
(16 single edits and 16 bursts), plus the process peak RSS through the end
of each case. Mach physical footprint and resident memory overlap. The
base has its own process. Subsequent cases share one process in table
order, so peaks include earlier allocations. Avoid subtracting these
figures to infer the size of one plot.

| Configuration | Footprint | RSS | Peak RSS |
| --- | ---: | ---: | ---: |
| Base C | 142.92 / 146.26 / 146.64 | 208.11 / 241.14 / 241.14 | 241.16 |
| Default C | 133.70 / 145.67 / 145.83 | 213.92 / 228.21 / 228.22 | 228.22 |
| One H C | 140.73 / 141.94 / 141.97 | 267.01 / 267.95 / 268.02 | 271.91 |
| H + V G | 158.62 / 164.75 / 167.25 | 338.49 / 343.77 / 347.27 | 347.27 |
| Six H C | 148.66 / 153.49 / 154.50 | 327.31 / 338.39 / 338.39 | 347.28 |
| Mixed C | 162.29 / 164.07 / 170.03 | 334.47 / 338.11 / 338.11 | 347.28 |
| Isobars C | 165.83 / 167.26 / 167.99 | 348.63 / 357.45 / 357.47 | 357.47 |
| Private | 171.14 / 171.22 / 171.22 | 362.41 / 363.41 / 364.55 | 364.55 |
| Three-way G | 172.72 / 175.14 / 180.86 | 384.39 / 393.57 / 393.58 | 393.59 |
| Four-way G | 153.54 / 154.63 / 155.80 | 391.48 / 395.48 / 395.48 | 396.19 |

Repeat the [switching protocol](pre-sonogram-review.md#measurement-protocol)
through all eight types for 50 cycles. Skip unchanged positions and drain
after each group of six. Switching times below include selection and one
event pass per change. They exclude the group drain. Sample matching
all-SPL layouts with all twelve sonograms idle.

| Changes | Footprint MiB | RSS MiB | Allocator used MiB | Widgets | ViewBoxes |
| --- | ---: | ---: | ---: | ---: | ---: |
| 95 | 187.39 | 286.59 | 118.12 | 3613 | 58 |
| 479 | 177.66 | 308.25 | 118.39 | 3613 | 58 |
| 1199 | 179.11 | 310.59 | 120.11 | 3613 | 58 |
| 2399 | 181.47 | 316.12 | 121.74 | 3613 | 58 |

The last long block of 1,188 changes took 7.22 / 12.85 / 35.13 ms per
selection. The six-type baseline's last 360 of 1,080 changes took
7.60 / 12.89 / 14.39 ms with 36 shells and 46 ViewBoxes. The work per
cycle differs. Peak RSS through reset in the eight-type run was
316.14 MiB. RSS and allocator use rose during the run, so these
samples cannot establish a flat long-term process size.

At the sampled all-H layouts six copies shared one grid and one pixmap
key. No retired sonogram held a field, pixmap, path or inspection bitmap.
After retirement no sampled old field survived by weak reference and no
grid remained. Reset preserved 48 reusable shells. After close, deferred
deletion, worker completion and collection, zero widgets, ViewBoxes and
observed fields remained. Native allocator behavior still needs review.

## Automated validation and gallery

[Analytical tests](../tests/test_sonogram.py) cover omnidirectional
levels, frequency-dependent narrowing, unequal brackets, asymmetry,
absolute and relative coherent interference, polarity, exact samples,
positive differences, zeros, deep cancellations, reference conflicts,
missing coverage, symmetry and rear limits. [Presentation tests](../tests/test_sonogram_ui.py)
exercise the lookup tables, masked contours and saddles, cursor, local
settings, sharing, stale jobs, failures, version changes and retirement.
The [workspace suite](../tests/test_diagram_workspace.py) exercises all
48 choices. No existing scientific tolerance changed.

The private horizontal-only check compared all seven line traces at
958 frequencies each against the original-grid field. All 6,706 levels
and the differences to 0° agreed exactly with symmetry disabled and again
with it enabled. The vertical panel reported missing angles and E90 left
the unmeasured rear direction unavailable. All 93 C5 cases succeeded.

The local gallery contains 24 Qt Offscreen captures in both themes at
1× and 2×, including the 820 × 600 minimum and a 125% application font
at its 828 × 630 minimum. The review led to separate Data Tip lines for
frequency and angle, a two-tone cursor, centered zero labels and stable
row heights for empty plots. Private data and images stay outside Git.

## Native acceptance

The product owner accepted Phase 7.3-B in the native application on
Apple Silicon using a real horizontal-only crossover project. The
confirmed scope covers the visual presentation, Turbo as the default
palette and integration into the existing Crossover diagram workspace.
The project supplied no vertical measurements. The following extended
checks remain open unless separately confirmed.

- Use the keyboard and title menus to mix both planes, Directivity and
  six copies. Check the Retina display, both themes, compact widths,
  larger fonts, right legends, signed labels and Data Tip placement.
- Try the real horizontal project with symmetry off and on. Check the
  missing vertical message and blank rear coverage, including with E90.
  Compare 0° and off-axis readings against Directivity. Inspect a positive
  difference with the color ceiling at 0 and +6 dB.
- Try discrete bands, uneven coverage, contours and custom limits. Check
  frequency links, independent angles, Reset View and layout reset.
  Restart and confirm local preferences and the unchanged project.
- Turn the wheel rapidly on components. Check replacement without
  flashing, invalid wiring, recovery, project and version changes, and
  repeated diagram switching and closing under memory observation.
- Keep the [prior native checklist](pre-sonogram-review.md#native-acceptance)
  open. Validate Intel macOS, Windows and Linux separately.

## Future evaluation

- In 7.4-E, following the 7.4-C layout work, evaluate adaptive raster
  resolution against the fixed 960 × 361 grid. Compare detail, gaps,
  contour placement, update time and memory at different display scales.
  Keep the scientific sampling rules and cursor independent of pixel density.
- In 7.4-E, repeat the same edits on each realistic two-, three-
  and four-way project with and without visible sonograms. Hold the
  network, directional data, settings and window size constant. The
  current multi-way timings include sonograms and cannot isolate their
  incremental cost.
- Monitor peak and settled native memory during high-resolution rendering,
  repeated resizing, live updates, plot retirement and window closure.
  The Offscreen resource checks leave native allocator behavior open.
- Retain the [Phase 4.4 VituixCAD comparison](simulation-workspace.md#phase-44--deferred-validation)
  as a separate validation task.
