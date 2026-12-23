# Phase 8.3.2-E maintenance

This is an internal technical branch based on the published Windows Alpha 7
(d64a82c48b8ab7ac666ea0b01a2da078495f693f). It carries no authorization
to publish. The product version, scientific equations, project format and
released files stay unchanged.

## Startup

The shared property grid showed unparented labels and line edits before
the layout adopted them. Constructing Drivers and Enclosure caused 81
top-level Qt show events on each of three original Windows source starts
(54 labels, 27 editors). The corrected runs produced zero. In independent
8 ms native samples of the published binaries, extra Qt windows appeared
in five of six launches. Both launchers use the Windows GUI subsystem.
The defect reproduces without either launcher.

Measure in a fresh process with a dedicated database and settings file.
Record the parent clock immediately before launching Python, module imports,
application construction, MainWindow construction, show and first event
drain. Record toolbar transitions after processing events. Use the same
display and workload. These are engineering measurements, not guaranteed
latencies. No reboot or cache eviction was performed.

| Median to first event drain | Original | Updated |
| --- | ---: | ---: |
| Intel macOS, five runs | 4.46 s | 2.61 s |
| Windows 11 x64 VM, three runs | 12.93 s | 4.03 s |

The event logger adds overhead for each transient window. Do not compare
absolute source timings with frozen binaries. SciPy optimization loads at
the first computation requiring it. There is no deferred workspace build.
Use `tests/test_startup.py` to enforce ownership before showing controls.
Run `python -m tools.release.startup_probe EXE OUTPUT LABEL` on an isolated
interactive Windows desktop with no personal recovery state. The visible
test opens a blank project, exercises navigation and closes. Only use
`--baseline` to measure an uncorrected binary. The ready marker records
the first event-loop callback with the visible main window. Window sampling
can miss very short events. PrintWindow adds overhead.

The launcher embeds a build-time bitmap with the original letterforms,
a decorative response grid, version and native animated dots. It checks
the child after 500 ms, uses the pointer monitor's work area and per-monitor
DPI, and releases feedback on visible UI or process exit. Setup and smoke
probes do not request the splash. Check real hardware, mixed DPI, failure
and focus before any release. Visual acceptance belongs to the maintainer.

## Windows development

Use an isolated x64 Windows Python 3.13 environment with the pinned dev
and windows-build groups. Never share a venv or edit the host checkout
from Windows. On a configured Mac see the ignored `.vscode/LOCAL.md` and
the four development tasks. Keep guest paths, registered applications and
captures local. Use a disposable runner for installation and removal.
A private portable test cannot authorize public distribution.

## Release diagnosis and retry

Push CI 51361666015 and release 51361712723 ran in parallel. From the
14:54:28 UTC push the Windows job finished at 15:01:51. The package job
finished at 15:03:06. The two Windows partitions passed. Intel partition
one needed 1,299.98 seconds of tests on its successful third attempt.
The initial ARM crash occurred during pytest failure formatting. Test 591,
the light-theme wheel and properties case, is inferred from progress only.
The assertion and possible Qt lifetime issue remain unknown. Later ARM
attempts never received a runner. Capacity does not explain the first crash.
Verbose test names, short tracebacks and a 90-second stack dump retain
diagnostic information without retrying failures or changing assertions.

Under a one-off exception, manual transfers and verification of about
1.49 GB followed unsuccessful cross-platform validation. The public
prerelease appeared at 17:28:30 UTC, 154 minutes after push. That exception
expired. The normal workflow already assembles and promotes on GitHub.
Keep that route. Never download the full package to a workstation for
re-upload. Inspect failed jobs and rerun only failed jobs on the original
run. The validation client reports live state, fails closed on failure,
reports persistent queues after ten minutes and stops waiting after 35
minutes. CI runs independently. Resume validation once CI succeeds.
Existing partial drafts must match tag, target, notes and every uploaded
digest. Keep the same run and promote verified bytes. Never replace a
public release or create a competing draft.

The reviewed SHA-256 in `tools/release/inputs.json` pins a reusable source
base. Keep the full public companion per version. The cache is disposable.
The source builder checks provenance for 27 upstream archives, notices,
binary inventory and license hashes, and reads the project from Git blobs.
Normalized ZIP metadata makes reassembly reproducible for identical inputs.
Two local rehearsals from original verified Windows files produced the same
seven hashes in 34.5 and 28.8 seconds, including verification. The 3,780
manifest entries match the released source content. No publication or
network transfer is included in these numbers.

Review GPLv3 section 6(d), LGPLv3 section 4, the [distribution notices](../../tools/windows/THIRD-PARTY.md),
[Qt obligations](https://www.qt.io/development/open-source-lgpl-obligations),
[Qt for Python](https://doc.qt.io/qtforpython-6/licenses.html) and the
[PyInstaller exception](https://pyinstaller.org/en/stable/license.html).
Preserve compatible DLL replacement, rebuild instructions, notices and
accessible matching source including PDFium and embedded dependencies.
No new license interpretation or reliance on mutable upstream links.

Windows packages can be delivered for internal acceptance while macOS
runs. For a future independent Windows publication policy, require exact
revision, both complete Windows partitions including scientific and solver
tests, independent lint/types, native package, installation and source
checks. Classify capacity only with explicit GitHub evidence of no runner
allocation, across all attempts. Block any unexplained crash, test failure,
timeout, incomplete evidence or active job. Require separate review of
platform-specific failures. This is a proposal only. The existing six
successful partitions remain mandatory. A 10–15 minute target assumes
fast runners and hosted promotion. The measured Intel path exceeds it.

## Internal validation at 1967efe

[Windows build 51408369802](https://github.com/RouvenWulff/LoudspeakerStudio/actions/runs/51408369802)
passed 572 tests, the portable smoke and visible paths, installation,
replacement and removal in under seven minutes. The runner saw the splash
after 528 / 533 ms and the main window after 1,370 / 1,363 ms for portable
and installed respectively. There were no additional sampled windows.
Independent inspection of artifact 17694877236 checked the GitHub digest,
both sidecars, version, revision, receipt, 335-file inventory and dependency
and license hashes. A private seven-file rehearsal verified 3,785 source
entries in 19.6 seconds with local inputs. This did not invoke publication.

On an Intel-hosted Windows 11 VM the initial three portable observations
gave a median 9.30 s to main before the change and 2.48 s after. The
first updated launch reached the main window at 3.27 s, later launches
at 2.48 s and 2.09 s. The median splash onset was 595 ms. The Qt ready
marker can precede external detection because PrintWindow capture takes
time. These are first and repeat launches with system caching. A separate
screen sample at 192 DPI found no black pixel at the monitored background
point in 16 observations. The first hosted installed PrintWindow image
was black. Keep physical handoff, fast exits and mixed displays on the
acceptance checklist. The published installed application matched all
335 original portable files. Only disposable runners tested replacement.

[Diagnostic CI 51408376887](https://github.com/RouvenWulff/LoudspeakerStudio/actions/runs/51408376887)
passed both Windows partitions. A manual dispatch does not satisfy the
main push gate. The local suite passed 3,653 cases, with additional tests
for the validation client and ten HiDPI cases. The native Cocoa checks
reproduced a separate focus problem in numeric input tests. A background
test window received the synthetic click without activating. Neither
wheel event had field focus, so the parent scrolled. The corresponding
offscreen trace showed an active window, focus on click and a successful
0.68 to 0.56 step. Three native tests covering scrolling, focus and tab
navigation were open at that checkpoint. Both suspected schematic themes passed on Intel
Cocoa. Do not equate this evidence with ARM crash resolution.

The two ARM partitions of the diagnostic dispatch were cancelled before
execution. Both check annotations explicitly report macOS arm64 capacity
constraints. Both Intel partitions ultimately passed. No ARM success is inferred.

The private VM task produced an 82,277,830-byte portable ZIP in 5 min
31 s using the verified, unchanged native launcher and guest-local
PyInstaller. Archive integrity, the extracted desktop smoke check and a
second independent visible launch passed. The private test uses local
metadata and cannot be promoted. Local installer compilation is untested
because MSVC, the SDK and Inno Setup are absent. The native installed
test used a disposable hosted runner. Application settings, database
and installed executable matched the initial Windows profile at handoff.

## Maintenance follow-up on the technical branch

### Approval review and chosen safeguards

Three previous requests were rejected by automatic approval review.

1. An optional Windows-only release mode would have made it possible to
   publish without successful cross-platform validation. The authorization
   for that policy change was unclear. The replacement is an independent,
   read-only Windows evidence job. Publication also requires the original
   successful full validation job.
2. Shortening hard workflow limits and removing Windows files from cache
   invalidation risked premature termination or stale inputs. Existing
   timeouts, cache keys and pinned dependencies are intact. The new job
   inspects hosted artifact metadata, leaving the full digest, native,
   license and source checks in assembly and promotion.
3. Changing a scroll test after a failure risked masking real Cocoa
   behavior. An independent two-window test established the activation
   and deactivation path first. Tests request native activation and require
   actual exposure, activation and focus. They never assign an artificial
   active window. All existing assertions remain. The added negative case
   verifies that leaving the window disarms wheel editing, even after focus
   returns, until a fresh click.

There is no approval to turn missing macOS capacity into a public release.
That would require a separate maintainer decision about mandatory gates,
explicit review of the workflow policy and a non-public rehearsal.
There is no automatic override, permission escalation or release trigger.

### Evidence and timing

Both Windows and both Intel partitions of the diagnostic dispatch above
finished successfully. The two Apple Silicon jobs were cancelled without
a runner or test steps. The provider explicitly annotated capacity on both.
The recorded Windows jobs finished 7 min 51 s and 10 min 20 s after job
creation, versus 20 min 02 s for the slower Intel partition. The dispatch
failed overall. This supports a 10–15 minute target for Windows evidence
with available runners. A public release in that time is unproven.

Replaying all six job records for 51408376887 identified both unallocated
ARM jobs. Replaying all 24 records for 51361666015 blocked on the first
ARM failure despite later capacity notices. The selection logic verified
metadata for the original Windows and seven-file artifacts without
downloading them. No original release, tag, artifact or workflow run was
modified. The new workflow has only been checked locally at this point.
See [release procedure](alpha-release.md) for retry limits and safeguards.

### Native focus and crash diagnostics

The original three cases could pass unchanged with an active window.
The observed background failure was a missing test precondition.
Two native windows confirmed that changing the active window disarms
the editor. A deferred-delete check confirmed that Qt destroys children
with their owner. The new pytest subprocess regression uses a safe
argument representation to detect formatting attempts after deletion.
An intentional exception produced exit code 1 and the original message
under both traceback modes. Long formatting called the representation.
Short formatting did not. Short tracebacks do not prevent arbitrary
access by an assertion itself. No ARM reproduction or original exception
has been recovered. Do not classify the first crash as capacity.

Targeted results include 86 Intel Cocoa cases, 144 macOS offscreen
regressions, eight double-scale cases and 45 Windows 11 offscreen cases
in a disposable source snapshot. Some cases overlap. The original 3,653
test run remains baseline evidence. No application or packaging binaries
were rebuilt. No new scientific changes were made.
