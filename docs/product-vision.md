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
| 7.3-A.1 | [Synchronized axes](product-requirements.md#synchronization), scrolling, zooming, range management and common frequency labels |
| 7.3-A.2 | [Selection and menu consistency](ui-design-guidelines.md#planned-context-menu-consistency), inductor DCR labels, review of curve styles, [Spinorama menu](ui-design-guidelines.md#spinorama-header-in-phase-73-a2) and preferably [delayed curve identification](ui-design-guidelines.md#delayed-curve-identification) |
| 7.3-A.3 | [Component Bypass and Open Circuit](product-requirements.md#component-electrical-states) |
| 7.3-B | Separate Horizontal Sonogram and Vertical Sonogram diagrams |
| 7.3.1 | Group Delay and Excess Group Delay |
| 7.4 | One, two, four or six diagrams, maximization, coordinated layouts and further header simplification |
| 7.5 | [Snapshots, overlays and comparative analysis](product-requirements.md#snapshots-and-comparisons) in Crossover |

Complete the [extended native memory investigation](performance-a.md#resource-observations)
before sonograms. Outstanding cross-platform checks remain open.

The optional [Enclosure workspace](enclosure.md) is a major approved
future package with its own [proposed dependencies](enclosure.md#proposed-dependencies).
It has no phase number or implementation authorization. Keep one project
and one main Crossover workspace.

Other approved work includes the optional local [User Driver Library](product-requirements.md#user-driver-library).
Users manage their own entries. Projects retain independent copies.
Optional [component specifications](product-requirements.md#future-inductor-labels-and-component-specifications)
will support [schematic export and consolidated bills of materials](product-requirements.md#schematic-export--bill-of-materials-bom).
Purchasing information must never silently change electrical parameters.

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
