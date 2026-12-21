# Documentation migration inventory

The [Alpha 4 tree](https://github.com/RouvenWulff/LoudspeakerStudio/tree/29eeae8040474abc77f88cfa368665cff95180d4)
is the recoverable baseline for 7.8-H. To inspect an original, use
`git show 29eeae8:docs/product-vision.md` with the desired old path.
Use the [handover](handover.md) for current work. Historical instructions
record past work and confer no approval.

## Destination map

Original names below are relative to `docs/` unless marked as root.
A link identifies the current source for each topic. The previous status
file covered many design and validation decisions in one reverse chronological
record. The new status points into that record instead of repeating it.

| Original | Destination and knowledge retained |
| --- | --- |
| Root README | [Public entry](../../README.md) retains the logo, personal motivation, AI disclosure and license. [Operating guide](../user-guide/getting-started.md) carries the detailed workflow. [Setup](../development/setup.md) carries environment, editor, launch, developer examples, API links, CI matrix and troubleshooting. |
| Root AGENTS | [Development rules](../../AGENTS.md) retain scientific, safety, validation and Git requirements. The role name, documentation paths, maintenance cadence and native release gate are explicit. |
| development-status | [Historical log](history/development-log.md) preserves the checkpoint narratives, failed experiments, validation counts, judgments, Git references and pending items. [Status](development-status.md) and [handover](handover.md) replace it for live use. |
| project-context and decisions/ | [Context](project-context.md) indexes [product](product-decisions.md), [science](scientific-decisions.md) and [UI](ui-decisions.md) decisions, including alternatives and exclusions. |
| product-vision | [Roadmap](roadmap.md) owns sequencing. [Backlog](backlog.md) owns deferred work, exclusions and research. [Earlier plan](history/alpha-plan.md) preserves the milestone table, first release gates, comparison protocol and feedback triage. |
| product-requirements and ui-design-guidelines | [Requirements](product-requirements.md) and [design guidelines](ui-design-guidelines.md) retain the original distinctions between intended behavior, implementation, optional choices and proposals. |
| enclosure and design-studies/enclosure | [Enclosure](enclosure.md) retains cabinet variants, volume, increments, ports, resonances, absorber, limits, manufacturing, integration and research. The [V3 study](../design-studies/enclosure/README.md) stays in place. Its HTML is unchanged. |
| architecture and project-format | [Architecture](../development/architecture.md) and [project format](../development/project-format.md) retain module boundaries, immutable data, scheduling, schemas, migration, file safety and local preferences. |
| measurement-import and schematic-editor | [Measurements](../user-guide/measurement-import.md) and [schematic editing](../user-guide/schematic-editor.md) retain import evidence, units, symmetry, assignment, wiring, movement and keyboard rules. |
| simulation-workspace, appearance, diagram-headers and diagram-layouts | [Workspace](../user-guide/simulation-workspace.md), [appearance](../user-guide/appearance.md), [headers](../user-guide/diagram-headers.md) and [layouts](../user-guide/diagram-layouts.md) retain interaction, scaling, axis links, measurements and platform limits. |
| crossover-comparison and export | [Comparison](../user-guide/crossover-comparison.md) and [export](../user-guide/export.md) retain temporary references, undo, recovery, visibility, graphics preferences and purchasing formats. |
| network-solver, current-balance and electrical-response | [Solver](../science/network-solver.md), [current balance](../science/current-balance.md) and [electrical response](../science/electrical-response.md) retain topology, RMS conventions, diagnostic limits, original numerical failures and reliability checks. |
| acoustic-response, acoustic-summation and group-delay | [Response](../science/acoustic-response.md), [sum](../science/acoustic-summation.md) and [delay](../science/group-delay.md) retain complex data, timing, physical references, gaps, cancellation and reconstruction experiments. |
| spinorama, rear-energy and result-quality | [Spatial definitions](../science/spinorama.md), [rear coverage](../science/rear-energy.md) and [quality](../science/result-quality.md) retain definitions, sources, estimates, coverage and holdouts. [Spatial milestones](history/spatial-milestones.md) retains the implementation sequence. |
| live-spatial, sonograms, adaptive-sonograms and error-presentation | [Live analysis](../science/live-spatial.md), [maps](../science/sonograms.md), [adaptive rendering](../development/adaptive-sonograms.md) and [diagnostics](../development/error-presentation.md) preserve data ownership, provenance, paint behavior, resolution and resource evidence. |
| performance-a, performance-axes and performance-wheel | [A and A.1](history/performance-a.md), [axes](history/performance-axes.md) and [wheel input](history/performance-wheel.md) retain baselines, methods, results and unresolved costs. |
| pre-sonogram-review, visual-refinements and wire-review | [Memory](history/pre-sonogram-review.md), [presentation](history/visual-refinements.md) and [wiring](history/wire-review.md) retain rejected approaches and review evidence. |
| phase-75-acceptance and ersttest-de | [7.5 retest](history/phase-75-acceptance.md) and [Alpha 1 checklist](history/ersttest-de.md) retain case IDs, outcomes and deferred native checks. |
| alpha-release, windows-alpha and windows-alpha-de | [Workflow](../development/alpha-release.md) covers rehearsal and promotion. [Windows packaging](../windows-alpha.md) stays at the source companion's documented path. The [German guide](../windows-alpha-de.md) remains byte-identical at the build input path. |
| GitHub releases | [Changelog](../../CHANGELOG.md) covers user changes. [Release evidence](history/releases.md) records published revisions and the corrected Alpha 4 provenance. |

## Independent review against the baseline

A separate comparison used the 46 original Markdown files in the root and
`docs/` from `29eeae8`. It compared paragraphs independently of link paths,
then checked changed passages against their new purpose. Every original
technical table row, external URL, revision identifier and measured value
with a unit was accounted for. The two changed table rows in the context
index point to the split backlog and historical checklist. The setup example
adds the documented pip prerequisite before using dependency groups.
The original design study HTML and packaged German guide match the
baseline byte for byte.

A fresh reader can use the [handover](handover.md) to distinguish shipped
behavior from approved designs, locate remaining research, identify the
next audit and find the maintainer's authorization rules without chat history.
The following distinctions matter when reading the older records.

- The long log remains searchable by original checkpoint. Earlier Intel
  validation, Apple Silicon visual checks and controlled CI evidence remain
  separate. The [7.5 retest](history/phase-75-acceptance.md) deferred four
  native cases. Later [automated recovery tests](../windows-alpha.md#recovery-and-file-safety)
  cover them without implying a native pass.
- The earlier immediate parallel start of 8.1 is superseded by the
  [current sequence](roadmap.md#approved-sequence). Existing performance
  experiments inform the next audit. They do not decide its outcome.
- The [8.4.2 controls](ui-design-guidelines.md#low-frequency-transition-controls)
  and [signal path](enclosure.md#signal-path-and-validation) remain distinct
  from an unverified merge method. Construction plans are in scope. Phase
  numbers 8.6 and 8.7 are proposals. The study is illustrative.
- The single-direction acoustic API still requires original samples.
  Derived display directions retain provenance. A compatible previous
  picture supplies no computational evidence. Check the [science decisions](scientific-decisions.md)
  before changing assumptions or tolerances.
- The original publication checklist and the rejected build are historical.
  Only the [corrected tag](history/releases.md) identifies public Alpha 4.
  A new session starts with [handover](handover.md), follows the [status](development-status.md)
  to evidence and checks [authority](../../AGENTS.md#13-git-workflow) before acting.

The original paths for network-solver, group-delay, result-quality,
rear-energy and spinorama forward readers from source comments and tests.
Additional entry pages preserve common planning and architecture bookmarks.
Untracked external deep links to moved chapters may still require the
[documentation index](../README.md) or the pinned baseline.
