# Earlier product milestones and Alpha preparation

This record covers the historical plan through 7.8-A. Its dates, scope and
verification tasks describe those checkpoints. Use the [current roadmap](../roadmap.md)
and [release status](../development-status.md) for what follows Alpha 4.

## Approved sequence

| Stage | Scope and status |
| --- | --- |
| 7.3-A | Flexible Diagram Selection and Extensible Diagram Architecture, completed and accepted on Apple Silicon |
| Performance audit | Completed independent review of calculation, rendering, event delivery, responsiveness and memory |
| Performance optimization | [A and A.1](performance-a.md) completed and accepted on Apple Silicon. B deferred |
| 7.3-A.1 | [Linked axes and navigation](../../user-guide/simulation-workspace.md#shared-navigation), manual frequency zoom and coordinated labels accepted on Apple Silicon |
| 7.3-A.2 | [Curve styles, delayed identification, selection and menu consistency](visual-refinements.md) and [wire editing](wire-review.md) accepted on Apple Silicon |
| 7.3-A.3 | [Stable simulation error presentation and schematic accents](../../development/error-presentation.md) accepted on Apple Silicon, following the [solver correction](../../science/current-balance.md) |
| 7.3-B | [Horizontal and Vertical Sonograms](../../science/sonograms.md) completed and accepted on Apple Silicon |
| 7.3.1 | [Conventional Group Delay](../../science/group-delay.md) completed and accepted by the owner on Apple Silicon macOS |
| 7.4-A | [Persistent appearance and scientific Palette A](../../user-guide/appearance.md#native-acceptance) completed and natively accepted on Apple Silicon macOS |
| 7.4-B | [Compact headers](../../user-guide/diagram-headers.md#native-acceptance) completed and accepted by the owner on Apple Silicon macOS |
| 7.4-C | [Eight graphical layouts and temporary maximization](../../user-guide/diagram-layouts.md#native-layout-validation) completed and accepted on Apple Silicon macOS |
| 7.4-D | [Adjustable splitters, persistent layouts and 1 + 2 default](../../user-guide/diagram-layouts.md#native-layout-validation) completed and accepted on Apple Silicon macOS |
| 7.4-E | [Adaptive sonograms, processing by demand and resource validation](../../development/adaptive-sonograms.md) completed and accepted on Apple Silicon macOS |
| 7.4-F | [Interactive Numeric Input Fields](../product-requirements.md#interactive-numeric-input-fields) in Component Properties, completed and accepted on Apple Silicon macOS |
| 7.4-G | [Schematic zoom and navigation](../../user-guide/schematic-editor.md#zoom-and-navigation) completed after native acceptance on Apple Silicon macOS and automated validation of the final approved zoom levels |
| 7.5-A | [Editing, comparison, temporary references and recovery](../../user-guide/crossover-comparison.md) complete and accepted on Apple Silicon macOS |
| 7.5-B | [Integrated legends, graphics and bill of materials](../../user-guide/export.md) complete and accepted on Apple Silicon macOS |

The [owner's 7.5 review](phase-75-acceptance.md) closed with 51 passes and
four deferred recovery cases. The final live legend tooltip cleanup has
automated coverage only. The earlier [memory review and movement preference](pre-sonogram-review.md)
passed a native smoke test. Extended native resource observation and
validation on other platforms remain open.

## Standalone external Alpha

The external Alpha freeze covered ordinary new features until the first
publication. Scientific correctness, reliability, data safety, usability
defects, distribution and release work took priority.

### 7.6-A — Independent scientific validation

Before publication, use the [independent analytical checks](../../windows-alpha.md#scientific-evidence)
for physical consistency and investigate discrepancies. No new science,
phase reconstruction or numerical threshold changes are part of this work.

**After publication**, reconcile the outstanding [Phase 4.4 comparisons](../../user-guide/simulation-workspace.md#phase-44--deferred-validation)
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

- Complete [P-46 through P-49 and mandatory isolated portability tests](../product-requirements.md#phase-76-b-verification)
  for schema 3 and 4, including fallback to the second recovery generation.
  Demonstrate independence from source directories and local libraries
  before promising portability.
- Check corrupt and incomplete projects, failed writes and interrupted
  operations. Verify integrity across Save, Save As, reopening, version
  and project switches, Undo and Redo.
- Exercise worker cancellation, stale results and shutdown under load.
  Continue native memory observation during Alpha, especially previously observed
  resident memory growth during diagram changes and the additional cost
  of [high-resolution sonograms](../../development/adaptive-sonograms.md). The cause and
  long-term behavior remain open.

### 7.6-C — Version information and diagnostics

Identify version, build and appropriate Git revision clearly in About.
Keep bounded local exception logs. Let users copy system information
on request and review both before sharing. Never automatically transmit
projects, measurements, reports or telemetry.

### 7.7 — Preparation and publication

- **7.7-A Distribution.** The [first external Alpha](../../windows-alpha.md)
  targets **portable Windows x64 only**, for Windows 10 (1809 or later
  subject to bundled dependency checks) and Windows 11. Verify standalone
  startup without developer tools, platform rules, dependencies, licenses,
  branding and version identity. Defer macOS and Linux packages while
  retaining cross-platform source and CI coverage. Claim support only
  where verified.
- **7.7-B Tester preparation.** Provide concise installation and first-use
  guides, limitations, feedback and issue instructions, release notes,
  licenses and attribution. Use the [German guide](../../windows-alpha-de.md).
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

**7.8-A** prepared Alpha 2 with the new default movement mode and compact
symmetry notice. Preserve saved choices and the existing scientific scope.

Each Alpha tag preserves the corresponding tested pre-release revision.
Keep feature work isolated where appropriate. Base maintenance fixes on
the released code, verify regressions, tag each published fix and carry
relevant fixes forward. Triage in this order.

1. Data loss and incorrect scientific results.
2. Crashes, project corruption and major reliability defects.
3. Reproducible usability and presentation defects.
4. Convenience improvements.
5. New features subject to product review.
