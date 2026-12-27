# Product decisions

- **8.6-A1 diagram controls.** Move the resonance groups, calculation limit
  and axis link into the diagram. Sort cutoff labels by measured screen
  position on the increasing frequency axis, including export. Use 60–110
  dB SPL with a 5 dB major interval for every absolute level view. Preserve
  manual navigation. Never derive calibrated level limits from curve data.

- **8.6-A1.** Compare live Simulation variants only. Cabinet Designer and
  Resonances share the active cabinet and chamber, with immediate validated
  moves and one history step per drag. Keep Resonances single-system.
  Retain Crossover Set Reference and Compare. The planned cabinet target
  comparison is separate. Start new volume fits on Depth. Add T stock and
  divided Window stock with [conditional storage](../development/project-format.md#schema-17).
  See the [acceptance checklist](acceptance-86a.md#a1-acceptance-checklist).
  These choices supersede previous enclosure comparison and placement rules.
- **8.6-A.** Driver selection starts a saved acoustic study. Keep geometry
  in Cabinet Designer. Share project voltage and driver data. Duplicate
  an alignment without linking variant parameters. The T/S pencil writes
  to a verified library record with explicit scope.
  Keep Resonances separate until [8.6-B](roadmap.md#phase-86-b).
  Await [owner acceptance](acceptance-86a.md) before further work.
- **8.5-R2.** Merge comparison and live enclosure editing in Simulation.
  Retire detached acoustic parameter studies. Use Undo and Duplicate. Preserve direct net volume and physical constraints.
  Keep Resonances for frequency locations.
  Replace single-order controls with a normalized family overview and
  show the full existing response below it. Gate position-dependent
  radiation, internal absorbers and distributed damping on independent
  validation. [Limits](../science/internal-modes.md#position-and-port-output).

- **8.3.2-A.** Mark suggestions inside the existing type popup.
  Choose Bass Reflex only when it is the sole recommendation at first
  setup. Keep manual decisions. Start the comparison page at 1 + 2. Allow one
  optional capacitor under Signal, with no change to the base alignment.

- **8.3.2.** Start new designs in Net Volume with Butterworth Target Qtc.
  Preserve existing choices. A deliberate net or dependent dimension edit
  changes to Fixed Volume in the same history entry. Retain the requested
  alignment. Use the existing Curves control for Driver, Port and Total.
  Automatic vent alignment followed in 8.3.2-A. Passive response is pending.

- **8.3.1.** V6.5 is the provisional UI baseline. Closed Box uses
  explicit fields only. An existing impedance trace may include a cabinet
  load. Keep it independent even if described as free air. Defer
  [dedicated free-air storage](roadmap.md#free-air-impedance-measurement).

- **Implemented.** [GPL v3.0](../../LICENSE) and [offline-first desktop design](../development/architecture.md)
  keep the source available and local project work independent of cloud services.
- **Approved.** One shared project, with Drivers, optional Enclosure and
  Crossover in that order. Existing [measurement-based workflows](enclosure.md)
  remain usable without a cabinet model.
- **Accepted through Phase 8.1.4.** The [offline Driver Library](product-requirements.md#user-driver-library)
  is a tab under Drivers. Keep the data independent of projects. Start empty,
  support photos and classification icons, omit favorites and copy records
  independently in both directions. Use [SQLite and portable archives](../development/driver-library.md)
  for PDF attachments. Projects retain textual references and URLs.
- **Implemented for 8.2.3-A.** [Classification](enclosure.md#assignment-rules)
  determines electrical eligibility and chamber role. Preserve incompatible
  historical references and require explicit repair.
- **Implemented for 8.2.5.** Follow V4 in two shared views with independent
  widths. One volume per new variant, one active driver identity and
  explicit replacement. Preserve older volumes and mixed assignments.
  Extend unreleased schema 7 in place. Keep geometry per
  chamber, external dimensions canonical and displacement overrides per instance.
- **Implemented for 8.2.1.** Keep chamber ownership separate from physical
  construction. Store portable associations in [schema 7](../development/project-format.md#schema-7).
- **Implemented for 8.2.3-B.** Preserve both [volume definitions](enclosure.md#volume-definition).
  The direct entry is already net. Keep simulation inputs independent of Qt.
- **Implemented for 8.2.4.** Use explicit fixed or target modes and
  [lossless tuning estimates](../science/enclosure-tuning.md). Require a
  unique mass policy before calculating an inverse. Keep construction and
  response simulation separate.
- **Accepted for Alpha 7.** Include the whole-library progress dialog fix.
  No separate Alpha 6 maintenance release is planned.
- **Alpha 7 scope.** Release standalone simulation through Bass Reflex.
  Defer low-frequency integration and passive radiator acoustics. See the [sequence](roadmap.md#enclosure-after-publication).
- **Alpha 5 scope.** Windows installer, portable ZIP and manual update
  discovery. See the [roadmap](roadmap.md#approved-sequence) for deferred updates.
- **Earlier releases.** [Windows x64 releases](history/releases.md) through
  Alpha 4 were portable only. Continue testing, reliability work and feedback.
  The [current order](roadmap.md#approved-sequence) postpones 7.9-B3 through
  B8. No programming language migration has been selected.
- **Approved future capability.** Generate [PDF plans and material lists](enclosure.md#construction-plans)
  from cabinet geometry to keep dimensions consistent. **Proposed** phase
  assignments 8.6 and 8.7 still require review. DXF and CNC remain proposals.
