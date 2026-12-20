# Product vision

This is the authoritative roadmap and backlog. The [requirements](product-requirements.md)
and linked technical guides define behavior and evidence. The [handover](development-status.md)
records progress. The [project context](project-context.md) maps decisions
and specifications. Planning a phase does not start implementation.

LoudspeakerStudio aims to make loudspeaker development scientifically
transparent and interactive on macOS, Windows and Linux. A designer
should be able to trace a curve to measured inputs, the electrical
network, the acoustic calculation and any explicit assumptions. Preserve
measurement resolution and report invalid inputs and limits openly.
Support experienced users without making occasional users learn a
circuit simulator first.

## Available today

**Drivers** organizes project drivers and their acoustic and impedance
measurements. **Crossover** combines schematic editing, passive networks,
complex driver responses, coherent summation and directional analysis.
Multiple versions support alternative designs. Six independently selectable
diagrams can inspect shared simulation results. Available-domain, partial
and estimated spatial results have different meanings and coverage limits.
Use [graphics and purchasing exports](export.md) to share a view or plan a build.

Projects embed measurement data. Cross-machine verification remains open. A measured-data
crossover must always work without a cabinet model, driver coordinates
or geometric simulation. Keep the desktop workflow offline, with no
mandatory manufacturer database, online service or cloud account.

## Approved sequence

| Stage | Scope and status |
| --- | --- |
| 7.3-A | Flexible Diagram Selection and Extensible Diagram Architecture, completed and accepted on Apple Silicon |
| Performance audit | Completed independent review of calculation, rendering, event delivery, responsiveness and memory |
| Performance optimization | [A and A.1](performance-a.md) completed and accepted on Apple Silicon. B deferred |
| 7.3-A.1 | [Linked axes and navigation](simulation-workspace.md#shared-navigation-in-phase-73-a1), manual frequency zoom and coordinated labels accepted on Apple Silicon |
| 7.3-A.2 | [Curve styles, delayed identification, selection and menu consistency](visual-refinements.md) and [wire editing](wire-review.md) accepted on Apple Silicon |
| 7.3-A.3 | [Stable simulation error presentation and schematic accents](error-presentation.md) accepted on Apple Silicon, following the [solver correction](current-balance.md) |
| 7.3-B | [Horizontal and Vertical Sonograms](sonograms.md) completed and accepted on Apple Silicon |
| 7.3.1 | [Conventional Group Delay](group-delay.md) completed and accepted by the owner on Apple Silicon macOS |
| 7.4-A | [Persistent appearance and scientific Palette A](appearance.md#native-acceptance) completed and natively accepted on Apple Silicon macOS |
| 7.4-B | [Compact headers](diagram-headers.md#native-acceptance) completed and accepted by the owner on Apple Silicon macOS |
| 7.4-C | [Eight graphical layouts and temporary maximization](diagram-layouts.md#owner-review) completed and accepted on Apple Silicon macOS |
| 7.4-D | [Adjustable splitters, persistent layouts and 1 + 2 default](diagram-layouts.md#owner-review) completed and accepted on Apple Silicon macOS |
| 7.4-E | [Adaptive sonograms, processing by demand and resource validation](adaptive-sonograms.md) completed and accepted on Apple Silicon macOS |
| 7.4-F | [Interactive Numeric Input Fields](product-requirements.md#interactive-numeric-input-fields) in Component Properties, completed and accepted on Apple Silicon macOS |
| 7.4-G | [Schematic zoom and navigation](schematic-editor.md#zoom-and-navigation) completed after native acceptance on Apple Silicon macOS and automated validation of the final approved zoom levels |
| 7.5-A | [Editing, comparison, temporary references and recovery](crossover-comparison.md) complete and accepted on Apple Silicon macOS |
| 7.5-B | [Integrated legends, graphics and bill of materials](export.md) complete and accepted on Apple Silicon macOS |

The [owner's 7.5 review](phase-75-acceptance.md) closed with 51 passes and
four deferred recovery cases. The final live legend tooltip cleanup has
automated coverage only. The earlier [memory review and movement preference](pre-sonogram-review.md)
passed a native smoke test. Extended native resource observation and
validation on other platforms remain open.

## Standalone external Alpha

The intended crossover feature set is complete. **Ordinary new features
are frozen until publication.** Prioritize scientific correctness,
reliability, data safety, usability defects, distribution and release work.

### 7.6-A — Independent scientific validation

Before publication, use the [independent analytical checks](windows-alpha.md#scientific-evidence)
for physical consistency and investigate discrepancies. No new science,
phase reconstruction or numerical threshold changes are part of this work.

**After publication**, reconcile the outstanding [Phase 4.4 comparisons](simulation-workspace.md#phase-44--deferred-validation)
with VituixCAD and other suitable independent references. Use identical
measurements and equivalent networks, driver properties, voltage, level
references, distance, delay and polarity. Keep measured phase authoritative.
Compare electrical transfers and complex input impedance, filtered driver
responses, coherent sums, acoustic phase, conventional group delay and
directional responses. Compare Directivity and Spinorama only under
equivalent definitions. Test AAEA with angular resolution and coverage
reduced independently and together.

Reproduce the observed phase discrepancy numerically, checking time
references and phase wrapping. Record inputs, conventions and reproducible
differences. Resolve discrepancies against analytical evidence as well
as independent tools. VituixCAD can also be wrong. Preserve justified
numerical tolerances regardless of agreement.

### 7.6-B — Reliability and data safety

- Complete [P-46 through P-49 and mandatory isolated portability tests](product-requirements.md#phase-76-b-verification)
  for schema 3 and 4, including fallback to the second recovery generation.
  Demonstrate independence from source directories and local libraries
  before promising portability.
- Check corrupt and incomplete projects, failed writes and interrupted
  operations. Verify integrity across Save, Save As, reopening, version
  and project switches, Undo and Redo.
- Exercise worker cancellation, stale results and shutdown under load.
  Continue native memory observation during Alpha, especially previously observed
  resident memory growth during diagram changes and the additional cost
  of [high-resolution sonograms](adaptive-sonograms.md). The cause and
  long-term behavior remain open.

### 7.6-C — Version information and diagnostics

Identify version, build and appropriate Git revision clearly in About.
Keep bounded local exception logs. Let users copy system information
on request and review both before sharing. Never automatically transmit
projects, measurements, reports or telemetry.

### 7.7 — Preparation and publication

- **7.7-A Distribution.** The [first external Alpha](windows-alpha.md)
  targets **portable Windows x64 only**, for Windows 10 (1809 or later
  subject to bundled dependency checks) and Windows 11. Verify standalone
  startup without developer tools, platform rules, dependencies, licenses,
  branding and version identity. Defer macOS and Linux packages while
  retaining cross-platform source and CI coverage. Claim support only
  where verified.
- **7.7-B Tester preparation.** Provide concise installation and first-use
  guides, limitations, feedback and issue instructions, release notes,
  licenses and attribution. Use the [German guide](windows-alpha-de.md).
  Include an example only when suitable authorized data is available.
  A new demonstration project is optional for Alpha 1.
- **7.7-C Publication.** [Alpha 1](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.1)
  was published on 20 December 2026 at `3f24449`.
  Invite experienced designers to develop a
  real crossover with their projects and measurements, reproduce existing
  designs where useful and compare with familiar tools. Ask for unexpected
  scientific results, usability issues and missing capabilities. The full
  internal acceptance checklist is optional for testers.

### 7.8 — Alpha maintenance and feedback

**7.8-A** prepares Alpha 2 with the new default movement mode and compact
symmetry notice. Preserve saved choices and the existing scientific scope.

At publication, tag the tested revision as the stable Alpha reference.
Keep feature work isolated where appropriate. Base maintenance fixes on
the released code, verify regressions, tag each published fix and carry
relevant fixes forward. Triage in this order.

1. Data loss and incorrect scientific results.
2. Crashes, project corruption and major reliability defects.
3. Reproducible usability and presentation defects.
4. Convenience improvements.
5. New features subject to product review.

## Enclosure after publication

Begin immediately after Alpha publication, in parallel with 7.8, without
a minimum feedback count or waiting period. Keep one application and
project with **Drivers | Enclosure | Crossover**. Reserve navigation and
toolbar space for future workspaces. [Enclosure](enclosure.md) is optional.
Measured crossover design stays independent of it.

| Phase | Approved scope and boundaries |
| --- | --- |
| 8.1 Driver preparation | Manual [Thiele-Small fields](architecture.md#manual-thiele-small-data), input validation, saved project drivers and embedded measurements exist. Review parameter completeness, units, consistency and provenance. Complete the [personal offline driver library](product-requirements.md#user-driver-library), including user import and export. The reusable library is still future work. Copy drivers and measurements into projects so library edits or deletion cannot affect them. |
| 8.2 Design | Build the integrated [geometry and volume editor](enclosure.md#cabinet-design-and-volume-balance) for sealed and bass-reflex designs. Cover internal and external dimensions, thickness, gross and net volume, driver, port and bracing displacement, port length and diameter. Apply the [approved regular and Shift increments](enclosure.md#interactive-numeric-input-fields) with NumericEdit and immediate dependent updates. |
| 8.3 Simulation | Validate [response and limits](enclosure.md#simulation), including f3, f6, f10, impedance, group delay, excursion, port contribution and air velocity, warnings, maximum SPL, voltage and power modes. Document and independently validate parameter conventions, physical assumptions and limits. |
| 8.4 Standing waves and IHA | Relate [internal modes](enclosure.md#internal-modes) to dimensions and design and tune the [absorber](enclosure.md#internal-helmholtz-absorber). Investigate and independently verify the Timmermanns-related formula and assumptions. Keep experimental coupling and effectiveness predictions separate from verified results. |
| 8.5 Crossover integration | Investigate [low-frequency extension](enclosure.md#low-frequency-extension) without changing imported data. Justify overlap, amplitude, phase and reference alignment before merging. Prevent double counting measured enclosure effects. The merge method is unresolved. |

### Proposed phase assignments

The following numbering and scheduling need owner approval. Neither
changes the Alpha scope or the start conditions for 8.1.

- **8.6** could cover additional [principles](enclosure.md#drivers-and-model-scope),
  including passive radiators and fourth- and sixth-order bandpass systems.
- **8.7** could cover [construction plans](enclosure.md#construction-plans)
  and manufacturing documentation. The functionality is approved. Its
  implementation phase is open.

## Deferred areas and research

### Approved future work

- **Copy to Clipboard** in [Export Graphics](export.md) can ship independently
  during Alpha after publication. Copy a lossless raster of the schematic,
  one diagram or the complete layout to the system clipboard using the
  chosen rendering, dimensions, aspect ratio, appearance, legends, branding
  and applicable transparency. Require no file selection, confirm briefly
  and retain ordinary file export.
- Review [overlap and label spacing](product-requirements.md#future-schematic-label-spacing)
  for compact optional [DCR and ESR annotations and purchasing specifications](product-requirements.md#future-inductor-labels-and-component-specifications).
  Preserve explicit zero and leave no gap for absent values. Purchasing
  metadata must never change electrical parameters.
- Retain [rotation during movement](product-requirements.md#future-rotation-during-movement)
  and optional [editable circuit templates](product-requirements.md#circuit-templates)
  to support less experienced designers. Keep freeform editing available.
  The initial templates and further guided workflows remain open.
  Retain [schematic copy, cut, paste and duplication](product-requirements.md#passive-crossover-editor)
  separately from copying rendered graphics.
- Preserve [tolerance overlays](product-requirements.md#component-tolerances)
  for nominal and varied values. Scientifically justified envelopes,
  multi-component worst-case and Monte Carlo analysis remain deferred.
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
- Retain [legacy schematic compatibility](schematic-editor.md) without
  automatic rewiring. A possible repair tool must preview affected nodes
  and branches and require confirmation. Maintain keyboard accessibility,
  [curve identification](visual-refinements.md), scaling and cross-platform
  usability checks.
- [Performance Optimization B](performance-a.md#continuous-input) remains
  deferred pending evidence. Retain [display smoothing](product-requirements.md#display-smoothing)
  and optional numerical result exports (FRD, ZMA, CSV, TXT) as future
  work separate from purchasing CSV. Keep future [project-specific
  diagram settings](product-requirements.md#projects-and-external-data)
  distinct from global preferences.

### Research and longer-term topics

- Preserve [minimum-phase and excess delay experiments](group-delay.md#boundary-experiments),
  regression cases and measurement bandwidth and frequency-boundary limits.
  Reconstruction remains outside conventional Group Delay.
- Investigate acoustic centers, spatial offsets, measurement distance,
  microphone height, reference axes, near/far-field merging, baffle
  diffraction and geometric propagation. Placement alone cannot establish
  delay. Keep [spatial evidence](spinorama.md#evidence-and-limits),
  [rear energy](rear-energy.md#limits-and-further-validation), estimated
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

- No parallel persistent snapshot system. [Set Reference, Restore and Clear](crossover-comparison.md#one-temporary-reference)
  remain temporary. A reference can coexist with up to three compared
  crossover versions including the active version.
- No fine step mode, automatic recentering on Reset or Zoom to Fit, diagram
  docking, floating diagram windows or 2 × 1 layout.
- No mandatory online driver database or cloud dependency. Graphic file
  export remains PNG and PDF only unless further formats receive approval.
