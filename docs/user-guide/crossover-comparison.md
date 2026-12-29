# Crossover editing and comparison

Editing, comparison and [export](export.md) were verified on Apple
Silicon macOS in the [focused retest](../internal/history/phase-75-acceptance.md#owner-results-and-focused-retest).
Four recovery cases were deferred in that native review. See the
[automated recovery checks](../windows-alpha.md#recovery-and-file-safety).

## Edit history

Use **Edit → Undo** or **Redo**. On macOS use Cmd+Z and Cmd+Shift+Z.
On Windows and Linux use Ctrl+Z and Ctrl+Shift+Z or Ctrl+Y. Ordinary
text fields retain native editing shortcuts.

A numerical draft in Component Properties is one local operation. For
example, delete the last digit of 4.7 and type 8. Undo restores 4.7 and
Redo restores 4.8. Neither changes the project. Return confirms a valid
change and makes project Undo and Redo available immediately, even while
the field retains focus. Typing again starts a separate draft. Escape
discards it. Leaving the field also ends the local editing session.

Each confirmed operation records one change. Moving a group includes
wire trimming, reconnection and automatic junction changes. A coarse
E-series step is one edit. Trackpad phases delimit continuous gestures.
Other repeated steps on one component and property group until 450 ms
of inactivity. Focus changes, other edits, version changes, saving and
setting a reference separate gestures.

History includes electrical states, source and driver edits, measurement
changes, recording declarations and version operations. Undo and Redo
reveal the affected version. Returning to the saved revision clears the
modified indicator. A new edit replaces the redo branch. The session
retains up to 100 operations to bound retained design states. Measurements
are shared, though replaced recordings can remain in memory until their
last history entry expires. New and Open start a fresh history. Zoom,
workspace preferences, comparison selections and temporary references
stay outside history.

## Compare

In Crossover, use **Compare** to check up to two other versions. The
active version remains editable and counts toward the limit of three.
Switching to a checked version exchanges its place with the active one.
Compare and the integrated legends use version names. A number identifies
duplicate names and versions called Reference. Uncheck an individual
version in Compare or use **Clear comparison selection** to remove both.

| Source | Ordinary response | Line |
| --- | --- | --- |
| Active system | Existing scientific palette | Solid |
| First comparison | Warm orange | Dashed |
| Second comparison | Violet | Dotted |
| Reference | Teal | Dash-dot |

Spinorama and Directivity keep their scientific colors. Use the line
pattern and delayed identification for ownership. Compare defaults to
the system, On Axis and 0°. Choose a single project driver for SPL,
Acoustic Phase and conventional Group Delay, a Spinorama quantity or
specific directivity angles in Compare. An individual driver needs a
unique active assignment. Impedance always compares the input. Angle
and metric visibility still applies. Missing data can leave a selected
comparison without a trace. Version comparison excludes sonogram rasters.

## Integrated legends

Right-click a Crossover line diagram and open **Legend**.

- **Automatic** is the default. Only comparison or reference traces
  actually visible in this plot bring up a key. Ordinary drivers, angles
  and scientific curves alone leave it hidden.
- **Always Show** identifies individual visible curves, including their
  source when comparing. **Always Hide** suppresses the live key.
- Existing explicit choices are retained. Each position and diagram
  type remembers its own mode and relative location locally. Select a
  corner or drag inside the plotting rectangle.

Automatic groups curves by source. Three versions at seven angles
typically need three names. With just a temporary reference the labels
are Current and Reference. Each group samples up to three real colors.
Line patterns distinguish versions. Phase, directivity indices and
opposite angular sides get separate entries when applicable. Colors
retain their original meanings. Some traces can share a stroke or
coincide. Use inspection to verify the exact identity.

The translucent key wraps names and uses complete rows and columns.
Hover keeps the move cursor without repeating the names over the curves.
The accessible name lists the traces. The description explains the controls.
Click the key or choose **All Curves** for a scrollable list of every visible
trace and its line sample. Dense plots can show a compact count button.
The menu remains available even if the button cannot fit. Directivity
uses signed angles with source qualifiers. Data Tips and Measurement
Cursor retain the plane. Legend visibility leaves highlighting, impedance
markers and sonogram scales alone. [Exported legends](export.md#export-legends)
use their own visibility and placement settings.

## One temporary reference

**Set Reference** keeps the confirmed crossover inputs. It records
the active version, original driver assignments, measurement evidence,
corrections, source, layout and the spatial calculation options used for
the comparison. It does not depend on the last displayed curves.
**Reference active** appears in the status bar. Select a matching passive
or voltage source to see **Reference Value** in Component Properties.
Identification uses component UUIDs. Reusing a designation cannot match
a new component.

- **Restore** restores the active circuit and layout under the same
  version ID, including original electrical states and driver corrections.
  It retains the current version name and project library additions.
  If another version uses a driver whose corrections have changed,
  the restored design gets a separate driver with the original settings
  and shared immutable recordings. Other versions keep their assignments.
  Local display and spatial preferences stay as currently selected.
  Restore makes one undoable edit only when project content changes.
  Undo can bring back the experiment. It cannot bring back the reference.
- **Clear** ends the reference and keeps every confirmed edit. Both
  commands leave comparison selections alone. Saving keeps the reference.
- Changes to a shared driver immediately affect versions using it.
  The reference retains the earlier inputs. Switching, creating,
  duplicating or deleting the active version, removing referenced data,
  incompatible recording declarations and history navigation that would
  break ownership require confirmation to end the reference. Cancel
  keeps it. Opening another project, starting a new one or closing ends it.

## Reading differences

Use the Measurement Cursor on either matching curve. **Δ Reference** is
current minus reference at the same frequency. Levels and indices use dB,
impedance magnitude uses Ω and delay uses ms. For angles in degrees use
`((current - reference + 180) mod 360) - 180` in [−180°, 180°).
Ordinary phase remains measured. A wrap inside an interpolation interval,
a gap, cancellation, unavailable phase or an invalid sample can suppress
the difference. The cursor follows each plot's supported segments and
never extends an endpoint. Index differences use original values before
display translation.

Acoustic differences conservatively require matching participating
drivers, measurement evidence and target distances. Individual paths
must correspond. Spatial differences additionally require matching
spatial settings. Check the original measurement setup, especially
relative levels and timing. A valid reference can remain visible during
an invalid edit. Its label identifies its owner.

For either sonogram use **Temporary Reference** in the diagram menu.
**Current** and **Reference** use the usual Turbo or Classic settings.
**Difference** uses blue for negative changes, a light midpoint at zero
and red for positive changes, with a fixed ±10 dB range and no contours.
Each field is sampled separately over common support. Raw difference
subtracts the original levels. Normalized difference subtracts each
field's own 0° level first, showing changes in angular shape. Both
axis values must be finite. Discrete bands must refer to the same angle.
Missing evidence stays blank. Ending the reference returns to Current.

## Automatic local recovery

The desktop checks confirmed unsaved changes about once a minute.
It skips an already written revision. The operating system's per-user
application data directory holds a Recovery folder. Each session has a
separate lock and random directory, independent of file names. A worker
writes the immutable project and its embedded measurements through the
validated native writer. A completed directory is renamed into place
before rotation. Up to two valid generations are kept. Saving, returning
to a clean revision, or confirming abandonment retires that journal and
prevents an older worker publishing again. A failure prompts the user
to save manually and check permissions and space.

At startup the application checks unlocked sessions, falling back to
the older generation if needed. Review the project name, location and
time. **Recover Project** opens an unsaved project requiring Save As.
**Open Saved Version** is offered only for named projects and leaves
the recovery available. **Discard Recovery** removes that journal.
Cancellation or a failed open preserves it. The single window opens
one project at a time. Remaining journals can be reviewed on later
starts. No recovery action automatically writes to the original file.

If opening an older cabinet required a geometry update, save your recovered
work under a new name. New recovery files retain the original file's
overwrite protection. Recovery files created by older versions do not
record this protection.

Draft text, unsaved changes since the last successful generation,
history, reference, overlays, calculated results and preferences cannot
be recovered. Disk loss can affect both generations. Keep independent
backups. Recovery data contains project measurements and should receive
the same privacy protection as the project.

## Combined native acceptance after 7.5-B

Use the [native results and combined scenarios](../internal/history/phase-75-acceptance.md).
The seven original review groups below describe the coverage to retain.

1. Pan near the upper-left edge, zoom and reset by percentage and
   shortcut repeatedly. Verify both Reset and Fit keep the upper-left point.
2. Edit values with typing, arrows, buttons, wheel and trackpad. Check
   text undo, gesture boundaries, saved state and cross-version redo.
   Move and delete a group with wire reconnection, then undo.
3. Switch R, L and C through all states using both controls. Inspect
   selection, terminals, count, source-short feedback and partial output.
   Save a copy and reopen it.
4. Compare three named versions, add a reference, edit rapidly, change
   plots and layouts, maximize, change theme and inspect the legend at
   narrow width and increased font size. Check Drivers navigation.
5. Check cursor units and signs, a phase wrap, DI and off-axis readings,
   invalid edits and both sonogram planes in all three modes. Check
   unsupported angles and normalized zero. Try Clear and Restore then Undo.
6. Cancel a version switch and measurement removal with a reference.
   Check shared driver corrections in both versions after Restore.
7. With disposable projects and isolated local storage, exercise named
   and unnamed recovery, fallback, cancellation, Save As, discard and
   two running instances. Verify originals remain unchanged.
