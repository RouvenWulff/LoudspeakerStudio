# LoudspeakerStudio UI design guidelines

The [product requirements](product-requirements.md) define the intended
workflow. These guidelines distinguish those requirements from the current
visual defaults, which can change after native desktop review.

## Approved product and interaction requirements

- Keep engineering work in one resizable window. Use compact navigation at
  the top, project status at the bottom, the crossover at left and diagrams
  at right. Reserve dialogs for focused decisions. Only offer working actions.
- Prioritize space for the schematic and diagrams. Use restrained separators,
  flat controls and clear typography. Avoid gradients, bevels, oversized cards
  and decorative animations.
- Let users resize the two workspaces and adjust the schematic and properties
  independently. Keep the properties header accessible when collapsed.
  Theme changes preserve the layout, project, active version and modified flag.
- Use English labels and explicit physical units. Keep unknown data distinct
  from measured zero. Never draw sample results to fill an empty diagram.
  Keep the reason for unavailable results accessible.
- Identify versions by UUID. When names repeat, show assigned numbers to
  distinguish them. Keep deletion of the last version unavailable. Confirm
  destructive edits and make cancellation safe.
- Respect platform keyboard conventions and preserve R, L, C and G for future
  placement tools. Keep controls keyboard accessible, with a visible focus
  indicator, meaningful names and tooltips for icon-only actions. Use text or
  shape as well as color to communicate selection and expanded state.

## Current visual defaults

### Color and branding

Start in dark mode. Offer light mode in the header and **View → Theme**.
Theme selection is local to the session. Define colors in
[`ui/appearance.py`](../src/loudspeakerstudio/ui/appearance.py). Use the Qt palette
for standard widgets and scoped styles for workspace controls. Apply the
same colors to custom painting and PyQtGraph.

| Role | Dark | Light |
| --- | --- | --- |
| Application background | `#1C2128` | `#E9EDF1` |
| Schematic and plot background | `#151A20` | `#FFFFFF` |
| Panel header | `#242A32` | `#F0F2F5` |
| Border, separator and pressed button | `#303842` | `#CDD4DC` |
| Major grid | `#343D47` | `#D2D8DF` |
| Minor grid | `#252C34` | `#EDF0F3` |
| Primary text | `#E4E8ED` | `#25313D` |
| Secondary text and axes | `#9DAAB8` | `#647487` |
| Brand color | `#B30505` | `#B30505` |
| Interactive accent and keyboard focus | `#E34B4B` | `#B30505` |
| Accent hover | `#F06464` | `#D10B0B` |
| Header wordmark, “Studio” | `#F06464` | `#B30505` |
| Hover and selection background | `#3A4654` | `#D7E0EA` |
| Disabled control | `#707E8F` | `#8592A0` |
| Schematic dots | `#475463` | `#ADB9C6` |

The LoudspeakerStudio brand color is fixed at RGB (179, 5, 5). Use the
interactive accent for the active workspace underline and focus outlines.
Use the hover accent for splitter handles, the version selector border and
focused buttons under the pointer. Keep neutral button fills and use separate
cues for warnings, errors and destructive actions.

Use the compact LoudspeakerStudio wordmark in the header. In dark mode,
the lighter red keeps “Studio” legible against the application background.
Show the full product name and subtitle, **Loudspeaker Engineering Software**,
in the window title. Use the original
[`assets/logo.png`](../assets/logo.png) for About and the window icon.

In About, show the complete artwork at up to 400 logical pixels wide on a
dark background in both themes. Preserve its proportions and use the artwork
as the only visible heading. Show the installed version, development build
designation when applicable, description and license below it. Use the active
theme for the dialog body, repository link and Close button. Open the external
browser only when the user activates the link. Support Tab, Return and Escape.

### Typography, spacing and controls

Use the platform system font and Qt logical pixels. Allow header height to
grow with font metrics. Keep labels readable at smaller sizes by reducing
label density before reducing font size.

| Role | Treatment |
| --- | --- |
| Wordmark | Bold, two points above the system size |
| Active workspace | Bold with a short accent underline |
| Panel title | Bold, vertically centered, aligned left |
| Controls | Regular system font, primary text |
| Axis labels and units | Regular, secondary text, units aligned right in the header |
| Secondary information | Regular, muted, with a clear background behind text |
| Status bar | Single compact row, primary state and secondary counts |

Use a common header and control height of at least 28 logical pixels. Give
diagram titles and units 10 pixels of outside inset and at least 6 pixels
between them. Separate panels with one-pixel rules. Keep the version row
above the vertical splitter, with 5 pixels of vertical inset, 2 pixels
between controls and 18-pixel line icons in equal square buttons.

Use a flat version selector with a thin border and a visible down chevron.
Retain Qt's popup, arrow-key navigation and selection behavior. Show a
distinct hover fill or border, a stronger pressed state and an accent focus
outline. Keep disabled symbols recognizable. Use the same icon weight and
spacing across both themes. Scope styling to avoid changing native dialogs.

### Splitters and properties

Apply the initial 35% left / 65% right split after the first window layout.
Within the left workspace, allocate 65% of the remaining height to the
schematic and 35% to Component Properties, including its header. Use
6-pixel handles with directional cursors and hover feedback. Respect minimum
sizes during window resizing. Do not reset a user's split on resize.

Click anywhere in the flat properties header, press Space when focused or
use **View → Component Properties**. Show a right chevron when collapsed
and a down chevron when expanded. Release the content space to the schematic,
disable the vertical handle while collapsed and restore the previous proportion
when expanded. **View → Reset Workspace Layout** expands the panel and resets
both proportions. The scroll area currently displays **No component selected**.

### Engineering grids and empty plots

Space schematic dots 20 logical pixels apart. Keep them visible behind future
symbols and wiring, with clear space under the empty-state text.

Use logarithmic frequency coordinates from 20 Hz to 20 kHz initially. Place
major lines at 1, 2 and 5 times each power of ten and minor lines at the other
integer multiples within the viewport. Map each frequency using its base-10
logarithm. Use halfway minor intervals on linear vertical axes. Keep axes
more distinct than grids and leave higher contrast available for future curves.

| Diagram | Initial vertical viewport | Major step |
| --- | --- | --- |
| SPL | 60 to 110 dB SPL | 5 dB |
| Power & DI | No shared ordinate or assumed power reference | None |
| Impedance | 0 to 40 Ω | 5 Ω |
| Acoustic Phase | −180° to +180° | 45° |
| Horizontal Directivity | −180° to +180° | 30° |
| Vertical Directivity | −180° to +180° | 30° |

These are display defaults only. Keep the numerical grid fixed while thinning
tick labels for limited space. Preserve the two-column, three-row order above.
All six plots currently show **No data**. Empty angular axes imply no measured
coverage. Keep project status independent of plot availability.

### Verification

Check both themes, keyboard focus, disabled controls and text contrast at
normal and minimum sizes. Exercise both handles, collapse and restore, and
switch themes after resizing. Check physical displays and scaling separately
on macOS, Windows and Linux. Offscreen tests cover behavior but cannot
establish native appearance, OS menu behavior or display scaling.

## Future capabilities

Component editing, scrollable property fields, schematic interaction, data
import, simulation and diagram configuration are outside the current shell.
Future fields may include reference, type, nominal value, DCR or ESR, tolerance
and adjustment mode. Add them only with functional model-backed editing.
Keep native plot interaction disabled until the approved viewport behavior
is implemented. No workspace preferences or projects are persisted yet.
