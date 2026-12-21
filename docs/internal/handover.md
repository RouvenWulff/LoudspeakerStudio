# Start a development session

LoudspeakerStudio is an offline-first, GPL-3.0 desktop tool for measured
driver data and passive crossover design. This directory is public. Never
store private projects, credentials, personal paths or unpublished data here.

1. Read [AGENTS.md](../../AGENTS.md), the [current status](development-status.md)
   and the current request. Inspect `git status --short --branch`. On clean
   `main` use `git pull --ff-only origin main`, then reread changed instructions.
   Preserve local edits, report divergence and never silently stash work.
2. Alpha 6 uses `0.1.0a6`. Confirm the publication state, commit and assets
   against [GitHub Releases](https://github.com/RouvenWulff/LoudspeakerStudio/releases)
   and the matching [release workflow](../development/alpha-release.md).
   Preserve [Alpha 1–4 evidence](history/releases.md).
3. Use the clone's own [Python environment](../development/setup.md).
   Review affected specifications and tests before proposing changes.

Use [project context](project-context.md) to find the authoritative specifications.
Treat [archived instructions](history/README.md) as evidence of earlier
decisions. Use current instructions for authorization and scope.

## Alpha 6 maintenance release

The owner manually tested and approved [Smart-Guides and intermediate
wire contacts](../development/alpha-6-notes.md). The testing platform
was not specified. Alpha 5 recognizes the integer ordinal in
`v0.1.0-alpha.6`. The public Alpha 6 release retains schema 6 and existing circuit connectivity.
The planned Enclosure milestone is Alpha 7. Follow the [current sequence](roadmap.md#enclosure-after-publication).

## Where work stands

Use the Alpha 7 integration branch for manual review. The development
checkpoint includes [Smart-Guides – Auto Complete](../user-guide/schematic-editor.md#smart-guides)
and lower-left feedback. Manual acceptance is pending. Test two grounded
drivers, including an orthogonal branch from the first route. Check the
prompt, ambiguous destinations, Undo, intermediate contacts and wiring
with guides off. The accepted Alpha 6 interactions predate this change.

Phase 8.2.7 awaits native acceptance. Check Combined and each individual
view, double-click editing and asymmetric side panels. Edit circular and
rectangular ports in both views. Switch to a target in Simulation, verify
read-only length and automatic displacement in Design, then check direct
net volume, passive radiator masses and precision after reopening.
Keep the [interactive cabinet editor](enclosure.md#interactive-construction-after-alpha-7)
and its cabinet positioning guides outside Alpha 7.

Review [Design and Simulation](../user-guide/enclosure.md)
at compact and desktop sizes. Check shared selection, double-click editing,
direct volume restoration, both tuning modes, plot preferences and restart.
Use disposable projects to check [Quick Entry](../science/quick-entry.md),
partial displacement totals, first manual volume seeding, port end labels,
replacement cancellation, quantity, balanced connections and ratings,
independent library copies and Undo/Redo. Review legacy volume selection
and mixed-model repair before saving a separate copy. Compare Crossover
and Enclosure toolbar behavior, independent layouts and 10 Hz to 1 kHz
default enclosure axes. Check that changing quantity clears an incompatible
hybrid without changing pure series or parallel intent. Preserve the
[8.2.4 tuning assumptions](../science/enclosure-tuning.md).

The maintainer accepted the whole-library import dialog fix for Alpha 7.
The acceptance platform was unspecified. No separate Alpha 6 patch is planned.
The next planned phase is 8.3.1, subject to a separate request. Alpha 7
requires standalone simulation and optional Crossover integration through 8.4.3.
Check [role filtering](enclosure.md#assignment-rules) and inactive overrides.
Retain older originals before saving [schema 7](../development/project-format.md#schema-7).
Keep the application version unchanged and work separate from Alpha 6.
Graphical positioning and response simulation remain deferred.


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
The product owner accepted the [corrected installer flow](../development/windows-installer.md#native-acceptance)
on Windows. Keep the earlier package at `87cdc6c` intact and follow the
[local distribution procedure](../development/local-distribution.md).
Alpha 5 adds manual update discovery and a wider initial properties pane.
Automatic updating is deferred provisionally until before Beta. No
Enclosure or further performance work is authorized by this release.

Check the [backlog](backlog.md) for unresolved phase comparisons, cross-machine
portability, Windows 10, resource use and deferred interactions. The
[Enclosure V3 study](../design-studies/enclosure/README.md) is illustrative.
The [8.4.2 interaction](ui-design-guidelines.md#low-frequency-transition-controls)
is agreed. The complex merge algorithm requires scientific validation.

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
