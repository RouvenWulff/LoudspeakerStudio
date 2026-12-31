# Hybrid desktop rehearsal

Use this route on `develop` for an authorized rehearsal. Do not start the historical six-job
main push and the legacy publication workflow as well. PRs to main still run
all platform partitions. A manual CI dispatch selects a single read-only
Apple Silicon job. The only other GitHub dependency for routine work is
verified source and tool acquisition on cache misses. The defaults assume
a public repository on the standard free macOS runner. Never select a paid
runner implicitly. See [standard runner labels](https://docs.github.com/en/actions/reference/runners/github-hosted-runners).

## Prepare once per machine

Use a fresh dedicated technical worktree. Install the project's pinned dev
group and editable package there. Install actionlint locally. Set these
environment variables in a private script outside Git. Use absolute paths.

| Setting | Meaning |
| --- | --- |
| ACTIONLINT | Reviewed actionlint executable |
| LSS_PROFILE | Private disposable Intel test campaign directory, owner only, containing tmp, home/config, home/data and home/cache |
| LSS_TEST_PYTHON | Separate guarded Intel test interpreter. Pin macos-dev and macos-build, install this checkout editable |
| LSS_BUILD_PYTHON | Clean Intel packaging interpreter from [Mac packaging](mac-packaging.md) |
| LSS_DYLD_FRAMEWORK_PATH, LSS_DYLD_LIBRARY_PATH, LSS_SSL_CERT_FILE | Only where required for the extracted python.org framework |
| LSS_REFERENCES | Private research parent of the preserved Alpha 10 audit, Alpha 11 numerical and legacy programs, prior schemas and example directories |
| LSS_FIXTURES | Private directory beside those references with 17 disposable projects in 06-Experiments/fixtures |
| LSS_SOURCE_CACHE | Existing corresponding-source ZIP matching the inputs.json digest, never the distribution link |
| LSS_MAC_SOURCE_CACHE | Verified extra Qt source cache |
| LSS_WINDOWS_SQLITE_SOURCE | Optional path to the exact published Alpha 12 portable ZIP |
| LSS_WINDOWS_CACHE | Pinned portable tools on the host |
| LSS_WINDOWS_VM, LSS_WINDOWS_EXPLORER | Optional VM and bridge application overrides |

Use the [test isolation procedure](test-isolation.md), including a test-only
site-packages startup guard for Python, -I and -IB. Never install a guard
in the packaging interpreter. Protect the original preference digests
before the first window and compare after the last process. The Audit H
research archive supplies the local profile bootstrap and reference recipe.
The explicit historical fixture and script hashes make a private reference
run mandatory. Review and revalidate a changed corpus independently.

The running Parallels guest needs an interactive Windows 11 session, shared
home access, the project's private bootstrap under LocalAppData, exact
CPython and verified offline wheels. Use tools/release/windows-wheels.json.
Each stage copies CPython to a fresh temporary directory. The reviewed
SQLite DLL is read from the verified original Windows Alpha 12 portable ZIP
in the release archive. Both the ZIP and the DLL must match their pinned
hashes. The personal Python installation remains untouched.
Test on a native NTFS volume where the test user can already create relative
directory symlinks. Windows error 1314 blocks the distribution tests. Do not
change user rights, enable developer mode, run the suite elevated or replace
relative links with absolute junctions to obtain a green result. After
ordinary assertion failures the remaining independent batch still runs once
for diagnosis. Process errors stop the lane immediately. Neither failure
produces a valid suite receipt.

Use a disposable sibling of the Windows bootstrap for each guest checkout.
Placing it below the bootstrap can cause nested pytest calls to inherit a
different pyproject.toml. Never propagate the outer pytest base directory
to children. The Windows bundler writes the audited LGPL notice with CRLF
regardless of Git line ending settings. Verify its exact fingerprint along
with all native dependencies. Never update the pin to mask a checkout issue.

The host invokes a narrowly scoped batch file through the Parallels app.
The guest checks the request, checks out a Git bundle, provisions an
isolated environment, verifies installation paths and tests the native
launcher. A personal installation is never a lifecycle test target.
Use a separate disposable Windows VM/profile LSSReleaseTest with PowerShell
7 and the explicit installer-lifecycle marker for the lifecycle stage.
Provision the previous installer and verify the prerequisite signatures.
Never set this marker on a personal machine. Missing lifecycle evidence
blocks joint verification even if both binaries were produced.

## Run

After reviewing the exact commit, push only the technical branch. Check that
the default branch has a dispatchable CI workflow and the technical branch
contains its hybrid implementation. Use the same private, non-symlink root
for a whole campaign. Keep it outside Git and all distribution folders.
Create it with mode 0700. Use the dedicated Mac dev interpreter for the
following commands. The first regular operation is rehearsal.

```sh
python -m tools.release.hybrid preflight "$work"
python -m tools.release.hybrid rehearsal "$work" --simulate
python -m tools.release.hybrid status "$work"
python -m tools.release.hybrid resume "$work" --simulate
python -m tools.release.hybrid verify "$work"
python -m tools.release.hybrid publish "$work" --simulate
```

Validation and build can also run separately with validate and build.
Select --lane intel, windows or arm to diagnose one part. The ARM allocation
always includes both tests and packaging. Resume observes that same dispatch.
It never dispatches another full pipeline. Verify consumes previously sealed
evidence and can assemble the joint archive. Status checks stored proofs.
A missing started stage, incomplete stage or green status on one platform
cannot establish joint readiness.

## Trust and recovery

Each campaign uses the full Git SHA and a locally generated private HMAC key.
Never export .local-key. Trust the operator, machine, reviewed checkout and
protected key. This detects accidental damage and replacement of evidence
by a party without that key. It is not independent hardware attestation.
Checks cover actual logs, per-node outcomes, disjoint batches, independent
Intel collection, exact skip list, platform identities, native receipts,
installation evidence, source inventory, dependencies and asset hashes.
A changed revision needs new evidence. Keep all original attempts.

Resume reuses completed verified stages. If an action stopped inside a
stage, inspect its marker and log. Preserve the entire attempt before
recovering. An unexplained failure or an executed failing test requires
diagnosis and a reviewed correction. Never erase a marker to turn a failed
test green. Reconcile an ambiguous dispatch against GitHub before any
manual action. At most two automatic retries are permitted for an unallocated
ARM job with no executed steps and the exact reviewed provider annotations.
Unknown disconnections and expired artifacts without a sealed copy block.
macos-26 is also native ARM but raises the tested OS floor. It requires
separate review. macos-latest can move. Neither is an automatic substitute.

## Promotion boundary

The Audit H publish command is an offline dry run only. It never writes
a remote ref, creates a draft or updates Latest Build. The historical
release entry point still requires its original gates. Do not invoke it
on this branch. Before enabling real promotion, require separate owner
authorization, native acceptance, a reviewed clean main SHA, immutable
platform evidence, fresh remote identity and failure-history checks,
a free tag, reviewed notes and installer guidance for both actual floors,
an exact draft inventory and independent public downloads. Follow the
[distribution checklist](local-distribution.md) only after publication.
Retain existing tags, prior archives, signing disclosures and license notices.
