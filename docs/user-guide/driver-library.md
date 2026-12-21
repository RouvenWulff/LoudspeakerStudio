# Driver Library

Open **Drivers**. Use **Project Drivers** for the three-column project
editor and **Driver Library** for the two-column personal collection.
You can open the Library before loading a project. It starts empty on each
computer and works offline. Switching tabs keeps the current project,
independent selections, search, filters and detail view. Changing tabs
never copies a driver. A pending Library draft offers Save, Discard or Cancel.

On first access to an existing Phase 8.1 database the development version
creates a verified backup and upgrades the local store. Keep that backup
for use with the earlier build. See [storage and recovery](../development/driver-library.md#personal-store).

## Build a collection

1. Choose **New Driver** or import an entry. Enter as much as you know.
   Use manufacturer and model to identify the part. Leave unknown values
   blank. A dash in a summary means unavailable. Zero is a value.
2. In **General & TSP**, choose a classification. A photograph takes priority
   over its icon. Click the header image to enlarge it. Removing a photo
   restores the current classification icon. Unknown classes use Unclassified.
   Choose a supported raster file such as PNG or JPEG up to 8 MiB and 16 MP.
3. Enter available Thiele–Small parameters in the displayed units. **Power &
   Limits** includes the single one-way Xmax value. Check the supplier's
   rating conventions before comparing Xmech or power. **Source** always
   follows this group. Record the origin, [PDF or URL](#datasheets) and
   rating conventions there. Expand **Notes** for personal comments.
4. Enter outer diameter, cutout diameter, mounting depth, flange thickness
   and displacement in **Mechanical**. The **Dimensional Drawing** illustrates
   a round frame and updates as you type. Leave inapplicable fields blank.
   Use the manufacturer's verified drawing for fabrication. Older bolt circle
   and hole data stays in saved records.
5. Choose **Save** to store the entry locally or **Discard** to abandon its
   draft. Tabs share a draft. Leaving an edited entry offers Save, Discard
   and Cancel. Resolve the draft before filtering. The toolbar also offers
   duplicate, confirmed deletion and reload. Deleting a library entry cannot
   be undone with project Undo.

Search by part of a name, classification or nominal impedance. Combine
manufacturer and classification filters. Sort by manufacturer, model,
classification or impedance. Duplicate names have a numbered suffix.
Switching workspaces keeps your collection view in the running application.

## Datasheets

In **General & TSP → Source**, choose **Attach PDF** for a local file up to
16 MiB. The filename appears beside the controls. Hover for the full name.
Choose **Save** to keep the PDF in the Library. The original file can then
be moved or deleted. **Open PDF** opens a temporary copy in your default PDF
viewer. Only open documents you trust. **Replace PDF** chooses another file.
**Remove PDF** asks for confirmation. Save to apply either change or discard
the draft to keep the previous attachment.

Enter an optional HTTP or HTTPS address in **Datasheet URL**. Its open button
uses your default browser. A web page may require internet access. Previously
stored web addresses appear here. Other references stay visible as text.
The application never follows these references automatically.

## Review and compare

**Overview** shows eight key parameters. Both **Overview** and **Measurements**
show frequency response above impedance. Each plot shows available setup,
source, distance and axis information. Missing curves show the usual empty
state. Use the plane selector in Overview when both planes are available.

In **Measurements** select Horizontal, Vertical or Impedance for the usual
[import review](measurement-import.md). Selecting Impedance keeps the last
acoustic plane visible. Expand **Measurement Details** to edit the active
dataset. A traced curve can come from a custom baffle. In front view, measure
X rightwards and Y downwards from the top left. The notes supply no phase,
calibration or automatic correction.

In **Compare**, A is the driver selected in the collection. Search for B
by manufacturer, model or classification. Open the list with the arrow,
move with Up or Down, confirm with Enter or click a match. Escape clears
the search. Typing leaves both selections unchanged. Compare at a direction
measured in the same plane for both. Scroll for technical and mechanical
values and the impedance plot. Missing values show a dash.

Check overlapping frequency ranges, axes, levels, distances and setups
before interpreting differences. The diagrams preserve original levels,
phase where present and frequency samples. Measurements remain optional.

## Copy and transfer

- In **Project Drivers**, choose **Add from Library**, select a driver and choose
  **Add to Project**. This saves any valid current draft and adds an independent
  project driver with a unique name and initial simulation settings. Project
  Undo and Redo apply to that addition.
- **Save to Library** creates a new entry from the selected project driver.
  Its project name, level, delay, distance and simulation choices stay in the
  project. Source text and URLs transfer with the definition. PDFs stay in
  the Library. Saving a project copy back creates a separate entry without
  changing the original attachment. Duplicating a Library entry copies its PDF.
- Use the Import and Export menus for one driver (`.lssd`) or the complete
  collection (`.lssl`). Import appends entries. Reimporting creates copies.
  Files can include PDFs, personal notes, original measurement files and photo
  metadata. Review them before sharing. Keep regular backups. The
  [archive limits](../development/driver-library.md#capacity-and-transfer)
  apply to complete exports as well as individual entries.

Projects embed the data needed on other computers. Extended specifications
or a photograph require [project schema 6](../development/project-format.md#schema-6).
The published Alpha 4 cannot open this format. Before overwriting an older
project, choose **Save As…** to keep it, **Upgrade and Save** to replace it
or **Cancel** to return to editing. An already upgraded file needs no repeat
confirmation. Opening a project alone never upgrades it.

## Manual acceptance

- [ ] Switch between Project Drivers and Driver Library before loading a file.
      Check independent selections, scroll position and Cancel on a draft.
- [ ] Start with an isolated empty collection. Create a partial entry and
      check zero, missing fields, Source, Notes and the mechanical labels.
- [ ] Change class, choose and replace a photo, enlarge it and remove it.
      Inspect list and header in both themes at normal and minimum sizes.
- [ ] Attach a trusted test PDF and URL, save, move the original file and
      restart. Check external opening, replacement, cancellation and removal.
- [ ] Import measured curves. Check both diagrams, change planes and switch
      to Impedance. Verify each provenance line and the last acoustic plane.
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
