# Product decisions

- **Implemented.** [GPL v3.0](../../LICENSE) and [offline-first desktop design](../development/architecture.md)
  keep the source available and local project work independent of cloud services.
- **Approved.** One shared project, with Drivers, optional Enclosure and
  Crossover in that order. Existing [measurement-based workflows](enclosure.md)
  remain usable without a cabinet model.
- **Local implementation, pending final acceptance.** The [offline Driver Library](product-requirements.md#user-driver-library)
  is a tab under Drivers. Keep the data independent of projects. Start empty,
  support photos and classification icons, omit favorites and copy records
  independently in both directions. Use [SQLite and portable archives](../development/driver-library.md)
  for PDF attachments. Projects retain textual references and URLs.
- **Approved future milestone.** After 8.1 acceptance and before 8.2, prepare
  the Windows installer, portable ZIP and optional update workflow described
  in the [roadmap](roadmap.md#approved-sequence). Preserve Enclosure numbering.

- **Released.** [Portable Windows x64](history/releases.md) is the only
  packaged distribution. Continue testing, reliability work and feedback.
  The [current order](roadmap.md#approved-sequence) postpones 7.9-B3 through
  B8. No programming language migration has been selected.
- **Approved future capability.** Generate [PDF plans and material lists](enclosure.md#construction-plans)
  from cabinet geometry to keep dimensions consistent. **Proposed** phase
  assignments 8.6 and 8.7 still require review. DXF and CNC remain proposals.
