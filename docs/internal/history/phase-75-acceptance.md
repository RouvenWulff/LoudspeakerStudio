# Phase 7.5 combined native acceptance

## Owner results and focused retest

The owner completed the independent Apple Silicon macOS checklist before
the final corrections. Of 55 cases, **48 passed, 1 failed, 6 were skipped
and 0 remained unprocessed**. P identifiers belong to that independent
checklist. There is no assumed mapping to the LS75 identifiers below.
After the focused retest the product owner accepted 7.5-A and 7.5-B
on Apple Silicon macOS. **51 passed, 0 unresolved failures, 4 deferred**
out of the original 55. P-24, P-25 and P-34 account for the three new
passes. P-05 and P-10 retained their passes. Direct state access was an
additional usability check outside the count. The owner approved all
six checks below. Other platforms still require validation.

The owner also authorized removing redundant live legend hover text.
That subsequent cleanup has automated coverage only. No separate native
retest was performed.

| Owner ID | Reported outcome | Focused checks passed by the owner |
| --- | --- | --- |
| P-24 | Failed. Legend visibility and movement waited for a later redraw | In SPL, Directivity and Impedance switch modes, drag slowly, pause midway, release and choose corners. Open and dismiss All Curves. Check for immediate feedback and clean old positions without editing a component |
| P-25 | Skipped | Position two legends independently, change their visibility, maximize, restore and restart. Check the stored positions |
| P-05 | Passed with a position observation | Compare the upper-left scene point immediately before and after each reset. Repeat with toolbar, pinch, Cmd+0, Fit and both Properties heights. Check matched-anchor cycles separately |
| P-10 | Passed with an Undo observation | In 4.7 delete 7, type 8 and use Cmd+Z and Cmd+Shift+Z. Expect 4.7 and 4.8. Confirm and repeat at project level |
| Additional usability change | Requested after review | On individual R, L and C check the direct state actions, checkmark, Properties, live updates and Undo. Reselecting a checked state leaves history unchanged |
| P-34 | Skipped | On both sonogram planes check Current, Reference and Difference, missing coverage, scales, clearing and restoring the reference |

The remaining four skips are **P-46** intentional recovery discard,
**P-47** named project recovery, **P-48** unnamed project recovery and
**P-49** fallback to the second recovery generation. Carry all four into
[Phase 7.6-B](../product-requirements.md#phase-76-b-verification) with isolated
scratch data. No recovery pass is inferred from this review. [Later
automated coverage](../../windows-alpha.md#recovery-and-file-safety) is separate
from the original native checklist.

## Zoom measurements

Automated Qt Offscreen measurements on Apple Silicon macOS used 1× and
2× scaling, windows of 1041 × 747 and 1440 × 995 logical pixels and
both Component Properties heights. The test starts panned away from
the limits. The values below are maximum absolute differences on either
axis in scene units. Reset compares the scene coordinate at viewport
(0, 0) immediately before and after the operation. Values are rounded.

| Operation | Before correction | After correction |
| --- | ---: | ---: |
| 100% → 110%, percentage reset | 0.505051 | 1.14 × 10⁻¹³ |
| 100% → 150%, shortcut reset | 0.370370 | 1.14 × 10⁻¹³ |
| 100% → 50%, percentage reset | 0 | 5.68 × 10⁻¹⁴ |
| Four continuous pinch increments, shortcut reset | 0.277895 | 1.14 × 10⁻¹³ |
| Ten additional resets at 100% | 0 | 0 |
| 100 matched center cycles between 100% and 50% | 1.111111 | 9.10 × 10⁻¹³ |

For example, at 1× with the 574 × 658 viewport and Properties open,
the old 110% corner (832.323232, 793.939394) became (832.222222,
794.444444) on reset. The corrected corner (832.323232, 794.343434)
stayed there to six decimals. The new test also covers 100 center cycles
each through 110% and 150%, then Fit. Maximum total deviation after
these sequences was below 3 × 10⁻¹² scene units at either display scale.

Changing the anchor changes the expected position. Away from scroll
limits a zoom from scale a to b at viewport position P shifts the
upper-left scene point by P × (1/a − 1/b). Toolbar zoom uses the center
and pinch uses the gesture position. Reset and Fit use P = (0, 0).
Consequently a reset preserves the corner reached by the preceding zoom.
These measurements are automated results. The owner separately passed P-05.

## Repository scenarios

Record app build, macOS version, display scale, input devices and any
failures or blocked checks when using these scenarios. The [seven original groups](../../user-guide/crossover-comparison.md#combined-native-acceptance-after-75-b)
map to zoom (05–07), history (08–13), states (14–17, 43–44),
comparison (01–04, 18–27), differences (28–33), ownership (24, 34)
and recovery (45–49). The third correction adds checks 50–55 for
legends, graphic proportions and branding. Run those with the related
comparison and export checks before the isolated recovery exercises.
Use [56–58](#impedance-defaults-for-correction-112) for the impedance
defaults in an isolated profile.

Make a filesystem copy of Anti.Dot in a new private test folder. Open
only that copy. Keep a second untouched copy for restarting a case.
Use a fresh export folder. Record initial layout, movement mode, series
and appearance so you can restore local choices afterward. Commit field
edits before comparing results. Allow updating indicators to settle.
If a measurement or device is unavailable, mark the case blocked or use
a suitable disposable fixture. Never change original measurements.

## Navigation and zoom

| ID | Check | Start | Action | Expected | Precaution |
| --- | --- | --- | --- | --- | --- |
| LS75-01 | Workspace grouping | Working copy in Drivers | Switch to Crossover and back twice | Set Reference, Compare, Layout, one divider, New Project, Appearance. The first three and divider disappear in Drivers | Keep the project open |
| LS75-02 | Dropdown controls | Crossover, no reference | Compare arrows on Compare, Layout and a title. Use Tab, Space, arrows and Escape. Include Content and editable Width in LS75-36 | Matching arrows, light outlined Layout, visible focus. Lists prefer below regardless of selection. Check above and scrolling near an edge | Try a second display if available. Direct actions have no arrow |
| LS75-03 | Narrow window | Long project and version names | Reduce to minimum size, set a reference, open Compare, then Clear | Restore, Clear, Compare, Layout, divider, New Project, Appearance in order. Navigation and icon tooltips remain accessible | Do not activate New Project |
| LS75-04 | Appearance and size | Minimum window | Toggle Light and Dark. Repeat with larger display text if available. Return to normal width | Legible titles, controls and arrows. Full labels return with space | Restore original display settings |
| LS75-05 | Reset anchor | Idle schematic at 150% | Pan to an identifiable junction near the upper-left corner. Click the percentage twice | 100% keeps the same upper-left point. Second click does nothing | Compare the corner just before Reset. Centered zoom can change it first |
| LS75-06 | Discrete zoom | Schematic focused, no draft | Step from 25% to 500% with +, reverse with Cmd+wheel and press Cmd+0 | All [24 levels](../../user-guide/schematic-editor.md#zoom-and-navigation) appear. Reset keeps the corner | Use Ctrl outside macOS. Pinch is continuous |
| LS75-07 | Fit content | Asymmetric drawing with a distant disconnected part | Pan, note top-left point, press F twice. Try toolbar and context menu with Properties open and closed | Corner stays fixed. Scale fits reachable captions, pins and bends within 25%–100%. No drift or part movement | Pan manually for parts above or left of the corner |

## History and circuit states

| ID | Check | Start | Action | Expected | Precaution |
| --- | --- | --- | --- | --- | --- |
| LS75-08 | Text versus project Undo | Saved working copy, selected C5 or another capacitor | Replace the final digit using Backspace and typing. Undo and redo locally, then confirm and use project Undo and Redo | Draft undo stays local. Project undo restores saved state. Redo restores value and modified mark | Record initial value |
| LS75-09 | Grouped steps | E12 nominal field focused | Press ↑ repeatedly without pauses, wait one second, press Shift+↑, leave the field and undo twice | One coarse operation reverses first, then the grouped steps | Keep within valid limits |
| LS75-10 | Trackpad and wheel | Editable loss field | Hover without focusing, then click and make two separate slow gestures. Undo each. Try one wheel detent | Hover alone preserves value. Separate gestures undo independently. A detent produces one step | Momentum classification depends on device |
| LS75-11 | Numeric boundaries | Unset ESR or DCR | Type 0, confirm, clear, confirm, then try a negative loss | Explicit zero and Unset differ. Invalid entry returns to the previous setting | Avoid interpreting Unset as a measured value |
| LS75-12 | Group editing | Wired group in a duplicate | Shift-select two parts and an internal lead. Move, reconnect, delete, undo twice and redo twice | Each operation restores its own pins, bends, junctions and counts | Only release at intended reconnect rings. Undo afterward |
| LS75-13 | History branch | Confirmed component edit | Undo it, make a different edit and inspect Redo. Save the copy | Old redo branch disappears. Save clears the modified mark | Save only the copy |
| LS75-14 | Passive states | One resistor, capacitor and inductor | For each, use Properties to bypass, the direct Open Circuit action, then return to Active | Solid bridge, open switch and ordinary symbol match the state. Labels and counts stay unchanged | Restore all three before continuing |
| LS75-15 | Invalid network | Disposable duplicate with one series R between source and ground | Bypass that R, observe the diagnostic and undo | A source short gives explicit failure. Undo returns the original network | Use a simulation-only scratch version |
| LS75-16 | Partial edit | Valid multi-way copy | Open one series branch, inspect remaining paths and undo. Disconnect a terminal physically | Available paths stay identifiable. Open-terminal markers follow wiring independently of electrical state | A fully invalid network may show no curves |
| LS75-17 | Version isolation | Valid baseline | Duplicate twice. Name versions Base, Trial and Alternate. Change only Trial's capacitor and polarity, then switch to Base | Original component values, layout and polarity survive | Shared driver properties are separate from symbol polarity |
| LS75-18 | Cross-version history | Trial edited, Base active | Undo the Trial edit from Base and redo it | The affected version appears with the expected change | Finish with Trial active and all paths valid |

## Comparisons and integrated legends

| ID | Check | Start | Action | Expected | Precaution |
| --- | --- | --- | --- | --- | --- |
| LS75-19 | Compare limit | Trial active, two alternatives | In Compare check Base and Alternate. Switch to Base, then uncheck one other version | Three versions at most including active. Active trades places. Unchecking removes one overlay | Wait for available curves |
| LS75-20 | No shared row | Fixed SPL range, two comparisons | Set Reference, change a value, Clear, then clear comparison selection | No extra row or vertical plot movement during changes | Scientific axis adaptations may change margins |
| LS75-21 | Automatic legend | Single SPL with Automatic selected | Add a comparison, remove it, choose Always Show and Always Hide, add comparison again and restore Automatic | Auto follows visible overlays. Explicit on or off wins until reset | A hidden or unavailable curve has no entry |
| LS75-22 | Duplicate instances | Two SPL plots | Show only one legend. Try all four corners, drag to an interior point, resize dividers, maximize and restore | Only this instance moves. The legend stays inside. Double-clicking it does not maximize | Drag within the plot |
| LS75-23 | Name collisions | Two compared versions with matching names | Rename one to a unique long name. Hover the legend and open Legend → All Curves | No duplicate tooltip. Only duplicates need numbers. Full identity survives narrow labels and dense plots | Restore distinct names |
| LS75-24 | Reference ownership | Trial active, Set Reference | Change C5, check Reference Value, try to switch versions and cancel. Try removing a referenced measurement in Drivers and cancel | Original value stays available. Both cancellations keep reference and inputs | Cancel before removal. Use only embedded copies |
| LS75-25 | Line identity | Two comparisons and reference active | Select a driver in Compare, change Spinorama metric and both Directivity planes. Check a Data Tip and toggle impedance phase | Samples match owner, quantity and color. Reference uses dash-dot. All Curves shows signed angles without plane. Inspection retains plane | Check intermediate angles where available |
| LS75-26 | Live changes | Dense line plots, both comparisons and reference | Step a component rapidly. Change layouts, switch theme, maximize, then restore and reactivate a plot | Latest labels and curves agree. Position survives. No accumulating legends | Wait for final publication |
| LS75-27 | Pointer priority | Legend and Measurement Cursor visible | Hover a curve, cross the legend, drag it, wheel over it, right-click and resume inspection outside | Normal identification and Data Tips resume. Wheel adjusts the view. Context menu opens | Do not drag a splitter |

## Reference readings and maps

| ID | Check | Start | Action | Expected | Precaution |
| --- | --- | --- | --- | --- | --- |
| LS75-28 | Signed differences | Active reference, changed nominal value | At one supported frequency read matching current and reference SPL, impedance and Group Delay values | Δ Reference equals current minus reference in dB, Ω and ms | Compare like quantities and allow display rounding |
| LS75-29 | Phase wrap and gaps | Phase traces near ±180° | Read supported samples on both sides and move across a gap or wrap | Differences use the shortest signed angle in [−180°, 180°). Unsupported readings disappear | Do not interpolate a wrapped interval by hand |
| LS75-30 | DI and angles | Matching spatial settings | Inspect a DI curve and a selected off-axis pair. Change spatial settings and inspect again | DI uses original dB. Incompatible evidence suppresses the difference | Restore the previous spatial settings |
| LS75-31 | Sonogram modes | Horizontal and vertical data with reference | For each plane choose Current, Reference and Difference under Temporary Reference | Correct identity and scale, no line legend, blank unsupported regions, difference limited to ±10 dB for color | Check both range ends. Missing data is not zero |
| LS75-32 | Normalization | Difference mode | Compare raw and normalized views at 0° and away from the axis | Normalized 0° is zero on common finite support. Off-axis changes show angular shape | No result without a valid common axis |
| LS75-33 | Clear and Restore | Active reference and a confirmed change | Clear. Set a new reference, change again, Restore, then Undo | Clear keeps edits. Restore reverts the second edit. Undo returns the experiment. Reference ends and maps return to Current | Preserve comparison checks |
| LS75-34 | Shared corrections | Same assigned driver in two versions | Set Reference, change a shared level correction, Restore, then inspect both assignments | Restored version has its original correction. Other version keeps the changed driver | Avoid replacing recordings |

## Graphics and purchases

| ID | Check | Start | Action | Expected | Precaution |
| --- | --- | --- | --- | --- | --- |
| LS75-35 | Complete schematic | Panned view, selected part, several versions | Choose another version in Export Graphics. Toggle grid, values, branding and project/version labels. Expand preview | Complete drawing, including disconnected parts and states. No controls. Title stays centered with and without branding. Long names clear the wordmark | Keep active version unchanged |
| LS75-36 | PNG output | Dark app, light output | Check nine presets and 1200 px default. Enter 2400, confirm with Return and try an invalid width. Toggle transparency and try Dark | Correct width and content-based height in Automatic. Invalid draft blocks output. Default two-color branding. No checkerboard in file | Use matching backgrounds. Test dropdown near a screen edge |
| LS75-37 | Single diagram | Two SPL views with different ranges, comparison and reference | Check all nine types, duplicate position names and a hidden type. Select a version outside Compare. Toggle overlays and legend, try a forced corner | Correct owner, ranges and hidden configuration. No duplicated owner or reassigned reference. Missing data explained. Screen unchanged | Check each extremum alone, both and neither on Impedance. Automatic omits lone System unless requested |
| LS75-38 | Layout export | Asymmetric 1+2 with seven horizontal angles, then a sonogram | Compare Automatic and Outside. Try A4 landscape, A3 portrait, US Letter and maximized. Change version and restrict impedance frequency | Compact keys clear curves and primary extrema or wrap below axes. Sharp PDF text and centered title. Correct proportions, scales and isobars | Check extrema against in-range samples. Sonogram detail is bounded |
| LS75-39 | Export safety and preferences | Existing disposable PNG | Decline replacement, try invalid destination. Cancel with branding off and custom width. Reopen after restart, then Reset | Existing output intact. Valid choices persist, including Light or Current. Fresh active version and filename. Reset restores branding and 1200 px. History, reference and appearance unchanged | Use disposable folders. Check separate last successful directories with LS75-42 |
| LS75-40 | Purchase quantity | Duplicate with identical 10 Ω R1 and R3 plus R2 and R10 | Open Export Bill of Materials…, Grouped, two speakers. Switch to Individual and sort by designation, then value | Optional box, Designation, Component, Value, losses, Tolerance, Qty., Total. Matching pair gives 2 and 4. R2 precedes R10 | Check short totals, category separators and values such as 680 µH |
| LS75-41 | Physical differences | Mixed DCR, ESR, tolerance, disconnected parts and inactive states | Hide losses, toggle drivers and Include Bypassed and Open Components. Change version and speaker count | Separate specs, disconnected parts counted, inactive values annotated when included. Only real exclusions noted. Empty print columns disappear, 0 Ω remains | No State or Disconnected columns. Check parts before purchase |
| LS75-42 | CSV and PDF | Dark app, long international names, multiple pages | Try delimiters and decimals, import one UTF-8 CSV. Compare both papers, orientations and boxes. Expand, choose four speakers, close and reopen, then Reset | CSV numbers and units separate. White pages, dark text, optional red Studio, wrapped names and repeated numbered headers. Four retained. Reset gives two, A4 portrait and branding on, graphics unaffected | Use synthetic formula-like names. Check Light and System Default during theme review |

## Persistence and isolated recovery

For LS75-45 through LS75-49 use a disposable OS account or isolated test
machine with its own empty application data directory. Create synthetic
scratch projects there. No Anti.Dot data, other running work or personal
recovery journals may be present. If isolation is unavailable, leave
these cases pending. Simulate interruption only in that isolated test
instance after confirming writing has finished.

| ID | Check | Start | Action | Expected | Precaution |
| --- | --- | --- | --- | --- | --- |
| LS75-43 | All-active save | All versions active electrically, comparisons and reference present | Save As a new file, reopen, check versions, legend position and Undo | Schema 3 compatible. Fresh history, no reference or comparison selection. Local presentation remains | Inspect schema only on a read-only duplicate if desired |
| LS75-44 | State save | One inactive passive in another version | Save As another new file, reopen, switch versions and inspect state, values and counts | Schema 4 keeps the overrides. All-active version remains unchanged | Keep the earlier file. Older builds may reject schema 4 |
| LS75-45 | Named recovery | Isolated saved scratch project | Change a value, wait over a minute for a completed journal, interrupt the test process and restart. Cancel, then restart again | Prompt shows correct name, location and time. Cancellation retains recovery | Only interrupt the disposable process |
| LS75-46 | Saved versus recovered | Named journal from 45 | Choose Open Saved Version. Restart without editing, choose Recover Project and Save As a different file | Saved version unchanged. Recovery opens modified and keeps only confirmed project content | Compare both scratch files |
| LS75-47 | Unnamed recovery | Isolated new unsaved scratch project | Confirm an edit, wait for a generation, interrupt and restart. Recover and Save As | No saved-version option. A new path is required | Draft text and recent unsaved seconds may be absent |
| LS75-48 | Older generation | Isolated scratch journal with two distinct completed generations | With test process stopped, move only the newest generation out of the scratch journal. Restart, inspect the older edit and discard the test recovery | Earlier valid revision offered. Discard prevents another prompt | Skip unless the newest generation is unambiguous. Never alter a personal journal |
| LS75-49 | Live instance | Isolated modified scratch project with completed recovery | Leave first instance running and start a second. Close second normally, then save and close first | Second instance skips locked recovery. Clean exit retires the saved journal | Do not open the same file for writing twice |

## Additional legend and output checks

| ID | Check | Start | Action | Expected | Precaution |
| --- | --- | --- | --- | --- | --- |
| LS75-50 | Seven angles | Horizontal Directivity in 1+2, seven angles, no overlays | Choose Automatic, then Always Show. Drag, maximize, change theme and restore. Check another instance after restart | Automatic hides the key. All seven entries fit at normal size. Text and samples stay opaque above a translucent background. Mode and position stay local | Check larger fonts where available |
| LS75-51 | Source identities | Same angles, Automatic | Set Reference alone. Add two comparisons with all seven angles selected. Remove reference. Hide comparison angles in one plot | Current and Reference first. The combined key identifies sources by name and stroke. Only visible sources appear. Full signed labels remain available | Check both sides, DI, overlapping curves and Data Tips |
| LS75-52 | Dense legend | Always Show, many angles or long names | Narrow the plot, click the compact button and scroll to the last entry. Close and choose Always Hide. Export with Include Legend | No cut rows or header movement. Cursor, impedance extrema and sonogram scales remain independent. Export keeps individual labels | Try the All Curves menu and a forced outside legend |
| LS75-53 | Complete PNG dimensions | Graphics Reset, width 1200 px | Check Automatic for drawing and layout, 3:2 for a single plot. Try each fixed shape and a custom 1379 × 1001. Enter a blank or excessive height | File sizes match the [table](../../user-guide/export.md#aspect-ratio) including headers and outside keys. Invalid drafts retain preview and block export | Check round symbols, extrema, log axis and asymmetric splitters. Avoid writing huge files |
| LS75-54 | PDF shape | Branded graphic, portrait A4 | Try 21:9, then Custom 4:5 on landscape Letter. Compare schematic, impedance and a layout with a sonogram | Paper unchanged. Graphic centered with natural whitespace. Title centered, vector labels sharp, symbols undistorted. Preview and file agree | Check automatic collisions and outside legends |
| LS75-55 | Saved preferences | Different ratios for all three contents | Save custom PNG and PDF choices by closing with Escape. Disable BOM branding. Reopen after restart, change projects and versions. Reset each dialog separately | Ratios and valid dimensions return. Both wordmarks default on. Disabling one leaves the other independent. Reset affects only its own dialog. CSV stays unbranded | Record previous choices before Reset |

Restore the recorded local choices. Keep the untouched copy, test outputs
and notes separate from the original project and application repository.

## Alpha correction package

Use the [consolidated owner checklist](ersttest-de.md) for the old and
updated Windows VM, driver symmetry, the existing impedance checks below
and exact schematic view restoration. Keep both VM results separate from
server tests. No publication before owner acceptance.

## Impedance defaults for correction 1.12

Pending native review. Record the platform and build separately from the
earlier results. Use an isolated profile and a project with distinct
measured and simulated extrema inside both axes.

| ID | Check | Start | Action | Expected | Precaution |
| --- | --- | --- | --- | --- | --- |
| LS75-56 | First launch | Empty preferences | Open Drivers and two Crossover impedance plots. Hide and show the legend where available. Switch Light and Dark, narrow the plots, maximize and restore | Each plot has one checked Show Min/Max action. Both values in Ω and frequencies in Hz appear where space permits. Markers stay independent of the legend | Check phase, cursor, Outside view and the Ω tooltip when labels cannot fit |
| LS75-57 | Saved choices | A profile with a previously saved off choice | Check the old choice. Turn Show Min/Max off in Drivers and one Crossover plot, leave the other on and restart. Try Reset Diagram Layout, then Reset View on each disabled plot. Restart again | Each choice survives independently. Layout reset preserves it. Reset View restores both markers only on the target plot. No project modification | Use a copy of the test profile. Check an older shared off choice on the original positions only |
| LS75-58 | Graphics | Fresh export preferences with screen markers hidden | Preview and export PNG and PDF for a single diagram and a layout. Toggle Include Legend, then each impedance option separately. Restart and check the saved choices. Use Graphics Reset | Both options start on. Each can be turned off alone or together. Files match the preview with Ω and Hz. Reset restores both. Screen choices stay unchanged | Compare against samples in the exported frequency range. Check label clearance in both themes |
