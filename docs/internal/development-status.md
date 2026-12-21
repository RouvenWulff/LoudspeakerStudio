# Current development status

**0.1.0 Alpha 4** is a public Windows x64 pre-release. External testing
and feedback collection are under way. The repository documentation has
been reorganized in 7.8-H. See the [handover](handover.md) to start a
session and the [roadmap](roadmap.md) for what follows.

## Release evidence

- The [published tag](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.4)
  points to [29eeae8040474abc77f88cfa368665cff95180d4](https://github.com/RouvenWulff/LoudspeakerStudio/commit/29eeae8040474abc77f88cfa368665cff95180d4).
  The source version is `0.1.0a4`. See the [release record](history/releases.md)
  for all four releases, artifact identities, timings and checksums.
- The maintainer accepted the diagram correction on the Intel iMac and
  subsequently completed native Windows acceptance of the corrected build.
  The earlier build from `061b3c3` was rejected for intermittent empty plots.
  Keep its records separate. Only the corrected package was published.
- The [six CI jobs](https://github.com/RouvenWulff/LoudspeakerStudio/actions/runs/50663846102)
  passed. Intel macOS ran 2,926 tests. Apple Silicon and Windows each
  passed 2,918 with eight expected `longdouble` skips. The Windows build
  passed 514 tests and checked both extracted launch paths.
- [Plot continuity](../science/live-spatial.md#presentation-during-live-edits)
  now includes compatible mirrored and partial results. The 500 ms rule
  affects only the pending label. Inspection and export must use current data.

## Accepted development work

After the 7.9-A audit the maintainer completed manual acceptance of
7.9-B1 [electrical reuse](../science/live-spatial.md#cache-ownership)
and 7.9-B2 [incremental schematic updates](../development/architecture.md).
Phases 7.9-B3 through B8 remain deferred.

The maintainer also completed functional and visual acceptance of the
[personal Driver Library](../user-guide/driver-library.md) from Phase 8.1
through 8.1.4. This covers independent project copies, measurement metadata,
[SQLite migration and PDF exchange](../development/driver-library.md),
[portable projects](../development/project-format.md#schema-6), comparison
and the aligned Drivers views. The public Alpha 4 build and application
version are unchanged.

## Accepted Phase 8.1.5

Local verification on Intel macOS resolved three Driver Library findings.

- Q01. A [local generation](../development/driver-library.md#concurrent-editors)
  protects every insertion. All eight stale save and delete cases after
  reimport were blocked. Independent processes verified ordinary edits,
  deletion, identical revisions, PDF ownership and concurrent startup.
  A verified backup precedes migration from SQLite versions 1 and 2.
- Q05. A seven-byte PDF write interruption now permits immediate retry.
  Tests also covered short writes, failed close, busy handles, changed
  copies, eviction and teardown with viewer calls intercepted.
- Q06. Unedited notes, empty values and literal classification labels
  survived unrelated edits, duplication, exchange and project transfer.

One full local run passed 3,004 tests. The one package metadata failure
passed separately with the normal virtual environment after removing a
test-only source path that shadowed the installed distribution metadata.
A subsequent read-only Compare conflict warning passed its new regression
and two neighboring tests. Automated native checks covered light and dark
dialogs at 2×. The maintainer manually accepted Phase 8.1.5. Its local
schema migration left the application version and exchange formats unchanged.

## Open work

Triage data loss, incorrect results and crashes first. The approved
[Windows installer and optional updates](roadmap.md#approved-sequence)
milestone remains scheduled before Enclosure 8.2.

Windows 10 remains unverified. Linux CI is paused. Native checks on other
systems, transfer of real projects between machines, long-session memory
behavior and independent numerical comparisons remain open. See the
[backlog](backlog.md) for boundaries and evidence. No new release or
implementation authority carries over from the Alpha 4 acceptance.
