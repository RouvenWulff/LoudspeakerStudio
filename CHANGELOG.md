# Changelog

These pre-releases are listed in publication order, newest first.
Each linked release includes its downloads and corresponding sources.

## [0.1.0 Alpha 12](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.12)

- Erste eigenständige [Mac-Versionen](docs/macos.md) für Intel und Apple
  Silicon. Windows x64 bleibt als Installer und portable ZIP verfügbar.
- Beim Bearbeiten der Frequenzweiche zeichnet die Anwendung weniger
  unveränderte Elemente neu. Die Gehäusesimulation nutzt passende
  Zwischenergebnisse beim Wechsel zwischen Varianten wieder.
- Die Anwendung gibt weitere Qt-Ressourcen nach dem Schließen frei.
  Bei umfangreichen Projekten kann der Speicherbedarf weiterhin steigen.
- DATS-Impedanzmessungen lassen sich mit Parameterblock importieren.
  Die gespeicherten Treiberparameter bleiben erhalten. Die Winkelerkennung
  versteht jetzt auch Dateinamen wie `HT 15.txt` und `TMT -15.frd`.
- Vor dem Umstieg Projekte sichern und die Treiberbibliothek exportieren.

## [0.1.0 Alpha 11](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.11)

- Back up projects and export the Driver Library before upgrading. Editing
  a linked library driver now preserves unrelated local parameters. Values
  overwritten in earlier versions cannot be recovered automatically.
- Improve project saving, recovery, migration and library import checks.
  Prevent accidental wheel edits over inactive fields.
- Keep resonance plots tied to the selected cabinet. Check port clearance,
  flush lengths, repeated modes, passive radiator loading and coil fits.
- Check equivalent angles, measurement references, phase and units before
  combining measurements. Flag extrapolated coil resistance and explain
  the half-space assumption of the bass extension.

## [0.1.0 Alpha 10](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.10)

- Start a simulation with a project or library driver. Compare named,
  colour-coded designs and toggle their individual contributions.
- Edit linked Thiele-Small data with protection against competing changes.
- Place drivers and ports graphically. Divide cabinets into chambers,
  inspect net volumes, interference and dimensioned bracing, including
  T braces and multi-window plates.
- Follow the same cabinet in Resonances. Select cavity and duct modes.
- Use common SPL defaults, ordered cutoff labels and PNG/PDF export.
- Recognize two-digit alpha versions and beta releases in the update check.
- Save separate copies. New cabinet and simulation features can require
  formats 10–17. Alpha 9 cannot read these formats.

## [0.1.0 Alpha 9](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.9)

- Import unambiguous measurements directly with per-file decimal detection.
  Conflicts still require a decision.
- Select coil core and wire size. Use a continuous DCR-2 estimate or
  enter measured resistance. Review DCR in the schematic and coil data
  in the bill of materials. Tolerance has its own editable default.
- Extend on-axis bass with an existing sealed, vented or passive radiator
  design. Adjust the blend and compare the two alternative system sums.
  Electrical impedance and directional data remain measured.
- Preserve older projects with Save As before using formats 8 and 9.

## [0.1.0 Alpha 8](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.8)

- Simulate passive radiators with shared trim mass, combined radiation
  and individual travel. Mathematical validation is complete. Physical
  validation against measured enclosures is pending.
- Show a native Windows splash screen and avoid flashing driver fields.
- Prefill an editable 0° for a single acoustic measurement without a
  detected angle. Preserve batch checks and replacement confirmation.
- Read three-column ZMA exports with a response-only Data declaration.
- Keep an Alpha 7 copy before saving new passive loss settings.

## [0.1.0 Alpha 7](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.7)

- Design enclosures in Simulation, Cabinet Designer and Analysis. Explore
  Closed Box, Bass Reflex, GHP and BRHP with independent design variants.
- Compare recommended alignments and preferred port bores. Edit tuning or
  physical length and inspect the frequency achieved with whole millimetres.
- Keep small crossover currents visible through the final rounding step.
  Wiring feedback stays in the lower left. Whole-library import no longer
  leaves a delayed progress window in front of Merge or Replace.
- Projects with enclosure variants require format 7. Save a separate copy
  for older versions. Passive radiator acoustics and low-frequency merging
  with measured crossover responses remain future work.

## [0.1.0 Alpha 6](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.6)

- Align terminals horizontally and vertically with Smart-Guides.
- Preview and connect intermediate terminals when drawing wires. The editor
  rejects ambiguous routes and unintended component bypasses.
- Saved circuits retain their electrical connections. Review old wires that
  cross open terminals and redraw them where a connection was intended.

## [0.1.0 Alpha 5](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.5)

- Organize a personal Driver Library with search, comparisons, photographs,
  dimensions, technical illustrations, measurement details and PDF references.
  Share driver and library archives. Recover backups and detect stale edits.
- Reuse electrical results during crossover edits, redraw the schematic
  incrementally and place the initial source one grid step lower.
- Use the Windows installer with file associations and consent-based Visual C++
  installation, or keep using the portable ZIP. Check manually for new
  releases under Help. Both Drivers views reserve more space for classification.
- Use **Save As…** to keep an older project when saving extended driver
  data in format 6. Alpha 4 cannot open this format.

## [0.1.0 Alpha 4](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.4) · 2026-12-20

- Directivity, Spinorama and sonograms keep compatible curves and images visible
  during edits, including mirrored and partial angular coverage. Inspection
  and export of previous results pause until the replacement arrives.
- **Updating…** appears only after 500 ms without another edit if work is
  still pending. Calculations can start immediately. Errors and missing data
  remain visible without waiting for the indicator.

## [0.1.0 Alpha 3](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.3) · 2026-12-20

- Revisiting a component value can reuse a solve when the circuit and scientific
  inputs match. Rapid wheel edits preserve each increment and share redraws.
- Directional plots and sonograms can update during scrolling, ahead of
  Spinorama. Large sweeps and detailed maps can still lag behind edits.
- Switching to Drivers stops requests for Crossover plots. Restored plots
  use the current project and version.
- The horizontal mirroring dropdown and note clarify the automatic choice
  while preserving existing driver settings and legacy projects.

## [0.1.0 Alpha 2](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.2) · 2026-12-20

- **Disconnect on move** became the schematic default. Saved preferences still apply.
- The horizontal symmetry note takes less space. Its explanation remains
  available in the tooltip and to screen readers.

## [0.1.0 Alpha 1](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.1) · 2026-12-20

- First public portable Windows x64 build. Manage project drivers and measurements,
  edit passive circuits and inspect electrical and acoustic results.
- Explore directivity, sonograms and Spinorama where coverage permits.
  Compare crossover versions or use a temporary reference.
- Export graphics and bills of materials and switch between light and dark themes.
