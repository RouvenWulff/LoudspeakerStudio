# Product decisions

- **Implemented.** [GPL v3.0](../../LICENSE) and [offline-first desktop design](../development/architecture.md)
  keep the source available and local project work independent of cloud services.
- **Approved.** One shared project, with Drivers, optional Enclosure and
  Crossover in that order. Existing [measurement-based workflows](enclosure.md)
  remain usable without a cabinet model.
- **Local implementation, pending acceptance.** The [offline Driver Library](product-requirements.md#user-driver-library)
  is an independent workspace. Start empty, support optional photos and
  classification icons, omit favorites and copy records independently in
  both directions. Use [SQLite and portable archives](../development/driver-library.md).

- **Released.** [Portable Windows x64](history/releases.md) is the only
  packaged distribution. Continue testing, reliability work and feedback.
  The [current order](roadmap.md#approved-sequence) postpones 7.9-B3 through
  B8. No programming language migration has been selected.
- **Approved future capability.** Generate [PDF plans and material lists](enclosure.md#construction-plans)
  from cabinet geometry to keep dimensions consistent. **Proposed** phase
  assignments 8.6 and 8.7 still require review. DXF and CNC remain proposals.
