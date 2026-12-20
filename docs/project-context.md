# LoudspeakerStudio project context

LoudspeakerStudio is a personal, AI-assisted open-source project under
[GNU GPL v3.0](../LICENSE). Its goal is a reliable offline-first desktop
tool for professional loudspeaker engineering. The cross-platform
architecture targets macOS, Windows and Linux. Check the
[development status](development-status.md) for actual platform evidence.

## What exists and where it is going

Today a designer can import measurements, manage project drivers, edit
and compare passive crossover versions, simulate electrical, acoustic
and directional behavior, and export diagrams and bills of materials.
The longer-term workflow adds reusable driver selection, optional cabinet
design and simulation, component purchasing support and construction
documentation. Measurement-based design must remain independent.

## Working with the owner

- Discuss planning and explain results in accessible German. Write code
  and technical documentation in English. The initial UI is English.
- Assess proposals critically. Explain costs, disadvantages and alternatives.
  Distinguish suggestions from approved requirements. Consolidate each
  assignment into a complete, unambiguous scope.
- The owner makes final product decisions and performs native visual
  acceptance. Obtain explicit approval for significant product or architecture
  decisions and changes to established workflows or interactions.
  Commits, pushes and publication each require authorization for that task.
- Scientific correctness comes first. Document sources, assumptions,
  complex phase and timing conventions. Use SI internally and convert
  explicitly. Validate independently against analytical cases. Keep measured
  data distinct from estimates, protect regressions and tolerances, check
  stability and reject unreliable results explicitly.

## Recover a session

Start with [AGENTS.md](../AGENTS.md) and the [handover](development-status.md).
Follow their Git synchronization rules, check the actual revision and
working tree, and review outstanding validation before editing. Use the
current assignment for authority. Record relevant outcomes in the handover.
Consult the decision index for context and the linked specifications for
details. Refer unresolved conflicts to the owner.

| Topic | Authoritative references |
| --- | --- |
| Direction | [Vision and roadmap](product-vision.md), [requirements](product-requirements.md), [product decisions](decisions/product-decisions.md) |
| Engineering | [Architecture](architecture.md), [project persistence](project-format.md), [measurement import](measurement-import.md) |
| Calculation | [Scientific decisions](decisions/scientific-decisions.md), [network solver](network-solver.md), [acoustic response](acoustic-response.md), [summation](acoustic-summation.md), [result quality](result-quality.md) |
| Interaction | [UI decisions](decisions/ui-decisions.md), [design guidelines](ui-design-guidelines.md), [simulation workspace](simulation-workspace.md) |
| Directivity | [Spatial analysis](live-spatial.md), [sonograms](sonograms.md), [Spinorama](spinorama.md) |
| Future cabinets | [Enclosure requirements](enclosure.md), [V3 study](design-studies/enclosure/README.md) |
| Alpha | [Windows distribution](windows-alpha.md), [native acceptance](ersttest-de.md) |
