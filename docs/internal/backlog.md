# Backlog

## Audit I development branch

The [Alpha 13 implementation](../development/live-chart-performance.md)
resolved the reference-only null in difference contours. Keep both operand
orders and restricted common bands covered. Keep synchronous updates of all visible plots during mouse-wheel edits
open after Intel acceptance. Verify intermediate frames and the final
state against the latest edit. Track six-panel latency with
both directivity plots and group delay. Record delivery backlog and
time from the scheduled final input alongside time from actual delivery.
Keep direct and queued event measurements separate. Review late private-memory growth
in repeated export and project cycles separately.


## Audit H acceptance gates

Review the [hybrid workflow](../development/hybrid-release.md), native platform evidence and protected disposable installer environment before any replacement of the public publishing path. Keep future production promotion separate from dry runs.

## Remaining audit work

Audit E1 and E2 covered 33 of 47 findings. The local E3–E6 candidate
addresses these 14. Preserve the following checks through independent
review and product acceptance.

- ARCH-003 and ARCH-004 cover export dependencies and layer boundaries.
- CAB-002 and CAB-003 cover chamber selection and large mode lists.
- PERF-001 through PERF-004 cover plot replacement, input bursts, directivity
  rendering and measurement validation. MEM-001 covers signal bindings.
- UI-001, UI-002, UI-004 and UI-005 cover menu lifetime, duplicate refreshes,
  keyboard access and accessible names. TEST-005 covers zoom fixture cost.

Audit G repeated the library, startup, workspace and export comparisons.
Keep the [remaining interaction limits](../development/interactive-performance.md#audit-g)
visible during acceptance. Recheck input delivery with two sonograms,
single-design volume edits and cross-platform rendering. Retain the native
memory controls for future changes to previews, row ownership and symbols.
A performance target alone does not justify a new solver or GPU backend.

## Research and product decisions

- Evaluate persistent per-recording phase selection for ambiguous historical
  measurements. Preserve original bytes and existing declarations.
- Acquire calibrated same-driver measurements with known cabinet geometry,
  delay, level and distance to test finite-baffle effects on the half-space
  extension. Keep the existing method until physical validation is available.
- For Alpha 12, consider an optional automatic background check for GitHub
  releases. Alpha 11 only checks on manual request. No background requests
  or automatic installation were introduced.

Use the [roadmap](roadmap.md) for order. Inclusion here does not
schedule work. Read the [requirements](product-requirements.md) before
turning a proposal into an implementation task.

## Current verification and triage

- After Alpha 10 publication perform [manual product review](acceptance-86a.md#a1-acceptance-checklist).
  Review the reported Light Mode mismatch on the original profile if possible.
  Retain legacy project copies and compare actual driver and library edits.
  Check selection latency with mixed systems. [8.6-B](roadmap.md#phase-86-b)
  requires a separate instruction.

- Verify brace clearances against real hardware where individual basket
  or magnet profiles differ from the mounting envelope.
- Review 8.5-R2 unified Simulation, placement and [frequency references](../science/internal-modes.md).
  Preserve geometric baffle diffraction and Low Frequency Extension
  method E for later. Require matched measurements for port radiation,
  damping and internal absorbers.
  Validate measured cabinets and complex air domains separately, including
  convergence, thin openings and connected components.

- Review [linked coils](../user-guide/schematic-editor.md#coil-settings)
  manually and evaluate [DCR-2](../science/coil-resistance.md), especially
  the limited core evidence. Repeat the rights review for new sources.

- Manually assess [Low Frequency Extension](../science/low-frequency-extension.md)
  against matched cabinet measurements and a trustworthy bass reference.
  Review relative phase and both alternative sums with real measurements.

- Confirm the [direct measurement workflow](../user-guide/measurement-import.md)
  with the maintainer. Keep decimal grouping and ambiguous batch decisions
  separate from the historical Alpha 7 report.
- Review network-share drag and drop separately. The picker accepts
  accessible UNC files, while drops require a local URL without a host.
  Keep this distinction until the safety and UX review is complete.
- The original external import report needs a sample and reproduction
  steps. Do not equate it with the two confirmed Alpha 8 import cases.

- Review [8.3.2-E](../development/maintenance-832e.md) native startup,
  mixed display scaling and hosted Windows evidence. Obtain an ARM trace
  before classifying the Alpha 7 crash. Keep the six-job publication gate.

Keep the [common return regression](../../tests/test_two_way_return.py)
and original C5 controls. Repeat the private project check where the
source is available. Preserve the separation of measured crossover loads
and standalone enclosure design after Alpha 7.

Check manual wiring with [Smart-Guides](../user-guide/schematic-editor.md#smart-guides)
on and off. Verify intermediate contacts and lower-left interaction
messages at narrow widths in both themes.

Review [initial choices, vent fits and series filters](../science/enclosure-alignment.md).
Defer automatic GHP and BRHP optimization, joint capacitor, volume and
Fb searches, real port products, taper, flares and rounded mouths.
Check the straight-port screen against measurements and actual cabinet
clearance. Keep common resistance, ESR and capacitance in the actual
network when using the terminal response.

Review [passive radiator](../science/passive-radiator.md) measurements
including pressure, per-unit displacement, leakage, absorption, suspension
creep and actual trim limits. Check both kinds of legacy repair and Undo.
Keep [Kiano](https://www.roul-diy.de/kiano/) with Reckhorn W-132 and
the D.A.U. rule for future comparison only.

Retain the [Closed Box](../science/closed-box.md) and
[Bass Reflex](../science/bass-reflex.md) controls. Keep the roughly 11 Ω
10–100 Hz RMS errors against digitized Scan-Speak traces, resonance
differences, inconsistent catalogue parameters, missing physical cabinet
measurements and external transferability open. The AJHorn review is closed. No empirical corrections
without controlled evidence. Manual review includes
cross-page consistency and unchanged measured impedances. Retain the
[separate measurement and alignment backlog](roadmap.md#free-air-impedance-measurement).
Recheck [V6.5](../user-guide/enclosure.md) on all three pages. Check design
selection, draft Undo, design-only duplication, independent Drivers copies,
three cabinet proposals, clearance warnings, rounding, adoption Undo,
explicit dimension transfer, P-32 through P-35, shared port geometry, bidirectional length and frequency, automatic displacement, full
precision in storage, rear orientation and all dimension links. The maintainer accepted the
[interactive cabinet editor](enclosure.md#interactive-construction-after-alpha-7)
through 8.4.5. Review [bracing](../user-guide/enclosure.md#add-braces),
manual displacement migration and stock conflicts on example copies 16–20.
Check placement and removal on Windows separately.
Check shared faces, real magnet clearances and remaining air paths. Keep irregular shapes,
acoustic centres and physical diffraction validation open. Also check
the design toolbar, diagram layout, combined and individual views,
internal dimension edits, direct volume, port and radiator tuning,
[Quick Entry](../science/quick-entry.md), replacement, partial displacements, balanced
wiring after quantity changes and independent chart preferences.
Check legacy data, assignment filters, Save As, Undo/Redo and a restart.
Follow the [agreed roadmap](roadmap.md#enclosure-after-publication)
for later enclosure work.
Keep independent acoustic reference calculations ahead of simulation.


Manual acceptance is complete for 7.9-B1/B2 and
[8.1 through 8.1.6](../user-guide/driver-library.md#manual-acceptance).
Driver Library feature work is closed for this milestone.
Defer 7.9-B3 through B8. Verify archive transfer between machines separately.
Verify database backup and restore, PDF opening with the installed viewer
and the project format prompt on each target platform. Run the [installer checks](../development/windows-installer.md#native-acceptance)
on both desktop targets. Retain the Q02 inventory with the acceptance build.
The [accepted installer flow](../development/windows-installer.md#native-acceptance)
covers the successful prerequisite path. Keep broader platform checks open.
Automatic updates are deferred provisionally until before Beta.
Signing remains open for the [distribution milestone](roadmap.md#approved-sequence).

Manual [library backups](../user-guide/driver-library.md#back-up-and-restore-a-library)
use `.lssl`. Consider optional, configurable scheduled backups when the
application settings area is designed. Scheduling and retention policy
are deferred.

Prioritize data loss and incorrect results, then crashes, project corruption
and reliability, then reproducible usability or presentation defects. Review
convenience requests and new features separately. Preserve the released
baseline and carry relevant fixes forward with regression cases.

- Reproduce the [phase discrepancy](../user-guide/simulation-workspace.md#phase-44--deferred-validation)
  with aligned references and compare electrical transfers, impedance,
  acoustic sums and delay. Vary coverage and angular spacing separately
  for AAEA. The [original comparison plan](history/alpha-plan.md#76-a--independent-scientific-validation)
  defines the controls. Agreement on one project cannot establish accuracy.
- Repeat real [project transfer and recovery](../windows-alpha.md#recovery-and-file-safety)
  across machines. The four P-46–P-49 cases have automated coverage.
  Keep native evidence separate from isolated tests.
- Check Windows 10 x64, additional display configurations and long sessions.
  Linux CI restoration is a [separate decision](../development/alpha-release.md#ci-budget-and-coverage).
- Review sustained wheel input, large angular sweeps, high-resolution maps
  and memory growth in the upcoming audit. Do not select a remedy before
  measuring. See [earlier investigations](history/README.md#performance-and-rendering).

## Deferred areas and research

### Approved future work

- **Copy to Clipboard** in [Export Graphics](../user-guide/export.md) can ship independently
  during Alpha after publication. Copy a lossless raster of the schematic,
  one diagram or the complete layout to the system clipboard using the
  chosen rendering, dimensions, aspect ratio, appearance, legends, branding
  and applicable transparency. Require no file selection, confirm briefly
  and retain ordinary file export.
- Review [overlap and label spacing](product-requirements.md#future-schematic-label-spacing)
  for dense drawings with DCR and future [ESR annotations and purchasing specifications](product-requirements.md#future-inductor-labels-and-component-specifications).
  Keep manual values independent of construction changes.
- Retain [rotation during movement](product-requirements.md#future-rotation-during-movement)
  and optional [editable circuit templates](product-requirements.md#circuit-templates)
  to support less experienced designers. Keep freeform editing available.
  The initial templates and further guided workflows remain open.
  Retain [schematic copy, cut, paste and duplication](product-requirements.md#passive-crossover-editor)
  separately from copying rendered graphics.
- Obtain manual acceptance of the revised [tolerance overlays and legend](../user-guide/component-tolerances.md).
  Confirm readability on real circuits and response during edits.
  Keep certified global bounds, correlated manufacturing models,
  phase and impedance envelopes separate. Single passive component copying
  is available. General group copy, cut and paste remain open.
- Future [Phase Source](product-requirements.md#future-driver-phase-source)
  selection is per driver instance and version. Keep measured phase preferred
  and default. Require explicit selection for minimum-phase reconstruction
  and resolve timing and alignment first.

### Deferred or conditional decisions

- Review persistent driver colors under renaming and schematic changes
  when another requirement warrants a schema extension. Keep Palette A.
- Defer direct two-finger schematic component adjustment pending Alpha
  feedback. Preserve two-finger canvas panning and Component Properties
  NumericEdit gestures. Consider diagram swapping by drag and drop only
  if tester feedback justifies it. Keep clickable diagram titles.
- Retain [legacy schematic compatibility](../user-guide/schematic-editor.md) without
  automatic rewiring. A possible repair tool must preview affected nodes
  and branches and require confirmation. Maintain keyboard accessibility,
  [curve identification](history/visual-refinements.md), scaling and cross-platform
  usability checks.
- [Performance Optimization B](history/performance-a.md#continuous-input) remains
  deferred pending evidence. Retain [display smoothing](product-requirements.md#display-smoothing)
  and optional numerical result exports (FRD, ZMA, CSV, TXT) as future
  work separate from purchasing CSV. Keep future [project-specific
  diagram settings](product-requirements.md#projects-and-external-data)
  distinct from global preferences.

### Research and longer-term topics

- Preserve [minimum-phase and excess delay experiments](../science/group-delay.md#boundary-experiments),
  regression cases and measurement bandwidth and frequency-boundary limits.
  Reconstruction remains outside conventional Group Delay.
- Investigate acoustic centers, spatial offsets, measurement distance,
  microphone height, reference axes, near/far-field merging, baffle
  diffraction and geometric propagation. Placement alone cannot establish
  delay. Keep [spatial evidence](../science/spinorama.md#evidence-and-limits),
  [rear energy](../science/rear-energy.md#limits-and-further-validation), estimated
  PIR and H_decay separate from verified measured results.
- Retain [later enclosure models](enclosure.md#drivers-and-model-scope),
  [interoperability feasibility](product-requirements.md#future-import-export-and-interoperability)
  and [other deferred topics](product-requirements.md#deferred-features)
  including SPL tracing, active crossovers and DSP.

## Decisions requiring further approval

Automatic optimization, additional estimation methods, automatic component
models, classification-specific icons, a repair assistant and additional
workspaces beyond the approved scope require review. Driver open states,
external measurement overlays and customized line styles are possibilities
for review. No separate Analysis
workspace is required for comparison.

### Current exclusions

- No parallel persistent snapshot system. [Set Reference, Restore and Clear](../user-guide/crossover-comparison.md#one-temporary-reference)
  remain temporary. A reference can coexist with up to three compared
  crossover versions including the active version.
- No fine step mode, automatic recentering on Reset or Zoom to Fit, diagram
  docking, floating diagram windows or 2 × 1 layout.
- No mandatory online driver database or cloud dependency. Graphic file
  export remains PNG and PDF only unless further formats receive approval.
