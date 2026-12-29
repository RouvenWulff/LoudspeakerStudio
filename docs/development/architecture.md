# LoudspeakerStudio architecture

The packages under [`src/loudspeakerstudio/`](../../src/loudspeakerstudio/) establish the
dependency boundaries for LoudspeakerStudio.
Keep package imports free of startup work such as creating a Qt application,
opening a database or loading a project.

The [product requirements](../internal/product-requirements.md) define the initial
measurement-based workflow. Keep the boundaries below as workspaces are
added. Avoid abstractions or placeholder implementations for deferred features.

## Responsibilities and dependency direction

The last column lists the default imports between LoudspeakerStudio packages.
Read each row from left to right. Each name is relative to `loudspeakerstudio`.

| Package | Responsibility | Allowed internal imports |
| --- | --- | --- |
| `ui` | Handle user input and display results with PySide6 and PyQtGraph. | `application`, `models` |
| `application` | Manage project state and coordinate loading, calculation and saving. | `models`, `simulation`, `persistence`, `io` |
| `simulation` | Compute numerical and electroacoustic results with NumPy and SciPy. | `models` |
| `persistence` | Store and retrieve native projects and local user libraries. | `models` |
| `io` | Validate and convert external measurement and exchange formats. | `models` |
| `models` | Define platform-independent data, physical quantities and their constraints. | None |

Keep shared domain data in `models` so results can travel back to callers
without reverse imports. Keep Qt types, database records and file formats out
of these models. The application coordinates operations that span packages.

### Checked boundaries and adapters

[The architecture checks](../../tests/test_architecture.py) inspect package
imports, including relative imports, local imports and type guards. Keep Qt,
PyQtGraph and Shiboken out of the five non-UI packages. Extend the checks
alongside any new package. They inspect Python import statements, so they
cannot prove the direction of arbitrary dynamic calls.

- The UI can use the root diagnostics module and public simulation or storage
  types for static checking. Use `TYPE_CHECKING` for annotation-only dependencies.
  The test's `DISPLAY` table lists each approved **runtime** exception by
  importing view and public symbol. Review additions individually.
- Views can interpret published directions, quality codes, labels and options.
  The sonogram adapter can form a difference view and the mode plot can display
  the existing envelope. Measurement mirroring uses the shared directional
  convention. These exceptions do not grant access to new solver entry points.
- Library views use the public library and datasheet APIs to present records,
  coordinate transactions and handle conflicts, progress and cancellation.
  Project file actions can ask for schema compatibility before confirmation.
  Archive encoding, size limits and private storage helpers stay in persistence.
- `models.driver_parameters` owns the shared small-signal parameter resolver.
  The simulation import path re-exports the same objects and cache. No model
  loads a solver. `application.chamber_modes` prepares independent cabinet and
  duct bands and keeps partial results on a domain error. `MassRequest` in
  `application.enclosure_response` owns proposal eligibility and computation.
  The views own the selection, presentation and timing of those requests.
  Follow this boundary for future geometry and acoustic studies.
- `ui.modal_views` defines the export host protocol without importing a
  workspace or dialog. A context action resolves the nearest host of its
  source widget when triggered. This keeps menus correct across reparenting
  and multiple open windows. File actions use the same host methods.
  File > Export Graphics opens the full crossover options without a specific
  source view. Only the owning shell opens each dialog with its project
  and export preferences.

### Desktop entry point and project session

With the editable development installation, running
`.venv/bin/python -m loudspeakerstudio` from the repository root on macOS or
Linux calls `loudspeakerstudio.__main__.main`. Only the entry point creates
a `QApplication`
when needed, sets the Fusion style and opens `ui.main_window.MainWindow`.
Importing modules starts no event loop. The original logo is located relative
to the UI module in the source checkout, independently of the working directory.

`application.session.ProjectSession` holds the single current `Project` and
a modified flag. It delegates edits to the immutable model and adopts a new
state only after successful validation. Selecting an existing version
updates the active UUID and notifies the view without touching the modified
flag. Explicit saves still record that UUID. Changes to the version list, properties
and schematic content use the content edit path. Successful
save, load and New Project clear the flag.
The session also owns the associated path and `WorkspaceSimulation`.
Actual declaration or confirmation changes notify the session. Display
choices and calculation caches stay outside persisted state. Theme, layout and dialog cancellation leave it unchanged.

The session calls `on_change` once for a successful version command. The shell
refreshes labels, counts, diagrams and actions there. Driver selection and
local change signals do not initiate a second global refresh. On a cancelled
reference prompt only the tentative version choice needs restoring. Version
selection uses UUIDs, with assigned numbers displayed alongside names if
names repeat. The UI confirms version deletion separately and defaults to
Cancel when asking about unsaved changes. `ui.project_actions` coordinates
native file dialogs, editor completion and the shared Save, Don’t Save or
Cancel decision. Open and Open Recent validate a candidate before asking
for replacement. If a nested Save overwrote that candidate, reload it
before adoption. Replacing the project also replaces its reference model,
even for files with the same project UUID. Refresh the workspaces and
compute results against the new inputs. Saving alone reuses cached results.
The last project directory and recent paths use QSettings alongside the
independent Show Min/Max preference.

### Workspace navigation and driver editing

The main window keeps Drivers, Enclosure and Crossover mounted in a stack. They share
one `ProjectSession`. The current workspace, selected driver UUID, measurement
tab and splitter positions belong to the UI. **View → Reset Workspace Layout**
affects only the visible workspace. `ui.workspace_sizes.SplitPreference`
records pane sizes as relative weights in QSettings on manual movement.
A valid stored split overrides the initial allocation. Apply it to the
usable span after removing handle widths. Reapply on show and resize,
leaving Qt to enforce the current minima. Only handle movement and explicit
reset write or remove these preferences. This covers Crossover width, all
three Drivers columns and the Measurements plot/inventory split. The
expanded properties height remains a separate logical-pixel preference.

Simulation uses a driver-led picker, a parameter scroll area and the
existing native plots. The initial weights are 20/25/55. A stored split
wins. The drawing pane belongs to construction and resonance views.
`ui.simulation_picker` reuses ProjectPicker and DriverLibrary. No
provisional variant enters project storage or history on opening.
[Study operations](../../src/loudspeakerstudio/application/studies.py)
stage a complete project change. The session checks the original project
and adopts it once. Standard tuning runs on adoption.

`models.proposals` shares the inverse volume budget and the forward port
and balance logic. The native `CabinetProposals` comparison owns no project
geometry. Adoption revalidates the preview before one history edit.
Duplication
renews variant, volume and instance identities while retaining project
driver UUIDs. Legacy cabinet copy suggestions can still use the local
`librarySources` mapping. Simulation requires portable record and generation
identity for library writes. The picker reads the saved record for editing,
warns on divergent revisions and checks the generation and revision again
inside the SQLite save. The edit preflights project constraints, then
merges edited fields into the matching open project copies. Untouched
measurements and specification fields survive. The database and project
history are independent. Undo, discarding a project or a crash after a
library write cannot roll back that external transaction. Opening a
project never refreshes it from the database.

The shared inspection overlay paints published cutoff samples and limit
labels without adding plot rows. Changes to `enclosure/markers` update only
the overlay. The legend and graphics renderer use the same curve pen
definitions. The export dialog still selects Crossover content.

Under `workspace/`, keep `simulationColumns`, `cabinetColumns` and
`analysisColumns` separate from Drivers. Each page has a `SimulationPlots`
instance and uses the main `LayoutPicker`. Layout, grid proportions,
per-principle quantities and axis ranges use `enclosure/simulation/`,
`enclosure/cabinet/` and `enclosure/analysis/`. Visible inspection
objects share a frequency group. The [enclosure adapter](../../src/loudspeakerstudio/application/enclosure_response.py)
takes the effective net volume and validated wiring. Immutable motor
parameters, a drive and optionally a resolved parallel duct load reach
the Qt-free solver. Bounded caches separate
resolution and coil selection from geometry, unit transfer and voltage.
Each active page publishes the current arrays into reusable ResultDiagram
layers. Invalid requests clear data synchronously. [Bass Reflex](../science/bass-reflex.md)
adds complex flows before conversion to level. TraceMenu filters the
published contributions locally. [Closed Box alignment](../science/closed-box.md#target-qtc)
updates dependent inputs in the originating edit. Preview resolution
does not edit project history.

[Starting recommendations and vent fits](../science/enclosure-alignment.md)
use the same T/S resolution, blocked coil, cavity terms and geometry.
The bounded fit cache holds intrinsic motor, coil and loss inputs. The
session applies the first choice and linked edits together. Display
preferences are local. Simulation defaults to a full-width response
above impedance and cone excursion. The optional series element enters
the drive once at the array terminals, outside the alignment search.

The Qt-independent rectangular model in `models.cabinet` supplies the
projection and `models.volume` balance. In `ui.cabinet_drawing`,
`CabinetDrawings` allocates a single scale in logical pixels per metre
to the two elevations and the section. The shared `projection` maps
outer and clear dimensions to each local rectangle, reversing the near
side for the rear elevation. Individual views fit their own rectangle.
Labels and double-click targets use the same painter transform.
See [construction considerations](../internal/enclosure.md#interactive-construction-after-alpha-7).

The UI previews a draft before
committing it once, using NumericEdit and the shared gesture history.
Drawing orientation and external versus internal entry are display options.
The volume definition is project data. `models.volume.effective_volume`
resolves one chamber in cubic metres. Manual resolution bypasses cabinet
geometry entirely. First entry can copy a valid dimensional result.
Known displacements contribute independently. Missing values contribute
zero without changing their provenance. A result is usable when `valid` is true. `complete`
means no missing information, even for an impossible geometry. Structured
issues identify missing and invalid inputs independently.
`models.ports` solves geometry and the coupled target equation with
the volume before port subtraction. `models.volume.resolve_port` selects
that dimensional solution or direct air volume. `models.tuning` resolves
passive radiator modes and adopts valid tuning results. These [estimates](../science/enclosure-tuning.md)
are independent of the Crossover response pipeline. `ui.tuning` reuses
numeric draft gestures and rebuilds fields only on structural changes.
The passive model resolves one shared trim and one quantity per chamber.
`application.enclosure_response` checks volume and converts placements to
one immutable load. The Qt-independent [pressure solver](../science/passive-radiator.md)
returns one per-unit motion and the combined radiator pressure. The
existing chart layer handles both excursion views. Legacy mixed groups
are preserved for explicit repair. A first proposal is read-only until
selected. Port length and combined port displacement are outputs of the port
resolver. They have no commit path. `ui.enclosure_form` formats litres
for display only. Focused inputs keep their round-trip digits, and Quick
Entry validates its original draft even when showing a rounded value.
`models.enclosure_inputs` inventories active instance data without deriving
T/S values or deciding whether a solver can run. `ChamberInputs.wiring`
exposes active count, series length, parallel count, optional nominal
ohms and state. A single driver is implicitly 1S × 1P. Empty, mixed or
incompatible populations and unselected multi-driver wiring yield no
combined rating. The chamber's
[immutable data](project-format.md#schema-7) belongs to Project. The UI
uses ordinary project history for content and selection-only navigation
for active UUIDs. Library transfer creates a project copy and its first
assignment in a single undo step. The existing library remains under Drivers.
On a direct visit to Enclosure, Crossover can retain settled results while
demand is inactive. Reuse requires unchanged scientific inputs, comparison
state and plot bindings. Pending work still uses normal invalidation.

`DriverColumns` uses the existing `workspace/drivers` key for both tabs.
It translates the same three widths to one Project Drivers splitter or
two nested Library splitters, accounting for both handles. Defaults are
20%, 38% and 42%. With no saved layout the shared properties pane also
allows for the classification text, field padding, labels and scrollbar
where space permits. Compact minima and saved proportions take precedence. Compare uses the current list width and both remaining
columns. The compact vertical split is temporary. Neither temporary layout
writes the three widths. Resetting either Drivers tab resets the shared
horizontal preference.

`MeasurementRows` shares `workspace/measurements` across both tabs.
The default plot pair uses 70% of the available height. Respect the
Project Drivers inventory minimum in both views. The common inventory
fills the column width. Both tables reserve the native scrollbar width
even when all rows fit, keeping the trailing columns aligned. Only the
Library adds a separate scroll area for the permanently open details
below its shorter list. Changing the measurement origin can change the
scroll range without moving the plots. In compact mode, align the measurement panel
with the viewport at the bottom of the outer scroll range. Compare has
a separate splitter and never writes this preference. Reset in either
Drivers tab restores both shared preferences.

`ProjectSession.add_driver()` and `duplicate_driver(driver_id)` return the
new project driver UUID for selection. A duplicate receives a new definition
UUID and shares immutable measurement objects and initial settings. Its
subsequent edits are independent. Neither operation creates circuit elements
or polarity entries. The UI lists blocking versions before removal and
`Project.remove_driver` enforces the reference checks at the point of change.

`ui.driver_properties` tracks the displayed UUID and field text. On completion
it submits only changed fields to `ProjectSession.edit_driver_field`. Each edit
uses the latest project driver. The Qt-independent `application.driver_fields`
module handles [display units](../internal/ui-design-guidelines.md#drivers-workspace)
and decimal input. It shifts the decimal exponent before converting to
float64 and rejects non-finite results and nonzero inputs that become zero.
Display starts from a round-trip decimal representation. The existing model
constructors enforce the physical constraints. No calculations are applied
to measurements.

### Crossover workspace

On first use the main splitter assigns 40% to schematic editing and 60%
to the diagram area. Resizing preserves the user's split subject to minimum sizes.
Below the version controls, a vertical splitter reserves a compact height
based on the largest normal form. The schematic absorbs extra height.
A user adjustment persists in QSettings in logical pixels, independent
of selection and project. Collapse keeps the header and restores the
expanded height. **View → Reset Workspace Layout** clears the override.
See the [UI design guidelines](../internal/ui-design-guidelines.md).
Local QSettings store the [appearance preference](../user-guide/appearance.md).
MainWindow resolves Qt style hints before first show, queues system
notifications and only propagates an effective change. Active plots and
open dialogs update in place. Inactive shells reconcile on mounting.
The results controller assigns driver slots from the complete circuit.
Curve styles resolve these slots per theme, independently of calculations,
project serialization, result availability and visibility.

[DiagramWorkspace](../../src/loudspeakerstudio/ui/diagram_workspace.py) mounts
one independent PyQtGraph panel per visible position with a [default assignment](../internal/product-requirements.md#simulation-diagrams).
Each starts without data. Logarithmic frequency spans 20 Hz to 20 kHz as an initial
viewport only. SPL uses relative dB or calibrated dB SPL. Impedance
uses ohms and acoustic phase uses degrees. Power and DI have no shared
vertical scale or assumed power reference.
All Crossover plots use the same interactive viewport as Drivers.
Window placement uses local settings and available logical screen
rectangles independently of project data and saved splitter proportions.
The display state supplies the increment and vertical bounds. Axis margins
depend on font metrics and the presence of a secondary axis. Tick labels
and mouse-transparent inspection overlays leave the plot rectangle stable. SPL uses
the best covered measured 0° plane, preferring more phase data and
then horizontal on ties. The SPL adapter omits the secondary phase view,
phase menu item, phase layer and phase inspection values.
`ui.result_plots.TraceDiagram` renders individual and summed principal
phase at the reference axis or levels in a selected directivity plane. `ui.results.TraceMenu`
tracks visibility by component UUID, signed angle or Spinorama result
name independently for each instance. Spinorama saves explicit hidden
names and explicit opt-ins for optional partial results in separate local
preferences. Rendering never feeds back into the sum. Empty angular grids imply
no measured coverage. Spinorama uses the
[active left axis](../user-guide/simulation-workspace.md#spinorama-index-display) for DI.

### Flexible diagram selection

[Position and Kind](../../src/loudspeakerstudio/ui/diagram_layout.py)
separate the address of a grid cell from the scientific view it presents.
The six row-major addresses are top-left, top-right, middle-left,
middle-right, bottom-left and bottom-right. These historical names are
stable slot IDs. The respective default types are `spl`,
`horizontal-directivity`, `impedance`, `acoustic-phase`, `spinorama` and
`horizontal-sonogram`. Fresh profiles use slots 1 to 3 in **1 + 2**.
[Arrangement](../../src/loudspeakerstudio/ui/arrangements.py) maps a prefix
of these stable addresses to rows and column spans. Each row specifies its
plot count and relative height. The toolbar and View action open a single
[layout picker](../../src/loudspeakerstudio/ui/layout_picker.py) that draws
the same rows. The picker reflects the persistent arrangement.
Only the optional maximized position belongs to the session. Maximizing overrides the mapping with
one cell for that position. The plot layout fits axes, labels and any
sonogram legend into the largest practical 4:3 box below the header.
Inspection tracks both plot moves and viewport resizes.

[DiagramGrid](../../src/loudspeakerstudio/ui/diagram_grid.py) uses one
QGridLayout with spanning rows. A seven-pixel mouse target straddles the
one-pixel gap. Qt computes geometry from row and column stretches, respecting
the compact headers, minimum plot sizes and legends. Handles follow the grid's
cell rectangles. A drag changes adjacent stretches without remounting plots.
On release the affected axis is stored as positive integer shares totaling
10,000 under `diagrams/layout/proportions/<name>/<axis>`. Validate length and
sum on read. Resize and temporary maximization never save effective sizes.

Restore `diagrams/layout/selection` by stable enum name before mounting.
The [migration rules](../user-guide/diagram-layouts.md#local-preferences-and-reset)
preserve sparse historical grids. Keep the original position and type
pairs for legacy preference lookup independently of the new defaults.

The workspace keeps all six type choices in `kinds`. Only mounted
positions appear in `plots`. On a change, retire departing shells before
mounting replacements, then update the result bindings once for the
whole transition. Keep common widgets live. The display coordinator
withdraws inactive menus and reconciles Group Delay and sonogram consumers
against the new visible set. Only new recipients need ordinary, directional
or Spinorama data from the current publication. See [measurements and
ownership checks](../user-guide/diagram-layouts.md#measurements).

Labels and menu order are
presentation choices. The PLOTS table selects the title, unit, initial
scale and widget factory. Identical types can occupy any number of cells.

The [selector](../../src/loudspeakerstudio/ui/diagram_selector.py) opens a
nonblocking menu. Choosing the current type returns immediately. A change
cancels pending pointer updates, detaches the old inspection from its
group and releases cached pixels. The workspace closes old menus and
dialogs and blocks idle actions. Retired plots lose their subscriptions,
layers, sample data, Data Tips and selection. Qt owns one reusable widget
per visited position and type, with controls wired once. This bounds
the workspace at 54 shells in total, one to six active at a time. Destroying the workspace releases them together.
On selection the workspace links the visible inspections, transfers
cursor mode and applies the current theme. Only the changed cell needs
its data bound again.

[ResultsController](../../src/loudspeakerstudio/ui/results.py) owns the active
spatial scheduler, a separate [comparison worker](#session-state-and-comparisons)
and one bounded raster queue per window. It binds
controls by position and presents conventional curves, a directional sweep or a spatial
snapshot. A pending result keeps its updating state. Publication looks up
the mounted recipients at delivery time. A job never captures a widget.
Plot selection can request a raster from published data without submitting
a new simulation.
On a new input, request the planes needed by mounted Directivity and
Sonogram views. Spinorama requests the full analysis. Reuse a current
superset or expand demand through the same worker on a type change.
See [request and image ownership](adaptive-sonograms.md).
Mutable plot items and device images belong to individual instances.
The original named accessors locate an instance only when that type is
present. Code handling arbitrary layouts must use the position maps.

QSettings stores `diagrams/positions/<position>/type`. A missing or
unknown ID falls back to the cell's default. Presentation preferences
use a subkey for the type. The original Spinorama and Directivity slots
continue to read and write their established settings. This preserves
deliberate choices without seeding additional copies. The legacy extrema
value supplies the initial measured and original simulated choices.
Save manual ranges together and validate through DiagramView on restore.
Discard malformed ranges as a unit. Fit eligible relative views from live
data. For absolute pressure use `SPL_SCALE` in `ui.diagram_view` for the
initial interval, major step and reset. Do not fit calibrated data to the
plot. Missing or automatic (null) limits take the default. Retain valid
explicit intervals including historical pairs with no origin flag. Do not
infer intent from numeric equality. Drivers stores only manual level pairs
under `measurements/{project,library,comparison}/spl`.

`ModeSettings` owns the group actions, calculation ceiling and link flag
under `enclosure/resonances/`. A replacement ModePlot reuses those choices.
The Axis Settings draft commits the search ceiling separately from a manual
view change. Rendering uses the shared curves button and a trailing colour
sample so native menu icon policies cannot obscure selection.

The native overlay and vector export use the same cutoff label placement.
Monotone horizontal coordinates order the solved frequencies. Subtract the
minimum pitch, pool overlapping neighbours by their mean, and restore the
pitch. Prefer one clear row, then multiple rows above the group before a
lower placement. At extreme sizes keep the largest clear subset of labels
found and preserve marker samples.
Store hidden driver UUIDs, sum, angles and result names independently.
No QSettings value changes project serialization.

**Reset Diagram Layout** removes the proportions group of the selected
arrangement only. After temporary maximization the usual restore path
reads the initial proportions. Otherwise the grid reapplies its stretches
without remounting any plot. A persistent 1 × 1 needs no action. The
dividers use ordinary drag handling and have no double-click command.

For a future type add
its stable ID and factory, bind its local presentation to supported data
and test it in every position and in duplicate. Retain the same assignment,
reset and retirement paths. The two sonogram IDs are `horizontal-sonogram`
and `vertical-sonogram`. Each shares the logarithmic frequency coordinate
and retains its own angular range and color scale. The [raster queue](../science/sonograms.md#rendering-and-ownership)
shares current grids by plane and interpolation mode, discards obsolete
batches and releases inactive pictures. The [Group Delay](../science/group-delay.md)
plot uses milliseconds. All eight layouts support coordinated axes.

[DiagramHeader](../../src/loudspeakerstudio/ui/diagram_selector.py)
owns shared typography, button geometry and styling. Drivers retains its
measurement captions and selection commands. The Crossover subclass
SelectorBar positions the unit and range pair first, fits the clickable
title, then clamps the full-width center of Curves between those groups. Each Directivity
binding owns one exclusive direction group for the lifetime of the button.
The Curves menus reuse actions while labels, styles, visibility, theme
and diagnostics match. Menu keys contain no sample arrays. Exceptional
permissions are rebuilt against the current circuit. Retire child menus
explicitly when clearing actions. Keep direction actions across rebuilds.

### Crossover axis links

[AxisLinks](../../src/loudspeakerstudio/ui/axis_links.py) belongs to one
DiagramWorkspace. Each shell connects once. Only an explicit change of
DiagramView broadcasts a navigation event. Compare the old and new bounds
to publish only the changed intervals. Receiving panels apply exact Hz and
level pairs without re-emitting a navigation event. A replacement reads
the active group and its own position/type preferences. Idle shells stay
outside the active map. No simulation object retains a view or link.

The results adapter supplies the level group before rendering, including
when a curve selection changes Spinorama mode. Existing desktop responses
use the common measurement setup. Separate absolute pressure levels from
preserved relative levels and distinguish declared distances from unknown
distance. Reject mixed evidence within a panel. For Spinorama check the
original input inventory conservatively. New normalized or differently
referenced quantities require their own explicit policy. Incompatible
panels still support frequency links. DI-only mode suspends level membership
before projecting samples. Original levels and cursor values are unchanged.

Store global switches, frequency and manual level intervals under
`diagrams/axes/`. Keep per-type link flags beside the existing position
view. Validate restored intervals with DiagramView and ignore malformed
pairs. Migrate once in position order, preferring valid non-default
intervals. Clear automatic defaults on project or crossover version
changes. Reload explicit shared intervals by reference. Keep local manual
limits for unlinked plots. See [navigation and reset semantics](../user-guide/simulation-workspace.md#shared-navigation).

[FrequencyAxis](../../src/loudspeakerstudio/ui/diagram_axes.py) draws the
numbers and first unit in the existing axis picture. It reserves a single
row based on font height and clearance below the lowest ordinate. Use
configured Hz limits directly to format the endpoints. Position values
on the log scale. Reserve room for the first number and its unit.
Drivers computes its own labels for each independent view. Group visible
Crossover plots by exact Hz limits and column span. Use the narrowest ViewBox and
actual label advances from the participating fonts. Keep the two limits,
then fit major labels with six logical pixels of separation. Preserve grid
lines independently. Long custom endpoints may use horizontal font fitting
to protect the edge margins. As with the grid paths, stabilize vertical
axis tick strokes just before painting. Roundoff near an integer row can
otherwise give different pixels when rendering with a translated header
or through PlotCache. The view and data coordinates stay unchanged.
A single queued update collects geometry
changes. A pending paint resolves the group first to avoid drawing two
densities in one resize. Only changed label sets invalidate additional
plot caches. [Regression tests](../../tests/test_axis_links.py) exercise
publication, replacement, menus, pixels and repeated layout changes.

### Personal Driver Library

Drivers uses one native tab bar over the existing page stack. Project Drivers
retains its three-column splitter. The [Library view](../user-guide/driver-library.md)
and its SQLite store are created on first request and reused. Its filters,
selection, scroll positions and draft are independent of project history.
The displayed UUID is independent of the filtered row index. Filtering
updates only the in-memory list under a signal blocker. Both the main
list and the comparison picker use a Qt list model with display roles
computed on demand. Retain the current ordering and search terms until
the index or sort order changes. After an edit, reconcile local generation
and revision keys before fetching changed index rows. The
[scaling measurements](driver-library.md#measured-library-performance)
cover the costs of matching, sorting and saving.
No matching row
leaves the list unselected. A deliberate selection still resolves the draft
before loading a different record.
The shared `DriverMeasurements` editor uses a private single-driver session
for Library imports. Both measurement diagrams stay visible. A change to the
impedance inventory preserves the last acoustic plane. In the regular
Library view, origins appear in the open Measurement Details section.
Only Compare adds per-driver provenance and notices below the plots.
The Library splits the list from a second splitter containing properties
and measurements. This splitter turns vertical on narrow windows.
Inside Measurements, the file list and details scroll independently.
Compare hides the measurement column and uses the full width for two plots
or the parameter table. It searches the in-memory index and reuses the
selected second definition until the selection or collection changes.
These views draw original samples without subscribing to simulation updates.

`models.specifications` extends immutable driver definitions. Display units
and consistency checks live in `application.library_fields`. Only `persistence`
opens SQLite and serializes [driver archives](driver-library.md). The UI
supplies the local path and raster thumbnail function. Project transfers use
`ProjectSession.add_from_library` for one undoable edit. The reverse operation
saves only a new copy of the definition. Neither operation creates a live link.

PDFs use a separate table and a draft with three outcomes. Keep the saved
document, replace it, or remove it explicitly. Only source text and URL
belong to the definition. The platform handles viewing on request. The
project save dialog consults the destination manifest and the writer's
[extended-data rule](project-format.md#schema-6) before replacing older files.

The [whole-library transport](driver-library.md#whole-library-exchange-version-3)
is a user-requested job. Each worker opens and closes its own SQLite
connections. Thumbnail generation uses image data in the worker. Widgets,
list updates, prompts and progress belong to the GUI thread. While the
worker runs, a local event loop keeps the UI responsive and prevents
competing edits in that window. Long jobs show cancellable progress
after half a second. Staging and final application are separate jobs so
no live write transaction spans the import mode or confirmation dialogs.
The persistent library remains on SQLite version 3.

### Interactive construction

The component tree projects one selectable Cabinet root onto the design
UUID. The main acoustic chamber keeps its identity. Through partitions
leave the root construction-only. Each inner box uses its acoustic UUID
once beneath its physical parent. Legacy independent volumes keep their
selector. One active object controls the inspector, selection feedback
and deletion. The tree retains standard arrow navigation. Drawing keys
stay local to the canvas.

`ui.cabinet_tools` uses the schematic toolbar sizing and theme with
separate commands. `ui.cabinet_placement` converts logical pixels through
the shared camera and paints overlays above the cached shell. Each preview
derives a candidate from an immutable snapshot. The final session edit
checks that the starting snapshot is still current, records library
provenance and commits assignment and position in one undo step.
Cursor motion runs geometry and volume checks only. Rotating a rectangular
part swaps local frame and cutout axes on projection, leaving source
specifications and shared port tuning intact.

`application.cabinet_edit` starts a free internal box at half the available
spans, with height capped at 1.5 times its width. Allow at least two panel
thicknesses plus a millimetre of air before checking actual fit. For a known
driver, start with the larger of frame and opening on each axis plus one
panel thickness on each side. Depth starts at least one thickness beyond
known mounting depth. These editable starting sizes are layout choices,
not verified mechanical clearances. Reuse shared walls at coincident
edges, link full spans and use the existing inverse depth fit for a reused
net target. Keep the final opening, depth and air checks.

Before a split, resolve internal envelopes in world coordinates. Reassign
only direct children lying wholly above or left of the board. Reject
intersections and any change to resolved outer envelopes, including linked
spans. Removing a board promotes its retained subtree. Removing an
internal box frees its envelope. In both cases the obsolete leaf retires
and the surviving room receives its installed hardware. After the last
merge the original rectangular shell returns to the single chamber.

`application.rooms.resolve` maps each opening to the connected air behind
its mounting panel, verifies its footprint against the panels and checks
the far mouth of straight ducts. Failed penetrations remain identifiable
and block the affected response. A split freezes any provisional mounts.
Explicit sealed backs stay independent. The physical ledger assigns their
displacement to the air at the entry surface. Component IDs survive moves.
The surviving room keeps its own name, settings and explicit displacement
owners. The shell supplies the shared extras exactly once.

`application.chambers.sync` derives the loading and evaluates each room's
air balance before session history, observers or response caches see the
edit. Direct Net Volume plans remain outside the ledger. Multiplicity alone
never splits connected air. The acoustic kernel accepts one active model
and either a single equal duct array or a uniform passive radiator group.
Report incompatible hardware locally. Sum known fixed duct displacements
individually even when the response is blocked. Never infer a tuning
frequency for unequal ports. See [schema 14](project-format.md#schema-14).

`models.mounting` maps local integer mm to world mm from the front top
left, with X right, Y down and Z rearward. For panel coordinates (x,y)
and inward depth u, use the following transforms.

| Face | World point |
| --- | --- |
| Front | (x, y, u) |
| Rear | (W−x, y, D−u) |
| Left | (u, y, D−x) |
| Right | (W−u, y, x) |
| Top | (x, u, D−y) |
| Bottom | (x, H−recess−u, y) |

Resolve mechanical data from project drivers and port geometry from the
existing duct model. Circle and rectangle intersections use the actual
footprint. Depth envelopes are conservative. Intersecting bounding boxes
alone cannot establish contact between baskets. Missing dimensions stay
unknown. The section is a projection. Limit the editor to the first 128
openings of an extreme duct array, leaving the acoustic count intact.
Beyond 512 physical parts skip pairwise checks and mark the uncertainty.

[Partition records](project-format.md#schema-11) encode an ordered binary
subdivision in the front plane. Work in decimal mm from the outside.
A horizontal cut at y with thickness t leaves the upper child ending at y
and the lower child starting at y + t. Apply the same rule to x for a
vertical cut. Each leaf and board spans the clear depth. Thus each parent
equals its two children plus one board. Divide cubic mm by 10⁹ for m³.
Deduct the recess only from clear height.

`application.chambers` assigns driver and radiator overrides once, shared
extras by owner, and sealed-back displacement by the entry point. Equal
straight ports use the existing resolver with mean panel thickness, since
the sum of identical outer areas times penetration is linear in thickness.
Require all panels to clear. A collision makes the design unsuitable for
fabrication even when a nominal net volume is available. The chamber
balance remains a known-displacement estimate if inputs are missing.

An inverse edit estimates the new leading edge from the requested change
in occupied plus air volume divided by the perpendicular cross-section.
Compare adjacent whole-mm candidates by replaying the complete subdivision
and duct balance. Only the chosen wall moves. Apply explicit alignment
requests once, then use measured geometry as the volume authority.
Do not iterate alignment and subdivision. Use the existing single-box
acoustic equations for compatible inputs.

#### Internal chambers

[Internal records](project-format.md#schema-12) reuse acoustic identities.
Resolve the shell and ordered cuts first. Project an enclosing clear
cuboid onto the signed face axes above. Start at its near surface and
centre the two tangential extents on the whole or half mm input. Full spans adopt
both parent limits. Inset each non-coincident face once by the child's
panel thickness. Transform the outer and clear cuboids back to world
coordinates. Decimal bounds preserve half-millimetre edges.

Subtract each outer cuboid from the parent's current air by peeling
non-overlapping slabs along X, Y and Z. The removed volume must equal
the entire outer volume. Reject overlaps and out-of-bounds inputs.
A face-connected traversal must reach every remaining slab. Edges and
points do not connect volumes. Reject an empty parent and limit each
decomposition to 1,024 pieces. Air connectivity concerns the constructed
walls and geometrically modelled stock. Scalar displacements cannot describe
a blocked passage. Sibling boxes own separate panels. Shared faces use
the parent's existing boundaries.

For each box, new panel volume equals outer minus clear, before subtracting
any children. The sum of gross air, partition material and internal panels
equals shell clear volume. Apply assigned displacements once to each
gross air total. The inverse uses clear cross-section, fixed loads, target
duct volume and occupied child space. Test integer neighbours and the
flush limit separately because an entire panel can disappear there.
Subtract the cross-section of each child that spans the adjusted axis.
A change in sealed-back ownership can make the estimate infeasible. Reject a miss larger than one mm of cross-sectional
volume. Use the actual forward result in the existing lumped model.
Connected air implies one pressure variable. No modal, diffraction or
narrow-channel prediction follows from connectivity.

The [independent occupancy checks](../../tests/test_internal_chambers.py)
enumerate millimetre cubes and use a separate integer depth search.
[Widget tests](../../tests/test_internal_ui.py) cover drag cancellation,
selection, display scale, panel cuts and callouts. Mechanical checks use
known openings and axial depth with a small floating-point contact margin.
Schematic profile proportions never enter the model or collision tests.

The native scene uses one camera across clipped projection tiles.
Fit centres the sheet and disables pan. A board drag previews geometry
until release, then publishes one history entry and affected air volumes.
The native scene uses a cached background and a transient overlay.
A drag edits a pending mount until release. Position changes invalidate a linked result when room membership,
air volume or opening validity changes. A deleted chamber key cannot
resolve to another room. If a surviving room loses linked drivers during
construction, clear the ambiguous chamber selection in the same history
step. Preserve the design key and crossover parameters.
The [existing on-axis extension](../science/low-frequency-extension.md)
still uses a single coherent chamber prediction. Future method E requires
separate complex source terms, panel normals, radiation areas and independent
acoustic offsets in SI units. Apply diffraction to the model before residual
gain and delay alignment. Avoid applying baffle or delay effects twice to
a measured path. A mechanical centre alone cannot supply an acoustic offset.
No diffraction, room, cavity mode or spatial summation model is active here.

#### Cabinet braces

[Brace geometry](../../src/loudspeakerstudio/models/braces.py) resolves
immutable [construction inputs](project-format.md#schema-15) against
the same world-space mm cells as internal boxes. A plate occupies the clear
rectangle normal to its axis. Bars and cross arms stop at child envelopes
on either side of the reference or joint. Retain the joint in both arm
bounds for interference checks. Subtract it once for volume. Cache up to
32 geometric results keyed by shell, cuts, boxes and braces. Copy the
result maps before checking installed hardware. Placement and drag use
temporary projects and publish one accepted command.

For plate width W, height H and stock thickness t, occupied mm³ equal
t times (WH minus summed opening area). A rounded rectangle of sides
a,b and radius r removes ab − (4 − π)r². A circle of diameter d removes
πd²/4. The union of cross arms of lengths L and M with common width w
uses (L + M − w)wt. Use the same union for a T after clipping one
strip to the full joint and its single support. A free half arm changes
by half the span change for a fixed offset. For divided windows split
the clear opening around the centred web, then remove each rounded
aperture separately. The [detail view](../../src/loudspeakerstudio/ui/brace_detail.py)
and vector exporter use the same material blocks and openings. Use
[extended stock](project-format.md#schema-17) only as needed.
A single bar uses Lwt. Divide by 10⁹ for m³.
A 252 × 297 × 19 plate with 30 mm rails gives two 297 × 30 rails
and two 192 × 30 rails, hence 557460 mm³ or 0.55746 L.
Only the UI rounds litres. Each room deducts these solids as displacement
after gross volume. In an undivided room the volume of each spanning
solid is affine in a single adjustable span. Deduct its material growth
per metre from the gross cross-section and its variable share from the
required volume before dividing. The forward ledger checks proposed size fits and feeds
fixed-length tuning, target-length resolution and linked bass responses.

A rounded opening is the sum of an inner rectangle and a radius.
Use the distance between inner rectangles to detect overlapping holes.
Test projected rectangular envelopes and axial round penetrations against
the actual opening including its corners. Mechanical data describe an
envelope only. Missing cutout or depth leaves clearance uncertain.
The section uses the circular chord at the actual cutting coordinate.
For combined barriers subtract stock from connected air slabs. Use
inscribed rectangles for rounded openings in this topology check only.
This can conservatively reject narrow, offset paths. Reject disconnected
air or more than 1024 residual pieces. A geometric passage does not prove
negligible acoustic loading. Retain the lumped chamber model without
adding empirical losses, vibration, diffraction or modal results.

See [solid and ledger references](../../tests/test_braces.py) and
[selection and section tests](../../tests/test_brace_ui.py).

### Future Enclosure integration

Keep the [personal library](../internal/product-requirements.md#user-driver-library)
independent of Enclosure and the active project. Isolate local SQLite
access in `persistence`. Copy definitions and associated measurements into
a project on selection. Preserve independent edits on either side.

When present, share geometry for editing, displacement, clearance checks
and [construction plans](../internal/enclosure.md#construction-plans).

Follow the [Enclosure requirements](../internal/enclosure.md). Keep driver parameters
on project definitions, cabinet variants in the same project and optional
extension settings on the associated driver and crossover version. Future
persistence must reproduce these choices without relying on local plot
preferences. Chamber definitions require [schema 7](project-format.md#schema-7) or later.

Keep cabinet physics and [complex merging](../internal/enclosure.md#signal-path-and-validation)
Qt-free. The application must resolve references and invalidate dependent
work before publishing results to the existing Crossover workspace.
Supply a combined driver response upstream of the topology-aware solve.
Preserve original measurements and angular evidence. Keep absorber sizing
and coupled effectiveness separate.

### Stable live diagrams

See [live presentation and reuse](../science/live-spatial.md#presentation-during-live-edits)
and the [measurements](../internal/history/performance-a.md). A retained generation belongs to
one panel. A single GUI publication updates all affected instances without
forcing repaint. Reuse existing lines and pens when styles match. Convert
identical sample objects once per synchronous batch and phase convention.
The batch holds the source until it clears on exit. Each panel still owns
its view, index projection, selections, highlighting and image. Changes in
immutable view state reapply ranges and grids. Resizing drives tick layout
independently. The worker never reads presentation data.
[Curve identification](../internal/ui-design-guidelines.md#delayed-curve-identification)
uses the current inspection target. The [palette](../../src/loudspeakerstudio/ui/curve_styles.py)
uses metric keys, [schematic identity slots](../user-guide/appearance.md#curve-identity)
and absolute angles.
The style comparison includes the metric and index flag. Each themed
render updates pens, swatches and inspection colors. Display density
scales cosmetic pens independently of the data transform.

### Phase 7.3-A performance

Compare commit a3ab89c with Phase 7.3-A on the same Apple Silicon Mac,
Python 3.13.18 and Qt 6.12.1. Use Qt Offscreen, fresh local preferences,
a 1440 × 900 window and the same synthetic three-driver project with
13 measured directions at 15° spacing across the two positive front
quadrants. Process queued paints after each operation. Each cell below
gives median / P95 / maximum in milliseconds. These are local samples.
Small runs show individual outliers and cannot establish native latency.

The startup probe alternates seven fresh processes per build from
source without bytecode caches, from imports through showing the first
window and processing events. The grid probe includes disposal. Wiring
connects and removes one wire in an otherwise minimal schematic. Edits
are eight bursts of six alternating E24 steps. Time the synchronous step
separately from the last step through spatial publication. Mouse probes
move along a visible curve with the cursor off and on. Version and project
changes include publication and check the returned IDs. Project switching
alternates two and three drivers.

| Operation (samples) | Phase 7.2.2-B | Phase 7.3-A |
| --- | ---: | ---: |
| Fresh process (7) | 763.6 / 840.6 / 863.9 | 776.1 / 808.1 / 813.8 |
| Create and dispose grid (9) | 28.1 / 30.5 / 31.5 | 29.2 / 31.0 / 32.1 |
| Empty window cycle in process (9) | 133.2 / 141.7 / 141.9 | 138.2 / 143.4 / 143.9 |
| Connect and remove (16) | 41.0 / 44.2 / 45.2 | 39.6 / 42.8 / 43.8 |
| Component step (48) | 23.6 / 26.4 / 29.2 | 23.2 / 24.5 / 26.2 |
| Last step through publication (8) | 90.1 / 95.4 / 96.2 | 88.6 / 89.6 / 89.8 |
| Highlight (60) | 0.121 / 0.163 / 0.214 | 0.121 / 0.163 / 0.176 |
| Cursor and highlight (60) | 1.27 / 1.45 / 1.51 | 1.09 / 1.27 / 1.41 |
| Version switch (10) | 86.6 / 92.3 / 93.3 | 86.8 / 97.6 / 98.7 |
| Project switch (10) | 100.8 / 110.1 / 112.1 | 98.3 / 112.4 / 112.8 |

Startup and grid creation had slightly higher medians. The default editor
path showed no sustained slowdown. The fixed baseline cannot change types.
Cycling one cell through all six types 180 times took 9.30 / 14.43 / 24.08
ms per change. The first visits to five new types took 18.82 / 24.01 /
24.08 ms. The next 175 changes took 9.24 / 14.05 / 15.23 ms.
Changing all six together between SPL and Spinorama in 12 batches took
52.1 / 68.2 / 70.2 ms per batch.

| Operation (samples) | Six SPL | Six Spinorama |
| --- | ---: | ---: |
| Component step (48) | 26.5 / 30.2 / 30.7 | 10.9 / 17.3 / 18.3 |
| Last step through publication (8) | 65.0 / 66.7 / 66.9 | 65.9 / 75.5 / 75.5 |
| Highlight (60) | 0.119 / 0.147 / 0.204 | 0.108 / 0.124 / 0.142 |
| Cursor and highlight (60) | 1.15 / 1.40 / 1.51 | 1.12 / 1.20 / 1.55 |

Six SPL plots draw six sets of immediate curves. The median synchronous
step cost about 3.3 ms more than in the default grid. Spinorama draws
on publication. The [workspace tests](../../tests/test_diagram_workspace.py)
check that changing assignments reuses results without submitting work.

The initial disposal strategy returned the widget count to baseline
but allocator bytes in use rose from 68.8 to 85.3 MB over 1,200 changes.
With bounded reuse, a separate 1,200-change run in one position settled
at 17 PyQtGraph ViewBoxes and 1,189 Qt widgets across the application.
Resident memory measured by ps went from 203 MiB at change 120 to
179 MiB at change 1,200. Resident size varies with system pressure.
In a longer run those object counts stayed fixed from change 360 to
3,600. Allocator space reserved stayed at 105.9 MB while reported
bytes in use rose from 77.7 to 82.1 MB. Allocation counts also rose
on repeated redraws of the original fixed SPL plot. No accumulation
of plot widgets or cached images was observed. The
[extended review](../internal/history/pre-sonogram-review.md) compares these counters with
live native allocations, Cocoa at 2× and project retirement. Keep the
bounded widget reuse and release inactive layers and raster images.

### Inspection and rendering

Each workspace links its compatible inspection instances as a group.
Only frequency is synchronized. Line plots select from their visible
series on the original frequency grid and project through their own axes.
Sonograms evaluate their level field at the cursor frequency and angle.
Only the hovered member builds a [Data Tip](../internal/ui-design-guidelines.md#diagram-inspection).
Primary phase uses the same
finite-neighbor and half-turn checks as optional phase inspection.
Group Delay uses its own millisecond ordinate and shares only frequency.
Extend the group to future frequency plots such as Filter Transfer.

While a diagram is visible, `ui.plot_cache.PlotCache` uses a Qt graphics
effect to retain one device-resolution pixmap per plot. It captures the
PyQtGraph widget, including curves, axes and grid. The mouse-transparent
sibling overlay draws the selected trace, markers, extrema, the cursor and
the Data Tip separately.
It can repaint over the saved pixels without rendering the scene again.
Both inspection modes can use the same background. Switching modes under
a stationary pointer preserves it. Disabling the cursor away from a trace
with no active pointer releases idle images. Hiding a plot releases its
images and picking geometry. A failed background capture falls back to
normal drawing.

Invalidate the plot on inspection refresh (including replacement data,
project, version, component, visibility, axis or theme changes), view
resizing and viewport geometry, show, style, font, screen or pixel ratio
changes. Measurement views also listen to scene changes. Solved diagrams
own their scene mutations and use explicit refresh. A second queued scene
notification used to discard pixels already captured after the same
change. Future mutations in these diagrams must trigger explicit refresh.
Check size and device pixel ratio again at paint time. Keep extrema
placement separate and invalidate it on annotation or geometry changes. No graphical cache supplies numerical values.

Process the first movement immediately. Within one event loop turn keep
only the latest replacement pixel, flushing on a zero-interval timer or
before an earlier queued window paint. Leaving, disabling, changing
source, refreshing data or changing geometry cancels obsolete positions.
Compare both pixel coordinates within the current presentation, then
compare projected frequency, marker, pointer, text and color per overlay.
This keeps vertical curve selection active at a fixed frequency.

### Curve highlighting

The shared `ui.curve_highlight.CurveHighlight` receives primary and optional
secondary PyQtGraph items in sample order through `inspection_layers()`.
The active Data Tip's series index identifies the item even with duplicate
names or colors. Within that series a visible, valid secondary phase can
be emphasized according to the pointer's vertical distance to the two
readings on their respective axes. This does not change the reading,
frequency, primary marker or choice of series.

With the cursor off, pick against the displayed samples without calling
scientific lookup. Use the existing log-transformed item coordinates,
finite adjacent pairs and the renderer's explicit connection mask.
Map both axes independently into logical viewport pixels, clip segments
to the plot, and cache their endpoints and direction vectors. A binary
search on the ordered frequency coordinates restricts distance tests to
segments within five pixels horizontally. Compare the squared distance to
the nearest point on each candidate segment or isolated symbol. Treat
dashed lines as continuous for proximity along a valid segment. Keep
actual gaps in coverage. Resolve initial ties in series order, primary
axis first. Inside the five-pixel radius, keep a previous hit if its
distance is within half a pixel of the nearest one. Direct hits within
0.1 pixel bypass this preference.

A single 550 ms timer belongs to each Inspection object. Start it on a
changed hit with another visible trace. Resolve the matching primary
or secondary layer on timeout. No frequency search, sample lookup or
second geometry search is required. Paint the name inside the existing
mouse-transparent overlay. Use viewport coordinates for identification
and the existing data coordinates for Measurement Cursor. Retain the
label position through six logical pixels of Manhattan movement. Clear
the timer and label on withdrawal, refresh, geometry or mode changes,
menu opening, deactivation, leave and removal. Widget destruction
also destroys the timer. See the [rendering checks](../internal/history/visual-refinements.md).

Rasterize the selected item's original Qt path and symbols with a wider
copy of its pen, respecting the plot clip, device pixel ratio and dash
lengths. Retain up to four recently used transparent images per diagram
to cover rapid switches without repeated drawing of wrapped phase paths.
Clear geometry and images on data, style, view or geometry changes.
The images sit below cursor annotations and never enter the static plot
cache. Spinorama supplies the same ordered
item pairs. This assumes monotonically increasing frequencies and aligned,
rectangular views, as used by the current adapters.

### Spatial analysis boundary

The [spatial analysis modules](../science/spinorama.md) depend only on the numerical
and model layers. They consume spectra and expose no workspace state.
The application can request them explicitly through
[`WorkspaceSimulation.spatial`](../science/live-spatial.md). Desktop refresh schedules changed
scientific inputs through the same API. Display preferences do not
invalidate the analysis.

- The workspace projects the active circuit before
  resolving loads. Reuse its electrical solution on a compatible grid and
  its coherent sum with per-symbol polarity. Keep the inactive component
  list from the workspace alongside the sum. The sum alone describes the
  active snapshot. Never infer inactivity from a zero response.
- `DirectionalResponse.from_sum` accepts a complete `SummationResult` and
  retains its original references, measurements and complex values.
  Preserve failed directions and diagnostics separately. Project and
  version IDs survive edits, so check the same circuit and settings too.
  An assumed relative reference grants no calibration or evidence for
  angular phase continuity.
- The workspace indexes exact plane and angle pairs. Spatial queries
  share the physical axes at 0° and 180° and identify full turns.
  Explicitly resolve duplicate observations. Direction-specific range
  consent can produce unequal grids. Establish common coverage and
  consent upstream before combining responses. Never trim implicitly.
- For different driver sweeps, distinguish interpolation of an individual
  radiator from interpolation of a summed system. Interpolate only
  supported intervals with explicit timing and phase evidence for complex
  estimates. Preserve the original supports and method. Reuse the existing
  transfer, polarity and summation logic before energetic averaging.
  Keep estimates separate from original measurement records.
- Keep [independent plane symmetry](../science/spinorama.md#independent-plane-symmetry-713-b)
  in `simulation.angular`. Both flags default to false for each dataset.
  The inventory and target queries share one physical index. Pass failed
  directions explicitly and preserve upstream reasons. The caller owns
  dataset identity and must keep driver, filtered driver and complete
  system assumptions separate. Never infer one from another.
- [Horizontal Symmetry](../science/live-spatial.md#driver-symmetry) is stored per
  driver. In a derived sum the participating path records `mirrored`
  and points back to its unmodified measurement. No extra recording
  enters the inventory. This precedes the system options above.
- A system-reflected `DirectionalResponse` shares immutable buffers and links
  to its original through `reflected_from`. Interpolation can reference
  two original or directly reflected supports. Inspect underlying sums
  for conflicts even through these links. Keep `AngularResult` for phase,
  timing, provenance and diagnostics. Feed only original observations to
  subsequent queries. Curve filters must never select scientific inputs.
- [Supplementary energy analysis](../science/rear-energy.md) in `simulation.energy`
  accepts the complete inventory of directional system results after
  coherent summation. It delegates regular curves to `spinorama()` and
  keeps the subset mean and optional integrated estimates separate.
  Preserve failed and off-grid directions. Never send estimated energy
  back into angular interpolation, coherent summation or a driver model.
  Keep this request separate from existing visible diagrams and storage.
- Call [`simulation.quality.assess`](../science/result-quality.md) on an existing
  spatial snapshot. Keep its references to immutable inputs and computed
  curves. The numerical modules never import the quality or UI layer.

### Spatial integration in 7.1.4-A

1. [WorkspaceSimulation](../../src/loudspeakerstudio/application/simulation.py)
   refreshes the normal results before an explicit request. Reuse its
   effective circuit, reference policy and electrical solution where
   compatible. Keep inactive IDs alongside results. Preserve ordinary
   exact-angle queries and the desktop reference axis.
2. [Application planning](../../src/loudspeakerstudio/application/spatial.py)
   resolves physical keys per driver, recordings, permissions and
   compatible ranges. Use one electrical solution per distinct grid.
   Repeat affected calculations on metric-specific overlaps when needed.
3. [Driver preparation](../../src/loudspeakerstudio/simulation/directional.py)
   shares frequency alignment, filtering and the summation core with
   exact recordings. An opt-in driver phase policy enables local complex
   interpolation before filtering. Keep each original measurement and
   bracket. Follow the [angular integration order](../science/spinorama.md#integration-order-for-714).
4. Feed complete sums and reserved failures to the existing system
   symmetry and energy modules. Assess each calculation once. Return
   per-metric reports with their own dependencies and the complete
   directional evidence, including off-grid rear observations.
5. The workspace owns a single request snapshot and a separate measurement
   preparation cache. Neither is serialized. See [invalidation and reuse](../science/live-spatial.md#cache-ownership)
   for keys, exclusions and processing costs.

**Local preferences.** The single window owns the shared
[preferences](../../src/loudspeakerstudio/ui/preferences.py). A typed
SpatialSettings value applies across all projects, versions and restarts.
It stays outside the saved project graph. Separate display filters
select signs without affecting the worker or project schema.

Driver phase policies are explicit
caller evidence. They cannot be inferred from system symmetry or the
frequency phase format. Any future UI for that evidence or changes to
the scope of frequency consent require separate review.

### Live performance review in 7.1.4-C

[LiveAnalysis](../../src/loudspeakerstudio/application/live.py) serializes
background work and replaces queued requests. The GUI thread refreshes
conventional results and publishes only the current spatial snapshot.
See [ownership and scheduling](../science/live-spatial.md#desktop-analysis).

The Qt-free [partial calculations](../../src/loudspeakerstudio/simulation/partial.py)
consume the existing energy inventory and quality report on each solved
band. They own no cache, request or network solver. The snapshot exposes
their quality entries beside regular and estimated results. Stable names
retain separate visibility choices when a definition takes precedence.

The Spinorama adapter reuses TraceDiagram, the logarithmic frequency
view, curve layers, finite-sample masks, plot cache, cursor and hover.
DiagramView keeps the acoustic magnitude and directivity limits separate.
The transient di_only flag selects the active ordinate for the axis,
grid, clipping, navigation, cursor and overlays. Mixed curves use a
translation with unit slope. The Data Tip reads the original DI samples
at the inspected frequency, including interpolation along the log-frequency
segment. There is no right axis, tick layer or reserved label width for DI.
Only eligible relative levels contribute to automatic fitting. Compatible component
updates retain the chosen Spinorama bounds. Axis Settings edits the active
range. The existing per-position view stores both preferences independently.
Acoustic-axis synchronization excludes DI-only views.

### Diagram presentation

The existing `ui.diagrams.Diagram`
panels provide reusable headers, theme handling, logarithmic frequency
coordinates, level axes, grid drawing and tick layout for both directivity
planes. The [Spinorama plan](../internal/product-requirements.md#spinorama-and-spatial-results)
requires coherent directional solutions before any energetic or spatial
averaging. [Sonograms](../science/sonograms.md) adapt the original Directivity sweep
and exact spatial reflections to a Qt-free level field. A separate layer
owns display sampling, colors, contours and legend. Preserve the
distinction between measured samples, supported interpolation and gaps.
The visible angular bounds provide no evidence of measured coverage.

Keep the [layout and type preferences](../internal/product-requirements.md#diagram-configuration)
outside the project model. Layouts link only visible compatible
instances. Maximization and restoration are view operations.
Preserve the panel state and reuse numerical results across layout changes.
An independently switchable tolerance layer will need calculated bounds
before drawing dashed edges and subtle fill. Keep the statistical and
worst-case methods separate from presentation.

### Interactive component edits

`ui.component_properties` binds to the active version and selected symbol.
`application.component_fields` maps editable keys to engineering units
using the same decimal conversion as the driver editor. Nominal R, L
and C stay in Ω, H and F. The UI displays Ω, mH and µF. The model
validates each complete replacement including tolerance endpoints.
A `ProjectSession` operation publishes a single validated project or
leaves the old snapshot intact. Placement builds the drawing, optional
new driver and assignment locally before publishing. The same assignment
validation applies to existing symbols. Neither temporary choices nor
intermediate text enter project history.

Preferred values follow the published E6, E12 and E24 rows of the
[Vishay IEC 60063 table](https://www.vishay.com/docs/28372/e-series.pdf).
Use integer significands and decimal powers in SI units. Compare each
candidate as a float64 to the current stored value. Strict comparisons
skip duplicates at the subnormal limit. Exhausting the representable
range rejects the event. An entire multi-detent event is one edit.
The UI stores `schematic/preferredSeries` in application settings.
The field editor always permits free input.

### Simulation workspace integration

`ProjectSession` notifies the main window after adopting immutable updates.
For one voltage source, `simulation.topology` builds an undirected multigraph
of branches with both terminal nodes present. An iterative depth-first
search retains the source and its biconnected edge block. These edges lie
on simple paths between source terminals. Edge UUIDs distinguish parallel
paths. No guessed impedance, minimum current or geometry enters the test.
A balanced bridge is retained. Passive tails and single-attachment loops
cannot draw net current. If a ground reference reaches the block through
such a tail, its attachment supplies the same potential for the reduced
solve. A truly isolated reference remains an error. Preserve open or
shorted sources for diagnostics. Do not reduce multiple-source networks.

`application.simulation.effective_project` creates an immutable calculation
snapshot before load, angle, frequency and reference resolution. Its
temporary version omits the layout when reduced. The editor retains the
original model. `Results.inactive` identifies excluded component UUIDs.
The low-level solver validates its entire input as before.

`WorkspaceSimulation` calculates the reference response synchronously
and groups recordings of active drivers by exact plane and signed angle.
`angular_results` reuses the reference direction and caches each additional
result separately. The key includes its recordings, evidence and scoped
permissions. A changed nominal reference calculation clears the sweep.
Removing an angle discards its entry. Each direction requires a complete
coherent response. A blocked direction retains its diagnostics independently.
A full-range electrical solve can serve directions with compatible coverage.
Reduced ranges need their own scoped permission. The calculation key
includes project and active version identity,
the circuit, participating recordings, impedance data, active direction,
recording settings, reference decisions, polarity and driver settings.
Compare the nominal circuit without tolerance percentages, symbol
polarity overrides or isolated drawing nodes. Include effective symbol
polarities separately in the result key. A tolerance-only change reuses
the arrays and acoustic result, rebinding the electrical snapshot to the
effective circuit for later consistency checks. Component designations
remain relevant to diagnostics. A changed key replaces the result even
on failure.
Project and driver names, UI selection,
curve visibility, inspection, themes and axes do not trigger numerical work.
Typical passive networks are measured in milliseconds. Reassess worker
scheduling if interactive loads grow.

Select actual impedance recordings by assigned driver and resolve them by
component on the common grid. Require explicit range reduction. If acoustic
coverage is insufficient, retain the available electrical calculation.
`ui.results` consumes the application result and never reapplies transfer
or adjustments. Render linear Hz once through PyQtGraph logarithmic mode.
Break lines at invalid values and principal phase jumps over 180°. Keep
original results available to the cursor and extrema inspection. Map
infinite and undefined ordinates to gaps only in graphics arrays.

Drivers and each simulated impedance plot save independent extrema choices.
Recording declarations live in the session's workspace model, keyed by
immutable recording identity. Preserve earlier compatibility declarations
and membership without requiring a new confirmation. Supply assumed
timing, level and unknown excitation compatibility only at calculation
time. For unknown formats with phase samples, apply the short-arc
assumption without modifying the data. Known conflicts still block a sum.
Store distinct-radiator and reduced-range decisions by version, circuit,
direction, recordings and loads. See the [workspace guide](../user-guide/simulation-workspace.md)
for the isolated developer launcher and Phase 4.4 validation plan.

### Driver measurement plots

`ui.measurement_plots.MeasurementDiagram` extends the existing engineering
viewport for original measurements only. The inventory supplies immutable
records keyed by snapshot slot. The diagram reconciles both slot and
object identity before reusing a plot item. Color keys use the full sorted
inventory rank independently of filtering. The active acoustic plane,
selection and graphics objects belong to the UI and never enter the
project. Impedance has its own independent item.

Pass linear Hz to PyQtGraph. Its existing logarithmic x mode performs the
single base-10 transformation. Use the original ordinate values and each
series' own grid. Disable automatic range changes and dynamic ordinate
clipping. Check visibility using actual sample pairs in the current viewport.
See [display limits](../user-guide/measurement-import.md#view-original-measurements) for
extreme graphics coordinates. No numerical processing feeds back into the
measurement objects.

### Interactive diagram state

`ui.diagram_view.DiagramView` is a frozen, Qt-independent presentation
value with frequency bounds in linear Hz, magnitude and phase bounds,
impedance constraints, phase visibility and automatic phase scaling.
It contains no widgets or measurement references. Each interactive diagram
owns one instance. A validated replacement updates the whole view.
No project session command or project-file write participates.

For Drivers and simulated impedance, `ui.interactive_diagram` applies the
same log10 frequency bounds to two coincident ViewBoxes. SPL uses a single
ViewBox. Each PlotDataItem receives original Hz and applies one log
transform. The frequency axis remains logarithmic. ViewBoxes operate on
transformed coordinates to avoid PyQtGraph's narrower automatic
log limits. `ui.diagram_axes` builds bounded grids and labels independently
of curve data. Axes reject non-finite, inverted or indistinguishable bounds
and ordinates outside the float32 drawing guard. These are rendering limits,
not physical restrictions.

`ui.diagram_controls` handles plot and viewport events before the graphics
scene. It uses either angle or pixel deltas per event. One step is 120 angle
units or 60 logical pixels for precise gestures. The pixel threshold is a
UI choice consistent with the conversion in the
[Qt Cocoa event handler](https://github.com/qt/qtbase/blob/6.12/src/plugins/platforms/cocoa/qnsview_mouse.mm).
See [QWheelEvent](https://doc.qt.io/qt-6/qwheelevent.html) for delivery,
phases and direction. Keep the delivered sign, discard marked momentum,
and reset accumulation at gesture boundaries, direction or mode changes.
Ignore horizontal and Shift input in diagrams. Qt ControlModifier maps
to Cmd on macOS and Ctrl on Windows/Linux. Use it for upper-limit
adjustment and cursor-centered schematic zoom. The first momentum
event can arrive as a normal update. Verify physical devices separately.

### Original measurements

The [single-file import API](../user-guide/measurement-import.md) in `loudspeakerstudio.io`
reads a file once into an immutable `MeasurementSource`. A caller can preview
and import the same bytes. Only full validation produces a `MeasurementImport`
with a domain measurement and resolved settings. The Drivers workspace
uses the application layer to coordinate [import review](../user-guide/measurement-import.md).
The domain models have no file, parser or Qt dependency.

Decimal detection tracks the separator and first ambiguous token across
mapped fields during the same pass as conversion. A confirmed setting,
comma delimiter, conventional FRD/ZMA point or a fractional token outside
the grouping pattern supplies context. Matching marks across columns or
repeated fractions in a column support fixed three-place exports. A lone
group-shaped token or a single column of apparent whole thousands stays
unresolved. A five-row preview defers unresolved decisions to full parsing.
Every subsequent mark must agree. No thousands mark is removed.

For a desktop import, optional `MeasurementMetadata.origin` carries a frozen
`MeasurementOrigin` with the original basename, bytes and immutable text
pairs recording the interpretation choices. The source buffer is shared
with the captured input. Existing measurements without a source remain
valid. Copies share immutable measurements until a driver gets a new
definition. Replacing the project needs no separate source registry.

`loudspeakerstudio.models` exposes `AcousticMeasurement` and `ImpedanceMeasurement`.
Each stores its own frequency grid in Hz, levels in dB SPL or impedance
magnitudes in ohms, and optional phase in degrees. These units preserve the
measurement representation before any conversion for simulation. Frozen
objects store samples in immutable byte buffers and expose read-only NumPy
`float64` views. The buffers are private in-memory data, independent of any
future file format.

Samples, angles and distances use `float64` precision. Floating-point inputs
may round during conversion. The precision and range of NumPy `longdouble`
depend on the platform and can match those of `float64`. Integer inputs must
retain their exact value. Reject non-finite inputs, overflow and non-finite
results. Validate dimensions, lengths and physical constraints on the converted
values. Frequencies, impedance magnitudes and distances must remain positive.
Frequencies must still increase strictly, even when rounding would merge two
distinct input frequencies.

Unknown fields remain `None`, including the optional `MeasurementMetadata`,
measurement distance, acoustic angle and `MeasurementPlane`. A missing phase
precludes a nonzero coherent contribution or use as a complete complex impedance.
A measured zero-degree phase is valid data. Compatibility of references across
measurements requires separate checks before simulation.

### Angular batch import

The [acoustic batch API](../user-guide/measurement-import.md#acoustic-batches) in `io`
captures one selection for one driver and one explicit plane. A
`BatchPreview` keeps stable selection indices, paths for review, source
bytes, per-file choices and diagnostics. Corrections reuse the captured
sources. Directory discovery is separate from measurement parsing.

The same single-file parser and domain constructors validate every accepted
entry. The batch checks positions against the selected files and optional
existing measurements. A failure returns diagnostics through
`BatchImportError` without a partial result. On success, `BatchImport.entries`
retains the source associations and settings in angle order.
`BatchImport.measurements` is a tuple of existing `AcousticMeasurement`
objects suitable for `DriverDefinition`. The caller decides how to apply
the new data. No existing driver is changed. Reference compatibility and
coverage requirements for calculations remain separate decisions.

### Project integration and removal

An application `ImportPlan` holds one temporary selection. It merges explicit
shared and per-file choices, then delegates to `io`. The original batch stays
available when a file is unchecked. Filename angles and detected columns
remain provisional. Only reviewed replacements can free existing positions
for validation. Full validation precedes a single `ProjectSession` update.
An identical replacement preserves the previous record and dirty state.

Both Drivers views use the same transaction. An unambiguous selection
with no skipped entries attempts validation before creating a review
dialog. Errors beyond the sample stay attached to the original plan.
Success emits one update for the whole selection. At 256 KiB of included
source data, full validation moves to the existing modal worker with a
500 ms indicator delay. File capture and initial review remain synchronous.
Cancel discards the worker result after validation finishes. The project
update stays on the UI thread after checking the active target and review.

A `MeasurementTarget` binds a project UUID to the exact immutable driver
snapshot, including its UUID. The session checks that target before and
after validation. A sorted table row carries the original acoustic tuple
index or the separate impedance slot. These indices expire with the
snapshot. This also distinguishes repeated occurrences of an unknown
measurement. The UI checks the active driver and tab again after modal
interactions. Removal creates a new definition retaining every other field
and all unselected measurements. Neither operation changes circuit data.

### Driver definitions and measurements

`DriverDefinition()` creates an empty, valid definition with a generated
`definition_id`. Manufacturer, model, classification and notes are optional
text. The domain predicate in models.drivers recognizes Passive Radiator
ignoring case and redundant whitespace. Other classifications remain
electrically eligible. Project snapshots derive assignment conflicts during
reference validation. Commands reject newly incompatible references, while
restoration preserves historical records for explicit repair. Check the
original version before branch reduction, cache reuse or load preparation.
The numerical solver sees only a circuit and resolved impedances and has
no driver catalog. See [assignment rules](../internal/enclosure.md#assignment-rules).

Optional
`ThieleSmallParameters`, acoustic measurements and a single optional
`ImpedanceMeasurement` can be supplied independently. DC resistance never
stands in for measured impedance. Validity does not imply that a particular
simulation has sufficient data.

`acoustic_measurements` takes an ordered sequence and retains its entries in
an immutable tuple. Only a known plane **and** a known angle identify a
position. Reject a repeated pair using exact equality of the stored degree
values. Positive and negative zero coincide within one plane. Horizontal and
vertical zero remain distinct. Retain every partially identified record in
input order without assigning missing coordinates. No angular grid, on-axis
sample or common frequency grid is required.

### Manual Thiele-Small data

The fields follow the [Klippel linear parameter definitions](https://docs.klippel.de/db-lab/latest/transducer-parameter-identification/lpm/lpm.html)
with SI units. For [maximum linear excursion](https://www.daytonaudio.com/images/resources/UM12-22-Review-2.pdf#page=6)
enter the one-way magnitude from rest. No peak-to-peak conversion or excursion
limit calculation is performed.

| Fields | Quantity | Unit |
| --- | --- | --- |
| `fs_hz` | Resonance frequency | Hz |
| `re_ohm`, `le_h` | DC resistance, voice coil inductance | Ω, H |
| `z1k_ohm`, `z10k_ohm` | Optional free-air total impedance magnitudes | Ω |
| `qms`, `qes`, `qts` | Mechanical, electrical and total quality factors | Dimensionless |
| `vas_m3`, `sd_m2` | Equivalent compliance volume, effective diaphragm area | m³, m² |
| `mms_kg`, `cms_m_per_n` | Moving mass including air load, suspension compliance | kg, m/N |
| `rms_kg_per_s`, `bl_n_per_a` | Mechanical resistance, force factor magnitude | kg/s, N/A |
| `xmax_m` | Maximum linear excursion, one way | m |

All fields default to `None`. Use the same finite float64 conversion as for
measurements. Require positive values for resonance, resistance, quality
factors, volume, area, mass, compliance and force factor magnitude. Accept
explicitly reported zero inductance or zero linear excursion as non-negative
magnitudes distinct from unknown values. Reject any nonzero parameter that
rounds to zero in storage. Check fields independently to preserve rounded
specifications. The model never reconciles them on load.
Only [Quick Entry](../science/quick-entry.md) offers explicit adoption of
derived suggestions. Its draft stays outside Project until confirmation.
The session applies creation and assignment together for this path and
library copies. Role checking precedes replacement. Project Drivers edits
nominal rating, rated power, Xmech and displacement in the same SI record.

### Project driver instances

`ProjectDriver(name=..., definition=...)` requires a nonblank display name
and holds the immutable definition directly. Names may repeat. Each new
instance gets its own `driver_id`. Both identifier fields accept non-nil UUIDs
and default to newly generated UUIDs. Use `dataclasses.replace` for edits to
retain identity. Replacing a definition leaves existing references unchanged.
A library copy assigns a fresh project definition ID and can share
immutable measurement objects without copying sample buffers or retaining a
live link to a library entry.

`ProjectDriver.settings` holds an immutable `DriverSimulationSettings`.
Its finite, signed `level_adjustment_db` defaults to 0 dB and is the only
level adjustment for that instance across all versions. This approved
decision supersedes the proposal for per-version gain. The former
`DriverSimulationSettings.polarity` field has been removed. Use the version's
`element_polarity(part)` for the effective polarity of a schematic symbol.

The same project-wide settings hold finite, signed
`time_offset_s` (default 0 s) and optional positive finite `target_distance_m`
in meters. `None` disables correction. The original distance may be unknown.
Only the scope, method and timing implications of distance correction
remain open. No settings are applied to the original data.

### Electrical circuits

`Circuit(nodes=..., components=..., ground_node_id=...)` stores electrical
connectivity. All three arguments are optional. A `CircuitNode` has a
`node_id`. Each component has a `component_id` and a required, nonblank
`reference` such as `R1`. Both kinds of ID default to fresh UUIDs. IDs must
be non-nil and unique across nodes and components in the circuit. Reference
designators are unique even during editing, ignoring surrounding whitespace
and case for comparison. Renaming a component leaves its identity intact.

Each terminal is identified by its component UUID and its positive or negative
role. `positive_node_id` and `negative_node_id` independently hold a declared
node UUID or `None` for an unconnected terminal. Two open terminals have no
connection to each other. On passive parts these roles define an orientation
for reference. Source and driver terminals retain their polarity.

All terminals sharing one node are ideally connected. Use a single node for a
junction, wire or ideal jumper, with no added resistance. `ground_node_id`
selects one declared reference node or remains `None` during editing. Multiple
ground symbols can point to that same node. A source's negative terminal
requires an explicit connection like any other terminal.

The editor attaches symbols to component UUIDs and draws explicit routes
and junctions for a node. A graphical crossing, rotation or overlap
has no electrical effect. An editing operation must explicitly update terminal
assignments to change connectivity. The circuit holds the only electrical
topology. It stores no routing, geometry or second list of connections.

#### Schematic geometry and rendering

The immutable `models.schematic.Layout` belongs to one `CrossoverVersion`.
A component placement uses its component UUID. Each Ground placement has
its own symbol UUID and resolves the version's single ground node. Several
Ground placements can coexist with a wired return. Each explicit junction
has its own UUID, position and declared node. Local identities are scoped
by version, including when a duplicate initially shares immutable objects.

A `Target` combines the local owner and terminal role. Resolve an anchor
from the placement and quarter turn. Its node comes from the circuit and
may be absent. Two open anchors stay distinct at the same position.
A route has its own identity, two targets and ordered bends. Version
construction validates exact component coverage, unique graphical owners,
valid nodes, matching connected endpoints and nonzero orthogonal segments.
Crossing paths never create a junction. The renderer never solves for
connectivity.

`ProjectSession` seeds only a fresh project or blank version. V1 is an
ideal 2.83 V RMS source at 0° electrical phase, drawn at (3, 6) with
90° clockwise rotation. The positive terminal at (3, 4) is open. Both
the negative terminal and Ground explicitly resolve to the reference
node and occupy (3, 8). The initial view retains the extra grid row of
clearance for labels along the upper wire. The negative terminal and
Ground remain separate interaction targets. No
route or redundant marker is needed. The renderer suppresses the marker
only when both position and electrical node agree. This valid editing
state yields an open-terminal diagnostic. Raw model constructors
still support empty circuits. Loading and duplication bypass initialization.

`ProjectSession.set_layout` adopts a validated replacement as one edit.
The Qt-independent `application.schematic` operations construct an immutable
replacement version from the current one. `ProjectSession` applies it once
after circuit, layout and project validation. This gives [project history](../user-guide/crossover-comparison.md#edit-history)
one complete transaction. The simulation
key excludes positions and paths. It omits node declarations used solely
by floating wire anchors. Component terminals, ground, other declarations
and the existing measurement and drive inputs remain in the key. Adding
a free Ground to an existing reference changes only the layout. Attaching it to a signal
node changes the circuit.

Keep existing route identities and targets. At a displaced endpoint, retain
the adjacent fixed point and add one orthogonal elbow if needed. Absorb an
adjacent bend when the endpoint lands on it. Reject collapsed segments,
immediate reversals or invalid geometry atomically. No obstacle avoidance
or general routing is attempted. Deletion keeps unselected routes and
resolves affected nets as described below. Direct Ground attachment is
resolved from the shared reference and negative anchor in placement order.

`ui.schematic_editor.EditorView` draws temporary foreground paths from
symbol types, tracks the pointer offset and submits one edit on confirmation.
Previews never enter the session. A move can validate a disposable candidate.
Focus loss and version changes discard gestures. Toolbar buttons keep Qt's implicit mouse grab and map
screen positions into viewport coordinates after the platform drag threshold.
Secondary presses during the grab rotate the displayed preview through
the same handler as canvas presses. Manual rotation takes precedence
over automatic alignment until placement ends. Only a matching span
can then authorize series insertion.
A valid release and an ordinary placement click share the same confirmation
path. The toolbar-only driver outline omits the leads and polarity mark.

Interactive rotation uses reversible pairs of stored angles. For sources
and drivers, 90° ↔ 180° is the default pair and 270° ↔ 0° the legacy pair.
For passive parts and Ground the pairs are 0° ↔ 90° and 180° ↔ 270°.
Explicit rotation stays within the current pair. The attached Ground follows
the source by the same signed turn. Loading, duplication, translation and
saving preserve all four angles. Terminal roles and electrical polarity
remain fixed. No format migration is required.

`ui.schematic.SchematicCanvas` projects the active version onto a
Qt graphics scene. `schematic_symbols` draws vector paths and upright labels.
`schematic_view` handles zoom and pan. The origin, grid and bounds use
logical coordinates. One stored interval maps to 15 scene units at every zoom. Positive
x runs right and positive y down. At zero rotation positive and negative
anchors are two intervals left and right of the centre. Ground and junction
positions are their anchors. A query returns all interaction targets within
ten logical pixels by Manhattan distance, independent of zoom. No query
changes a circuit. Selection, viewport and hit testing bypass the solver.

On a value edit the canvas compares the previous and current immutable
versions before changing any item. The project, version, layout, theme,
driver names and polarities must match. So must the ordered component
identities and types, designations, states, nodes and connections. An
active editing gesture or open menu takes the full rebuild path. This
also covers structural changes, explicit resets and version switches.

For compatible edits the existing passive or source caption changes in
place. Qt updates its text bounds. The symbol centres or aligns the text
again and retains any ground clearance. The canvas extends the reachable
area for overhangs. DCR, ESR and tolerance edits leave the displayed
nominal value alone. The extra inductor line updates independently,
including the transition to or from a known zero. A selected part still
refreshes the property panel.
Undo and redo use the same path. The [scene tests](../../tests/test_incremental_schematic.py)
compare item identity, geometry and rendered pixels against fresh scenes.

Local QSettings associate logical scene coordinates of the upper-left
viewport corner and scale with the project and version UUIDs. Unsaved
projects and new versions of saved projects keep their views in memory
until saved. Drop deleted drafts from the visit map. Previously saved
IDs can still belong to another copy of a project. Capture visits on
version changes, successful saves and close. Restore after establishing scene bounds and
preserve the corner across subsequent Qt layout and resize passes. Without
a valid preference, start at 100% near the origin with room for negative
legacy bounds. Stored scales are absolute. Preserve compatible scales
exactly, including 1.0, now displayed as 111%. Clamp positive finite
scales outside the range and ignore invalid preferences. No migration
is needed.

[Schematic zoom](../user-guide/schematic-editor.md#zoom-and-navigation) uses the uniform
view transform as the sole scale. Derive the absolute limits (0.225–4.50)
from 0.90 and the endpoints of the immutable 24-level tuple. The toolbar
and modified mouse wheel look up the next level strictly above or below
the rounded readout, avoiding a repeated label after a continuous gesture.
Derive each target directly from the reference scale. Pinch and explicit
fit retain full precision. Zoom preserves the scene point at
the pointer or viewport center within the navigation limits.
Reset anchors the upper-left viewport point at scale 0.90. Given a
scene point S, its desired viewport position P and scale k, the desired
scroll displacement is k × (S − P/k). After applying the scroll limits,
store its nearest integer in the scrollbars and the difference between
that integer and the desired displacement in the transform translation.
The effective displacement retains fractional pixels. Read back the
upper-left point from the full viewport transform for persistence.
See the [offscreen measurements](../internal/history/phase-75-acceptance.md#zoom-measurements).
The toolbar follows scale changes, including layout startup and restore.

For an explicit fit, the canvas combines symbols, their visible caption
rectangles, normal wire strokes and persistent contact markers. The grid,
hover styling and foreground previews are excluded. From the current
upper-left point, divide 95% of the viewport width and height by the
respective positive distances to the right and bottom bounds. Cap the
smaller candidate at 0.90 and clamp to the normal minimum. Fit retains
the corner and leaves the scene rectangle unchanged. Remembering the
resulting transform, viewport and bounds avoids redundant fit operations. Reset and view restoration
can extend the navigation margin. The editable origin and model geometry
stay fixed. No edit, resize or panel change invokes fitting.
The driver path draws upright polarity marks after rotating the leads.
Both Invert and the form use the existing per-symbol session edit.

#### Interactive wiring and editing transactions

The [editor](../user-guide/schematic-editor.md) keeps tool, start target, waypoints,
wire selection, marquee and drag state in the view. The canvas reads
`schematic/movementMode` from the window's QSettings before creating
the toolbar. Only toolbar changes write `keep` or `disconnect`. Option
or Alt changes the effective drag mode separately. Foreground painting
uses layout anchors and shared application geometry. A preview never calls
the session to adopt a project. Selection, navigation and cancelled work
cannot invalidate the simulation. The session adopts one complete replacement
through the existing project validation path. This preserves a single
before/after boundary for Undo and Redo.

`application.wiring` joins explicitly identified targets. A tap consumes
one unambiguous segment or bend, retaining the first route identity and
creating the junction, continuation and branch together. Joining existing
nodes rewrites all affected terminal and junction assignments. Ground wins
a merge. The electrical solver continues to read only the circuit.

Only a new wire gesture invokes `application.wiring.wire_plan`. Preview
and commit resolve the same orthogonal grid path against
`application.route_contacts.Grid`. Split the proposed path in travel
order at explicit terminal, Ground and junction anchors, counting each
bend once. Keep perpendicular crossings without anchors independent.
Reject ambiguous overlaps, duplicate spans, source loops and inferred
component shunts, including those through ideal bypass links. Allow
explicit connections between separate nodes when they do not traverse
both pins of one part or short a source. Normalize only touched contacts
after the merge. Loading a drawing never invokes this operation.

Smart-Guides query the nearest stationary pins in indexed rows and
columns. The canvas refreshes the index with its layout and topology.
Movement feedback supplies the translated anchors. Exclude moving owners
and limit the overlay to twelve lines. Only the view paints guides, behind
connection feedback. The local `schematic/smartGuides` preference defaults
to enabled. Only an explicit toggle writes it.

The view draws one wrapped interaction message at the bottom left in
viewport coordinates. Rejections take priority over instructions. The
status bar and persistent circuit diagnostics remain independent.

Double-clicking a clear wire or empty space records the snapped origin
and whether it is a free start in the view. Commit the tap or free anchor
only with a complete nonzero route. Discard the provisional waypoint from
the first press of a double-click. A free end is an ordinary junction with
one incident leg. Two free ends on a new wire share one distinct node.
Attaching a floating wire to an existing circuit preserves the live node
identity. No extra electrical component or impedance is introduced.

Resolve direct placement from transformed terminal positions. A clear
series insertion has priority. Otherwise accept only unambiguous contacts
on the grid. A direct contact retains both owners and explicitly assigns
the same node at their shared anchor. A segment hit splits the route at
that anchor. For series insertion, the straight section must reach both
pins. Validate the interior separately from the boundary contacts. At
each pin allow a unique continuation, a bend or a contact whose incident
legs all terminate there. Reject unrelated crossings and interior branches.
Retain only nonempty paths outside the pins. A bend at a pin becomes the
end of the remaining path. Reuse the route ID on the first surviving
path. Add direct pin contacts to the post-cut graph before repartitioning
the node. A consumed free end leaves an open pin. There is no ideal edge
through a component.

`application.contacts` groups anchors only within one declared non-null
node at one position. Coincidence alone cannot join nodes. Count incident
wire legs and physical terminals together for branch display. A free end
has one leg, a continuation has two and a visible branch has at least
three contacts. The degree of an electrical node across the whole drawing
does not determine the marker. When previously touching pins move apart
in connected mode, preserve continuity with a real orthogonal route where
needed. The directly grounded source retains its independent reference.

For a cut, check that the old node is explained by explicit routes, direct
contacts and reference connections. Treat Ground placements as contacts
on one reference, including directly grounded source returns. Reject
ambiguous legacy cuts. Traverse the surviving graph separately for each
affected node. Preserve alternative paths and prefer the old identity
for the fixed group. Assign a new node to separated connected groups as
needed and open isolated component pins. Retire emptied affected nodes
except the reference.

`application.schematic` identifies internal junctions by trimming outside
branches from the selected route graph. It translates internal bends and
adjusts moving ends of external routes. Selected wires can move without
symbols by returning orthogonally to fixed contacts. For detachment,
partition the contacts at the original positions before translating the
moving side. Supply free anchors on the appropriate side for cut leads.
Selected and internal wires travel with the group. Stationary arms retain
their paths, even when a shared contact splits into two independent nodes.

After translation and local cleanup, count contacts within the moved
selection. Only exposed pins and single-leg wire ends qualify. Resolve
their snapped positions against the stationary drawing with the same
destination checks as component placement. Exclude protected sources,
coincident moving contacts, internal links and ambiguous crossings.
An arriving wire must have a clear approach to the contact. Decide all
targets before merging any nodes. A single aligned part can still replace
a clear span in series.

For a detached single R, L or C, try an aligned complete insertion
first. On partial overlap, `trim_released_lead` requires a single axial
segment, a one-leg end from this cut strictly between the pins and an
unambiguous destination. Validate both pins before merging. Protect
interior branches and crossings. A pre-existing branch at a boundary
retains ordinary contact behavior. Reuse `_replace_span` for full and
partial spans. A surviving lead can exchange its released tip for the
open pin on the same node. A consumed route goes through the partition
logic, including coincident direct contacts. Reject a passive move
that would put both newly attached pins on the same node. A separate
path in an existing drawing is never silently removed.

The editor resolves idle hover and primary clicks through the same
pin, symbol and route tests. Only the old and new targets need paint
updates on motion. The contact ring stays in the foreground. Selection
changes no circuit membership. See the [move checks](../internal/history/wire-review.md).

For a wire landing on a segment, split that stationary route at the tap.
Redirect each arriving leg to the resolved target, remove its temporary
end anchor and normalize touched continuations. Pins retain their own
identities at shared contacts. The movement function supplies cut and
contact positions for the preview and builds the complete version on
release. Only the final validated version enters the session.

Deletion processes all eligible owners and explicitly selected routes in
one candidate. Before partitioning, redirect each surviving route at a
removed pin to a surviving contact at the same position on the same node.
Otherwise create a junction at that position, shared by the remaining
legs. Retain distinct targets for a loop returning to the same contact.
An unwired direct contact needs no new route or junction.
Normalize only touched anchors in that same transaction. Remove orphans,
keep one-leg ends and required contacts, and combine redundant two-leg
sections in traversal order with their bends and one existing route ID.
Retain an anchor if merging would create a self-loop or exceed format
limits. The schema and solver remain unchanged.

#### Component data

`Component` is the union of the five supported two-terminal types. All
numerical fields follow the shared float64 conversion rules. Positive values
must remain positive. For non-negative magnitudes and percentages, only an
explicit zero may become zero. Optional fields distinguish `None` from zero.

| Model | Required value | Additional fields |
| --- | --- | --- |
| `Resistor` | `resistance_ohm` > 0 in Ω | Use a shared node for a short circuit |
| `Inductor` | `inductance_h` > 0 in H | Optional non-negative DC series resistance `dcr_ohm` in Ω |
| `Capacitor` | `capacitance_f` > 0 in F | Optional non-negative equivalent series resistance `esr_ohm` in Ω |
| `DriverElement` | No nominal electrical value | Optional `driver_id` of a `ProjectDriver` |
| `ACVoltageSource` | Non-negative `voltage_rms_v` in V RMS | Finite `phase_deg` in degrees, default 0 |

An unassigned driver has `driver_id=None`. An assigned UUID still needs
project-level resolution. The element stores no measurement arrays, simulation
settings or substitute impedance. A future calculation must obtain measured
impedance from the referenced project driver.

The independent ideal AC source specifies voltage at the positive terminal
relative to the negative terminal. Phase is relative to the common excitation
reference. A magnitude of 2.83 V RMS is one possible input and carries no
fixed power assumption. No source impedance or transient behavior is modeled.

Each R, L or C stores its own `adjustment_mode`. `ValueAdjustmentMode.FREE`
is the default. `E6`, `E12` and `E24` record an editing preference without
rounding the nominal value, requiring series membership or setting tolerance.
Retain these older fields on disk. The interactive editor uses the global
series choice independently of those per-part fields.

For a nominal value `x` and symmetric `tolerance_percent=p`, the lower and
upper endpoints are `x * (1 - p/100)` and `x * (1 + p/100)`. A missing
percentage leaves the tolerance undefined. Zero means both endpoints equal
the nominal value. Require `0 <= p < 100` because the lower endpoint must
stay positive. Validate both endpoints using exact fractions of the stored
values before rounding each result once to float64. Reject a zero minimum or
an overflowing maximum. This validation applies to the nominal R, L or C
only. DCR and ESR remain independent. No tolerance simulation is performed.

#### Editing and validation

The frozen circuit snapshots the input sequences as tuples and shares
immutable nodes and components. An application can use `dataclasses.replace`
to edit a component while retaining its ID, then replace the circuit's
component sequence. Update related nodes and assignments together in one
replacement to avoid dangling references. The original circuit remains intact.

Structural validation checks types, values, identities and node references.
Empty circuits, unused nodes, missing ground, open terminals, unassigned
drivers and both terminals on one node are valid editing states. Source
connections, measured impedance availability, electrical rules and network
solvability require separate checks before simulation.

## Complex impedance foundations

The public API in `loudspeakerstudio.simulation` evaluates one passive component
or one measured electrical response in memory. It depends only on the existing
models, NumPy and the standard library. No circuit, project or Qt application
is required.

### Electrical convention

Use the time convention `exp(+jωt)`, with `j² = −1` and
`ω = 2πf` in rad/s for frequency `f` in Hz. For voltage and current use RMS
phasors, so the instantaneous voltage is `√2 Re{V_rms exp(+jωt)}`. The source
voltage is measured from the positive terminal relative to the negative
terminal, with phase relative to the
common excitation. For a passive component take reference current into the
positive terminal. The common RMS scale cancels in `Z = V/I`.

| Component | Nominal impedance in Ω |
| --- | --- |
| Resistor, R in Ω | `Z = R` |
| Inductor, L in H, DCR in Ω | `Z = DCR + jωL` |
| Capacitor, C in F, ESR in Ω | `Z = ESR + 1/(jωC) = ESR − j/(ωC)` |

Differentiation multiplies a phasor by `jω`. Applying it to `v = L di/dt`
and `i = C dv/dt` gives opposite reactance signs. Series impedances add.
See [MIT OpenCourseWare, ES.1803, Complex Impedance](https://ocw.mit.edu/courses/es-1803-differential-equations-spring-2024/mites_1803_s24_complex_impedance.pdf#page=5).
These lumped models use constant nominal values. Neither adjustment modes
nor tolerances change them. Only the specified series resistances are modeled.

### Public interfaces

- `component_impedance(component, frequency_hz, *, diagnostics=None)` accepts
  a `Resistor`, `Inductor` or `Capacitor` and a nonempty one-dimensional
  sequence or array of finite, strictly positive Hz values. Conversion uses
  the models' float64 checks, including exact integer conversion. Unlike
  stored measurements, evaluation points may repeat or arrive out of order.
  The output preserves their shape and order.
- `measured_impedance(measurement)` accepts an `ImpedanceMeasurement`.
  Element `i` corresponds to `measurement.frequency_hz[i]` on its original
  grid. Both functions return a new NumPy `complex128` array in Ω.
- An unresolved [automatic resistance](coil-references.md) on an active
  branch raises `missing_dcr`. Keep that state distinct in result keys.
  Resolved construction and provenance have no effect on nominal results.
- Otherwise a missing `dcr_ohm` or `esr_ohm` contributes 0 Ω in this calculation
  only. The component retains `None`. Pass a list as `diagnostics` to
  collect one frozen `SimulationDiagnostic` per successful call that
  assumes zero. Its `code` is `assumed_zero_series_resistance`. It includes
  `component_id`, `reference`, `field` and `assumed_value_ohm`. An explicit
  zero produces the same impedance without a diagnostic. No typical loss
  is estimated.

```python
from loudspeakerstudio.models import Inductor
from loudspeakerstudio.simulation import SimulationDiagnostic, component_impedance

coil = Inductor(reference="L1", inductance_h=0.001)
notes: list[SimulationDiagnostic] = []
z = component_impedance(coil, [500, 1000], diagnostics=notes)
assert notes[0].field == "dcr_ohm" and coil.dcr_ohm is None
```

### Measurement fidelity and numerical limits

For magnitude `M` in Ω and measured phase `φ` in degrees, compute
`Z = M exp(jφπ/180)` by its cosine and sine projections. Missing phase
raises `ValueError`. A measured 0° gives a positive real impedance.
No nominal impedance or phase reconstruction is used. A negative real
part is retained. Faithful conversion alone cannot establish passivity,
calibration quality or physical plausibility. Original samples, metadata
and captured bytes remain unchanged.

Reduce the stored float64 angle modulo a turn and rotate from the nearest
quarter turn. This preserves exact axis directions and avoids large radian
arguments. Wrapped and unwrapped inputs keep their original representation.
Precision already lost in the stored phase cannot be recovered. For subnormal
radians the sine rounds to its argument at float64 precision. Scale the
degree offset by magnitude first in that case.

Split frequency and component value into binary fractions and exponents
before multiplying or taking a reciprocal. Apply the combined exponent
last. This avoids overflow or underflow of an intermediate when the final
reactance is representable. Ordinary float64 rounding still applies,
including reduced precision for nonzero subnormals. Reject reactance
overflow, nonzero reactance rounded to zero or loss of a nonzero measured
projection to zero. A numerical failure raises `ValueError` with the first
affected zero-based index. Invalid grids and missing phase also raise
`ValueError`. Unsupported domain types raise `TypeError`. No partial array
is returned.

The impedance layer performs no frequency alignment, interpolation, extrapolation,
network solving, transfer calculation or acoustic processing. See
[analytical tests](../../tests/test_impedance.py) for reference cases.

## Simulation frequency grid and impedance interpolation

The frequency grid implements the [electrical sampling policy](../internal/product-requirements.md#simulation-and-scientific-accuracy)
in `loudspeakerstudio.simulation`. The API works on in-memory values.
A caller supplies the required measurements explicitly. No topology or
project lookup determines which measurements to include.

### Frequency coordinates

`frequency_grid(minimum_hz=20, maximum_hz=20000, intervals_per_octave=96)`
returns a strictly increasing one-dimensional float64 array in Hz. One
octave doubles frequency, so point `k` for resolution `N` is
`f_min × 2^(k/N)`. Keep regular points below the upper limit and finish
with the exact requested maximum. The last interval may be shorter.
The default grid has 958 points. Both limits must be finite and positive
with the minimum strictly below the maximum.

Compute whole and fractional octaves separately using binary exponents.
Estimate the point count before allocation and check one additional
candidate against the upper limit in Hz to handle rounding near a step.
Reject spacing that produces duplicate float64 coordinates. Resolution
must be a positive integer no greater than 2^53 for exact integer conversion.
`MAX_GRID_POINTS` limits generated grids to 1,000,000 points including
endpoints (8 MB for the final array, plus linear temporary storage).
These computational limits impose no physical measurement cutoff.

### Coverage and explicit reduction

`common_frequency_coverage(required, minimum_hz=20, maximum_hz=20000)`
takes a nonempty sequence of impedance or acoustic measurements. It checks
frequency extents only. Coverage does not establish phase availability,
data quality, or acoustic interpolation rules.

The frozen `FrequencyCoverage` report contains the following fields.

- `requested_hz` is the original pair of requested limits.
- `common_hz` runs from the largest first sample to the smallest last sample
  across required inputs. `actual_hz` intersects that interval with the
  request. Empty intersections are `None`.
- `status` is `full`, `partial`, `single` or `none`. A single point has equal
  lower and upper limits. It can also result from touching intervals.
- `diagnostics` includes a `CoverageLimit` for each measurement imposing
  a tighter lower or upper boundary, including ties. Each identifies the
  zero-based input index, optional original filename, side and frequency.

`report.grid(intervals_per_octave=96, allow_reduction=False)` raises
`ValueError` on incomplete coverage unless the caller explicitly accepts
reduction, including for the default range. An accepted reduction anchors
the grid at the actual lower boundary. A single intersection yields one
coordinate. No overlap always prevents grid generation.

### Electrical interpolation

`interpolate_impedance(measurement, frequency_hz)` accepts one
`ImpedanceMeasurement` and the same positive one-dimensional evaluation
coordinates as `component_impedance`. Its new complex128 array in Ω
preserves target order and repetitions. Validate the entire target range
in Hz before interpolation. Even one out-of-range value raises `ValueError`
with its index, frequency and measured bounds. No extension, clipping,
nearest-neighbor fallback or extrapolation occurs. A one-sample record
supports only that exact coordinate.

Convert the complete original grid with `measured_impedance`, including
its missing-phase and numerical checks. Locate neighbors by binary search
in Hz. Copy exact matches directly from the converted array. For an
interior target `f` between `a` and `b`, the fraction of the interval is

```text
t = ln(f/a) / (ln(f/a) + ln(b/f))
Z(f) = (1 − t) Z(a) + t Z(b)
```

This is linear interpolation of each Cartesian component in log frequency.
Changing log base cancels in the ratio. At 200 Hz between 100 and 400 Hz,
both log distances are equal. Endpoints 4 + j2 Ω and 8 − j2 Ω give 6 + j0 Ω.

Use `log1p` on relative differences for close frequencies and binary
exponents for wide ratios. Absolute logarithms can coincide even when
the frequencies differ. Scale paired Cartesian values by a common power
of two. Evaluate from the nearer endpoint using the smaller log distance
divided by the total distance. This avoids forming a small weight by
subtracting a nearly unit weight from one. The ordinary vectorized path
uses float64 and is subject to rounding.

#### Cancellation and precision

With 100 and 1600 Hz endpoints, 200 Hz gives an exact weight of 1/4.
For real components `2^52` and `−(3 × 2^52 − 2)` Ω the residual is 0.5 Ω.
Replacing the second component by `−3 × 2^52` Ω gives zero. Forming a
midpoint correction from the difference of the rounded log distances
can shift the correction factor from 0.5 to 0.49999999999999994.
Multiplication by the large component difference and subsequent
cancellation can then erase or create a residual.

For each Cartesian component independently, recompute if the result
magnitude is at most 1/256 of the nonzero nearer term. This indicates
loss of at least eight binary digits of scale in the subtraction. The
ratio selects a calculation method and never sets an impedance to zero.
Recompute from the original float64 frequencies and converted Cartesian
samples, including the weights. Earlier measurement and phasor rounding
cannot be reversed.

Use standard-library `Decimal.ln` at 64, 128 and finally 256 significant
digits as needed. Bound each correctly rounded logarithm by its adjacent
decimal values, treating ln(1) as exact. For log coordinates A < X < B,
`(X − A)/(B − A)` increases with X and decreases with A and B. Use those
extrema and exact `Fraction` arithmetic to bound the interpolated component.
Accept matching float64 roundings when the interval excludes zero.

For exact cancellation or a rounding tie, test a rational weight p/q
in lowest terms by verifying `(f/a)^q = (b/a)^p` exactly. The reduced
numerator of b/a must then be a q-th power of at least 2, which bounds
the denominator search. Only a verified weight permits an exact zero
from this fallback. Raise `ValueError` for unresolved precision or a
nonzero component lost to zero at final scaling. Many cancellation cases
cost more than ordinary vectorized interpolation.

No magnitude or phase interpolation, unwrapping, reconstruction, smoothing
or passivity correction is performed. Preserve negative real parts and
mathematical zero. An interpolated zero does not establish an ideal short.
The electrical network solver rejects zero driver impedance. Straight segments
in the complex plane can reduce magnitude or miss features between
widely spaced samples. A finer evaluation grid adds no measured information.

Evaluate analytical components directly on the selected grid. For example,

```python
from loudspeakerstudio.models import ImpedanceMeasurement, Inductor
from loudspeakerstudio.simulation import (
    common_frequency_coverage,
    component_impedance,
    interpolate_impedance,
)

record = ImpedanceMeasurement([100, 400], [4, 8], [0, 0])
report = common_frequency_coverage([record])
assert report.status == "partial" and report.actual_hz == (100, 400)
hz = report.grid(intervals_per_octave=1, allow_reduction=True)
driver_z = interpolate_impedance(record, hz)
coil_z = component_impedance(
    Inductor(reference="L1", inductance_h=0.001, dcr_ohm=0), hz
)
assert driver_z.tolist() == [4, 6, 8]
```

[Grid tests](../../tests/test_frequency.py) and [interpolation tests](../../tests/test_interpolation.py)
cover numerical boundaries and analytical references. At 400 Hz, ideal
inductive and capacitive examples with 1 Ω reactance magnitude have absolute
interpolation errors of 1.125, 0.25 and 0.025 Ω for endpoint pairs
100–1600, 200–800 and 320–500 Hz respectively. These examples illustrate
sampling dependence and do not bound errors for arbitrary loads.

## Electrical network solver

The [network solver](../science/network-solver.md) accepts an existing circuit, an
explicit Hz grid and resolved driver impedances by component UUID.
`simulation.network` validates connectivity and publishes immutable RMS
results. `simulation._mna` assembles and solves bounded batches with
independent voltage-source constraints and numerical checks. The caller
retains measurement selection, coverage and interpolation diagnostics.

## Single-input electrical response

[Electrical analysis](../science/electrical-response.md) consumes a validated `NetworkResult`
through `simulation.electrical_response`. The solver carries driver component
UUIDs alongside branch data. Post-processing uses the solved differential
voltages and source current directly and publishes immutable driver voltage
ratios and system input impedance. It requires no topology or project lookup.
Each result retains the immutable circuit used by the solver.

## Individual acoustic responses

[Acoustic response analysis](../science/acoustic-response.md) resolves a component against the solved
circuit and an explicit project version. The Qt-independent simulation
layer aligns one recording and applies its electrical transfer and driver
settings. Calibration, measurement voltage and phase interpretation are
explicit calculation inputs. No import or UI state is consulted.

## Coherent acoustic summation

[Coherent summation](../science/acoustic-summation.md) consumes a solved single-source response
and caller-supplied reference information keyed by original recordings.
`simulation.coherent_sum` selects one measured direction, computes each
acoustic response once and returns immutable component and total responses.
A blocked sum carries structured findings without a partial total.
Reference declarations belong to the simulation call and result.

### Derived on-axis delay

The [delay calculation](../science/group-delay.md) is downstream of coherent summation.
`application.delay` supplies the published 0° complex total and active
filtered contributions with their own coverage and timing evidence.
`simulation.group_delay` differentiates the actual complex response without
Qt or project dependencies. `ui.delay_results` shares one synchronous
derivative and one display curve per requested path in the current
publication. A new publication invalidates both. Removing the last
instance releases the data. `ui.delay_diagram` owns local visibility,
inspection and the time view. These controls never call the solver.

`simulation.minimum_phase` contains the separate scientific reference
and excess calculation. The research adapter imports it only on an
explicit scientific call. The live diagram has no transform worker,
queue, reconstruction cache or fallback. See the [limitations](../science/group-delay.md#boundary-experiments).

### Future Phase Source

The approved [driver property](../internal/product-requirements.md#future-driver-phase-source)
belongs upstream of filtering and summation, on the driver instance in
each version. A future schema migration may be needed. Version duplication
must copy the selection independently. Preserve recordings, measured defaults
and reversible switching. Reuse the reconstruction on original magnitudes
only after validating its suitability for this different purpose.

Keep phase-dependent operations unavailable when required phase is missing.
Resolve measured propagation, time references and acoustic center offsets
explicitly before enabling reconstruction. Independent reconstruction can
destroy inter-driver alignment.
Investigate explicit timing controls or reference metadata, consistency
across angles and how to avoid double-applying delays. Preserve polarity
and independent timing and distance settings. Quantify changes to crossover
sums and directional radiation. Include source choice, references and
reconstruction provenance in invalidation of all affected results.
This extension remains outside conventional Group Delay.

## Project data and ownership

Represent these distinctions in `models` independently of the storage schema.

| Scope | Data |
| --- | --- |
| Project | Stable project UUID, name, optional notes, driver instances, shared definitions, original measurements, metadata and Thiele-Small parameters, ordered crossover versions, active UUID and next number |
| Crossover version | Stable UUID, assigned number, name, circuit including connectivity, values, tolerances, adjustment modes and driver assignments, symbol polarities and legacy driver defaults |
| Project driver instance | Level adjustment and manual time offset shared across versions, provisionally also target distance |
| Diagram instance | Local axes, visible curves, legend and display options. Smoothing remains future work |

The [diagram layout packages](../internal/product-requirements.md#diagram-configuration)
leave numerical results independent of workspace geometry. Retain the
[header controls](../user-guide/diagram-headers.md) and exclude them from header gestures.

- **7.4-C** maps six logical positions to the eight graphical choices.
  Keep hidden slots and type selection independent. Keep temporary
  maximization in memory separately from the saved 1 × 1 choice. Restore via double-click, context
  menu or Escape. Leave the editor active. Pin the header below navigation
  and constrain only the chart toward 4:3. Retain linked axes and inspection.
- **7.4-D** keeps title-based selection and adds adjustable splitters.
  Persist layout, assignments, individual display preferences, hidden
  configurations, splitter proportions and [synchronization choices](../internal/product-requirements.md#synchronization)
  locally across restarts. Scope reset to the selected layout's proportions. Keep the
  fixed position limit and avoid unrestricted docking. Revisit diagram
  drag and drop only after external Alpha feedback.
- **7.4-E** shares data across views, coalesces resize work, bounds
  high-DPI raster resolution and caches, and drops inactive images.
  Preserve scientific sampling and Turbo. Compare the same two-, three-
  and four-way workloads with and without visible sonograms.

Keep electrical connectivity independent of drawing coordinates. The solver
must be able to use the connections without interpreting wire crossings,
symbol positions or Qt objects. Duplicating a version must isolate its
editable circuit data while preserving access to shared project measurements.

### Interactive Numeric Input Fields

[NumericEdit](../../src/loudspeakerstudio/ui/numeric_edit.py) is a local
QLineEdit for [7.4-F](../internal/product-requirements.md#interactive-numeric-input-fields).
It emits a signed count and a Shift flag. The only modes are regular
and coarse. The owner supplies the field policy and publication callback.

- Apply the [focus rules](../internal/ui-design-guidelines.md#interactive-numeric-input-fields)
  locally. Rebinding checks the session's simulation instance, version
  and component, even when reopening the same project. Button and scroll
  area tab focus prevents a click from first committing a draft.
- Use one [Qt wheel delta](https://doc.qt.io/qt-6/qwheelevent.html)
  per event. Prefer logical pixels for phased gestures, touchpads and
  pixel-only input. An unphased mouse can report estimated pixels, so
  prefer its wheel angle when available. Numeric fields use 20 logical
  pixels or 120 angle units per step. Native checks confirmed this
  field sensitivity on Apple Silicon macOS. Preserve Qt's direction
  and accept horizontal redirection with Shift.
- Accumulate exact fractions of a step without a timer. Keep the remainder
  across ordinary updates, zero movement, changes in delta units and
  same-component refreshes. Discard it on reversal or a step mode change.
  Phased updates require a local begin, which can have zero displacement.
  End and marked momentum clear the stream. Qt cannot distinguish
  unmarked inertia from deliberate updates with identical event data.
- [Component Properties](../../src/loudspeakerstudio/ui/component_properties.py)
  sends one or five preferred steps per increment through the existing
  schematic command. For DCR, ESR and source voltage,
  [component fields](../../src/loudspeakerstudio/application/component_fields.py)
  adds the physical increment in decimal display units. The usual field
  parser converts to SI and the model validates the full replacement.
  A changed project triggers one session notification per accepted event.
  NumericDraft groups the native QLineEdit undo records within one
  unconfirmed value. It also covers custom tolerance without adding
  stepping there. Confirmation, cancellation and rebinding clear the
  draft records. Only a confirmed change hands focused shortcuts to
  the main window's project history. New input returns them to the
  field. Ordinary text editors retain native shortcut handling.
- Keep simulation independent of Qt and input devices. Reuse bounded
  live work scheduling, safe coalescing, rejection of stale publications
  and error recovery. Complete the last accepted state even when earlier
  calculations are skipped. Future [Enclosure fields](../internal/enclosure.md#interactive-numeric-input-fields)
  use the same contract with their own physical constraints.

### Project interface

`loudspeakerstudio.models.Project` is the authoritative in-memory project state.
`Project()` creates a fresh non-nil `project_id`, the name `"Untitled"`,
`notes=None`, no drivers and an empty, active `Version 1`. No file is needed.
Pass `name` and optional text `notes` at construction or use `rename(name)`
and `with_notes(notes)` later. Names must contain a non-whitespace character.
Both fields preserve supplied text. Pass `None` to clear the notes.

The application can read `project.name`, `project.drivers`,
`project.crossover_versions.versions` and `project.active_version.circuit`.
Each edit returns a new frozen project with the same UUID. The application
can adopt the returned value after validation succeeds. A rejected edit leaves
the previous project intact. No application services are needed for editing.

#### Driver ownership and resolution

The project snapshots the ordered driver sequence as a tuple. Use
`add_driver(driver)`, `get_driver(driver_id)`, `rename_driver(driver_id, name)`
and `update_driver(driver)`. Adding requires a unique driver UUID. Updating
matches an existing UUID and preserves its position. Operations that look up
an unknown driver or version raise `KeyError`.

To replace a definition, pass `replace(driver, definition=new_definition)`
from `dataclasses` to `update_driver`. Only that instance changes, even when
others share the previous definition object or definition UUID. A definition
UUID does not imply synchronization. Each referencing version sees the new
definition through the driver UUID. Older project states retain their original
definitions and immutable measurement buffers.

`set_driver_settings(driver_id, settings)` replaces the project driver's
settings across versions. `resolve_driver(driver_id, version_id)` requires
both IDs to exist, even when the driver has yet to be placed. It returns an
immutable `ResolvedDriver` with the current `driver` (including `definition`
and `settings`) and that version's default `polarity` for the driver.
Missing entries resolve to normal. During acoustic evaluation resolve
the individual symbol's effective polarity before applying its sign. Resolve again after edits. This derived view is never
stored in the project and applies no corrections to measurements.

#### Version edits and reference checks

`Project` delegates `create_version()`, `duplicate_version(version_id)`,
`activate_version(version_id)`, `rename_version(version_id, name)`,
`delete_version(version_id)` and `update_version(version)` to
`CrossoverVersions`. Use `set_circuit(version_id, circuit)` to replace only
the circuit and `set_polarity(version_id, driver_id, polarity)` to set one
explicit polarity. These operations preserve the collection's numbering
history and selection rules.

Construction and every edit check all versions, including inactive ones.
An unassigned `DriverElement` with `driver_id=None` is valid. An unknown
assigned UUID or explicit polarity for an unknown driver raises `ValueError`
with the version, reference and missing UUID. A driver may still lack
measurements, phase or parameters. Structural validity permits unfinished
circuits and makes no guarantee about simulation readiness.

**Current removal policy.** `versions_using_driver(driver_id)` returns each
referencing version once, in collection order. `remove_driver(driver_id)`
rejects removal while any circuit assignment or explicit polarity remains,
including an explicit normal entry. To release a driver, explicitly reassign
or unassign its elements and remove its entries from `driver_polarities`
using `update_version`. Removing the last reference leaves the driver in the
project until explicitly removed. The future UI workflow remains open.

### Crossover version management

`CrossoverVersions.initial()` creates and activates an empty `Version 1`.
The ordered collection requires at least one `CrossoverVersion`, unique
non-nil version UUIDs, unique positive integer numbers and exactly one
`active_version_id` pointing to an existing version. `next_number` is a
positive integer greater than every assigned number. Booleans and floating
values are invalid numbers. Restore the counter explicitly with the ordered
versions and active UUID. It cannot be inferred from remaining versions
after a deletion.

- `get(version_id)` and `active_version` retrieve versions. `activate(version_id)`
  changes only the selection. Operations on an unknown UUID raise `KeyError`.
- `create()` and `duplicate(version_id)` append and activate a new UUID, assign
  `next_number`, name it `Version N` and advance the counter. Only duplication
  carries over a circuit and polarity entries.
- `rename(version_id, name)` accepts repeated names and preserves the exact
  text if it contains a non-whitespace character. Names never select a version.
- `update(version)` replaces the version with that UUID in place in the order
  and rejects a changed number. To edit a circuit, pass a copy made with
  `dataclasses.replace(version, circuit=edited_circuit)`. Editing an inactive
  version leaves the active UUID intact.
- `delete(version_id)` rejects deletion of the last version. Removing the active
  version selects the preceding entry, or the next entry when removing the
  first. No other deletion changes the selection. Neither deletion nor renaming
  changes assigned numbers or the counter.

Each operation returns a new validated state. Input sequences become tuples.
Failed operations leave prior states intact. A duplicate may share the
immutable circuit and polarity entries until an edit replaces them. Duplication
retains component and node UUIDs, including terminal and ground references.

These UUIDs are local to each version. For editing, selection and comparison,
identify components by `(version_id, component_id)` and nodes by
`(version_id, node_id)`. Native persistence restores references within
the owning version and keeps objects with matching local IDs in different
versions distinct. Simulation caches must respect the same scope and account
for changes to simulation inputs even when the IDs stay the same.

`DriverPolarity(driver_id=..., polarity=...)` stores a `Polarity` value for
one non-nil project driver UUID. Each version accepts at most one entry per
driver. `version.polarity_for(driver_id)` returns `Polarity.NORMAL` when absent.
`versions.set_polarity(version_id, driver_id, polarity)` changes only that
entry. A nullable `DriverElement.polarity` overrides that default for one
component. Null preserves legacy inheritance. New placements start normal,
and reassignment preserves the effective symbol polarity. Duplicating a
version copies these choices with the circuit. The terminal assignments
in the circuit remain independent of this
setting. A standalone version can contain unresolved IDs. Adding it to a
project requires every assigned ID to resolve to a project driver.

### Required integration tests

All five cases are implemented and passed locally in
[`tests/test_project.py`](../../tests/test_project.py). Run them independently
with `python -m pytest tests/test_project.py -k test_integration_`.

1. Change a project driver's level after duplicating a version. Verify that
   every version referencing the driver resolves the new level.
2. Set opposite polarities for the same driver in two versions. Verify that
   changing its shared level preserves both polarities and that neither edit
   alters the original measurements.
3. Give two project drivers the same definition. Verify that changing one
   driver's level leaves the other's level unchanged.
4. Create, duplicate, activate, rename and delete versions. Verify that driver IDs,
   settings, definitions and original measurements remain intact, including
   after removal of the last version referencing a particular driver.
5. Detect unknown driver IDs in circuit assignments and polarity entries at
   the project boundary while allowing intentionally unassigned driver elements.

## From import to display

The desktop supports import, review and display of original measurements.
The application invokes the network solver for the active version and
provides system impedance and supported acoustic curves to the desktop.
The Library shares the measurement review and display path.

1. The UI supplies the file selection and measurement plane. `application`
   asks `io` to parse and validate external data. Present the interpretation
   for review, including uncertain columns, angles and conflicts. Preserve
   the original source data and the confirmed interpretation in the project.
   Adding a library driver instead copies the required data into the project
   through `application`, with no lasting dependency on the library.
2. For each requested calculation, `application` gathers the relevant circuit,
   measurements and simulation settings. It coordinates automatic updates
   after valid input changes and schedules expensive work outside the GUI
   thread. Keep thread management out of numerical algorithms.
3. `simulation` performs electrical and acoustic calculations, including
   phase handling, frequency alignment and supported derived metrics.
   Return unsmoothed results and report insufficient or incompatible inputs.
   Keep scientific calculations out of the editor and diagram code.
4. `application` shares results across diagrams using the same inputs.
   Keep results for different versions and tolerance cases distinguishable.
   Reuse valid results when a view changes. A comparison or tolerance overlay
   may need additional calculations if the requested results are unavailable.
5. `ui` handles layout, interaction and display-only transformations such
   as smoothing. Each diagram can render the same results differently
   without modifying them or feeding display values back into calculations.

Simulation functions take explicit in-memory inputs and return data. They
must run without Qt, a display, application state, a database or filesystem
access. Convert units at input and output boundaries. Use SI units internally
and document any numerical exceptions, phase conventions and amplitude
definitions.

## Cross-platform design

Target macOS on Intel and Apple Silicon, Windows and Linux. Use `pathlib` for
paths and isolate platform-specific directory selection from the models and
calculations. Keep display scaling and theme handling in `ui`. Verify each
target separately before claiming support.

## Enclosure studies and cavity analysis

[DesignBrowser](../../src/loudspeakerstudio/ui/analysis.py) shares the
project column and driver delegate between Simulation and Resonances.
Variant order, active chamber and visible UUIDs have different lifetimes.
Simulation order, visibility, colour and RMS voltage are project data.
Selection alone creates no edit. The project's embedded definition is
authoritative for calculation. A net-only study reuses Variant and Chamber
with [schema 16](project-format.md#schema-16) state. Copying an acoustic
study allocates a different rank and fresh identities. A cabinet handoff
also clones driver definitions and captures drive. It remains editable
in construction after deleting or changing the source. It is an initial
copy, with no Update Target command or independent construction optimizer.

[Comparison](../../src/loudspeakerstudio/application/study.py)
reuses the response path for additional visible chambers. Its result key
includes effective volume, resolved port, electrical conditions, driver
definitions and geometry validity. Selected results come from the live
editor. Simulation uses only live variants. The
window never adds unrelated systems acoustically. Duplicate uses the
existing variant copy with remapped placement IDs. No extension changes
target as a side effect.

[SimulationPlots](../../src/loudspeakerstudio/ui/enclosure_layout.py)
imports missing local chart preferences once, retaining explicit Simulation
settings. Analysis split weights map to the visible columns only. A
retired MODES, COUPLING or SHAPE assignment falls back to a supported
slot on first use of that principle. The original Analysis keys remain.
A single result retains the same physical pens as Cabinet Designer.
Comparison pens use stable rank, colour and source pattern. Labels use
the current variant name. Plot position and chamber UUID key the local
source toggles. The [row allocator](../../src/loudspeakerstudio/ui/marker_rows.py)
orders nearby roots by frequency and tries whole groups above then below.
The live plot reserves trace pixels and the legend. Vector export tests its
own transformed strokes. On tight plots keep the largest clear subset.
The standard export dialog captures current samples and axes, or paints
resolved stock. PDF retains vector primitives.
The shared grid remembers its theme when recreating panels.

[Resonances](../../src/loudspeakerstudio/ui/resonances.py) uses the same
session selection as Cabinet Designer. Variant and chamber UUIDs change
together. Only the selected physical chamber supplies bands and response.
[Placement](../../src/loudspeakerstudio/application/position_study.py)
validates cutouts, neighbours, stock and chamber ownership and prevents
a duct changing panel thickness. [Drawing](../../src/loudspeakerstudio/ui/modal_field.py)
reuses the cabinet camera and projections. A drag updates position controls
without publishing intermediate projects. A valid release records one
enclosure command. Undo and save use ordinary project state.

[Physical geometry](../../src/loudspeakerstudio/application/cavity.py)
supplies clear extents. The Qt-free [rectangular solver](../../src/loudspeakerstudio/simulation/modes.py)
retains full degenerate subspaces and aperture projections for scientific
checks. [Frequency bands](../../src/loudspeakerstudio/simulation/resonances.py)
cache bounded sets of cavity and duct frequencies. [ModePlot](../../src/loudspeakerstudio/ui/mode_plot.py)
adds the display envelope to standard result layers and exposes exact
roots to the tooltip. The lower plots ignore band-only changes. No
display quantity is sent back to the acoustic model. See [model limits](../science/internal-modes.md)
and [native design rules](../internal/ui-design-guidelines.md#native-workspace-review).

## Session state and comparisons

`application.editing.State` pairs the immutable project with tuples of
measurement declarations and scoped decisions. History, temporary reference
and recovery share this value representation. Each recipient reconstructs
its own mutable simulation context. The 100-operation history records
version IDs on both sides of each transaction and a unique revision for
save tracking. Presentation changes stay in the window or local settings.

`simulation.topology.electrical_circuit` contracts ideal bypasses and
removes open branches before driven-path filtering. The model retains
the original drawing and component IDs. The network solver still checks
shorted sources and numerical acceptance on the projected circuit.

`ui.comparison` schedules at most three desired publications and one
running worker. It compares version content, assigned drivers, declarations,
decisions and visible demand before reuse. Only a job still owned by a
current slot can publish. The worker receives immutable inputs and returns
array descriptions without accessing widgets. Plot layers and inspection
share the same curve objects. `simulation.sonogram.Difference` evaluates
both fields on the requested grid. The existing bounded raster pipeline
normalizes the difference by its zero-angle row, algebraically equivalent
to subtracting the separately normalized fields on finite support.

Recovery uses a separate worker, a per-session file lock and a short
publication lock shared with retirement. Only the submitted revision is
acknowledged. The [lifecycle](../user-guide/crossover-comparison.md#automatic-local-recovery)
uses the same project codec as manual saves.

## Diagram legends and output

Each line shell owns a legend widget and one Legend submenu.
PlotCache stores the plot and its entire widget subtree. A legend
inside that viewport could move without changing the displayed pixels.
The live key now sits beside the cached plot, like the inspection
overlay. Map viewport bounds into panel coordinates on moves and
resizes. During drag, move the measured widget and let Qt repaint
the new and exposed regions over the cached data. A signature of
text, style and visibility avoids rebuilding samples when
only numerical data changes. The same stroke descriptions drive screen
and output. The live plot uses cosmetic strokes for its data transform.
Output scales strokes with the document. The interactive Automatic key
groups visible layers by source and channel. Always Show and the scrollable
detail list use individual entries. Neither grouping nor the overlay's
relative anchor is an input to export.

[Graphics export](../user-guide/export.md) uses live publications for mounted active
plots. For other sources, `ui.export_results` runs the conventional solve
on a detached simulation and creates a private diagram workspace with
temporary presentation settings. Its ResultsController needs neither
a schematic nor measurement controls. Only requested types subscribe
to ordinary, delay, spatial, comparison and sonogram results. One
version solve and one private presentation are retained per dialog.
Selection changes invalidate the preview. Closing stops publication.

The exporter captures the visible layers, projected
ordinate samples, units, ranges and geometry in `ui.export_chart`.
`ui.graphics_export` composes that data or a private, settings-free
schematic scene. A single worker renders diagram previews into bounded
images. A revision check discards obsolete previews. The preview and
file use one final-size chart plan per diagram. The export-only
`ui.export_legend` checks projected segments and isolated markers against
padded text and sample bounds. `ui.export_extrema` shares sample
selection with interactive inspection, filters the primary magnitude by
frequency and reserves marker and label geometry. Only Automatic PNG
can grow a row for an outside legend. Other shapes share a fixed frame.
A uniform transform centers that frame in the PDF printable area.
Geometry changes reuse the existing scientific publications. Widget access and
final file output stay on the GUI thread. Sonograms reuse the existing
adaptive grid, masks, palette and contours. The Qt-free `application.bom`
uses stored SI specifications and structural source paths before ideal
overrides. The PDF presentation in `ui.bom_pdf` shares schematic SI
prefixes, paints the whole paper and reflows within its margins. The
preview renders these same PDF bytes. Both exporters use `ui.export_output` for checked encoding
and atomic replacement. Neither needs a project schema revision.
Stable IDs in `export/graphics` and `export/bill` are independent of
translated captions and item order. Compatible earlier caption keys
remain a read fallback until an explicit change or reset.

## Native project persistence

[Schema 4](project-format.md#schema-4) adds passive state overrides.
All-active projects without individual horizontal settings keep schema 3.
[Schema 5](project-format.md#schema-5) stores a per-driver horizontal
policy. The [spatial planner](../science/live-spatial.md#driver-symmetry) supplies
original complex responses at derived positions before summation.
The system horizontal option remains local for legacy systems.

[Schema 3](project-format.md) adds independent driver symbol polarity to
portable `.lss` snapshots. The reader retains schema 2 drawings and accepts
schema 1 projects without drawings.
`application.project_files` maps project-scoped simulation declarations
and confirmations to the neutral snapshot in `persistence.project`.
The storage layer imports only domain types from the project. Its explicit
schema separates graph reconstruction, measurement buffers and ZIP safety.
The application rebuilds valid reference scopes in a fresh workspace.
The low-level file API performs no calculations or live session edits.
`ProjectSession` adopts a validated load or associates a saved file only
after success. Its change notification drives the desktop refresh.

Keep projects and user libraries available offline. SQLite is the planned
storage engine for local libraries. Keep database queries, transactions,
schema versions and migrations within `persistence`. External format changes
should affect `io` independently of native project storage.

Use the [project contents and restoration requirements](../internal/product-requirements.md#projects-and-external-data)
as the contract for native persistence. Store shared data at project scope
without unnecessary per-version copies. Keep application preferences separate.
The versioned ZIP contains JSON, binary64 measurements and optional original bytes.

Validate stored and imported data before use, including internal references
and format compatibility. Never execute content from a file. Saving must
protect a previously valid project against failed writes. Document which
simulation-engine versions can reproduce saved projects.

## Testing

Follow the [local setup](setup.md#local-development) and run
`python -m pytest` from the repository root. The initial tests import each
package and check the modules loaded by importing `loudspeakerstudio.simulation`
in a fresh interpreter. This check covers startup imports only.

As features are added, test each responsibility separately.

- Test models and calculations without Qt. Document the equations, sources
  and assumptions behind each algorithm. Use independently derived reference
  values, explicit tolerances, boundary cases and invalid inputs.
- Test application workflows with in-memory data. Exercise persistence and
  file conversion with temporary files and databases, including round trips,
  malformed input, failed saves and schema upgrades. Reopen projects without
  their source files or library and check version isolation and numbering.
- Check that display-only changes preserve shared results and do not repeat
  existing calculations. Test electrical connections independently of layout.
- Use pytest-qt for interaction and rendering checks. Run integration tests
  on each target platform and record which environments were verified.

## Publishing a project change

1. Read and resolve into temporary state. Reject invalid legacy geometry
   before replacing the session. Use the same required schema for writing
   and for deciding whether overwriting requires confirmation.
2. Preflight the prospective snapshot against [archive limits](project-format.md).
   Install identity, migration protection, selections and history before
   notifying observers. A hidden enclosure page may render the selection
   but cannot choose a different design during initialization.
3. For linked editing, compare the immutable library draft with the edit
   at field level, then apply those differences separately to each copy.
   Check conflicts and validate the anticipated project before writing.
   Recheck the target after modal interaction. Library revision and
   generation guard persistent writes. The library transaction and the
   project's undo history have independent lifetimes.
4. For a whole library import, verify the staged snapshot again inside
   the source read transaction used for transfer. Include indexed fields,
   records and attachments. Roll back incomplete destination changes.
   A content digest detects changes since staging. It cannot certify
   the origin of the input.
5. Associate each displayed result with the selected construction.
   A failed modal enumeration invalidates that layer. Publish valid
   layers for the current design and an actionable diagnostic. A missing
   extension target disables its link while retaining recovery data.

See [measurement evidence](../science/audit-measurements.md) and
[geometric and numerical boundaries](../science/audit-enclosures.md).
Scientific calculations remain independent of Qt.

### Replaceable menu ownership

Use `ui.submenus.add_submenu` to parent dynamic submenus explicitly.
When rebuilding an owned command tree, `clear_commands` clears each
owned level before deferred deletion. Keep shared direction actions with
their original group. The permanent root action survives. Check both
native destruction and release of invalid Python wrappers while the
window stays open. Export dialogs use receiver slots for the three
connections with measured retention after repeated open and close.
