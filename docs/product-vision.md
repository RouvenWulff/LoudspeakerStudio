# Product vision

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

Portable projects contain their own measurement data. A measured-data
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
| 7.5 | [Snapshots, overlays and comparative analysis](product-requirements.md#snapshots-and-comparisons) in Crossover |

The [memory and performance review and movement preference](pre-sonogram-review.md)
passed automated validation and a native smoke test on Apple Silicon.
The extended native review and cross-platform checks remain open.
The [two stepping modes](product-requirements.md#interactive-numeric-input-fields)
also apply to future Enclosure inputs. Clickable titles provide type
selection in each position. Reconsider diagram drag and drop only in response to external
Alpha feedback. It is outside Phase 7.4 and the initial Alpha requirements.
The [per-instance Phase Source](product-requirements.md#future-driver-phase-source)
is approved future work without a scheduled phase. It will require
a timing and alignment study before changing coherent sums.
The owner explicitly approved [scientific curve Palette A](product-requirements.md#scientific-curve-palette-a).
[Minimum-phase and excess analysis](group-delay.md#boundary-experiments)
remain separate research work without an initial external Alpha dependency.
[Temporary Bypass and Open Circuit](product-requirements.md#component-electrical-states)
and [inductor DCR labels](product-requirements.md#future-inductor-labels-and-component-specifications)
remain future work.

The [standalone external Alpha](#standalone-external-alpha) precedes
major Enclosure implementation.

The optional [Enclosure workspace](enclosure.md) is a major approved
future package with its own [proposed dependencies](enclosure.md#proposed-dependencies).
It has no phase number or implementation authorization. Keep one project
and one main Crossover workspace.

Other approved work includes the optional local [User Driver Library](product-requirements.md#user-driver-library).
Users manage their own entries. Projects retain independent copies.
Optional [component specifications](product-requirements.md#future-inductor-labels-and-component-specifications)
will support [schematic export and consolidated bills of materials](product-requirements.md#schematic-export--bill-of-materials-bom).
Purchasing information must never silently change electrical parameters.

## Standalone external Alpha

Plan standalone application packages for supported macOS architectures
(Intel and Apple Silicon), Windows and Linux. Verify installation and
operation on each platform before claiming support. External testers
should be able to run the application without a development environment.
Use real crossover projects for usability feedback and the independently
tracked [Phase 4.4 comparisons](simulation-workspace.md#phase-44--deferred-validation).
Keep external testing distinct from scientific acceptance.

Diagnostic reports must be voluntary and user-controlled. Let users
inspect the content and decide whether to share a report. Preserve
offline operation, avoid automatic uploads and exclude private project
or measurement content without explicit consent. Packaging, distribution
and report generation remain future work.

## Deferred areas and research

Baffle diffraction, geometric propagation and their eventual organization
remain open. Cabinet placement alone does not establish acoustic delays.
Keep [Phase 4.4](simulation-workspace.md#phase-44--deferred-validation)
independent of interface development. It includes numerical comparison
of AAEA with VituixCAD under separate reductions in angular resolution
and coverage. Preserve the [scientific evidence and limits](spinorama.md#evidence-and-limits)
and [rear-energy research](rear-energy.md#limits-and-further-validation).

## Decisions requiring further approval

Possible additional estimation methods, automatic component models and
additional workspaces need separate evidence and product approval. A dedicated
Analysis workspace is unnecessary for the approved comparison workflow.
The [product requirements](product-requirements.md) retain detailed
acceptance criteria and other approved and deferred work.
