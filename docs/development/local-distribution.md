# Local distribution directory

## Audit H rehearsal storage

Use [private campaign storage](hybrid-release.md) for all Audit H results. Never index a rehearsal under the public version or move Latest Build.

Keep `LoudspeakerStudio-Distribution` beside the checkout, outside Git.
Use Finder to open `00 - Latest Build` for the latest verified acceptance
package or an explicitly selected verified public release. When copying to Windows, copy the contents of the resolved
package. A macOS symbolic link alone does not carry the files.

| Finder entry | Contents |
| --- | --- |
| `00 - Latest Build` | Relative link directly to the latest verified `Ready-for-Testing` |
| `01 - Releases` | One folder per public version, such as `0.1.0 Alpha 4` |
| `02 - Test Builds` | `YYYY-MM-DD - HHMM - Alpha N - Description` |
| `03 - Verification` | Per-run packages and evidence, original manifests, separate temporary quarantine |

Open `Build-Info.txt` in a release or test folder for the version, original
artifact creation time, description, commit, run and attempt, Windows
artifact ID, publication and verification status, and file hashes.
`Package` and `Verification` link to the corresponding files. Directory
names use local time at indexing. Retention uses the timezone-aware GitHub
artifact timestamp and artifact ID. Download and Finder dates are irrelevant.

## Joint desktop releases

For Alpha 12 keep `mac-x86_64.zip` and `mac-arm64.zip` in Verification
under the original release run, alongside the Windows artifact, GitHub
responses and all receipts. Ready-for-Testing contains the seven original
Windows/source files and the two native DMGs with their SHA-256 sidecars.
Use the public indexing mode only after all eleven downloads match.
A partial platform handoff never replaces the full release link.

## Deliver a verified build

For a platform-specific test, deliver as soon as the platform workflow
and artifact checks pass. Leave unrelated CI jobs running independently.
Track [native acceptance](windows-installer.md#native-acceptance) separately.
Require all mandatory CI jobs on the exact revision, acceptance of those
bytes and explicit authorization before [publication](alpha-release.md).
The local [indexer](../../tools/release/distribution.py) reads saved
evidence offline. It cannot build, dispatch, promote or publish.

1. Use the reviewed checkout at the exact build commit. Stage one folder
   under `03 - Verification` per distinct delivery. Use the full commit,
   run ID and attempt to distinguish repeated builds. Never move or
   overwrite a package that is under test.
2. Save the original GitHub REST responses for the producing run and its
   artifacts as `Verification/run.json` and `Verification/artifacts.json`.
   Keep the original `windows-alpha-build-<run>-<attempt>` download as
   `Verification/windows-alpha-build.zip`. Preserve its `build.json` and
   `installer.json` byte for byte in the same folder. Keep logs, job results,
   any screenshots and verification records with this run. Check the
   artifact ID, SHA-256, expiry and safe ZIP inventory before extraction.
3. For standalone Windows acceptance, place the portable ZIP, Setup, their
   original SHA-256 sidecars and the reviewed `README-DE.md` and
   `ABNAHME-DE.md` in the sibling `Ready-for-Testing` folder. Preserve
   original filenames. If using `Verification/SHA256SUMS`, include every
   package file and use bundle-relative paths with two spaces after each
   hex digest. Preserve the manifest unchanged.
4. Choose a short English description from the verified run and change
   record. Use ASCII letters, digits, spaces, underscores or hyphens.
   Preview from the repository root in the project virtual environment.
   After reviewing the summary, repeat with `--apply`. For example, with
   `revision`, `run` and `attempt` set from the producing run, use

   ```sh
   root="../LoudspeakerStudio-Distribution"
   bundle="$root/03 - Verification/$revision-$run-$attempt"
   .venv/bin/python -m tools.release.distribution "$bundle" "Windows Installer"
   .venv/bin/python -m tools.release.distribution "$bundle" "Windows Installer" --apply
   ```

The indexer checks run provenance, artifact bytes, sidecars, embedded
identity, reviewed Windows inventory and installer receipt. Only a
successfully verified newest acceptance package can replace the managed
Latest link. A conflicting name, unexpected file or invalid record requires
inspection. Keep the existing package and evidence intact.

## Rehearsals and published releases

Use the [seven-file release inventory](alpha-release.md) in
`Ready-for-Testing` for both modes. Keep internal guides outside it.
Use the producing rehearsal's run and attempt even after promotion.
Windows writes the two binary checksum files with CRLF. Linux assembly
regenerates them with LF. Verify both original forms against the exact
payload digest and filename. Never edit either archive or its sidecars.

- For a completed release rehearsal, add `--rehearsal-archive PATH` to
  both commands. Supply the original `verified-<run>-<attempt>` artifact
  archive. The tool checks its GitHub digest and every extracted file.
- After publication and independent tag, CI and public download checks,
  add the public GitHub release response as `Verification/release.json`.
  Reuse the verified bundle and run with `--published` instead of
  `--rehearsal-archive`. This checks the published asset names, sizes and
  digests and creates the version entry without changing Latest. Preserve
  the original acceptance summary as a record of the handoff.
- If the maintainer requests Latest for a published build, use
  `--published --latest-release` on the verified producing bundle.
  Preview before adding `--apply`. A newer indexed test or current Latest
  takes precedence. No separate test entry or second source copy is needed.

Historical Alpha 1–4 releases have five public assets each. Their original
records remain valid under their contemporary checks. The migration index
in `03 - Verification/Index.txt` records the historical manifest locations.
The branded acceptance package at `87cdc6c` keeps its original full-commit
directory at the distribution root. Its verification entry links there.

## Retention and quarantine

Keep every public release with one complete verified source archive where
available. Keep the latest two successful internal test builds and all
necessary evidence. Protect active tests, unique sources and user files.
Avoid additional extracted applications, identical archives and duplicate
copies when a rehearsal becomes public.

The indexer lists older test entries for review only. Check both release
and test links before considering any shared payload. Record original path,
version, purpose, size, reason, verified equivalent if any, and quarantine
destination. Compare extracted files by path and digest against their ZIP.
Move only reviewed candidates to a separate `Quarantine - Temporary`
under `03 - Verification`. Keep manifest paths resolvable, recheck all
hashes and links, then stop. Permanent cleanup requires separate explicit
approval. Preserve all verification evidence even after approval.
