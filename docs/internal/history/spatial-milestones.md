# Spatial milestones

## Approved roadmap

This section records the spatial analysis milestones and their scientific
constraints. The [product roadmap](../roadmap.md) governs sequencing.

1. **7.1.1** implements the [spatial primitives](../../science/spinorama.md#from-drivers-to-directions).
2. **7.1.2** implements the seven independent Spinorama calculations.
3. **7.1.3-A** implements supported angular interpolation. **7.1.3-B**
   is complete and approved for independent horizontal and vertical
   symmetry. **7.1.3-C.1** investigated incomplete rear coverage.
   **7.1.3-C.2** is complete and approved with a [separate subset average and optional E90](../../science/rear-energy.md).
   **7.1.3-D – Result Quality and Provenance** is complete and approved.
   The [quality report](../../science/result-quality.md) identifies the actual support
   of each curve.
   Together these phases must support practical 0°, 15°, 30°, 45°, 60°, 75°, 90°
   measurements without demanding a complete standard set for useful
   analysis. Support arbitrary signed regular and irregular sweeps in both
   planes. Default internal resolution is 5°. Evaluate prescribed positions
   with the original 10° procedure and weights. Preserve exact measurements.
   Validate angular interpolation of amplitude and phase, including wrapped
   phase, artificial cancellation and effects on coherent driver summation.
   Reuse this work for sonograms.
4. **7.1.4-A** is complete and approved for [live spatial requests](../../science/live-spatial.md).
   **7.1.4-B** persists system assumptions locally across all designs.
   **7.1.4-C** adds [background calculation](../../science/live-spatial.md#desktop-analysis)
   and separate Directivity filters. Compare the [angular methods on measured data](../../science/live-spatial.md#evidence-required-before-adding-interpolation-controls)
   before considering further controls. The conservative system interpolation
   policy remains the desktop default.
5. **7.2** displays the seven regular results independently, two eligible
   E90 estimates and selectable AAEA in [Spinorama](../../user-guide/simulation-workspace.md#spatial-analysis).
   **7.2.1** shows supported AAEA by default, keeps an independent internal
   DI scale and clarifies coverage and display controls. The owner approved
   the combined desktop implementation after native visual inspection.
   **7.2.2-A** evaluated incomplete measurements. **7.2.2-B** adds
   [restricted metrics](../../science/spinorama.md#practical-spinorama-with-incomplete-angular-coverage).
   **7.3-A** enables [independent diagram selection](../../user-guide/simulation-workspace.md#workspace-layout)
   in all six positions. Performance Optimization A.1 revises
   [index presentation](../../user-guide/simulation-workspace.md#spinorama-index-display)
   and AAEA styling without changing the scientific definitions.
   Future [Low Frequency Extension](../enclosure.md#signal-path-and-validation)
   must preserve coverage, provenance and E90 limits. A simulated on-axis
   extension alone supplies no angular evidence.
   In the [approved sequence](alpha-plan.md#approved-sequence),
   **7.3-B** added separate Horizontal Sonogram and Vertical Sonogram
   diagrams. The owner [accepted the presentation](../../science/sonograms.md#native-acceptance)
   on Apple Silicon. **7.3.1** adds selectable
   [conventional Group Delay](../../science/spinorama.md#delay-validation).
6. **7.4-B** consolidates the [diagram headers](../../user-guide/diagram-headers.md).
   **7.4-C** provides [eight layouts and maximization](../../user-guide/diagram-layouts.md).
   **7.4-D** adds splitters and persistence. **7.4-E** adds
   [adaptive rendering](../../development/adaptive-sonograms.md). Retain the 7.3-A.1
   [common logarithmic frequency axes](../product-requirements.md#frequency-axes-in-phase-73-a1)
   and [independent SPL and frequency synchronization](../product-requirements.md#synchronization).
   Carry angular provenance through the diagram phases. Retain the Curves
   selector and sign filters and coordinate [context menu grouping](../ui-design-guidelines.md#planned-context-menu-consistency)
   across diagrams and schematic editing starting in 7.3-A.2.
   Coordinate label density across equivalent frequency ranges using
   the narrowest applicable visible plot area.
   Replace redundant success messages with [contextual diagnostics](../product-requirements.md#simulation-diagnostics-in-phase-74).

Phase 7.5-B delivered [graphics export and bills of materials](../../user-guide/export.md).
See the [product roadmap and backlog](../roadmap.md) for scheduling,
including future [schematic annotations and specifications](../product-requirements.md#future-inductor-labels-and-component-specifications).
