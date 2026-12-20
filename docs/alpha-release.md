# Verified Windows pre-releases

## Submit

Use a reviewed clean main revision. Confirm the application version, Windows
resources, German installation guide and English template in tools/release.
Review dependency pins and the source lock before changing the build environment.
Submit the full commit and Python version string (for example 0.1.0a3) to
[Alpha release](../.github/workflows/release.yml) on main. Leave publish
off for a rehearsal. The workflow pins the dispatch SHA, so later main
commits cannot alter running builds. Only an authorized manual dispatch
with publish enabled can create a public pre-release. Never publish from a PR.

For the initial rollout, promote a successful rehearsal while still on the same
revision by setting publish and supplying that run's numeric ID within seven
days. Subsequent authorized releases can use publish with an empty rehearsal
field to run all stages in one submission. Let Actions finish independently.
The release concurrency group serializes preparation and publication.
Avoid queuing multiple replacements for one pending dispatch.

## Evidence and recovery

The six successful push CI jobs must cover the exact commit. The read-only
Windows build runs independently. See the [standalone checks](windows-alpha.md).
GitHub artifact digests bind the outputs to the producing run. Verify the
embedded run, packages, version, native files, licenses, exact path inventory
and README before building the source ZIP. The lock in tools/release pins
the public Alpha 2 companion and fingerprints of the complete reviewed list of
Windows paths (normalizing the application version) and hashes of every DLL,
PYD and license under licenses/. Review any differences before updating it.

Only upstream inputs, notices and provenance pass through the pinned source
archive. Verify its digest on cache hits and cold downloads. Reconstruct the
application from Git blobs, regenerate build records and check every companion
member. Keep the two ZIPs, two checksums and installation guide together.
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
[CI](../.github/workflows/ci.yml) and PLATFORMS in tools/release/pipeline.py,
then verify both partitions before requiring them. Linux code, Qt installation
steps and tests remain. Ubuntu utility jobs run the release tools.
