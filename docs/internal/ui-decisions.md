# Interface decisions

- **Phase 8.1.4.** Place both driver list toolbars in the column headers.
  Align shared actions and measurement controls. Keep the table columns
  stable when the file list or the separate details area needs to scroll.
- **Phase 8.1.3.** Share column widths and measurement plot heights across
  Drivers tabs.
  Filter the list independently of the displayed entry. Keep Measurement
  Details open and show per-driver provenance below plots only in Compare.
- **Phase 8.1.2.** Keep the [Drivers sub-tabs](ui-design-guidelines.md#driver-library).
  The Library now shares the three-column structure of Project Drivers.
  Stack the editors at narrow widths. Compare spans both detail columns.
  Confirm direct Discard and keep the drawing geometry independent of edits.
  V6 remains a reference for grouping. Use the nine approved SVGs as
  photograph fallbacks, a compact dimensional drawing, two simultaneous
  measurement plots, searchable comparison and explicit PDF and URL actions.
  Prefer Save As in the project compatibility dialog.

- **Implemented.** Preserve the [visual language](ui-design-guidelines.md),
  [light and dark appearance](../user-guide/appearance.md) and high-DPI scaling.
  The approved [Variant 03](../../assets/icons/) identifies the application.
  Keep the existing wordmark for headers and export branding. Use the [Alpha 1 checklist](history/ersttest-de.md)
  as historical context for shell rendering checks.
- **Implemented in component properties.** [NumericEdit](ui-design-guidelines.md#interactive-numeric-input-fields)
  combines precise entry with regular and Shift-coarse steps. Retain focus
  rules to avoid unintended wheel edits. Future cabinet fields have
  [parameter-specific increments](enclosure.md#interactive-numeric-input-fields).
- **Implemented.** Preserve [schematic gestures and zoom anchors](../user-guide/schematic-editor.md#zoom-and-navigation)
  and restore logical views across versions. Keep [diagram layouts](../user-guide/diagram-layouts.md)
  distinct from [curve inspection](../user-guide/simulation-workspace.md#inspecting-a-curve)
  so rearranging panels preserves display choices.
- **Implemented.** Keep [version comparison and one temporary reference](../user-guide/crossover-comparison.md)
  available for comparison during edits. Preserve local [export preferences](../user-guide/export.md#impedance-annotations).
  On screen one switch controls both impedance extrema. Export retains
  separate choices. All start enabled.
- **Implemented in Alpha 2.** [Movement](../user-guide/schematic-editor.md) defaults
  to Disconnect on move. Preserve both saved choices and keep temporary
  Alt/Option inversion local to the drag. The [automatic symmetry notice](../user-guide/measurement-import.md#horizontal-symmetry)
  uses neutral secondary text to distinguish an assumption from an error.
  Keep the explanation in its tooltip and accessible description.
- **Implemented for 8.2.5.** The V4 interaction study supersedes the
  [V3 concept](../design-studies/enclosure/README.md) for the native
  [workspace](ui-design-guidelines.md#enclosure-workspace). Keep the
  study's illustrative placements, curves and loss controls out of production.
- **Implemented in Alpha 4.** Preserve compatible plot content during
  passive edits. Only the progress indicator waits 500 ms after the last
  edit. Retire invalid data immediately. See [paint evidence](history/releases.md).
- **Approved for 8.4.1–8.4.2.** Link a variant and chamber from Crossover. Keep
  geometry in Enclosure and synchronize the two transition boundaries
  with driver properties as specified in the [interaction design](ui-design-guidelines.md#low-frequency-transition-controls).
