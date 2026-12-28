# Driver Library

Open **Drivers**. Select **Project Drivers** to edit project copies or
**Driver Library** to manage your personal collection. The active tab is
underlined. In the Library, search on the left, edit **Driver Properties**
in the middle and review **Measurements** on the right. Drag the dividers
to resize the columns. In a narrow window, scroll down beside the list
to reach Measurements below Driver Properties. Resizing keeps your draft,
selection and measurement view. Both Drivers tabs share column widths and
the divider between the diagrams and file management. Adjust either view
and the application remembers the proportions on this computer. Compare
has its own diagram divider. **View → Reset Workspace Layout** restores
the shared defaults from either Drivers tab.
You can open the Library before loading a project. It starts empty on each
computer and works offline. Switching tabs keeps the current project,
independent selections, search, filters and detail view. Changing tabs
never copies a driver. A pending Library draft offers Save, Discard or Cancel.

For active drivers **Z1k** and **Z10k** are optional total electrical
impedance magnitudes in ohms at 1 and 10 kHz. Use suitable free-air data.
Empty is unknown. A single point is saved independently. See
[Closed Box](enclosure.md#closed-box-simulation) for model selection.
No measurement is read into these fields.

Before first use, close older application instances and allow space for
a backup. Opening a version 1 or 2 library creates a verified backup next
to the database and upgrades the local store to version 3. Keep the backup
for use with the earlier build. If the library is busy, retry after the
other instance finishes.
See [storage and recovery](../development/driver-library.md#personal-store).

## Build a collection

1. Choose **New Driver** or import an entry. Enter as much as you know.
   Use manufacturer and model to identify the part. Leave unknown values
   blank. A dash in a summary means unavailable. Zero is a value.
2. In **General & TSP**, choose a classification. A photograph takes priority
   over its icon. Click the header image to enlarge it. Removing a photo
   restores the current classification icon. Unknown classes use the
   Unclassified icon.
   Choose a supported raster file such as PNG or JPEG up to 8 MiB and 16 MP.
3. Enter available Thiele–Small parameters in the displayed units. **Power &
   Limits** includes the single one-way Xmax value. Check the supplier's
   rating conventions before comparing Xmech or power. **Source** always
   follows this group. Record the origin, [PDF or URL](#datasheets) and
   rating conventions there. Expand **Notes** for personal comments.
4. Enter outer diameter, cutout diameter, mounting depth, flange thickness
   and displacement in **Mechanical**. The **Dimensional Drawing** illustrates
   a fixed round frame. Only its four labels update as you type. A dash
   indicates a missing dimension. Enter displacement separately in litres.
   Leave inapplicable fields blank.
   Use the manufacturer's verified drawing for fabrication. Older bolt circle
   and hole data stays in saved records.
5. Choose **Save** to store the entry locally. **Discard** requires
   **Discard Changes** to restore the saved entry or abandon a new one.
   Cancel, Escape and closing the confirmation keep the entire draft.
   When leaving an edited entry, the Save, Discard or Cancel prompt
   resolves the draft in one step. The toolbar also offers duplicate,
   confirmed deletion and reload. Project Undo cannot restore a deleted
   library entry.

For **Passive Radiator**, General & TSP shows mechanical parameters,
including the equivalent compliance volume Vas, and **Excursion Limits**.
Mechanical dimensions, sources, datasheets, notes and **Add to Project**
remain available. Electrical ratings, coil parameters, electrical and total
Q, and measurement controls are hidden. Switching back restores the stored
values and recordings. A project copy can have a different classification
from the library entry. When opened from [Enclosure](enclosure.md#assign-drivers),
the library offers only the chassis allowed in the selected section.
In **Simulation**, select an active driver to start a new acoustic variant.
The [T/S pencil](enclosure.md#explore-the-workspace) edits the actual
library entry and updates only the fields you change in linked copies
of this open project. Review any local values that would be replaced.
Cancel to retain them. Project Undo leaves the saved library entry intact.

Search by part of a name, classification or nominal impedance. Combine
manufacturer and classification filters. Sort by manufacturer, model,
classification or impedance. Duplicate names have a numbered suffix.
Search and filters affect only the list. When it shows **No drivers found.**,
continue typing or use Backspace. Adjust the filters with **All brands**
and **All categories**. Your current entry stays open and editable even
when hidden. Save, Discard and Add to Project still refer to that entry.
List actions such as Duplicate and Delete become available again when
the saved entry is visible and has no pending changes. Selecting another
result explicitly opens it after any pending edits are resolved.

Saving an unrelated change preserves the original notes, including special
spaces and line endings. An imported classification named **Unclassified**
remains a real label. In that case select **Unclassified (none)** to clear it.

## Editing in more than one window

If another instance changes, deletes or replaces the selected driver, a
stale save or delete stops. Even reimporting the same file creates a new
local entry. When you have unsaved edits, choose how to proceed.

- **Cancel** keeps your entire draft open. This is the default.
- **Reload Driver** is available while the entry exists. Confirm **Discard
  Changes** to replace your edits with the stored version. If it changes
  again during confirmation, your draft stays open.
- **Save as New Driver** saves an independent copy including measurements,
  photo and the PDF from your draft. Any pending PDF replacement or removal
  applies to the copy. The other window's entry stays intact.

If **Compare** cannot load the second driver because it changed, the
first driver's draft stays open. Use **Reload Library** to refresh the
available drivers. Save any pending changes you want to keep.

## Datasheets

In **General & TSP → Source**, choose **Attach PDF** for a local file up to
16 MiB. The filename appears beside the controls. Hover for the full name.
Choose **Save** to keep the PDF in the Library. The original file can then
be moved or deleted. **Open PDF** opens a temporary copy in your default PDF
viewer. Only open documents you trust. **Replace PDF** chooses another file.
**Remove PDF** asks for confirmation. Save to apply either change or discard
the draft to keep the previous attachment.

If writing the temporary copy fails, correct the cause and choose **Open PDF**
again. If the viewer holds the file open, close it first. LoudspeakerStudio
checks the copy before opening it. If another program changed or replaced
the copy, reopen LoudspeakerStudio to use a fresh temporary directory.

Enter an optional HTTP or HTTPS address in **Datasheet URL**. Its open button
uses your default browser. A web page may require internet access. Previously
stored web addresses appear here. Other references stay visible as text.
The application never follows these references automatically.

## Review and compare

**General & TSP** and **Mechanical** share Frequency Response and Impedance.
Select Horizontal, Vertical or Impedance to [import measurements](measurement-import.md).
A fully validated selection goes straight into the draft. Resolve conflicts
or unclear formats in the review dialog. Save to update the library.
Selecting Impedance keeps the last acoustic plane visible.

**Measurement Details** stays open below the file list. The list shares
its space with the details so both plots stay aligned with Project Drivers.
Scroll within Measurement Details to reach additional fields. Setup and Data
source are optional for each dataset.
Horizontal and vertical responses also support distance. Choose **Custom
Baffle** to enter width, height and driver position. Measure X rightwards
and Y downwards from the top left in front view. Switching setups keeps
hidden values. Existing axis and source notes survive edits and exchange.
**Source remarks** remains available under General & TSP. The diagrams
use the original samples without applying corrections.

In **Compare**, A is the driver selected in the collection. Search for B
by manufacturer, model or classification. Open the list with the arrow,
move with Up or Down, confirm with Enter or click a match. Escape clears
the search. Typing leaves both selections unchanged. Compare at a direction
measured in the same plane for both. The diagrams span both detail columns.
Drag the horizontal divider to adjust their heights. A and B keep their
colors across both plots. Choose **Parameters** to switch between the plots
and a table of technical and mechanical values. Missing values show a dash.

Read each pair of origins below its plot. Hover over the condition message
to see documented differences or gaps. Different origins, setups or
distances can limit comparability. Acoustic baffle dimensions do not affect
the impedance message. A plot without a pair of records has no condition
message. Matching descriptions alone cannot establish equivalence.

Check overlapping frequency ranges, axes, levels, distances and setups
before interpreting differences. The diagrams preserve original levels,
phase where present and frequency samples. Measurements remain optional.

## Copy and transfer

- In **Project Drivers**, choose **Add from Library**, select a driver and choose
  **Add to Project**. This saves any valid current library draft. A new copy
  receives a unique project name and initial simulation settings. Undo and
  Redo apply to that addition. Use Drivers for another independent copy.
- In **Simulation** the picker can reuse one matching project driver at
  the same library identity, generation and revision with compatible data.
  Choose **Project Drivers** for a specific edited copy or ambiguous match.
  Project measurements stay embedded. Opening a project never pulls changes.
- In legacy chamber assignment a known library entry opens its existing project copy
  with current project values. A menu appears only for multiple matches.
  Matching uses the library entry ID and local records for the project,
  driver and definition IDs. Names and parameters never establish identity.
  Older projects and other computers may lack these records. Without a
  known match the action adds an independent copy. Use **Add from Project**
  to select a known driver directly when assigning a chamber.
- **Save to Library** creates a new entry from the selected project driver.
  Its project name, level, delay, distance and simulation choices stay in the
  project. Source text and URLs transfer with the definition. PDFs stay in
  the Library. Saving a project copy back creates a separate entry without
  changing the original attachment. Duplicating a Library entry copies its PDF.
- Use **Export Driver…** and **Import Driver…** for one driver (`.lssd`).
  Importing it again adds an independent copy. Use the same toolbar menus
  for a complete library.

Projects embed the data needed on other computers. Saving linked copies
requires [format 16](../development/project-format.md#schema-16). Extended specifications
or a photograph require [project schema 6](../development/project-format.md#schema-6).
The published Alpha 4 cannot open this format. Before overwriting an older
project, choose **Save As…** to keep it, **Upgrade and Save** to replace it
or **Cancel** to return to editing. An already upgraded file needs no repeat
confirmation. Opening a project alone never upgrades it.

## Back up and restore a library

1. Save your changes. Choose **Export Library…** and select a safe location
   for the `.lssl` file. The export includes every saved driver regardless
   of search or filters. If you have an open draft you can explicitly export
   the saved state and leave the draft open.
2. Keep a second copy on another device. The archive includes measurements,
   original files, photos, PDFs and personal notes. Review privacy and
   redistribution rights before sharing it. New library backups require a
   reader supporting version 3. You can still import older library archives.
3. Choose **Import Library…**. The application checks the entire file first.
   Review the existing and incoming driver counts before continuing.
4. Choose **Merge** (the default) to append all incoming drivers. Existing
   entries and unsaved edits stay intact. Duplicates become separate copies.
   Choose **Replace** to restore the saved collection exactly. Confirm
   **Replace Library** only if you intend to remove every current library
   entry and discard any unsaved library edits. Project copies stay intact.

Cancel either dialog to keep the current library and draft. Long operations
show progress and allow cancellation before the final commit. Insufficient
disk space can prevent a transfer. Allow space for temporary files,
a recovery copy and the database journal. The
[limits](../development/driver-library.md#capacity-and-transfer) include
10,000 drivers and a maximum 64 GiB library file. If another window edits
the library during replacement confirmation, reload and review the counts
again.

Before replacement or a database upgrade, the application creates and
verifies a recovery copy beside `drivers.sqlite3`. The completion message
shows its location. If verification fails, the operation stops. To undo
a completed replacement, close all instances, preserve the current database
and any sidecar files separately, then copy the verified snapshot into
the clean original folder as `drivers.sqlite3`. Keep the backup itself.
See [recovery details](../development/driver-library.md#personal-store).
These recovery copies are local. Regular portable backups are manual.

## Manual acceptance

- [ ] Export a disposable collection with active filters. Check the incoming
      count in **Import Library…**. Cancel both prompts with a draft open.
- [ ] Merge the file and verify independent duplicates. Replace with the
      original file and check the recovery path, PDFs and project copies.
- [ ] Cancel a long transfer. Check that the previous destination and
      current personal library are intact.

- [ ] Use a disposable library in an isolated user profile. Open the same
      driver in two instances. Edit remarks in the first. In the second,
      export, delete, reimport and save a new note. Check that the first
      cannot overwrite the note or delete the replacement.
- [ ] Try Cancel, cancel a reload, then save as new. Compare both entries,
      including photos, measurements and PDFs. Repeat with a deleted entry
      and check that reload is unavailable. Confirm a reload separately.
- [ ] Edit only a dimension on a driver with international notes and a
      literal Unclassified label. Check both after reopening. Verify that
      intentionally clearing the label also works.

- [ ] At 820 × 600, 1440 × 900 and 1920 × 1080, resize the columns and
      switch between light and dark appearance. Check the three headings,
      stacked view, selected driver, draft and measurement selection.
- [ ] Vary or clear the four dimensions. Verify the values, units and
      fixed geometry in both drawing arrangements. Check displacement.
- [ ] Edit a saved and a new driver with a photo, PDF and measured data.
      Try Cancel, Escape, closing the dialog and Discard Changes. Verify
      that navigation and closing the application ask only once per draft.
- [ ] Compare two measured drivers. Drag the plot divider, toggle Parameters
      and verify A/B colors and origins. Check the tooltips for different
      and incomplete conditions separately, then remove a dataset.

- [ ] Switch between Project Drivers and Driver Library before loading a file.
      Check independent selections, scroll position and Cancel on a draft.
- [ ] Start with an isolated empty collection. Create a partial entry and
      check zero, missing fields, Source, Notes and the mechanical labels.
- [ ] Change class, choose and replace a photo, enlarge it and remove it.
      Inspect list and header in both themes at normal and minimum sizes.
- [ ] Attach a trusted test PDF and URL, save, move the original file and
      restart. Check external opening, replacement, cancellation and removal.
- [ ] Import measured curves. Check both diagrams, change planes and switch
      to Impedance. Check the last acoustic plane and that only Compare
      shows origin lines below its diagrams. Switch between Custom Baffle
      and other setups and verify that the hidden dimensions return.
- [ ] Drag the column dividers and the divider above the measurement
      files in each Drivers tab. Switch tabs, enter Compare, resize to a
      narrow window and restart. Check the shared widths and plot heights.
      In compact mode, scroll down to bring the measurement panel into view.
      Change setup and scroll Measurement Details. Both plots should stay put.
- [ ] Switch Drivers tabs in both themes. Check that the square list buttons
      and keyboard focus outlines align with the adjacent headings. Try a
      narrow window and open both Library menus.
- [ ] In the three-column layout compare Horizontal, Vertical and Impedance
      with empty and populated lists. Check tabs, underline, buttons, status
      and file columns with and without scrollbars. Drag the dividers and
      switch views again. Shared controls should stay aligned.
- [ ] Type until no drivers match. Use Backspace, combine filters and clear
      them. Check keyboard focus, draft, diagrams and restored list selection.
      Select another result and cancel the unsaved changes prompt.
- [ ] Search for a second driver with the keyboard. Check duplicate names,
      missing matches, common and missing angles, units and impedance.
- [ ] Check search, sorting, filters, keyboard selection and canceling a
      switch with unsaved edits. Verify unsaved project changes survive.
- [ ] Copy in both directions. Undo and redo the project addition. Delete
      the library copy and reopen the saved project without its source files.
- [ ] Try Cancel and Save As on a disposable older project. Upgrade a test
      copy and verify that the next save needs no further warning.
- [ ] Export and reimport one driver and the full collection. Check PDFs, duplicates
      and verify a damaged input leaves existing records unchanged.

## If library checks fail

A damaged entry can be unavailable while other entries remain readable.
Preserve the original database and check a known good backup before
replacing the collection. If the checked import changes before Merge or
Replace, start again with the original archive. A failed transfer leaves
the previous collection in place.
