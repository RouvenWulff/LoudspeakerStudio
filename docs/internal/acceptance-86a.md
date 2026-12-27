# Phase 8.6-A and A1 product review

## A1 acceptance checklist

Use copies. Generate additional examples with
`.venv/bin/python tools/acceptance_examples.py --output <folder>`.

- [ ] **27** · Rename a simulation, try duplicate and long names, undo
  and reopen. Check that the driver name survives. Hide one row in both
  themes. Toggle Compact Port and Large Driver independently, then reselect.
- [ ] Enable F3, F6 and F10. Check stripes, zoom and maximize. Export a
  diagram to PNG and PDF. Check the graphic and purchasing menus on the
  schematic. Verify Crossover references across workspace changes.
- [ ] Create Cabinet from Compact twice. Check the two names, the single
  proposal warning and Depth under Adjust. Try the four cabinet actions.
- [ ] **30 and 31** · Select each brace. Check direction, split, web,
  offsets and volume. Zoom and export Brace Detail. Return to the cabinet,
  maximize and press Escape. Try duplication, placement and Undo.
- [ ] **32** · Compare clear spacing and deliberate material overlap.
  Resolve the overlap, then undo. Check mechanical dimensions separately.
- [ ] Check 60–110 dB SPL on first use and reset. Pan with the wheel,
  change the upper limit with Shift + wheel, switch designs and maximize.
  Verify that the individual scale survives. Check that close cutoff
  labels follow frequency order in the diagram and export.
- [ ] **33** · Toggle groups in Curves, edit Upper frequency in Axis
  Settings and try Link frequency axes in the context menu. Reopen and
  verify the settings. Reset the groups to axial and port modes.
- [ ] **33** · At 1500 Hz check four height, one width, two depth and one
  port peak. Select the taller cabinet, move the port, switch to Cabinet
  Designer, undo and save a copy. Verify the same chamber on return.

## Earlier review scope

Owner review is pending. Start with [the setup and example 27](handover.md#mac-setup).
Use a scratch project and a test library, or deliberately create a new
synthetic record. The T/S pencil writes to the library even if you later
discard the project. Leave existing production records alone.

## First pass

- [ ] Open 27. Expect five numbered simulations, three diagrams and one
  editable selection. Hide that row and select another. Only checkmarks
  change which totals appear. Toggle contributions in Curves.
- [ ] Use **+ → Project Drivers**, then cancel. Repeat and select W22.
  Expect one visible simulation and an immediate recommendation or reason.
- [ ] Use **+ → Create Driver** with a distinct model, Fs 30 Hz, Qms 4,
  Qes 0.44, Vas 50 L, Re 6 Ω and Sd 220 cm². Save and use it without
  measurements or dimensions. Find it again under **+ → Driver Library**.
  Expect a second simulation sharing the saved driver.
- [ ] Use the T/S pencil on that test driver. Change Fs to 32 Hz and save.
  Both related results should update. Check that project Undo and Redo
  affect the project while the saved library entry stays at 32 Hz.
- [ ] On one row use **Change…** to select another model. The other row
  must retain its previous driver. Check the manual volume and target.
- [ ] On a duplicate of Twin radiators, change added mass. Switch to Bass
  Reflex, set 45 L and 35 Hz, then Closed Box, select an alignment and
  enter 30 L manually. Return to each and check its last inputs. Reapply
  an automatic alignment and check the volume follows again.
- [ ] Duplicate a row, rename it and set **Curve Color…**. Reorder it.
  Check number, colour and short legend, then delete it and undo.
- [ ] Duplicate a simulation. Change Signal to 4 V. All simulations share
  voltage, including one hidden then shown. Change series resistance and
  capacitor on one only. Compare the two live curves.
- [ ] Save As and reopen. Check names, tuning, row colours, visibility and
  voltage. Only the live simulations participate.

## Visual and integration review

- [ ] Try 28 and 29. Inspect different excursion limits and wiring, single
  physical colours and comparison colours. Switch Light/Dark, maximize,
  restore and change principle. All chart backgrounds follow the window.
- [ ] Use the smallest comfortable MacBook window. Resize and restore panes.
  Check scrolling, focus, unclipped units, legend overlap and toolbar
  positions against Drivers and Crossover. Note perceived delay on selection.
- [ ] Create Cabinet from a copy and change or delete the source. The
  captured data must remain available. Try a legacy multi-chamber project
  in Cabinet Designer and Resonances.
- [ ] Open a copy with a known Low Frequency Extension link. Duplicate and
  reorder the source. Verify the original target in Crossover and unchanged
  measurement data. If unavailable, record this item as pending.

Record machine, macOS, commit, display scale, example, exact actions,
expected and observed behaviour. Collect corrections before 8.6-B.
