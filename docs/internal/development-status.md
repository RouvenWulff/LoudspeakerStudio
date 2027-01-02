# Current development status

## Alpha 13 component tolerances

The maintainer completed manual product acceptance of the
[tolerance tools](../user-guide/component-tolerances.md) and their
interaction at `8089325f1ffbf47f45d4d8563bb6060fd81fd4c2` on Intel
macOS with Qt 6.12.1 and software rendering. This acceptance covers
the current feature scope on that platform. Development continues on
`develop`. Alpha 12 remains the published release.

The maintainer reviewed the initial candidate at `b67ce6a` on a real
project and requested interface changes. The [new design](../user-guide/component-tolerances.md)
keeps Component Properties in place and combines three independent SPL
overlays with a selectable, ranked Tolerance Analysis legend. Numerical
extrema are estimates. The maintainer accepted the neutral SPL bands at
`96b152f` and the visual design at `7d7d77f`.

The chart uses the shared screen-space picker and hover stroke. Only
explicit selection changes the fill, peak and legend row. Component IDs
keep focus independent of row order, repeated schematic notifications
and worker completion. A click on empty plot space or on the active
trace or row clears focus while retaining the schematic selection.

### Automated checks for the interaction revision

On Intel macOS with Qt 6.12.1, 531 affected and neighboring tests
passed, plus 91 focused checks at 2× and 40 private chart and export
cases. Native Cocoa checks covered all twelve traces in both themes.
The interaction counters recorded no additional simulation, sampling,
search or ranking calls. The selected-component test required only
one missing endpoint pair and reused both pairs on subsequent clicks.

### Cache and visual candidate through `7d7d77f`

The former combined request cancelled compatible work and required
another search when sampling followed an existing estimate. Completed
trials now update any improved extrema together with their realizing
vectors. The [invalidation checks](../../tests/test_tolerance_invalidation.py)
compare reused data and fresh solves and exercise delayed publication.
Curve hover leaves stored settings, project history and export selection
unchanged. See the [focus tests](../../tests/test_tolerance_focus.py)
and [interaction checks](../../tests/test_tolerance_hover.py).

During deferred chart deletion the legend could receive a layout event
after Qt destroyed its ViewBox. It now checks the native view lifetime
before fitting or updating the peak on hide. The original 75-test
sequence and a separate regression for delayed layout events passed.
An external interrupt during an earlier run coincided with a separate
native crash in Qt style handling. Alpha 10 also observed crashes during
interrupts, in a different Qt call. A shared cause is unconfirmed.

The uninterrupted Intel macOS run passed 4,580 tests with warnings
treated as errors. Another 89 checks passed at 2×. All 40 private
two-way chart cases passed across themes, scales, sizes and selections,
including PNG and PDF. Each scale used one draw set and one search.
Historical scientific comparisons, Ruff, formatting, strict mypy and
dependency checks passed. All 18 protected destinations matched the
verified baseline after the isolated run.

### Earlier candidate measurements

On the Intel iMac with Python 3.13.3 and Qt 6.12.1, the three-way study
used 958 frequencies and 1,000 uniform trials at seed 1729. After the
same 24 wheel edits the full 95% display followed after 0.695 s,
previously 21.715 s. All 24 edits and 24 nominal updates were observed.
The new paired input times were 1.178 s disabled and 1.132 s enabled.
These individual timings cannot establish a speed advantage for input.
Three calculation runs including preparation and percentiles had median
0.411 s. An additional joint search with sample witnesses took 1.182 s.
The corresponding twelve-part two-way measurements were 0.374 s and
2.998 s. Independent replay on the two-way network agreed within
1.71 × 10⁻¹³ dB at both extrema across the grid. The search extended
the upper level by up to 0.0445 dB beyond all 4,096 corners.

The integrated Intel macOS run passed 4,557 tests with warnings treated
as errors. A separate 2× run passed 58 focused tests. Historical scientific
comparisons, six targeted mutations, Ruff, formatting, strict mypy and
dependency checks passed. The native software-rendered acceptance view
showed twelve legend entries, two shaded ranges and the selected component
in Properties. These automated observations do not constitute visual
approval or cross-platform verification.

## Development baseline

`develop` continues the accepted Intel revision `425a90a` without a squash.
The public release line remains Alpha 12. The version and packaging
requirements are unchanged. See [workspace recovery](../development/workspace.md).

## Alpha 13 performance engineering

The product owner accepted the optimized software renderer at `913da77`
on Apple Silicon. The Intel candidate adds a bounded spatial input slice
after transfer `728ce20`. The first step remains immediate. A posted
priority request cannot cut short the subsequent 8 ms slice. The earlier
native Intel run on macOS 15.5 with PySide6 6.12.1 passed all 4,506 tests,
including the eight extended precision cases skipped on Apple Silicon.

The product owner separately accepted the corrected raster application
on Intel for continued development. The subjective improvement over
Audit I was marginal. Synchronous wheel updates across all charts remain
an open requirement. This acceptance does not authorize publication.

The [live crossover plots](../development/live-chart-performance.md)
share spatial preparation, update Spinorama during wheel gestures and
respect reference nulls in difference contours. OpenGL remains experimental
because curve edges differ visibly. Six-panel latency remains an open
performance target.

On Apple Silicon with Qt 6.12.1, 4,497 tests passed and eight extended
precision cases were skipped. The separate HiDPI run passed 161 tests.
The two-hour raster endurance run used the earlier snapshot `354851d`.
The later changes covered sonogram layer boundaries and wheel scheduling
in layouts without spatial plots. No version or release change was made.

## Audit I development branch

The Audit I candidate changes three-way summation, dense spatial processing, matrix storage, measurement handling and enclosure calculations. See [validation contracts](../development/algorithmic-performance.md). The branch also changes gesture forwarding for transient enclosure fields. Native acceptance is separate from automated checks.


## Audit H candidate

The hybrid orchestrator combines guarded Intel and Windows runs with a single native ARM job. Production science and project formats remain unchanged. The Mac candidate uses separately pinned Qt bindings and sources. Only an authenticated full set of receipts can complete a rehearsal. See the [operator guide](../development/hybrid-release.md). This branch does not enable public promotion.

## Alpha 12 published

[Public pre-release](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.12)
at `c5d128728fd8b6243909eaf5f1a02aef77ecbd4e`, 29 December 2026.
The [six push partitions](https://github.com/RouvenWulff/LoudspeakerStudio/actions/runs/52615077322)
passed on their first attempt. Intel passed 4,404 tests. Windows and
Apple Silicon each passed 4,396 with eight expected long-double skips.
The [rehearsal](https://github.com/RouvenWulff/LoudspeakerStudio/actions/runs/52615079331)
produced Windows, source and Intel in attempt 1 and Apple Silicon in
attempt 3 following two unallocated runners. The
[publication](https://github.com/RouvenWulff/LoudspeakerStudio/actions/runs/52624757812)
reused those artifacts. All eleven anonymous downloads matched their
verified assets. Earlier releases and tags were checked. The unchanged
manual update logic offered Alpha 12 to Alpha 11 and reported Alpha 12
current. The local index retains per-attempt receipts.

The release incorporates the E3–G work, native DATS tables and conservative
filename angle recognition. The five private exports passed individual
numeric comparisons and project round trips on macOS and Windows 11
(2,568 points). The 197,891 historical values matched byte for byte.
Windows is unsigned. The Windows 11 VM exercised portable startup.
Installer lifecycle tests ran on disposable Windows Server 2025.
Both [macOS images](../macos.md) require 26.0, use ad hoc signatures and
lack notarization. Gatekeeper rejected quarantined copies during assessment.
Cocoa exercised both architectures. Hosted Intel used a non-activating
test window plus the widget file selection offscreen. The physical Intel
Mac exercised normal Cocoa activation via the copied executable. Finder
events were injected, without a manual Finder or Retina review.
The earlier candidates below are historical.

## Engineering candidate

The local E3–E6 work covers the [14 follow-up findings](backlog.md#remaining-audit-work)
on top of the published Alpha 11 calculations and file format. It includes
explicit export routing, import-boundary tests, reusable engineering panels,
per-chamber comparison reuse, spatial and measurement processing changes,
incremental archive sizing, keyboard and accessibility fixes, and Qt object
lifetime checks. Further review found stale comparison curves when only
the compared crossover used a changed enclosure, and incorrect single-system
curve settings while editing a hidden design. The fixes preserve the existing
extension equations. Save preflight and local recovery now cover repeated
media references, source metadata, saturated counters and migration guards. See [validation and limitations](../development/interactive-performance.md).
Native product acceptance is pending. No new public revision is implied.

The integrated Audit G changes reduce full schematic redraws, bound
superseded directional work, split independent frequency batches and reuse
compatible Simulation controls and plot strokes. They also repair native
layout item ownership and the export preview reference cycle. One Intel
macOS coverage run passed 4,341 tests (95.15% statements, 87.78% branches).
All 197,891 historical values matched. The paired native and offscreen
timings have different scopes. Read the [Audit G limits](../development/interactive-performance.md#audit-g)
before assessing the candidate. No new platform CI was run.

The earlier Audit F offscreen run passed 4,321 tests in a single coverage
session (95.11% of statements, 87.73% of branches). All 197,891 historical
values matched. The independent audit classifies 36 issues as corrected and
six as covered test gaps. Three diagnoses, one model limit and the partial
20 Hz latency target remain separate. See the [measured limits](../development/interactive-performance.md#local-engineering-results).
The local candidate needs manual acceptance and later platform validation.

## Alpha 11 published

[Windows x64 prerelease](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.11) `0.1.0a11` was published
at 2026-12-28T22:27:21Z from `9a5de23e75b0a382b83d695dc30bca8eb54d28ae`.
[All six platform checks](https://github.com/RouvenWulff/LoudspeakerStudio/actions/runs/52376646967) passed on Windows,
Intel macOS and Apple Silicon. Intel passed 4,271 tests. Windows and Apple
Silicon each passed 4,263 with eight skips for extended long double precision.
Only confirmed runner capacity losses were retried on the final revision.
The initial candidate was
blocked by an Intel runner disconnect and ARM Qt test failures. See the
[diagnosis](../development/alpha-release.md#alpha-11-test-isolation).
The [corrected rehearsal](https://github.com/RouvenWulff/LoudspeakerStudio/actions/runs/52386857818) passed. [Publication](https://github.com/RouvenWulff/LoudspeakerStudio/actions/runs/52398427092)
reused its original Windows build and seven verified files.
The disposable Windows Server 2025 runner tested both packages, a fresh
installation, upgrade from public Alpha 10, data preservation and removal.
On Windows 11 the source version reopened 17 historical project copies
after saving. Anonymous Windows downloads matched SHA-256. The manual
update dialogs in Alpha 9 and 10 identified Alpha 11. Alpha 11 reported
itself current. No Linux application validation is claimed.

## Audit E1 and E2 completed

All 33 assigned findings were addressed, including explicit model
limits and stronger tests. Changes include field-level library updates,
project and import checks, session state, wheel handling, result ownership,
measurement diagnostics and [acoustic corrections](../science/audit-enclosures.md).
See [reproduction cases](acceptance-e1-e2.md) and the [backlog](backlog.md).
Previously overwritten driver values cannot be reconstructed automatically.
The following local evidence applies to the unchanged application sources.

The combined local run on Intel macOS passed all 4,271 tests with
warnings treated as errors. Source, test, tool and asset hashes matched
before and after the run. Statement coverage was 95.07% and branch
coverage 87.67%. The historical 197,891 values remained byte-identical.
Refer to the [boundary cases](../science/audit-enclosures.md) for
intentional changes outside that set. Ruff, format, strict mypy and
dependency checks passed. Native Cocoa checks at 2× and offscreen Qt
checks at 1× and 2× covered both themes. The local audit preceded the
Windows and Apple Silicon release checks above. The new archive preflight
increases edit cost, particularly near the 512-driver limit.

## Alpha 10 published

[Windows x64 prerelease](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.10)
`0.1.0a10` was published on 27 December 2026 at 20:55 UTC from
`44149661725c468575bd48f78e15de8c590543a9`. Manual
[product review](acceptance-86a.md) remains pending. Earlier entries
are historical.

- All 4,009 local tests passed in one uninterrupted run. All six
  [CI partitions](https://github.com/RouvenWulff/LoudspeakerStudio/actions/runs/52163492955)
  passed. The first Apple Silicon partition needed a retry after a confirmed
  capacity cancellation with no assigned runner and no executed steps.
- [Windows assembly](https://github.com/RouvenWulff/LoudspeakerStudio/actions/runs/52163494297)
  verified the actual Alpha 9 upgrade and coexistence with its portable copy.
  Release validation resumed after the queue timeout.
  [Publication](https://github.com/RouvenWulff/LoudspeakerStudio/actions/runs/52169855922)
  reused the original artifacts. No additional build was needed.
- The seven public asset sizes and digests matched the archive.
  Both Windows downloads matched byte for byte. The complete reconstructed
  source archive matched the published SHA-256 and three public byte ranges.
  The original Alpha 9 Help dialog discovered Alpha 10 live. Alpha 10
  reported no update. Windows 11 portable checks and 65 project round trips
  passed. Native Windows 10 review remains outstanding.

The spectral comparison again matched all 197,891 values exactly.

An external SIGINT during a Qt axis refresh coincided with SIGSEGV in
`Sbk_QLocaleFunc_system` on Intel macOS with Python 3.13.3 and PySide6.
Two of three isolated processes reproduced SIGSEGV using only a loop
calling `QLocale.system()` and a parent sending SIGINT. This establishes
an independent trigger. The exact native defect remains undiagnosed.
Four normally exiting processes exercised 16 windows, 48 project opens,
96 page switches, pending edits and close during live computation or
raster preparation. Each in-flight task completed after window disposal.
No ordinary shutdown crash was observed. No signal handling or scientific
code was changed to conceal the issue.

## Acceptance corrections · 8.6-A1

Local development on top of `e7b2428`. [Manual review](acceptance-86a.md#a1-acceptance-checklist)
is pending. Compare named live simulations, use the common export dialogs
and edit one physical system across Cabinet Designer and Resonances.
New brace geometry uses [schema 17](../development/project-format.md#schema-17)
only where required. Independent volume and mode checks use synthetic data.
The comparison of 197,891 numerical spectrum values against the earlier
13 cases matched exactly. No new acoustic model or release. Earlier entries
below record previous checkpoints and their original validation scope.

The complete Qt offscreen run exercised 3,999 cases on the final
application code. 3,997 passed initially. The two remaining expectations
in `test_volume_mode.py` still assumed the old proposal heading and an
empty resonance plot for a dimensioned chamber. Only that test module
changed after collection. All 36 tests in the four affected and adjacent
modules then passed, including both cases at 2×. The complete case list
was identical on recollection. Ruff, formatting, strict mypy and dependency
checks passed. An interrupted earlier run exited with a segmentation
fault while opening a Qt window. All nine sonogram tests passed in isolation
and the complete uninterrupted run. The cause during interruption is
unconfirmed.

Cocoa on Intel macOS at 2× showed correctly ordered labels for 50.72 and
49.50 Hz against 54.09 Hz. PNG and PDF placement agreed. The shared
absolute scale, diagram-owned mode controls, light and dark rendering
and comparison workflow were checked locally. A separate analytical
check covered 1,200 window plates and 3,600 one-millimetre changes.
28 older project copies round-tripped without changing the source files.
Manual acceptance and native checks on other platforms remain outstanding.

## Driver-based simulation · 8.6-A

On `feature/86a-driver-based-simulation`, start with the
[Mac handoff](handover.md#mac-setup) and [owner checklist](acceptance-86a.md).
Technical implementation is ready for manual review. Preserve Alpha 9.
No owner acceptance, cross-platform certification or release is implied.

- Native Intel macOS with Python 3.13, Qt Cocoa at 2× and separate
  offscreen tests. Used isolated settings and libraries. Checked generated
  examples 26–29, top-level resources, five live curves in 27, voltage,
  volume editing and save/reopen from a fresh staged checkout.
- Compared Drivers, Crossover and Simulation. Tested light and dark at
  1280×800, 1440×900, 1512×982, 1728×1117 and 1920×1080 with 62 logical
  pixels reserved for chrome. Corrected compact legend placement and
  heading alignment. The earlier recreation defect is covered by R2's
  theme inheritance test. Fresh and restored preferences, plot backgrounds,
  page switches and maximization reproduced no mismatch in the checkpoint
  or current code. Request original profile details if it recurs.
- [Scientific comparison](../science/closed-box.md#comparing-enclosure-simulations)
  is unchanged. 28 older projects with 36 variants survived temporary
  save/reopen checks, including multi-chamber and braced designs. Source
  hashes remained unchanged.
- Cocoa 2× at 1440×840, eight alternating edits per case including event
  processing. Median voltage updates took 39/85/124 ms for one/three/six
  visible simulations. Principle changes took 175/241/299 ms. Selection
  took 17 ms for three similar designs and 287 ms in the mixed six-design
  case. Review mixed-principle responsiveness on the target machine.
- The first complete run found four failures (toolbar action order and
  three legacy assignment paths). Restored the Crossover action sequence,
  exposed independent chamber assignments in Cabinet Designer and tested
  them there. Focused runs passed 29 and 86 cases. Native modal checks
  exercised Create Driver, search, reuse, T/S editing and cabinet transfer
  against an isolated database. The final complete run passed all 3,973
  tests in 24 min 34 s from an independently installed staged tree.
  The final 38 cases at 2×, Ruff including format, strict mypy and
  dependency checks passed. A first independent GitHub clone passed 31
  tests, repeated setup and a Cocoa edit/save/reopen of 27. The transfer
  rehearsal identified a zsh refspec parsing error. Braced expansion
  fetched correctly. VS Code registered the workspace from a direct
  launch argument in an isolated profile. Apple Silicon, Windows and
  Linux remain unverified for this branch. Normal feature pushes have no
  automatic main-branch CI coverage.

## Unified Simulation and Resonances · 8.5-R2

[Simulation](../user-guide/enclosure.md#compare-designs-in-simulation)
now edits designs directly with independent comparisons. [Resonances](../user-guide/enclosure.md#explore-resonances)
uses the same tree and plots. It supports temporary placement, a rigid
cavity and isolated duct frequency overview, and the original complex
response. Native Cocoa Retina and Qt offscreen covered both themes.
75 independent duct phase matches and 140 finite-area weights agreed with
the implementation. The [coupled replay](../science/internal-modes.md#independent-checks)
supports no absolute prediction of position, absorber or damping effects.
After removing an unnecessary preference write on empty profiles,
all 3,967 tests passed in a fresh complete run. The two affected folder
imports and the profile regression also passed at 2×. Ruff, formatting
and strict mypy passed on 384 files. For nine external projects, 40
system results across both pages matched the original response arrays.
Product review, Windows and matched physical validation remain open.

## Native Analysis and Resonances · 8.5-R1 · superseded

The original 8.5 UI was rejected. The revised [comparison](../user-guide/enclosure.md#compare-designs-in-simulation)
and [physical inspection](../user-guide/enclosure.md#explore-resonances)
pages share native controls. Port and driver moves update geometric
coupling and stay temporary until explicitly applied. The lumped port
response remains independent of placement. Local examples 19 and 21–25
covered complex and rectangular cabinets and volume-only designs.
Cocoa at 2× covered keyboard navigation on 21, chamber handoff on 22
and port comparison on 24 in both themes. Independent disk integration
agreed with 140 driver–port weights within 1.5 × 10⁻¹⁵ absolute.
The full development run had 3,951 passes and six failures. Restored
limit colours and adjusted tests for the new pane and wiring workflow.
All six passed on recheck. The affected run passed 460 cases during
refinement. Final focused checks passed 14 cases each at 1× and 2×.
Owner review, Windows verification and physical measurements remain open.

## Enclosure Analysis · 8.5 · superseded

[Comparison and temporary studies](../user-guide/enclosure.md#compare-designs-in-simulation)
share the existing acoustic model. The [modal reference](../science/internal-modes.md)
uses clear chamber dimensions and a rigid boundary. Eight systems across
external examples 21–25 matched existing frequency, impedance, pressure
and excursion arrays exactly. The complex woofer requires explicit
idealization. No structural, radiation or coupled-cavity prediction.
Pending native product review and physical validation.

## Cabinet braces · 8.4.6

[Four stock types](../user-guide/enclosure.md#add-braces) use the
same room, volume and acoustic input paths. Through openings retain a
single chamber. Invalid or uncertain air paths block prediction. The
local examples 16–20 stay outside Git. Native macOS Cocoa at 2× covered
window placement and shelf cutout dragging with Undo. Targeted coverage
included 567 cases plus one additional thick shelf fit, 60 random
split/merge configurations and five offscreen 2× interaction cases.
Manual acceptance
and native Windows verification remain open.

## Physical cabinet rooms · 8.4.5

The editor now resolves geometry, hardware and per-room loading together.
Deleting walls merges their spaces. A prior allocation survived each
deletion and could make the reported remaining volume negative. Regression
coverage includes 110 randomized split/merge cycles, port identity and
repair, shared panels, individual edge resizing and acoustic links.
[Schema 14](../development/project-format.md#schema-14) is conditional.
The original example 03 retained exactly the same net volume through
100 repeated identical cuts and merges. Independent integer checks
covered 32 additional combinations of through cuts and internal boxes.
The macOS Cocoa 2× interaction check covered Side Section selection,
one-sided height and depth changes, port placement outside the selected
room and partition deletion. The maintainer confirmed acceptance through 8.4.5.
Native Windows verification remains open.

## Graphical Cabinet Designer · 8.4.4

The [native tools](../user-guide/enclosure.md#position-components) support
one-shot placement and rotation, driver-based box sizing, contextual
properties and reversible removal. The physical Cabinet root replaces the
duplicate main chamber row. Example 12 exposed an incorrect parent after
a through cut. The split now preserves world envelopes. Examples 09, 10
and 12–15 were checked locally with separate save/reopen copies. The
macOS Retina smoke test covered toolbar use, zoom, rotation, placement
and deletion. Maintainer acceptance and Windows review remain open.

## Cabinet Designer since Alpha 9 · 8.4.1–8.4.3

The feature branch retains version 0.1.0a9. Interactive placement added
shared shells, sealed-back units, driver and port placement, mechanical
data and collision feedback. Refinement added through partitions,
bidirectional sizing, linked projections and a pinned component tree.
The compact Drivers-style rows now use the same canvas and respond to
window height. Chamber identity and geometry are separate.

[Internal boxes](../user-guide/enclosure.md#add-an-internal-chamber)
add six mounting faces, shared boundaries, direct manipulation, a
single displacement breakdown and connected air accounting. A separate
millimetre occupancy check covers 160 configurations. Four local examples
were saved and reopened. Equal acoustic inputs with and without internal
geometry produced identical spectrum arrays. Keep test data external.
Visual acceptance and fabrication checks remain open.

## Cabinet refinement · 8.4.2 · previous review

A shared camera, pinned physical design and component selection, and
[rectangular cuts](../development/project-format.md#schema-11) now support
constructed chambers. Verify actual net volume after rounding, partial
mechanical data and undoable board deletion. No publication or version change.

## Interactive Cabinet Designer · 8.4.1 · first review completed

Native placement, independent sealed-back components, shared construction
and per-chamber plots are under review on the Alpha 9 baseline. New
[physical data](../development/project-format.md#schema-10) requires a newer
reader. No release or version change. Keep geometry validation distinct
from acoustic prediction and fabrication approval.

## Alpha 9 · 8.4.1-C

Version `0.1.0a9` adds [alternative system sums](../science/low-frequency-extension.md#comparing-alternative-system-sums).
The on-axis, impedance and directional calculations retain their previous
contracts. Use the [release record](../development/alpha-release.md#alpha-9)
and GitHub for publication evidence. Physical verification remains limited.

## Alpha 9 development · SPL transition editing

New [bass extensions](../user-guide/simulation-workspace.md#low-frequency-extension)
use 200–250 Hz when covered. Preserve existing settings. The
[band comparison](../science/low-frequency-extension.md#comparing-the-two-default-bands)
supports the existing fit with reliable overlap. The shorter interval
is more sensitive to phase errors. Keep the three-sample minimum.

Only the selected, successfully extended symbol shows markers and a
blue segment on the active sum. Selection leaves the simulation unchanged.
The targeted run passed 157 tests plus 12 offscreen UI cases at 200%
scale. Zoom and keyboard additions passed again at that scale. Ruff,
formatting and strict mypy passed. Manual acceptance remains open.

## Alpha 9 development · DCR-2 and bass controls

[DCR-2](../science/coil-resistance.md#extrapolation-beyond-the-reference-intervals)
continues all nine estimates while preserving DCR-1 on the reference
intervals. [Extend bass response](../user-guide/simulation-workspace.md#low-frequency-extension)
offers every design. Driver identity guides initial selection only.
Use the chosen chamber's complete acoustic response once and keep
measured electrical loads. Preserve the link if a design disappears.

The targeted run passed 222 tests, including 216 wheel steps around
the reference limits, compact light and dark views, design selection,
navigation, deletion, version changes and persistence. Ruff, formatting
and strict mypy passed. Manual acceptance remains open. Version unchanged.

## Alpha 9 development · Low Frequency Extension

The optional [on-axis splice](../science/low-frequency-extension.md) links
one symbol per chamber and version. Native manual acceptance remains open.
The 422 targeted tests, an additional phase-wrap case and two offscreen
interaction checks at 200% scale passed. Ruff, formatting and strict mypy passed. Existing schema
5, 7 and 8 projects opened without modification. No application version
change. The unit-response cache needed one solve per enclosure principle
for activation and 100 subsequent transition changes. Local median time
per edit and simulation refresh was 2.5–2.8 ms, with 95th percentiles
below 4.1 ms, excluding Qt painting. These figures describe a single
private measurement fixture with test cabinet parameters.

## Alpha 9 development · 8.3.3-C

[Nine continuous resistance estimates](../science/coil-resistance.md)
replace the 8.3.3-B lookup. Preserve [schema 8](../development/project-format.md#schema-8)
snapshots. Five continuous fits met the median error target below 5%
before rounding. Review the I-Core spread and limited core data.
New estimates use one half-up rounded value in steps of 0.01 Ω.
Clearing DCR schedules a relink on the next actual coil edit. Manual
numbers, including zero, stay fixed. The final targeted run passed 557
tests plus 47 offscreen checks at 200% scale. Ruff, formatting and strict
mypy passed. Native manual acceptance remains open. Version unchanged.

## Alpha 9 development · 8.3.3-A

[Direct measurement import](../user-guide/measurement-import.md) uses
file-wide decimal evidence and full validation before updating a driver.
A native Windows 11 drop of the seven-file reference batch produced seven
visible curves without a confirmation dialog. All 13,083 values matched
an independent read after import, batch undo/redo and project reopening.
Manual owner acceptance is separate. The public Alpha 8 version is unchanged.

## Alpha 8 baseline · 8.3.3

Version `0.1.0a8` includes the startup work and both import corrections.
Native Windows 11 and Intel Cocoa checks verified source samples, plots,
undo, redo and reopening. The external report remains unconfirmed.
Check [release evidence](../development/alpha-release.md#alpha-8) and GitHub
for actual publication. No subsequent phase is included.

The [comparison decision](project-context.md#enclosure-comparison-decision--832-g)
retains the prior models. [Passive Radiator](../science/passive-radiator.md)
is implemented on `integration/enclosure-alpha8` above the 8.3.2-E snapshot.
One model per chamber, shared mass per unit and explicit legacy repair.
Native Qt automation on Intel macOS and Windows 11 covered live curves,
layouts, trim and history. Manual owner acceptance and physical
measurements are pending. Mathematical validation is complete.

## Published baseline

Windows Alpha 7 was published from d64a82c. The maintenance snapshot is internal only. The original Apple Silicon failure remains unresolved.
The three focus regressions passed on Intel Cocoa with native activation
and a separate inactive-window check. Windows evidence can finish while
macOS is pending. Publication requires all six partitions.
See [maintenance notes](../development/maintenance-832e.md).

**0.1.0 Alpha 7** was the previous Windows x64 prerelease.
Check [GitHub Releases](https://github.com/RouvenWulff/LoudspeakerStudio/releases)
for actual publication and the [handover](handover.md) for session setup.
Alpha 6 retained schema 6 and introduced the accepted Smart-Guides and
wire contacts. Alpha 7 includes [standalone Enclosure](../user-guide/enclosure.md)
with schema 7 for saved variants, corrected library import and the
[two-way solver fix](../science/current-balance.md#alpha-7-final-current-rounding).
Independent cabinet measurements and the original
private C5 dataset remain open on the release machine. Earlier milestones
below record their status at the time.

## Alpha 7 development checkpoint · Crossover

The product owner rejected Smart-Guides Auto Complete after manual
evaluation. The evaluation platform was not specified. The feature was
removed. Manual acceptance of the restored wiring behavior is pending.
[Smart-Guides](../user-guide/schematic-editor.md#smart-guides) still
assist alignment. Manual wiring, automatic intermediate contacts and
lower-left interaction feedback remain in place. Version 0.1.0a6 is unchanged.

## Phase 8.3.2-D · Manual acceptance pending

[Bidirectional tuning](../user-guide/enclosure.md#tune-a-bass-reflex-enclosure)
keeps the active editor across direction changes. Check whole-mm lengths,
preferred bores, actual Fb and both dashed limits. New designs use a
common 0.5 Ω source and offer 390 µF on first enable. Old projects without
the source field retain zero. See [derivation and scope](../science/enclosure-alignment.md#source-resistance).
Review construction limits and external measurements separately.
The application version remains 0.1.0a6.

## Phase 8.3.2-C · Implemented

[Enclosure](../user-guide/enclosure.md#read-the-curves) uses local library
source matching, optional recess, construction in Dimensions only and
shared collapsible headers. The engineering plots identify total response
cutoffs and limit crossings inside the canvas. Driver and port dashes
differ in length. The models, project format and version are unchanged.
See the subsequent comparison decision above. Physical checks remain open.

## Phase 8.3.2-A · Manual acceptance pending

New designs use [conservative recommendations and a bounded vent fit](../science/enclosure-alignment.md).
A shared optional series capacitor supports GHP and BRHP. Analysis
defaults to 1 + 2 for all principles. Earlier projects retain their
inputs. The physical and AJHorn checks below remain open.

## Phase 8.3.2 · Joint manual review pending

[Bass Reflex](../science/bass-reflex.md) shares motor data, wiring,
voltage and charts with Closed Box. New designs use direct net volume and
[Butterworth tuning](../science/closed-box.md#target-qtc). Preserve older
inputs as Fixed Volume. The next step is joint manual and scientific review
with AJHorn. Physical measurement and acceptance are outstanding.
The application version and release milestone are unchanged.

## Phase 8.3.1 · Closed Box ready for manual review

The product owner provisionally accepted the V6.5 workspace. The platform
was unspecified. [Closed Box](../science/closed-box.md) now drives all
three pages using explicit parameters. Review voltage, independent designs,
wiring, limits, diagnostic text and the [coil decision](../science/impedance-models.md).
Measurements remain exclusive to existing measurement workflows.
No release or version change. Passive Radiator retains tuning only.

## Enclosure V6.5 · UI baseline

[Simulation, Cabinet Designer and Analysis](../user-guide/enclosure.md)
share driver-specific variants, dimensions and tuning. Simulation separates
Enclosure Designs and native driver parameters from the enclosure controls.
Cabinet Designer previews three geometric proposals in direct volume mode.
Whole-millimetre adoption rechecks the normal volume and tuning results.
A driver without variants has an editable preview. One Undo reverses its
first enclosure edit. Duplicating and deleting variants preserve the project
drivers and electrical assignments. Existing schema 7 references retain
legacy volumes and inactive radiator settings. The 8.2.7 cabinet views
and port geometry remain available. Placement tools remain deferred.

## Phase 8.2.6 · Configuration

The shared configuration form aligns parameter and numeric controls.
Dimensional net volume subtracts known active contributions and records
omissions. Direct volume stays independent. Balanced connections expose
branch counts, validation state and optional nominal load. The main
layout picker and maximize gestures serve both chart workspaces with
separate preferences. Enclosure defaults to a 10 Hz to 1 kHz display.
Local checks include factor pairs through 512 drivers, volume references,
project history and a macOS Cocoa restart with isolated preferences.
Manual acceptance remains open. Phase 8.3.1 has not started.

## Phase 8.2.5 · Earlier workspace foundation

Before V6.3, Design and Simulation shared one selected
variant. Two separate layout preferences, scaled cabinet views, editable
dimensions, [Quick Entry](../science/quick-entry.md), quantity and nominal
wiring are available. Configurable empty axes reserve space for simulation.
The [8.2.4 tuning equations](../science/enclosure-tuning.md) remain lossless
estimates. No response curves or Resonances are available.
Local checks include isolated macOS Cocoa windows, desktop and compact
sizes, restart, the supplied 25-entry library and analytical checks.
Physical validation and maintainer acceptance remain separate.

The maintainer manually accepted the whole-library import timer correction
for inclusion in Alpha 7. The acceptance platform was unspecified. No
separate Alpha 6 maintenance release is planned.

## Enclosure compatibility

New variants use one internal volume. Older projects retain all volumes,
individual identities, displacement overrides and mixed models for
explicit repair. [Schema 7](../development/project-format.md#schema-7)
stores an optional wiring choice. Measurement-only projects retain
their existing format rules. [Classification](enclosure.md#assignment-rules)
continues to protect electrical assignments. Direct net volume and
dimensional inputs are retained separately. Keep the [input review](enclosure.md#simulation-input-review)
open for scientific model definition.

Alpha 7 includes standalone Closed Box and Bass Reflex simulation.
The first on-axis Crossover integration belongs to Alpha 9 development.

## Release evidence

- [Alpha 5](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.5)
  was published at `6632e8a976df24c64bb6b5eb53514f28ecbb2989`.
- The Alpha 6 [publication procedure](../development/alpha-release.md)
  requires complete push CI and verified artifacts for one revision.
- The [published Alpha 4 tag](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.4)
  points to [29eeae8040474abc77f88cfa368665cff95180d4](https://github.com/RouvenWulff/LoudspeakerStudio/commit/29eeae8040474abc77f88cfa368665cff95180d4).
  The Alpha 4 source version was `0.1.0a4`. See the [release record](history/releases.md)
  for all four releases, artifact identities, timings and checksums.
- The maintainer accepted the diagram correction on the Intel iMac and
  subsequently completed native Windows acceptance of the corrected build.
  The earlier build from `061b3c3` was rejected for intermittent empty plots.
  Keep its records separate. Only the corrected package was published.
- The [six CI jobs](https://github.com/RouvenWulff/LoudspeakerStudio/actions/runs/50663846102)
  passed. Intel macOS ran 2,926 tests. Apple Silicon and Windows each
  passed 2,918 with eight expected `longdouble` skips. The Windows build
  passed 514 tests and checked both extracted launch paths.
- [Plot continuity](../science/live-spatial.md#presentation-during-live-edits)
  now includes compatible mirrored and partial results. The 500 ms rule
  affects only the pending label. Inspection and export must use current data.

## Accepted development work

After the 7.9-A audit the maintainer completed manual acceptance of
7.9-B1 [electrical reuse](../science/live-spatial.md#cache-ownership)
and 7.9-B2 [incremental schematic updates](../development/architecture.md).
Phases 7.9-B3 through B8 remain deferred.

The maintainer also completed functional and visual acceptance of the
[personal Driver Library](../user-guide/driver-library.md) from Phase 8.1
through 8.1.4. This covers independent project copies, measurement metadata,
[SQLite migration and PDF exchange](../development/driver-library.md),
[portable projects](../development/project-format.md#schema-6), comparison
and the aligned Drivers views. These were post-Alpha 4 changes.

## Accepted Phase 8.1.5

Local verification on Intel macOS resolved three Driver Library findings.

- Q01. A [local generation](../development/driver-library.md#concurrent-editors)
  protects every insertion. All eight stale save and delete cases after
  reimport were blocked. Independent processes verified ordinary edits,
  deletion, identical revisions, PDF ownership and concurrent startup.
  A verified backup precedes migration from SQLite versions 1 and 2.
- Q05. A seven-byte PDF write interruption now permits immediate retry.
  Tests also covered short writes, failed close, busy handles, changed
  copies, eviction and teardown with viewer calls intercepted.
- Q06. Unedited notes, empty values and literal classification labels
  survived unrelated edits, duplication, exchange and project transfer.

One full local run passed 3,004 tests. The one package metadata failure
passed separately with the normal virtual environment after removing a
test-only source path that shadowed the installed distribution metadata.
A subsequent read-only Compare conflict warning passed its new regression
and two neighboring tests. Automated native checks covered light and dark
dialogs at 2×. The maintainer manually accepted Phase 8.1.5. Its local
schema migration left the application version and exchange formats unchanged.

## Accepted Phase 8.1.6

The maintainer manually accepted Phase 8.1.6. This closes the Driver Library
feature scope for this milestone. The following findings are resolved
within the measured limits on Intel macOS.

- Q03. [Library version 3](../development/driver-library.md#whole-library-exchange-version-3)
  removes the single shared measurement and JSON inventory bottlenecks.
  Two local 10,000-driver archives round-tripped with matching contents.
  The larger file exceeded 256 MiB. Collections still have explicit row,
  member and total byte limits. The full 64 GiB boundary remains untested.
- Q04. [Local measurements](../development/driver-library.md#measured-library-performance)
  show faster broad searches, sorting, comparison searches and saves in
  large collections. Reopening and small collection results were mixed.
  The UI still updates the list and selected editor on the main thread.
- Whole imports stage and validate before a Merge or confirmed Replace.
  Replacement and migrations require a verified recovery snapshot.
  SQLite remains at version 3. Individual drivers and projects keep their
  formats. The fresh crossover source moves down one grid step.
- Native automated checks on Intel macOS at 2× covered both themes,
  import choices, destructive confirmation and horizontal RLC labels.
  Keep the [manual checklist](../user-guide/driver-library.md#manual-acceptance)
  for cross-platform verification. No distribution change.

The full local run passed 3,028 tests. Three wiring cases still targeted
the old source row. All three passed on focused reruns using the actual
terminal location. An additional concurrent edit during import staging
also passed its regression test. After forced process exit before commit,
reopening recovered the original library and PDF. A second process with
a stale editor could neither overwrite nor delete a replaced entry.
The final focused run passed 175 cases across both phases, including
legacy archives, recovery, draft preservation and existing schematics.

## Windows installer and file integration

The [installer implementation](../development/windows-installer.md)
uses Inno Setup 7.1.1 and a single portable payload. Explorer opens files
in separate processes through the checked launcher. The three document
icons retain the approved small sizes. Setup, ZIP and companion have a
shared verification and promotion path. The Q02 inventory check now
requires nine additional driver SVGs and the two CPython SQLite binaries.
The owner manually accepted the [corrected Windows prerequisite workflow](../development/windows-installer.md#native-acceptance)
at `bec4fc0`, including branding, early detection, consent, automatic
download, installation and setup continuation. Retain the distinct
[local evidence](../development/local-distribution.md) for each build.

## Open work

Triage data loss, incorrect results and crashes first. Automatic updates
remain deferred [until before Beta](roadmap.md#windows-distribution-and-updates).

Windows 10 remains unverified. Linux CI is paused. Native checks on other
systems, transfer of real projects between machines, long-session memory
behavior and independent numerical comparisons remain open. See the
[backlog](backlog.md) for boundaries and evidence. No new release or
implementation authority carries over from the Alpha 4 acceptance.
