# Verified desktop pre-releases

## Current technical branch

Use [hybrid release rehearsals](hybrid-release.md) on `develop`. The hosted publication procedure below records historical gates for released versions. It cannot certify a hybrid candidate. Live promotion is disabled in the rehearsal tool.

The one-time Alpha 7 exception expired. Public releases require all six successful partitions. The validation client now reports queues and stops waiting after 35 minutes. Earlier timings below describe historical runs.
See [maintenance notes](../development/maintenance-832e.md).

## Alpha 12

The maintainer authorized a single pre-release after technical acceptance.
Start one rehearsal from the reviewed main commit. The native Intel and
Apple Silicon jobs run independently of one another and of Windows and
Linux quality checks. Accept a platform immediately after its own checks.
The verified Windows/source group still has seven files. Keep each Mac
artifact ZIP, its verification.json, DMG and matching SHA-256 sidecar.
A failed or missing architecture blocks the joint release.

Promote the successful rehearsal by ID. The publication job requires the
complete six-partition push CI and verifies the hosted hashes and exact
inventories before reusing the three artifacts. Each receipt must match
its architecture, application version, run, attempt and revision.
All eleven public assets must be present in the draft before publication.
Recheck downloads anonymously. Keep original receipts in local verification
storage. Follow [Mac installation](../macos.md) and the existing Windows
installer acceptance checklist. No credentials enter either package.

### Intel package testing

On hosted Intel macOS 26, initializing Qt's widget file chooser can
block on a synchronous NSWorkspace request to IconServices. Qt also
requests the generic application icon on the first Cocoa focus event.
Only the internal hosted Intel test window is shown without requesting
key focus. Check normal activation separately on a physical Intel Mac.
See the
[runner issue](https://github.com/actions/runner-images/issues/14773).
The packaged test must start under Cocoa, check a Unicode directory on
the native dialog and open a project via a Finder event. It also must
pass the widget filename selection and the full desktop exercise in a
separate Qt offscreen process. Require fresh evidence from the intended
backend for each copy. Apple Silicon continues to exercise the widget
selection under Cocoa. This does not change ordinary file dialogs.

### Intel CI interruption

[The subsequent candidate](https://github.com/RouvenWulff/LoudspeakerStudio/actions/runs/52602797535)
lost contact with the second Intel runner during tests. Neither the job
nor the attempt archive provided a test log for that runner. Resource
pressure is possible but unconfirmed. Keep that revision ineligible even
after a successful diagnostic retry. The affected partition now uses two
sequential pytest processes to release native resources between batches
and record an intermediate result. A failure in either blocks the job.
The union is the original module set, checked for omissions and overlap.
The other five partitions are unchanged. Require all six on the corrected
commit and new packages bearing that same revision.

## Fast Windows handoff

Dispatch one rehearsal on the versioned main commit as soon as its push CI
starts. The independent Linux quality job runs alongside Windows packaging.
A rehearsal skips the full CI waiter. Once Windows evidence passes, the
verified package can enter native testing while macOS CI continues.
A green rehearsal alone does not establish publication readiness.
Investigate any executed CI failures before promotion.

For publication, supply that successful rehearsal ID. Both the full CI
waiter and the final publication checks still require all six partitions.
No second build is needed. If macOS is queued, keep the verified package
and resume promotion after CI succeeds within artifact retention.

## Independent Windows evidence

The read-only `windows_validation` job runs after verified assembly or
on promotion of a successful rehearsal. It depends on target, quality and package,
independently of the full validation job. The parallel quality job checks dependencies, Ruff,
formatting and strict mypy on Linux. Windows evidence validates the exact main push,
both complete Windows partitions (including solver and scientific cases)
and the hosted seven-file artifact reference. The existing native Windows
build, installer lifecycle, license inventory and source assembly remain
mandatory. Assembly verifies bytes before upload. This additional check
uses only the run ID, revision, non-expired artifact identity, size and
GitHub SHA-256 metadata. Promotion downloads and verifies the bytes again.
No source archive travels through a workstation.

The check reports pending macOS jobs separately and waits up to 15 minutes
for Windows after quality checks. A queue alone is not evidence of capacity.
Only an unassigned ARM job with zero executed steps and the two reviewed
provider annotations is classified as capacity. Unknown messages, missing
records, truncated responses, unsuccessful tests and unexplained cancellations
block the check. A Windows result is a snapshot while other jobs are active.
A later failure still blocks the full publication gate.

Publication requires this job **and** all six successful push partitions on
the same revision. The full gate rechecks previous attempts on retries,
including before making a draft public. Retry only failed jobs after
confirmed capacity loss, then resume failed release jobs on the same run.
A prior executed failure or unexplained cancellation remains blocking even
if a later attempt passes. Investigate it and use a corrected revision
with new evidence. Never start another run to hide the failure. No automatic
exception is available. The read-only check can complete while the release
is blocked. Existing cache rules and job limits are unchanged.

## Submit

Use a reviewed clean main revision. Confirm the application version, Windows
resources, German installation guide and English template in tools/release.
Review dependency pins and the source lock before changing the build environment.
Submit the full commit and Python version string (for example `0.1.0a6`) to
[Alpha release](../../.github/workflows/release.yml) on main. Leave publish
off for a rehearsal. The workflow pins the dispatch SHA, so later main
commits cannot alter running builds. Only an authorized manual dispatch
with publish enabled can create a public pre-release. Never publish from a PR.

Keep acceptance and publication separate. Submit `publish=false` with an
empty `rehearsal` first. Record the CI and run IDs, attempt, artifact IDs,
digests and actual expiry. Verify Setup and the portable ZIP against the seven-file
inventory. Use the [native checklist](windows-installer.md#native-acceptance).
Stop for native acceptance and explicit publication authorization.

Record each handoff in the [local distribution directory](local-distribution.md).
Deliver independently verified standalone Windows builds without waiting for
other platforms. Publication still requires all six push CI jobs to succeed
on the same commit, in addition to the release workflow checks.

For Alpha 6 the owner manually accepted Smart-Guides and automatic wire
contacts and authorized a combined build and publication from the final
versioned commit. The installer workflow is unchanged from Alpha 5.
There is no Alpha 6 rehearsal to promote. Submit
`publish=true` with an empty rehearsal ID. The validation job checks push
CI once per minute for up to five hours. Publication requires all six
successful partitions on the exact revision and successful assembly.
It rechecks CI and verifies the same seven files before publication.
A timeout or failure blocks publication. This authorization does not
carry over to future versions.

### Alpha 7

The owner authorized publication of the current standalone Enclosure
workspace and the current-balance fix after successful technical validation.
Use one Windows build for this release. The installer and packaging
mechanism are unchanged. Require all six main push partitions on that SHA,
the hosted Windows launch and installation tests, verified assembly and
the final independent publication checks. Preserve the prior releases.
Do not infer physical Windows acceptance or independent cabinet measurements
from automated checks. The authorization is specific to Alpha 7.

### Alpha 8

Use the complete integrated main revision. Run a single rehearsal alongside
the six push CI partitions. Verify the resulting Windows payload, splash,
measurement imports, Alpha 7 project loading and passive response. Promote
the successful rehearsal by ID with the original artifacts. The owner
authorized public prerelease publication after verification. Retain the
full source companion and all CI gates. No Alpha 7 exception applies.

### Alpha 9

Use the Alpha 8 rehearsal and promotion procedure for `0.1.0a9`.
Verify startup, automatic import, an Alpha 8 project, coil resistance,
the interactive bass transition, both comparison traces and reopening
on Windows before promotion. Preserve the six required push checks,
the matching Windows validation and the corresponding source archive.
The owner authorized publication of this version after verification.

### Alpha 10

The maintainer explicitly authorized publication of `0.1.0a10` after
technical validation, with manual product review afterwards. Use one
rehearsal and promote its verified artifact on the same main revision.
Preserve all six push checks, Windows validation, source and license
verification. Exercise a real upgrade from the two digest-pinned public
Alpha 9 downloads on the disposable hosted builder. Keep the old portable
tree intact. Verify the public tag, downloads and update discovery.
This change in manual review order applies only to Alpha 10.

### Alpha 11

Publication of `0.1.0a11` is authorized after all technical gates.
Use the published Alpha 10 installer and portable hashes for the upgrade
check on the disposable Windows runner. Verify all six push CI partitions,
the rehearsal and its seven files on the same main revision. Promote only
that rehearsal. Verify anonymous downloads and manual update detection
before switching the local distribution link. No platform exception applies.

#### Alpha 11 test isolation

[The first candidate](https://github.com/RouvenWulff/LoudspeakerStudio/actions/runs/52365448453)
lost contact with an Intel runner during testing. The cause was not
established. Both ARM partitions initially lacked runners. On diagnostic
retry, ARM partition one reported a QAccessibleWidget in place of a QWidget
during two later slider style queries. Do not promote the
[first rehearsal](https://github.com/RouvenWulff/LoudspeakerStudio/actions/runs/52365449643).

The earlier horizontal symmetry test queries a label's accessible description.
Qt [owns the cached interface](https://doc.qt.io/qt-6/qaccessible.html#queryAccessibleInterface).
In a lifetime probe, the retained Python wrapper still reported itself valid
after Qt had removed the native entry. This is consistent with the wrong
wrapper being reused, although the exact address reuse was not reproduced.
Release the Python wrapper explicitly in the test while its label is alive.
Keep the native cache intact, assert the description and wrapper invalidation,
and retain both failing UI checks unchanged. Require all six push partitions
and a fresh rehearsal for the corrected revision. No exception applies.

### Promoting an existing rehearsal

To promote, keep `main` at the accepted revision. Check the release name,
tag, existing releases and artifact availability. Set `publish=true` and
`rehearsal` to the successful run's numeric ID before its verified artifact
expires (seven days). This skips Windows build and assembly. Leaving the
ID empty would start a fresh build. Never use that as a fallback for an
accepted artifact. After publication check the tag commit, pre-release flag,
all seven public downloads, digests and previous releases. See the
[Alpha 4 record](../internal/history/releases.md). Let Actions finish
independently unless monitoring was requested.
The release concurrency group serializes preparation and publication.
Avoid queuing multiple replacements for one pending dispatch.

## Evidence and recovery

The six successful push CI jobs must cover the exact commit. The read-only
Windows build runs independently. See the [standalone checks](../windows-alpha.md).
GitHub artifact digests bind the outputs to the producing run. Verify the
embedded run, packages, version, native files, licenses, exact path inventory
and README before building the source ZIP. The lock in tools/release pins
the public Alpha 2 companion and fingerprints of the complete reviewed list of
Windows paths (normalizing the application version) and hashes of every DLL,
PYD and license under licenses/. The nine additional driver SVGs each
have a separate mandatory path and digest, normalizing CRLF. For Q02 the
expected inventory is the public Alpha 4 ZIP (324 files), these nine SVGs
and two SQLite files under app/_internal. The reviewed _sqlite3.pyd and
sqlite3.dll match lib.msi in the [CPython 3.13.17 Windows x64 installer](https://www.python.org/downloads/release/python-31317/)
with installer SHA-256 `5da012101ba2e17113a9a1cd901e9ce1441086f2b7ecb5de06ec94163899a190`.
The embeddable ZIP has a different SQLite DLL. The [first successful
installation run](https://github.com/RouvenWulff/LoudspeakerStudio/actions/runs/50780255172)
confirmed the paths and the two installed Python binaries.
Verify all 335 paths and native and license fingerprints against the actual
ZIP before acceptance. Review any differences before changing the lock.

Only upstream inputs, notices and provenance pass through the pinned source
archive. Verify its digest on cache hits and cold downloads. Reconstruct the
application from Git blobs, regenerate build records and check every companion
member. Keep both ZIPs, Setup, three checksums and the guide together.
The [installer receipt](../../tools/release/package.py) in the source ZIP
binds both downloads to one run and compiler pin. Verify it again before
promotion. Existing five-file Alpha releases remain historical records.
Source archive creation and uploads run on GitHub servers. No local archives,
acceptance notes or credentials are required.

A retry can resume an identical draft or verify an identical published release.
Inspect incomplete upload entries in a draft before retrying. Conflicting
digests, tags or releases require investigation. Never overwrite an asset or
move a tag. Rerun failed jobs for transient failures. Rehearse again if
artifacts expire. A changed implementation requires a new revision and fresh
checks. Read the job log and check anonymous downloads if public verification
fails. Only the publication job receives write access.

## CI budget and coverage

On the Intel iMac the isolated Alpha 2 baseline took 657.73 s for 2,904 tests.
Rounded pytest durations totalled 154.19 s setup, 473.74 s calls and 16.97 s
teardown. Maximum setup was 0.80 s in visual refinements and teardown 0.11 s
in diagram workspace. The window fixture used 101.95 s over 371 instances.
Preference isolation used 24.11 s, including deferred Qt cleanup. Full header
geometry checks took 10.44 and 10.35 s, splitter restarts 8.33 s and shell
reuse 8.21 s. Keep real rendering, timing checks, process restarts and fresh
windows. Sharing mutable fixtures would couple tests. Fixed waits and event
delivery must be evaluated against the particular interaction under test.

Partition pytest's actual collection by module on isolated machines. The two
partitions account for about 323 and 322 s of baseline timings. Each process
keeps one Qt event loop. Fail on warnings or unexpected skips. Run platform
independent lint, formatting and strict typing once on Apple Silicon. Alpha 2
installation took 24 / 57 / 36 s on ARM / Intel / Windows and mypy took
10 / 133 / 17 s. Cache pip downloads with setup-python for each platform,
interpreter and dependency/build input. Reinstall and check dependencies in
fresh environments. Avoid sharing Qt processes, virtual environments or
analysis state between runners.

Ubuntu is temporarily absent from the application test matrix. No required
check or active branch rule depended on it at rollout. Restore ubuntu-24.04 in
[CI](../../.github/workflows/ci.yml) and PLATFORMS in tools/release/pipeline.py,
then verify both partitions before requiring them. Linux code, Qt installation
steps and tests remain. Ubuntu utility jobs run the release tools.
