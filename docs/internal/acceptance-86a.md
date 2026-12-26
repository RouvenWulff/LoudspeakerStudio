# Phase 8.6-A product review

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
- [ ] Freeze a result with **Set Reference**. Change Signal to 4 V. Live
  simulations share voltage, including one hidden then shown. Change series
  resistance and capacitor on one only. Use Compare to hide, rename and
  remove the unchanged reference.
- [ ] Save As and reopen. Check names, tuning, row colours, visibility and
  voltage. Session references should have ended.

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
