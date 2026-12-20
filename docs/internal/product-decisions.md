# Product decisions

- **Implemented.** [GPL v3.0](../../LICENSE) and [offline-first desktop design](../development/architecture.md)
  keep the source available and local project work independent of cloud services.
- **Approved.** One shared project, with Drivers, optional Enclosure and
  Crossover in that order. Existing [measurement-based workflows](enclosure.md)
  remain usable without a cabinet model.
- **Approved for future work.** A personal [offline driver library](product-requirements.md#user-driver-library)
  starts empty. Independent project copies preserve designs when library
  entries change. SQLite is planned. Schema and exchange format remain open.
- **Released.** [Portable Windows x64](history/releases.md) is the only
  packaged distribution. Continue testing, reliability work and feedback.
  The [current order](roadmap.md#approved-sequence) places the audit and
  evidence-based optimizations before 8.1. The earlier parallel start
  is superseded. No programming language migration has been selected.
- **Approved future capability.** Generate [PDF plans and material lists](enclosure.md#construction-plans)
  from cabinet geometry to keep dimensions consistent. **Proposed** phase
  assignments 8.6 and 8.7 still require review. DXF and CNC remain proposals.
