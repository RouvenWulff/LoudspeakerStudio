# Current development status

**0.1.0 Alpha 6** is the version prepared for a Windows x64 prerelease.
Check [GitHub Releases](https://github.com/RouvenWulff/LoudspeakerStudio/releases)
for actual publication and the [handover](handover.md) for session setup.
The maintainer manually tested and approved Smart-Guides and automatic
wire contacts. The platform was not specified. The maintenance release
retains project schema 6. Enclosure is planned for Alpha 7.

## Release evidence

- [Alpha 5](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.5)
  was published at `6632e8a976df24c64bb6b5eb53514f28ecbb2989`.
- The Alpha 6 [publication procedure](../development/alpha-release.md)
  requires complete push CI and verified artifacts for one revision.
- The [published Alpha 4 tag](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.4)
  points to [29eeae8040474abc77f88cfa368665cff95180d4](https://github.com/RouvenWulff/LoudspeakerStudio/commit/29eeae8040474abc77f88cfa368665cff95180d4).
  The Alpha 4 source version was `0.1.0a4`. See the [release record](history/releases.md)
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
and the aligned Drivers views. These were post-Alpha 4 changes.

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

## Accepted Phase 8.1.6

The maintainer manually accepted Phase 8.1.6. This closes the Driver Library
feature scope for this milestone. The following findings are resolved
within the measured limits on Intel macOS.

- Q03. [Library version 3](../development/driver-library.md#whole-library-exchange-version-3)
  removes the single shared measurement and JSON inventory bottlenecks.
  Two local 10,000-driver archives round-tripped with matching contents.
  The larger file exceeded 256 MiB. Collections still have explicit row,
  member and total byte limits. The full 64 GiB boundary remains untested.
- Q04. [Local measurements](../development/driver-library.md#measured-library-performance)
  show faster broad searches, sorting, comparison searches and saves in
  large collections. Reopening and small collection results were mixed.
  The UI still updates the list and selected editor on the main thread.
- Whole imports stage and validate before a Merge or confirmed Replace.
  Replacement and migrations require a verified recovery snapshot.
  SQLite remains at version 3. Individual drivers and projects keep their
  formats. The fresh crossover source moves down one grid step.
- Native automated checks on Intel macOS at 2× covered both themes,
  import choices, destructive confirmation and horizontal RLC labels.
  Keep the [manual checklist](../user-guide/driver-library.md#manual-acceptance)
  for cross-platform verification. No distribution change.

The full local run passed 3,028 tests. Three wiring cases still targeted
the old source row. All three passed on focused reruns using the actual
terminal location. An additional concurrent edit during import staging
also passed its regression test. After forced process exit before commit,
reopening recovered the original library and PDF. A second process with
a stale editor could neither overwrite nor delete a replaced entry.
The final focused run passed 175 cases across both phases, including
legacy archives, recovery, draft preservation and existing schematics.

## Windows installer and file integration

The [installer implementation](../development/windows-installer.md)
uses Inno Setup 7.1.1 and a single portable payload. Explorer opens files
in separate processes through the checked launcher. The three document
icons retain the approved small sizes. Setup, ZIP and companion have a
shared verification and promotion path. The Q02 inventory check now
requires nine additional driver SVGs and the two CPython SQLite binaries.
The owner manually accepted the [corrected Windows prerequisite workflow](../development/windows-installer.md#native-acceptance)
at `bec4fc0`, including branding, early detection, consent, automatic
download, installation and setup continuation. Retain the distinct
[local evidence](../development/local-distribution.md) for each build.

## Open work

Triage data loss, incorrect results and crashes first. Automatic updates
remain deferred [until before Beta](roadmap.md#windows-distribution-and-updates).

Windows 10 remains unverified. Linux CI is paused. Native checks on other
systems, transfer of real projects between machines, long-session memory
behavior and independent numerical comparisons remain open. See the
[backlog](backlog.md) for boundaries and evidence. No new release or
implementation authority carries over from the Alpha 4 acceptance.
