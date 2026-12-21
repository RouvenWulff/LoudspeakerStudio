# Start a development session

LoudspeakerStudio is an offline-first, GPL-3.0 desktop tool for measured
driver data and passive crossover design. This directory is public. Never
store private projects, credentials, personal paths or unpublished data here.

1. Read [AGENTS.md](../../AGENTS.md), the [current status](development-status.md)
   and the current request. Inspect `git status --short --branch`. On clean
   `main` use `git pull --ff-only origin main`, then reread changed instructions.
   Preserve local edits, report divergence and never silently stash work.
2. Distinguish the checkout from the published baseline. Windows x64
   [Alpha 4](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.4)
   is `0.1.0a4` at `29eeae8040474abc77f88cfa368665cff95180d4`. Native
   acceptance and publication are complete. [Release evidence](history/releases.md)
   identifies the exact artifacts. Development on main has continued since that release.
3. Use the clone's own [Python environment](../development/setup.md).
   Review affected specifications and tests before proposing changes.

Use [project context](project-context.md) to find the authoritative specifications.
Treat [archived instructions](history/README.md) as evidence of earlier
decisions. Use current instructions for authorization and scope.

## Where work stands

Drivers manages measurements and manual Thiele–Small parameters. Crossover
provides editing, simulation, directional analysis, comparison, recovery and
exports. [Alpha 1–4](../../CHANGELOG.md) added public distribution, movement
defaults, faster interaction and stable live plots. See the [operating guide](../user-guide/getting-started.md)
for implemented behavior and the [history index](history/README.md) for prior evidence.

External testing continues. After 7.9-A the maintainer manually accepted
7.9-B1 electrical reuse and 7.9-B2 incremental schematic updates.
Keep the 500 ms indicator delay separate from input handling.
Phases 7.9-B3 through B8 remain deferred.

Manual functional and visual acceptance is complete for Phase 8.1,
including all refinements through 8.1.4. The [Driver Library](../user-guide/driver-library.md)
and Project Drivers keep independent copies and share column widths,
plot heights and aligned controls. Filtering preserves the editor.
Measurement Details scroll separately below the list. Compare retains
per-driver provenance and its own plot divider.

The maintainer manually accepted Phases 8.1.5 and 8.1.6. Driver Library
feature work is closed for this milestone. Preserve the [verified fixes
for Q01, Q05 and Q06](development-status.md#accepted-phase-815) covering
stale editors, PDF recovery and untouched text. [Q03 and Q04](development-status.md#accepted-phase-816)
cover complete library exchange and list performance at the tested sizes.
Keep [manual backups and restore](../user-guide/driver-library.md#back-up-and-restore-a-library)
transactional, with a verified recovery copy before replacement. Only new
schematics gain an extra grid row of clearance for component labels.

New `.lssl` exports use [version 3](../development/driver-library.md#whole-library-exchange-version-3).
Older files remain readable. Preserve individual and project formats.
Review [measured limits](../development/driver-library.md#measured-library-performance)
before making performance claims. Scheduled backups are a future settings
consideration and remain deferred.

Use [isolated data for regression checks](../user-guide/driver-library.md#manual-acceptance).
Opening a version 1 or 2 collection creates a verified sibling backup
before [migration to version 3](../development/driver-library.md#personal-store).
Close all instances before restoring a copy. Use Save As for legacy projects.
The [Windows installer and file integration](../development/windows-installer.md)
include the approved branded wizard for a non-publishing standalone
Windows acceptance build at 0.1.0a4. The maintainer approved the design
and distribution layout. Windows 11 testing with VC++ 14.34.31931 exposed
a failed startup followed by false success. Workflow acceptance is pending.
Keep evidence separate from public Alpha 4. The branded package from
`87cdc6c` remains available for comparison. Preserve its original path and follow
the [local distribution procedure](../development/local-distribution.md)
for future deliveries.
Use the [desktop checklist](../development/windows-installer.md#native-acceptance)
on Windows 10 22H2 and Windows 11. Check the actual inventory against
the source lock before acceptance. The published Alpha 4 has no installer.
Keep the [optional update milestone](roadmap.md#approved-sequence) before
Enclosure 8.2. Neither is authorized by installer work.

Check the [backlog](backlog.md) for unresolved phase comparisons, cross-machine
portability, Windows 10, resource use and deferred interactions. The
[Enclosure V3 study](../design-studies/enclosure/README.md) is illustrative.
The [8.5 interaction](ui-design-guidelines.md#phase-85-transition-controls)
is agreed, the complex merge algorithm remains open and 8.6/8.7 are proposals.

## How to collaborate

- Discuss requirements and explain results in accessible German. Write
  code, technical documentation and development instructions in English.
  German tester guides serve their own audience.
- Assess new requests independently. Explain technical disagreement,
  trade-offs and alternatives constructively. Questions and exploratory
  ideas do not change requirements. The maintainer decides significant
  product, architecture and interaction changes.
- When drafting an assignment, provide one complete consolidated
  implementation prompt with scope, constraints, validation and stopping
  point. Avoid boilerplate. Scientific correctness and software quality
  take precedence over saving tokens or execution time.
- Follow [risk-based validation](../../AGENTS.md#risk-based-validation).
  Challenge assumptions with counterexamples and independent references.
  Exercise incomplete edits, adverse numerical cases and stale results
  where relevant. Report reused evidence separately from new tests.

## Boundaries and authority

Keep [simulation independent of Qt](../development/architecture.md).
Preserve measured complex impedance, phase and timing references, SI units,
coverage and provenance. Never relax tolerances or present an unreliable
solve as a result. Consult the [scientific](scientific-decisions.md),
[product](product-decisions.md) and [UI](ui-decisions.md) decisions before
changing assumptions. Keep measurement-based projects independent of cabinets.

Commit, push and publication each require explicit authority. Let ordinary
CI run independently unless monitoring is requested. For a new release,
[prepare a rehearsal](../development/alpha-release.md) on an exact revision,
verify the Windows package and corresponding sources, then stop for native
acceptance. Only after explicit publication approval promote that same
verified run. Never infer publication authority from a build request.

At significant milestones reconcile this page, current status, decisions
and backlog. Update only affected documents for routine changes. Keep
long evidence in [history](history/README.md) and private records elsewhere.
