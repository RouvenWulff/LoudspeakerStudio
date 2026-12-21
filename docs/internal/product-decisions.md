# Product decisions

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
- **Alpha 7 scope.** Standalone simulation and optional low-frequency
  integration in Crossover are both required. See the [sequence](roadmap.md#enclosure-after-publication).
- **Alpha 5 scope.** Windows installer, portable ZIP and manual update
  discovery. See the [roadmap](roadmap.md#approved-sequence) for deferred updates.
- **Earlier releases.** [Windows x64 releases](history/releases.md) through
  Alpha 4 were portable only. Continue testing, reliability work and feedback.
  The [current order](roadmap.md#approved-sequence) postpones 7.9-B3 through
  B8. No programming language migration has been selected.
- **Approved future capability.** Generate [PDF plans and material lists](enclosure.md#construction-plans)
  from cabinet geometry to keep dimensions consistent. **Proposed** phase
  assignments 8.6 and 8.7 still require review. DXF and CNC remain proposals.
