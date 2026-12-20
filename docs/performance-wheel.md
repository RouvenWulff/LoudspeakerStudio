# Live wheel frames on Intel macOS

## Finding

Alpha 2 repeatedly rebuilt the version selector, solved recently visited
circuits again and discarded complete sweeps whenever a replacement was
waiting. The image stage could lose every intermediate frame. Even
[a7eb48c](performance-axes.md) delivered just one horizontal update in
each six-plot run here. The earlier [A measurements](performance-a.md)
used different hardware and layouts. They are historical context only.
The local 7.1.3 research directories concern other experiments.

In the 30 Hz Cocoa two-way run, median SPL paint fell from 66 to 45 ms
alone and from 84 to 63 ms with impedance and horizontal directivity.
In the three-way six-plot case it fell from 124 to 59 ms. The two maps
now painted intermediate results, still far below 30 fresh updates/s.
Large directional and image latencies can exceed Alpha 2's single final
paint latency. The offscreen large F tail also rose from 508 to 630 ms.
The 16/33 ms goals and sustained native 30/60 fps remain unmet. There
is real event lateness under load. Repeated settings favor the short
cache. First visits and multi-component changes can cost considerably more.
The short series cannot establish long-term memory stability or absence
of perceptible flicker. Native acceptance must include sustained physical
wheel input, reversals, a long session, high DPI and both themes.

## Work and correctness

Profiling isolated 345 off-axis sums in five complete 70-direction changes.
The sums used 774 ms cumulatively under profiling, including 186 ms in
fromiter. The ordinary network solve includes a conditioning check which
remains intact. A two-way GUI trace spent 124 ms in 34 label searches.
A free preferred label position now exits at the same zero-cost optimum.
The histogram still uses the original mask for all other placements.
Legend signatures already prevent rebuilding unchanged menus.

Every physical step still edits the immutable circuit and schematic.
A burst in one Qt turn solves the first and last state. Conventional
curves update independently of a slower directional frame. One in-flight
frame can finish painting while the newest requested state waits.
Numeric inspection is suspended on intermediate directional frames.
Planes share an electrical solution. A full Spinorama expansion can
reuse sums after the wheel settles. Visible images keep their last
compatible pixels during replacement. Distinct supported rows in one
angular bracket now share a frequency mask. Compare batched rows exactly
against individual calls. Multi-driver sums still use math.fsum in the
original order, with float64 columns converted once.

The eight-entry conventional cache uses the scientific request and exact
circuit, including project, version, records, loads, settings, polarity and
confirmation. Changing project identity clears it. Spatial scheduling
compares the complete active sweep and declaration evidence separately.
Retired widgets release layers and buffers. Maximized SPL and SPL alone
submitted no spatial requests. H-only demand excludes independent V
directions. Hiding individual curves saves drawing but retains the plane
needed for selection, shared scales and evidence. A frozen reference
retains separate outputs. Leaving Crossover withdraws pending requests
and clears plotted results. An already running worker can finish without
publishing. Re-entry, curve changes and layout transitions must resolve
pending input before revealing a trace. The wheel regression tests also
cover late completions, version and reference changes, undo/redo and
independent full numerical comparisons.

## Replay protocol

Intel iMac, macOS 15.5, Python 3.13.3, Qt 6.12.1. Use isolated INI files,
a 1440 × 900 requested window and the routed_network test fixture.
Replace the acoustic groups with FRONT for S and ALL for L. For driver
index i starting at zero use test_live_spatial.sample with 61 + 7i points,
level 80 − |angle|/30 + i + angle/360 dB and phase 15i degrees.
Keep measured impedance and the full default simulation grid.
Select L. Warm up one step. Send signed 120-unit Qt wheel events on
the canvas viewport. Alternate five up and five down, reversing each
step for alt, inserting 120 ms every four events for burst and alternating
L and C for multi. Check each resulting component against the series step
and final impedance magnitude and acoustic complex total against a new
workspace. Pump Qt after every event and while waiting for the next due
time. This serial delivery includes real event-loop delay. It measures
synthetic arrival through viewport paint, excluding physical device,
compositor and display scanout. Timing wrappers add overhead.

A is SPL alone. B adds impedance. C adds horizontal directivity. D adds
phase, vertical directivity and group delay. E uses the original six
including Spinorama instead of delay. F replaces phase and delay in D
with both maps. G maximizes SPL after E. H alternates two and three
cells and phase/impedance. I hides nonzero H curves in C. J adds a
frozen reference to C. Other runs have no reference. The serial matrix
preceded the same-turn burst optimization. F was repeated after the
batched raster change. See tests/test_wheel_frames.py for burst semantics.

## Measurements

All latencies in ms as median / nearest-rank P95 / maximum.
S and L denote two and three ways. Hz is the requested rate.
Delivered is measured input/s, lag is synthetic dispatch lateness,
input ends on return from the wheel handler, tail runs from that return
for the last step until all requested work and five event pumps complete.
CPU is process time as a percentage of one core. RSS is the process
high-water mark in MiB, cumulative across successive cases.
Fresh rates include settling and count the first completed viewport paint
for a distinct submitted input, excluding repaints. A lone final update
cannot establish continuous response. Counts on switching layouts include
only the final mounted widgets. The first 20 rows per build use 18 events,
then 16 per rate, 12 per pattern and 60 for the last alternating run.
Cocoa uses 12 events per row. The older checkpoint uses 18.

### a7eb48c offscreen

| Case | Hz | Delivered | Lag | Input | SPL | H directivity | H map | Fresh/s SPL · H · map | Tail | CPU | RSS |
|---|---:|---:|---|---|---|---|---|---|---:|---:|---:|
| SE sustained | 30 | 11.87 | 481.8/865.7/865.7 | 55.3/62.3/62.3 | 80.2/90.4/90.4 | 176.4/176.4/176.4 | – | 11.1 · 0.6 · – | 140.4 | 112 | 203 |
| LE sustained | 30 | 7.27 | 883.9/1770.5/1770.5 | 95.3/105.7/105.7 | 126.8/144.0/144.0 | 356.0/356.0/356.0 | – | 6.6 · 0.4 · – | 350.7 | 118 | 252 |

### Alpha 2 offscreen

| Case | Hz | Delivered | Lag | Input | SPL | H directivity | H map | Fresh/s SPL · H · map | Tail | CPU | RSS |
|---|---:|---:|---|---|---|---|---|---|---:|---:|---:|
| SA sustained | 30 | 21.01 | 108.6/242.5/242.5 | 20.5/24.7/24.7 | 45.5/52.0/52.0 | – | – | 20.9 · – · – | 31.9 | 98 | 201 |
| SB sustained | 30 | 13.86 | 337.5/659.9/659.9 | 26.2/29.8/29.8 | 55.3/60.0/60.0 | – | – | 13.8 · – · – | 51.4 | 98 | 217 |
| SC sustained | 30 | 7.95 | 777.7/1570.8/1570.8 | 33.9/41.0/41.0 | 79.4/96.1/96.1 | 233.4/245.3/245.3 | – | 7.9 · 7.9 · – | 108.1 | 105 | 223 |
| SD sustained | 30 | 11.05 | 454.6/971.6/971.6 | 42.9/49.2/49.2 | 66.7/122.1/122.1 | 121.6/121.6/121.6 | – | 10.7 · 0.6 · – | 95.7 | 108 | 238 |
| SE sustained | 30 | 9.7 | 585.0/1186.6/1186.6 | 59.8/70.0/70.0 | 87.5/97.4/97.4 | 168.5/168.5/168.5 | – | 9.3 · 0.5 · – | 118.8 | 117 | 243 |
| SF sustained | 30 | 11.83 | 502.5/870.2/870.2 | 42.3/111.0/111.0 | 64.2/135.1/135.1 | 124.0/124.0/124.0 | 227.0/227.0/227.0 | 10.7 · 0.6 · 0.6 | 200.7 | 103 | 307 |
| SG sustained | 30 | 20.72 | 116.5/253.6/253.6 | 20.1/23.0/23.0 | 45.4/53.5/53.5 | – | – | 20.7 · – · – | 28.6 | 98 | 310 |
| SH sustained | 30 | 8.63 | 630.8/1403.4/1403.4 | 62.7/70.2/70.2 | 93.3/106.3/106.3 | 163.0/163.0/163.0 | – | 8.4 · 0.5 · – | 104.5 | 104 | 312 |
| SI sustained | 30 | 10.98 | 492.8/981.1/981.1 | 27.0/33.5/33.5 | 63.9/105.3/105.3 | 170.6/210.0/210.0 | – | 10.7 · 10.7 · – | 111.0 | 105 | 313 |
| SJ sustained | 30 | 9.64 | 580.5/1196.5/1196.5 | 28.1/32.7/32.7 | 68.4/74.7/74.7 | 196.1/210.6/210.6 | – | 9.6 · 9.6 · – | 91.3 | 106 | 316 |
| LA sustained | 30 | 16.19 | 250.7/483.5/483.5 | 34.3/37.6/37.6 | 59.5/65.8/65.8 | – | – | 16.2 · – · – | 27.4 | 98 | 318 |
| LB sustained | 30 | 13.64 | 336.1/680.0/680.0 | 33.6/39.0/39.0 | 57.7/67.0/67.0 | – | – | 13.6 · – · – | 41.4 | 99 | 321 |
| LC sustained | 30 | 7.92 | 841.7/1578.9/1578.9 | 70.3/106.9/106.9 | 96.7/307.0/307.0 | 478.7/478.7/478.7 | – | 6.8 · 0.4 · – | 381.7 | 116 | 334 |
| LD sustained | 30 | 6.67 | 1013.0/1983.8/1983.8 | 91.8/116.0/116.0 | 123.2/152.9/152.9 | 390.2/390.2/390.2 | – | 6.1 · 0.3 · – | 328.7 | 119 | 348 |
| LE sustained | 30 | 7.71 | 794.2/1638.2/1638.2 | 82.7/99.5/99.5 | 115.6/133.8/133.8 | 314.0/314.0/314.0 | – | 7.1 · 0.4 · – | 310.7 | 120 | 355 |
| LF sustained | 30 | 7.94 | 758.9/1574.0/1574.0 | 79.9/93.0/93.0 | 112.6/131.6/131.6 | 383.1/383.1/383.1 | 573.6/573.6/573.6 | 6.6 · 0.4 · 0.4 | 508.1 | 120 | 376 |
| LG sustained | 30 | 17.66 | 197.6/396.0/396.0 | 30.7/32.9/32.9 | 54.8/60.0/60.0 | – | – | 17.6 · – · – | 29.5 | 98 | 376 |
| LH sustained | 30 | 5.77 | 1131.2/2381.2/2381.2 | 96.4/108.6/108.6 | 141.1/156.2/156.2 | 262.0/262.0/262.0 | – | 5.6 · 0.3 · – | 212.2 | 121 | 376 |
| LI sustained | 30 | 9.22 | 696.4/1276.7/1276.7 | 58.2/96.4/96.4 | 82.5/137.2/137.2 | 249.1/249.1/249.1 | – | 8.6 · 0.5 · – | 164.0 | 117 | 376 |
| LJ sustained | 30 | 6.66 | 1143.0/1987.4/1987.4 | 90.8/117.8/117.8 | 124.5/325.8/325.8 | 334.4/334.4/334.4 | – | 6.2 · 0.3 · – | 231.6 | 106 | 376 |
| SC sustained | 5 | 5.0 | 0.3/0.7/0.7 | 36.4/55.1/55.1 | 79.8/90.1/90.1 | 121.2/137.6/137.6 | – | 5.1 · 5.1 · – | 91.4 | 66 | 208 |
| SC sustained | 10 | 8.7 | 178.2/226.0/226.0 | 32.2/39.4/39.4 | 77.3/89.3/89.3 | 219.0/247.2/247.2 | – | 8.7 · 8.7 · – | 85.9 | 106 | 219 |
| SC sustained | 20 | 12.04 | 167.4/495.6/495.6 | 39.0/48.6/48.6 | 63.9/192.1/192.1 | 109.2/109.2/109.2 | – | 11.8 · 0.7 · – | 73.7 | 100 | 230 |
| SC sustained | 60 | 9.98 | 625.7/1252.9/1252.9 | 29.5/35.0/35.0 | 64.2/70.9/70.9 | 191.0/197.2/197.2 | – | 9.9 · 9.9 · – | 82.8 | 107 | 230 |
| LC burst | 30 | 7.73 | 421.2/816.8/816.8 | 75.0/107.0/107.0 | 108.3/152.7/152.7 | 214.9/214.9/214.9 | – | 7.3 · 0.6 · – | 180.8 | 109 | 229 |
| LC alt | 30 | 8.65 | 463.4/905.4/905.4 | 65.7/110.8/110.8 | 92.8/152.5/152.5 | 147.2/147.2/147.2 | – | 8.4 · 0.7 · – | 85.3 | 114 | 250 |
| LC multi | 30 | 7.21 | 558.9/1158.1/1158.1 | 83.9/122.3/122.3 | 118.1/165.6/165.6 | 352.0/352.0/352.0 | – | 6.4 · 0.5 · – | 236.8 | 116 | 256 |
| SC alt | 60 | 13.64 | 1678.3/3169.6/3343.7 | 40.0/44.2/47.6 | 63.5/69.7/73.0 | 94.5/94.5/94.5 | – | 13.6 · 0.2 · – | 62.9 | 108 | 210 |

### Alpha 3 offscreen

| Case | Hz | Delivered | Lag | Input | SPL | H directivity | H map | Fresh/s SPL · H · map | Tail | CPU | RSS |
|---|---:|---:|---|---|---|---|---|---|---:|---:|---:|
| SA sustained | 30 | 29.99 | 3.6/25.2/25.2 | 5.7/17.2/17.2 | 27.1/37.7/37.7 | – | – | 30.2 · – · – | 25.4 | 92 | 205 |
| SB sustained | 30 | 24.46 | 68.5/128.3/128.3 | 6.4/20.1/20.1 | 27.4/67.8/67.8 | – | – | 24.6 · – · – | 31.6 | 91 | 214 |
| SC sustained | 30 | 14.11 | 307.3/638.1/638.1 | 16.9/33.5/33.5 | 45.5/55.4/55.4 | 201.8/222.9/222.9 | – | 13.2 · 13.2 · – | 144.3 | 102 | 227 |
| SD sustained | 30 | 9.0 | 682.8/1322.1/1322.1 | 23.3/42.8/42.8 | 55.2/151.5/151.5 | 292.7/406.4/406.4 | – | 8.7 · 8.7 · – | 152.4 | 107 | 240 |
| SE sustained | 30 | 11.69 | 454.4/888.0/888.0 | 19.0/38.7/38.7 | 49.3/59.5/59.5 | 265.4/328.1/328.1 | – | 10.5 · 8.1 · – | 248.3 | 104 | 246 |
| SF sustained | 30 | 18.0 | 249.5/377.6/377.6 | 10.1/32.7/32.7 | 32.7/54.0/54.0 | 164.0/185.7/185.7 | 353.5/402.9/402.9 | 16.4 · 3.6 · 3.6 | 145.2 | 111 | 326 |
| SG sustained | 30 | 29.98 | 2.5/29.6/29.6 | 5.5/18.7/18.7 | 26.7/39.6/39.6 | – | – | 30.1 · – · – | 25.4 | 93 | 337 |
| SH sustained | 30 | 9.85 | 576.8/1159.5/1159.5 | 41.0/54.0/54.0 | 69.5/116.3/116.3 | 364.5/439.4/439.4 | – | 9.6 · 5.3 · – | 113.5 | 102 | 339 |
| SI sustained | 30 | 15.02 | 308.9/565.0/565.0 | 11.6/26.6/26.6 | 43.2/59.5/59.5 | 117.6/146.4/146.4 | – | 15.0 · 15.0 · – | 61.5 | 109 | 341 |
| SJ sustained | 30 | 11.97 | 448.2/853.5/853.5 | 13.7/26.7/26.7 | 48.2/62.3/62.3 | 153.7/173.6/173.6 | – | 11.8 · 11.8 · – | 86.3 | 106 | 347 |
| LA sustained | 30 | 26.43 | 82.2/90.4/90.4 | 7.7/29.3/29.3 | 31.3/52.3/52.3 | – | – | 26.5 · – · – | 29.1 | 98 | 349 |
| LB sustained | 30 | 19.11 | 178.0/322.9/322.9 | 8.9/33.0/33.0 | 32.9/113.5/113.5 | – | – | 19.3 · – · – | 36.1 | 98 | 353 |
| LC sustained | 30 | 11.27 | 553.1/941.3/941.3 | 21.6/86.6/86.6 | 56.9/124.3/124.3 | 445.4/579.6/579.6 | – | 10.3 · 3.4 · – | 224.1 | 113 | 359 |
| LD sustained | 30 | 9.16 | 752.2/1289.7/1289.7 | 29.3/92.5/92.5 | 61.5/129.3/129.3 | 782.2/893.9/893.9 | – | 8.2 · 1.8 · – | 310.2 | 115 | 376 |
| LE sustained | 30 | 10.03 | 686.7/1127.7/1127.7 | 23.5/94.4/94.4 | 58.3/131.6/131.6 | 700.1/892.0/892.0 | – | 8.2 · 1.8 · – | 484.2 | 113 | 382 |
| LF sustained | 30 | 14.07 | 434.5/641.4/641.4 | 20.1/75.3/75.3 | 48.0/107.0/107.0 | 500.7/515.3/515.3 | 642.8/1053.1/1053.1 | 9.7 · 1.6 · 1.6 | 629.7 | 113 | 378 |
| LG sustained | 30 | 25.78 | 95.3/102.9/102.9 | 8.0/31.3/31.3 | 31.9/54.9/54.9 | – | – | 25.9 · – · – | 27.3 | 98 | 401 |
| LH sustained | 30 | 7.57 | 875.5/1680.0/1680.0 | 49.2/98.8/98.8 | 91.7/135.6/135.6 | 393.6/406.9/406.9 | – | 6.8 · 0.8 · – | 340.3 | 116 | 401 |
| LI sustained | 30 | 12.16 | 513.4/830.9/830.9 | 22.0/86.2/86.2 | 57.1/124.4/124.4 | 418.3/511.0/511.0 | – | 11.3 · 3.8 · – | 170.8 | 115 | 401 |
| LJ sustained | 30 | 9.91 | 687.3/1148.6/1148.6 | 25.3/93.1/93.1 | 64.2/133.3/133.3 | 499.1/618.3/618.3 | – | 9.3 · 3.1 · – | 195.1 | 111 | 401 |
| SC sustained | 5 | 5.0 | 0.4/0.7/0.7 | 12.2/25.8/25.8 | 44.0/57.4/57.4 | 68.2/114.1/114.1 | – | 5.1 · 5.1 · – | 109.6 | 42 | 208 |
| SC sustained | 10 | 10.0 | 0.4/25.1/25.1 | 12.0/30.3/30.3 | 43.0/62.5/62.5 | 66.8/137.3/137.3 | – | 10.2 · 10.2 · – | 56.1 | 77 | 218 |
| SC sustained | 20 | 12.17 | 314.1/483.0/483.0 | 16.8/111.4/111.4 | 47.0/154.5/154.5 | 212.1/364.8/364.8 | – | 12.0 · 12.0 · – | 89.2 | 96 | 224 |
| SC sustained | 60 | 14.4 | 388.3/791.7/791.7 | 16.2/33.0/33.0 | 45.5/54.4/54.4 | 198.4/220.0/220.0 | – | 14.0 · 14.0 · – | 84.3 | 108 | 234 |
| LC burst | 30 | 10.56 | 275.6/435.2/435.2 | 30.8/87.6/87.6 | 68.1/126.9/126.9 | 441.1/560.0/560.0 | – | 8.9 · 3.7 · – | 288.8 | 108 | 226 |
| LC alt | 30 | 14.06 | 192.1/415.5/415.5 | 19.6/40.8/40.8 | 54.8/75.6/75.6 | 399.7/533.0/533.0 | – | 11.1 · 3.7 · – | 277.1 | 111 | 235 |
| LC multi | 30 | 7.91 | 502.2/1023.3/1023.3 | 53.8/89.2/89.2 | 82.9/170.4/170.4 | 462.0/542.5/542.5 | – | 7.0 · 4.1 · – | 288.6 | 115 | 246 |
| SC alt | 60 | 14.26 | 1557.8/2998.4/3155.1 | 14.6/17.7/23.7 | 44.3/47.1/74.0 | 196.6/207.0/231.5 | – | 14.1 · 14.1 · – | 90.5 | 109 | 207 |

### Alpha 2 Cocoa

| Case | Hz | Delivered | Lag | Input | SPL | H directivity | H map | Fresh/s SPL · H · map | Tail | CPU | RSS |
|---|---:|---:|---|---|---|---|---|---|---:|---:|---:|
| SA sustained | 30 | 13.73 | 214.5/434.8/434.8 | 20.0/23.8/23.8 | 66.5/74.8/74.8 | – | – | 13.8 · – · – | 50.8 | 99 | 270 |
| SC sustained | 30 | 7.34 | 574.5/1132.8/1132.8 | 26.7/35.5/35.5 | 84.5/93.6/93.6 | 247.9/264.2/264.2 | – | 7.2 · 7.2 · – | 124.9 | 105 | 351 |
| SF sustained | 30 | 10.11 | 355.1/721.2/721.2 | 39.9/44.3/44.3 | 82.4/87.0/87.0 | 170.6/170.6/170.6 | 389.3/389.3/389.3 | 7.8 · 0.6 · 0.6 | 408.5 | 110 | 470 |
| LA sustained | 30 | 10.06 | 352.8/726.9/726.9 | 35.1/41.4/41.4 | 89.7/147.4/147.4 | – | – | 10.1 · – · – | 66.5 | 99 | 491 |
| LC sustained | 30 | 7.59 | 553.4/1083.0/1083.0 | 59.6/92.5/92.5 | 111.7/149.6/149.6 | 267.8/267.8/267.8 | – | 7.0 · 0.6 · – | 200.0 | 115 | 527 |
| LF sustained | 30 | 7.17 | 587.4/1167.8/1167.8 | 74.2/87.6/87.6 | 124.1/138.7/138.7 | 396.1/396.1/396.1 | 744.5/744.5/744.5 | 5.1 · 0.4 · 0.4 | 764.6 | 116 | 600 |

Per-call stage timings for the large six-panel case. Nested intervals overlap.

| Stage | N | ms |
|---|---:|---|
| model_only | 12 | 0.2/0.3/0.3 |
| electrical | 12 | 44.4/46.9/46.9 |
| acoustic | 12 | 7.7/8.9/8.9 |
| solve | 17 | 50.4/56.3/56.3 |
| cancel | 12 | 0.0/0.0/0.0 |
| start | 5 | 0.0/0.0/0.0 |
| submit | 12 | 0.0/0.0/0.0 |
| angles | 26 | 0.0/5.5/5.9 |
| schedule | 12 | 2.5/9.8/9.8 |
| draw | 26 | 2.1/4.1/4.4 |
| ordinary | 72 | 0.0/2.9/3.3 |
| result | 12 | 60.4/64.5/64.5 |
| refresh | 12 | 73.5/85.9/85.9 |
| notify | 12 | 73.5/86.0/86.0 |
| model | 12 | 73.7/86.3/86.3 |
| paint | 36 | 7.9/33.4/33.7 |
| publish | 36 | 0.0/0.1/21.1 |
| planes | 5 | 375.2/499.2/499.2 |
| worker | 5 | 376.3/500.3/500.3 |
| image | 1 | 281.8/281.8/281.8 |
| raster | 2 | 3.6/3.7/3.7 |

### Alpha 3 Cocoa

| Case | Hz | Delivered | Lag | Input | SPL | H directivity | H map | Fresh/s SPL · H · map | Tail | CPU | RSS |
|---|---:|---:|---|---|---|---|---|---|---:|---:|---:|
| SA sustained | 30 | 18.33 | 151.4/233.3/233.3 | 5.5/18.8/18.8 | 45.2/60.9/60.9 | – | – | 18.5 · – · – | 45.1 | 99 | 270 |
| SC sustained | 30 | 9.4 | 409.0/804.1/804.1 | 11.5/23.8/23.8 | 63.1/75.7/75.7 | 192.8/210.5/210.5 | – | 9.3 · 9.3 · – | 111.6 | 106 | 348 |
| SF sustained | 30 | 12.21 | 314.2/534.1/534.1 | 14.1/34.2/34.2 | 56.7/71.4/71.4 | 168.9/247.1/247.1 | 517.9/528.5/528.5 | 10.7 · 2.7 · 2.7 | 212.0 | 114 | 432 |
| LA sustained | 30 | 14.27 | 230.4/404.4/404.4 | 8.3/29.8/29.8 | 62.8/96.8/96.8 | – | – | 14.4 · – · – | 52.5 | 99 | 520 |
| LC sustained | 30 | 8.16 | 578.4/982.0/982.0 | 24.4/78.5/78.5 | 80.6/133.8/133.8 | 533.3/756.5/756.5 | – | 7.3 · 3.0 · – | 279.2 | 111 | 552 |
| LF sustained | 30 | 10.16 | 520.1/716.4/716.4 | 16.7/71.0/71.0 | 59.4/123.3/123.3 | 469.2/610.8/610.8 | 852.3/1186.1/1186.1 | 7.4 · 1.2 · 1.2 | 513.2 | 113 | 521 |

Per-call stage timings for the large six-panel case. Nested intervals overlap.

| Stage | N | ms |
|---|---:|---|
| model_only | 12 | 0.2/0.3/0.3 |
| electrical | 5 | 42.6/46.5/46.5 |
| acoustic | 5 | 1.8/7.5/7.5 |
| solve | 14 | 0.4/54.4/54.4 |
| cancel | 2 | 0.0/0.0/0.0 |
| start | 2 | 0.0/0.0/0.0 |
| submit | 2 | 0.0/0.1/0.1 |
| angles | 8 | 5.5/6.0/6.0 |
| schedule | 2 | 7.8/10.8/10.8 |
| draw | 28 | 1.6/4.1/4.5 |
| ordinary | 72 | 0.0/1.9/3.5 |
| result | 12 | 5.4/60.0/60.0 |
| refresh | 12 | 15.5/70.5/70.5 |
| notify | 12 | 15.5/70.5/70.5 |
| model | 12 | 15.8/70.7/70.7 |
| paint | 32 | 6.4/32.9/35.3 |
| publish | 54 | 0.0/0.4/19.8 |
| planes | 2 | 278.5/400.1/400.1 |
| worker | 2 | 279.6/401.4/401.4 |
| image | 2 | 324.9/506.7/506.7 |
| raster | 4 | 2.9/7.2/7.2 |
