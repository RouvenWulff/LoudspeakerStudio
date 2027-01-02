# Graphics and purchasing lists

Both File menu commands open a preview. Change settings on the left,
use **Expand Preview** to hide them temporarily and **Reset** for defaults.
**Export…** opens the system file picker with a suggested name. Choose
the format in the preview first. The application adds a missing extension,
rejects other extensions and asks before replacement. It checks the
destination again before writing through a temporary file in the same
directory. Symlinks, project paths and existing ZIP archives are refused.
Keep exported files private when they contain confidential measurements,
names or designs.

Right-click a chart and select **Export Graphics…** to start with that
diagram. The same dialog handles measurement plots in Drivers and Driver
Library, Enclosure graphs, brace details and Crossover. For measurements
and Enclosure, the selected chart or brace is the source. File still
offers the full Crossover export choices. In the schematic context menu
choose **Export Graphics…** for the drawing or **Export Bill of Materials…**
for the active version. Finish placing components before using this menu.
PNG and vector PDF share the preview settings. Graphics start with PNG
and purchasing lists with PDF. Your last format takes precedence.

## Horizontal direction evidence

Horizontal Directivity and Sonogram graphics use the same published
[driver symmetry](../science/live-spatial.md#driver-symmetry) and comparison state
as the workspace. Check the visible direction selection when exporting
both signs. Original driver inventory plots remain measurement-only.
No export option can grant missing spatial coverage.

## Remembered settings

Each dialog remembers valid choices locally, including changes confirmed
before Cancel, Escape or closing the window. Cancelling writes no output.
Reset clears only that dialog's preferences, including its directory.
Switching formats retains the other format's choices. Layout resets,
theme changes and project switches leave both sets intact.

| Scope | Remembered choices and initial values |
| --- | --- |
| Graphics content | Crossover Schematic, SPL for Single Diagram, grid off, values on |
| Graphics output | PNG, 1200 px, A4 landscape, Light, transparency off |
| Aspect Ratio | Automatic for Crossover Schematic and Current Diagram Layout, 3:2 for Single Diagram |
| Graphics labels | Project name, version and branding on |
| Graphics curves | Include Legend on, Automatic, single-system labels off, comparisons and reference on where compatible |
| Impedance | Minimum and maximum on |
| Purchasing | Two speakers, Grouped, Component Type, drivers and inactive parts excluded |
| Purchasing PDF | PDF, A4 portrait, checkboxes on, branding on |
| Purchasing columns | Designations, DCR, ESR and tolerance on |
| Purchasing CSV | Regional decimal mark, semicolon with decimal comma or comma with decimal point |

Both dialogs start with branding enabled. Each honors its own previously
stored choice, including an explicit or legacy off value. Reset restores
branding in that dialog. CSV always excludes branding.

Each dialog starts on the active version. A fresh filename follows the
current project, version, content and format. The file picker remembers
only the directory of the last successful write in that dialog. A missing
or inaccessible directory falls back to the file picker's default.
Export preferences never store project identifiers, specific drivers,
comparison or reference identities, plot slots, filenames, preview images
or calculated data. They do not affect project history or recovery.

## Export Graphics

- **Crossover Schematic** fits the entire selected version, including
  disconnected symbols, open terminals, wire bends, grounds and electrical
  states. The output follows the permanent labels, including their usual
  length limits. Hide component values to keep just the designations.
  The optional dot grid is omitted when dots would be less than three
  drawing units apart on the 1200-unit composition. Zoom, pan, selection
  and unfinished gestures do not enter the drawing.
- **Single Diagram** offers SPL, Tolerance Analysis, Acoustic Phase,
  Impedance, Group Delay,
  Spinorama, Horizontal and Vertical Directivity, and Horizontal and
  Vertical Sonograms in every layout. Visible plots keep their ranges
  and selections. Only duplicates carry positions such as Top or Bottom
  Right, based on the actual arrangement. Reopening restores the type
  and uses the first visible match in reading order.
- A hidden type uses its most recently hidden presentation in this
  session. Otherwise the first saved configuration of that type in
  position order wins, followed by its assigned position or the type
  defaults. Normal axis linking and scientific availability still apply.
- **Current Diagram Layout** uses the visible slots and splitter proportions
  of the current [arrangement](diagram-layouts.md). A maximized diagram
  occupies the output by itself. A panel without data reports its status.
  An entirely empty result or a pending publication cannot be exported.

Choose any existing version, including one outside Compare. The export
uses that version's circuitry, driver assignments and measurements
without activating it. A selected comparison is omitted from its own
overlays. The [temporary reference](crossover-comparison.md#one-temporary-reference)
belongs to the active version. Other versions exclude it and use Current
sonograms. Wait for the selected preview before exporting. Missing inputs
leave the type selectable with a diagnostic. A comparison curve alone
cannot replace missing primary data. Check partial layouts for
unavailable plots.

[Component tolerances](component-tolerances.md) appear in PNG and PDF.
For SPL, check the selected component limits, Monte Carlo display and
Estimated Worst Case shading before exporting. The dialog waits for
final results. A Monte Carlo preview cannot be exported.

For a visible Tolerance Analysis diagram, the export follows the
permanent highlight, including the fill and the peak within the current
view. Hovering has no effect on the output. Click empty plot space before
exporting to give all visible curves equal emphasis. The schematic
selection and its SPL comparison remain in place.

Curve samples, phase gaps, projected DI, units, axes and selections come
from the individual plots. Grid labels adapt to output size. Control
comparison versions and the reference separately. A sonogram in Reference
or Difference mode requires the reference.

### Export legends

**Include Legend** controls line plots independently of the workspace.
An automatically hidden or compact [live legend](crossover-comparison.md#integrated-legends)
can still export complete individual curve labels.
Directivity uses signed angles such as 0°, +15° and −22.5° with owners
and source qualifiers where applicable. The title identifies the plane.
With **Legend Position → Automatic**, a lone current System impedance or
SPL Sum needs no key. **Label Single System Curves** restores it. A lone
driver, version, reference, angle or Spinorama quantity keeps its identity.
Sonograms always keep their color scale, including Difference mode.
Data Tips, cursor and editing controls are excluded.

Automatic tries top left, top right, bottom left, bottom right, then
the midpoints of the top, bottom, left and right edges, then the center.
Each candidate tries one column first and adds columns as needed.
The first full-size fit clear of visible line segments and markers wins.
Each plot has its own check at final output geometry. The preview and
export share the placement. Editing never moves a live legend.

If none fits, the legend wraps below the axis labels. Select **Outside —
Below Diagram** to request this directly. Automatic PNG adds space to
that row without changing width. Fixed and Custom PNG and all PDF modes
fit the legend within the graphic. They try extra columns where this
allows larger labels. Selecting an
inside corner explicitly shows the key there even if it covers data.
A forced corner or crowded PDF may require smaller type. For many long
labels prefer one plot or a larger sheet.

### Impedance annotations

**Show Impedance Minimum** and **Show Impedance Maximum** both start
enabled for PNG and PDF. Each keeps its own saved choice across restarts.
Graphics **Reset** enables both. The controls are independent of the
[shared on-screen switch](simulation-workspace.md#inspecting-a-curve)
and legend visibility. Each plot uses only its primary version's input
impedance magnitude |Z(f)|. Comparisons and the reference add no extrema.

Use the first finite supported sample attaining each extreme in the
inclusive plotted frequency interval. No interpolation or peak refinement
is added. An extreme outside the vertical range is omitted. No other
sample replaces it. Equal extrema share one marker. Indistinguishable
rounded readouts are combined. Labels use the existing regional Ω and Hz
formatting. Their displayed decimals imply no additional resolution.
Placement considers nearby lines, markers and other labels. Automatic
legends reserve the callout areas. A forced corner may cover data.
A label can be omitted if no complete box fits.

### Appearance and output size

Choose Light (initial), Dark or Current without changing the app.
Current follows the application theme. Project name and version remain
centered over the entire output width. The optional upper-right credit is
on by default. Long titles move to their own centered line when needed.
The optional wordmark uses the app's bold face, foreground for
Loudspeaker and brand red for Studio (#B30505 on light output and
white purchasing sheets, #F06464 on dark output).
A transparent PNG uses the selected ink colors. The checkerboard is
preview-only. Place the graphic on a matching light or dark background.

Choose **800, 1024, 1200, 1280, 1600, 1920, 2560, 3840 or 4800 px**,
or type any whole width from **400 through 8192 px** in the same field.
Return or leaving the field confirms it. Previous widths such as 2400
and 3600 remain valid. The default is 1200 px.

### Aspect ratio

Each content type remembers its **Aspect Ratio** independently across
projects and versions. The choice applies to both formats. Automatic
uses the content proportions plus margins, header and any outside
legend rows for PNG and the printable area for PDF. Single Diagram
starts at 3:2. Drawing and layout start at Automatic.

The ratio includes all titles, margins, branding and legends. PNG height
rounds to the nearest pixel with halves rounded up.

| Width | 1:1 | 4:3 | 3:2 | 16:10 | 16:9 | 2:1 | 21:9 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1200 px | 1200 | 900 | 800 | 750 | 675 | 600 | 514 |

With **Custom**, enter independent whole pixel dimensions for PNG. For
PDF, enter a proportion such as **4:5** using positive whole numbers.
Each content type remembers its custom PNG pair and PDF proportion
separately. Return confirms the entry. Incomplete or invalid sizes
disable Export and retain the previous preview.

Fixed and custom output reflows the plots, ticks, annotations and keys
within the selected shape. The layout follows the live splitter
proportions. The schematic fits uniformly. Extra space stays empty.
PDF centers the graphic on the printable area of the chosen sheet and
orientation. A portrait sheet can contain a landscape graphic.

Very shallow graphics (wider than 6:1), PDF proportions taller than
1:4 and shapes leaving too little room for the header or diagram labels
are rejected. Crowded layouts and long forced legends may need a larger
width, a different proportion or a separate diagram.

The preview fits inside 1280 × 1000 pixels. The final PNG is limited to
60 million pixels and 24,000 pixels in height. At the pixel limit the
four-channel image alone takes about 229 MiB. Encoding and output copies
need additional memory, including for transparent PNGs. An oversized
request is rejected before full allocation. Reduce width or select one
diagram. The application never silently reduces an accepted width.

PDF uses A4 landscape initially, with A3, US Letter and portrait available.
The graphics preview shows the printable area. Symbols, lines, text, axes
and legends use drawing primitives. Sonograms embed the existing adaptive
raster, at most 1919 × 1081 samples over the entire field even when zoomed.
A bounded preview can differ in pixel detail from the file. The raster
preserves the selected palette, normalization, missing regions and enabled
isobars. More pixels add no measurement coverage or frequency information.

## Export Bill of Materials

Choose the version and the number of loudspeakers (1–999999, initially 2).
Each physical R, L or C placement counts once per loudspeaker. Drivers
are optional. Sources, grounds, wires and junctions never count.
Disconnected physical parts count. Check them in the schematic before
ordering. Bypassed and Open Circuit placements are excluded initially.
**Include Bypassed and Open Components** adds them at their physical
values. Their state follows the designations or the component description
when designations are hidden. Neither format has State or Disconnected
columns.

**Individual** keeps one row per placement. **Grouped** compares exact
stored values in SI units, component type, state, tolerance, DCR and ESR.
Coil type and wire diameter also affect grouping. Tabular exports include
Coil type and Wire (mm) when specified. PDF adds both to Component.
The model rounds new DCR estimates once to 0.01 Ω. Print, tabular
data and grouping use the same stored resistance, including all digits
of manual values. Confirm the selected winding
before ordering. A linked resistance without a value reads **Missing**.
Blank means unspecified. An explicit zero remains distinct. Hiding columns
does not change grouping. Separate project drivers remain distinct, even
with the same display name. Unassigned drivers stay individual. Future
specifications such as part ratings are unavailable. Check them separately.
Sort by type, natural designation or nominal value within type. The total
on a line equals its placements per loudspeaker times loudspeaker count.
For example, R1 and R3 at identical 10 Ω specifications yield four for
a pair. The header summarizes loudspeaker and component totals with
an exclusion note only when needed.

PDF starts on **A4 Portrait**. Choose Landscape or US Letter as needed.
Reset restores A4 portrait independently of graphics preferences.
Changing orientation reflows rows and page breaks. Use the page control
and Expand Preview to check repeated headers and numbered pages. Both
views render the PDF on opaque white paper, even in a dark dialog.

The order is optional purchasing checkbox, Designation, Component, Value,
DCR, ESR, Tolerance, Qty. per loudspeaker and Total to buy. Type sorting
separates categories. Printed values use schematic engineering prefixes
such as 680 µH and 2.7 mH with the stored precision. Losses and tolerances
carry their units, for example 0.23 Ω and 20 %. Empty optional columns
disappear only from the current printout. Explicit zero counts as data.
Column preferences and grouping remain intact.

CSV is UTF-8 with separate numeric and unit
columns. Choose semicolon, comma or tab and decimal comma or point.
German regional settings initially use semicolon and decimal comma.
Fields with separators, quotes or line breaks use CSV quoting. A leading
apostrophe protects formula-like text in spreadsheets. Numeric fields
remain numeric. Check the preview and select the matching separator and
decimal convention during import. CSV covers purchasing only. Numerical
simulation export remains deferred.
