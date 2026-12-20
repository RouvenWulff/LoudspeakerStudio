# Interface decisions

- **Implemented.** Preserve the [visual language](../ui-design-guidelines.md),
  [light and dark appearance](../appearance.md) and high-DPI scaling.
  The approved [Variant 03](../../assets/icons/) identifies the application.
  Keep the existing wordmark for headers and export branding. Windows shell
  rendering requires [native review](../ersttest-de.md).
- **Implemented in component properties.** [NumericEdit](../ui-design-guidelines.md#interactive-numeric-input-fields)
  combines precise entry with regular and Shift-coarse steps. Retain focus
  rules to avoid unintended wheel edits. Future cabinet fields have
  [parameter-specific increments](../enclosure.md#interactive-numeric-input-fields).
- **Implemented.** Preserve [schematic gestures and zoom anchors](../schematic-editor.md#zoom-and-navigation)
  and restore logical views across versions. Keep [diagram layouts](../diagram-layouts.md)
  distinct from [curve inspection](../simulation-workspace.md#inspecting-a-curve)
  so rearranging panels preserves display choices.
- **Implemented.** Keep [version comparison and one temporary reference](../crossover-comparison.md)
  available for comparison during edits. Preserve local [export preferences](../export.md#impedance-annotations).
  On screen one switch controls both impedance extrema. Export retains
  separate choices. All start enabled.
- **Implemented in Alpha 2.** [Movement](../schematic-editor.md) defaults
  to Disconnect on move. Preserve both saved choices and keep temporary
  Alt/Option inversion local to the drag. The [automatic symmetry notice](../measurement-import.md#horizontal-symmetry)
  uses neutral secondary text to distinguish an assumption from an error.
  Keep the explanation in its tooltip and accessible description.
- **Approved concept.** [Enclosure V3](../design-studies/enclosure/README.md)
  pairs direct manipulation with numeric entry and linked views. Final
  internal labels and navigation require review before implementation.
