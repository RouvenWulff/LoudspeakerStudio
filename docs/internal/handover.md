# Start a development session

## Active development

Continue local acceptance on `feature/component-tolerance-analysis`.
The maintainer reviewed the first interface at `b67ce6a` and requested
revisions. The [updated controls](../user-guide/component-tolerances.md)
use the SPL Curves menu and the interactive Tolerance Analysis legend.
The maintainer accepted the neutral SPL bands at `96b152f` and the
visual design at `7d7d77f`. Review direct curve clicks, legend clicks
and clearing the chart highlight while retaining schematic selection.
Hover should only emphasize a trace. Use a private project copy. See
[calculation limits](../development/component-tolerances.md) for the
effect of sampling before or after a search. Final approval is pending.

The accepted Intel
baseline is `425a90a` on `technical/alpha13-performance-engineering`.
The default GitHub branch `main` remains at the published Alpha 12.
Follow the [workspace rules](../development/workspace.md) before resuming.
Check both local changes and the active interpreter. The earlier transfer
and branch-specific instructions below document their respective stages.

## Alpha 13 performance engineering

The [Intel restore procedure](alpha13-intel.md) reproduces the original
transfer. The product owner completed manual acceptance on native Intel
macOS 15.5 with Qt 6.12.1 and the wheel scheduling fix above `728ce20`.
Performance is acceptable for continued development. The perceived gain
over Audit I was marginal. Synchronous updates across all displayed
plots during wheel edits remain [open](backlog.md).
The accepted Intel work is on `technical/alpha13-performance-engineering`.
The local implementation branch was `feature/alpha13-performance-engineering`.
The accepted application commit `913da77` descends from Audit I `6756555`.
The product owner completed manual acceptance of the optimized software
renderer. Keep raster rendering as the default and OpenGL experimental.

See the [validation summary](development-status.md#alpha-13-performance-engineering)
and [architecture and regression checks](../development/live-chart-performance.md).
Rebuild local environments at their destination. Preserve the reference
manifests, launch recipes and the independent recovery evidence.
The published version is unchanged. Release work and Phase 8.6-B remain deferred.

## Audit I development branch

The local Audit I branch is for review only. Start from the [algorithmic checks](../development/algorithmic-performance.md) and preserve the original Audit H revision. Recheck transient cabinet editors and private memory separately. No release, dependency, project format or Phase 8.6-B change is included.


## Audit H development branch

Start with the [hybrid rehearsal](../development/hybrid-release.md). Preserve original release evidence and all local worktrees. Never treat a successful freeze or simulated draft as authorization. Alpha 12 remains public. Phase 8.6-B is deferred.

## Alpha 12 release handover

[Alpha 12](development-status.md#alpha-12-published) is the published
baseline. Tag `v0.1.0-alpha.12` points to
`c5d128728fd8b6243909eaf5f1a02aef77ecbd4e`. Use the joint
[release gates](../development/alpha-release.md#alpha-12) and preserve
the [Intel test isolation](../development/alpha-release.md#intel-package-testing).
The public ZIP, installer and both DMGs share the same commit. Check
the actual artifact attempt for each architecture when archiving a retry.
The Downloads and Latest Build entries were verified. The updater remains
manual. Phase 8.6-B is deferred. Entries below describe earlier states.

## Local engineering candidate after Alpha 11

Use the preserved working tree on `technical/alpha12-performance-optimization`.
Base `3b3c0a4` contains the Alpha 11 handover. This candidate includes local
changes and untracked tests. A new clone of the base lacks those changes.
See [engineering status](development-status.md#engineering-candidate) and
[performance checks](../development/interactive-performance.md).
Review the changes with the product owner before integration. Keep the
released version, pipeline and manual-only update check unchanged.
The following release entries describe earlier checkpoints.

Audit G is integrated locally over the complete Audit F candidate.
The new tests and test isolation instructions are part of the working
tree. Preserve them with the earlier changes. The single macOS suite
passed 4,341 tests. See [measurements and remaining limits](../development/interactive-performance.md#audit-g).
The external Audit G folder contains the source snapshots, findings,
reproduction scripts and isolated manual copies. Check coil Lm in the
three-way wheel study, then examples 22, 27 and 34–36. Compare two plots
with a full six-panel layout. Check both immediate and trailing results.
Use a guarded profile. Do not start a later phase or distribute this
candidate before the maintainer's review.

## Alpha 11 release handover

Start from [Alpha 11](development-status.md#alpha-11-published).
Tag `v0.1.0-alpha.11` identifies `9a5de23e75b0a382b83d695dc30bca8eb54d28ae`.
The release, manual update checks and local distribution index were verified.
The product owner reviewed the joint E1 and E2 results. The 33 assigned
findings are complete. Keep the [regression cases](acceptance-e1-e2.md)
and all numerical tolerances. Use disposable libraries and project copies.

The next separately authorized work is Audit E3 through E6 for 14
[remaining findings](backlog.md#remaining-audit-work), followed by Audit F
for integrated validation. Phase 8.6-B requires a
separate decision. Earlier handover entries below are historical.

## Alpha 10 release handover

[Alpha 10](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.10)
is public. Tag `v0.1.0-alpha.10` points to
`44149661725c468575bd48f78e15de8c590543a9`. See the
[verification record](development-status.md#alpha-10-published).
The distribution archive and Latest Build reference are verified.
Next is [manual review](acceptance-86a.md#a1-acceptance-checklist).
Preserve older project files. Do not start [8.6-B](roadmap.md#phase-86-b)
without a separate assignment. Earlier checkout notes are historical.

## Phase 8.6-A1 · manual review

Preserve local corrections on `feature/86a-driver-based-simulation` over
`e7b242871f512158d49436390f4912911a4288f6`. A fresh clone of the previous
checkpoint lacks the corrections. No commit, release or version change.
Start with [the A1 checklist](acceptance-86a.md#a1-acceptance-checklist).
Open example 27 under Simulation. Examples 30–33 add bracing, interference
and a dimensional resonance reference. Keep original projects untouched.
Use the current worktree and its isolated environment. The clone instructions
below describe the previous checkpoint. Wait for a separate instruction
before [8.6-B](roadmap.md#phase-86-b).

## Phase 8.6-A · previous checkpoint

Use `feature/86a-driver-based-simulation`. Verify HEAD against GitHub
and the handoff receipt. The previous checkpoint is `8ca36d0` (8.4.6
bracing, 8.5 cavity analysis and R1/R2 native refinements). Alpha 9
(`0.1.0a9`) remains the last release. No merge or publication.

8.6-A is technically implemented. The product owner has **not** accepted
it manually. First run the [review checklist](acceptance-86a.md) and
collect corrections. Retain the open brace, placement and measurement
checks from the earlier phases. **Do not start [8.6-B](roadmap.md#phase-86-b)
without a separate assignment.** Older entries below are history. They
are not current branch or startup instructions.

## Mac setup

Use Git, native Python 3.13 with venv and pip, and optionally VS Code
with Python and Python Debugger. Work in a new directory. On an existing
clone first check `git status --short --branch`. Preserve its local edits
and use a sibling clone or the worktree instructions below. Do not copy
another machine's environment or pull main into this branch.

From a parent directory for a new clone run

```sh
git clone --single-branch --branch feature/86a-driver-based-simulation https://github.com/RouvenWulff/LoudspeakerStudio.git LoudspeakerStudio-86a
cd LoudspeakerStudio-86a
```

Alternatively, from the existing repository root with the correct origin,
an unused local branch name and a free sibling directory, run

```sh
git status --short --branch
git remote get-url origin
branch=feature/86a-driver-based-simulation
git fetch origin "refs/heads/${branch}:refs/remotes/origin/$branch" &&
git worktree add --track -b "$branch" ../LoudspeakerStudio-86a "origin/$branch" &&
cd ../LoudspeakerStudio-86a
```

If that branch is already local, use a fresh sibling clone instead of
overwriting it. A single-branch clone may have a narrow fetch refspec.
Use the fresh clone route for that case too. Stop on any error or mismatch.

From the new root verify the branch, then set up and launch

```sh
git status --short --branch
git rev-parse HEAD
git ls-remote --heads origin refs/heads/feature/86a-driver-based-simulation
python3.13 -c 'import platform,sys; print(platform.machine(), sys.version)'
/bin/sh tools/setup_macos.sh
env -u ELECTRON_RUN_AS_NODE open -n -a "Visual Studio Code" --args --new-window "$PWD/LoudspeakerStudio.code-workspace"
.venv/bin/python tools/simulation_examples.py --open 27
```

Check for native arm64 or x86_64 as appropriate. Setup creates the local
environment, installs the dev group and editable checkout and verifies
imports. It may be repeated. The checked-in workspace provides
**LoudspeakerStudio – macOS Setup**, **LoudspeakerStudio – macOS Development**
and **LoudspeakerStudio – Example 27**. The launch configuration pins this
checkout's interpreter and source. Use `.venv/bin/python -m loudspeakerstudio`
for normal startup. Avoid a task in an old editor window.

[The generator](../../tools/simulation_examples.py) writes standalone
synthetic projects under ignored `build/examples` and preserves existing
files. Use `--output` with a fresh folder for new copies. 26 is a single
recommended alignment, 27 compares five alignments, 28 compares woofers,
29 compares quantities and series/parallel wiring. These numbers belong
to this generator. Older private R2 examples with overlapping numbers
are different files and are unnecessary for this setup.

## Engineering handoff

- Read [current checks](development-status.md), [product decisions](product-decisions.md),
  [ownership](project-context.md), [native UI](ui-design-guidelines.md),
  [architecture](../development/architecture.md#enclosure-studies-and-cavity-analysis),
  [schema 16](../development/project-format.md#schema-16) and the
  [operating guide](../user-guide/enclosure.md). Use isolated settings and
  temporary SQLite databases. Preserve older files with Save As.
- Project UUID references own calculations. Simulation shares one drive
  and project driver records, keeping variant-specific tuning memories.
  Only explicit library edits write through. Project Undo never reverses
  SQLite. The construction handoff is an independent editable copy.
  Permanent target comparison and automatic construction belong to 8.6-B.
- Keep the validated [baseline](../science/closed-box.md#comparing-enclosure-simulations),
  [alignment](../science/enclosure-alignment.md) and
  [cavity limits](../science/internal-modes.md#position-and-port-output).
  The normalized modal overview predicts frequencies. The lumped response
  has no position dependence. Validate port radiation, damping, coupled
  absorber volumes, irregular cavities and physical PR/LFE behaviour
  separately. See [remaining work](backlog.md#current-verification-and-triage).
- Use the commands below from the new root. Start with the focused tests.
  Run the full suite separately when warranted by AGENTS.md.

```sh
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q tests/test_driver_studies.py tests/test_analysis.py
.venv/bin/python -m ruff check .
.venv/bin/python -m ruff format --check .
.venv/bin/python -m mypy --strict src tests tools
.venv/bin/python -m pip check
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q
```

## Historical notes

## Enclosure 8.5-R2 · pending manual acceptance

Continue on `feature/interactive-cabinet-841` at `4a86be4` with the
uncommitted 8.4.6 through R2 work. Preserve the verified external
Phase-8.5-R2 archive and private examples. Keep 0.1.0a9. No publication.

Start with 24 in **Enclosure → Resonances**, Combined, with the
frequency overview above Driver, Port and Total. The first height and
mixed-end duct references are 188.16 and 846.24 Hz. Try rear port
Y = 785 and 475 mm, Discard, Apply positions and Undo. Only geometry
changes. Read [model limits](../science/internal-modes.md#position-and-port-output).
Try comparison and a frozen reference on 21, chamber selection on 22,
clear dimensions on 23 and explicit idealization on 19 and 25.
The external R2 Examples folder adds 26 for cabinet height, 27 for port
position and 28 for tuning. Tick comparison rows independently of editing.
Await product review. Windows and physical measurements remain open.
Preserve the [brace backlog](backlog.md#current-verification-and-triage).

## Cabinet Designer · 8.4.6 · pending manual acceptance

Continue on `feature/interactive-cabinet-841`. The accepted base is
`4a86be4` including `f742f2f`. Preserve the uncommitted brace work.
Use local copies 16–20. Start with 19, Combined, Fit and the first Window
brace. Check **View plate face**, the section, duplicate placement, manual
extras and Undo. Example 20 deliberately has two overlapping bars and a
clear port. Keep private projects external. Review [schema 15](../development/project-format.md#schema-15)
on copies. Windows remains unverified. Keep 0.1.0a9 and await approval.

## Cabinet Designer · 8.4.5 · accepted

The maintainer accepted the development state through 8.4.5.
Keep the external Phase-8.4.5 backup. Native Windows review is pending.
Open unchanged example 12 in Combined at Fit. Select Cabinet and compare
its totals with the midrange chamber. Try one edge, Shift resizing, a
400 mm partition and removal. Removing the midrange box must preserve its
driver and flag incompatible models. Review [port repair](../user-guide/enclosure.md#build-a-shared-cabinet)
and the protected Save As flow for historical allocations on copies.
Keep version 0.1.0a9. No publication or merge.

## Cabinet Designer · 8.4.4 · previous review

Continue on `feature/interactive-cabinet-841`. Preserve the uncommitted
work through 8.4.4. The verified pre-edit archive and local checks are in
the external research folder `Phase-8.4.4`. Open the original example 12
in Combined at Fit with Cabinet selected. Check the [drawing tools](../user-guide/enclosure.md#position-components).
Try a horizontal partition at 400 mm. The midrange must stay in place,
now under the upper chamber. Crossing it at 380 mm must be blocked.
Use Undo or close without saving. Retain the examples outside Git.
Check [rotated hardware](../development/project-format.md#schema-13)
on a copy. No release, build or version change.

## Cabinet Designer · 8.4.3 · previous review

Use `feature/interactive-cabinet-841` based on Alpha 9. On the development
Mac use the external research folder `Phase-8.4.1/Examples`. Open 12 in
Cabinet Designer, select Midrange and inspect its 5.0 L result. Compare
13 for full width, 14 for two boxes and a partition, 15 for deliberate
conflicts. Preserve 01–11. The pre-change snapshot and local checks are
in `Phase-8.4.3`. Keep private projects and driver data outside Git.
Check [shared faces and sizing](../user-guide/enclosure.md#add-an-internal-chamber)
before saving. No release or merge. Native Windows review remains open.

## Cabinet refinement · 8.4.2 · previous review

Continue on `feature/interactive-cabinet-841`. The earlier uncommitted
work and seven original examples have an external backup in the sibling
research folder `Phase-8.4.2`. Examples 08–11 are alongside 01–07 in
`Phase-8.4.1/Examples`. Start with 09 and move the horizontal board.
Try inverse net volume, then 10 for nested cuts and 11 for conflicts.
Keep private driver data outside Git. See [partition controls](../user-guide/enclosure.md#construct-partitions).

## Interactive Cabinet Designer · initial review

Development starts at the published Alpha 9 revision `17f8d38`.
Review [placement and shared airspaces](../user-guide/enclosure.md#position-components)
on the feature branch. Check a two-way box, the selected chamber of a
three-way box, dual radiators and a slot. Try Escape, Undo, changing faces
and Save As. Preserve the release.
The local example archives contain private driver data and stay outside Git.
On the development Mac, use the sibling research folder
`Phase-8.4.1/Examples`. Start with 02, then 04 for chamber switching
and 07 for deliberate collisions. Keep original files when adopting
schema 10. Offscreen checks covered all seven examples at 1366 × 768.
A focused macOS interaction test passed. Windows acceptance is outstanding.

Alpha 9 combines direct imports, coil estimates and on-axis enclosure
integration. Check both alternative sums after selecting a linked driver. Preserve Alpha 7 and its one-time exception as history. For configured Windows guest tasks read the ignored .vscode/LOCAL.md first.
See [maintenance notes](../development/maintenance-832e.md).

LoudspeakerStudio is an offline-first, GPL-3.0 desktop tool for measured
driver data and passive crossover design. This directory is public. Never
store private projects, credentials, personal paths or unpublished data here.

1. Read [AGENTS.md](../../AGENTS.md), the [current status](development-status.md)
   and the current request. Inspect `git status --short --branch`. Follow the current
   [session procedure](../../AGENTS.md#multi-computer-sessions-and-handover).
   Preserve local edits, report divergence and never silently stash work.
2. Alpha 9 uses `0.1.0a9`. Confirm the publication state, commit and assets
   against [GitHub Releases](https://github.com/RouvenWulff/LoudspeakerStudio/releases)
   and the matching [release workflow](../development/alpha-release.md).
   Preserve [Alpha 1–4 evidence](history/releases.md).
3. Use the clone's own [Python environment](../development/setup.md).
   Review affected specifications and tests before proposing changes.

Use [project context](project-context.md) to find the authoritative specifications.
Treat [archived instructions](history/README.md) as evidence of earlier
decisions. Use current instructions for authorization and scope.

## Low Frequency Extension · manual acceptance

Review the
[controls](../user-guide/simulation-workspace.md#low-frequency-extension)
with a woofer measured in its cabinet. Use **Extend bass response**.
Try an independent driver copy, a renamed design and a project without
enclosures. Compare disabled and enabled SPL.
New links default to 200–250 Hz. Reopen a saved 200–350 Hz link too.
Check the [band comparison](../science/low-frequency-extension.md#comparing-the-two-default-bands).
Drag each marker, use the wheel, deselect and undo. Only the current sum
between the markers should turn blue. Compare the dashed orange
measurement and green model alternatives. Both include the other drivers. Check invalid overlap, another
component and a hidden sum. Exports omit the aids. Open the linked design,
change volume or tuning and return. Check the original angular reference.
Use Save As for [schema 9](../development/project-format.md#schema-9).
Keep measured impedance and the directional path independent. See the
[alignment assumptions](../science/low-frequency-extension.md).

## Coil review · 8.3.3-C

Review the
[DCR-2 evidence](../science/coil-resistance.md) and
[coil settings](../user-guide/schematic-editor.md#coil-settings).
Check the 1 mH default (0.51 Ω), scroll across intermediate
values, then switch to I-Core 1.4 mm and pass 4.1 mH. Check uninterrupted simulation
and the extrapolation tooltip. Check manual entry, relinking, Undo and exports. Preserve
older files with Save As. Keep the 8.3.3-B snapshots unchanged on load.
Check clearing and reopening an empty DCR, then editing the coil.
Manual zero stays fixed.

## Measurement import · 8.3.3-A

Use `integration/enclosure-alpha9` from published Alpha 8 (`72a6286`).
The [measurement workflow](../user-guide/measurement-import.md)
awaits manual acceptance. Check direct imports, correction of an ambiguous
decimal and conflict handling. Keep the private batch outside Git.
The native Windows 11 batch check passed at 200% scaling. All seven
curves appeared in one update without a confirmation dialog.
Follow the [offscreen-first checks](../development/setup.md#ui-test-strategy).

## Previous development · 8.3.3

Use `integration/enclosure-alpha8` based on technical snapshot `c4f336d`.
The [8.3.2-G decision](project-context.md#enclosure-comparison-decision--832-g)
keeps the existing models. Review [Passive Radiator](../user-guide/enclosure.md#tune-passive-radiators)
in Simulation and Analysis. Check one card, Quantity, shared trim, target
and negative mass, balanced proposal, travel limits, filtered drive and
both legacy repair paths with Cancel and Undo. Retain originals when
saving new loss settings. Automated native checks are separate from
owner acceptance. [Alpha 8 publication](../development/alpha-release.md#alpha-8)
is the baseline for the next import work.

## Maintenance follow-up

The Windows evidence job is read-only. Keep the six-job publication gate.
Both Windows and Intel partitions passed on 1967efe. Both ARM jobs had
confirmed capacity cancellations. The earlier segmentation fault remains
unclassified. On an available Apple Silicon runner capture the failing
test ID, primary exception and native backtrace using the existing short
tracebacks. The numeric focus fixture now requires native activation before
interaction. See [review and validation](../development/maintenance-832e.md#maintenance-follow-up-on-the-technical-branch).
Do not infer a hosted run of the updated workflow from the local rehearsal.

## Alpha 6 maintenance release

The owner manually tested and approved [Smart-Guides and intermediate
wire contacts](../development/alpha-6-notes.md). The testing platform
was not specified. Alpha 5 recognizes the integer ordinal in
`v0.1.0-alpha.6`. The public Alpha 6 release retains schema 6 and existing circuit connectivity.
Alpha 7 adds standalone Enclosure. Follow the [current sequence](roadmap.md#enclosure-after-publication).

## Where work stands

Alpha 7 includes the [final current rounding check](../science/current-balance.md#alpha-7-final-current-rounding),
the library import fix and standalone Enclosure through 8.3.2-D. Verify
the tag, release and public hashes using the [release procedure](../development/alpha-release.md#alpha-7).
Keep passive radiator acoustics and crossover merging separate. Do not
start another phase without authorization.

For historical Alpha 7 checks use its release revision. The owner
[rejected Auto Complete](development-status.md#alpha-7-development-checkpoint--crossover)
after manual evaluation. Keep [Smart-Guides](../user-guide/schematic-editor.md#smart-guides)
for alignment. Review manual wiring, intermediate contacts, Undo and
lower-left interaction feedback with guides enabled and disabled.

The owner provisionally accepted [V6.5](../user-guide/enclosure.md).
Phase 8.3.2-C is complete. Review 8.3.2-D on a native desktop. Start with Maximally Flat, scroll Target Fb, then Physical length,
alternate edits, change diameter and verify Actual Fb after reopening.
Compare the automatic bore with the available installation space. Check
0.5 Ω versus zero and enable the 390 µF capacitor. Verify orange and blue
limit dashes at normal levels and the priority of Xmech above both limits.
Keep the six original AJHorn projects unchanged. Local comparisons with
the prior solver cover their stored data only. See the review decision above.
As a regression check for 8.3.2-C, verify [source matching](../user-guide/driver-library.md#copy-and-transfer)
after reopening and after duplication. Check empty recess, switching
volume definitions, folded loss controls and retained panel overrides.
Review [cutoffs and warnings](../user-guide/enclosure.md#read-the-curves)
in light and dark themes. Compare dashed sources, hide Total and change
voltage with the two lower Analysis plots aligned.
Check the [new starting points](../user-guide/enclosure.md#choose-an-enclosure),
type overrides before completing T/S inputs and the 1 + 2 Analysis reset.
Compare the original three pairs with the separate 8.3.2-A projects.
Test the vent fit, manual length, GHP and BRHP toggles, retained ESR,
Undo and reopened copies.
Check the new Butterworth preview, change volume directly and undo.
Confirm the dependent dimension and Fixed Volume behavior of legacy designs.
Compare [Bass Reflex](../science/bass-reflex.md) against the sealed control.
Check contribution visibility, port speed, loss assumptions and the ideal
case. The external research folder for 8.3.2 contains three portable AJHorn
comparison projects and matching CSVs. The maintainer runs AJHorn.
Record actual input mappings and discrepancies before deciding on changes. Use a disposable project and select
a woofer with Fs, Qms, Qes, Re, Vas and Sd. Compare 20 and 30 litres,
check 2.83 and 5.66 V RMS, nominal wiring, excursion limits and system
delay. Check Z1k and Z10k separately and together. Reopen, undo and
verify measurement isolation. See [physics](../science/closed-box.md)
and [impedance decisions](../science/impedance-models.md). Start in Simulation. Use Enclosure Designs to add, duplicate,
name and remove designs referencing the same driver. Check the two scrolling
panels, preview lifetime, shared parameters, independent Drivers copies and
Crossover order. Check that focus leaves rounded fields and stored values
stable. In Cabinet Designer enter a direct net volume. Compare all three
presets and views, narrow selection, missing data and impossible geometry.
Review the achieved deviations before adoption and undo each design.
In Cabinet Designer test linked net volume for every axis, deliberate
transfer, rejection of impossible fits and Undo. Check P-32 through P-35
with one and two radiators. Compare the independent Analysis layout with
the two stacked diagrams on the other pages.
Keep the [interactive cabinet editor](enclosure.md#interactive-construction-after-alpha-7)
and its cabinet positioning guides outside Alpha 7.

Review [all three pages](../user-guide/enclosure.md)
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
Check [role filtering](enclosure.md#assignment-rules) and inactive overrides.
Retain older originals before saving [schema 7](../development/project-format.md#schema-7).
Keep the application version unchanged and work separate from Alpha 6.
Graphical positioning remains deferred.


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
is available for manual acceptance. Physical validation remains open.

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
