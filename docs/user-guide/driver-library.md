# Driver Library

The local development version adds a personal, offline collection. Open
**Driver Library** on the right of the navigation bar, even before loading
a project. Your project stays open. The collection starts empty on each
computer. It is separate from the three-column **Drivers** workspace.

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
   follows this group. Record the origin, datasheet reference and conventions
   there. Expand **Notes** for personal comments.
4. Use **Mechanical** for mounting dimensions and displaced volume. The round
   example illustrates the labels. Leave inapplicable dimensions blank for
   other frame shapes. Use a verified drawing for fabrication.
5. Choose **Save** to store the entry locally or **Discard** to abandon its
   draft. Tabs share a draft. Leaving an edited entry offers Save, Discard
   and Cancel. Resolve the draft before filtering. The toolbar also offers
   duplicate, confirmed deletion and reload. Deleting a library entry cannot
   be undone with project Undo.

Search by part of a name, classification or nominal impedance. Combine
manufacturer and classification filters. Sort by manufacturer, model,
classification or impedance. Duplicate names have a short identifier.
Switching workspaces keeps your collection view in the running application.

## Review and compare

**Overview** shows eight key parameters and the available original response
curves. Use **Measurements** for the usual [import review](measurement-import.md).
Select horizontal, vertical or impedance and expand **Measurement Details**.
Record the setup and source separately for each dataset. A traced curve can
come from a custom baffle. In front view, measure X rightwards and Y downwards
from the top left. Record the distance and microphone reference independently.
These notes never correct a curve or supply missing phase or calibration.

In **Compare**, choose a second driver. A is the current driver and B the
comparison entry. Choose an angle measured in the same plane for both.
Compare only within overlapping frequency ranges. Check axes, distances,
reference levels, setups and test conditions yourself. The plots preserve
original levels, phases where present and frequency samples. Scroll to the
technical and mechanical table and the impedance plot. Missing values remain
available for later entry. Measurements are optional.

## Copy and transfer

- In **Drivers**, choose **Add from Library**, select a driver and choose
  **Add to Project**. This saves any valid current draft and adds an independent
  project driver with a unique name and initial simulation settings. Project
  Undo and Redo apply to that addition.
- **Save to Library** creates a new entry from the selected project driver.
  Its project name, level, delay, distance and simulation choices stay in the
  project. Later changes on either side leave other copies intact.
- Use the Import and Export menus for one driver (`.lssd`) or the complete
  collection (`.lssl`). Import appends entries. Reimporting creates copies.
  Files can include personal notes, original measurement files and photo
  metadata. Review them before sharing. Keep regular backups. The
  [archive limits](../development/driver-library.md#exchange-version-1)
  apply to complete exports as well as individual entries.

Projects embed the data needed on other computers. Extended specifications
or a photograph require [project schema 6](../development/project-format.md#schema-6).
The published Alpha 4 cannot open this format. Keep your original file and
use **Save As** for testing.

## Manual acceptance

- [ ] Start with an isolated empty collection. Create a partial entry and
      check zero, missing fields, Source, Notes and the mechanical labels.
- [ ] Change class, choose and replace a photo, enlarge it and remove it.
      Inspect list and header in both themes at normal and minimum sizes.
- [ ] Import measured curves, set different sources and setups, save and
      restart. Compare common and missing angles, units and impedance.
- [ ] Check search, sorting, filters, keyboard selection and canceling a
      switch with unsaved edits. Verify unsaved project changes survive.
- [ ] Copy in both directions. Undo and redo the project addition. Delete
      the library copy and reopen the saved project without its source files.
- [ ] Export and reimport one driver and the full collection. Check duplicates
      and verify a damaged input leaves existing records unchanged.
