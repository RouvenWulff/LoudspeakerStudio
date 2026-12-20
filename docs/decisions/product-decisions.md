# Product decisions

- **Implemented.** [GPL v3.0](../../LICENSE) and [offline-first desktop design](../architecture.md)
  keep the source available and local project work independent of cloud services.
- **Approved.** One shared project, with Drivers, optional Enclosure and
  Crossover in that order. Existing [measurement-based workflows](../enclosure.md)
  remain usable without a cabinet model.
- **Approved for future work.** A personal [offline driver library](../product-requirements.md#user-driver-library)
  starts empty. Independent project copies preserve designs when library
  entries change. SQLite is planned. Schema and exchange format remain open.
- **Approved sequence, native acceptance pending.** Start with a
  [portable Windows x64 Alpha](../windows-alpha.md). Use feedback,
  independent comparisons and reliability work in 7.8. After external
  publication, 8.1 can proceed in parallel without a feedback threshold.
  See the [roadmap](../product-vision.md).
- **Approved future capability.** Generate [PDF plans and material lists](../enclosure.md#construction-plans)
  from cabinet geometry to keep dimensions consistent. **Proposed** phase
  assignments 8.6 and 8.7 still require review. DXF and CNC remain proposals.
