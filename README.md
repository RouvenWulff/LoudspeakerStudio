<p align="center">
  <img src="assets/logo.png" alt="LoudspeakerStudio Logo" width="700">
</p>

# LoudspeakerStudio

### Loudspeaker Engineering Software

LoudspeakerStudio is a cross-platform desktop application for
loudspeaker design, simulation and optimization.

## About the Project

LoudspeakerStudio is a personal passion project, developed primarily
for my own use and driven by my interest in loudspeaker
engineering, acoustics and technology.

In the interest of full transparency, LoudspeakerStudio is a vibe
coding project. With no formal software development background,
I am building this application using AI-assisted development,
primarily with OpenAI Codex.

The project is also an exploration of what can be achieved
by combining domain knowledge, curiosity and modern AI
development tools.

## Target Platforms

- macOS
- Windows
- Linux

## Technology Stack

- Python
- PySide6 / Qt 6
- NumPy
- SciPy
- PyQtGraph
- SQLite
- pytest

## Local development

The initial environment was verified on Intel macOS 15.5 (x86_64) with
CPython 3.13.3 and pip 25.1.1. From the root of the
[LoudspeakerStudio repository](https://github.com/RouvenWulff/LoudspeakerStudio)
on macOS, run

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install --only-binary=:all: --group dev
python -m pip install --editable .
python -m pip check
python -m pytest
```

[Dependency groups](https://pip.pypa.io/en/stable/user_guide/#dependency-groups)
require pip 25.1 or later. If needed, run `python -m pip install --upgrade pip`
inside the activated environment before installing the group.
The `dev` group includes `runtime`. Use `--group runtime` alone to omit
development tools. The editable install links the `loudspeakerstudio` distribution to
[`src/loudspeakerstudio/`](src/loudspeakerstudio/) so Python source changes take effect
without reinstalling. Refresh the editable installation when project
metadata such as the version changes. Install the dependency group separately
as shown above.
Git ignores `.venv/`.

See the [architecture guide](docs/architecture.md) for package responsibilities,
allowed imports and the testing strategy.

| Group | Verified direct dependencies |
| --- | --- |
| Runtime | PySide6 6.12.1 (Qt 6.12.1), NumPy 2.5.5, SciPy 1.18.1, PyQtGraph 0.14.0 |
| Development tools | pytest 9.2.0, pytest-qt 4.5.0, Ruff 0.17.7, mypy 2.4.1 |

[`pyproject.toml`](pyproject.toml) pins these eight versions and configures
pytest, Ruff and mypy. Indirect dependency versions may change on reinstall.
The selected PySide6, NumPy and SciPy wheels target macOS 14 or later.
At the earlier Intel checkpoint, all 2,065 tests passed on macOS with
Qt offscreen, warnings treated as errors and no skips. The owner completed native visual and functional
acceptance of Phases 6.4 and 6.4.1, the optimized Measurement Cursor,
diagram-specific Data Tips and curve highlighting on the Intel iMac.
On the Apple Silicon MacBook Air, the owner accepted Phases 7.3-A.1
through 7.3-A.3 and the [current balance correction](docs/current-balance.md).
See the
[combined validation and handover](docs/development-status.md)
for Spinorama coverage, remaining platform checks and the deferred
systematic comparison.
See [Continuous integration](#continuous-integration) for CI coverage.

In [VS Code](https://code.visualstudio.com/docs/python/environments), open
the repository with the Microsoft Python extension enabled. Press
`Cmd+Shift+P`, run `Python: Select Interpreter` and choose
`.venv/bin/python`. Open a new terminal and run
`python -c "import sys; print(sys.executable)"` to confirm the path.

## Launch the development application

After the editable installation above, run this command from the repository
root on macOS or Linux.

```sh
.venv/bin/python -m loudspeakerstudio
```

In Windows PowerShell, run `.\.venv\Scripts\python.exe -m loudspeakerstudio`.
Keep the repository's `assets/logo.png` in place.

On macOS, the development command can show **Python** in the native
application menu. The interpreter runs inside `Python.app`, and
[Qt reads the menu name from the host bundle](https://github.com/qt/qtbase/blob/v6.12.1/src/plugins/platforms/cocoa/qcocoahelpers.mm#L168-L183).
The [About action](https://doc.qt.io/qt-6/qaction.html#MenuRole-enum)
remains in that menu and opens LoudspeakerStudio's build information.
Reliable native naming requires a dedicated LoudspeakerStudio app bundle.
The development launch does not require changes to the interpreter.

The application starts in **Drivers** with no drivers and Version 1.
In **Crossover**, new designs contain a 2.83 V RMS source with its negative
terminal connected to Ground. The positive terminal is open.
Use **File** to start, open, save or rename a project. Use the version selector and **Version** menu
to switch, create, duplicate, rename or delete crossover versions. Drag the
dividers to resize panels. Crossover initially divides the available
width 40% for editing and 60% for diagrams. Both workspaces remember
manual divider positions on this computer across projects and restarts.
**View** controls Crossover's properties area,
the active workspace's layout reset and **Appearance**. **System Default**
follows the desktop where supported and uses Dark when Qt cannot detect
a preference. Select **Light** or **Dark** to keep a fixed theme across
restarts. The sun/moon button saves the opposite of the visible theme.
[Appearance and curve colors](docs/appearance.md) are local to the application.

Open **Drivers** and use **+** to add an empty project driver. Edit its
name, manufacturer, model, classification, Thiele-Small parameters,
project adjustments and notes. Choose a classification from the list or use
**Clear classification**. Existing custom values remain until changed.
Leave a field to apply an edit in memory.
Return also completes a single-line edit. Escape cancels the current input. See the
[Drivers workspace guide](docs/ui-design-guidelines.md#drivers-workspace)
for units, validation and removal rules.

**File → Save Project** asks for a filename on first use and then updates
that file. **Save Project As…** switches to the new file after a successful
save. Both keep your workspace and editable project name. You can move the
[self-contained `.lss` file](docs/project-format.md) without the original
measurements. **Open Project…** and **Open Recent** open it in Crossover
with its saved version and recording metadata. Switching existing versions
preserves the current modified state. This computer remembers the logical
schematic position and zoom separately for each project and version.

Before starting another project, opening a file or quitting, choose **Save**,
**Don’t Save** or **Cancel** for unsaved changes. Cancelling a save or a
failed save stops the pending action. [Local recovery](docs/crossover-comparison.md#automatic-local-recovery)
keeps up to two generations of confirmed unsaved changes, independently
of your project file. Keep separate backups.
Open Recent keeps up to ten local paths. Use **Clear Recent Projects** to
forget them. Startup never reopens a file automatically.

Use **−** and **+** above the drawing to zoom around the viewport center
using 24 levels from 25% to 500%. Pinch and Zoom to Fit remain continuous.
Click the percentage to reset to **100%** with the upper-left corner fixed.
With the schematic focused,
press **Cmd+0** on macOS or **Ctrl+0** on Windows/Linux to reset, or
**F** for [Zoom to Fit](docs/schematic-editor.md#zoom-and-navigation).
Fit keeps the same upper-left point. Pan first to reveal parts above or
to the left of that point.

Click a symbol to inspect it. Hold Cmd on macOS or Ctrl on Windows/Linux
and turn the wheel to zoom at the pointer. A supported trackpad pinch
also zooms. A plain wheel scrolls vertically. Shift scrolls horizontally.
With one resistor, inductor or capacitor selected, a plain wheel over the
schematic steps its nominal value. Pan with a middle-button drag, two-finger scroll
or Space and primary-button drag. In Crossover, drag a tool onto the canvas.
Keep the left button down and right-click to rotate. Release the left
button to place the previewed component.
Alternatively, click a tool or focus the canvas and press R, L, C, G or D.
Right-click to rotate the preview, click once to place or press Escape to cancel. Drag a symbol to
move it. Right-click a placed symbol for rotation or deletion. Sources
are protected from deletion.

Use **Component Properties** below the drawing to edit values, optional
DCR or ESR, tolerance, source voltage, driver assignment or symbol polarity.
Drag the divider to set the panel height across projects. Right-click a
driver and choose **Invert** to swap its + and − markings and reverse its
acoustic contribution while keeping its wires and load.
Enter arbitrary valid values with a decimal point or comma. Press Return
to confirm or Escape to revert. E6, E12 (default) and E24 set the step
size for preferred values. The choice follows the application across projects.
Click a [numeric component field](docs/schematic-editor.md#edit-component-properties)
or use Tab to focus it. Scroll over that field or press ↑/↓ to adjust.
Hold Shift for larger steps. Confirm typed values before stepping.
Tolerances are stored per part. Calculations use nominal values.

Driver placement proposes the first unused project driver in this version.
When none remain, create an empty driver or deliberately reuse one. Cancel
leaves the project unchanged. Manage measurements in **Drivers**. See the
[editing and assignment guide](docs/schematic-editor.md#edit-component-properties).

Click a pin, Ground, branch dot or amber wire end to start wiring.
To draw before placing components, double-click an empty grid point.
Click empty positions for optional bends. Double-click empty space
to finish with a free end. Click another terminal, end or clear wire to
connect. Double-click a wire to start a branch. Ordinary crossings and
bends have no dot. Removing a branch cleans up redundant junctions.

Look for contact rings when placing pins on a wire, terminal, junction
or free end. **Branch on wire** keeps the conductor continuous.
**Insert in wire** replaces a clear span with the part. It can cover the
whole straight section, even from a pin to a bend. The same previews
apply when moving one open component. Shift-click or drag an enclosure
to select whole symbols and wires. Delete or Backspace removes the
eligible selection. Unselected wires stay in place when you delete a part.
Align a replacement with the amber ends to reconnect it.
The link buttons at the right of the toolbar select
**Keep connections** or **Disconnect on move**. Alt (Option on macOS)
temporarily reverses the mode. To reconnect a detached wire or part,
align its free ends or pins with their destinations. The same applies
to exposed contacts of a mixed selection. Check for **Reconnect** and
a ring at each intended contact before release. Escape cancels the gesture.
See the [editor guide](docs/schematic-editor.md)
and [placement guide](docs/product-requirements.md#single-shot-placement).

To inspect a routed example and a symbol sheet, run
`python -m loudspeakerstudio.dev_schematic` in the activated environment.
Switch versions and zoom out to inspect the full drawings. This separate
development project contains no measurements.

Use [Edit history, Set Reference and Compare](docs/crossover-comparison.md)
to try crossover changes and inspect differences. For a permanent
alternative, duplicate a version. The **Component State** selector offers
Active, Bypassed and Open Circuit for resistors, inductors and capacitors.
Right-click a line diagram for **Legend** visibility and placement.
Automatic identifies visible comparisons and references. Choose Always
Show for individual curves. Click a legend for the complete list.
Use [Export Graphics or Export Bill of Materials](docs/export.md) in File
for printable designs, PNG diagrams or a CSV shopping list. Export any
of the nine diagram types for an existing crossover version without
changing your workspace. Set the aspect ratio separately for drawings,
single diagrams and layouts. Single diagrams start at 3:2. Each dialog
remembers its own output settings.

[Schema 4](docs/project-format.md) preserves electrical state overrides.
[Schema 5](docs/project-format.md#schema-5) stores individual horizontal
policies. All-active projects without these policies still use schema 3.
Schema 1 and 2 files open without topology changes. Use Save As to keep
a copy for older builds.

The [results workspace guide](docs/simulation-workspace.md)
explains the separate two-way development entry point. For conventional
FRD and ZMA measurements with phase, relative simulation starts automatically
on electrically active paths. Ordinary imports assume a common measurement
setup and comparable excitation. Verify timing and level consistency before
relying on a sum.

In **Crossover**, use **Layout** just before **New Project** or
**View → Diagram Layout** to choose one of [eight arrangements](docs/diagram-layouts.md).
Double-click empty header space to enlarge a diagram while keeping the
editor available. Double-click again or press Escape with focus in the
diagram to return. On first use, **1 + 2** shows SPL above Horizontal
Directivity and Impedance. Drag the dividers to resize adjacent plots.
The application remembers the layout and each arrangement's proportions
locally. Existing custom grids keep their assignments.

Click a diagram title to choose any of the nine
available types. A shortened title shows its full name on hover.
Use the centered **Curves** button to select traces where available.
In both **Drivers** and **Crossover**, the joined **−** and **+** buttons
adjust the upper axis limit. Read the frequency unit at the first tick,
for example **20 Hz** or **1 kHz**.
Copies have independent curve selections. Compatible
axes are [linked by default](docs/simulation-workspace.md#shared-navigation-in-phase-73-a1).
Uncheck **Link Frequency Axis** or **Link Level Axis** in a plot menu to
navigate independently. **View → Diagram Axes** controls **Synchronize SPL Axes**
and **Synchronize Frequency Axes** across Crossover. **View → Reset Diagram Layout**
exits temporary maximization and restores the current layout's initial
row heights and column widths. Your diagram choices and the proportions
of other layouts stay intact. Double-clicking a divider has no effect.
These [display choices](docs/simulation-workspace.md#workspace-layout) stay
on this computer. SPL shows 0° magnitude. Both SPL and Acoustic Phase have
a **Curves** menu for individual drivers and **Sum**. Choose **Spinorama**
from a title menu or reveal slot 5 in **2 × 3** on a fresh profile.
Open the Spinorama context menu and
choose **Spatial Calculation Settings…** to set system symmetry by plane
or enable experimental rear estimation.
These local choices start off and persist across projects and restarts.
Check **Curves → Result details** for applied assumptions and coverage.
Available-Angle Energy Average starts visible when supported. Its solid blue
line represents the available directions only. Read dashed directivity
indices in dB with Measurement Cursor. Select only indices to use a
[dedicated DI scale](docs/simulation-workspace.md#spinorama-index-display).
In either Directivity plot, open **Curves**. Under **Direction**, choose
**Positive** (initial), **Negative** or **Both**. Each plot remembers its
filter and individual angles independently. **Show All** restores the
available traces for the selected direction.

Choose [Group Delay](docs/group-delay.md) for the on-axis system delay
in milliseconds. **Curves** lets you show the system and each active
filtered driver independently. Check **Result details…** for missing
intervals, sampling limits and timing assumptions. The diagram leaves
the recorded phase and the crossover simulation unchanged.

Choose [Horizontal Sonogram or Vertical Sonogram](docs/sonograms.md) to
see level by frequency and angle. The default compares each direction to
0° at the same frequency. Right-click for **Sonogram Settings…**. Choose
0° to 90° for positive-only measurements. Blank areas lack evidence.
The cursor reports the unclipped level and the origin of the direction.
While resizing or zooming, the current image scales immediately. After
movement stops, [finer display grids](docs/adaptive-sonograms.md) can
show more detail within the limits of the measurements.

Hover near a curve in **Crossover** or **Drivers** to highlight its full
visible trace. Enable [Measurement Cursor](docs/simulation-workspace.md#inspecting-a-curve)
from a plot's context menu to inspect values. The visible Crossover plots
share a frequency, as do the two Drivers plots in their own workspace.
Only the active plot highlights the selected curve and shows its Data Tip.
Manual calibration and measurement voltage controls are deferred.

The [Spinorama Python modules](docs/spinorama.md) provide spatial
averaging, seven regular metrics, local angular interpolation and optional
system symmetry. Both system assumptions default to off. New drivers
use [Automatic horizontal symmetry](docs/measurement-import.md#horizontal-symmetry)
for positive-only horizontal sets. A real negative angle stops automatic
reflection. Select Enabled or Disabled per driver to override it. The
horizontal system option remains available to wholly legacy circuits.
Seven horizontal measurements from 0° to +90° at 15° intervals support
**Listening Window (Partial)** by default. In **Curves**, optionally show
**Available-Angle DI**, **Horizontal Reflections (Partial)** and its DI.
With both planes and only 180° missing from the reflection groups,
**Early Reflections (Partial Rear)** and its DI have separate entries.
These [limited domains](docs/spinorama.md#practical-spinorama-with-incomplete-angular-coverage)
cannot supply full Sound Power or PIR.
The [supplementary energy API](docs/rear-energy.md) provides an
Available-Angle Energy Average. For suitable conventional front radiators,
explicitly enabling E90 adds Estimated Sound Power and Estimated SPDI
when supported. These engineering estimates are outside CTA-2034-A.
The [result-quality API](docs/result-quality.md) reports each curve's
availability, numerical validity, angular coverage, sources, assumptions
and dependencies. It works with existing calculation results.
Phase 7.1.4-A is complete and approved. Use the opt-in
[live spatial request](docs/live-spatial.md) to evaluate an actual
crossover version and its assigned measurements in Python. System
magnitude interpolation is the default. Complex driver interpolation
requires explicit angular phase evidence. The [desktop integration](docs/live-spatial.md#desktop-analysis)
runs spatial analysis in the background. When sharing projects, also share the analysis settings used
to generate the results. During compatible component edits, a previous
plot can remain visible while inspection waits for the new result.
**Curves** lets you choose visibility for the next result. The owner
accepted [Performance Optimization A and A.1](docs/performance-a.md)
on the Apple Silicon MacBook Air.

The [Python impedance API](docs/architecture.md#complex-impedance-foundations)
evaluates individual passive components and converts measured impedance
with phase independently of the desktop. The
[frequency grid and interpolation API](docs/architecture.md#simulation-frequency-grid-and-impedance-interpolation)
checks measurement coverage and evaluates complex electrical impedance
within measured limits. The [electrical network solver](docs/network-solver.md)
computes RMS node and branch voltages and currents for in-memory circuits.
For one amplifier source, [electrical response analysis](docs/electrical-response.md)
returns complex driver voltage ratios and complete system input impedance.

In **Drivers**, select a driver and a measurement tab. Use the toolbar or
drop local files onto the inventory to [review measurements](docs/measurement-import.md).
Horizontal and Vertical accept FRD, TXT and CSV files or one folder.
Impedance accepts one ZMA, TXT or CSV file. Review angles, column assignments
and conflicts before importing. A failed validation leaves the project
unchanged. The project keeps the original bytes in memory. Confirmed
removal affects only the selected driver and leaves source files intact.

The Drivers plots show [original measured responses](docs/measurement-import.md#view-original-measurements).
Select rows to isolate curves. Press Escape in the table or use **Show All**
in the Frequency Response header to show the whole plane again. Impedance remains
visible across tabs. The plots apply no project corrections.

Scroll over either plot to pan vertically. Use Cmd + wheel on macOS,
Ctrl + wheel on Windows/Linux or the header
− and + buttons to change its upper limit. Right-click or press Shift + F10
on the focused plot for [axis settings, reset, phase and inspection](docs/measurement-import.md#diagram-controls).
View changes are local to the diagram and leave the project unchanged.

## Continuous integration

The [CI workflow](.github/workflows/ci.yml) runs on pushes to `main` and pull
requests targeting `main`. Once the workflow is on the default branch, you can
also select **Actions → CI → Run workflow** on GitHub.

Each run starts two isolated test partitions per platform on
[standard GitHub-hosted runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners).

| Configured target | Runner label |
| --- | --- |
| macOS 26, Intel x86_64 | `macos-26-intel` |
| macOS 26, Apple Silicon ARM64 | `macos-26` |
| Windows Server 2025, x86_64 | `windows-2025` |

Ubuntu is temporarily paused. See the [CI and release procedure](docs/alpha-release.md)
for restoration, crash isolation and exact-revision pre-release gates.
Ruff and strict typing run once on Apple Silicon.

Each job creates a fresh Python 3.13 virtual environment, installs the `dev`
group from `pyproject.toml` using prebuilt wheels and installs LoudspeakerStudio in
editable mode. To investigate a failure, open the affected job in **Actions**
and expand the first failing step. An installation error can indicate a missing
wheel for that platform. Later steps in that job are skipped on failure.
The other platforms continue independently.

| Check | What to look for in the log |
| --- | --- |
| `python -m pip check` | Missing or incompatible installed dependencies |
| `python -m tools.ci_tests 1` or `2` | Failing test names, tracebacks or Qt startup errors |
| `python -m ruff check .` | File locations and violated lint rules |
| `python -m ruff format --check .` | Files that need formatting |
| `python -m mypy --strict src tests tools` | Type errors under the project's strict settings |

The table of targets describes the configuration. Check the job results for
the specific commit to see which platforms passed. The tests cover package
boundaries, domain models, project operations and the desktop shell. CI runs
pytest with `QT_QPA_PLATFORM=offscreen`, so a pass does not verify native
window behavior, display scaling or other OS versions.

## Development Status

LoudspeakerStudio is currently in early development.

The owner [accepted 7.5-A and B](docs/phase-75-acceptance.md) on Apple
Silicon macOS. [Alpha 1](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.1)
is the first public Windows x64 pre-release. [Alpha 2](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.2)
introduced **Disconnect on move** by default. [Alpha 3](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.3)
improves [live crossover updates](docs/performance-wheel.md) and clarifies
[horizontal mirroring](docs/measurement-import.md#horizontal-symmetry).
The [Alpha 4 acceptance build](docs/windows-alpha.md) delays the diagram
progress label until 500 ms after the last edit. See [releases](https://github.com/RouvenWulff/LoudspeakerStudio/releases)
for available downloads, the [German guide](docs/windows-alpha-de.md) for
setup and the [roadmap](docs/product-vision.md) for future work.

With Measurement Cursor off, rest on a highlighted
curve for about 550 ms for [curve identification](docs/ui-design-guidelines.md#delayed-curve-identification).
The optional [Enclosure workspace](docs/enclosure.md) remains planned.
Current crossover design uses measured driver data and requires no cabinet model.

Simulation results should be independently verified before
being relied upon for loudspeaker design decisions.

## Open Source

LoudspeakerStudio is an open-source project licensed under the
GNU General Public License v3.0 (GPL-3.0).

Community contributions, feedback, bug reports and
improvements are welcome.

As this is primarily a personal passion project,
there is no guarantee of regular updates or support.
