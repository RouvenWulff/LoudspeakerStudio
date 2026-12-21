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
   identifies the exact artifacts. A later documentation commit is expected.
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

External testing continues. The 7.9-A audit led to local electrical reuse
and incremental schematic updates in 7.9-B1/B2. Both passed manual
acceptance. Preserve these changes including the new tests. Keep the 500 ms
indicator delay separate from input handling. Postpone 7.9-B3 through B8.

The maintainer accepted the local 8.1 technical foundation. Phase 8.1.1
integrates the personal [Driver Library](../user-guide/driver-library.md)
under Drivers. Local Phase 8.1.2 combines properties and measurements in
three adjustable columns and stacks the last two at narrow widths. Verify
Compare across both columns, condition tooltips, fixed mechanical geometry
and safe cancellation of Discard. Follow the [acceptance checklist](../user-guide/driver-library.md#manual-acceptance)
with isolated files. First access to a version-1 collection creates a
verified backup before migration. Use Save As for legacy projects.
Preserve separate change sets for B1/B2, 8.1, 8.1.1 and 8.1.2.
Final functional and visual acceptance and any commit or distribution
authority remain outstanding. The approved [Windows distribution milestone](roadmap.md#approved-sequence)
follows acceptance and precedes Enclosure 8.2.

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
